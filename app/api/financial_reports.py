from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.database import get_db
from app.models.financial_audit import (
    FinancialAudit, FinancialFinding, FinancialFindingTransition, FinancialReconciliation,
)
from app.models.user import User
from app.services.group_service import lock_group
from app.services.lifecycle_service import require_owner

router = APIRouter(prefix="/groups/{group_id}", tags=["Financial audit"])


def authorize(
    group_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Session:
    group = lock_group(db, group_id)
    if group.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Group not found")
    require_owner(db, group_id, user.id)
    return db


@router.get("/financial-audit")
def audit_history(
    group_id: int, db: Session = Depends(authorize),
    after_id: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100),
):
    return list(db.scalars(select(FinancialAudit).where(
        FinancialAudit.group_id == group_id, FinancialAudit.id > after_id,
    ).order_by(FinancialAudit.id).limit(limit)))


@router.get("/financial-reconciliation")
def reconciliation_summary(
    group_id: int, db: Session = Depends(authorize),
    offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100),
):
    return {
        "report": db.get(FinancialReconciliation, group_id),
        "findings": list(db.scalars(select(FinancialFinding).where(
            FinancialFinding.group_id == group_id,
        ).order_by(
            FinancialFinding.code, FinancialFinding.entity_kind, FinancialFinding.entity_id,
        ).offset(offset).limit(limit))),
    }


@router.get("/financial-reconciliation/history")
def reconciliation_history(
    group_id: int, db: Session = Depends(authorize),
    after_id: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100),
):
    return list(db.scalars(select(FinancialFindingTransition).where(
        FinancialFindingTransition.group_id == group_id, FinancialFindingTransition.id > after_id,
    ).order_by(FinancialFindingTransition.id).limit(limit)))
