from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.database import get_db
from app.models.financial_audit import (
    FinancialAudit, FinancialFinding, FinancialFindingTransition, FinancialReconciliation,
)
from app.models.user import User
from app.models.group import Group
from app.services.group_service import get_membership, lock_group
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
    newest_first: bool = False, before_id: int | None = Query(None, gt=0),
):
    if newest_first:
        query = select(FinancialAudit).where(FinancialAudit.group_id == group_id)
        if before_id is not None:
            query = query.where(FinancialAudit.id < before_id)
        return list(db.scalars(query.order_by(FinancialAudit.id.desc()).limit(limit)))
    return list(db.scalars(select(FinancialAudit).where(
        FinancialAudit.group_id == group_id, FinancialAudit.id > after_id,
    ).order_by(FinancialAudit.id).limit(limit)))


@router.get("/financial-activity")
def member_activity(
    group_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user),
    before_id: int | None = Query(None, gt=0), limit: int = Query(50, ge=1, le=100),
):
    group = db.get(Group, group_id)
    if group is None or group.deleted_at is not None:
        raise HTTPException(404, "Group not found")
    if get_membership(db, group_id, user.id) is None:
        raise HTTPException(403, "You are not a member of this group")
    audit = FinancialAudit
    identity = str(user.id)
    payment_party = or_(*(
        snapshot[key].astext == identity
        for snapshot in (audit.before, audit.after) for key in ("sender_id", "recipient_id")
    ))
    request_party = or_(*(
        snapshot[key].astext == identity
        for snapshot in (audit.before, audit.after) for key in ("requester_id", "debtor_id")
    ))
    query = select(audit).where(audit.group_id == group_id, or_(
        audit.entity_kind == "expense",
        (audit.entity_kind == "payment") & payment_party,
        (audit.entity_kind == "request") & request_party,
    ))
    if before_id is not None:
        query = query.where(audit.id < before_id)
    rows = db.scalars(query.order_by(audit.id.desc()).limit(limit))
    return [{
        "id": entry.id, "operation": entry.operation, "entity_kind": entry.entity_kind,
        "entity_id": entry.entity_id, "occurred_at": entry.occurred_at,
        "after": {key: value for key, value in (entry.after or entry.before or {}).items()
                  if key in ("amount", "description", "status") and isinstance(value, str)},
    } for entry in rows]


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
