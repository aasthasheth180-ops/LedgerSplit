from unittest.mock import MagicMock

import pytest
from redis.exceptions import ConnectionError, TimeoutError

from app.core import rate_limit
from app.core.config import settings
from app.core.rate_limit import (
    RateLimitUnavailableError,
    build_rate_limit_key,
    check_rate_limit,
)


@pytest.fixture(autouse=True)
def configure_rate_limiting(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    monkeypatch.setattr(settings, "REDIS_KEY_PREFIX", "ledgersplit-test")
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "test-secret-" * 4)


@pytest.fixture
def redis_client(monkeypatch):
    client = MagicMock()

    monkeypatch.setattr(
        rate_limit,
        "get_redis_client",
        lambda: client,
    )

    return client


# --------------------------------------------------
# Redis key security
# --------------------------------------------------

def test_key_does_not_expose_email():
    email = "example@example.com"

    key = build_rate_limit_key("login-account", email)

    assert email not in key
    assert key.startswith(
        "ledgersplit-test:rate-limit:v1:login-account:"
    )


def test_key_does_not_expose_ip():
    ip = "192.168.1.10"

    key = build_rate_limit_key("login-ip", ip)

    assert ip not in key


def test_same_identifier_produces_same_key():
    first = build_rate_limit_key("login-ip", "192.168.1.10")
    second = build_rate_limit_key("login-ip", "192.168.1.10")

    assert first == second


def test_different_identifiers_produce_different_keys():
    first = build_rate_limit_key("login-ip", "192.168.1.10")
    second = build_rate_limit_key("login-ip", "192.168.1.11")

    assert first != second


def test_different_scopes_produce_different_keys():
    first = build_rate_limit_key("login-ip", "192.168.1.10")
    second = build_rate_limit_key("register-ip", "192.168.1.10")

    assert first != second


def test_secret_rotation_changes_key(monkeypatch):
    first = build_rate_limit_key("login-ip", "192.168.1.10")

    monkeypatch.setattr(
        settings,
        "JWT_SECRET_KEY",
        "different-secret-" * 4,
    )

    second = build_rate_limit_key("login-ip", "192.168.1.10")

    assert first != second


@pytest.mark.parametrize(
    "scope",
    ["", "LOGIN", "login ip", "login:ip", "a" * 65],
)
def test_invalid_scope(scope):
    with pytest.raises(ValueError):
        build_rate_limit_key(scope, "identifier")


@pytest.mark.parametrize("identifier", ["", " ", "\t"])
def test_invalid_identifier(identifier):
    with pytest.raises(ValueError):
        build_rate_limit_key("login-ip", identifier)


def test_missing_key_secret(monkeypatch):
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "")

    with pytest.raises(RateLimitUnavailableError):
        build_rate_limit_key("login-ip", "identifier")


# --------------------------------------------------
# Rate limiting behavior
# --------------------------------------------------

def test_first_request_allowed(redis_client):
    redis_client.eval.return_value = [1, 1, 60000]

    result = check_rate_limit(
        "login-ip", "identifier", 5, 60
    )

    assert result.allowed is True
    assert result.limit == 5
    assert result.remaining == 4
    assert result.retry_after == 0


def test_last_allowed_request(redis_client):
    redis_client.eval.return_value = [1, 5, 30000]

    result = check_rate_limit(
        "login-ip", "identifier", 5, 60
    )

    assert result.allowed is True
    assert result.remaining == 0
    assert result.retry_after == 0


def test_excess_request_blocked(redis_client):
    redis_client.eval.return_value = [0, 5, 45000]

    result = check_rate_limit(
        "login-ip", "identifier", 5, 60
    )

    assert result.allowed is False
    assert result.remaining == 0
    assert result.retry_after == 45


def test_retry_after_rounds_up(redis_client):
    redis_client.eval.return_value = [0, 5, 1501]

    result = check_rate_limit(
        "login-ip", "identifier", 5, 60
    )

    assert result.retry_after == 2


def test_retry_after_minimum_one_second(redis_client):
    redis_client.eval.return_value = [0, 5, 0]

    result = check_rate_limit(
        "login-ip", "identifier", 5, 60
    )

    assert result.retry_after == 1


def test_remaining_never_negative(redis_client):
    redis_client.eval.return_value = [0, 10, 60000]

    result = check_rate_limit(
        "login-ip", "identifier", 5, 60
    )

    assert result.remaining == 0


def test_atomic_script_called_correctly(redis_client):
    redis_client.eval.return_value = [1, 1, 60000]

    check_rate_limit("login-ip", "identifier", 5, 60)

    key = build_rate_limit_key("login-ip", "identifier")

    redis_client.eval.assert_called_once_with(
        rate_limit.FIXED_WINDOW_SCRIPT,
        1,
        key,
        5,
        60000,
    )


# --------------------------------------------------
# Input validation
# --------------------------------------------------

@pytest.mark.parametrize(
    "limit",
    [0, -1, 1_000_001, 1.5, "5", True, None],
)
def test_invalid_limit(redis_client, limit):
    with pytest.raises(ValueError):
        check_rate_limit(
            "login-ip", "identifier", limit, 60
        )

    redis_client.eval.assert_not_called()


@pytest.mark.parametrize(
    "window",
    [0, -1, 604801, 1.5, "60", True, None],
)
def test_invalid_window(redis_client, window):
    with pytest.raises(ValueError):
        check_rate_limit(
            "login-ip", "identifier", 5, window
        )

    redis_client.eval.assert_not_called()


# --------------------------------------------------
# Disabled mode and Redis failure
# --------------------------------------------------

def test_disabled_mode_bypasses_redis(monkeypatch, redis_client):
    monkeypatch.setattr(
        settings,
        "RATE_LIMIT_ENABLED",
        False,
    )

    result = check_rate_limit(
        "login-ip", "identifier", 5, 60
    )

    assert result.allowed is True
    assert result.remaining == 5
    assert result.retry_after == 0

    redis_client.eval.assert_not_called()


def test_missing_redis_client(monkeypatch):
    monkeypatch.setattr(
        rate_limit,
        "get_redis_client",
        lambda: None,
    )

    with pytest.raises(RateLimitUnavailableError):
        check_rate_limit(
            "login-ip", "identifier", 5, 60
        )


@pytest.mark.parametrize(
    "error",
    [ConnectionError, TimeoutError],
)
def test_redis_failure_does_not_bypass_security(
    redis_client,
    error,
):
    redis_client.eval.side_effect = error("Redis unavailable")

    with pytest.raises(RateLimitUnavailableError):
        check_rate_limit(
            "login-ip", "identifier", 5, 60
        )

    redis_client.eval.assert_called_once()