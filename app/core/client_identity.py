from ipaddress import IPv6Address, ip_address

from fastapi import Request


class ClientIdentityError(RuntimeError):
    pass


def get_client_ip(request: Request) -> str:
    if request.client is None:
        raise ClientIdentityError(
            "Client address is unavailable"
        )

    try:
        address = ip_address(request.client.host)

    except ValueError as exc:
        raise ClientIdentityError(
            "Invalid client address"
        ) from exc

    if isinstance(address, IPv6Address):
        if address.ipv4_mapped is not None:
            address = address.ipv4_mapped

    return str(address)