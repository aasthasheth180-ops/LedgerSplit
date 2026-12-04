import os

from app.core.correlation import request_correlation_id
from app.core.financial_metrics import FinancialDeliveryCollector
import json
import logging
import time
from opentelemetry import trace
from collections import Counter
from threading import Lock
from uuid import uuid4
from app.core.database_readiness import DatabaseReadinessCollector
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response

from sqlalchemy import text
from app.db.database import (
    SessionLocal,
    engine,
    DB_MAX_OVERFLOW,
)
from app.core.database_metrics import DatabasePoolCollector
from app.core.prometheus_metrics import PrometheusMetrics
from app.core.redis_client import get_redis_client


logger = logging.getLogger("uvicorn.error")


# Prevent unbounded HTTP method labels.
KNOWN_HTTP_METHODS = {
    "GET",
    "POST",
    "PUT",
    "PATCH",
    "DELETE",
    "HEAD",
    "OPTIONS",
    "CONNECT",
    "TRACE",
}


def get_metric_method(request: Request) -> str:
    method = request.method.upper()

    if method in KNOWN_HTTP_METHODS:
        return method

    return "OTHER"


def get_metric_route(request: Request) -> str:
    route = request.scope.get("route")
    route_template = getattr(route, "path", None)

    if isinstance(route_template, str):
        return route_template

    return "unmatched"


def install_observability(app):
    counts = Counter()
    lock = Lock()

    prometheus = PrometheusMetrics()
    prometheus.registry.register(
        DatabasePoolCollector(
            engine,
            max_overflow=DB_MAX_OVERFLOW,
    )
)

    prometheus.registry.register(
        DatabaseReadinessCollector()
)

    if os.getenv("FINANCIAL_DELIVERY_METRICS") == "true":
        prometheus.registry.register(FinancialDeliveryCollector())

    app.state.prometheus_metrics = prometheus

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request, exc):
        return JSONResponse(
            status_code=422,
            content={"detail": "Invalid request data"},
        )

    @app.middleware("http")
    async def observe(request: Request, call_next):
        request_id = uuid4().hex

        span = trace.get_current_span()
        span_context = span.get_span_context()

        trace_id = (
            format(span_context.trace_id, "032x")
            if span_context.is_valid
            else None
        )

        if span.is_recording():
            span.set_attribute("ledgersplit.request_id", request_id)

        start = time.perf_counter()

        # Exclude monitoring endpoints from Prometheus
        # request metrics to avoid scrape-generated traffic.
        track_metrics = request.url.path not in {
            "/metrics",
            "/metrics/prometheus",
        }

        if track_metrics:
            prometheus.active_requests.inc()

        try:
            try:
                correlation_token = request_correlation_id.set(request_id)
                try:
                    response = await call_next(request)
                finally:
                    request_correlation_id.reset(correlation_token)

            except Exception as exc:
                logger.error(
                    json.dumps({
                        "request_id": request_id,
                        "trace_id": trace_id,
                        "method": request.method,
                        "error_type": type(exc).__name__,
                    })
                )

                response = JSONResponse(
                    status_code=500,
                    content={
                        "detail": "Internal server error"
                    },
                )

            duration_seconds = time.perf_counter() - start
            elapsed = round(duration_seconds * 1000, 2)

            response.headers["X-Request-ID"] = request_id

            response.headers[
                "X-Content-Type-Options"
            ] = "nosniff"

            # Preserve existing JSON metrics.
            with lock:
                counts["requests"] += 1

                counts["errors"] += int(
                    response.status_code >= 500
                )

                counts["latency_ms"] += elapsed

            # Record Prometheus metrics.
            if track_metrics:
                prometheus.record_request(
                    method=get_metric_method(request),
                    route=get_metric_route(request),
                    status_code=response.status_code,
                    duration_seconds=duration_seconds,
                )

            logger.info(
                json.dumps({
                    "request_id": request_id,
                    "trace_id": trace_id,
                    "method": request.method,
                    "status": response.status_code,
                    "duration_ms": elapsed,
                })
            )

            return response

        finally:
            if track_metrics:
                prometheus.active_requests.dec()

    @app.get("/health/live", include_in_schema=False)
    def live():
        return {"status": "alive"}

    @app.get("/health/ready", include_in_schema=False)
    def ready():
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))

            if os.getenv("LEDGERSPLIT_REQUIRE_REDIS_READY") == "true":
                redis = get_redis_client()
                if redis is None or not redis.ping():
                    return JSONResponse(status_code=503, content={"status": "unavailable"})

            return {"status": "ready"}

        except Exception:
            return JSONResponse(
                status_code=503,
                content={"status": "unavailable"},
            )

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        with lock:
            n = counts["requests"]

            return {
                "requests": n,
                "errors": counts["errors"],
                "mean_latency_ms": round(
                    counts["latency_ms"] / max(n, 1),
                    2,
                ),
                "error_rate": (
                    counts["errors"] / max(n, 1)
                ),
            }

    @app.get(
        "/metrics/prometheus",
        include_in_schema=False,
    )
    def prometheus_endpoint():
        return Response(
            content=prometheus.render(),
            headers={
                "Content-Type": prometheus.content_type,
                "Cache-Control": "no-store",
            },
        )
