from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select, func

from app.db.database import SessionLocal
from app.models.financial_audit import (
    FinancialAudit, FinancialFinding, FinancialFindingTransition,
    FinancialReconciliation, PaymentAllocation,
)
from app.models.financial_event import FinancialEventSequence, FinancialOutbox
from app.models.group import Group
from app.services.financial_audit_service import ledger_snapshot
from app.services.ledger_service import calculate_group_balances


ZERO = Decimal("0.00")


def inspect_ledger(db, group_id):
    live = {
        (row.entity_kind, row.entity_id): row.state
        for row in db.execute(select(ledger_snapshot).where(ledger_snapshot.c.group_id == group_id))
    }
    audit_rows = list(db.scalars(select(FinancialAudit).where(
        FinancialAudit.group_id == group_id,
    ).order_by(FinancialAudit.sequence, FinancialAudit.id)))
    expected = {}
    issues = {}
    opening_fulfillment = {}
    for audit in audit_rows:
        key = (audit.entity_kind, audit.entity_id)
        if audit.sequence and audit.before != expected.get(key):
            issues[("audit_chain_mismatch", *key)] = {"sequence": audit.sequence}
        expected[key] = audit.after
        if not audit.sequence and audit.entity_kind == "request":
            opening_fulfillment[audit.entity_id] = Decimal(audit.after["fulfilled_amount"])

    for key in live.keys() | expected.keys():
        if live.get(key) != expected.get(key):
            issues[("audit_state_mismatch", *key)] = {
                "current_exists": key in live, "audit_exists": expected.get(key) is not None,
            }

    outbox = dict(db.execute(select(FinancialOutbox.event_id, FinancialOutbox.envelope).where(
        FinancialOutbox.group_id == group_id,
    )).all())
    audit_by_event = {row.event_id: row for row in audit_rows if row.event_id is not None}
    sequence = db.get(FinancialEventSequence, group_id)
    last_sequence = sequence.sequence if sequence is not None else 0
    if (
        outbox.keys() != audit_by_event.keys()
        or len(outbox) != last_sequence
        or any(
            outbox[event_id].get("sequence") != audit_by_event[event_id].sequence
            or outbox[event_id].get("event_type") != audit_by_event[event_id].operation
            for event_id in outbox.keys() & audit_by_event.keys()
        )
    ):
        issues[("audit_event_mismatch", "group", group_id)] = {}

    expected_allocations = {}
    for event_id, entry in audit_by_event.items():
        if entry.operation != "request.applied":
            continue
        cause = outbox.get(event_id, {}).get("causation_id")
        payment_entry = audit_by_event.get(UUID(cause)) if cause else None
        if payment_entry is None or payment_entry.operation != "payment.confirmed" or not entry.before:
            issues[("allocation_audit_link", "request", entry.entity_id)] = {}
            continue
        amount = Decimal(entry.after["fulfilled_amount"]) - Decimal(entry.before["fulfilled_amount"])
        expected_allocations[payment_entry.entity_id] = (entry.entity_id, amount)

    group = live.get(("group", group_id))
    if group is None:
        return {}, issues
    balances = {entity: ZERO for kind, entity in live if kind == "member"}
    members = set(balances)
    allocated = defaultdict(lambda: ZERO)

    actual_allocations = {}
    for allocation in db.scalars(select(PaymentAllocation).where(PaymentAllocation.group_id == group_id)):
        actual_allocations[allocation.payment_id] = (allocation.request_id, allocation.amount)
        payment = live.get(("payment", allocation.payment_id))
        request = live.get(("request", allocation.request_id))
        if (
            payment is None or request is None or payment["status"] != "confirmed"
            or payment["sender_id"] != request["debtor_id"]
            or payment["recipient_id"] != request["requester_id"]
            or allocation.amount > Decimal(payment["amount"])
        ):
            issues[("invalid_payment_allocation", "payment", allocation.payment_id)] = {
                "request_id": allocation.request_id,
            }
        allocated[allocation.request_id] += allocation.amount

    for payment_id in expected_allocations.keys() | actual_allocations.keys():
        if expected_allocations.get(payment_id) != actual_allocations.get(payment_id):
            issues[("allocation_audit_mismatch", "payment", payment_id)] = {}

    def post(user, delta):
        balances[user] = balances.get(user, ZERO) + delta

    for (kind, entity), state in live.items():
        if kind not in {"expense", "payment", "request"}:
            continue
        amount = Decimal(state["amount"])
        money = [amount]
        if kind == "expense":
            splits = {int(user): Decimal(value) for user, value in state["splits"].items()}
            participants = splits.keys() | {state["payer_id"]}
            money.extend(splits.values())
            if not splits or sum(splits.values(), ZERO) != amount:
                issues[("expense_split_total", kind, entity)] = {
                    "amount": str(amount), "split_total": str(sum(splits.values(), ZERO)),
                }
            if state["voided_at"] is None:
                post(state["payer_id"], amount)
                for user, share in splits.items():
                    post(user, -share)
        elif kind == "payment":
            participants = {state["sender_id"], state["recipient_id"]}
            if (state["status"] == "confirmed") != (state["confirmed_at"] is not None):
                issues[("payment_status_timestamp", kind, entity)] = {}
            if state["status"] == "confirmed":
                post(state["sender_id"], amount)
                post(state["recipient_id"], -amount)
        else:
            participants = {state["requester_id"], state["debtor_id"]}
            fulfilled = Decimal(state["fulfilled_amount"])
            money.append(fulfilled)
            expected_fulfilled = opening_fulfillment.get(entity, ZERO) + allocated[entity]
            if fulfilled != expected_fulfilled:
                issues[("request_allocation_total", kind, entity)] = {
                    "expected": str(expected_fulfilled), "recorded": str(fulfilled),
                }
            if (
                (state["status"] == "fulfilled") != (fulfilled == amount)
                or (state["status"] == "pending") != (state["resolved_at"] is None)
            ):
                issues[("request_status_amount", kind, entity)] = {}
        if participants - members:
            issues[("nonmember_participant", kind, entity)] = {}
        if group["currency"] == "JPY" and any(value != value.to_integral_value() for value in money):
            issues[("currency_precision", kind, entity)] = {"currency": "JPY"}

    net = sum(balances.values(), ZERO)
    if net:
        issues[("nonzero_net_balance", "group", group_id)] = {"net": str(net)}
    if set(balances) == members and calculate_group_balances(db, group_id) != balances:
        issues[("ledger_balance_mismatch", "group", group_id)] = {}
    return {str(user): str(balance) for user, balance in balances.items()}, issues


