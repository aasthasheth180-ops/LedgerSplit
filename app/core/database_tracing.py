from sqlalchemy import event
from opentelemetry.trace import SpanKind, Status, StatusCode


def install_database_tracing(engine, provider):
    if getattr(engine, "_ledgersplit_tracing_listeners", None):
        return

    tracer = provider.get_tracer("ledgersplit.database")

    def before_execute(
        conn, cursor, statement,
        parameters, context, executemany
    ):
        span = tracer.start_span(
            "database.query",
            kind=SpanKind.CLIENT,
        )

        span.set_attribute("db.system.name", "postgresql")
        span.set_attribute("db.operation.batch", executemany)

        context._ledgersplit_span = span

    def after_execute(
        conn, cursor, statement,
        parameters, context, executemany
    ):
        span = getattr(context, "_ledgersplit_span", None)

        if span is not None:
            span.end()
            context._ledgersplit_span = None

    def handle_error(exception_context):
        context = exception_context.execution_context

        span = getattr(context, "_ledgersplit_span", None)

        if span is not None:
            span.set_status(Status(StatusCode.ERROR))
            span.end()
            context._ledgersplit_span = None

    listeners = (
        ("before_cursor_execute", before_execute),
        ("after_cursor_execute", after_execute),
        ("handle_error", handle_error),
    )

    for event_name, listener in listeners:
        event.listen(engine, event_name, listener)

    engine._ledgersplit_tracing_listeners = listeners


def uninstall_database_tracing(engine):
    listeners = getattr(
        engine,
        "_ledgersplit_tracing_listeners",
        (),
    )

    for event_name, listener in listeners:
        if event.contains(engine, event_name, listener):
            event.remove(engine, event_name, listener)

    engine._ledgersplit_tracing_listeners = ()