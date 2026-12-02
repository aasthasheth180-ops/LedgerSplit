import argparse
import logging
import time

from sqlalchemy import or_, select

from app.db.database import SessionLocal
from app.models.financial_audit import FinancialReconciliation
from app.models.financial_event import ReconciliationTrigger
from app.models.group import Group
from app.services.financial_reconciliation_service import reconcile_group

LOGGER = logging.getLogger(__name__)
BATCH_SIZE = 100
FULL_SCAN_INTERVAL = 300


def sweep(*, scheduled):
    last_group = 0
    while True:
        with SessionLocal() as db:
            query = select(Group.id).where(
                Group.id > last_group, Group.deleted_at.is_(None),
            )
            if not scheduled:
                query = (
                    query.join(ReconciliationTrigger, ReconciliationTrigger.group_id == Group.id)
                    .outerjoin(FinancialReconciliation, FinancialReconciliation.group_id == Group.id)
                    .where(or_(
                        FinancialReconciliation.group_id.is_(None),
                        FinancialReconciliation.checked_sequence < ReconciliationTrigger.sequence,
                    ))
                )
            groups = list(db.scalars(query.order_by(Group.id).limit(BATCH_SIZE)))
        if not groups:
            return
        for group_id in groups:
            try:
                reconcile_group(group_id)
            except Exception as error:
                LOGGER.warning("Financial reconciliation failed (%s)", type(error).__name__)
        last_group = groups[-1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--group-id", type=int)
    args = parser.parse_args()
    if args.group_id is not None:
        if args.group_id <= 0 or not reconcile_group(args.group_id):
            parser.exit(1, "Group unavailable for reconciliation\n")
        return
    logging.basicConfig(level=logging.WARNING)
    next_scan = 0
    while True:
        try:
            scheduled = time.monotonic() >= next_scan
            sweep(scheduled=scheduled)
            if scheduled:
                next_scan = time.monotonic() + FULL_SCAN_INTERVAL
        except Exception as error:
            LOGGER.warning("Reconciliation sweep failed (%s)", type(error).__name__)
        time.sleep(5)


if __name__ == "__main__":
    main()
