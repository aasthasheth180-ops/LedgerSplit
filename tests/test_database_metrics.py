import pytest

from contextlib import ExitStack

from sqlalchemy import create_engine, text
from sqlalchemy.pool import QueuePool
from sqlalchemy.exc import TimeoutError

from prometheus_client import CollectorRegistry

from app.core.database_metrics import DatabasePoolCollector


@pytest.fixture
def monitored_pool():
    engine = create_engine(
        "sqlite://",
        poolclass=QueuePool,
        pool_size=2,
        max_overflow=1,
        pool_timeout=0.1,
    )

    registry = CollectorRegistry()

    registry.register(
        DatabasePoolCollector(
            engine,
            max_overflow=1,
        )
    )

    try:
        yield engine, registry

    finally:
        engine.dispose()


def metric(registry, name):
    return registry.get_sample_value(
        f"ledgersplit_db_pool_{name}"
    )


def test_initial_pool_size(monitored_pool):
    engine, registry = monitored_pool

    assert metric(registry, "size") == 2


def test_initial_pool_is_empty(monitored_pool):
    engine, registry = monitored_pool

    assert metric(registry, "checked_out") == 0
    assert metric(registry, "checked_in") == 0
    assert metric(registry, "overflow") == 0


def test_maximum_capacity(monitored_pool):
    engine, registry = monitored_pool

    assert metric(registry, "max_capacity") == 3


def test_connection_checkout(monitored_pool):
    engine, registry = monitored_pool

    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))

        assert metric(registry, "checked_out") == 1
        assert metric(registry, "checked_in") == 0


def test_connection_release(monitored_pool):
    engine, registry = monitored_pool

    with engine.connect():
        assert metric(registry, "checked_out") == 1

    assert metric(registry, "checked_out") == 0
    assert metric(registry, "checked_in") == 1


def test_pool_utilization(monitored_pool):
    engine, registry = monitored_pool

    with engine.connect():
        assert metric(
            registry,
            "utilization_percent",
        ) == pytest.approx(100 / 3)


def test_base_pool_capacity(monitored_pool):
    engine, registry = monitored_pool

    with ExitStack() as stack:
        for _ in range(2):
            stack.enter_context(engine.connect())

        assert metric(registry, "checked_out") == 2
        assert metric(registry, "overflow") == 0

        assert metric(
            registry,
            "utilization_percent",
        ) == pytest.approx(200 / 3)


def test_overflow_connection(monitored_pool):
    engine, registry = monitored_pool

    with ExitStack() as stack:
        for _ in range(3):
            stack.enter_context(engine.connect())

        assert metric(registry, "checked_out") == 3
        assert metric(registry, "overflow") == 1


def test_full_pool_saturation(monitored_pool):
    engine, registry = monitored_pool

    with ExitStack() as stack:
        for _ in range(3):
            stack.enter_context(engine.connect())

        assert metric(
            registry,
            "utilization_percent",
        ) == 100.0


def test_connection_timeout_when_saturated(monitored_pool):
    engine, registry = monitored_pool

    with ExitStack() as stack:
        for _ in range(3):
            stack.enter_context(engine.connect())

        with pytest.raises(TimeoutError):
            with engine.connect():
                pass

        assert metric(registry, "checked_out") == 3


def test_pool_recovers_after_saturation(monitored_pool):
    engine, registry = monitored_pool

    with ExitStack() as stack:
        for _ in range(3):
            stack.enter_context(engine.connect())

        with pytest.raises(TimeoutError):
            with engine.connect():
                pass

    assert metric(registry, "checked_out") == 0
    assert metric(registry, "checked_in") == 2
    assert metric(registry, "overflow") == 0
    assert metric(registry, "utilization_percent") == 0

    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT 1")
        ).scalar()

        assert result == 1


def test_connection_released_after_exception(monitored_pool):
    engine, registry = monitored_pool

    with pytest.raises(RuntimeError):
        with engine.connect():
            raise RuntimeError("Simulated failure")

    assert metric(registry, "checked_out") == 0
    assert metric(registry, "checked_in") == 1