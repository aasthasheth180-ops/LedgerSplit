import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import FinancialAuditPage from "./FinancialAuditPage";

const request = vi.hoisted(() => vi.fn());
const groups = vi.hoisted(() => vi.fn());
vi.mock("../components/layout/AppHeader", () => ({ default: () => null }));
vi.mock("../components/layout/AppSidebar", () => ({ default: () => null }));
vi.mock("../components/background/WavyBackground", () => ({ default: () => null }));
vi.mock("../hooks/useApi", () => ({ useApi: () => ({ request }) }));
vi.mock("../hooks/useGroups", () => ({ useGroups: groups }));
afterEach(cleanup);

function show(overrides = {}) {
  groups.mockReturnValue({
    currentUserId: 1,
    groups: [
      { id: 3, name: "Owned group", currency: "USD", members: [{ user_id: 1, role: "owner", full_name: "Sample Owner" }] },
      { id: 4, name: "Joined group", members: [{ user_id: 1, role: "member" }] },
    ],
    ...overrides,
  });
  return render(<MemoryRouter><FinancialAuditPage /></MemoryRouter>);
}

it("loads both owner reports only after a group is selected", async () => {
  request.mockImplementation((url: string) => Promise.resolve(url.includes("financial-audit") ?
    [{ id: 1, operation: "expense.created", entity_kind: "expense", entity_id: 2, occurred_at: "2026-12-01T00:00:00Z", after: { amount: "24.00", description: "Supplies" } },
      { id: 2, operation: "payment.confirmed", entity_kind: "payment", entity_id: 3, occurred_at: "2026-12-01T00:00:00Z" },
      { id: 3, operation: "opening_state", entity_kind: "member", entity_id: 1, occurred_at: "2026-12-01T00:00:00Z" }] :
    { report: null, findings: [] }));
  show();
  expect(screen.getByRole("option", { name: "Joined group" })).toBeTruthy();
  expect(screen.getByText("Select a group to view activity")).toBeTruthy();
  expect(request).not.toHaveBeenCalled();
  fireEvent.change(screen.getByRole("combobox", { name: "Group" }), { target: { value: "3" } });
  expect(await screen.findByText(/expense created/)).toBeTruthy();
  expect(screen.getByText("24.00 USD")).toBeTruthy();
  expect(screen.getByText("Supplies")).toBeTruthy();
  expect(screen.getByText("Opening ledger snapshot")).toBeTruthy();
  expect(screen.getByText(/Sample Owner/)).toBeTruthy();
  expect(screen.getByText("Events on this page")).toBeTruthy();
  fireEvent.change(screen.getByRole("combobox", { name: "Event type" }), { target: { value: "payment" } });
  expect(screen.queryByText("Supplies")).toBeNull();
  expect(screen.getByText("Reconciliation has not run for this group.")).toBeTruthy();
  expect(request).toHaveBeenCalledTimes(2);
});

it("loads the restricted activity feed for regular members without requesting owner reports", async () => {
  request.mockClear();
  request.mockResolvedValueOnce([]);
  show();
  fireEvent.change(screen.getByRole("combobox", { name: "Group" }), { target: { value: "4" } });
  await screen.findByRole("heading", { name: "Member activity" });
  expect(screen.queryByRole("heading", { name: "Reconciliation" })).toBeNull();
  expect(request.mock.calls.map(([path]) => path)).toEqual(["/groups/4/financial-activity?limit=26"]);
});

it("shows a group skeleton and retries a group error", () => {
  const result = show({ isLoading: true });
  expect(screen.getByRole("status").textContent).toContain("Loading groups");
  const reload = vi.fn();
  groups.mockReturnValue({ groups: [], error: "Group request timed out", reload });
  result.rerender(<MemoryRouter><FinancialAuditPage /></MemoryRouter>);
  expect(screen.getByRole("alert").textContent).toContain("timed out");
  fireEvent.click(screen.getByRole("button", { name: "Retry" }));
  expect(reload).toHaveBeenCalledOnce();
});

it("retries a failed audit request and renders an empty report", async () => {
  request.mockRejectedValueOnce(new Error("Report unavailable"))
    .mockResolvedValueOnce({ report: null, findings: [] })
    .mockResolvedValueOnce([])
    .mockResolvedValueOnce({ report: null, findings: [] });
  show();
  fireEvent.change(screen.getByRole("combobox", { name: "Group" }), { target: { value: "3" } });
  expect((await screen.findByRole("alert")).textContent).toBe("Report unavailable");
  fireEvent.click(screen.getByRole("button", { name: "Retry" }));
  await screen.findByText("No audit entries on this page.");
});
