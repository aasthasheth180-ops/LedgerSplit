import json
import os
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import delete, select, update
from sqlalchemy.sql import func

from app import financial_event_worker as worker
from app.financial_event_worker import publish
from app.models.financial_event import (
    FinancialDeliveryFailure, FinancialEventSequence, FinancialInbox, FinancialOutbox, ReconciliationTrigger,
)
from app.services.financial_delivery_service import (
    SequenceGap, claim_next, consume_event, finish_claim,
)
from app.services.financial_event_service import FinancialEvent, record_financial_event
from tests.conftest import TestingSessionLocal


def test_transaction_rollback_does_not_consume_sequence(db_session):
    with db_session.begin_nested() as transaction:
        event = record_financial_event(db_session, 1, "expense.created", 1)
        db_session.flush()
        transaction.rollback()
    assert db_session.get(FinancialOutbox, event.event_id) is None
    assert record_financial_event(db_session, 1, "expense.created", 1).sequence == event.sequence


def test_inbox_rollback_duplicate_and_sequence_gap(db_session):
    group = 2100000001
    first = record_financial_event(db_session, group, "payment.confirmed", 1)
    second = record_financial_event(db_session, group, "request.applied", 2)
    db_session.flush()
    with pytest.raises(SequenceGap):
        consume_event(db_session, "test", second)
    with db_session.begin_nested() as transaction:
        assert consume_event(db_session, "test", first)
        db_session.flush()
        transaction.rollback()
    assert db_session.get(ReconciliationTrigger, group) is None
    assert consume_event(db_session, "test", first)
    db_session.flush()
    assert not consume_event(db_session, "test", first)
    assert consume_event(db_session, "test", second)
    assert db_session.get(ReconciliationTrigger, group).sequence == 2


def test_claim_expiry_and_group_order():
    groups = [2090000000 + uuid4().int % 100000, 2090200000 + uuid4().int % 100000]
    # Other tests may have committed outbox entries. Isolate the candidate
    # set with transaction-local session filtering by using oldest timestamps.
    try:
        with TestingSessionLocal.begin() as db:
            first = record_financial_event(db, groups[0], "expense.created", 1)
            second = record_financial_event(db, groups[0], "expense.edited", 1)
            other = record_financial_event(db, groups[1], "expense.created", 2)
            db.flush()
            db.execute(update(FinancialOutbox).where(
                FinancialOutbox.group_id.in_(groups),
            ).values(available_at=datetime(2001, 1, 1, tzinfo=timezone.utc)))
        with TestingSessionLocal.begin() as db:
            db.execute(update(FinancialOutbox).where(
                FinancialOutbox.event_id == first.event_id,
            ).values(available_at=datetime(2000, 1, 1, tzinfo=timezone.utc)))
        with TestingSessionLocal.begin() as first_worker:
            claim = claim_next(first_worker)
            assert claim.event_id == first.event_id
            with TestingSessionLocal.begin() as second_worker:
                assert claim_next(second_worker).event_id == other.event_id
        with TestingSessionLocal.begin() as db:
            db.execute(update(FinancialOutbox).where(
                FinancialOutbox.event_id == first.event_id,
            ).values(lease_until=func.now()))
            recovered = claim_next(db)
            assert recovered.event_id == first.event_id
            assert not finish_claim(db, claim, acknowledged=True)
            assert finish_claim(db, recovered, acknowledged=True)
        with TestingSessionLocal.begin() as db:
            assert claim_next(db).event_id == second.event_id
    finally:
        with TestingSessionLocal.begin() as db:
            db.execute(delete(FinancialOutbox).where(FinancialOutbox.group_id.in_(groups)))
            db.execute(delete(FinancialEventSequence).where(FinancialEventSequence.group_id.in_(groups)))


def test_real_broker_order_and_redelivery(db_session):
    bootstrap = os.getenv("TEST_KAFKA_BOOTSTRAP_SERVERS")
    if not bootstrap:
        pytest.skip("Set TEST_KAFKA_BOOTSTRAP_SERVERS for real Kafka coverage")

    from kafka import KafkaConsumer, KafkaProducer
    from kafka.admin import KafkaAdminClient, NewTopic

    suffix = uuid4().hex
    topic = f"ledgersplit.test.{suffix}"
    group = 2100000002
    first = record_financial_event(db_session, group, "payment.confirmed", 1)
    second = record_financial_event(db_session, group, "request.applied", 2)
    db_session.flush()
    with closing(KafkaAdminClient(bootstrap_servers=bootstrap)) as admin:
        admin.create_topics([NewTopic(topic, 3, 1)])
        with closing(KafkaProducer(bootstrap_servers=bootstrap, acks="all")) as producer:
            for event in (first, first, second):
                publish(producer, topic, str(group).encode(), event.model_dump(mode="json"))
        with closing(KafkaConsumer(
            topic, bootstrap_servers=bootstrap, group_id=f"test-{suffix}",
            auto_offset_reset="earliest", enable_auto_commit=False, consumer_timeout_ms=12000,
        )) as consumer:
            results = []
            for record in consumer:
                event = FinancialEvent.model_validate(json.loads(record.value))
                results.append((record.partition, consume_event(db_session, suffix, event)))
                db_session.flush()
                if len(results) == 3:
                    break
            assert len({partition for partition, _ in results}) == 1
            assert [accepted for _, accepted in results] == [True, False, True]
            assert db_session.scalar(select(func.count()).select_from(FinancialInbox).where(
                FinancialInbox.consumer == suffix,
            )) == 2


