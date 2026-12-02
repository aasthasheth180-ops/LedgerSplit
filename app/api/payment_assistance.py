from datetime import date as CalendarDate
from decimal import Decimal
from hashlib import sha256
from typing import Literal
from uuid import UUID
import base64
import binascii

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.api.dependencies import get_current_user
from app.db.database import get_db
from app.models.financial_document import FinancialDocument, ZelleInstructions
from app.models.payment import Payment
from app.models.payment_request import PaymentRequest
from app.services.banking_provider import MockBankProvider, SimulatedEvent
from app.services.document_image import InvalidDocumentImage, normalize_image
from app.services.document_service import authorize_group, owned_document
from app.services.financial_audit_service import current_financial_state, record_financial_mutation
from app.services.notification_service import notify

router = APIRouter(prefix="/groups/{group_id}", tags=["Payment assistance"])
mock_bank = MockBankProvider()


class EvidenceReview(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    date: CalendarDate | None = None
    reference: str | None = Field(default=None, pattern=r"^[A-Za-z0-9._-]{3,80}$")
    provider: Literal["Zelle", "Other"] = "Other"
    request_id: int | None = Field(default=None, gt=0, le=2147483647)


def eligible_requests(db, group_id, debtor_id):
    return select(PaymentRequest).where(
        PaymentRequest.group_id == group_id,
        PaymentRequest.debtor_id == debtor_id,
        PaymentRequest.status == "pending",
    )


def match(db, document, group, review):
    payment = db.get(Payment, document.payment_id) if document.payment_id else None
    requested_id = review.request_id or document.request_id
    if document.request_id and review.request_id and document.request_id != review.request_id:
        raise HTTPException(409, "Evidence is already linked to another request")
    query = eligible_requests(db, group.id, document.uploader_id)
    if payment:
        query = query.where(PaymentRequest.requester_id == payment.to_user_id)
    if requested_id:
        request = db.scalar(query.where(PaymentRequest.id == requested_id))
        if request is None:
            raise HTTPException(404, "Eligible payment request not found")
    else:
        request = None
    candidates = list(db.scalars(query.where(
        PaymentRequest.amount - PaymentRequest.fulfilled_amount == review.amount,
    ).order_by(PaymentRequest.id).limit(20)))
    warnings = []
    if review.currency != group.currency:
        warnings.append("currency_mismatch")
    if group.currency == "JPY" and review.amount != review.amount.to_integral_value():
        warnings.append("currency_precision")
    if payment and (payment.status != "pending" or payment.amount != review.amount):
        warnings.append("payment_amount_or_status_mismatch")
    if request and review.amount > request.amount - request.fulfilled_amount:
        warnings.append("request_amount_mismatch")
    if not requested_id and len(candidates) > 1:
        warnings.append("ambiguous_match")
    if payment is None and request is None and len(candidates) <= 1:
        warnings.append("select_request")
    digest = None
    if review.reference:
        digest = sha256(f"{review.provider}:{review.reference.casefold()}".encode()).hexdigest()
        if db.scalar(select(FinancialDocument.id).where(
            FinancialDocument.group_id == group.id, FinancialDocument.reference_digest == digest,
            FinancialDocument.id != document.id,
        ).limit(1)):
            warnings.append("duplicate_reference")
    return payment, request, [item.id for item in candidates], warnings, digest


@router.post("/documents/{document_id:uuid}/review-payment")
def review_payment(
    group_id: int, document_id: UUID, review: EvidenceReview, submit: bool = False,
    db=Depends(get_db), user=Depends(get_current_user),
):
    document = owned_document(db, group_id, user.id, document_id, write=submit)
    if document.kind != "payment" or document.status not in ("review", "failed", "applied"):
        raise HTTPException(409, "Payment evidence is not ready for review")
    group = authorize_group(db, group_id, user.id, write=submit)
    body = review.model_dump(mode="json", exclude={"request_id"})
    if document.status == "applied":
        if submit and (document.reviewed != body or review.request_id not in (None, document.request_id)):
            raise HTTPException(409, "Reviewed evidence is immutable")
        return {"candidate_request_ids": [], "warnings": [], "status": "applied"}
    payment, request, candidates, warnings, digest = match(db, document, group, review)
    if submit:
        if warnings or not (payment or request):
            raise HTTPException(422, "Resolve matching warnings before submitting evidence")
        document.reviewed = body
        document.reference_digest = digest
        document.request_id = request.id if request else None
        document.status = "applied"
        entity = payment or request
        kind = "payment" if payment else "request"
        current = current_financial_state(db, group_id, kind, entity.id)
        record_financial_mutation(
            db, group_id, f"{kind}.evidence_attached", entity.id,
            actor_id=user.id, before=current,
        )
        recipient = payment.to_user_id if payment else request.requester_id
        notify(db, recipient, f"payment-evidence:{document.id}", "Payment evidence is ready for review.")
        db.commit()
    return {"candidate_request_ids": candidates, "warnings": warnings, "status": document.status}


@router.get("/payment-evidence")
def recipient_evidence(group_id: int, response: Response, db=Depends(get_db), user=Depends(get_current_user)):
    authorize_group(db, group_id, user.id)
    response.headers["Cache-Control"] = "no-store"
    rows = db.scalars(select(FinancialDocument).where(
        FinancialDocument.group_id == group_id, FinancialDocument.kind == "payment",
        FinancialDocument.status == "applied",
        FinancialDocument.expires_at > func.statement_timestamp(),
        (FinancialDocument.payment_id.in_(select(Payment.id).where(Payment.to_user_id == user.id))
         | FinancialDocument.request_id.in_(select(PaymentRequest.id).where(PaymentRequest.requester_id == user.id))),
    ).order_by(FinancialDocument.expires_at.desc()).limit(50))
    return [{"id": row.id, "payment_id": row.payment_id, "request_id": row.request_id,
             "reviewed": row.reviewed} for row in rows]


@router.get("/payment-evidence/{document_id:uuid}/image")
def recipient_image(group_id: int, document_id: UUID, db=Depends(get_db), user=Depends(get_current_user)):
    authorize_group(db, group_id, user.id)
    document = db.scalar(select(FinancialDocument).where(
        FinancialDocument.id == document_id, FinancialDocument.group_id == group_id,
        FinancialDocument.kind == "payment", FinancialDocument.status == "applied",
        FinancialDocument.expires_at > func.statement_timestamp(),
        (FinancialDocument.payment_id.in_(select(Payment.id).where(Payment.to_user_id == user.id))
         | FinancialDocument.request_id.in_(select(PaymentRequest.id).where(PaymentRequest.requester_id == user.id))),
    ))
    if document is None or document.image is None:
        raise HTTPException(404, "Evidence not found")
    return Response(document.image, media_type="image/png", headers={
        "Cache-Control": "no-store", "Content-Disposition": 'attachment; filename="payment-evidence.png"',
    })


class ZelleDetails(BaseModel):
    contact: str = Field(min_length=3, max_length=120, pattern=r"^[^<>\r\n]+$")
    qr_base64: str | None = Field(default=None, max_length=400000)


@router.put("/zelle-instructions")
def save_zelle(group_id: int, details: ZelleDetails, db=Depends(get_db), user=Depends(get_current_user)):
    authorize_group(db, group_id, user.id, write=True)
    row = db.get(ZelleInstructions, (group_id, user.id))
    if row is None:
        row = ZelleInstructions(group_id=group_id, recipient_id=user.id)
        db.add(row)
    row.contact = details.contact
    try:
        row.qr_image = normalize_image(
            base64.b64decode(details.qr_base64, validate=True), max_pixels=1_000_000,
            max_dimension=1000, max_bytes=300_000,
        ) if details.qr_base64 else None
    except (InvalidDocumentImage, binascii.Error) as exc:
        raise HTTPException(422, "Invalid QR image") from exc
    db.commit()
    return {"saved": True}


@router.get("/payment-requests/{request_id}/zelle-instructions")
def read_zelle(group_id: int, request_id: int, response: Response,
               db=Depends(get_db), user=Depends(get_current_user)):
    authorize_group(db, group_id, user.id)
    request = db.get(PaymentRequest, request_id)
    if (request is None or request.group_id != group_id or request.status != "pending"
            or user.id not in (request.requester_id, request.debtor_id)):
        raise HTTPException(404, "Eligible payment request not found")
    if not db.get(ZelleInstructions, (group_id, request.requester_id)):
        raise HTTPException(404, "Recipient has not shared payment instructions")
    details = db.get(ZelleInstructions, (group_id, request.requester_id))
    response.headers["Cache-Control"] = "no-store"
    return {"contact": details.contact,
            "qr_base64": base64.b64encode(details.qr_image).decode() if details.qr_image else None,
            "instructions": "Send outside LedgerSplit and verify the recipient in your bank app."}


@router.post("/mock-bank/events")
def mock_event(group_id: int, event: SimulatedEvent, db=Depends(get_db), user=Depends(get_current_user)):
    return mock_bank.ingest(db, group_id, user.id, event)


@router.get("/mock-bank/transfers/{transfer_id}")
def mock_state(group_id: int, transfer_id: UUID, db=Depends(get_db), user=Depends(get_current_user)):
    return mock_bank.state(db, group_id, user.id, transfer_id)
