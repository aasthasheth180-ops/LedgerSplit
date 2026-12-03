import signal
from unittest.mock import Mock

from app.core import worker_lifecycle
from app.core.worker_lifecycle import WorkerLifecycle


def test_worker_scrape_reports_heartbeat_without_labels(monkeypatch, tmp_path):
    monkeypatch.setenv("WORKER_HEARTBEAT_PATH", str(tmp_path / "heartbeat"))
    monkeypatch.setenv("WORKER_METRICS_PORT", "9101")
    registries = []

    def capture_server(port, *, addr, registry):
        assert (port, addr) == (9101, "0.0.0.0")
        registries.append(registry)

    monkeypatch.setattr(worker_lifecycle, "start_http_server", capture_server)
    lifecycle = WorkerLifecycle()
    sample = "ledgersplit_worker_heartbeat_healthy"
    assert registries[0].get_sample_value(sample) == 0
    lifecycle.mark_progress()
    assert registries[0].get_sample_value(sample) == 1


def test_worker_initially_running():
    lifecycle = WorkerLifecycle()

    assert lifecycle.stopping is False


def test_worker_stop_requested():
    lifecycle = WorkerLifecycle()

    lifecycle.request_stop()

    assert lifecycle.stopping is True


def test_worker_repeated_stop_is_safe():
    lifecycle = WorkerLifecycle()

    lifecycle.request_stop()
    lifecycle.request_stop()

    assert lifecycle.stopping is True


def test_worker_wait_without_stop():
    lifecycle = WorkerLifecycle()

    assert lifecycle.wait(0) is False


def test_worker_wait_after_stop():
    lifecycle = WorkerLifecycle()
    lifecycle.request_stop()

    assert lifecycle.wait(60) is True


def test_worker_installs_signal_handlers(monkeypatch):
    lifecycle = WorkerLifecycle()
    register = Mock()

    monkeypatch.setattr(signal, "signal", register)

    lifecycle.install_signal_handlers()

    assert register.call_count == 2

    register.assert_any_call(
        signal.SIGTERM,
        lifecycle.request_stop,
    )

    register.assert_any_call(
        signal.SIGINT,
        lifecycle.request_stop,
    )


def test_worker_handles_termination_signal():
    lifecycle = WorkerLifecycle()

    lifecycle.request_stop(signal.SIGTERM, None)

    assert lifecycle.stopping is True


def test_reminder_worker_graceful_shutdown(monkeypatch):
    from app import reminder_worker

    lifecycle = WorkerLifecycle()
    session = Mock()
    session_context = Mock()
    session_context.__enter__ = Mock(return_value=session)
    session_context.__exit__ = Mock(return_value=False)

    generate = Mock(
        side_effect=lambda db: lifecycle.request_stop()
    )
    dispose = Mock()

    monkeypatch.setattr(
        reminder_worker,
        "WorkerLifecycle",
        lambda: lifecycle,
    )
    monkeypatch.setattr(
        lifecycle,
        "install_signal_handlers",
        Mock(),
    )
    monkeypatch.setattr(
        reminder_worker,
        "SessionLocal",
        lambda: session_context,
    )
    monkeypatch.setattr(
        reminder_worker,
        "generate_reminders",
        generate,
    )
    monkeypatch.setattr(
        reminder_worker.engine,
        "dispose",
        dispose,
    )

    reminder_worker.main()

    generate.assert_called_once_with(session)
    session_context.__exit__.assert_called_once()
    dispose.assert_called_once()


def test_reminder_worker_cleanup_after_failure(monkeypatch):
    from app import reminder_worker

    lifecycle = WorkerLifecycle()

    def fail_session():
        lifecycle.request_stop()
        raise RuntimeError("Simulated database failure")

    dispose = Mock()

    monkeypatch.setattr(
        reminder_worker,
        "WorkerLifecycle",
        lambda: lifecycle,
    )
    monkeypatch.setattr(
        lifecycle,
        "install_signal_handlers",
        Mock(),
    )
    monkeypatch.setattr(
        reminder_worker,
        "SessionLocal",
        fail_session,
    )
    monkeypatch.setattr(
        reminder_worker.engine,
        "dispose",
        dispose,
    )

    reminder_worker.main()

    assert lifecycle.stopping is True
    dispose.assert_called_once()