def test_event_contract_rejects_missing_or_future_version(db_session):
    event = record_financial_event(db_session, 2100000003, "expense.created", 1)
    data = event.model_dump(mode="json")
    data.pop("version")
    with pytest.raises(ValidationError):
        FinancialEvent.model_validate(data)
    with pytest.raises(ValidationError):
        FinancialEvent.model_validate(dict(data, version=2))
    with pytest.raises(ValidationError):
        FinancialEvent.model_validate(dict(data, version=1, group_id=2**31))


def test_dead_letter_failure_keeps_source_retriable(monkeypatch):
    topic = f"ledgersplit.test.{uuid4().hex}"
    record = SimpleNamespace(topic=topic, partition=0, offset=0, value=b"invalid")
    key = (worker.CONSUMER, topic, 0, 0)
    monkeypatch.setattr(worker, "SessionLocal", TestingSessionLocal)

    def broker_unavailable(*args):
        raise TimeoutError

    monkeypatch.setattr(worker, "publish", broker_unavailable)
    try:
        with pytest.raises(TimeoutError):
            worker.handle_record(record, None)
        with TestingSessionLocal() as db:
            assert db.get(FinancialDeliveryFailure, key).dead_lettered_at is None

        sent = []
        monkeypatch.setattr(worker, "publish", lambda *args: sent.append(args))
        assert worker.handle_record(record, None)
        assert worker.handle_record(record, None)
        assert len(sent) == 1
        assert sent[0][1] == worker.DEAD_LETTER_TOPIC
        with TestingSessionLocal() as db:
            assert db.get(FinancialDeliveryFailure, key).dead_lettered_at is not None
    finally:
        with TestingSessionLocal.begin() as db:
            db.execute(delete(FinancialDeliveryFailure).where(FinancialDeliveryFailure.topic == topic))


def test_concurrent_consumer_claim_has_one_effect():
    group = 2080000000 + uuid4().int % 100000
    try:
        with TestingSessionLocal.begin() as db:
            event = record_financial_event(db, group, "expense.created", 1)

        def apply():
            with TestingSessionLocal.begin() as db:
                return consume_event(db, "concurrent-test", event)

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: apply(), range(2)))
        assert sorted(results) == [False, True]
        with TestingSessionLocal() as db:
            assert db.get(ReconciliationTrigger, group).sequence == 1
    finally:
        with TestingSessionLocal.begin() as db:
            for model in (FinancialInbox, ReconciliationTrigger, FinancialOutbox, FinancialEventSequence):
                db.execute(delete(model).where(model.group_id == group))


def test_relay_retries_then_acknowledges(monkeypatch):
    group = 2070000000 + uuid4().int % 100000
    monkeypatch.setattr(worker, "SessionLocal", TestingSessionLocal)
    try:
        with TestingSessionLocal.begin() as db:
            event = record_financial_event(db, group, "expense.created", 1)
            db.flush()
            db.execute(update(FinancialOutbox).where(
                FinancialOutbox.event_id == event.event_id,
            ).values(available_at=datetime(1999, 1, 1, tzinfo=timezone.utc)))

        def dropped_ack(*args):
            raise TimeoutError

        monkeypatch.setattr(worker, "publish", dropped_ack)
        with pytest.raises(TimeoutError):
            worker.relay_once(None)
        with TestingSessionLocal.begin() as db:
            item = db.get(FinancialOutbox, event.event_id)
            assert item.published_at is None
            assert item.claim_token is None
            assert item.attempts == 1
            item.available_at = datetime(1999, 1, 1, tzinfo=timezone.utc)

        sent = []
        monkeypatch.setattr(worker, "publish", lambda *args: sent.append(args))
        assert worker.relay_once(None)
        assert sent[0][3]["event_id"] == str(event.event_id)
        with TestingSessionLocal() as db:
            item = db.get(FinancialOutbox, event.event_id)
            assert item.published_at is not None
            assert item.attempts == 2
    finally:
        with TestingSessionLocal.begin() as db:
            db.execute(delete(FinancialOutbox).where(FinancialOutbox.group_id == group))
            db.execute(delete(FinancialEventSequence).where(FinancialEventSequence.group_id == group))


