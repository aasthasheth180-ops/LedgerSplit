// @vitest-environment node
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import proxy from "../api/index.js";

const token = "a".repeat(64);
const endpoint = "https://example.test/api";
const ingress = { "x-vercel-forwarded-for": "2001:db8::1" };
let upstream;

beforeEach(() => {
  vi.stubEnv("VERCEL", "1");
  vi.stubEnv("LEDGERSPLIT_PROXY_TOKEN", token);
  upstream = vi.fn();
  vi.stubGlobal("fetch", upstream);
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

it("forwards multipart bytes, query parameters and only approved request headers", async () => {
  const body = new Uint8Array([0, 255, 13, 10]);
  upstream.mockImplementation(async (url, options) => {
    expect(url.href).toBe("https://ledgersplit-b158.onrender.com/groups/1/documents?tag=a&tag=b");
    expect(options.method).toBe("POST");
    expect(options.headers.get("origin")).toBe("https://example.test");
    expect(options.headers.get("authorization")).toBe("Bearer synthetic");
    expect(options.headers.get("cookie")).toBe("ledgersplit_refresh=fixture");
    expect(options.headers.get("content-type")).toBe("multipart/form-data; boundary=test");
    expect(options.headers.get("idempotency-key")).toBe("fixture");
    expect(options.headers.get("x-ledgersplit-client-ip")).toBe("2001:db8::1");
    expect(options.headers.get("x-ledgersplit-proxy-token")).toBe(token);
    for (const header of ["forwarded", "x-forwarded-for", "x-real-ip", "x-vercel-forwarded-for", "host"]) {
      expect(options.headers.has(header)).toBe(false);
    }
    expect(new Uint8Array(await new Response(options.body).arrayBuffer())).toEqual(body);
    return new Response(body, { status: 201, headers: { "content-type": "image/png" } });
  });
  const response = await proxy.fetch(new Request(endpoint + "/groups/1/documents?tag=a&tag=b", {
    method: "POST", body, headers: {
      ...ingress, origin: "https://example.test", authorization: "Bearer synthetic",
      cookie: "ledgersplit_refresh=fixture", "content-type": "multipart/form-data; boundary=test",
      "idempotency-key": "fixture", forwarded: "for=192.0.2.1", "x-forwarded-for": "192.0.2.1",
      "x-real-ip": "192.0.2.1", "x-ledgersplit-client-ip": "192.0.2.1",
      "x-ledgersplit-proxy-token": "client", host: "attacker.example",
    },
  }));
  expect(response.status).toBe(201);
  expect(response.headers.get("cache-control")).toBe("no-store");
  expect(new Uint8Array(await response.arrayBuffer())).toEqual(body);
});

it.each([undefined, "192.0.2.1, 192.0.2.2", "fe80::1%eth0"])("rejects invalid ingress IP %s", async client => {
  const headers = { "x-forwarded-for": "192.0.2.3", "x-real-ip": "192.0.2.3" };
  if (client) headers["x-vercel-forwarded-for"] = client;
  expect((await proxy.fetch(new Request(endpoint + "/health", { headers }))).status).toBe(400);
  expect(upstream).not.toHaveBeenCalled();
});

it("rejects missing runtime trust and blocks encoded metrics paths", async () => {
  vi.stubEnv("VERCEL", "");
  const request = new Request(endpoint + "/health", { headers: ingress });
  expect((await proxy.fetch(request)).status).toBe(503);
  vi.stubEnv("VERCEL", "1");
  expect((await proxy.fetch(new Request(endpoint + "/%6detrics%2fprometheus", { headers: ingress }))).status).toBe(404);
  expect(upstream).not.toHaveBeenCalled();
});

it("preserves separate cookies, empty responses and the backend's CSRF error", async () => {
  const cookies = [
    "refresh=fixture; Path=/api/auth; Secure; HttpOnly; SameSite=lax",
    "challenge=fixture; Path=/api/auth/google; Secure; HttpOnly; SameSite=lax",
  ];
  const headers = new Headers();
  for (const cookie of cookies) headers.append("set-cookie", cookie);
  upstream.mockResolvedValueOnce(new Response(null, { status: 204, headers }))
    .mockResolvedValueOnce(Response.json({ detail: "Untrusted request origin" }, { status: 403 }));
  const request = new Request(endpoint + "/auth/refresh", {
    method: "POST", headers: { ...ingress, origin: "https://foreign.example" },
  });
  const response = await proxy.fetch(request);
  expect(response.status).toBe(204);
  expect(response.headers.getSetCookie()).toEqual(cookies);
  const denied = await proxy.fetch(request);
  expect(denied.status).toBe(403);
  expect(upstream.mock.calls[1][1].headers.get("origin")).toBe("https://foreign.example");
});

it("does not follow upstream redirects and keeps slash redirects same-origin", async () => {
  upstream.mockResolvedValue(new Response(null, {
    status: 307, headers: { location: "http://ledgersplit-b158.onrender.com/groups/?offset=2" },
  }));
  const response = await proxy.fetch(new Request(endpoint + "/groups", { headers: ingress }));
  expect(response.status).toBe(307);
  expect(response.headers.get("location")).toBe("/api/groups/?offset=2");
  expect(upstream).toHaveBeenCalledTimes(1);
  expect(upstream.mock.calls[0][1].redirect).toBe("manual");
});
