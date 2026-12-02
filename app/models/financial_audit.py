from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, Numeric, String, UniqueConstraint, CheckConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class FinancialAudit(Base):
    __tablename__ = "financial_audit"
    __table_args__ = (
        UniqueConstraint("group_id", "sequence", "entity_kind", "entity_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    group_id: Mapped[int]
    sequence: Mapped[int] = mapped_column(BigInteger)
    entity_kind: Mapped[str] = mapped_column(String(20))
    entity_id: Mapped[int]
    operation: Mapped[str] = mapped_column(String(40))
    provenance: Mapped[str] = mapped_column(String(30))
    actor_id: Mapped[int | None]
    correlation_id: Mapped[UUID | None]
    event_id: Mapped[UUID | None]
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    before: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    after: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))


class PaymentAllocation(Base):
    __tablename__ = "financial_payment_allocations"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_financial_allocation_positive"),
    )

    payment_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    group_id: Mapped[int] = mapped_column(index=True)
    request_id: Mapped[int]
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))


class FinancialReconciliation(Base):
    __tablename__ = "financial_reconciliation_runs"

    group_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    checked_sequence: Mapped[int] = mapped_column(BigInteger)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    balances: Mapped[dict] = mapped_column(JSONB)


class FinancialFinding(Base):
    __tablename__ = "financial_reconciliation_findings"

    group_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    code: Mapped[str] = mapped_column(String(40), primary_key=True)
    entity_kind: Mapped[str] = mapped_column(String(20), primary_key=True)
    entity_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    evidence: Mapped[dict] = mapped_column(JSONB)
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FinancialFindingTransition(Base):
    __tablename__ = "financial_finding_transitions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    group_id: Mapped[int] = mapped_column(index=True)
    code: Mapped[str] = mapped_column(String(40))
    entity_kind: Mapped[str] = mapped_column(String(20))
    entity_id: Mapped[int]
    checked_sequence: Mapped[int] = mapped_column(BigInteger)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    state: Mapped[str] = mapped_column(String(12))
    evidence: Mapped[dict] = mapped_column(JSONB)
