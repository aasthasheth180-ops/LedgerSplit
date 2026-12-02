import os
import time
from uuid import uuid4

import pytest

from app.core.config import settings
from app.core.redis_client import (
    initialize_redis,
    close_redis,
)
from app.core.rate_limit import (
    build_rate_limit_key,
    check_rate_limit,
)


@pytest.fixture
def redis_client(monkeypatch):
    test_url = os.getenv("TEST_REDIS_URL")

    if not test_url:
        pytest.skip("TEST_REDIS_URL is not configured")

    close_redis()

    monkeypatch.setattr(settings, "REDIS_ENABLED", True)
    monkeypatch.setattr(settings, "REDIS_URL", test_url)
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)

    prefix = f"ledgersplit:test:{uuid4().hex}"

    monkeypatch.setattr(
        settings,
        "REDIS_KEY_PREFIX",
        prefix,
    )

    client = initialize_redis()

    try:
        assert client.ping() is True
        yield client

    finally:
        try:
            keys = list(
                client.scan_iter(match=f"{prefix}:*")
            )

            if keys:
                client.delete(*keys)

        finally:
            close_redis()


def test_real_redis_allows_requests_within_limit(redis_client):
    for count in range(1, 6):
        result = check_rate_limit(
            "login-ip", "client-a", 5, 60
        )

        assert result.allowed is True
        assert result.remaining == 5 - count


def test_real_redis_blocks_excess_requests(redis_client):
    for _ in range(5):
        check_rate_limit(
            "login-ip", "client-a", 5, 60
        )

    result = check_rate_limit(
        "login-ip", "client-a", 5, 60
    )

    assert result.allowed is False
    assert result.remaining == 0
    assert 1 <= result.retry_after <= 60


def test_blocked_requests_do_not_increase_counter(redis_client):
    for _ in range(10):
        check_rate_limit(
            "login-ip", "client-a", 5, 60
        )

    key = build_rate_limit_key(
        "login-ip", "client-a"
    )

    assert int(redis_client.get(key)) == 5


def test_counter_has_expiration(redis_client):
    check_rate_limit(
        "login-ip", "client-a", 5, 60
    )

    key = build_rate_limit_key(
        "login-ip", "client-a"
    )

    ttl = redis_client.pttl(key)

    assert 0 < ttl <= 60000


def test_blocked_request_does_not_extend_expiration(redis_client):
    check_rate_limit(
        "login-ip", "client-a", 1, 60
    )

    key = build_rate_limit_key(
        "login-ip", "client-a"
    )

    first_ttl = redis_client.pttl(key)

    time.sleep(0.1)

    result = check_rate_limit(
        "login-ip", "client-a", 1, 60
    )

    second_ttl = redis_client.pttl(key)

    assert result.allowed is False
    assert 0 < second_ttl < first_ttl


def test_rate_limit_resets_after_expiration(redis_client):
    first = check_rate_limit(
        "login-ip", "client-a", 1, 1
    )

    blocked = check_rate_limit(
        "login-ip", "client-a", 1, 1
    )

    assert first.allowed is True
    assert blocked.allowed is False

    key = build_rate_limit_key(
        "login-ip", "client-a"
    )

    deadline = time.monotonic() + 5

    while redis_client.exists(key):
        if time.monotonic() >= deadline:
            pytest.fail("Rate-limit key did not expire")

        time.sleep(0.05)

    result = check_rate_limit(
        "login-ip", "client-a", 1, 1
    )

    assert result.allowed is True
    assert result.remaining == 0


def test_different_clients_have_independent_limits(redis_client):
    check_rate_limit(
        "login-ip", "client-a", 1, 60
    )

    blocked = check_rate_limit(
        "login-ip", "client-a", 1, 60
    )

    other_client = check_rate_limit(
        "login-ip", "client-b", 1, 60
    )

    assert blocked.allowed is False
    assert other_client.allowed is True


def test_different_scopes_have_independent_limits(redis_client):
    check_rate_limit(
        "login-ip", "client-a", 1, 60
    )

    blocked = check_rate_limit(
        "login-ip", "client-a", 1, 60
    )

    register = check_rate_limit(
        "register-ip", "client-a", 1, 60
    )

    assert blocked.allowed is False
    assert register.allowed is True


def test_missing_expiration_is_repaired(redis_client):
    key = build_rate_limit_key(
        "login-ip", "client-a"
    )

    redis_client.set(key, 5)

    assert redis_client.pttl(key) == -1

    result = check_rate_limit(
        "login-ip", "client-a", 5, 60
    )

    assert result.allowed is False
    assert 0 < redis_client.pttl(key) <= 60000


def test_disabled_rate_limiting_creates_no_counter(
    redis_client,
    monkeypatch,
):
    monkeypatch.setattr(
        settings,
        "RATE_LIMIT_ENABLED",
        False,
    )

    result = check_rate_limit(
        "login-ip", "client-a", 5, 60
    )

    key = build_rate_limit_key(
        "login-ip", "client-a"
    )

    assert result.allowed is True
    assert redis_client.exists(key) == 0