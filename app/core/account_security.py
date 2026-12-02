from fastapi import HTTPException, status

from app.core.rate_limit import (
    check_rate_limit,
    RateLimitUnavailableError,
)


def normalize_email(email: str) -> str:
    if not isinstance(email, str):
        return ""
    return email.strip().lower()


def enforce_account_rate_limit(
    *,
    email: str,
    scope: str,
    limit: int,
    window_seconds: int,
) -> None:
    normalized = normalize_email(email)
    if not normalized:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Valid email is required",
        )

    try:
        result = check_rate_limit(
            scope=scope,
            identifier=normalized,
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
