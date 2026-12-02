import hashlib
import hmac
import math
import re

from app.core.config import settings
from app.core.redis_client import get_redis_client
from redis.exceptions import RedisError
from dataclasses import dataclass


FIXED_WINDOW_SCRIPT = """
local key = KEYS[1]
local limit = tonumber(ARGV[1])
local window_ms = tonumber(ARGV[2])

local count = tonumber(redis.call("GET", key) or "0")

if count >= limit then
    local ttl = redis.call("PTTL", key)

    if ttl < 0 then
        redis.call("PEXPIRE", key, window_ms)
        ttl = window_ms
    end

    return {0, count, ttl}
end

count = redis.call("INCR", key)

local ttl = redis.call("PTTL", key)

if ttl < 0 then
    redis.call("PEXPIRE", key, window_ms)
    ttl = window_ms
end

return {1, count, ttl}
"""


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    retry_after: int



class RateLimitUnavailableError(RuntimeError):
    pass


def build_rate_limit_key(
    scope: str,
    identifier: str,
) -> str:
    if not re.fullmatch(r"[a-z0-9_-]{1,64}", scope):
        raise ValueError("Invalid rate limit scope")

    if not identifier or not identifier.strip():
        raise ValueError("Rate limit identifier is required")

    secret = settings.JWT_SECRET_KEY

    if not secret:
        raise RateLimitUnavailableError(
            "Rate limit key secret is unavailable"
        )

    digest = hmac.new(
        secret.encode("utf-8"),
        f"rate-limit:{scope}:{identifier}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    return (
        f"{settings.REDIS_KEY_PREFIX}:"
        f"rate-limit:v1:{scope}:{digest}"
    )


def check_rate_limit(
    scope: str,
    identifier: str,
    limit: int,
    window_seconds: int,
) -> RateLimitResult:

    if type(limit) is not int or not 1 <= limit <= 1_000_000:
        raise ValueError("Invalid rate limit")

    if (
        type(window_seconds) is not int
        or not 1 <= window_seconds <= 604800
    ):
        raise ValueError("Invalid rate limit window")

    if not settings.RATE_LIMIT_ENABLED:
        return RateLimitResult(
            allowed=True,
            limit=limit,
            remaining=limit,
            retry_after=0,
        )

    client = get_redis_client()

    if client is None:
        raise RateLimitUnavailableError(
            "Rate limiting is temporarily unavailable"
        )

    key = build_rate_limit_key(scope, identifier)

    try:
        allowed, count, ttl_ms = client.eval(
            FIXED_WINDOW_SCRIPT,
            1,
            key,
            limit,
            window_seconds * 1000,
        )

    except RedisError as exc:
        raise RateLimitUnavailableError(
            "Rate limiting is temporarily unavailable"
        ) from exc

    return RateLimitResult(
        allowed=bool(allowed),
        limit=limit,
        remaining=max(0, limit - count),
        retry_after=(
            0 if allowed
            else max(1, math.ceil(ttl_ms / 1000))
        ),
    )