def test_reminder_worker_does_not_start_after_stop(monkeypatch):
    from app import reminder_worker

    lifecycle = WorkerLifecycle()
    lifecycle.request_stop()

    session_factory = Mock()
    dispose = Mock()

    monkeypatch.setattr(
        reminder_worker,
        "WorkerLifecycle",
        lambda: lifecycle,
    )
    monkeypatch.setattr(
        lifecycle,
        "install_signal_handlers",
        Mock(),
    )
    monkeypatch.setattr(
        reminder_worker,
        "SessionLocal",
        session_factory,
    )
    monkeypatch.setattr(
        reminder_worker.engine,
        "dispose",
        dispose,
    )

    reminder_worker.main()

    session_factory.assert_not_called()
    dispose.assert_called_once()

def test_document_worker_graceful_shutdown(monkeypatch):
    from app import document_worker
    from unittest.mock import MagicMock

    lifecycle = WorkerLifecycle()
    session = MagicMock()
    session_factory = MagicMock()
    session_factory.begin.return_value.__enter__.return_value = session

    provider = Mock()
    expire = Mock()
    dispose = Mock()

    def process(db, ocr):
        lifecycle.request_stop()
        return True

    process_mock = Mock(side_effect=process)

    monkeypatch.setattr(
        document_worker, "WorkerLifecycle", lambda: lifecycle
    )
    monkeypatch.setattr(
        lifecycle, "install_signal_handlers", Mock()
    )
    monkeypatch.setattr(
        document_worker, "SessionLocal", session_factory
    )
    monkeypatch.setattr(
        document_worker, "TesseractOCR", Mock(return_value=provider)
    )
    monkeypatch.setattr(
        document_worker, "expire_documents", expire
    )
    monkeypatch.setattr(
        document_worker, "process_next", process_mock
    )
    monkeypatch.setattr(
        document_worker.engine, "dispose", dispose
    )

    document_worker.main()

    expire.assert_called_once_with(session)
    process_mock.assert_called_once_with(session, provider)

    assert session_factory.begin.call_count == 2
    assert (
        session_factory.begin.return_value.__exit__.call_count == 2
    )

    dispose.assert_called_once()


def test_document_worker_stops_after_cleanup(monkeypatch):
    from app import document_worker
    from unittest.mock import MagicMock

    lifecycle = WorkerLifecycle()
    session_factory = MagicMock()

    expire = Mock(
        side_effect=lambda db: lifecycle.request_stop()
    )

    process = Mock()
    dispose = Mock()

    monkeypatch.setattr(
        document_worker, "WorkerLifecycle", lambda: lifecycle
    )
    monkeypatch.setattr(
        lifecycle, "install_signal_handlers", Mock()
    )
    monkeypatch.setattr(
        document_worker, "SessionLocal", session_factory
    )
    monkeypatch.setattr(
        document_worker, "TesseractOCR", Mock()
    )
    monkeypatch.setattr(
        document_worker, "expire_documents", expire
    )
    monkeypatch.setattr(
        document_worker, "process_next", process
    )
    monkeypatch.setattr(
        document_worker.engine, "dispose", dispose
    )

    document_worker.main()

    expire.assert_called_once()
    process.assert_not_called()
    session_factory.begin.assert_called_once()
    dispose.assert_called_once()


def test_document_worker_cleanup_after_failure(monkeypatch):
    from app import document_worker
    from unittest.mock import MagicMock

    lifecycle = WorkerLifecycle()
    session_factory = MagicMock()
    dispose = Mock()

    def fail_processing(db, provider):
        lifecycle.request_stop()
        raise RuntimeError("Simulated OCR failure")

    process = Mock(side_effect=fail_processing)

    monkeypatch.setattr(
        document_worker, "WorkerLifecycle", lambda: lifecycle
    )
    monkeypatch.setattr(
        lifecycle, "install_signal_handlers", Mock()
    )
    monkeypatch.setattr(
        document_worker, "SessionLocal", session_factory
    )
    monkeypatch.setattr(
        document_worker, "TesseractOCR", Mock()
    )
    monkeypatch.setattr(
        document_worker, "expire_documents", Mock()
    )
    monkeypatch.setattr(
        document_worker, "process_next", process
    )
    monkeypatch.setattr(
        document_worker.engine, "dispose", dispose
    )

    document_worker.main()

    process.assert_called_once()

    exit_args = (
        session_factory.begin.return_value.__exit__.call_args.args
    )

    assert exit_args[0] is RuntimeError
    dispose.assert_called_once()

