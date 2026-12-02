import os
import time
from dataclasses import replace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from redis import Redis

from app.core.config import settings
from app.core.redis_client import close_redis
from app.core.rate_limit import build_rate_limit_key
from app.db.database import get_db
from app.main import app

from app.services.google_auth_service import (
    GoogleIdentity,
    InvalidGoogleCredentialError,
)

from unittest.mock import patch
from redis.exceptions import ConnectionError, TimeoutError

from app.core.redis_client import get_redis_client


CLIENT_IP = "192.0.2.10"

LOGIN_PAYLOAD = {
    "email": "rate-limit-user@example.com",
    "password": "SecurePassword123!",
}


@pytest.fixture
def rate_limited_client(monkeypatch, db_session):
    test_url = os.getenv("TEST_REDIS_URL")

    if not test_url:
        pytest.skip("TEST_REDIS_URL is not configured")

    close_redis()

    prefix = f"ledgersplit:test:{uuid4().hex}"

    monkeypatch.setattr(settings, "REDIS_ENABLED", True)
    monkeypatch.setattr(settings, "REDIS_URL", test_url)
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    monkeypatch.setattr(settings, "REDIS_KEY_PREFIX", prefix)

    for scope in (
        "LOGIN_IP",
        "REGISTER_IP",
        "GOOGLE_LOGIN_IP",
        "GOOGLE_CHALLENGE_IP",
        "LOGIN_ACCOUNT",
        "FORGOT_PASSWORD_IP",
        "FORGOT_PASSWORD_ACCOUNT",
        "RESET_PASSWORD_IP",
    ):
        monkeypatch.setattr(
            settings, f"{scope}_LIMIT", 2
        )
        monkeypatch.setattr(
            settings, f"{scope}_WINDOW_SECONDS", 60
        )

    monkeypatch.setattr(
        settings,
        "GOOGLE_CLIENT_ID",
        "test-google-client-id",
    )

    def reject_google_credential(*args, **kwargs):
        raise InvalidGoogleCredentialError(
            "Invalid test credential"
        )

    monkeypatch.setattr(
        "app.api.auth.verify_google_credential",
        reject_google_credential,
    )

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    cleanup_client = Redis.from_url(
        test_url,
        decode_responses=True,
    )

    try:
        assert cleanup_client.ping() is True

        with TestClient(
            app,
            client=(CLIENT_IP, 50000),
            headers={
                "Origin": settings.TRUSTED_ORIGINS[0],
            },
        ) as client:
            yield client, cleanup_client

    finally:
        app.dependency_overrides.pop(get_db, None)

        try:
            keys = list(
                cleanup_client.scan_iter(
                    match=f"{prefix}:*"
                )
            )

            if keys:
                cleanup_client.delete(*keys)

        finally:
            cleanup_client.close()
            close_redis()


def assert_rate_limited(response):
    assert response.status_code == 429, response.text

    assert response.json()["detail"] == (
        "Too many requests. Please try again later."
    )

    assert 1 <= int(
        response.headers["Retry-After"]
    ) <= 60

    assert response.headers["Cache-Control"] == "no-store"


def register_payload():
    return {
        "full_name": "Rate Limit Test User",
        "email": f"{uuid4().hex}@example.com",
        "password": "SecurePassword123!",
    }


# --------------------------------------------------
# Login rate limiting
# --------------------------------------------------

def test_login_within_limit(rate_limited_client):
    client, _ = rate_limited_client

    for _ in range(2):
        response = client.post(
            "/auth/login",
            json=LOGIN_PAYLOAD,
        )

        assert response.status_code == 401


def test_login_exceeding_limit(rate_limited_client):
    client, redis_client = rate_limited_client

    for _ in range(2):
        response = client.post(
            "/auth/login",
            json=LOGIN_PAYLOAD,
        )

        assert response.status_code == 401

    response = client.post(
        "/auth/login",
        json=LOGIN_PAYLOAD,
    )

    assert_rate_limited(response)

    key = build_rate_limit_key(
        "login-ip",
        CLIENT_IP,
    )

    assert int(redis_client.get(key)) == 2


