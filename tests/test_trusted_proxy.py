from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
import pytest

from app.core.client_identity import get_client_ip
from app.core.trusted_proxy import TrustedProxyMiddleware


@pytest.fixture
def proxy_client():
    app = FastAPI()

    @app.get("/identity")
    def identity(request: Request):
        return {"ip": get_client_ip(request), "headers": sorted(request.headers.keys())}

    @app.get("/health/live")
    def live():
        return {"status": "alive"}

    app.add_middleware(TrustedProxyMiddleware, token="a" * 64)
    return TestClient(app)


def test_forwarding_headers_cannot_authenticate_direct_access(proxy_client):
    response = proxy_client.get("/identity", headers={
        "X-Forwarded-For": "192.0.2.1", "X-Real-IP": "192.0.2.1",
        "X-Ledgersplit-Client-IP": "192.0.2.1",
    })
    assert response.status_code == 403
    assert proxy_client.get("/health/live").status_code == 200


def test_authenticated_proxy_uses_only_normalized_assertion(proxy_client):
    response = proxy_client.get("/identity", headers={
        "X-Ledgersplit-Proxy-Token": "a" * 64,
        "X-Ledgersplit-Client-IP": "::ffff:192.0.2.1",
        "Forwarded": "for=192.0.2.2",
        "X-Forwarded-For": "192.0.2.2",
    })
    assert response.status_code == 200
    assert response.json()["ip"] == "192.0.2.1"
    assert not any(header.startswith(("x-forwarded", "x-ledgersplit", "forwarded"))
                   for header in response.json()["headers"])


@pytest.mark.parametrize("address", ["192.0.2.1, 192.0.2.2", "::1%foo", "192.0.2.1:80"])
def test_proxy_rejects_ambiguous_addresses(proxy_client, address):
    assert proxy_client.get("/identity", headers=[
        ("X-Ledgersplit-Proxy-Token", "a" * 64),
        ("X-Ledgersplit-Client-IP", address),
    ]).status_code == 403


def test_proxy_rejects_wrong_and_duplicate_credentials(proxy_client):
    for tokens in (["b" * 64], ["a" * 64, "a" * 64]):
        assert proxy_client.get("/identity", headers=[
            *(("X-Ledgersplit-Proxy-Token", token) for token in tokens),
            ("X-Ledgersplit-Client-IP", "192.0.2.1"),
        ]).status_code == 403
