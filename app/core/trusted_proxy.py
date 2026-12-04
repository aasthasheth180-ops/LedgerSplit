import hmac
from ipaddress import ip_address
import re

from starlette.responses import JSONResponse


TOKEN_HEADER = b"x-ledgersplit-proxy-token"
CLIENT_HEADER = b"x-ledgersplit-client-ip"
HEALTH_PATHS = {"/health/live", "/health/ready"}
UNTRUSTED_HEADERS = {
    TOKEN_HEADER, CLIENT_HEADER, b"forwarded", b"x-real-ip",
}


class TrustedProxyMiddleware:
    def __init__(self, app, token: str, *, allow_direct_metrics: bool = True):
        if not re.fullmatch(r"[0-9a-f]{64}", token):
            raise ValueError("Invalid trusted proxy token configuration")
        self.app = app
        self.token = token.encode("ascii")
        self.operational_paths = HEALTH_PATHS | ({"/metrics/prometheus"} if allow_direct_metrics else set())

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = scope["headers"]
        tokens = [value for name, value in headers if name == TOKEN_HEADER]
        addresses = [value for name, value in headers if name == CLIENT_HEADER]
        clean_headers = [
            (name, value) for name, value in headers
            if name not in UNTRUSTED_HEADERS and not name.startswith(b"x-forwarded-")
        ]
        scoped = {**scope, "headers": clean_headers}

        # Kubelet and Prometheus use internal operational endpoints directly.
        if scope["method"] in {"GET", "HEAD"} and scope["path"] in self.operational_paths:
            await self.app(scoped, receive, send)
            return

        if len(tokens) == 1 and hmac.compare_digest(tokens[0], self.token) and len(addresses) == 1:
            try:
                raw = addresses[0].decode("ascii")
                if "%" in raw:
                    raise ValueError("Scoped addresses are unsupported")
                address = ip_address(raw)
            except (ValueError, UnicodeError):
                pass
            else:
                scoped["client"] = (str(address), 0)
                await self.app(scoped, receive, send)
                return

        response = JSONResponse({"detail": "Trusted proxy required"}, status_code=403)
        await response(scope, receive, send)
