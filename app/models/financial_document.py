from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, LargeBinary, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class FinancialDocument(Base):
    __tablename__ = "financial_documents"
    __table_args__ = (
        UniqueConstraint("group_id", "kind", "sha256", name="uq_document_group_kind_digest"),
        CheckConstraint("kind IN ('receipt', 'payment')", name="ck_document_kind"),
        CheckConstraint(
            "status IN ('queued', 'review', 'failed', 'expired', 'applied')",
            name="ck_document_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), index=True)
    uploader_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(12), index=True)
    sha256: Mapped[str] = mapped_column(String(64))
    image: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    extraction: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    attempts: Mapped[int]
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    reviewed: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    reference_digest: Mapped[str | None] = mapped_column(String(64))
    payment_id: Mapped[int | None] = mapped_column(ForeignKey("payments.id"))
    request_id: Mapped[int | None] = mapped_column(ForeignKey("payment_requests.id"))
    expense_id: Mapped[int | None] = mapped_column(ForeignKey("expenses.id"), unique=True)


class ZelleInstructions(Base):
    __tablename__ = "zelle_instructions"

    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), primary_key=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    contact: Mapped[str] = mapped_column(String(120))
    qr_image: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)


class MockBankEvent(Base):
    __tablename__ = "mock_bank_events"
    __table_args__ = (
        UniqueConstraint("group_id", "actor_id", "transfer_id", "sequence",
                         name="uq_mock_bank_transfer_sequence"),
        CheckConstraint("status IN ('pending', 'succeeded', 'failed')", name="ck_mock_bank_status"),
    )

    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"), primary_key=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    event_id: Mapped[UUID] = mapped_column(primary_key=True)
    transfer_id: Mapped[UUID]
    sequence: Mapped[int]
    status: Mapped[str] = mapped_column(String(12))
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    delay_seconds: Mapped[int]
