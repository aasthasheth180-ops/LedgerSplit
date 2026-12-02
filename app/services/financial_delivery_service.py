from dataclasses import dataclass
from datetime import timedelta
from random import uniform
from uuid import UUID, uuid4

from sqlalchemy import exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, aliased

from app.models.financial_event import (
    FinancialInbox, FinancialOutbox, ReconciliationTrigger,
)
from app.services.financial_event_service import FinancialEvent


@dataclass(frozen=True)
class OutboxClaim:
    event_id: UUID
    token: UUID
    envelope: dict
    attempts: int


def backoff(attempt: int) -> float:
    return uniform(0.5, 1.0) * min(60, 2 ** min(attempt, 6))


def claim_next(db: Session) -> OutboxClaim | None:
    earlier = aliased(FinancialOutbox)
    item = db.scalar(
        select(FinancialOutbox)
        .where(
            FinancialOutbox.published_at.is_(None),
            FinancialOutbox.available_at <= func.now(),
            or_(FinancialOutbox.lease_until.is_(None), FinancialOutbox.lease_until <= func.now()),
            ~exists().where(
                earlier.group_id == FinancialOutbox.group_id,
                earlier.sequence < FinancialOutbox.sequence,
                earlier.published_at.is_(None),
            ),
        )
        .order_by(FinancialOutbox.available_at, FinancialOutbox.event_id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if item is None:
        return None
    item.claim_token = uuid4()
    item.lease_until = func.now() + timedelta(seconds=45)
    item.attempts += 1
    db.flush()
    return OutboxClaim(item.event_id, item.claim_token, item.envelope, item.attempts)


def finish_claim(db: Session, claim: OutboxClaim, *, acknowledged: bool) -> bool:
    values = {"claim_token": None, "lease_until": None}
    if acknowledged:
        values["published_at"] = func.now()
    else:
        values["available_at"] = func.now() + timedelta(seconds=backoff(claim.attempts))
    return db.scalar(
        update(FinancialOutbox)
        .where(
            FinancialOutbox.event_id == claim.event_id,
            FinancialOutbox.claim_token == claim.token,
            FinancialOutbox.published_at.is_(None),
        )
        .values(**values)
        .returning(FinancialOutbox.event_id)
    ) is not None


class SequenceGap(Exception):
    pass


class EventConflict(Exception):
    pass


def consume_event(db: Session, consumer: str, event: FinancialEvent) -> bool:
    # Serialize this group's deliveries even during a broker rebalance or replay.
    db.execute(select(func.pg_advisory_xact_lock(624015, event.group_id)))
    source = db.get(FinancialOutbox, event.event_id)
    if source is None or source.envelope != event.model_dump(mode="json"):
        raise EventConflict
    existing = db.get(FinancialInbox, (consumer, event.event_id))
    if existing is not None:
        if (existing.group_id, existing.sequence) != (event.group_id, event.sequence):
            raise EventConflict
        return False
    previous = db.scalar(
        select(func.max(FinancialInbox.sequence)).where(
            FinancialInbox.consumer == consumer, FinancialInbox.group_id == event.group_id,
        )
    ) or 0
    if event.sequence <= previous:
        raise EventConflict
    if event.sequence != previous + 1:
        raise SequenceGap
    db.add(FinancialInbox(
        consumer=consumer, event_id=event.event_id,
        group_id=event.group_id, sequence=event.sequence,
    ))
    statement = insert(ReconciliationTrigger).values(
        group_id=event.group_id, sequence=event.sequence,
    )
    db.execute(statement.on_conflict_do_update(
        index_elements=[ReconciliationTrigger.group_id],
        set_={"sequence": func.greatest(ReconciliationTrigger.sequence, statement.excluded.sequence)},
    ))
    return True
