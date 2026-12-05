import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import FinancialDocumentsPage from "./FinancialDocumentsPage";

const { request } = vi.hoisted(() => ({ request: vi.fn() }));
const groupState = vi.hoisted(() => vi.fn());
vi.mock("../components/layout/AppHeader", () => ({ default: () => null }));
vi.mock("../components/layout/AppSidebar", () => ({ default: () => null }));
vi.mock("../components/background/WavyBackground", () => ({ default: () => null }));
vi.mock("../hooks/useApi", () => {
  const fetchDocument = (path: string, options?: RequestInit) => path.includes("/documents?kind=")
    ? Promise.resolve({ items: [], next_cursor: null }) : request(path, options);
  return { useApi: () => ({ request: fetchDocument }) };
});
vi.mock("../hooks/useGroups", () => ({ useGroups: groupState }));

beforeEach(() => {
  request.mockReset();
  groupState.mockReturnValue({
    groups: [{ id: 1, name: "Test group", currency: "USD", members: [{ user_id: 2, full_name: "Test member" }] }],
    currentUserId: 2, isLoading: false, error: "",
  });
  vi.stubGlobal("URL", class extends URL {
    static createObjectURL = vi.fn(() => "blob:mock-preview");
    static revokeObjectURL = vi.fn();
  });
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("uploads a private receipt and previews corrected allocations", async () => {
  request.mockResolvedValueOnce({
    id: "test-document", status: "review", extraction: {
      fields: { merchant: "OCR Market", currency: "USD", subtotal: "2.00", total: "2.00" },
      items: [{ name: "Bread", quantity: "1", unit_price: "2.00", line_total: "2.00" }],
      confidence: { merchant: 91 }, warnings: [],
    },
  }).mockResolvedValueOnce({ shares: { 2: "2.00" } }).mockResolvedValueOnce({ expense_id: 19 });
  render(<MemoryRouter><FinancialDocumentsPage /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText("Group"), { target: { value: "1" } });
  const file = new File(["png"], "synthetic.png", { type: "image/png" });
  fireEvent.change(screen.getByLabelText("PNG or JPEG image"), { target: { files: [file] } });
  fireEvent.click(screen.getByRole("button", { name: "Scan Receipt" }));
  await screen.findByDisplayValue("OCR Market");
  const itemTable = screen.getByRole("table", { name: "Itemized receipt" });
  const itemName = within(itemTable).getByRole("textbox", { name: "Item name for item 1" });
  fireEvent.click(within(itemTable).getByRole("button", { name: "Edit item 1" }));
  expect(document.activeElement).toBe(itemName);
  fireEvent.change(itemName, { target: { value: "Corrected bread" } });
  fireEvent.click(screen.getByRole("button", { name: "Add item" }));
  fireEvent.click(within(itemTable).getByRole("button", { name: "Remove item 2" }));
  fireEvent.change(screen.getByDisplayValue("OCR Market"), { target: { value: "Corrected Market" } });
  fireEvent.click(screen.getByRole("button", { name: "Continue to Assign Members" }));
  fireEvent.change(screen.getByLabelText("Quantity for Test member"), { target: { value: "1" } });
  fireEvent.click(screen.getByRole("button", { name: "Preview shares" }));
  await screen.findByText("Test member / 2.00 USD");
  await waitFor(() => expect(request).toHaveBeenCalledTimes(2));
  expect(request.mock.calls[0][1].body).toBe(file);
  expect(JSON.parse(request.mock.calls[1][1].body)).toMatchObject({
    merchant: "Corrected Market", tax: "0", items: [{ name: "Corrected bread", assignments: [{ user_id: 2, quantity: "1" }] }],
  });
  fireEvent.click(screen.getByRole("button", { name: "Confirm & Create Expense" }));
  await waitFor(() => expect(request.mock.calls[2][0]).toContain("/apply-receipt"));
});


it("requires manual receipt currency and tax when OCR reports ambiguity", async () => {
  request.mockResolvedValueOnce({
    id: "ambiguous-receipt", status: "review", extraction: {
      fields: { merchant: "Sample shop", subtotal: "2.00", total: "2.00" },
      items: [{ name: "Bread", quantity: "1", unit_price: "2.00", line_total: "2.00" }],
      confidence: {}, warnings: ["ambiguous_currency_symbol", "ambiguous_tax"],
    },
  });
  render(<MemoryRouter><FinancialDocumentsPage /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText("Group"), { target: { value: "1" } });
  fireEvent.change(screen.getByLabelText("PNG or JPEG image"), {
    target: { files: [new File(["png"], "synthetic.png", { type: "image/png" })] },
  });
  fireEvent.click(screen.getByRole("button", { name: "Scan Receipt" }));
  const next = await screen.findByRole("button", { name: "Continue to Assign Members" });
  const currency = screen.getByRole<HTMLInputElement>("textbox", { name: /^Currency/ });
  expect(currency.value).toBe("");
  expect(screen.getByText(/Suggested group currency: USD/)).toBeTruthy();
  fireEvent.click(next);
  expect(screen.getByRole("alert").textContent).toContain("Enter the receipt currency");
  fireEvent.change(currency, { target: { value: "USD" } });
  fireEvent.click(next);
  expect(screen.getByRole("alert").textContent).toContain("Enter the receipt tax");
  const tax = screen.getByRole<HTMLInputElement>("textbox", { name: /^Tax/ });
  expect(tax.value).toBe("");
  expect(request).toHaveBeenCalledTimes(1);
  fireEvent.change(tax, { target: { value: "0" } });
  fireEvent.click(next);
  expect(screen.getByRole("heading", { name: "Assign members" })).toBeTruthy();
});

it("reopens saved itemization and displays committed member shares", async () => {
  request.mockImplementation((path: string) => Promise.resolve(path.endsWith("/image")
    ? new Blob(["png"], { type: "image/png" })
    : {
      id: "saved-receipt", status: "applied", extraction: null, saved_shares: { 2: "2.00" },
      reviewed: { merchant: "Sample shop", total: "2.00", currency: "USD",
        items: [{ name: "Bread", quantity: "1", unit_price: "2.00", line_total: "2.00" }] },
    }));
  render(<MemoryRouter initialEntries={["/financial-documents?group=1&receipt=saved-receipt"]}>
    <FinancialDocumentsPage />
  </MemoryRouter>);
  const table = await screen.findByRole("table", { name: "Itemized receipt" });
  expect(within(table).getByText("Bread")).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Saved member breakdown" })).toBeTruthy();
  expect(screen.getByText("Test member")).toBeTruthy();
  expect(
    screen.queryByRole("button", { name: /^Delete receipt/ })
  ).toBeNull();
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
  expect(
    screen.queryByRole("button", { name: /^Delete receipt/ })
  ).toBeNull();
});

it("rejects oversized and unsupported files before submitting a valid drop", async () => {
  request.mockResolvedValue({ id: "queued-fixture", status: "queued", extraction: null });
  render(<MemoryRouter><FinancialDocumentsPage /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText("Group"), { target: { value: "1" } });
  const input = screen.getByLabelText("PNG or JPEG image");
  fireEvent.change(input, { target: { files: [new File(["text"], "notes.txt", { type: "text/plain" })] } });
  expect(screen.getByRole("alert").textContent).toContain("PNG or JPEG");
  fireEvent.change(input, { target: { files: [new File([new Uint8Array(4_000_001)], "too-large.png", { type: "image/png" })] } });
  expect(screen.getByRole("alert").textContent).toContain("4 MB");
  expect(request).not.toHaveBeenCalled();
  const file = new File(["png"], "demo.png", { type: "image/png" });
  fireEvent.drop(screen.getByText("Drop an image here"), { dataTransfer: { files: [file] } });
  expect(screen.getByAltText("Selected document preview").getAttribute("src")).toBe("blob:mock-preview");
  fireEvent.click(screen.getByRole("button", { name: "Scan Receipt" }));
  expect(await screen.findAllByText("Queued for OCR")).toHaveLength(2);
  expect(request.mock.calls[0][1].body).toBe(file);
  const row = screen.getByRole("button", { name: "Receipt queued-f" }).closest("li")!;
  expect(within(row).getByText("Queued for OCR")).toBeTruthy();
  expect(within(row).queryByText("Ready for review")).toBeNull();
});

it("keeps the upload workspace visible and blocks submission before choosing a group", () => {
  render(<MemoryRouter><FinancialDocumentsPage /></MemoryRouter>);
  expect(screen.getByRole("heading", { name: "From image to review" })).toBeTruthy();
  fireEvent.change(screen.getByLabelText("PNG or JPEG image"), {
    target: { files: [new File(["fixture"], "receipt.png", { type: "image/png" })] },
  });
  const upload = screen.getByRole<HTMLButtonElement>("button", { name: "Scan Receipt" });
  expect(upload.disabled).toBe(true);
  fireEvent.change(screen.getByLabelText("Group"), { target: { value: "1" } });
  expect(upload.disabled).toBe(false);
  expect(request).not.toHaveBeenCalled();
});

it("shows a skeleton, group errors and the empty state", () => {
  groupState.mockReturnValue({ groups: [], isLoading: true });
  const page = render(<MemoryRouter><FinancialDocumentsPage /></MemoryRouter>);
  expect(screen.getByRole("status").textContent).toContain("Loading groups");
  const reload = vi.fn();
  groupState.mockReturnValue({ groups: [], error: "Unable to load groups", reload });
  page.rerender(<MemoryRouter><FinancialDocumentsPage /></MemoryRouter>);
  fireEvent.click(screen.getByRole("button", { name: "Retry" }));
  expect(reload).toHaveBeenCalledOnce();
  groupState.mockReturnValue({ groups: [] });
  page.rerender(<MemoryRouter><FinancialDocumentsPage /></MemoryRouter>);
  expect(screen.getByText("Join or create a group to upload a document.")).toBeTruthy();
});


async function uploadReceiptForDeletion() {
  request.mockResolvedValueOnce({
    id: "delete-fixture",
    status: "review",
    extraction: {
      fields: {
        merchant: "Delete Test Market",
        currency: "USD",
        total: "2.00",
      },
      items: [],
      confidence: {},
      warnings: [],
    },
  });

  render(
    <MemoryRouter>
      <FinancialDocumentsPage />
    </MemoryRouter>
  );

  fireEvent.change(screen.getByLabelText("Group"), {
    target: { value: "1" },
  });

  fireEvent.change(screen.getByLabelText("PNG or JPEG image"), {
    target: {
      files: [
        new File(["png"], "delete-test.png", {
          type: "image/png",
        }),
      ],
    },
  });

  fireEvent.click(
    screen.getByRole("button", { name: "Scan Receipt" })
  );

  await screen.findByDisplayValue("Delete Test Market");

  return screen.getByRole("button", {
    name: "Delete receipt delete-fixture",
  });
}


it("deletes an unused receipt after confirmation", async () => {
  vi.stubGlobal("confirm", vi.fn(() => true));

  const deleteButton = await uploadReceiptForDeletion();

  request.mockResolvedValueOnce(undefined);

  fireEvent.click(deleteButton);

  await screen.findByText("Receipt deleted successfully.");

  expect(request).toHaveBeenCalledWith(
    "/groups/1/documents/delete-fixture",
    { method: "DELETE" }
  );

  expect(
    screen.queryByRole("button", {
      name: "Delete receipt delete-fixture",
    })
  ).toBeNull();

  expect(
    screen.queryByDisplayValue("Delete Test Market")
  ).toBeNull();

  expect(
    screen.getByText("No uploads of this type.")
  ).toBeTruthy();
});


it("preserves the receipt when deletion is cancelled", async () => {
  vi.stubGlobal("confirm", vi.fn(() => false));

  const deleteButton = await uploadReceiptForDeletion();

  fireEvent.click(deleteButton);

  expect(request).toHaveBeenCalledTimes(1);

  expect(
    screen.getByDisplayValue("Delete Test Market")
  ).toBeTruthy();

  expect(
    screen.getByRole("button", {
      name: "Delete receipt delete-fixture",
    })
  ).toBeTruthy();
});


it("preserves the receipt when the deletion API fails", async () => {
  vi.stubGlobal("confirm", vi.fn(() => true));

  const deleteButton = await uploadReceiptForDeletion();

  request.mockRejectedValueOnce(
    new Error("Unable to delete receipt")
  );

  fireEvent.click(deleteButton);

  expect(
    (await screen.findByRole("alert")).textContent
  ).toContain("Unable to delete receipt");

  expect(
    screen.getByDisplayValue("Delete Test Market")
  ).toBeTruthy();

  expect(
    screen.getByRole("button", {
      name: "Delete receipt delete-fixture",
    })
  ).toBeTruthy();

  expect(
    screen.queryByText("Receipt deleted successfully.")
  ).toBeNull();
});
