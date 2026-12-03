import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { expect, it, vi } from "vitest";
import FinancialAuditPage from "./FinancialAuditPage";

const request = vi.hoisted(() => vi.fn());
vi.mock("../hooks/useApi", () => ({ useApi: () => ({ request }) }));
vi.mock("../hooks/useGroups", () => ({
  useGroups: () => ({
    currentUserId: 1,
    groups: [
      { id: 3, name: "Owned group", members: [{ user_id: 1, role: "owner" }] },
      { id: 4, name: "Joined group", members: [{ user_id: 1, role: "member" }] },
    ],
  }),
}));

it("loads both owner reports only after a group is selected", async () => {
  request.mockImplementation((url: string) => Promise.resolve(url.includes("financial-audit") ?
    [{ id: 1, operation: "expense_created", entity_kind: "expense", entity_id: 2, occurred_at: "2026-12-01T00:00:00Z" }] :
    { report: null, findings: [] }));
  render(<MemoryRouter><FinancialAuditPage /></MemoryRouter>);
  expect(screen.queryByRole("option", { name: "Joined group" })).toBeNull();
  expect(request).not.toHaveBeenCalled();
  fireEvent.change(screen.getByRole("combobox", { name: "Group" }), { target: { value: "3" } });
  expect(await screen.findByText(/expense created/)).toBeTruthy();
  expect(screen.getByText("Reconciliation has not run for this group.")).toBeTruthy();
  expect(request).toHaveBeenCalledTimes(2);
});