def test_reconciliation_worker_graceful_shutdown(monkeypatch):
    from app import financial_reconciliation_worker as worker

    lifecycle = WorkerLifecycle()
    dispose = Mock()

    def stop_sweep(*, scheduled, lifecycle):
        lifecycle.request_stop()

    sweep_mock = Mock(side_effect=stop_sweep)

    monkeypatch.setattr(
        "sys.argv", ["financial_reconciliation_worker"]
    )
    monkeypatch.setattr(
        worker, "WorkerLifecycle", lambda: lifecycle
    )
    monkeypatch.setattr(
        lifecycle, "install_signal_handlers", Mock()
    )
    monkeypatch.setattr(worker, "sweep", sweep_mock)
    monkeypatch.setattr(worker.engine, "dispose", dispose)

    worker.main()

    sweep_mock.assert_called_once_with(
        scheduled=True,
        lifecycle=lifecycle,
    )

    dispose.assert_called_once()


def test_reconciliation_worker_stops_between_groups(monkeypatch):
    from app import financial_reconciliation_worker as worker
    from unittest.mock import MagicMock

    lifecycle = WorkerLifecycle()

    session = MagicMock()
    session.scalars.return_value = [1, 2, 3]

    session_factory = MagicMock()
    session_factory.return_value.__enter__.return_value = session

    def reconcile(group_id):
        lifecycle.request_stop()
        return True

    reconcile_mock = Mock(side_effect=reconcile)

    monkeypatch.setattr(
        worker, "SessionLocal", session_factory
    )
    monkeypatch.setattr(
        worker, "reconcile_group", reconcile_mock
    )

    worker.sweep(
        scheduled=True,
        lifecycle=lifecycle,
    )

    reconcile_mock.assert_called_once_with(1)

    session_factory.return_value.__exit__.assert_called_once()


def test_reconciliation_worker_skips_sweep_after_stop(monkeypatch):
    from app import financial_reconciliation_worker as worker

    lifecycle = WorkerLifecycle()
    lifecycle.request_stop()

    session_factory = Mock()
    reconcile = Mock()

    monkeypatch.setattr(
        worker, "SessionLocal", session_factory
    )
    monkeypatch.setattr(
        worker, "reconcile_group", reconcile
    )

    worker.sweep(
        scheduled=True,
        lifecycle=lifecycle,
    )

    session_factory.assert_not_called()
    reconcile.assert_not_called()


def test_reconciliation_worker_cleanup_after_failure(monkeypatch):
    from app import financial_reconciliation_worker as worker

    lifecycle = WorkerLifecycle()
    dispose = Mock()

    def fail_sweep(**kwargs):
        lifecycle.request_stop()
        raise RuntimeError("Simulated reconciliation failure")

    monkeypatch.setattr(
        "sys.argv", ["financial_reconciliation_worker"]
    )
    monkeypatch.setattr(
        worker, "WorkerLifecycle", lambda: lifecycle
    )
    monkeypatch.setattr(
        lifecycle, "install_signal_handlers", Mock()
    )
    monkeypatch.setattr(
        worker, "sweep", Mock(side_effect=fail_sweep)
    )
    monkeypatch.setattr(
        worker.engine, "dispose", dispose
    )

    worker.main()

    assert lifecycle.stopping is True
    dispose.assert_called_once()


def test_kafka_relay_finishes_current_cycle(monkeypatch):
    from app import financial_event_worker as worker

    lifecycle = WorkerLifecycle()
    producer = Mock()

    def relay_once(producer):
        lifecycle.request_stop()
        return True

    relay_mock = Mock(side_effect=relay_once)

    monkeypatch.setattr(
        worker, "relay_once", relay_mock
    )

    worker.relay_forever(producer, lifecycle)

    relay_mock.assert_called_once_with(producer)


