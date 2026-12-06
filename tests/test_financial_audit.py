from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Event
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import DBAPIError

from app import financial_reconciliation_worker as worker
from app.api.dependencies import get_current_user
from app.main import app
from app.models.expense_split import ExpenseSplit
from app.models.financial_audit import (
    FinancialAudit, FinancialFinding, FinancialFindingTransition,
    FinancialReconciliation, PaymentAllocation,
)
from app.models.financial_event import FinancialEventSequence, FinancialOutbox, ReconciliationTrigger
from app.models.group import Group
from app.models.group_member import GroupMember
from app.models.payment import Payment
from app.models.payment_request import PaymentRequest
from app.models.user import User
from app.services import financial_reconciliation_service as reconciliation, payment_service
from app.services.financial_reconciliation_service import inspect_ledger, reconcile_snapshot
from tests.test_payment_request_reconciliation import report
from tests.test_payment_requests import request as create_request
from tests.test_payment_service import payment_setup  # noqa: F401
from tests.conftest import TestingSessionLocal


def capture_opening_state(db, group_id):
    db.execute(text("""
        INSERT INTO financial_audit
            (group_id, sequence, entity_kind, entity_id, operation, provenance, occurred_at, after)
        SELECT group_id, 0, entity_kind, entity_id, 'opening_state', 'historical_cutover',
            statement_timestamp(), state
        FROM financial_ledger_snapshot WHERE group_id = :group_id
        ON CONFLICT (group_id, sequence, entity_kind, entity_id) DO NOTHING
    """), {"group_id": group_id})


@pytest.fixture
def historical_group(db_session, payment_setup):
    capture_opening_state(db_session, payment_setup["group_id"])
    return payment_setup


def test_confirmation_records_actor_correlation_and_allocation(client, db_session, historical_group):
    data = historical_group
    group_id = data["group_id"]
    item = create_request(db_session, data)
    payment = report(db_session, data, "10.00")
    payment_service.confirm_payment(db_session, group_id, payment.id, data["alice_id"])
    allocation = db_session.get(PaymentAllocation, payment.id)
    assert (allocation.request_id, allocation.amount) == (item.id, Decimal("10.00"))
    entries = list(db_session.scalars(select(FinancialAudit).where(
        FinancialAudit.group_id == group_id, FinancialAudit.sequence > 0,
    ).order_by(FinancialAudit.sequence)))
    confirmed, applied = entries[-2:]
    assert confirmed.operation == "payment.confirmed"
    assert confirmed.actor_id == data["alice_id"]
    assert confirmed.before["status"] == "pending"
    assert confirmed.after["status"] == "confirmed"
    assert applied.operation == "request.applied"
    assert applied.after["fulfilled_amount"] == "10.00"
    assert confirmed.correlation_id == applied.correlation_id
    assert db_session.get(FinancialOutbox, applied.event_id).envelope["causation_id"] == str(confirmed.event_id)
    balances, issues = inspect_ledger(db_session, group_id)
    assert issues == {}
    assert balances[str(data["alice_id"])] == "40.00"
    db_session.add(GroupMember(group_id=group_id, user_id=data["outsider_id"], role="member"))
    db_session.flush()
    activity = f"/groups/{group_id}/financial-activity"
    try:
        app.dependency_overrides[get_current_user] = lambda: db_session.get(User, data["bob_id"])
        response = client.get(activity)
        assert response.status_code == 200
        assert {"payment.confirmed", "request.applied"} <= {event["operation"] for event in response.json()}
        app.dependency_overrides[get_current_user] = lambda: db_session.get(User, data["outsider_id"])
        response = client.get(activity)
        assert response.status_code == 200
        assert {event["entity_kind"] for event in response.json()} == {"expense"}
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_audit_and_allocation_roll_back_on_confirmation_failure(db_session, historical_group, monkeypatch):
    data = historical_group
    group_id = data["group_id"]
    create_request(db_session, data)
    payment = report(db_session, data, "10.00")
    before = db_session.get(FinancialEventSequence, group_id).sequence

    def fail(*args):
        raise RuntimeError("after allocation")

    monkeypatch.setattr(payment_service, "notify", fail)
    with pytest.raises(RuntimeError, match="after allocation"):
        payment_service.confirm_payment(db_session, group_id, payment.id, data["alice_id"])
    db_session.expire_all()
    assert db_session.get(Payment, payment.id).status == "pending"
    assert db_session.get(PaymentAllocation, payment.id) is None
    assert db_session.get(FinancialEventSequence, group_id).sequence == before
    assert db_session.scalar(select(func.count()).select_from(FinancialAudit).where(
        FinancialAudit.group_id == group_id, FinancialAudit.sequence > before,
    )) == 0


def test_database_enforces_append_only(db_session, historical_group):
    group_id = historical_group["group_id"]
    with pytest.raises(DBAPIError, match="append-only"), db_session.begin_nested():
        db_session.execute(update(FinancialAudit).where(
            FinancialAudit.group_id == group_id,
        ).values(actor_id=1))


def test_legacy_fulfillment_remains_opening_state(db_session, payment_setup):
    data = payment_setup
    group_id = data["group_id"]
    legacy_request = PaymentRequest(
        group_id=group_id, requester_id=data["alice_id"], debtor_id=data["bob_id"],
        amount=Decimal("30.00"), fulfilled_amount=Decimal("10.00"),
    )
    db_session.add(legacy_request)
    db_session.flush()
    capture_opening_state(db_session, group_id)
    capture_opening_state(db_session, group_id)

    payment = report(db_session, data, "5.00")
    payment_service.confirm_payment(db_session, group_id, payment.id, data["alice_id"])
    assert legacy_request.fulfilled_amount == Decimal("15.00")
    assert db_session.get(PaymentAllocation, payment.id).amount == Decimal("5.00")
    assert inspect_ledger(db_session, group_id)[1] == {}
    assert db_session.scalar(select(func.count()).select_from(FinancialAudit).where(
        FinancialAudit.group_id == group_id,
        FinancialAudit.entity_kind == "request",
        FinancialAudit.sequence == 0,
    )) == 1


