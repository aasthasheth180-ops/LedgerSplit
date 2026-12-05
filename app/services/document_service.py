import hashlib
import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert

from app.models.financial_document import FinancialDocument
from app.models.payment import Payment
from app.models.payment_request import PaymentRequest
from app.services.document_extraction import extract_document
from app.services.document_image import InvalidDocumentImage, normalize_image
from app.services.document_ocr import OCRFailure, OCRProvider
from app.services.group_service import get_membership, lock_group, require_active_group


def limit(name, default, maximum):
    value = int(os.getenv(name, str(default)))
    if not 1 <= value <= maximum:
        raise ValueError(f"Invalid {name}")
    return value


MAX_BYTES = limit("DOCUMENT_MAX_BYTES", 4_000_000, 10_000_000)
MAX_PIXELS = limit("DOCUMENT_MAX_PIXELS", 8_000_000, 20_000_000)
MAX_DIMENSION = limit("DOCUMENT_MAX_DIMENSION", 4000, 6000)
RETENTION_DAYS = limit("DOCUMENT_RETENTION_DAYS", 30, 365)
MAX_PENDING = 12
MAX_STORED = limit("DOCUMENT_MAX_PER_GROUP", 100, 1000)
MAX_ATTEMPTS = 3


def authorize_group(db, group_id, user_id, *, write=False):
    group = lock_group(db, group_id)
    if group.deleted_at is not None:
        raise HTTPException(404, "Group not found")
    if get_membership(db, group_id, user_id) is None:
        raise HTTPException(403, "Group membership required")
    if write:
        require_active_group(group)
    return group


def save_document(db, group_id, user_id, kind, content, payment_id=None, request_id=None):
    authorize_group(db, group_id, user_id, write=True)
    if kind == "receipt" and (payment_id or request_id):
        raise HTTPException(422, "Receipt cannot be attached to a payment")
    if kind == "payment" and not (payment_id or request_id):
        eligible = db.scalar(select(PaymentRequest.id).where(
            PaymentRequest.group_id == group_id, PaymentRequest.debtor_id == user_id,
            PaymentRequest.status == "pending",
        ).limit(1))
        if eligible is None:
            raise HTTPException(422, "An eligible payment or request is required")
    payment = db.get(Payment, payment_id) if payment_id else None
    request = db.get(PaymentRequest, request_id) if request_id else None
    if payment_id and (payment is None or payment.group_id != group_id or payment.from_user_id != user_id
                       or payment.status != "pending"):
        raise HTTPException(404, "Eligible payment not found")
    if request_id and (request is None or request.group_id != group_id or request.debtor_id != user_id
                       or request.status != "pending"):
        raise HTTPException(404, "Eligible request not found")
    if payment and request and payment.to_user_id != request.requester_id:
        raise HTTPException(422, "Payment recipient differs from requester")
    pending, stored = db.execute(select(
        func.count().filter(FinancialDocument.status == "queued"),
        func.count(),
    ).where(
        FinancialDocument.group_id == group_id,
        FinancialDocument.expires_at > func.statement_timestamp(),
    )).one()
    if stored >= MAX_STORED:
        raise HTTPException(429, "Document storage limit reached")
    if pending >= MAX_PENDING:
        raise HTTPException(429, "Document queue is full")
    try:
        image = normalize_image(content, max_pixels=MAX_PIXELS, max_dimension=MAX_DIMENSION,
                                max_bytes=MAX_BYTES)
    except InvalidDocumentImage as exc:
        raise HTTPException(422, str(exc)) from None
    now = datetime.now(timezone.utc)
    statement = insert(FinancialDocument).values(
        id=uuid4(), group_id=group_id, uploader_id=user_id, kind=kind, status="queued",
        sha256=hashlib.sha256(image).hexdigest(), image=image,
        payment_id=payment_id, request_id=request_id, attempts=0,
        available_at=now, expires_at=now + timedelta(days=RETENTION_DAYS),
    ).on_conflict_do_nothing(constraint="uq_document_group_kind_digest").returning(FinancialDocument.id)
    document_id = db.scalar(statement)
    if document_id is None:
        raise HTTPException(409, "Duplicate document in this group")
    db.commit()
    return db.get(FinancialDocument, document_id)


def owned_document(db, group_id, user_id, document_id, *, write=False):
    authorize_group(db, group_id, user_id, write=write)
    query = select(FinancialDocument).where(
        FinancialDocument.id == document_id,
        FinancialDocument.group_id == group_id,
        FinancialDocument.uploader_id == user_id,
    )
    document = db.scalar(query.with_for_update() if write else query)
    if document is None:
        raise HTTPException(404, "Document not found")
    if document.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(410, "Document expired")
    return document


def process_next(db, provider: OCRProvider):
    document = db.scalar(select(FinancialDocument).where(
        FinancialDocument.status == "queued",
        FinancialDocument.available_at <= func.statement_timestamp(),
        FinancialDocument.expires_at > func.statement_timestamp(),
    ).order_by(FinancialDocument.available_at, FinancialDocument.id)
        .limit(1).with_for_update(skip_locked=True))
    if document is None:
        return False
    document.attempts += 1
    try:
        lines = provider.recognize(document.image)
        document.extraction = extract_document(document.kind, lines)
        document.status = "review"
    except OCRFailure:
        if document.attempts >= MAX_ATTEMPTS:
            document.status = "failed"
        else:
            document.available_at = datetime.now(timezone.utc) + timedelta(seconds=2**document.attempts)
    return True


def expire_documents(db):
    db.execute(update(FinancialDocument).where(
        FinancialDocument.expires_at <= func.statement_timestamp(),
        FinancialDocument.status != "expired",
    ).values(image=None, extraction=None, reviewed=None, status="expired"))


def delete_receipt(db, group_id, user_id, document_id):
    document = owned_document(
        db,
        group_id,
        user_id,
        document_id,
        write=True,
    )

    if document.kind != "receipt":
        raise HTTPException(
            409,
            "Only unused receipts can be deleted",
        )

    if (
        document.status not in ("queued", "review", "failed")
        or document.expense_id is not None
        or document.payment_id is not None
        or document.request_id is not None
        or document.reference_digest is not None
        or document.reviewed is not None
    ):
        raise HTTPException(
            409,
            "Document is linked to financial history",
        )

    db.delete(document)
    db.commit()