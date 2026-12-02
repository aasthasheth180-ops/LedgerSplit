import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.observability import install_observability


class ExpenseInput(BaseModel):
    amount: int


@pytest.fixture
def monitored_app():
    app = FastAPI()

    install_observability(app)

    @app.get("/test/success")
    def success():
        return {"status": "ok"}

    @app.get("/test/failure")
    def failure():
        raise RuntimeError("sensitive-test-error")

    @app.get("/test/groups/{group_id}")
    def get_group(group_id: int):
        return {"group_id": group_id}

    @app.post("/test/validate")
    def validate(payload: ExpenseInput):
        return payload

    return app


@pytest.fixture
def monitored_client(monitored_app):
    with TestClient(monitored_app) as client:
        yield client


@pytest.fixture
def registry(monitored_app):
    return monitored_app.state.prometheus_metrics.registry


def test_successful_request_is_recorded(
    monitored_client, registry
):
    response = monitored_client.get("/test/success")

    assert response.status_code == 200

    assert registry.get_sample_value(
        "ledgersplit_http_requests_total",
        {
            "method": "GET",
            "route": "/test/success",
            "status": "200",
        },
    ) == 1.0


def test_server_failure_is_recorded(
    monitored_client, registry
):
    response = monitored_client.get("/test/failure")

    assert response.status_code == 500

    assert registry.get_sample_value(
        "ledgersplit_http_errors_total",
        {
            "method": "GET",
            "route": "/test/failure",
        },
    ) == 1.0

    assert registry.get_sample_value(
        "ledgersplit_http_requests_total",
        {
            "method": "GET",
            "route": "/test/failure",
            "status": "500",
        },
    ) == 1.0


def test_validation_error_is_not_server_error(
    monitored_client, registry
):
    response = monitored_client.post(
        "/test/validate",
        json={"amount": "invalid"},
    )

    assert response.status_code == 422

    assert registry.get_sample_value(
        "ledgersplit_http_requests_total",
        {
            "method": "POST",
            "route": "/test/validate",
            "status": "422",
        },
    ) == 1.0

    assert registry.get_sample_value(
        "ledgersplit_http_errors_total",
        {
            "method": "POST",
            "route": "/test/validate",
        },
    ) in (None, 0.0)


def test_dynamic_routes_are_normalized(
    monitored_client, registry
):
    for group_id in (101, 102, 103):
        response = monitored_client.get(
            f"/test/groups/{group_id}"
        )
        assert response.status_code == 200

    assert registry.get_sample_value(
        "ledgersplit_http_requests_total",
        {
            "method": "GET",
            "route": "/test/groups/{group_id}",
            "status": "200",
        },
    ) == 3.0


def test_unknown_routes_are_normalized(
    monitored_client, registry
):
    for path in ("/unknown/123", "/unknown/456"):
        response = monitored_client.get(path)
        assert response.status_code == 404

    assert registry.get_sample_value(
        "ledgersplit_http_requests_total",
        {
            "method": "GET",
            "route": "unmatched",
            "status": "404",
        },
    ) == 2.0


def test_latency_is_recorded(
    monitored_client, registry
):
    monitored_client.get("/test/success")

    labels = {
        "method": "GET",
        "route": "/test/success",
    }

    assert registry.get_sample_value(
        "ledgersplit_http_request_duration_seconds_count",
        labels,
    ) == 1.0

    assert registry.get_sample_value(
        "ledgersplit_http_request_duration_seconds_sum",
        labels,
    ) > 0


def test_active_requests_cleanup_after_success(
    monitored_client, registry
):
    monitored_client.get("/test/success")

    assert registry.get_sample_value(
        "ledgersplit_http_active_requests"
    ) == 0.0


def test_active_requests_cleanup_after_failure(
    monitored_client, registry
):
    monitored_client.get("/test/failure")

    assert registry.get_sample_value(
        "ledgersplit_http_active_requests"
    ) == 0.0


def test_monitoring_endpoints_are_excluded(
    monitored_client, registry
):
    monitored_client.get("/metrics")
    monitored_client.get("/metrics/prometheus")
    monitored_client.get("/metrics/prometheus")

    for route in ("/metrics", "/metrics/prometheus"):
        assert registry.get_sample_value(
            "ledgersplit_http_requests_total",
            {
                "method": "GET",
                "route": route,
                "status": "200",
            },
        ) is None


def test_prometheus_endpoint_response(monitored_client):
    monitored_client.get("/test/success")

    response = monitored_client.get(
        "/metrics/prometheus"
    )

    assert response.status_code == 200

    assert response.headers[
        "content-type"
    ].startswith("text/plain")

    assert response.headers["cache-control"] == "no-store"

    assert "ledgersplit_http_requests_total" in response.text

    assert "ledgersplit_db_pool_size" in response.text


def test_sensitive_values_not_exposed(monitored_client):
    monitored_client.get(
        "/test/failure?token=secret-query-value",
        headers={
            "Authorization": "Bearer secret-auth-value"
        },
    )

    monitored_client.get("/test/groups/987654321")

    response = monitored_client.get("/metrics/prometheus")

    assert "secret-query-value" not in response.text
    assert "secret-auth-value" not in response.text
    assert "sensitive-test-error" not in response.text
    assert "/test/groups/987654321" not in response.text