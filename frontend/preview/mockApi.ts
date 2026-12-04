const group = { id: 1, name: "Weekend workshop", currency: "USD" };
const upload = { id: "preview-document", status: "queued", extraction: null };
let applied = false;
let original: Blob | undefined;
const reviewed = {
  ...upload, status: "review",
  extraction: {
    fields: { merchant: "Sample Market", currency: "USD", subtotal: "24.00", tax: "1.80", total: "25.80" },
    items: [{ name: "Workshop supplies", quantity: "2", unit_price: "12.00", line_total: "24.00" }],
    confidence: { merchant: 94 }, warnings: [],
  },
};

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  options.signal?.throwIfAborted();
  let result: unknown;
  if (path === "/users/me") result = { id: 1, full_name: "Sample Member" };
  else if (path === "/users/me/preferences") result = { preferred_currency: "USD" };
  else if (path === "/notifications") result = { unread_count: 0, items: [] };
  else if (path === "/groups") result = [group];
  else if (path.endsWith("/members")) result = [{ user_id: 1, role: "owner", full_name: "Sample Member" }];
  else if (path.includes("/financial-audit?")) result = [
    { id: 1, operation: "expense.created", entity_kind: "expense", entity_id: 8, occurred_at: "2026-11-28T14:00:00Z", after: { amount: "25.80", description: "Workshop supplies" } },
    { id: 2, operation: "payment.confirmed", entity_kind: "payment", entity_id: 3, occurred_at: "2026-11-29T15:00:00Z", after: { amount: "12.90" } },
  ];
  else if (path.includes("/financial-reconciliation?")) result = {
    report: { checked_at: "2026-11-29T16:00:00Z" },
    findings: [{ code: "balance_mismatch", entity_kind: "expense", entity_id: 8, resolved_at: "2026-11-29T16:00:00Z" }],
  };
  else if (path.includes("/documents/receipt?") && options.method === "POST") {
    if (options.body instanceof Blob) original = options.body;
    result = upload;
  }
  else if (path.includes("/documents/payment?") && options.method === "POST") result = { ...upload, id: "preview-payment" };
  else if (path.endsWith("/documents/preview-document/image") && original) result = original;
  else if (path.endsWith("/documents/preview-document")) result = applied ? {
    ...reviewed, status: "applied", expense_id: 8, saved_shares: { 1: "25.80" },
    reviewed: { ...reviewed.extraction.fields, items: reviewed.extraction.items },
  } : reviewed;
  else if (path.includes("/documents?kind=")) result = { items: applied && path.includes("kind=receipt") ? [{ ...reviewed, status: "applied", expense_id: 8 }] : [], next_cursor: null };
  else if (path.endsWith("/receipt-preview")) result = {
    shares: { 1: "25.80" },
    breakdown: { 1: { subtotal: "24.00", tax: "1.80", discount: "0.00", tip: "0.00" } },
  };
  else if (path.endsWith("/apply-receipt")) { applied = true; result = { expense_id: 8 }; }
  else if (path.endsWith("/documents/preview-payment")) result = { ...upload, id: "preview-payment" };
  else if (path.endsWith("/payments") || path.endsWith("/payment-requests") || path.endsWith("/payment-evidence")) result = [];
  else if (path.endsWith("/balances")) result = { balances: [] };
  else if (path.endsWith("/settlements")) result = { settlements: [] };
  else if (path.endsWith("/expenses")) result = applied ? [{
    id: 8, group_id: 1, paid_by: 1, amount: "25.80", description: "Sample Market",
    expense_date: "2026-11-28", created_at: "2026-11-28T14:00:00Z", category: "Other",
    receipt_document_id: "preview-document", splits: [{ user_id: 1, amount_owed: "25.80" }],
  }] : [];
  else throw new Error("This action is unavailable in the synthetic preview.");
  return result as T;
}

export function useApi() {
  return { request };
}
