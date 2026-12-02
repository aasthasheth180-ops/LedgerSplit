from redis import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.core.config import settings


_redis_client: Redis | None = None


def initialize_redis() -> Redis | None:
    global _redis_client

    if not settings.REDIS_ENABLED:
        return None

    if _redis_client is None:
        _redis_client = Redis.from_url(
            settings.REDIS_URL,
            socket_connect_timeout=(
                settings.REDIS_CONNECT_TIMEOUT_SECONDS
            ),
            socket_timeout=(
                settings.REDIS_SOCKET_TIMEOUT_SECONDS
            ),
            max_connections=settings.REDIS_MAX_CONNECTIONS,
            decode_responses=True,
            health_check_interval=30,
            retry=Retry(NoBackoff(), 0),
        )

    return _redis_client


def get_redis_client() -> Redis | None:
    return _redis_client


def close_redis() -> None:
    global _redis_client

    if _redis_client is not None:
        try:
            _redis_client.close()
        finally:
            _redis_client = None