from unittest.mock import MagicMock

import pytest

from app.core import redis_client


@pytest.fixture(autouse=True)
def reset_redis_client(monkeypatch):
    redis_client.close_redis()

    monkeypatch.setattr(
        redis_client.settings,
        "REDIS_ENABLED",
        True,
    )

    monkeypatch.setattr(
        redis_client.settings,
        "REDIS_URL",
        "redis://localhost:6379/0",
    )

    yield

    redis_client.close_redis()


@pytest.fixture
def mock_redis(monkeypatch):
    client = MagicMock()

    factory = MagicMock(return_value=client)

    monkeypatch.setattr(
        redis_client.Redis,
        "from_url",
        factory,
    )

    return client, factory


def test_client_not_initialized():
    assert redis_client.get_redis_client() is None


def test_disabled_redis(monkeypatch, mock_redis):
    client, factory = mock_redis

    monkeypatch.setattr(
        redis_client.settings,
        "REDIS_ENABLED",
        False,
    )

    assert redis_client.initialize_redis() is None
    assert redis_client.get_redis_client() is None

    factory.assert_not_called()


def test_initialize_redis(mock_redis):
    client, factory = mock_redis

    result = redis_client.initialize_redis()

    assert result is client
    assert redis_client.get_redis_client() is client

    factory.assert_called_once()


def test_repeated_initialization(mock_redis):
    client, factory = mock_redis

    first = redis_client.initialize_redis()
    second = redis_client.initialize_redis()

    assert first is second
    assert first is client

    factory.assert_called_once()


def test_connection_pool_configuration(mock_redis):
    client, factory = mock_redis

    redis_client.initialize_redis()

    args, kwargs = factory.call_args

    assert args[0] == redis_client.settings.REDIS_URL

    assert kwargs["socket_connect_timeout"] == (
        redis_client.settings.REDIS_CONNECT_TIMEOUT_SECONDS
    )

    assert kwargs["socket_timeout"] == (
        redis_client.settings.REDIS_SOCKET_TIMEOUT_SECONDS
    )

    assert kwargs["max_connections"] == (
        redis_client.settings.REDIS_MAX_CONNECTIONS
    )

    assert kwargs["decode_responses"] is True
    assert kwargs["health_check_interval"] == 30


def test_close_redis(mock_redis):
    client, factory = mock_redis

    redis_client.initialize_redis()
    redis_client.close_redis()

    client.close.assert_called_once()

    assert redis_client.get_redis_client() is None


def test_repeated_cleanup(mock_redis):
    client, factory = mock_redis

    redis_client.initialize_redis()

    redis_client.close_redis()
    redis_client.close_redis()

    client.close.assert_called_once()

    assert redis_client.get_redis_client() is None


def test_cleanup_after_close_failure(mock_redis):
    client, factory = mock_redis

    client.close.side_effect = RuntimeError(
        "Simulated cleanup failure"
    )

    redis_client.initialize_redis()

    with pytest.raises(
        RuntimeError,
        match="Simulated cleanup failure",
    ):
        redis_client.close_redis()

    assert redis_client.get_redis_client() is None


def test_initialization_failure(mock_redis):
    client, factory = mock_redis

    factory.side_effect = RuntimeError(
        "Simulated initialization failure"
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated initialization failure",
    ):
        redis_client.initialize_redis()

    assert redis_client.get_redis_client() is None


def test_reinitialize_after_cleanup(mock_redis):
    client, factory = mock_redis

    redis_client.initialize_redis()
    redis_client.close_redis()

    new_client = MagicMock()
    factory.return_value = new_client

    result = redis_client.initialize_redis()

    assert result is new_client
    assert result is not client
    assert factory.call_count == 2