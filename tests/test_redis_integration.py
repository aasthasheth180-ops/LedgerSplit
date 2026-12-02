import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core import redis_client
from app.main import app


@pytest.fixture
def real_redis(monkeypatch):
    redis_url = os.getenv("TEST_REDIS_URL")

    if not redis_url:
        pytest.skip("TEST_REDIS_URL is not configured")

    redis_client.close_redis()

    monkeypatch.setattr(
        redis_client.settings,
        "REDIS_ENABLED",
        True,
    )

    monkeypatch.setattr(
        redis_client.settings,
        "REDIS_URL",
        redis_url,
    )

    try:
        yield
    finally:
        redis_client.close_redis()


def test_real_redis_connection(real_redis):
    client = redis_client.initialize_redis()

    assert client is not None
    assert client.ping() is True


def test_real_redis_write_read_delete(real_redis):
    client = redis_client.initialize_redis()

    key = f"ledgersplit:test:{uuid4().hex}"

    try:
        assert client.set(key, "working", ex=60)
        assert client.get(key) == "working"
        assert client.delete(key) == 1
        assert client.get(key) is None
    finally:
        client.delete(key)


def test_real_redis_ttl(real_redis):
    client = redis_client.initialize_redis()

    key = f"ledgersplit:test:{uuid4().hex}"

    try:
        client.set(key, "temporary", ex=60)

        ttl = client.ttl(key)

        assert 0 < ttl <= 60
    finally:
        client.delete(key)


def test_fastapi_redis_lifecycle(real_redis):
    assert redis_client.get_redis_client() is None

    with TestClient(app) as client:
        connection = redis_client.get_redis_client()

        assert connection is not None
        assert connection.ping() is True

        response = client.get("/health")

        assert response.status_code == 200

    assert redis_client.get_redis_client() is None


def test_fastapi_with_redis_disabled(monkeypatch):
    redis_client.close_redis()

    monkeypatch.setattr(
        redis_client.settings,
        "REDIS_ENABLED",
        False,
    )

    with TestClient(app) as client:
        assert redis_client.get_redis_client() is None
        assert client.get("/health").status_code == 200

    assert redis_client.get_redis_client() is None