def test_reconciliation_opens_resolves_and_reopens_once(db_session, historical_group):
    group_id = historical_group["group_id"]
    split = db_session.scalar(select(ExpenseSplit).where(
        ExpenseSplit.user_id == historical_group["alice_id"],
    ))
    original = split.amount_owed
    key = (group_id, "expense_split_total", "expense", split.expense_id)

    def run(sequence=0):
        db_session.flush()
        assert reconcile_snapshot(db_session, group_id, sequence)
        db_session.flush()

    split.amount_owed = original - Decimal("1.00")
    run()
    run()
    assert db_session.get(FinancialFinding, key).resolved_at is None
    split.amount_owed = original
    run()
    assert db_session.get(FinancialFinding, key).resolved_at is not None
    split.amount_owed = original - Decimal("1.00")
    run(1)
    assert not reconcile_snapshot(db_session, group_id, 0)
    assert db_session.get(FinancialReconciliation, group_id).checked_sequence == 1
    states = list(db_session.scalars(select(FinancialFindingTransition.state).where(
        FinancialFindingTransition.group_id == group_id,
        FinancialFindingTransition.code == "expense_split_total",
    ).order_by(FinancialFindingTransition.id)))
    assert states == ["opened", "resolved", "reopened"]


def test_owner_scope_and_pagination(client, db_session, historical_group):
    data = historical_group
    url = f"/groups/{data['group_id']}/financial-audit"
    base = f"/groups/{data['group_id']}"
    activity = base + "/financial-activity"
    assert client.get(url).status_code == 401
    app.dependency_overrides[get_current_user] = lambda: db_session.get(User, data["bob_id"])
    try:
        assert client.get(url).status_code == 403
        assert client.get(base + "/financial-reconciliation").status_code == 403
        events = client.get(activity).json()
        assert any(event["entity_kind"] == "expense" for event in events)
        assert all(set(event) == {"id", "operation", "entity_kind", "entity_id", "occurred_at", "after"} for event in events)
        assert all(set(event["after"]) <= {"amount", "description", "status"} for event in events)
        app.dependency_overrides[get_current_user] = lambda: db_session.get(User, data["outsider_id"])
        assert client.get(activity).status_code == 403
        app.dependency_overrides[get_current_user] = lambda: db_session.get(User, data["alice_id"])
        response = client.get(url, params={"limit": 1})
        assert response.status_code == 200
        first, = response.json()
        assert first["provenance"] == "historical_cutover"
        assert first["actor_id"] is None
        second, = client.get(url, params={"limit": 1, "after_id": first["id"]}).json()
        assert second["id"] > first["id"]
        newest = client.get(url, params={"limit": 2, "newest_first": True}).json()
        assert newest[0]["id"] > newest[1]["id"]
        previous, = client.get(url, params={"limit": 1, "newest_first": True, "before_id": newest[0]["id"]}).json()
        assert previous["id"] == newest[1]["id"]
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_report_writer_uses_stable_snapshot_and_excludes_competing_run(monkeypatch):
    ready = Event()
    changed = Event()
    with TestingSessionLocal.begin() as db:
        user = User(
            full_name="Synthetic Reconciliation Runner",
            email=f"{uuid4().hex}@example.com",
            hashed_password="test-only",
        )
        db.add(user)
        db.flush()
        group = Group(name="Synthetic Reconciliation", created_by=user.id)
        db.add(group)
        db.flush()
        db.add(FinancialEventSequence(group_id=group.id, sequence=1))

    def run():
        return reconciliation.reconcile_group(group.id, session_factory=TestingSessionLocal)

    def inspect_snapshot(db, group_id):
        ready.set()
        assert changed.wait(10)
        visible_sequence = db.scalar(select(FinancialEventSequence.sequence).where(
            FinancialEventSequence.group_id == group_id,
        ))
        return {"visible_sequence": str(visible_sequence)}, {}

    monkeypatch.setattr(reconciliation, "inspect_ledger", inspect_snapshot)
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            in_progress = pool.submit(run)
            try:
                assert ready.wait(10)
                assert not run()
                with TestingSessionLocal.begin() as db:
                    db.get(FinancialEventSequence, group.id).sequence = 2
            finally:
                changed.set()
            assert in_progress.result(timeout=10)
        with TestingSessionLocal() as db:
            result = db.get(FinancialReconciliation, group.id)
            assert (result.checked_sequence, result.balances) == (1, {"visible_sequence": "1"})
        with TestingSessionLocal.begin() as db:
            db.add(ReconciliationTrigger(group_id=group.id, sequence=2))
        selected = []
        monkeypatch.setattr(worker, "SessionLocal", TestingSessionLocal)
        monkeypatch.setattr(worker, "reconcile_group", selected.append)
        worker.sweep(scheduled=False)
        assert selected.count(group.id) == 1
    finally:
        with TestingSessionLocal.begin() as db:
            for model in (FinancialReconciliation, ReconciliationTrigger, FinancialEventSequence):
                db.execute(delete(model).where(model.group_id == group.id))
            db.execute(delete(Group).where(Group.id == group.id))
            db.execute(delete(User).where(User.id == user.id))
