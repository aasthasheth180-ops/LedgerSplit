from unittest.mock import MagicMock

from sqlalchemy.exc import OperationalError

from app.core.database_readiness import (
    DatabaseReadinessCollector,
)


def create_collector(monkeypatch):
    engine = MagicMock()

    monkeypatch.setattr(
        "app.core.database_readiness.create_engine",
        lambda *args, **kwargs: engine,
    )

    collector = DatabaseReadinessCollector()

    connection = (
        engine.connect.return_value
        .__enter__.return_value
    )

    return collector, engine, connection


def get_readiness(collector):
    metrics = list(collector.collect())

    assert len(metrics) == 1

    return metrics[0].samples[0].value


def test_database_available(monkeypatch):
    collector, engine, connection = create_collector(
        monkeypatch
    )

    assert get_readiness(collector) == 1

    connection.execute.assert_called_once()


def test_database_unavailable(monkeypatch):
    collector, engine, connection = create_collector(
        monkeypatch
    )

    engine.connect.side_effect = OperationalError(
        None,
        None,
        Exception("Database unavailable"),
    )

    assert get_readiness(collector) == 0


def test_database_query_failure(monkeypatch):
    collector, engine, connection = create_collector(
        monkeypatch
    )

    connection.execute.side_effect = RuntimeError(
        "Query failed"
    )

    assert get_readiness(collector) == 0


def test_database_recovery(monkeypatch):
    collector, engine, connection = create_collector(
        monkeypatch
    )

    engine.connect.side_effect = RuntimeError(
        "Database unavailable"
    )

    assert get_readiness(collector) == 0

    engine.connect.side_effect = None

    assert get_readiness(collector) == 1


def test_connection_released(monkeypatch):
    collector, engine, connection = create_collector(
        monkeypatch
    )

    assert get_readiness(collector) == 1

    engine.connect.return_value.__exit__.assert_called_once()


def test_sensitive_error_not_exposed(monkeypatch):
    collector, engine, connection = create_collector(
        monkeypatch
    )

    secret = "FAKE_DATABASE_PASSWORD_123"

    engine.connect.side_effect = RuntimeError(secret)

    metrics = list(collector.collect())

    assert secret not in str(metrics)
    assert metrics[0].samples[0].value == 0