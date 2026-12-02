from uuid import UUID

from sqlalchemy import Integer, String, column, select, table
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

from app.models.financial_audit import FinancialAudit
from app.services.financial_event_service import EventType, FinancialEvent, record_financial_event


ledger_snapshot = table(
    "financial_ledger_snapshot",
    column("group_id", Integer),
    column("entity_kind", String),
    column("entity_id", Integer),
    column("state", JSONB),
)


def current_financial_state(db: Session, group_id: int, kind: str, entity_id: int) -> dict | None:
    return db.scalar(select(ledger_snapshot.c.state).where(
        ledger_snapshot.c.group_id == group_id,
        ledger_snapshot.c.entity_kind == kind,
        ledger_snapshot.c.entity_id == entity_id,
    ))


def record_financial_mutation(
    db: Session,
    group_id: int,
    event_type: EventType,
    entity_id: int,
    *,
    actor_id: int,
    before: dict | None = None,
    correlation_id: UUID | None = None,
    causation_id: UUID | None = None,
) -> FinancialEvent:
    event = record_financial_event(
        db, group_id, event_type, entity_id,
        correlation_id=correlation_id, causation_id=causation_id,
    )
    db.flush()
    kind = "member" if event_type.startswith("group.member_") else event_type.split(".")[0]
    after = current_financial_state(db, group_id, kind, entity_id)
    db.add(FinancialAudit(
        group_id=group_id,
        sequence=event.sequence,
        entity_kind=kind,
        entity_id=entity_id,
        operation=event_type,
        actor_id=actor_id,
        provenance="authenticated_mutation",
        correlation_id=event.correlation_id,
        event_id=event.event_id,
        occurred_at=event.occurred_at,
        before=before,
        after=after,
    ))
    return event
