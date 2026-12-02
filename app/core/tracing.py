import os

from fastapi import FastAPI
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from app.core.secure_trace_exporter import SecureTraceExporter
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
    OTLPSpanExporter,
)
from opentelemetry.instrumentation.fastapi import (
    FastAPIInstrumentor,
)
from app.core.database_tracing import install_database_tracing

from app.core.config import settings
from app.db.database import engine


def create_tracer_provider() -> TracerProvider:
    resource = Resource.create({
        "service.name": "ledgersplit-api",
        "service.version": settings.APP_VERSION,
        "deployment.environment.name": "development",
    })

    provider = TracerProvider(resource=resource)

    exporter = OTLPSpanExporter(
        endpoint=os.getenv(
            "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT",
            "http://127.0.0.1:4318/v1/traces",
        ),
        timeout=5,
    )

    secure_exporter = SecureTraceExporter(exporter)

    provider.add_span_processor(
        BatchSpanProcessor(secure_exporter)
    )

    return provider


def install_tracing(app: FastAPI) -> None:
    enabled = os.getenv(
        "OTEL_ENABLED", "false"
    ).lower() == "true"

    if not enabled:
        return

    provider = create_tracer_provider()

    app.state.tracer_provider = provider

    FastAPIInstrumentor.instrument_app(
        app,
        tracer_provider=provider,
        excluded_urls="metrics,health/live",
        http_capture_headers_server_request=[],
        http_capture_headers_server_response=[],
    )

    install_database_tracing(engine, provider)