def test_successful_login_within_limit(rate_limited_client):
    client, _ = rate_limited_client

    registration = client.post(
        "/auth/register",
        json={
            "full_name": "Rate Limit Login User",
            **LOGIN_PAYLOAD,
        },
    )

    assert registration.status_code == 201

    response = client.post(
        "/auth/login",
        json=LOGIN_PAYLOAD,
    )

    assert response.status_code == 200
    assert "access_token" in response.json()


# --------------------------------------------------
# Registration rate limiting
# --------------------------------------------------

def test_registration_exceeding_limit(rate_limited_client):
    client, _ = rate_limited_client

    for _ in range(2):
        response = client.post(
            "/auth/register",
            json=register_payload(),
        )

        assert response.status_code == 201

    response = client.post(
        "/auth/register",
        json=register_payload(),
    )

    assert_rate_limited(response)


# --------------------------------------------------
# Google authentication rate limiting
# --------------------------------------------------

def test_google_login_exceeding_limit(rate_limited_client):
    client, _ = rate_limited_client

    payload = {
        "credential": "invalid-test-credential",
        "accepted_terms": True,
    }

    for _ in range(2):
        response = client.post(
            "/auth/google",
            json=payload,
        )

        assert response.status_code == 401, response.text

    response = client.post(
        "/auth/google",
        json=payload,
    )

    assert_rate_limited(response)


def test_google_challenge_exceeding_limit(
    rate_limited_client,
):
    client, _ = rate_limited_client

    for _ in range(2):
        response = client.post(
            "/auth/google/challenge"
        )

        assert response.status_code == 200, response.text

    response = client.post(
        "/auth/google/challenge"
    )

    assert_rate_limited(response)


# --------------------------------------------------
# Client and endpoint isolation
# --------------------------------------------------

def test_different_ip_has_independent_limit(
    rate_limited_client,
    monkeypatch,
):
    client, _ = rate_limited_client
    monkeypatch.setattr(
        settings,
        "LOGIN_ACCOUNT_LIMIT",
        100,
    )

    for _ in range(2):
        response = client.post(
            "/auth/login",
            json=LOGIN_PAYLOAD,
        )

        assert response.status_code == 401

    blocked = client.post(
        "/auth/login",
        json=LOGIN_PAYLOAD,
    )

    assert_rate_limited(blocked)

    other_client = TestClient(
        app,
        client=("192.0.2.11", 50001),
        headers={
            "Origin": settings.TRUSTED_ORIGINS[0],
        },
    )

    try:
        response = other_client.post(
            "/auth/login",
            json=LOGIN_PAYLOAD,
        )

        assert response.status_code == 401

    finally:
        other_client.close()


def test_endpoint_limits_are_independent(
    rate_limited_client,
):
    client, _ = rate_limited_client

    for _ in range(2):
        response = client.post(
            "/auth/login",
            json=LOGIN_PAYLOAD,
        )

        assert response.status_code == 401

    blocked = client.post(
        "/auth/login",
        json=LOGIN_PAYLOAD,
    )

    assert_rate_limited(blocked)

    registration = client.post(
        "/auth/register",
        json=register_payload(),
    )

    assert registration.status_code == 201


# --------------------------------------------------
# Spoofed headers
# --------------------------------------------------

def test_spoofed_headers_cannot_bypass_limit(
    rate_limited_client,
):
    client, _ = rate_limited_client

    for _ in range(2):
        response = client.post(
            "/auth/login",
            json=LOGIN_PAYLOAD,
        )

        assert response.status_code == 401

    response = client.post(
        "/auth/login",
        json=LOGIN_PAYLOAD,
        headers={
            "X-Forwarded-For": "192.0.2.50",
            "X-Real-IP": "192.0.2.51",
            "Forwarded": "for=192.0.2.52",
        },
    )

    assert_rate_limited(response)


# --------------------------------------------------
# Expiration
# --------------------------------------------------

