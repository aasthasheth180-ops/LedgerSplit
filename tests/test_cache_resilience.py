import os
import time
from uuid import uuid4

import pytest
from redis import Redis
from unittest.mock import Mock

from redis.exceptions import ConnectionError

from app.core import cache
from app.core.config import settings


def test_cache_read_falls_back_to_none_on_redis_error(monkeypatch):
    monkeypatch.setattr(settings, "REDIS_ENABLED", True)
    client = Mock()
    client.get.side_effect = ConnectionError("Redis unavailable")
    monkeypatch.setattr(cache, "get_redis_client", lambda: client)

    assert cache.get_cached_json("test:key") is None


def test_cache_write_is_best_effort_on_redis_error(monkeypatch):
    monkeypatch.setattr(settings, "REDIS_ENABLED", True)
    client = Mock()
    client.set.side_effect = ConnectionError("Redis unavailable")
    monkeypatch.setattr(cache, "get_redis_client", lambda: client)

    cache.set_cached_json("test:key", {"ok": True})


def test_cache_invalidation_is_best_effort_on_redis_error(monkeypatch):
    monkeypatch.setattr(settings, "REDIS_ENABLED", True)
    client = Mock()
    client.delete.side_effect = ConnectionError("Redis unavailable")
    monkeypatch.setattr(cache, "get_redis_client", lambda: client)

    cache.delete_cached_json("test:key")


@pytest.fixture
def real_cache_redis(monkeypatch):
    test_url = os.getenv("TEST_REDIS_URL")
    if not test_url:
        pytest.skip("TEST_REDIS_URL is not configured")

    prefix = f"ledgersplit:test:{uuid4().hex}"
    client = Redis.from_url(test_url, decode_responses=True)
    monkeypatch.setattr(settings, "REDIS_ENABLED", True)
    monkeypatch.setattr(settings, "REDIS_KEY_PREFIX", prefix)
    monkeypatch.setattr(settings, "CACHE_TTL_SECONDS", 1)
    monkeypatch.setattr(cache, "get_redis_client", lambda: client)

    try:
        assert client.ping()
        yield client, prefix
    finally:
        keys = list(client.scan_iter(match=f"{prefix}:*"))
        if keys:
            client.delete(*keys)
        client.close()


def test_real_cache_expiration(real_cache_redis):
    client, prefix = real_cache_redis
    key = f"{prefix}:cache:v1:ttl"
    cache.set_cached_json(key, {"value": "cached"})

    assert cache.get_cached_json(key) == {"value": "cached"}
    deadline = time.monotonic() + 3
    while cache.get_cached_json(key) is not None:
        if time.monotonic() >= deadline:
            pytest.fail("Cache key did not expire")
        time.sleep(0.05)


def test_real_cache_invalidation(real_cache_redis):
    client, prefix = real_cache_redis
    key = f"{prefix}:cache:v1:invalidate"
    cache.set_cached_json(key, {"value": "cached"})
    assert cache.get_cached_json(key) == {"value": "cached"}

    cache.delete_cached_json(key)
    assert cache.get_cached_json(key) is None


def test_stale_cache_miss_cannot_repopulate_after_generation_advance(
    real_cache_redis,
):
    client, prefix = real_cache_redis
    generation_key = f"{prefix}:cache:v1:preferences:42:generation"
    stale_key = f"{prefix}:cache:v1:preferences:42:0"
    expected_generation = cache.get_cache_generation(generation_key)

    cache.advance_cache_generation(generation_key)
    cache.set_cached_json_if_generation(
        key=stale_key,
        generation_key=generation_key,
        expected_generation=expected_generation,
        value={"preferred_currency": "USD", "reminders_enabled": True},
    )

    assert client.get(stale_key) is None
    assert cache.get_cache_generation(generation_key) == "1"