def test_kafka_relay_does_not_claim_after_stop(monkeypatch):
    from app import financial_event_worker as worker

    lifecycle = WorkerLifecycle()
    lifecycle.request_stop()

    relay_mock = Mock()

    monkeypatch.setattr(
        worker, "relay_once", relay_mock
    )

    worker.relay_forever(Mock(), lifecycle)

    relay_mock.assert_not_called()


def test_kafka_relay_handles_failure_during_shutdown(monkeypatch):
    from app import financial_event_worker as worker

    lifecycle = WorkerLifecycle()
    producer = Mock()

    def fail_relay(producer):
        lifecycle.request_stop()
        raise RuntimeError("Simulated Kafka failure")

    relay_mock = Mock(side_effect=fail_relay)
    log_mock = Mock()

    monkeypatch.setattr(
        worker, "relay_once", relay_mock
    )
    monkeypatch.setattr(
        worker, "log_failure", log_mock
    )

    worker.relay_forever(producer, lifecycle)

    relay_mock.assert_called_once_with(producer)

    log_mock.assert_called_once_with(
        "financial_relay",
        "RuntimeError",
    )


def test_kafka_relay_closes_producer_on_shutdown(monkeypatch):
    from app import financial_event_worker as worker

    lifecycle = WorkerLifecycle()
    producer = Mock()
    dispose = Mock()

    def stop_relay(producer, lifecycle):
        lifecycle.request_stop()

    relay_mock = Mock(side_effect=stop_relay)

    monkeypatch.setattr(
        "sys.argv",
        ["financial_event_worker", "relay"],
    )

    monkeypatch.setenv(
        "KAFKA_BOOTSTRAP_SERVERS",
        "localhost:9092",
    )

    monkeypatch.setattr(
        worker, "WorkerLifecycle", lambda: lifecycle
    )

    monkeypatch.setattr(
        lifecycle, "install_signal_handlers", Mock()
    )

    monkeypatch.setattr(
        worker,
        "KafkaProducer",
        Mock(return_value=producer),
    )

    monkeypatch.setattr(
        worker, "relay_forever", relay_mock
    )

    monkeypatch.setattr(
        worker.engine, "dispose", dispose
    )

    worker.main()

    relay_mock.assert_called_once_with(
        producer, lifecycle
    )

    producer.close.assert_called_once()
    dispose.assert_called_once()

def test_kafka_consumer_stops_when_idle(monkeypatch):
    from app import financial_event_worker as worker

    lifecycle = WorkerLifecycle()
    consumer = Mock()

    def poll(**kwargs):
        lifecycle.request_stop()
        return {}

    consumer.poll.side_effect = poll

    monkeypatch.setattr(
        worker,
        "KafkaConsumer",
        Mock(return_value=consumer),
    )

    worker.consume_forever(
        "localhost:9092",
        Mock(),
        lifecycle,
    )

    consumer.poll.assert_called_once_with(
        timeout_ms=1000,
        max_records=1,
    )

    consumer.commit.assert_not_called()
    consumer.close.assert_called_once()


def test_kafka_consumer_commits_completed_record_on_stop(
    monkeypatch,
):
    from app import financial_event_worker as worker

    lifecycle = WorkerLifecycle()
    consumer = Mock()
    producer = Mock()

    partition = worker.TopicPartition(worker.TOPIC, 0)

    record = Mock()
    record.offset = 7

    consumer.poll.return_value = {
        partition: [record]
    }

    def handle(record, producer):
        lifecycle.request_stop()
        return True

    handler = Mock(side_effect=handle)

    monkeypatch.setattr(
        worker,
        "KafkaConsumer",
        Mock(return_value=consumer),
    )

    monkeypatch.setattr(
        worker,
        "handle_record",
        handler,
    )

    worker.consume_forever(
        "localhost:9092",
        producer,
        lifecycle,
    )

    handler.assert_called_once_with(record, producer)

    consumer.commit.assert_called_once_with({
        partition: worker.OffsetAndMetadata(
            8, "", -1
        )
    })

    consumer.seek.assert_not_called()
    consumer.close.assert_called_once()


