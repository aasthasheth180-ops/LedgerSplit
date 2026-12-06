import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import FinancialDocumentsPage from "./FinancialDocumentsPage";
import { allocateRow, type EditableReceiptItem } from "../components/ReceiptAllocationTable";
import { deriveReceiptUnitPrice } from "../lib/receiptReview";
import { useApi as useSyntheticApi } from "../../preview/mockApi";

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

it("requires confirmation of suggested quantities and validates exact prices before assigning members", async () => {
  request.mockResolvedValueOnce({
    id: "coffee-receipt", status: "review", extraction: {
      fields: { merchant: "STARBUCKS", total: "9.91", subtotal: "9.20", tax: "0.71", currency: "USD" },
      items: [
        { name: "Coffee", quantity: "", unit_price: "", line_total: "4.95" },
        { name: "Muffins", quantity: "2", unit_price: "2.13", line_total: "4.25" },
      ],
      confidence: {}, warnings: ["incomplete_item_details"],
    },
  });
  render(<MemoryRouter><FinancialDocumentsPage /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText("Group"), { target: { value: "1" } });
  fireEvent.change(screen.getByLabelText("PNG or JPEG image"), {
    target: { files: [new File(["png"], "synthetic.png", { type: "image/png" })] },
  });
  fireEvent.click(screen.getByRole("button", { name: "Scan Receipt" }));
  const next = await screen.findByRole("button", { name: "Continue to Assign Members" });
  const itemTable = within(screen.getByRole("table", { name: "Itemized receipt" }));
  const quantity = (index: number) => itemTable.getByRole<HTMLInputElement>("textbox", { name: "Quantity for item " + index });
  const price = (index: number) => itemTable.getByRole<HTMLInputElement>("textbox", { name: "Unit price for item " + index });
  expect(quantity(1).value).toBe("");
  expect(quantity(2).value).toBe("2");
  expect(itemTable.queryByRole("button", { name: "Confirm suggested quantity 1 for item 2" })).toBeNull();
  fireEvent.click(next);
  expect(screen.getByRole("alert").textContent).toContain("Correct the highlighted item details");
  fireEvent.click(itemTable.getByRole("button", { name: "Confirm suggested quantity 1 for item 1" }));
  expect(price(1).value).toBe("4.95");
  fireEvent.change(quantity(1), { target: { value: "2" } });
  expect(price(1).value).toBe("");
  expect(itemTable.getByText(/unit price cannot be derived exactly/i)).toBeTruthy();
  fireEvent.change(quantity(1), { target: { value: "1" } });
  expect(price(1).value).toBe("4.95");
  fireEvent.click(next);
  expect(itemTable.getByText(/must equal the line total/)).toBeTruthy();
  expect(price(2).value).toBe("2.13");
  fireEvent.change(quantity(2), { target: { value: "1" } });
  expect(price(2).value).toBe("2.13");
  fireEvent.change(price(2), { target: { value: "" } });
  fireEvent.click(itemTable.getByRole("button", { name: "Use calculated unit price for item 2" }));
  expect(price(2).value).toBe("4.25");
  fireEvent.click(next);
  expect(screen.getByRole("heading", { name: "Assign members" })).toBeTruthy();
  expect(within(screen.getByLabelText("Split method")).getAllByRole("option")).toHaveLength(7);
});

it("derives only exactly representable prices, including whole yen", () => {
  expect(deriveReceiptUnitPrice("1.5", "9.00", "USD")).toBe("6.00");
  expect(deriveReceiptUnitPrice("2", "4.95", "USD")).toBe("");
  expect(deriveReceiptUnitPrice("2", "101", "JPY")).toBe("");
  expect(deriveReceiptUnitPrice("2", "100", "JPY")).toBe("50");
});

