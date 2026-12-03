import argparse
from contextlib import closing
import json
import logging
import os
import time

from kafka import KafkaConsumer, KafkaProducer, TopicPartition
from kafka.admin import KafkaAdminClient, NewTopic
from kafka.errors import TopicAlreadyExistsError
from kafka.structs import OffsetAndMetadata
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.core.worker_lifecycle import WorkerLifecycle
from app.db.database import SessionLocal, engine
from app.models.financial_event import FinancialDeliveryFailure, FinancialOutbox
from app.services.financial_delivery_service import (
    EventConflict, SequenceGap, backoff, claim_next, consume_event, finish_claim,
)
from app.services.financial_event_service import FinancialEvent

LOGGER = logging.getLogger(__name__)
TOPIC = "ledgersplit.financial.v1"
DEAD_LETTER_TOPIC = "ledgersplit.financial.dead-letter.v1"
CONSUMER = "reconciliation"
MAX_DELIVERY_ATTEMPTS = 4


def publish(producer, topic, key, value):
    producer.send(topic, key=key, value=json.dumps(value).encode("utf-8")).get(timeout=10)


def log_failure(operation, reason, correlation_id=None):
    fields = {"operation": operation, "error_type": reason}
    if correlation_id is not None:
        fields["request_id"] = correlation_id.hex
    LOGGER.warning(json.dumps(fields))


def relay_once(producer):
    with SessionLocal.begin() as db:
        claim = claim_next(db)
    if claim is None:
        return False
    acknowledged = False
    try:
        publish(producer, TOPIC, str(claim.envelope["group_id"]).encode(), claim.envelope)
        acknowledged = True
    finally:
        with SessionLocal.begin() as db:
            finish_claim(db, claim, acknowledged=acknowledged)
    return True

def relay_forever(producer, lifecycle):
    while not lifecycle.stopping:
        try:
            worked = relay_once(producer)
            lifecycle.mark_progress()

        except Exception as error:
            log_failure(
                "financial_relay",
                type(error).__name__,
            )
            worked = False

        if not worked:
            lifecycle.wait(1)

def record_failure(record, reason):
    key = (CONSUMER, record.topic, record.partition, record.offset)
    with SessionLocal.begin() as db:
        statement = insert(FinancialDeliveryFailure).values(
            consumer=key[0], topic=key[1], partition=key[2], offset=key[3],
            reason=reason, attempts=1,
        )
        attempts = db.scalar(statement.on_conflict_do_update(
            index_elements=["consumer", "topic", "partition", "offset"],
            set_={"attempts": FinancialDeliveryFailure.attempts + 1, "reason": reason},
        ).returning(FinancialDeliveryFailure.attempts))
        already_sent = db.get(FinancialDeliveryFailure, key).dead_lettered_at is not None
    return key, attempts, already_sent


def handle_record(record, producer):
    event = None
    try:
        event = FinancialEvent.model_validate_json(record.value)
        if record.key != str(event.group_id).encode():
            raise EventConflict
        with SessionLocal.begin() as db:
            consume_event(db, CONSUMER, event)
        return True
    except (ValidationError, EventConflict, SequenceGap) as error:
        reason = type(error).__name__
    key, attempts, already_sent = record_failure(record, reason)
    if reason == "SequenceGap" and attempts < MAX_DELIVERY_ATTEMPTS:
        time.sleep(backoff(attempts))
        return False
    if not already_sent:
        identifier = f"{record.topic}:{record.partition}:{record.offset}"
        publish(producer, DEAD_LETTER_TOPIC, identifier.encode(), {
            "source": identifier, "reason": reason,
            "event_id": str(event.event_id) if event else None,
        })
        with SessionLocal.begin() as db:
            db.get(FinancialDeliveryFailure, key).dead_lettered_at = func.now()
    log_failure("financial_dead_letter", reason, event.correlation_id if event else None)
    return True

def consume_forever(bootstrap, producer, lifecycle=None):
    if lifecycle is None:
        lifecycle = WorkerLifecycle()

    with closing(
        KafkaConsumer(
            TOPIC,
            bootstrap_servers=bootstrap,
            group_id=CONSUMER,
            auto_offset_reset="earliest",
            enable_auto_commit=False,
            max_poll_records=1,
        )
    ) as consumer:

        while not lifecycle.stopping:
            records = consumer.poll(
                timeout_ms=1000,
                max_records=1,
            )

            for partition, messages in records.items():
                for record in messages:
                    if lifecycle.stopping:
                        return

                    # Commit only after the database
                    # effect or DLQ is durable.
                    if handle_record(record, producer):
                        consumer.commit({
                            partition: OffsetAndMetadata(
                                record.offset + 1,
                                "",
                                -1,
                            )
                        })

                    else:
                        consumer.seek(
                            partition,
                            record.offset,
                        )

            lifecycle.mark_progress()


def create_topics(bootstrap):
    with closing(KafkaAdminClient(bootstrap_servers=bootstrap)) as admin:
        for name in (TOPIC, DEAD_LETTER_TOPIC):
            try:
                admin.create_topics([NewTopic(name, 3, 1)])
            except TopicAlreadyExistsError:
                continue


def replay(bootstrap, group_id):
    # Call with relay and consumer stopped. Replays the retained stream in
    # sequence with original IDs, including messages already acknowledged.
    with closing(KafkaProducer(bootstrap_servers=bootstrap, acks="all", max_block_ms=10000)) as producer:
        with SessionLocal() as db:
            envelopes = db.scalars(
                select(FinancialOutbox.envelope).where(FinancialOutbox.group_id == group_id)
                .order_by(FinancialOutbox.sequence)
            ).all()
        for envelope in envelopes:
            publish(producer, TOPIC, str(group_id).encode(), envelope)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "mode",
        choices=("topics", "relay", "consumer", "replay"),
    )

    parser.add_argument("--group-id", type=int)
    args = parser.parse_args()

    bootstrap = os.environ["KAFKA_BOOTSTRAP_SERVERS"]

    if args.mode == "topics":
        create_topics(bootstrap)
        return

    if args.mode == "replay":
        if args.group_id is None or args.group_id <= 0:
            parser.error("replay requires a positive --group-id")

        replay(bootstrap, args.group_id)
        return

    logging.basicConfig(level=logging.WARNING)
    logging.getLogger("kafka").setLevel(logging.CRITICAL)

    lifecycle = WorkerLifecycle()
    lifecycle.install_signal_handlers()

    try:
        with closing(
            KafkaProducer(
                bootstrap_servers=bootstrap,
                acks="all",
                max_block_ms=10000,
                request_timeout_ms=8000,
                retries=0,
                max_in_flight_requests_per_connection=1,
            )
        ) as producer:

            if args.mode == "consumer":
                try:
                    consume_forever(
                        bootstrap,
                        producer,
                        lifecycle,
                    )

                except Exception as error:
                    log_failure(
                        "financial_consumer",
                        type(error).__name__,
                    )
                    raise SystemExit(1) from None

                return

            relay_forever(producer, lifecycle)

    finally:
        engine.dispose()

if __name__ == "__main__":
    main()