def test_real_worker_replay_after_database_commit_before_offset_commit(monkeypatch):
    bootstrap = os.getenv("TEST_KAFKA_BOOTSTRAP_SERVERS")
    if not bootstrap:
        pytest.skip("Set TEST_KAFKA_BOOTSTRAP_SERVERS for real Kafka coverage")

    from kafka import KafkaConsumer, KafkaProducer, TopicPartition
    from kafka.admin import KafkaAdminClient, NewTopic
    from kafka.structs import OffsetAndMetadata

    suffix = uuid4().hex
    group = 2060000000 + uuid4().int % 100000
    topic = f"ledgersplit.test.{suffix}"
    consumer_name = f"test-{suffix}"
    dead_letter_topic = f"{topic}.dead-letter"
    monkeypatch.setattr(worker, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(worker, "TOPIC", topic)
    monkeypatch.setattr(worker, "CONSUMER", consumer_name)
    monkeypatch.setattr(worker, "DEAD_LETTER_TOPIC", dead_letter_topic)

    def connect():
        return KafkaConsumer(
            topic, bootstrap_servers=bootstrap, group_id=consumer_name,
            auto_offset_reset="earliest", enable_auto_commit=False, consumer_timeout_ms=12000,
        )

    try:
        with TestingSessionLocal.begin() as db:
            event = record_financial_event(db, group, "expense.created", 1)
            db.flush()
            db.get(FinancialOutbox, event.event_id).available_at = datetime(1999, 1, 1, tzinfo=timezone.utc)
        with closing(KafkaAdminClient(bootstrap_servers=bootstrap)) as admin:
            admin.create_topics([
                NewTopic(name, 1, 1, topic_configs={"retention.ms": "3600000"})
                for name in (topic, dead_letter_topic)
            ])

        def crash_before_outbox_mark(*args, **kwargs):
            raise RuntimeError("broker acknowledged before relay crashed")

        with closing(KafkaProducer(bootstrap_servers=bootstrap, acks="all")) as producer:
            with monkeypatch.context() as crash:
                crash.setattr(worker, "finish_claim", crash_before_outbox_mark)
                with pytest.raises(RuntimeError, match="broker acknowledged"):
                    worker.relay_once(producer)
            with TestingSessionLocal.begin() as db:
                item = db.get(FinancialOutbox, event.event_id)
                assert item.published_at is None
                item.lease_until = func.now()
            assert worker.relay_once(producer)

        with closing(connect()) as consumer:
            source = next(consumer)
            assert worker.handle_record(source, None)
            # Close before acknowledging the offset, as a crashed worker would.
        with closing(connect()) as consumer:
            duplicate = next(consumer)
            assert duplicate.offset == source.offset
            assert worker.handle_record(duplicate, None)
            partition = TopicPartition(topic, duplicate.partition)
            consumer.commit({partition: OffsetAndMetadata(duplicate.offset + 1, "", -1)})
            assert consumer.committed(partition) == duplicate.offset + 1
            relay_duplicate = next(consumer)
            assert relay_duplicate.offset == duplicate.offset + 1
            assert worker.handle_record(relay_duplicate, None)
            worker.replay(bootstrap, group)
            replayed = next(consumer)
            assert replayed.value == source.value
            assert worker.handle_record(replayed, None)
            with closing(KafkaProducer(bootstrap_servers=bootstrap, acks="all")) as producer:
                producer.send(topic, key=b"invalid", value=b"malformed synthetic input").get(timeout=10)
                assert worker.handle_record(next(consumer), producer)
        with closing(KafkaConsumer(
            dead_letter_topic, bootstrap_servers=bootstrap, auto_offset_reset="earliest",
            enable_auto_commit=False, consumer_timeout_ms=12000,
        )) as dead_letters:
            failure = json.loads(next(dead_letters).value)
            assert failure == {
                "event_id": None, "reason": "ValidationError", "source": f"{topic}:0:3",
            }
        with TestingSessionLocal() as db:
            assert db.get(FinancialInbox, (consumer_name, event.event_id)) is not None
            assert db.get(ReconciliationTrigger, group).sequence == 1
    finally:
        with TestingSessionLocal.begin() as db:
            db.execute(delete(FinancialDeliveryFailure).where(FinancialDeliveryFailure.topic == topic))
            for model in (FinancialInbox, ReconciliationTrigger, FinancialOutbox, FinancialEventSequence):
                db.execute(delete(model).where(model.group_id == group))
