import pytest
from starlette.requests import Request

from app.core.client_identity import (
    ClientIdentityError,
    get_client_ip,
)


def make_request(host, headers=None):
    return Request(
        {
            "type": "http",
            "scheme": "http",
            "client": (host, 12345) if host is not None else None,
            "headers": headers or [],
        }
    )


# --------------------------------------------------
# IPv4 and IPv6 normalization
# --------------------------------------------------

@pytest.mark.parametrize(
    "host, expected",
    [
        ("127.0.0.1", "127.0.0.1"),
        ("192.168.1.10", "192.168.1.10"),
        ("10.0.0.5", "10.0.0.5"),
        ("203.0.113.25", "203.0.113.25"),
        ("::1", "::1"),
        ("2001:db8::1", "2001:db8::1"),
        (
            "2001:0db8:0000:0000:0000:0000:0000:0001",
            "2001:db8::1",
        ),
        ("::ffff:192.168.1.10", "192.168.1.10"),
        ("::ffff:c0a8:010a", "192.168.1.10"),
    ],
)
def test_client_ip_normalization(host, expected):
    request = make_request(host)

    assert get_client_ip(request) == expected


# --------------------------------------------------
# Invalid client addresses
# --------------------------------------------------

@pytest.mark.parametrize(
    "host",
    [
        "",
        "invalid",
        "testclient",
        "999.999.999.999",
        "192.168.1.10:8080",
        "192.168.1.10, 10.0.0.1",
        "localhost",
    ],
)
def test_invalid_client_address(host):
    request = make_request(host)

    with pytest.raises(ClientIdentityError):
        get_client_ip(request)


def test_missing_client_address():
    request = make_request(None)

    with pytest.raises(ClientIdentityError):
        get_client_ip(request)


# --------------------------------------------------
# Spoofed headers
# --------------------------------------------------

@pytest.mark.parametrize(
    "headers",
    [
        [(b"x-forwarded-for", b"8.8.8.8")],
        [(b"x-real-ip", b"8.8.8.8")],
        [(b"forwarded", b"for=8.8.8.8")],
        [
            (
                b"x-forwarded-for",
                b"8.8.8.8, 10.0.0.1",
            )
        ],
        [
            (b"x-forwarded-for", b"8.8.8.8"),
            (b"x-real-ip", b"1.1.1.1"),
            (b"forwarded", b"for=203.0.113.25"),
        ],
    ],
)
def test_spoofed_headers_are_ignored(headers):
    request = make_request(
        "192.168.1.10",
        headers=headers,
    )

    assert get_client_ip(request) == "192.168.1.10"


def test_spoofed_header_cannot_replace_missing_client():
    request = make_request(
        None,
        headers=[
            (b"x-forwarded-for", b"8.8.8.8"),
        ],
    )

    with pytest.raises(ClientIdentityError):
        get_client_ip(request)


def test_ipv4_and_mapped_ipv6_have_same_identity():
    ipv4 = make_request("192.168.1.10")
    ipv6 = make_request("::ffff:192.168.1.10")

    assert get_client_ip(ipv4) == get_client_ip(ipv6)


def test_equivalent_ipv6_addresses_have_same_identity():
    first = make_request("2001:db8::1")
    second = make_request(
        "2001:0db8:0000:0000:0000:0000:0000:0001"
    )

    assert get_client_ip(first) == get_client_ip(second)