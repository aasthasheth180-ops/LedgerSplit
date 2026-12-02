from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.correlation import request_correlation_id
from app.models.financial_event import FinancialEventSequence, FinancialOutbox


EventType = Literal[
    "expense.created", "expense.edited", "expense.voided",
    "payment.reported", "payment.confirmed", "payment.rejected", "payment.evidence_attached",
    "request.created", "request.edited", "request.cancelled", "request.applied", "request.evidence_attached",
    "group.created", "group.archived", "group.deleted",
    "group.member_added", "group.member_removed",
]
EntityId = Annotated[int, Field(strict=True, gt=0, le=2147483647)]
GroupSequence = Annotated[int, Field(strict=True, gt=0, le=9223372036854775807)]


class FinancialEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: Literal[1]
    event_id: UUID
    event_type: EventType
    group_id: EntityId
    entity_id: EntityId
    sequence: GroupSequence
    occurred_at: AwareDatetime
    correlation_id: UUID
    causation_id: UUID | None = None


def record_financial_event(
    db: Session,
    group_id: int,
    event_type: EventType,
    entity_id: int,
    *,
    correlation_id: UUID | None = None,
    causation_id: UUID | None = None,
) -> FinancialEvent:
    # Call from an authorized mutation while holding its group lock or
    # creating the group. The sequence increment rolls back with the event.
    statement = insert(FinancialEventSequence).values(group_id=group_id, sequence=1)
    sequence = db.scalar(
        statement.on_conflict_do_update(
            index_elements=[FinancialEventSequence.group_id],
            set_={"sequence": FinancialEventSequence.sequence + 1},
        ).returning(FinancialEventSequence.sequence)
    )
    event = FinancialEvent(
        version=1,
        event_id=uuid4(),
        group_id=group_id,
        entity_id=entity_id,
        event_type=event_type,
        sequence=sequence,
        occurred_at=datetime.now(timezone.utc),
        correlation_id=correlation_id or UUID(request_correlation_id.get() or str(uuid4())),
        causation_id=causation_id,
    )
    db.add(FinancialOutbox(
        event_id=event.event_id,
        group_id=group_id,
        sequence=event.sequence,
        envelope=event.model_dump(mode="json"),
    ))
    return event
