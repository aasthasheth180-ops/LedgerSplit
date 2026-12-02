from contextvars import ContextVar

request_correlation_id: ContextVar[str | None] = ContextVar(
    "request_correlation_id", default=None
)
