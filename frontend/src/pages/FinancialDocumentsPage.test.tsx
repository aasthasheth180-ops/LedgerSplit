import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import FinancialDocumentsPage from "./FinancialDocumentsPage";

const { request } = vi.hoisted(() => ({ request: vi.fn() }));
vi.mock("../hooks/useApi", () => ({ useApi: () => ({ request }) }));
vi.mock("../hooks/useGroups", () => ({
  useGroups: () => ({
    groups: [{ id: 1, name: "Test group", currency: "USD", members: [{ user_id: 2, full_name: "Test member" }] }],
    currentUserId: 2, isLoading: false, error: "",
  }),
}));

beforeEach(() => request.mockReset());
afterEach(cleanup);

it("uploads a private receipt and previews corrected allocations", async () => {
  request.mockResolvedValueOnce({
    id: "test-document", status: "review", extraction: {
      fields: { merchant: "OCR Market", currency: "USD", subtotal: "2.00", total: "2.00" },
      items: [{ name: "Bread", quantity: "1", unit_price: "2.00", line_total: "2.00" }],
      confidence: { merchant: 91 }, warnings: [],
    },
  }).mockResolvedValueOnce({ shares: { 2: "2.00" } });
  render(<MemoryRouter><FinancialDocumentsPage /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText("Group"), { target: { value: "1" } });
  const file = new File(["png"], "synthetic.png", { type: "image/png" });
  fireEvent.change(screen.getByLabelText("PNG or JPEG image"), { target: { files: [file] } });
  fireEvent.click(screen.getByRole("button", { name: "Upload for OCR" }));
  await screen.findByDisplayValue("OCR Market");
  fireEvent.change(screen.getByDisplayValue("OCR Market"), { target: { value: "Corrected Market" } });
  fireEvent.change(screen.getByLabelText("Quantity for Test member"), { target: { value: "1" } });
  fireEvent.click(screen.getByRole("button", { name: "Preview shares" }));
  await screen.findByText("Test member / 2.00 USD");
  await waitFor(() => expect(request).toHaveBeenCalledTimes(2));
  expect(request.mock.calls[0][1].body).toBe(file);
  expect(JSON.parse(request.mock.calls[1][1].body)).toMatchObject({
    merchant: "Corrected Market", items: [{ assignments: [{ user_id: 2, quantity: "1" }] }],
  });
});


it("shows payment matching warnings without confirming the payment", async () => {
  request
    .mockResolvedValueOnce([{ id: 9, debtor_id: 2, requester_id: 3, amount: "12.00", status: "pending" }])
    .mockResolvedValueOnce([])
    .mockResolvedValueOnce([])
    .mockResolvedValueOnce({
      id: "synthetic-evidence", status: "review", extraction: {
        fields: { amount: "11.00", currency: "EUR", provider: "Zelle" },
        items: [], confidence: { amount: 80 }, warnings: [],
      },
    })
    .mockResolvedValueOnce({ warnings: ["currency_mismatch"], candidate_request_ids: [], status: "review" });
  render(<MemoryRouter><FinancialDocumentsPage /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText("Group"), { target: { value: "1" } });
  fireEvent.change(screen.getByLabelText("Document type"), { target: { value: "payment" } });
  fireEvent.click(screen.getByRole("button", { name: "Load payment requests and reports" }));
  await screen.findByRole("option", { name: /Request 9/ });
  fireEvent.change(screen.getByLabelText("Pending request"), { target: { value: "9" } });
  fireEvent.change(screen.getByLabelText("PNG or JPEG image"), {
    target: { files: [new File(["png"], "synthetic.png", { type: "image/png" })] },
  });
  fireEvent.click(screen.getByRole("button", { name: "Upload for OCR" }));
  await screen.findByDisplayValue("11.00");
  fireEvent.click(screen.getByRole("button", { name: "Check matching" }));
  expect((await screen.findByRole("alert")).textContent).toContain("currency mismatch");
  expect(request.mock.calls.map(([path]) => path)).not.toContainEqual(expect.stringContaining("/confirm"));
});
