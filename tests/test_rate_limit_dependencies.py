from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.core.config import settings
from app.core import rate_limit_dependencies as dependencies
from app.core.rate_limit import (
    RateLimitResult,
    RateLimitUnavailableError,
)


@pytest.fixture(autouse=True)
def enable_rate_limiting(monkeypatch):
    monkeypatch.setattr(
        settings,
        "RATE_LIMIT_ENABLED",
        True,
    )


@pytest.fixture
def limiter(monkeypatch):
    mock = MagicMock()

    monkeypatch.setattr(
        dependencies,
        "check_rate_limit",
        mock,
    )

    return mock


def make_request(host="192.168.1.10", headers=None):
    return Request(
        {
            "type": "http",
            "scheme": "http",
            "client": (host, 12345) if host is not None else None,
            "headers": headers or [],
        }
    )


# --------------------------------------------------
# Allowed requests
# --------------------------------------------------

def test_allowed_request(limiter):
    limiter.return_value = RateLimitResult(
        allowed=True,
        limit=5,
        remaining=4,
        retry_after=0,
    )

    result = dependencies.enforce_rate_limit(
        "login-ip",
        "identifier",
        5,
        60,
    )

    assert result is None

    limiter.assert_called_once_with(
        scope="login-ip",
        identifier="identifier",
        limit=5,
        window_seconds=60,
    )


# --------------------------------------------------
# HTTP 429 responses
# --------------------------------------------------

def test_blocked_request_returns_429(limiter):
    limiter.return_value = RateLimitResult(
        allowed=False,
        limit=5,
        remaining=0,
        retry_after=45,
    )

    with pytest.raises(HTTPException) as exc:
        dependencies.enforce_rate_limit(
            "login-ip",
            "identifier",
            5,
            60,
        )

    assert exc.value.status_code == 429
    assert exc.value.detail == (
        "Too many requests. Please try again later."
    )
    assert exc.value.headers["Retry-After"] == "45"
    assert exc.value.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("retry_after", [1, 15, 60, 900])
def test_retry_after_header(limiter, retry_after):
    limiter.return_value = RateLimitResult(
        allowed=False,
        limit=5,
        remaining=0,
        retry_after=retry_after,
    )

    with pytest.raises(HTTPException) as exc:
        dependencies.enforce_rate_limit(
            "login-ip",
            "identifier",
            5,
            60,
        )

    assert exc.value.status_code == 429
    assert exc.value.headers["Retry-After"] == str(retry_after)


# --------------------------------------------------
# Redis failure
# --------------------------------------------------

def test_redis_unavailable_returns_503(limiter):
    limiter.side_effect = RateLimitUnavailableError(
        "Internal Redis connection failure"
    )

    with pytest.raises(HTTPException) as exc:
        dependencies.enforce_rate_limit(
            "login-ip",
            "identifier",
            5,
            60,
        )

    assert exc.value.status_code == 503
    assert exc.value.detail == (
        "Service temporarily unavailable. Please try again."
    )
    assert exc.value.headers["Retry-After"] == "5"
    assert exc.value.headers["Cache-Control"] == "no-store"


def test_internal_error_details_not_exposed(limiter):
    limiter.side_effect = RateLimitUnavailableError(
        "Sensitive internal connection information"
    )

    with pytest.raises(HTTPException) as exc:
        dependencies.enforce_rate_limit(
            "login-ip",
            "identifier",
            5,
            60,
        )

    assert "Sensitive" not in exc.value.detail
    assert "connection" not in exc.value.detail


# --------------------------------------------------
# IP-based enforcement
# --------------------------------------------------

def test_ip_rate_limit_uses_client_address(limiter):
    limiter.return_value = RateLimitResult(
        allowed=True,
        limit=30,
        remaining=29,
        retry_after=0,
    )

    dependencies.enforce_ip_rate_limit(
        make_request(),
        "login-ip",
        30,
        300,
    )

    limiter.assert_called_once_with(
        scope="login-ip",
        identifier="192.168.1.10",
        limit=30,
        window_seconds=300,
    )


def test_spoofed_ip_header_is_ignored(limiter):
    limiter.return_value = RateLimitResult(
        allowed=True,
        limit=30,
        remaining=29,
        retry_after=0,
    )

    request = make_request(
        headers=[
            (b"x-forwarded-for", b"8.8.8.8"),
            (b"x-real-ip", b"1.1.1.1"),
        ]
    )

    dependencies.enforce_ip_rate_limit(
        request,
        "login-ip",
        30,
        300,
    )

    limiter.assert_called_once_with(
        scope="login-ip",
        identifier="192.168.1.10",
        limit=30,
        window_seconds=300,
    )


@pytest.mark.parametrize(
    "host",
    [None, "", "invalid", "testclient"],
)
def test_invalid_client_identity_returns_503(limiter, host):
    with pytest.raises(HTTPException) as exc:
        dependencies.enforce_ip_rate_limit(
            make_request(host),
            "login-ip",
            30,
            300,
        )

    assert exc.value.status_code == 503
    assert exc.value.headers["Retry-After"] == "5"
    assert exc.value.headers["Cache-Control"] == "no-store"

    limiter.assert_not_called()


def test_ip_rate_limit_propagates_429(limiter):
    limiter.return_value = RateLimitResult(
        allowed=False,
        limit=30,
        remaining=0,
        retry_after=120,
    )

    with pytest.raises(HTTPException) as exc:
        dependencies.enforce_ip_rate_limit(
            make_request(),
            "login-ip",
            30,
            300,
        )

    assert exc.value.status_code == 429
    assert exc.value.headers["Retry-After"] == "120"


# --------------------------------------------------
# Disabled mode
# --------------------------------------------------

def test_disabled_mode_bypasses_ip_check(
    monkeypatch,
    limiter,
):
    monkeypatch.setattr(
        settings,
        "RATE_LIMIT_ENABLED",
        False,
    )

    result = dependencies.enforce_ip_rate_limit(
        make_request(None),
        "login-ip",
        30,
        300,
    )

    assert result is None
    limiter.assert_not_called()