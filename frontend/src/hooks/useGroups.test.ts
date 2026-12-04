import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { useGroups } from "./useGroups";

const request = vi.hoisted(() => vi.fn());
vi.mock("./useApi", () => ({ useApi: () => ({ request }) }));

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  request.mockReset();
});

it("stops loading when a membership request stalls and can reload", async () => {
  vi.useFakeTimers();
  request.mockImplementation((path: string) => {
    if (path === "/users/me") return Promise.resolve({ id: 1 });
    if (path === "/groups") return Promise.resolve([{ id: 3, name: "Sample" }]);
    return new Promise(() => {});
  });
  const { result } = renderHook(useGroups);
  await act(async () => { await vi.advanceTimersByTimeAsync(20_000); });
  expect(request.mock.calls[2][0]).toBe("/groups/3/members");
  expect(request.mock.calls[2][1].signal.aborted).toBe(true);
  expect(result.current.isLoading).toBe(false);
  expect(result.current.error).toContain("too long");

  request.mockImplementation((path: string) => Promise.resolve(path === "/users/me" ? { id: 1 } : []));
  await act(async () => { result.current.reload(); });
  expect(result.current.error).toBe("");
  expect(result.current.isLoading).toBe(false);
});