it("uploads a private receipt and previews corrected allocations", async () => {
  request.mockImplementation((path: string) => Promise.resolve(path.endsWith("/receipt-preview")
    ? { shares: { 2: "2.00" } }
    : path.endsWith("/apply-receipt") ? { expense_id: 19 } : {
    id: "test-document", status: "review", extraction: {
      fields: { merchant: "OCR Market", currency: "USD", subtotal: "2.00", total: "2.00" },
      items: [{ name: "Bread", quantity: "1", unit_price: "2.00", line_total: "2.00" }],
      confidence: { merchant: 91 }, warnings: [],
    },
  }));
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
  fireEvent.change(screen.getByLabelText(/^Quantity for Test member:/), { target: { value: "1" } });
  fireEvent.click(screen.getByRole("button", { name: "Preview shares" }));
  await screen.findByText("Test member / 2.00 USD");
  expect(request.mock.calls[0][1].body).toBe(file);
  const previews = request.mock.calls.filter(([path]) => path.endsWith("/receipt-preview"));
  expect(previews.length).toBeGreaterThan(0);
  for (const [, options] of previews) {
    expect(JSON.parse(options.body)).toMatchObject({
      merchant: "Corrected Market", tax: "0", items: [{ name: "Corrected bread", assignments: [{ user_id: 2, quantity: "1" }] }],
    });
  }
  expect(request.mock.calls.some(([path]) => path.endsWith("/apply-receipt"))).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "Confirm & Create Expense" }));
  await waitFor(() => expect(request.mock.calls.filter(([path]) => path.endsWith("/apply-receipt"))).toHaveLength(1));
  expect(request.mock.calls.at(-1)?.[1].body).toBe(previews.at(-1)?.[1].body);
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
  const currency = screen.getByRole<HTMLSelectElement>("combobox", { name: /^Currency/ });
  expect(currency.value).toBe("");
  expect(screen.getByText(/Suggested group currency: USD/)).toBeTruthy();
  fireEvent.click(next);
  expect(screen.getByRole("alert").textContent).toContain("Select the receipt currency");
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

it("validates item allocations, preserves each method and sends server-compatible percentages", async () => {
  groupState.mockReturnValue({
    groups: [{ id: 1, name: "Test group", currency: "USD", members: [
      { user_id: 2, full_name: "Test member" }, { user_id: 3, full_name: "Robin" },
    ] }], currentUserId: 2, isLoading: false, error: "",
  });
  request.mockImplementation((path: string) => Promise.resolve(path.endsWith("/receipt-preview")
    ? { shares: { 2: "3.00", 3: "9.00" } }
    : {
      id: "allocation-receipt", status: "review", extraction: {
        fields: { merchant: "Synthetic Market", subtotal: "12.00", total: "12.00", currency: "USD" },
        items: [{ name: "Apples", quantity: "1.5", unit_price: "8.00", line_total: "12.00" }],
        confidence: {}, warnings: [],
      },
    }));
  render(<MemoryRouter><FinancialDocumentsPage /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText("Group"), { target: { value: "1" } });
  fireEvent.change(screen.getByLabelText("PNG or JPEG image"), {
    target: { files: [new File(["png"], "synthetic.png", { type: "image/png" })] },
  });
  fireEvent.click(screen.getByRole("button", { name: "Scan Receipt" }));
  fireEvent.click(await screen.findByRole("button", { name: "Continue to Assign Members" }));
  const table = within(screen.getByRole("table", { name: "Receipt item allocations" }));
  const next = screen.getByRole<HTMLButtonElement>("button", { name: "Preview shares" });
  const method = screen.getByLabelText("Split method");
  expect(table.getByRole("columnheader", { name: "Robin" })).toBeTruthy();
  for (const value of ["1.5", "8.00", "12.00"]) expect(table.getByRole("cell", { name: value })).toBeTruthy();
  expect(next.disabled).toBe(true);

  const quantity = () => table.getByRole<HTMLInputElement>("textbox", { name: /^Quantity for Test member/ });
  fireEvent.change(quantity(), { target: { value: "0.375" } });
  expect(table.getByRole("cell", { name: "Underallocated" })).toBeTruthy();
  expect(screen.getByRole("progressbar", { name: "Test member share of item subtotal" }).getAttribute("value")).toBe("25");
  fireEvent.change(table.getByRole("textbox", { name: /^Quantity for Robin/ }), { target: { value: "1.126" } });
  expect(table.getByRole("cell", { name: "Overallocated" })).toBeTruthy();
  fireEvent.change(table.getByRole("textbox", { name: /^Quantity for Robin/ }), { target: { value: "1.125" } });
  expect(next.disabled).toBe(false);
  expect(screen.getByRole("progressbar", { name: "Robin share of item subtotal" }).getAttribute("value")).toBe("75");

  fireEvent.change(method, { target: { value: "ItemEqual" } });
  expect(next.disabled).toBe(true);
  fireEvent.click(table.getByRole("checkbox", { name: /^Select for Robin/ }));
  expect(next.disabled).toBe(false);
  fireEvent.click(table.getByRole("button", { name: "Share with all members: Apples" }));
  expect(table.getAllByRole<HTMLInputElement>("checkbox").every(box => box.checked)).toBe(true);
  fireEvent.click(table.getByRole("button", { name: "Clear assignments: Apples" }));
  expect(next.disabled).toBe(true);

  fireEvent.change(method, { target: { value: "Items" } });
  expect(quantity().value).toBe("0.375");
  fireEvent.change(method, { target: { value: "ItemPercent" } });
  fireEvent.click(screen.getByRole("button", { name: "Share all equally" }));
  const percent = (name: string) => table.getByRole<HTMLInputElement>("textbox", { name: new RegExp("^Percentage for " + name) });
  expect(percent("Robin").value).toBe("50.00");
  fireEvent.click(screen.getByRole("button", { name: "Clear all assignments" }));
  expect(next.disabled).toBe(true);
  fireEvent.change(percent("Test member"), { target: { value: "25.01" } });
  expect(next.disabled).toBe(true);
  fireEvent.change(percent("Robin"), { target: { value: "74.99" } });
  expect(next.disabled).toBe(false);
  fireEvent.change(percent("Test member"), { target: { value: "25" } });
  fireEvent.change(percent("Robin"), { target: { value: "75" } });
  fireEvent.change(method, { target: { value: "ItemEqual" } });
  expect(next.disabled).toBe(true);
  fireEvent.change(method, { target: { value: "ItemPercent" } });
  expect(percent("Robin").value).toBe("75");
  fireEvent.click(next);
  await screen.findByText("Robin / 9.00 USD");
  const previewCall = request.mock.calls.find(([path]) => path.endsWith("/receipt-preview"));
  expect(JSON.parse(previewCall![1].body)).toMatchObject({
    split_mode: "Items", items: [{ allocation_method: "percentage", assignments: [{ user_id: 2, value: "25.00" }, { user_id: 3, value: "75.00" }] }],
  });
});

