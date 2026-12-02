from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)
from opentelemetry.trace import Status, StatusCode

import pytest

from app.core.secure_trace_exporter import SecureTraceExporter


SECRET = "FAKE_SENSITIVE_VALUE_123"


@pytest.fixture
def tracing():
    memory_exporter = InMemorySpanExporter()
    secure_exporter = SecureTraceExporter(memory_exporter)

    provider = TracerProvider()
    provider.add_span_processor(
        SimpleSpanProcessor(secure_exporter)
    )

    tracer = provider.get_tracer("ledgersplit.test")

    try:
        yield tracer, memory_exporter
    finally:
        provider.shutdown()


def test_sensitive_http_attributes_removed(tracing):
    tracer, exporter = tracing

    with tracer.start_as_current_span("GET /test") as span:
        span.set_attribute("http.method", "GET")
        span.set_attribute("http.route", "/test")
        span.set_attribute("http.status_code", 200)

        span.set_attribute(
            "http.url",
            f"http://localhost/test?token={SECRET}",
        )
        span.set_attribute("http.target", f"/test?token={SECRET}")
        span.set_attribute("http.user_agent", SECRET)
        span.set_attribute("net.peer.ip", "192.0.2.1")

    exported = exporter.get_finished_spans()[0]

    assert "http.url" not in exported.attributes
    assert "http.target" not in exported.attributes
    assert "http.user_agent" not in exported.attributes
    assert "net.peer.ip" not in exported.attributes

    assert exported.attributes["http.method"] == "GET"
    assert exported.attributes["http.route"] == "/test"
    assert exported.attributes["http.status_code"] == 200


def test_passwords_tokens_and_cookies_removed(tracing):
    tracer, exporter = tracing

    with tracer.start_as_current_span("authentication") as span:
        span.set_attribute("password", SECRET)
        span.set_attribute("access_token", SECRET)
        span.set_attribute("refresh_token", SECRET)
        span.set_attribute("http.request.header.authorization", SECRET)
        span.set_attribute("http.request.header.cookie", SECRET)

    exported = exporter.get_finished_spans()[0]

    assert SECRET not in exported.to_json()
    assert len(exported.attributes) == 0


def test_exception_details_removed(tracing):
    tracer, exporter = tracing

    with tracer.start_as_current_span("failure") as span:
        span.record_exception(RuntimeError(SECRET))
        span.set_status(Status(StatusCode.ERROR, SECRET))

    exported = exporter.get_finished_spans()[0]

    assert len(exported.events) == 0
    assert exported.status.status_code == StatusCode.ERROR
    assert exported.status.description is None
    assert SECRET not in exported.to_json()


def test_sensitive_span_name_removed(tracing):
    tracer, exporter = tracing

    with tracer.start_as_current_span(f"operation-{SECRET}"):
        pass

    exported = exporter.get_finished_spans()[0]

    assert exported.name == "application.operation"
    assert SECRET not in exported.to_json()


def test_request_and_trace_ids_preserved(tracing):
    tracer, exporter = tracing

    request_id = "a" * 32

    with tracer.start_as_current_span("GET /test") as span:
        span.set_attribute("http.method", "GET")
        span.set_attribute("http.route", "/test")
        span.set_attribute("ledgersplit.request_id", request_id)

        original_context = span.get_span_context()

    exported = exporter.get_finished_spans()[0]

    assert exported.context.trace_id == original_context.trace_id
    assert exported.context.span_id == original_context.span_id
    assert exported.attributes["ledgersplit.request_id"] == request_id


def test_database_span_preserved(tracing):
    tracer, exporter = tracing

    with tracer.start_as_current_span("database.query") as span:
        span.set_attribute("db.system.name", "postgresql")
        span.set_attribute("db.operation.batch", False)
        span.set_attribute("db.statement", f"SELECT '{SECRET}'")

    exported = exporter.get_finished_spans()[0]

    assert exported.name == "database.query"
    assert exported.attributes["db.system.name"] == "postgresql"
    assert exported.attributes["db.operation.batch"] is False
    assert "db.statement" not in exported.attributes
    assert SECRET not in exported.to_json()


def test_parent_child_relationship_preserved(tracing):
    tracer, exporter = tracing

    with tracer.start_as_current_span("parent") as parent:
        parent_context = parent.get_span_context()

        with tracer.start_as_current_span("database.query"):
            pass

    spans = exporter.get_finished_spans()

    assert len(spans) == 2

    child = next(
        span for span in spans
        if span.name == "database.query"
    )

    assert child.parent.span_id == parent_context.span_id
    assert child.context.trace_id == parent_context.trace_id


def test_span_timing_preserved(tracing):
    tracer, exporter = tracing

    with tracer.start_as_current_span("database.query"):
        pass

    exported = exporter.get_finished_spans()[0]

    assert exported.start_time is not None
    assert exported.end_time is not None
    assert exported.end_time >= exported.start_time