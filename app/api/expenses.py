
from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.orm import Session
from sqlalchemy import func, select

from app.api.dependencies import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.models.financial_document import FinancialDocument
from app.schemas.expense import ExpenseCreate, ExpenseResponse
from app.services.expense_service import (
    create_expense,
    get_group_expenses,
    get_expense_details,
)

router = APIRouter(
    prefix="/groups",
    tags=["Expenses"],
)


@router.post(
    "/{group_id}/expenses",
    response_model=ExpenseResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_group_expense(
    group_id: int,
    payload: ExpenseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    idempotency_key: str | None = Header(
        default=None,
        alias="Idempotency-Key",
        min_length=1,
        max_length=128,
    ),
):
    expense, splits = create_expense(
        db=db,
        group_id=group_id,
        payer_id=current_user.id,
        payload=payload,
        idempotency_key=idempotency_key,
    )

    return ExpenseResponse(
        id=expense.id,
        group_id=expense.group_id,
        paid_by=expense.paid_by,
        description=expense.description,
        amount=expense.amount,
        category=expense.category,
        expense_date=expense.expense_date,
        reference=expense.reference,
        split_method=expense.split_method,
        created_at=expense.created_at,
        splits=splits,
    )


@router.get(
    "/{group_id}/expenses",
    response_model=list[ExpenseResponse],
    status_code=status.HTTP_200_OK,
)
def list_group_expenses(
    group_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    include_voided: bool = False,
):
    results = get_group_expenses(
        db=db,
        group_id=group_id,
        requester_id=current_user.id,
        include_voided=include_voided,
    )
    receipt = FinancialDocument
    receipts = dict(db.execute(select(receipt.expense_id, receipt.id).where(
        receipt.group_id == group_id, receipt.uploader_id == current_user.id,
        receipt.kind == "receipt", receipt.status == "applied",
        receipt.expense_id.is_not(None), receipt.expires_at > func.statement_timestamp(),
    )).all())

    return [
        ExpenseResponse(
            id=expense.id,
            group_id=expense.group_id,
            paid_by=expense.paid_by,
            description=expense.description,
            amount=expense.amount,
            category=expense.category,
            expense_date=expense.expense_date,
            reference=expense.reference,
            split_method=expense.split_method,
            created_at=expense.created_at,
            voided_at=expense.voided_at,
            splits=splits,
            receipt_document_id=str(receipts[expense.id]) if expense.id in receipts else None,
        )
        for expense, splits in results
    ]


@router.get(
    "/{group_id}/expenses/{expense_id}",
    response_model=ExpenseResponse,
    status_code=status.HTTP_200_OK,
)
def retrieve_expense_details(
    group_id: int,
    expense_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    expense, splits = get_expense_details(
        db=db,
        group_id=group_id,
        expense_id=expense_id,
        requester_id=current_user.id,
    )

    return ExpenseResponse(
        id=expense.id,
        group_id=expense.group_id,
        paid_by=expense.paid_by,
        description=expense.description,
        amount=expense.amount,
        category=expense.category,
        expense_date=expense.expense_date,
        reference=expense.reference,
        split_method=expense.split_method,
        created_at=expense.created_at,
        splits=splits,
    )

from app.schemas.expense import ExpenseUpdate
from app.services.expense_service import update_expense

@router.patch("/{group_id}/expenses/{expense_id}", response_model=ExpenseResponse)
def edit_expense(group_id: int, expense_id: int, payload: ExpenseUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    expense, splits = update_expense(db, group_id, expense_id, current_user.id, payload)
    return ExpenseResponse(id=expense.id, group_id=expense.group_id, paid_by=expense.paid_by, description=expense.description, amount=expense.amount, category=expense.category, expense_date=expense.expense_date, reference=expense.reference, split_method=expense.split_method, created_at=expense.created_at, splits=splits)



from fastapi import Response
from app.services.lifecycle_service import void_expense


@router.delete(
    "/{group_id}/expenses/{expense_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_existing_expense(
    group_id: int,
    expense_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    void_expense(
        db,
        group_id,
        expense_id,
        current_user.id,
    )

    return Response(status_code=204)
