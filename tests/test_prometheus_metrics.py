import pytest

from app.core.prometheus_metrics import PrometheusMetrics


@pytest.fixture
def metrics():
    return PrometheusMetrics()


def test_successful_request_counter(metrics):
    metrics.record_request("GET", "/health", 200, 0.025)

    value = metrics.registry.get_sample_value(
        "ledgersplit_http_requests_total",
        {
            "method": "GET",
            "route": "/health",
            "status": "200",
        },
    )

    assert value == 1.0


def test_multiple_requests_increment_counter(metrics):
    for _ in range(3):
        metrics.record_request("GET", "/health", 200, 0.01)

    value = metrics.registry.get_sample_value(
        "ledgersplit_http_requests_total",
        {
            "method": "GET",
            "route": "/health",
            "status": "200",
        },
    )

    assert value == 3.0


def test_server_error_counter(metrics):
    metrics.record_request("GET", "/health", 500, 0.5)

    value = metrics.registry.get_sample_value(
        "ledgersplit_http_errors_total",
        {
            "method": "GET",
            "route": "/health",
        },
    )

    assert value == 1.0


def test_client_error_not_counted_as_server_error(metrics):
    metrics.record_request("POST", "/expenses", 422, 0.02)

    value = metrics.registry.get_sample_value(
        "ledgersplit_http_errors_total",
        {
            "method": "POST",
            "route": "/expenses",
        },
    )

    assert value in (None, 0.0)


def test_histogram_observation_count(metrics):
    metrics.record_request("GET", "/health", 200, 0.025)
    metrics.record_request("GET", "/health", 200, 0.5)

    value = metrics.registry.get_sample_value(
        "ledgersplit_http_request_duration_seconds_count",
        {
            "method": "GET",
            "route": "/health",
        },
    )

    assert value == 2.0


def test_histogram_duration_sum(metrics):
    metrics.record_request("GET", "/health", 200, 0.025)
    metrics.record_request("GET", "/health", 200, 0.5)

    value = metrics.registry.get_sample_value(
        "ledgersplit_http_request_duration_seconds_sum",
        {
            "method": "GET",
            "route": "/health",
        },
    )

    assert value == pytest.approx(0.525)


def test_active_requests_gauge(metrics):
    metric_name = "ledgersplit_http_active_requests"

    assert metrics.registry.get_sample_value(metric_name) == 0

    metrics.active_requests.inc()
    metrics.active_requests.inc()

    assert metrics.registry.get_sample_value(metric_name) == 2

    metrics.active_requests.dec()

    assert metrics.registry.get_sample_value(metric_name) == 1

    metrics.active_requests.dec()

    assert metrics.registry.get_sample_value(metric_name) == 0


def test_registry_isolation():
    first = PrometheusMetrics()
    second = PrometheusMetrics()

    first.record_request("GET", "/health", 200, 0.01)

    labels = {
        "method": "GET",
        "route": "/health",
        "status": "200",
    }

    assert first.registry.get_sample_value(
        "ledgersplit_http_requests_total",
        labels,
    ) == 1.0

    assert second.registry.get_sample_value(
        "ledgersplit_http_requests_total",
        labels,
    ) is None


def test_metrics_rendering(metrics):
    metrics.record_request("GET", "/health", 200, 0.025)

    output = metrics.render()

    assert isinstance(output, bytes)
    assert b"ledgersplit_http_requests_total" in output
    assert b"ledgersplit_http_active_requests" in output


def test_prometheus_content_type(metrics):
    assert metrics.content_type.startswith("text/plain")