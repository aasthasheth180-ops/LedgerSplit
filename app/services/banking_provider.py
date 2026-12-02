from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.models.financial_document import MockBankEvent
from app.services.document_service import authorize_group
from app.services.payment_service import create_payment


class ManualExternalProvider:
    name = "Manual external payment"
    simulated = False

    def report(self, db, group_id, sender_id, payload, idempotency_key):
        return create_payment(db, group_id, sender_id, payload, idempotency_key)


class SimulatedEvent(BaseModel):
    transfer_id: UUID
    event_id: UUID
    sequence: int = Field(ge=1, le=10000)
    status: Literal["pending", "succeeded", "failed"]
    delay_seconds: int = Field(default=0, ge=0, le=300)


class MockBankProvider:
    name = "Mock bank"
    simulated = True

    def ingest(self, db, group_id: int, actor: int, event: SimulatedEvent):
        authorize_group(db, group_id, actor, write=True)
        statement = insert(MockBankEvent).values(
            group_id=group_id, actor_id=actor, **event.model_dump(),
            available_at=datetime.now(timezone.utc) + timedelta(seconds=event.delay_seconds),
        ).on_conflict_do_nothing().returning(MockBankEvent.event_id)
        inserted = db.scalar(statement)
        if inserted is None:
            existing = db.get(MockBankEvent, (group_id, actor, event.event_id))
            if existing is None or any(
                getattr(existing, key) != value for key, value in event.model_dump().items()
            ):
                raise HTTPException(409, "Conflicting simulated event")
        db.commit()
        return {"simulated": True, "duplicate": inserted is None}

    def state(self, db, group_id: int, actor: int, transfer_id: UUID):
        authorize_group(db, group_id, actor)
        event = db.scalar(select(MockBankEvent).where(
            MockBankEvent.group_id == group_id, MockBankEvent.actor_id == actor,
            MockBankEvent.transfer_id == transfer_id, MockBankEvent.available_at <= func.statement_timestamp(),
        ).order_by(MockBankEvent.sequence.desc()).limit(1))
        return {
            "simulated": True,
            "status": event.status if event else "awaiting_event",
            "sequence": event.sequence if event else None,
        }
