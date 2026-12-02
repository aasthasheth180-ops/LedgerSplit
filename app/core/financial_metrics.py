from logging import getLogger

from prometheus_client.core import GaugeMetricFamily
from sqlalchemy import DateTime, cast, func, select
from sqlalchemy.exc import SQLAlchemyError

from app.db.database import SessionLocal
from app.models.financial_audit import FinancialFinding, FinancialReconciliation
from app.models.group import Group
from app.models.financial_document import FinancialDocument
from app.models.financial_event import (
    FinancialDeliveryFailure, FinancialEventSequence, FinancialOutbox,
    ReconciliationTrigger,
)

LOGGER = getLogger(__name__)


class FinancialDeliveryCollector:
    def collect(self):
        try:
            with SessionLocal() as db:
                pending, oldest, retries = db.execute(
                    select(
                        func.count(),
                        func.coalesce(func.extract("epoch", func.now() - func.min(cast(FinancialOutbox.envelope["occurred_at"].astext, DateTime(timezone=True)))), 0),
                        func.count().filter(FinancialOutbox.attempts > 1),
                    ).where(FinancialOutbox.published_at.is_(None))
                ).one()
                dead_letters, gaps = db.execute(select(
                    func.count().filter(FinancialDeliveryFailure.dead_lettered_at.is_not(None)),
                    func.count().filter(FinancialDeliveryFailure.reason == "SequenceGap"),
                )).one()
                consumer_lag = db.scalar(select(func.coalesce(func.sum(
                    FinancialEventSequence.sequence - func.coalesce(ReconciliationTrigger.sequence, 0)
                ), 0)).outerjoin(
                    ReconciliationTrigger, ReconciliationTrigger.group_id == FinancialEventSequence.group_id,
                ))
                unresolved = db.scalar(select(func.count()).select_from(FinancialFinding).where(
                    FinancialFinding.resolved_at.is_(None),
                ))
                oldest_report = db.scalar(select(func.coalesce(func.max(func.extract(
                    "epoch", func.now() - func.coalesce(FinancialReconciliation.checked_at, Group.created_at),
                )), 0)).select_from(Group).outerjoin(
                    FinancialReconciliation, FinancialReconciliation.group_id == Group.id,
                ).where(Group.deleted_at.is_(None)))
                document_queued, document_failed = db.execute(select(
                    func.count().filter(FinancialDocument.status == "queued"),
                    func.count().filter(FinancialDocument.status == "failed"),
                )).one()
        except SQLAlchemyError as error:
            LOGGER.warning("Financial metrics unavailable (%s)", type(error).__name__)
            return

        for name, description, value in (
            ("outbox_pending", "Unpublished financial events", pending),
            ("outbox_oldest_seconds", "Age of the oldest unpublished event", max(0, oldest)),
            ("outbox_retrying", "Pending events claimed more than once", retries),
            ("dead_letters", "Durably dead-lettered source records", dead_letters),
            ("sequence_gaps", "Source records that encountered sequence gaps", gaps),
            ("consumer_lag", "Financial event sequences awaiting consumption", consumer_lag),
            ("documents_queued", "Financial documents awaiting OCR", document_queued),
            ("documents_failed", "Financial documents with exhausted OCR retries", document_failed),
            ("findings_open", "Unresolved financial discrepancies", unresolved),
            ("reconciliation_oldest_seconds", "Oldest time since a group was checked", max(0, oldest_report)),
        ):
            yield GaugeMetricFamily(f"ledgersplit_financial_{name}", description, value=float(value))