def test_login_allowed_after_window_expires(
    rate_limited_client,
    monkeypatch,
):
    client, redis_client = rate_limited_client

    monkeypatch.setattr(
        settings,
        "LOGIN_IP_LIMIT",
        1,
    )

    monkeypatch.setattr(
        settings,
        "LOGIN_IP_WINDOW_SECONDS",
        2,
    )

    first = client.post(
        "/auth/login",
        json=LOGIN_PAYLOAD,
    )

    assert first.status_code == 401

    blocked = client.post(
        "/auth/login",
        json=LOGIN_PAYLOAD,
    )

    assert_rate_limited(blocked)

    key = build_rate_limit_key(
        "login-ip",
        CLIENT_IP,
    )

    deadline = time.monotonic() + 6

    while redis_client.exists(key):
        if time.monotonic() >= deadline:
            pytest.fail("Rate-limit key did not expire")

        time.sleep(0.05)

    response = client.post(
        "/auth/login",
        json=LOGIN_PAYLOAD,
    )

    assert response.status_code == 401


# --------------------------------------------------
# Disabled mode
# --------------------------------------------------

def test_disabled_rate_limiting(
    rate_limited_client,
    monkeypatch,
):
    client, redis_client = rate_limited_client

    monkeypatch.setattr(
        settings,
        "RATE_LIMIT_ENABLED",
        False,
    )

    for _ in range(4):
        response = client.post(
            "/auth/login",
            json=LOGIN_PAYLOAD,
        )

        assert response.status_code == 401

    key = build_rate_limit_key(
        "login-ip",
        CLIENT_IP,
    )

    assert redis_client.exists(key) == 0


# --------------------------------------------------
# Redis outage and fail-closed security
# --------------------------------------------------

def assert_service_unavailable(response):
    assert response.status_code == 503, response.text

    assert response.json()["detail"] == (
        "Service temporarily unavailable. Please try again."
    )

    assert response.headers["Retry-After"] == "5"
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize(
    "error_type",
    [ConnectionError, TimeoutError],
)
@pytest.mark.parametrize(
    "endpoint",
    [
        "/auth/login",
        "/auth/register",
        "/auth/google",
        "/auth/google/challenge",
    ],
)
def test_authentication_fails_closed_during_redis_outage(
    rate_limited_client,
    error_type,
    endpoint,
):
    client, _ = rate_limited_client

    payloads = {
        "/auth/login": LOGIN_PAYLOAD,
        "/auth/register": register_payload(),
        "/auth/google": {
            "credential": "test-credential",
            "accepted_terms": True,
        },
    }

    redis_client = get_redis_client()

    assert redis_client is not None

    with patch.object(
        redis_client,
        "eval",
        side_effect=error_type("Simulated Redis outage"),
    ):
        if endpoint == "/auth/google/challenge":
            response = client.post(endpoint)
        else:
            response = client.post(
                endpoint,
                json=payloads[endpoint],
            )

        assert_service_unavailable(response)


def test_missing_redis_client_blocks_login(
    rate_limited_client,
    monkeypatch,
):
    client, _ = rate_limited_client

    monkeypatch.setattr(
        "app.core.rate_limit.get_redis_client",
        lambda: None,
    )

    response = client.post(
        "/auth/login",
        json=LOGIN_PAYLOAD,
    )

    assert_service_unavailable(response)


def test_authentication_recovers_after_redis_failure(
    rate_limited_client,
):
    client, cleanup_client = rate_limited_client

    redis_client = get_redis_client()

    assert redis_client is not None

    with patch.object(
        redis_client,
        "eval",
        side_effect=ConnectionError(
            "Simulated Redis outage"
        ),
    ):
        response = client.post(
            "/auth/login",
            json=LOGIN_PAYLOAD,
        )

        assert_service_unavailable(response)

    # Redis operation is restored.
    assert redis_client.ping() is True

    response = client.post(
        "/auth/login",
        json=LOGIN_PAYLOAD,
    )

    assert response.status_code == 401

    key = build_rate_limit_key(
        "login-ip",
        CLIENT_IP,
    )

    assert int(cleanup_client.get(key)) == 1


