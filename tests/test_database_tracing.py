import pytest

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)
from opentelemetry.trace import StatusCode, SpanKind

from app.core.database_tracing import (
    install_database_tracing,
    uninstall_database_tracing,
)


@pytest.fixture
def tracing_database():
    engine = create_engine("sqlite:///:memory:")

    exporter = InMemorySpanExporter()
    provider = TracerProvider()

    provider.add_span_processor(
        SimpleSpanProcessor(exporter)
    )

    install_database_tracing(engine, provider)

    try:
        yield engine, provider, exporter
    finally:
        uninstall_database_tracing(engine)
        engine.dispose()
        provider.shutdown()


def test_database_query_span(tracing_database):
    engine, provider, exporter = tracing_database

    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1"))

        assert result.scalar() == 1

    spans = exporter.get_finished_spans()

    assert len(spans) == 1
    assert spans[0].name == "database.query"
    assert spans[0].kind == SpanKind.CLIENT
    assert spans[0].end_time >= spans[0].start_time


def test_database_parent_child_relationship(tracing_database):
    engine, provider, exporter = tracing_database

    tracer = provider.get_tracer("test")

    with tracer.start_as_current_span("http.request") as parent:
        parent_context = parent.get_span_context()

        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

    spans = exporter.get_finished_spans()

    database_span = next(
        span for span in spans
        if span.name == "database.query"
    )

    assert database_span.parent.span_id == parent_context.span_id
    assert database_span.context.trace_id == parent_context.trace_id


def test_database_error_span(tracing_database):
    engine, provider, exporter = tracing_database

    with pytest.raises(SQLAlchemyError):
        with engine.connect() as connection:
            connection.execute(
                text("SELECT * FROM nonexistent_table")
            )

    spans = exporter.get_finished_spans()

    assert len(spans) == 1
    assert spans[0].status.status_code == StatusCode.ERROR
    assert spans[0].status.description is None
    assert len(spans[0].events) == 0


def test_sensitive_sql_not_recorded(tracing_database):
    engine, provider, exporter = tracing_database

    secret = "FAKE_DATABASE_SECRET_123"

    with engine.connect() as connection:
        connection.execute(
            text("SELECT :secret"),
            {"secret": secret},
        )

    span = exporter.get_finished_spans()[0]

    assert secret not in span.to_json()
    assert "db.statement" not in span.attributes
    assert "db.query.text" not in span.attributes


def test_duplicate_listener_prevention(tracing_database):
    engine, provider, exporter = tracing_database

    install_database_tracing(engine, provider)
    install_database_tracing(engine, provider)

    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))

    spans = exporter.get_finished_spans()

    assert len(spans) == 1


def test_listener_cleanup(tracing_database):
    engine, provider, exporter = tracing_database

    uninstall_database_tracing(engine)

    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))

    assert len(exporter.get_finished_spans()) == 0


def test_repeated_cleanup_is_safe(tracing_database):
    engine, provider, exporter = tracing_database

    uninstall_database_tracing(engine)
    uninstall_database_tracing(engine)

    assert engine._ledgersplit_tracing_listeners == ()


def test_listener_reinstallation(tracing_database):
    engine, provider, exporter = tracing_database

    uninstall_database_tracing(engine)
    install_database_tracing(engine, provider)

    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))

    assert len(exporter.get_finished_spans()) == 1