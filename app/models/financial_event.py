from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, Index, String, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class FinancialEventSequence(Base):
    __tablename__ = "financial_event_sequences"

    group_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    sequence: Mapped[int] = mapped_column(BigInteger, nullable=False)


class FinancialOutbox(Base):
    __tablename__ = "financial_outbox"
    __table_args__ = (
        UniqueConstraint("group_id", "sequence"),
        Index("ix_financial_outbox_pending", "available_at",
              postgresql_where=text("published_at IS NULL")),
    )

    event_id: Mapped[UUID] = mapped_column(primary_key=True)
    group_id: Mapped[int]
    sequence: Mapped[int] = mapped_column(BigInteger)
    envelope: Mapped[dict] = mapped_column(JSONB)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    claim_token: Mapped[UUID | None]
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")


class FinancialInbox(Base):
    __tablename__ = "financial_inbox"
    __table_args__ = (UniqueConstraint("consumer", "group_id", "sequence"),)

    consumer: Mapped[str] = mapped_column(String(80), primary_key=True)
    event_id: Mapped[UUID] = mapped_column(primary_key=True)
    group_id: Mapped[int]
    sequence: Mapped[int] = mapped_column(BigInteger)


class ReconciliationTrigger(Base):
    __tablename__ = "financial_reconciliation_triggers"

    group_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    sequence: Mapped[int] = mapped_column(BigInteger)


class FinancialDeliveryFailure(Base):
    __tablename__ = "financial_delivery_failures"

    consumer: Mapped[str] = mapped_column(String(80), primary_key=True)
    topic: Mapped[str] = mapped_column(String(249), primary_key=True)
    partition: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    offset: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    reason: Mapped[str] = mapped_column(String(40))
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    dead_lettered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
