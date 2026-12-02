import json
import logging
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

from app.core.observability import install_observability
from app.core.secure_trace_exporter import SecureTraceExporter
from app.core import tracing


SECRET = "FAKE_HTTP_SECRET_123"


@pytest.fixture
def traced_client():
    app = FastAPI()
    install_observability(app)

    exporter = InMemorySpanExporter()
    provider = TracerProvider()

    provider.add_span_processor(
        SimpleSpanProcessor(
            SecureTraceExporter(exporter)
        )
    )

    @app.get("/test/success")
    def success():
        return {"status": "ok"}

    @app.get("/test/failure")
    def failure():
        raise RuntimeError(SECRET)

    FastAPIInstrumentor.instrument_app(
        app,
        tracer_provider=provider,
        excluded_urls="metrics,health/live",
        http_capture_headers_server_request=[],
        http_capture_headers_server_response=[],
    )

    try:
        with TestClient(app) as client:
            yield client, exporter
    finally:
        FastAPIInstrumentor.uninstrument_app(app)
        provider.shutdown()


def test_http_trace_generated(traced_client):
    client, exporter = traced_client

    response = client.get("/test/success")

    assert response.status_code == 200

    spans = exporter.get_finished_spans()

    assert any(
        span.name == "GET /test/success"
        for span in spans
    )


def test_http_sensitive_data_removed(traced_client):
    client, exporter = traced_client

    response = client.get(
        "/test/success",
        params={"token": SECRET},
        headers={
            "Authorization": f"Bearer {SECRET}",
            "Cookie": f"session={SECRET}",
        },
    )

    assert response.status_code == 200

    spans = exporter.get_finished_spans()

    assert len(spans) > 0

    for span in spans:
        assert SECRET not in span.to_json()


def test_http_exception_data_removed(traced_client):
    client, exporter = traced_client

    response = client.get("/test/failure")

    assert response.status_code == 500

    spans = exporter.get_finished_spans()

    assert len(spans) > 0

    for span in spans:
        assert SECRET not in span.to_json()


def test_request_id_correlation(traced_client):
    client, exporter = traced_client

    response = client.get("/test/success")

    request_id = response.headers["X-Request-ID"]

    spans = exporter.get_finished_spans()

    assert any(
        span.attributes.get("ledgersplit.request_id")
        == request_id
        for span in spans
    )


def test_trace_id_log_correlation(traced_client, caplog):
    client, exporter = traced_client

    with caplog.at_level(
        logging.INFO,
        logger="uvicorn.error",
    ):
        response = client.get("/test/success")

    request_id = response.headers["X-Request-ID"]

    entries = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name == "uvicorn.error"
        and record.getMessage().startswith("{")
    ]

    entry = next(
        item for item in entries
        if item.get("request_id") == request_id
        and "status" in item
    )

    assert entry["trace_id"] is not None

    spans = exporter.get_finished_spans()

    assert any(
        format(span.context.trace_id, "032x")
        == entry["trace_id"]
        for span in spans
    )


@pytest.mark.parametrize(
    "endpoint",
    [
        "/health/live",
        "/metrics",
        "/metrics/prometheus",
    ],
)
def test_monitoring_endpoints_excluded(
    traced_client,
    endpoint,
):
    client, exporter = traced_client

    exporter.clear()

    response = client.get(endpoint)

    assert response.status_code == 200
    assert len(exporter.get_finished_spans()) == 0


def test_tracing_disabled(monkeypatch):
    monkeypatch.setenv("OTEL_ENABLED", "false")

    factory = MagicMock()

    monkeypatch.setattr(
        tracing,
        "create_tracer_provider",
        factory,
    )

    app = FastAPI()

    tracing.install_tracing(app)

    factory.assert_not_called()

    assert not hasattr(
        app.state,
        "tracer_provider",
    )