def test_kafka_consumer_does_not_commit_failed_record(
    monkeypatch,
):
    from app import financial_event_worker as worker

    lifecycle = WorkerLifecycle()
    consumer = Mock()

    partition = worker.TopicPartition(worker.TOPIC, 0)

    record = Mock()
    record.offset = 7

    consumer.poll.return_value = {
        partition: [record]
    }

    def handle(record, producer):
        lifecycle.request_stop()
        return False

    monkeypatch.setattr(
        worker,
        "KafkaConsumer",
        Mock(return_value=consumer),
    )

    monkeypatch.setattr(
        worker,
        "handle_record",
        Mock(side_effect=handle),
    )

    worker.consume_forever(
        "localhost:9092",
        Mock(),
        lifecycle,
    )

    consumer.commit.assert_not_called()

    consumer.seek.assert_called_once_with(
        partition, 7
    )

    consumer.close.assert_called_once()


def test_kafka_consumer_closes_after_processing_error(
    monkeypatch,
):
    import pytest
    from app import financial_event_worker as worker

    lifecycle = WorkerLifecycle()
    consumer = Mock()

    partition = worker.TopicPartition(worker.TOPIC, 0)

    record = Mock()
    record.offset = 7

    consumer.poll.return_value = {
        partition: [record]
    }

    monkeypatch.setattr(
        worker,
        "KafkaConsumer",
        Mock(return_value=consumer),
    )

    monkeypatch.setattr(
        worker,
        "handle_record",
        Mock(
            side_effect=RuntimeError(
                "Simulated database failure"
            )
        ),
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated database failure",
    ):
        worker.consume_forever(
            "localhost:9092",
            Mock(),
            lifecycle,
        )

    consumer.commit.assert_not_called()
    consumer.close.assert_called_once()


def test_kafka_consumer_skips_record_after_stop(
    monkeypatch,
):
    from app import financial_event_worker as worker

    lifecycle = WorkerLifecycle()
    consumer = Mock()

    partition = worker.TopicPartition(worker.TOPIC, 0)

    def poll(**kwargs):
        lifecycle.request_stop()
        return {partition: [Mock()]}

    consumer.poll.side_effect = poll

    handler = Mock()

    monkeypatch.setattr(
        worker,
        "KafkaConsumer",
        Mock(return_value=consumer),
    )

    monkeypatch.setattr(
        worker,
        "handle_record",
        handler,
    )

    worker.consume_forever(
        "localhost:9092",
        Mock(),
        lifecycle,
    )

    handler.assert_not_called()
    consumer.commit.assert_not_called()
    consumer.close.assert_called_once()


def test_worker_wait_stops_during_sleep(monkeypatch):
    from app.core import worker_lifecycle

    lifecycle = WorkerLifecycle()

    def stop_during_sleep(seconds):
        lifecycle.request_stop()

    sleep_mock = Mock(side_effect=stop_during_sleep)

    monkeypatch.setattr(
        worker_lifecycle.time,
        "sleep",
        sleep_mock,
    )

    assert lifecycle.wait(60) is True

    sleep_mock.assert_called_once()

    assert sleep_mock.call_args.args[0] <= 0.1


def test_worker_wait_negative_timeout():
    lifecycle = WorkerLifecycle()

    assert lifecycle.wait(-1) is False


def test_worker_wait_does_not_sleep_after_stop(monkeypatch):
    from app.core import worker_lifecycle

    lifecycle = WorkerLifecycle()
    lifecycle.request_stop()

    sleep_mock = Mock()

    monkeypatch.setattr(
        worker_lifecycle.time,
        "sleep",
        sleep_mock,
    )

    assert lifecycle.wait(60) is True

    sleep_mock.assert_not_called()


def test_worker_receives_real_signal():
    import signal

    lifecycle = WorkerLifecycle()

    previous_handler = signal.getsignal(signal.SIGINT)

    try:
        signal.signal(
            signal.SIGINT,
            lifecycle.request_stop,
        )

        signal.raise_signal(signal.SIGINT)

        assert lifecycle.stopping is True

    finally:
        signal.signal(
            signal.SIGINT,
            previous_handler,
        )


