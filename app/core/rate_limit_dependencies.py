from fastapi import HTTPException, Request, status

from app.core.config import settings
from app.core.client_identity import (
    get_client_ip,
    ClientIdentityError,
)
from app.core.rate_limit import (
    check_rate_limit,
    RateLimitUnavailableError,
)


def enforce_rate_limit(
    scope: str,
    identifier: str,
    limit: int,
    window_seconds: int,
) -> None:

    try:
        result = check_rate_limit(
            scope=scope,
            identifier=identifier,
            limit=limit,
            window_seconds=window_seconds,
        )

    except RateLimitUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service temporarily unavailable. Please try again.",
            headers={
                "Retry-After": "5",
                "Cache-Control": "no-store",
            },
        ) from exc

    if not result.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please try again later.",
            headers={
                "Retry-After": str(result.retry_after),
                "Cache-Control": "no-store",
            },
        )


def enforce_ip_rate_limit(
    request: Request,
    scope: str,
    limit: int,
    window_seconds: int,
) -> None:

    if not settings.RATE_LIMIT_ENABLED:
        return

    try:
        client_ip = get_client_ip(request)

    except ClientIdentityError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service temporarily unavailable. Please try again.",
            headers={
                "Retry-After": "5",
                "Cache-Control": "no-store",
            },
        ) from exc

    enforce_rate_limit(
        scope=scope,
        identifier=client_ip,
        limit=limit,
        window_seconds=window_seconds,
    )