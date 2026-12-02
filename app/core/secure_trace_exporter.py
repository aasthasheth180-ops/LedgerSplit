from collections.abc import Sequence

from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import (
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.trace import Status


ALLOWED_ATTRIBUTES = frozenset({
    "http.method",
    "http.route",
    "http.status_code",
    "http.request.method",
    "http.response.status_code",
    "ledgersplit.request_id",
    "db.system.name",
    "db.operation.batch",
    "asgi.event.type",
})


class SecureTraceExporter(SpanExporter):

    def __init__(self, exporter: SpanExporter):
        self.exporter = exporter

    def sanitize_span(self, span: ReadableSpan) -> ReadableSpan:
        attributes = {
            key: value
            for key, value in (span.attributes or {}).items()
            if key in ALLOWED_ATTRIBUTES
        }

        if span.name == "database.query":
            safe_name = "database.query"
        elif "http.route" in attributes:
            method = attributes.get(
                "http.request.method",
                attributes.get("http.method", "HTTP"),
            )
            if method not in {
                "GET", "POST", "PUT", "PATCH", "DELETE",
                "HEAD", "OPTIONS", "CONNECT", "TRACE",
            }:
                method = "HTTP"

            safe_name = f"{method} {attributes['http.route']}"
        elif "asgi.event.type" in attributes:
            safe_name = "asgi.event"
        else:
            safe_name = "application.operation"

        return ReadableSpan(
            name=safe_name,
            context=span.context,
            parent=span.parent,
            resource=span.resource,
            attributes=attributes,
            events=(),
            links=(),
            kind=span.kind,
            status=Status(span.status.status_code),
            start_time=span.start_time,
            end_time=span.end_time,
            instrumentation_scope=span.instrumentation_scope,
        )

    def export(
        self,
        spans: Sequence[ReadableSpan],
    ) -> SpanExportResult:
        sanitized_spans = [
            self.sanitize_span(span)
            for span in spans
        ]

        return self.exporter.export(sanitized_spans)

    def shutdown(self) -> None:
        self.exporter.shutdown()

    def force_flush(
        self,
        timeout_millis: int = 30000,
    ) -> bool:
        return self.exporter.force_flush(timeout_millis)