def test_disabled_rate_limiting_works_during_redis_failure(
    rate_limited_client,
    monkeypatch,
):
    client, _ = rate_limited_client

    monkeypatch.setattr(
        settings,
        "RATE_LIMIT_ENABLED",
        False,
    )

    redis_client = get_redis_client()

    assert redis_client is not None

    with patch.object(
        redis_client,
        "eval",
        side_effect=ConnectionError(
            "Simulated Redis outage"
        ),
    ) as mocked_eval:

        response = client.post(
            "/auth/login",
            json=LOGIN_PAYLOAD,
        )

        assert response.status_code == 401

        mocked_eval.assert_not_called()


def test_redis_internal_error_is_not_exposed(
    rate_limited_client,
):
    client, _ = rate_limited_client

    redis_client = get_redis_client()

    assert redis_client is not None

    with patch.object(
        redis_client,
        "eval",
        side_effect=ConnectionError(
            "Sensitive internal Redis information"
        ),
    ):
        response = client.post(
            "/auth/login",
            json=LOGIN_PAYLOAD,
        )

        assert_service_unavailable(response)

        assert "Sensitive" not in response.text
        assert "internal Redis" not in response.text


def test_unknown_account_login_attempts_share_normalized_account_limit(
    rate_limited_client,
):
    client, _ = rate_limited_client

    for email in (
        "Unknown.User@Example.COM",
        "unknown.user@example.com",
        " UNKNOWN.USER@EXAMPLE.COM ",
    ):
        response = client.post(
            "/auth/login",
            json={
                "email": email,
                "password": "WrongPassword123!",
                "remember_me": False,
            },
        )

        assert response.status_code in (401, 429)

    assert client.post(
        "/auth/login",
        json={
            "email": "unknown.user@example.com",
            "password": "WrongPassword123!",
            "remember_me": False,
        },
    ).status_code == 429


def test_google_account_linking_password_attempts_share_account_limit(
    rate_limited_client,
    monkeypatch,
):
    client, _ = rate_limited_client
    monkeypatch.setattr(
        settings,
        "GOOGLE_LOGIN_IP_LIMIT",
        100,
    )
    monkeypatch.setattr(
        settings,
        "GOOGLE_CHALLENGE_IP_LIMIT",
        100,
    )

    email = "google-link-rate-limit@example.com"
    registration = client.post(
        "/auth/register",
        json={
            "full_name": "Google Link Rate Limit",
            "email": email,
            "password": "SecurePassword123!",
        },
    )
    assert registration.status_code == 201

    identity = GoogleIdentity(
        subject="google-link-subject",
        email=email,
        full_name="Google Link Rate Limit",
    )
    monkeypatch.setattr(
        "app.api.auth.verify_google_credential",
        lambda credential: replace(
            identity,
            nonce=credential,
        ),
    )

    statuses = []
    for _ in range(3):
        challenge = client.post("/auth/google/challenge")
        assert challenge.status_code == 200
        response = client.post(
            "/auth/google",
            json={
                "credential": challenge.json()["nonce"],
                "accepted_terms": False,
                "link_password": "WrongPassword123!",
            },
        )
        statuses.append(response.status_code)

    assert statuses == [401, 401, 429]


def test_forgot_password_unknown_accounts_share_normalized_limit(
    rate_limited_client,
):
    client, _ = rate_limited_client

    statuses = []
    for email in (
        "Unknown.Forgot@Example.COM",
        "unknown.forgot@example.com",
        "UNKNOWN.FORGOT@EXAMPLE.COM",
    ):
        response = client.post(
            "/auth/forgot-password",
            json={"email": email},
        )
        statuses.append(response.status_code)

    assert statuses == [200, 200, 429]


def test_reset_password_abuse_is_blocked_by_ip_limit(
    rate_limited_client,
):
    client, _ = rate_limited_client

    payload = {
        "token": "A" * 43,
        "new_password": "NewPassword123!",
    }

    assert client.post(
        "/auth/reset-password",
        json=payload,
    ).status_code == 400
    assert client.post(
        "/auth/reset-password",
        json=payload,
    ).status_code == 400
    assert_rate_limited(
        client.post(
            "/auth/reset-password",
            json=payload,
        )
    )