def reconcile_group(group_id, *, session_factory=SessionLocal):
    with session_factory.begin() as db:
        # Serialize report writers and take a stable snapshot of the ledger,
        # audit, sequence and allocation tables without locking financial rows.
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
        locked = db.scalar(select(func.pg_try_advisory_xact_lock(624016, group_id)))
        if not locked:
            return False
        group = db.get(Group, group_id)
        if group is None or group.deleted_at is not None:
            return False
        sequence = db.get(FinancialEventSequence, group_id)
        checked_sequence = sequence.sequence if sequence is not None else 0
        return reconcile_snapshot(db, group_id, checked_sequence)


def reconcile_snapshot(db, group_id, checked_sequence):
    report = db.get(FinancialReconciliation, group_id)
    if report is not None and report.checked_sequence > checked_sequence:
        return False

    balances, issues = inspect_ledger(db, group_id)
    now = datetime.now(timezone.utc)
    if report is None:
        report = FinancialReconciliation(group_id=group_id)
        db.add(report)
    report.checked_sequence = checked_sequence
    report.checked_at = now
    report.balances = balances

    findings = {
        (item.code, item.entity_kind, item.entity_id): item
        for item in db.scalars(select(FinancialFinding).where(FinancialFinding.group_id == group_id))
    }
    for key in issues.keys() | findings.keys():
        item = findings.get(key)
        evidence = issues.get(key)
        transition = None
        if evidence is None:
            if item.resolved_at is None:
                item.resolved_at = now
                transition = "resolved"
        else:
            if item is None:
                item = FinancialFinding(
                    group_id=group_id, code=key[0], entity_kind=key[1], entity_id=key[2],
                    first_seen=now,
                )
                db.add(item)
                transition = "opened"
            elif item.resolved_at is not None:
                transition = "reopened"
            item.resolved_at = None
            item.last_seen = now
            item.evidence = evidence
        if transition is not None:
            db.add(FinancialFindingTransition(
                group_id=group_id, code=key[0], entity_kind=key[1], entity_id=key[2],
                checked_sequence=checked_sequence, occurred_at=now, state=transition,
                evidence=item.evidence,
            ))
    return True
