from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from starlette.concurrency import run_in_threadpool
from sqlalchemy.orm import Session
from sqlalchemy import func, select

from app.api.dependencies import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.models.financial_document import FinancialDocument
from app.models.expense_split import ExpenseSplit
from app.schemas.expense import ExpenseCreate, ExpenseSplitCreate
from app.services.expense_service import create_expense
from app.services.group_service import get_membership
from app.services.receipt_allocation import ReceiptReview, receipt_allocations
from app.services.document_service import (
    MAX_BYTES,
    authorize_group,
    owned_document,
    save_document,
    delete_receipt,
)

router = APIRouter(prefix="/groups/{group_id}/documents", tags=["Financial documents"])


def summary(document):
    return {
        "id": document.id,
        "kind": document.kind,
        "status": document.status,
        "extraction": document.extraction,
        "payment_id": document.payment_id,
        "request_id": document.request_id,
        "expense_id": document.expense_id,
        "expires_at": document.expires_at,
        "reviewed": document.reviewed if document.kind == "receipt" and document.status == "applied" else None,
    }


@router.post("/{kind}", status_code=201)
async def upload(
    group_id: int, kind: Literal["receipt", "payment"], request: Request,
    payment_id: int | None = Query(None, gt=0, le=2147483647),
    request_id: int | None = Query(None, gt=0, le=2147483647),
    db: Session = Depends(get_db), user: User = Depends(get_current_user),
):
    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Image exceeds the upload limit")
        content.extend(chunk)
    document = await run_in_threadpool(
        save_document, db, group_id, user.id, kind, bytes(content), payment_id, request_id,
    )
    return summary(document)


@router.get("")
def list_documents(
    group_id: int, response: Response,
    kind: Literal["receipt", "payment"] = "receipt",
    after_id: UUID | None = None, limit: int = Query(20, ge=1, le=50),
    db: Session = Depends(get_db), user: User = Depends(get_current_user),
):
    authorize_group(db, group_id, user.id)
    response.headers["Cache-Control"] = "no-store"
    document = FinancialDocument
    query = select(document.id, document.kind, document.status, document.expense_id, document.expires_at).where(
        document.group_id == group_id, document.uploader_id == user.id,
        document.kind == kind, document.status != "expired",
        document.expires_at > func.statement_timestamp(),
    )
    if after_id is not None:
        query = query.where(document.id > after_id)
    records = db.execute(query.order_by(document.id).limit(limit + 1)).mappings().all()
    return {"items": [dict(record) for record in records[:limit]],
            "next_cursor": records[limit - 1]["id"] if len(records) > limit else None}


@router.get("/{document_id:uuid}")
def read_document(
    group_id: int, document_id: UUID, response: Response,
    db: Session = Depends(get_db), user: User = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store"
    document = owned_document(db, group_id, user.id, document_id)
    result = summary(document)
    if document.kind == "receipt" and document.status == "applied" and document.expense_id is not None:
        splits = db.execute(select(ExpenseSplit.user_id, ExpenseSplit.amount_owed).where(
            ExpenseSplit.expense_id == document.expense_id,
        ).order_by(ExpenseSplit.user_id))
        result["saved_shares"] = {user_id: str(amount) for user_id, amount in splits}
    return result


@router.get("/{document_id:uuid}/image")
def read_image(
    group_id: int, document_id: UUID,
    db: Session = Depends(get_db), user: User = Depends(get_current_user),
):
    document = owned_document(db, group_id, user.id, document_id)
    if document.image is None:
        raise HTTPException(410, "Document image unavailable")
    return Response(
        document.image, media_type="image/png",
        headers={"Cache-Control": "no-store", "Content-Disposition": 'attachment; filename="document.png"'},
    )


@router.post("/{document_id:uuid}/receipt-preview")
def preview_receipt(
    group_id: int, document_id: UUID, review: ReceiptReview,
    db: Session = Depends(get_db), user: User = Depends(get_current_user),
):
    document = owned_document(db, group_id, user.id, document_id)
    if document.kind != "receipt" or document.status not in ("review", "failed", "applied"):
        raise HTTPException(409, "Receipt is not ready for review")
    group = authorize_group(db, group_id, user.id)
    if review.currency != group.currency:
        raise HTTPException(422, "Receipt currency differs from group currency")
    try:
        shares, breakdown = receipt_allocations(review)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    if any(get_membership(db, group_id, user_id) is None for user_id in shares):
        raise HTTPException(422, "Receipt participants must belong to the group")
    return {"shares": {user_id: str(share) for user_id, share in shares.items()},
            "breakdown": {user_id: {key: str(value) for key, value in parts.items()}
                          for user_id, parts in breakdown.items()}}


@router.post("/{document_id:uuid}/apply-receipt")
def apply_receipt(
    group_id: int, document_id: UUID, review: ReceiptReview,
    db: Session = Depends(get_db), user: User = Depends(get_current_user),
):
    document = owned_document(db, group_id, user.id, document_id, write=True)
    preview = preview_receipt(group_id, document_id, review, db, user)
    reviewed = review.model_dump(mode="json")
    for item in reviewed["items"]:
        if item["allocation_method"] is None:
            item.pop("allocation_method")
        for assignment in item["assignments"]:
            for field in ("value", "quantity"):
                if assignment[field] is None:
                    assignment.pop(field)
    if review.description is None:
        reviewed.pop("description")
    if document.status == "applied" and document.reviewed != reviewed:
        raise HTTPException(409, "Applied receipt is immutable")
    expense, _ = create_expense(
        db, group_id, user.id, ExpenseCreate(
            description=review.description or review.merchant, amount=review.total, expense_date=review.date,
            split_method="Exact" if review.split_mode == "Items" else review.split_mode,
            splits=[
                ExpenseSplitCreate(user_id=user_id, amount_owed=share)
                for user_id, share in preview["shares"].items()
            ],
        ), f"receipt:{document.id}", commit=False,
    )
    document.reviewed = reviewed
    document.expense_id = expense.id
    document.status = "applied"
    db.commit()
    return {"expense_id": expense.id, **preview}


@router.post("/{document_id:uuid}/manual-review")
def start_manual_review(
    group_id: int, document_id: UUID,
    db: Session = Depends(get_db), user: User = Depends(get_current_user),
):
    document = owned_document(db, group_id, user.id, document_id, write=True)
    if document.kind != "receipt" or document.status not in ("queued", "failed", "review"):
        raise HTTPException(409, "Receipt cannot be moved to manual review")
    if document.status != "review":
        document.status = "review"
        db.commit()
    return summary(document)


@router.post("/{document_id:uuid}/retry")
def retry_document(
    group_id: int, document_id: UUID,
    db: Session = Depends(get_db), user: User = Depends(get_current_user),
):
    document = owned_document(db, group_id, user.id, document_id, write=True)
    if document.status != "failed":
        raise HTTPException(409, "Only failed documents can be retried")
    document.status = "queued"
    document.attempts = 0
    document.available_at = datetime.now(timezone.utc)
    db.commit()
    return summary(document)


@router.delete("/{document_id:uuid}", status_code=204)
def remove_document(
    group_id: int,
    document_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    delete_receipt(
        db,
        group_id,
        user.id,
        document_id,
    )

    return Response(status_code=204)
