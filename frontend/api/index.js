import { isIP } from "node:net";

const requestHeaders = [
  "accept", "authorization", "content-encoding", "content-type", "cookie",
  "idempotency-key", "origin", "access-control-request-headers",
  "access-control-request-method", "range", "if-range",
];
const privateHeaders = new Set([
  "connection", "content-encoding", "content-length", "keep-alive", "proxy-authenticate",
  "proxy-authorization", "set-cookie", "te", "trailer", "transfer-encoding", "upgrade",
  "x-ledgersplit-proxy-token", "x-ledgersplit-client-ip",
  "vercel-cdn-cache-control", "cdn-cache-control", "surrogate-control",
]);

function errorResponse(status, detail) {
  return Response.json({ detail }, { status, headers: { "Cache-Control": "no-store" } });
}

export default {
  async fetch(request) {
    const token = process.env.LEDGERSPLIT_PROXY_TOKEN;
    // Vercel sets this header at ingress. Never fall back to client headers.
    const client = request.headers.get("x-vercel-forwarded-for");
    if (process.env.VERCEL !== "1" || !/^[a-f0-9]{64}$/.test(token ?? "")) {
      return errorResponse(503, "API proxy unavailable");
    }
    if (!client || client.includes("%") || !isIP(client)) {
      return errorResponse(400, "Missing or invalid client address");
    }

    const incoming = new URL(request.url);
    if (incoming.pathname !== "/api" && !incoming.pathname.startsWith("/api/")) {
      return errorResponse(404, "Not found");
    }
    let path;
    try {
      path = decodeURIComponent(incoming.pathname.slice(4));
    } catch {
      return errorResponse(400, "Invalid API path");
    }
    if (/^\/metrics(?:\/|$)/.test(path)) return errorResponse(404, "Not found");
    if (path.startsWith("//") || path.includes("\\") || path.split("/").some(part => part === "." || part === "..")) {
      return errorResponse(400, "Invalid API path");
    }

    // Use a fixed upstream and set path/query separately. Do not resolve a client URL against it.
    const upstream = new URL("https://ledgersplit-b158.onrender.com");
    upstream.pathname = incoming.pathname.slice(4);
    upstream.search = incoming.search;
    const headers = new Headers({ "accept-encoding": "identity" });
    for (const name of requestHeaders) {
      const value = request.headers.get(name);
      if (value !== null) headers.set(name, value);
    }
    headers.set("x-ledgersplit-client-ip", client);
    headers.set("x-ledgersplit-proxy-token", token);

    const timeout = AbortSignal.timeout(55_000);
    try {
      const response = await fetch(upstream, {
        method: request.method, headers, body: request.body, duplex: "half",
        redirect: "manual", signal: AbortSignal.any([request.signal, timeout]),
      });
      const connectionHeaders = new Set((response.headers.get("connection") ?? "")
        .split(",").map(name => name.trim().toLowerCase()));
      const outgoing = new Headers();
      for (const [name, value] of response.headers) {
        if (!privateHeaders.has(name) && !connectionHeaders.has(name)) outgoing.append(name, value);
      }
      if (!connectionHeaders.has("set-cookie")) {
        for (const cookie of response.headers.getSetCookie()) outgoing.append("set-cookie", cookie);
      }
      const location = outgoing.get("location");
      if (location) {
        const target = new URL(location, upstream);
        if (target.host === upstream.host) {
          outgoing.set("location", "/api" + target.pathname + target.search + target.hash);
        }
      }
      outgoing.set("cache-control", "no-store");
      return new Response(response.body, { status: response.status, headers: outgoing });
    } catch {
      return errorResponse(timeout.aborted ? 504 : 502, "API upstream unavailable");
    }
  },
};