def test_reminder_worker_reports_progress(monkeypatch):
    from app import reminder_worker
    from unittest.mock import MagicMock

    lifecycle = WorkerLifecycle()
    heartbeat = Mock()

    monkeypatch.setattr(
        lifecycle, "mark_progress", heartbeat
    )
    monkeypatch.setattr(
        lifecycle, "install_signal_handlers", Mock()
    )
    monkeypatch.setattr(
        reminder_worker,
        "WorkerLifecycle",
        lambda: lifecycle,
    )
    monkeypatch.setattr(
        reminder_worker, "SessionLocal", MagicMock()
    )
    monkeypatch.setattr(
        reminder_worker,
        "generate_reminders",
        Mock(side_effect=lambda db: lifecycle.request_stop()),
    )
    monkeypatch.setattr(
        reminder_worker.engine, "dispose", Mock()
    )

    reminder_worker.main()

    heartbeat.assert_called_once()


def test_kafka_relay_reports_progress(monkeypatch):
    from app import financial_event_worker as worker

    lifecycle = WorkerLifecycle()
    heartbeat = Mock()

    def relay_once(producer):
        lifecycle.request_stop()
        return True

    monkeypatch.setattr(
        lifecycle, "mark_progress", heartbeat
    )
    monkeypatch.setattr(
        worker, "relay_once", Mock(side_effect=relay_once)
    )

    worker.relay_forever(Mock(), lifecycle)

    heartbeat.assert_called_once()


def test_kafka_consumer_reports_idle_progress(monkeypatch):
    from app import financial_event_worker as worker

    lifecycle = WorkerLifecycle()
    consumer = Mock()
    heartbeat = Mock(side_effect=lifecycle.request_stop)

    consumer.poll.return_value = {}

    monkeypatch.setattr(
        lifecycle, "mark_progress", heartbeat
    )
    monkeypatch.setattr(
        worker,
        "KafkaConsumer",
        Mock(return_value=consumer),
    )

    worker.consume_forever(
        "localhost:9092",
        Mock(),
        lifecycle,
    )

    heartbeat.assert_called_once()
    consumer.commit.assert_not_called()
    consumer.close.assert_called_once()

def test_document_worker_reports_progress(monkeypatch):
    from app import document_worker as worker
    from unittest.mock import MagicMock

    lifecycle = WorkerLifecycle()
    heartbeat = Mock()

    def process(db, provider):
        lifecycle.request_stop()
        return True

    monkeypatch.setattr(
        lifecycle, "mark_progress", heartbeat
    )
    monkeypatch.setattr(
        lifecycle, "install_signal_handlers", Mock()
    )
    monkeypatch.setattr(
        worker, "WorkerLifecycle", lambda: lifecycle
    )
    monkeypatch.setattr(
        worker, "SessionLocal", MagicMock()
    )
    monkeypatch.setattr(worker, "TesseractOCR", Mock())
    monkeypatch.setattr(worker, "expire_documents", Mock())
    monkeypatch.setattr(
        worker, "process_next", Mock(side_effect=process)
    )
    monkeypatch.setattr(worker.engine, "dispose", Mock())

    worker.main()

    heartbeat.assert_called_once()


def test_reconciliation_worker_reports_progress(monkeypatch):
    from app import financial_reconciliation_worker as worker
    from unittest.mock import MagicMock

    lifecycle = WorkerLifecycle()
    heartbeat = Mock()

    session = MagicMock()
    session.scalars.return_value = [1]

    session_factory = MagicMock()
    session_factory.return_value.__enter__.return_value = session

    def reconcile(group_id):
        lifecycle.request_stop()
        return True

    monkeypatch.setattr(
        lifecycle, "mark_progress", heartbeat
    )
    monkeypatch.setattr(
        worker, "SessionLocal", session_factory
    )
    monkeypatch.setattr(
        worker, "reconcile_group", Mock(side_effect=reconcile)
    )

    worker.sweep(
        scheduled=True,
        lifecycle=lifecycle,
    )

    assert heartbeat.call_count == 2
