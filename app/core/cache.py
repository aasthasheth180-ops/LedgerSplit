import json
from typing import Any

from redis.exceptions import RedisError

from app.core.config import settings
from app.core.redis_client import get_redis_client


ADVANCE_GENERATION_SCRIPT = """
local generation = redis.call("INCR", KEYS[1])
redis.call("EXPIRE", KEYS[1], ARGV[1])
return generation
"""

SET_IF_GENERATION_SCRIPT = """
local current = redis.call("GET", KEYS[1]) or "0"
if current ~= ARGV[1] then
    return 0
end
redis.call("SET", KEYS[2], ARGV[2], "EX", ARGV[3])
return 1
"""

GET_IF_GENERATION_SCRIPT = """
local current = redis.call("GET", KEYS[1]) or "0"
if current ~= ARGV[1] then
    return false
end
return redis.call("GET", KEYS[2])
"""


def get_cache_generation(generation_key: str) -> str | None:
    client = get_redis_client()
    if client is None or not settings.REDIS_ENABLED:
        return None
    try:
        return client.get(generation_key) or "0"
    except RedisError:
        return None


def get_cached_json_if_generation(
    *,
    key: str,
    generation_key: str,
    expected_generation: str,
) -> Any | None:
    client = get_redis_client()
    if client is None or not settings.REDIS_ENABLED:
        return None
    try:
        value = client.eval(
            GET_IF_GENERATION_SCRIPT,
            2,
            generation_key,
            key,
            expected_generation,
        )
        return json.loads(value) if value is not None else None
    except (RedisError, json.JSONDecodeError):
        return None


def get_cached_json(key: str) -> Any | None:
    client = get_redis_client()
    if client is None or not settings.REDIS_ENABLED:
        return None
    try:
        value = client.get(key)
        if value is None:
            return None
        return json.loads(value)
    except (RedisError, json.JSONDecodeError):
        return None


def set_cached_json(key: str, value: Any) -> None:
    client = get_redis_client()
    if client is None or not settings.REDIS_ENABLED:
        return
    try:
        client.set(
            key,
            json.dumps(value),
            ex=settings.CACHE_TTL_SECONDS,
        )
    except RedisError:
        return


def set_cached_json_if_generation(
    *,
    key: str,
    generation_key: str,
    expected_generation: str,
    value: Any,
) -> None:
    client = get_redis_client()
    if client is None or not settings.REDIS_ENABLED:
        return
    try:
        client.eval(
            SET_IF_GENERATION_SCRIPT,
            2,
            generation_key,
            key,
            expected_generation,
            json.dumps(value),
            settings.CACHE_TTL_SECONDS,
        )
    except RedisError:
        return


def advance_cache_generation(generation_key: str) -> None:
    client = get_redis_client()
    if client is None or not settings.REDIS_ENABLED:
        return
    try:
        client.eval(
            ADVANCE_GENERATION_SCRIPT,
            1,
            generation_key,
            settings.CACHE_TTL_SECONDS * 2,
        )
    except RedisError:
        return


def delete_cached_json(key: str) -> None:
    client = get_redis_client()
    if client is None or not settings.REDIS_ENABLED:
        return
    try:
        client.delete(key)
    except RedisError:
        return