it("reviews a bill total without fabricating merchant or line items", async () => {
  request.mockImplementation((path: string) => Promise.resolve(path.endsWith("/receipt-preview")
    ? { shares: { 2: "24.00" } } : {
      id: "utility", status: "review", extraction: {
        fields: { total: "24.00", currency: "USD" }, items: [],
        confidence: { total: 95 }, warnings: ["missing_items", "missing_merchant"],
      },
    }));
  render(<MemoryRouter><FinancialDocumentsPage /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText("Group"), { target: { value: "1" } });
  fireEvent.change(screen.getByLabelText("PNG or JPEG image"), {
    target: { files: [new File(["png"], "synthetic.png", { type: "image/png" })] },
  });
  fireEvent.click(screen.getByRole("button", { name: "Scan Receipt" }));
  const next = await screen.findByRole<HTMLButtonElement>("button", { name: "Continue to Assign Members" });
  expect((screen.getByLabelText("Document review") as HTMLSelectElement).value).toBe("total");
  fireEvent.change(screen.getByLabelText("Expense description"), { target: { value: "Utility bill" } });
  fireEvent.click(next);
  expect(within(screen.getByLabelText("Split method")).getAllByRole("option")).toHaveLength(3);
  fireEvent.click(screen.getByLabelText("Share for Test member"));
  fireEvent.click(screen.getByRole("button", { name: "Preview shares" }));
  await screen.findByText("Test member / 24.00 USD");
  const [, options] = request.mock.calls.find(([path]) => path.endsWith("/receipt-preview"))!;
  expect(JSON.parse(options.body)).toMatchObject({
    merchant: null, description: "Utility bill", total: "24.00", subtotal: null,
    tax: null, items: [], split_mode: "Equal",
  });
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

it("allocates one unit across three selected members deterministically and rejects invalid quantities", () => {
  const members = [30, 10, 20].map(user_id => ({ user_id, full_name: null }));
  const item: EditableReceiptItem = { name: "Tea", quantity: "1", unit_price: "3.00", line_total: "3.00",
    allocations: { ItemEqual: { 30: "1", 10: "1", 20: "1" }, Items: { 10: "0", 20: "1" } } };
  expect(allocateRow(item, "ItemEqual", members, "USD").provisional).toEqual({ 10: 100, 20: 100, 30: 100 });
  expect(allocateRow(item, "Items", members, "USD").valid).toBe(false);
  expect(allocateRow({ ...item, quantity: "0" }, "ItemEqual", members, "USD").valid).toBe(false);
  expect(allocateRow({ ...item, allocations: { Items: { 10: "0" } } }, "Items", members, "USD").valid).toBe(false);
  expect(allocateRow({ ...item, allocations: { Items: { 10: "0.0001" } } }, "Items", members, "USD").valid).toBe(false);
  expect(allocateRow({ ...item, allocations: { ItemPercent: { 10: "100.001" } } }, "ItemPercent", members, "USD").valid).toBe(false);
});

it("uses the submitted unequal shares for synthetic preview, saved receipt and expense", async () => {
  const { request: synthetic } = useSyntheticApi();
  const root = "/groups/2/documents/preview-document";
  const draft = { split_mode: "Items", merchant: "Maple Market", total: "100.00", tax: "0", discount: "0", tip: "0",
    items: [{ line_total: "100.00", assignments: [{ user_id: 1, quantity: "0.7" }, { user_id: 2, quantity: "0.3" }] }],
  };
  const options = { method: "POST", body: JSON.stringify(draft) };
  const shares = { 1: "70.00", 2: "30.00" };
  expect(await synthetic(root + "/receipt-preview", options)).toEqual({ shares });
  expect(await synthetic(root + "/apply-receipt", options)).toMatchObject({ shares });
  expect(await synthetic(root)).toMatchObject({ reviewed: draft, saved_shares: shares });
  expect(await synthetic("/groups/2/expenses")).toMatchObject([{
    splits: [{ user_id: 1, amount_owed: "70.00" }, { user_id: 2, amount_owed: "30.00" }],
  }]);
});

it("keeps receipt-wide totals pending and ignores stale automatic and explicit previews", async () => {
  const state = (other: number) => ({
    groups: [{ id: 1, name: "Test group", currency: "USD", members: [
      { user_id: 2, full_name: "Test member" }, { user_id: other, full_name: "Robin" },
    ] }], currentUserId: 2, isLoading: false, error: "",
  });
  groupState.mockReturnValue(state(3));
  const replies: ((value: unknown) => void)[] = [];
  request.mockImplementation((path: string) => path.endsWith("/receipt-preview")
    ? new Promise(resolve => replies.push(resolve))
    : Promise.resolve({
      id: "pending-receipt", status: "review", extraction: {
        fields: { merchant: "Synthetic Market", subtotal: "100.00", total: "100.00", currency: "USD" },
        items: [{ name: "Apples", quantity: "1", unit_price: "100.00", line_total: "100.00" }],
        confidence: {}, warnings: [],
      },
    }));
  const page = <MemoryRouter><FinancialDocumentsPage /></MemoryRouter>;
  const mounted = render(page);
  fireEvent.change(screen.getByLabelText("Group"), { target: { value: "1" } });
  fireEvent.change(screen.getByLabelText("PNG or JPEG image"), {
    target: { files: [new File(["png"], "synthetic.png", { type: "image/png" })] },
  });
  fireEvent.click(screen.getByRole("button", { name: "Scan Receipt" }));
  fireEvent.click(await screen.findByRole("button", { name: "Continue to Assign Members" }));
  const summary = within(screen.getByRole("region", { name: "Allocation summary" }));
  const method = screen.getByLabelText("Split method");
  for (const value of ["Equal", "Percent", "Exact"]) {
    fireEvent.change(method, { target: { value } });
    expect(summary.getByText("Complete the receipt-wide assignments to calculate shares.")).toBeTruthy();
    expect(summary.queryByText("0 items")).toBeNull();
    expect(summary.queryByText("0.00 USD")).toBeNull();
  }

  fireEvent.change(method, { target: { value: "Items" } });
  const qty = () => screen.getByRole("textbox", { name: /^Quantity for Test member:/ });
  fireEvent.change(qty(), { target: { value: "1" } });
  await waitFor(() => expect(replies).toHaveLength(1));
  fireEvent.change(qty(), { target: { value: "0.7" } });
  fireEvent.change(screen.getByRole("textbox", { name: /^Quantity for Robin:/ }), { target: { value: "0.3" } });
  await waitFor(() => expect(replies).toHaveLength(2));
  await act(async () => { replies[1]({ shares: { 2: "70.00", 3: "30.00" } }); });
  await act(async () => { replies[0]({ shares: { 2: "99.00" } }); });
  expect(summary.getByText("70.00 USD")).toBeTruthy();
  expect(summary.queryByText("99.00 USD")).toBeNull();

  fireEvent.click(screen.getByRole("button", { name: "Preview shares" }));
  expect(replies).toHaveLength(3);
  fireEvent.change(method, { target: { value: "Equal" } });
  await act(async () => { replies[2]({ shares: { 2: "99.00" } }); });
  expect(screen.queryByRole("heading", { name: "Review expense" })).toBeNull();
  expect(summary.queryByText("99.00 USD")).toBeNull();

  fireEvent.click(screen.getByLabelText("Share for Robin"));
  await waitFor(() => expect(replies).toHaveLength(4));
  groupState.mockReturnValue(state(4));
  mounted.rerender(<MemoryRouter><FinancialDocumentsPage /></MemoryRouter>);
  await act(async () => { replies[3]({ shares: { 3: "99.00" } }); });
  expect(summary.queryByText("99.00 USD")).toBeNull();
});

async function scanFixture(result: unknown) {
  request.mockResolvedValueOnce(result);
  render(<MemoryRouter><FinancialDocumentsPage /></MemoryRouter>);
  fireEvent.change(screen.getByLabelText("Group"), { target: { value: "1" } });
  fireEvent.change(screen.getByLabelText("PNG or JPEG image"), {
    target: { files: [new File(["png"], "synthetic.png", { type: "image/png" })] },
  });
  fireEvent.click(screen.getByRole("button", { name: "Scan Receipt" }));
}

it.each(["promotional flyer", "product list", "shopping list", "unreadable receipt", "document without amounts"])(
  "offers manual entry and another upload after a %s produces no usable values", async () => {
    await scanFixture({ id: "empty", status: "review", extraction: {
      fields: { merchant: "Synthetic header" }, items: [], warnings: ["missing_items"], confidence: {},
    } });
    expect(await screen.findByText("No usable financial information detected")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Retry OCR" })).toBeNull();
    expect(screen.getByRole("link", { name: "Enter an expense manually" }).getAttribute("href")).toBe("/expenses/add");
    expect(screen.getByRole<HTMLButtonElement>("button", { name: "Continue to Assign Members" }).disabled).toBe(true);
    expect(screen.queryByRole("button", { name: "Confirm & Create Expense" })).toBeNull();
    fireEvent.change(screen.getByRole("combobox", { name: /^Currency/ }), { target: { value: "USD" } });
    fireEvent.change(screen.getByRole("textbox", { name: /^Total/ }), { target: { value: "10.00" } });
    fireEvent.click(screen.getByRole("button", { name: "Continue to Assign Members" }));
    expect(screen.getByRole("heading", { name: "Assign members" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /^Back$/ }));
    fireEvent.click(screen.getByRole("button", { name: "Upload another image" }));
    expect(screen.getByLabelText("PNG or JPEG image")).toBeTruthy();
  },
);

it("distinguishes queued and failed OCR and supports retry and manual review", async () => {
  await scanFixture({ id: "retry", status: "failed", extraction: null });
  expect(await screen.findByText("Scanning failed")).toBeTruthy();
  expect(screen.getByText(/sharp, well-lit image/)).toBeTruthy();
  request.mockResolvedValueOnce({ id: "retry", status: "queued", extraction: null });
  fireEvent.click(screen.getByRole("button", { name: "Retry OCR" }));
  expect(await screen.findByRole("progressbar", { name: "Waiting for OCR" })).toBeTruthy();
  request.mockResolvedValueOnce({ id: "retry", status: "review", extraction: null });
  fireEvent.click(screen.getByRole("button", { name: "Enter manually" }));
  expect(await screen.findByText("Manual receipt review")).toBeTruthy();
  expect(request.mock.calls.map(([path]) => path)).toEqual([
    expect.stringMatching(/\/documents\/receipt(?:\?|$)/), "/groups/1/documents/retry/retry", "/groups/1/documents/retry/manual-review",
  ]);
});

it.each([
  ["Receipt scanned — review required", { date: "2026-10-01" }, "2.00"],
  ["Partial extraction", {}, "2.00"],
  ["Financial reconciliation discrepancy", { date: "2026-10-01" }, "1.00"],
])("shows %s based on extracted values", async (message, extra, line) => {
  await scanFixture({ id: "feedback", status: "review", extraction: {
    fields: { merchant: "Synthetic", currency: "USD", total: "2.00", subtotal: "2.00", ...extra },
    items: [{ name: "Tea", quantity: "1", unit_price: line, line_total: line }], warnings: [], confidence: {},
  } });
  expect(await screen.findByText(message)).toBeTruthy();
  if (line === "1.00") {
    expect(screen.getByText(/1.00 USD below/)).toBeTruthy();
    const next = screen.getByRole<HTMLButtonElement>("button", { name: "Continue to Assign Members" });
    expect(next.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Line total for item 1"), { target: { value: "2.00" } });
    fireEvent.change(screen.getByLabelText("Unit price for item 1"), { target: { value: "2.00" } });
    expect(next.disabled).toBe(false);
  }
});
