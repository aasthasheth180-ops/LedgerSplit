from prometheus_client import (
    CollectorRegistry,
    Counter,
    Histogram,
    Gauge,
    generate_latest,
    CONTENT_TYPE_LATEST,
)


class PrometheusMetrics:

    def __init__(self):
        self.registry = CollectorRegistry()

        self.http_requests = Counter(
            "ledgersplit_http_requests_total",
            "Total HTTP requests processed",
            ["method", "route", "status"],
            registry=self.registry,
        )

        self.http_errors = Counter(
            "ledgersplit_http_errors_total",
            "Total HTTP server errors",
            ["method", "route"],
            registry=self.registry,
        )

        self.http_duration = Histogram(
            "ledgersplit_http_request_duration_seconds",
            "HTTP request processing duration in seconds",
            ["method", "route"],
            buckets=(
                0.005,
                0.01,
                0.025,
                0.05,
                0.1,
                0.25,
                0.5,
                1.0,
                2.5,
                5.0,
                10.0,
                30.0,
                60.0,
            ),
            registry=self.registry,
        )

        self.active_requests = Gauge(
            "ledgersplit_http_active_requests",
            "Number of HTTP requests currently being processed",
            registry=self.registry,
        )

    def record_request(
        self,
        method: str,
        route: str,
        status_code: int,
        duration_seconds: float,
    ) -> None:

        self.http_requests.labels(
            method=method,
            route=route,
            status=str(status_code),
        ).inc()

        self.http_duration.labels(
            method=method,
            route=route,
        ).observe(duration_seconds)

        if status_code >= 500:
            self.http_errors.labels(
                method=method,
                route=route,
            ).inc()

    def render(self) -> bytes:
        return generate_latest(self.registry)

    @property
    def content_type(self) -> str:
        return CONTENT_TYPE_LATEST