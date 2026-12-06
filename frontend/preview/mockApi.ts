import { minorToDecimal, parseMinor } from "../src/lib/currency";

const group = { id: 1, name: "Weekend workshop", currency: "USD" };
const mapleGroup = { id: 2, name: "Maple Market demo", currency: "USD" };
const largeGroup = { id: 3, name: "Large receipt demo", currency: "USD" };
const coffeeGroup = { id: 4, name: "Coffee receipt demo", currency: "USD" };
const fourMemberGroup = { id: 5, name: "Large receipt demo (four members)", currency: "USD" };
const mapleItems = [
  ["Milk", "2", "4.00", "8.00"], ["Bread", "2", "3.00", "6.00"],
  ["Eggs", "1", "6.00", "6.00"], ["Rice", "1", "20.00", "20.00"],
  ["Vegetables", "1", "16.00", "16.00"], ["Chicken", "2", "12.00", "24.00"],
  ["Fruit", "1", "12.00", "12.00"], ["Juice", "2", "4.00", "8.00"],
].map(([name, quantity, unit_price, line_total]) => ({ name, quantity, unit_price, line_total }));
const upload = { id: "preview-document", status: "queued", extraction: null };
type Share = { user_id: number; value: string };
type ReceiptDraft = { merchant: string; description?: string; total: string; tax: string; discount: string; tip: string;
  split_mode: "Items" | "Equal" | "Percent" | "Exact"; shares: Share[];
  items: { line_total: string; allocation_method?: string; assignments: { user_id: number; quantity?: string; value?: string }[] }[];
};
const appliedGroups = new Map<string, { draft: ReceiptDraft; shares: Record<string, string> }>();
const originals = new Map<string, Blob>();
const reviewed = {
  ...upload, status: "review",
  extraction: {
    fields: { merchant: "Sample Market", currency: "USD", subtotal: "24.00", tax: "1.80", total: "25.80" },
    items: [{ name: "Workshop supplies", quantity: "2", unit_price: "12.00", line_total: "24.00" }],
    confidence: { merchant: 94 }, warnings: [],
  },
};
const coffeeReceipt = {
  ...reviewed,
  extraction: {
    fields: { merchant: "STARBUCKS", date: "2026-09-27", subtotal: "9.20", tax: "0.71", total: "9.91" },
    items: [
      { name: "Grande Iced Coffee", quantity: "", unit_price: "", line_total: "4.95" },
      { name: "Blueberry Muffin", quantity: "", unit_price: "", line_total: "4.25" },
    ],
    confidence: { merchant: 96, date: 95 }, warnings: ["incomplete_item_details", "missing_currency"],
  },
};

function distribute(amount: number, weights: [number, number][]) {
  const total = BigInt(weights.reduce((sum, [, weight]) => sum + weight, 0));
  if (total <= 0n) throw new Error("Assign at least one share in the synthetic preview.");
  const rows = weights.map(([id, weight]) => {
    const weighted = BigInt(amount) * BigInt(weight);
    return { id, share: Number(weighted / total), remainder: weighted % total };
  }).sort((a, b) => a.remainder === b.remainder ? a.id - b.id : a.remainder > b.remainder ? -1 : 1);
  const leftover = amount - rows.reduce((sum, row) => sum + row.share, 0);
  return new Map(rows.map((row, index) => [row.id, row.share + Number(index < leftover)]));
}

function receiptShares(draft: ReceiptDraft) {
  const minor = (value: string) => parseMinor(value, "USD");
  const display = (value: number) => minorToDecimal(value, "USD");
  let amounts: Map<number, number>;
  if (draft.split_mode === "Items") {
    amounts = new Map();
    for (const item of draft.items) {
      // Quantity is already validated and serialized at thousandth-unit precision by the UI.
      const weights: [number, number][] = item.assignments.map(({ user_id, quantity, value }) => {
        if (item.allocation_method === "equal") return [user_id, 1];
        if (item.allocation_method === "percentage" || item.allocation_method === "exact") return [user_id, minor(value ?? "")];
        const [whole, fraction = ""] = (quantity ?? "").split(".");
        return [user_id, Number(whole) * 1_000 + Number(fraction.padEnd(3, "0"))];
      });
      const itemShares = item.allocation_method === "exact" ? new Map(weights) : distribute(minor(item.line_total), weights);
      for (const [id, value] of itemShares) {
        amounts.set(id, (amounts.get(id) ?? 0) + value);
      }
    }
    const weights = [...amounts];
    const taxes = distribute(minor(draft.tax), weights);
    const discounts = distribute(minor(draft.discount), weights);
    const tips = distribute(minor(draft.tip), weights);
    for (const [id, base] of weights) {
      amounts.set(id, base + taxes.get(id)! - discounts.get(id)! + tips.get(id)!);
    }
  } else {
    const weights: [number, number][] = draft.shares.map(({ user_id, value }) =>
      [user_id, draft.split_mode === "Equal" ? 1 : minor(value)]);
    amounts = draft.split_mode === "Exact" ? new Map(weights) : distribute(minor(draft.total), weights);
  }
  return Object.fromEntries([...amounts].map(([id, amount]) => [id, display(amount)]));
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  options.signal?.throwIfAborted();
  const groupId = path.split("/")[2];
  const applied = appliedGroups.get(groupId);
  const large = groupId === "3" || groupId === "5";
  const maple = path.startsWith("/groups/2/") || large;
  const receiptTotal = large ? "400.00" : maple ? "100.00" : "25.80";
  const members = ["Sample Member", "Robin", "Alex", "Jordan", "Cameron", "Morgan", "Drew", "Taylor"]
    .slice(0, large ? (groupId === "5" ? 4 : 8) : maple ? 2 : 1)
    .map((full_name, index) => ({ user_id: index + 1, role: index ? "member" : "owner", full_name }));
  const receipt = maple ? {
    ...reviewed,
    extraction: {
      fields: { merchant: "Maple Market", currency: "USD", subtotal: receiptTotal, tax: "0.00", total: receiptTotal },
      items: large ? [...mapleItems, ...mapleItems.map(item => ({ ...item, name: item.name + " (2)" })),
        ...mapleItems.map(item => ({ ...item, name: item.name + " (3)" })),
        ...mapleItems.map(item => ({ ...item, name: item.name + " (4)" }))] : mapleItems,
      confidence: { merchant: 98 }, warnings: [],
    },
  } : groupId === "4" ? coffeeReceipt : reviewed;
  let result: unknown;
  if (path === "/users/me") result = { id: 1, full_name: "Sample Member" };
  else if (path === "/users/me/preferences") result = { preferred_currency: "USD" };
  else if (path === "/notifications") result = { unread_count: 0, items: [] };
  else if (path === "/groups") result = [group, mapleGroup, largeGroup, coffeeGroup, fourMemberGroup];
  else if (path.endsWith("/members")) result = members;
  else if (path.includes("/financial-audit?") || path.includes("/financial-activity?")) result = [
    { id: 1, operation: "expense.created", entity_kind: "expense", entity_id: 8, occurred_at: "2026-11-28T14:00:00Z", after: { amount: "25.80", description: "Workshop supplies" } },
    { id: 2, operation: "payment.confirmed", entity_kind: "payment", entity_id: 3, occurred_at: "2026-11-29T15:00:00Z", after: { amount: "12.90" } },
  ];
  else if (path.includes("/financial-reconciliation?")) result = {
    report: { checked_at: "2026-11-29T16:00:00Z" },
    findings: [{ code: "balance_mismatch", entity_kind: "expense", entity_id: 8, resolved_at: "2026-11-29T16:00:00Z" }],
  };
  else if (path.includes("/documents/receipt?") && options.method === "POST") {
    if (options.body instanceof Blob) originals.set(groupId, options.body);
    result = upload;
  }
  else if (path.includes("/documents/payment?") && options.method === "POST") result = { ...upload, id: "preview-payment" };
  else if (path.endsWith("/documents/preview-document/image") && originals.has(groupId)) result = originals.get(groupId);
  else if (path.endsWith("/documents/preview-document")) result = applied ? {
    ...receipt, status: "applied", expense_id: 8, saved_shares: applied.shares,
    reviewed: applied.draft,
  } : receipt;
  else if (path.includes("/documents?kind=")) result = { items: applied && path.includes("kind=receipt") ? [{ ...reviewed, status: "applied", expense_id: 8 }] : [], next_cursor: null };
  else if (path.endsWith("/receipt-preview") || path.endsWith("/apply-receipt")) {
    const draft = JSON.parse(String(options.body)) as ReceiptDraft;
    const shares = receiptShares(draft);
    if (path.endsWith("/apply-receipt")) {
      appliedGroups.set(groupId, { draft, shares });
      result = { expense_id: 8, shares };
    } else result = { shares };
  }
  else if (path.endsWith("/documents/preview-payment")) result = { ...upload, id: "preview-payment" };
  else if (path.endsWith("/payments") || path.endsWith("/payment-requests") || path.endsWith("/payment-evidence")) result = [];
  else if (path.endsWith("/balances")) result = { balances: [] };
  else if (path.endsWith("/settlements")) result = { settlements: [] };
  else if (/\/expenses(?:\?|$)/.test(path)) result = applied ? [{
    id: 8, group_id: Number(groupId), paid_by: 1, amount: applied.draft.total,
    description: applied.draft.description || applied.draft.merchant,
    expense_date: "2026-11-28", created_at: "2026-11-28T14:00:00Z", category: "Other",
    receipt_document_id: "preview-document", splits: Object.entries(applied.shares).map(([id, amount_owed]) => ({ user_id: Number(id), amount_owed })),
  }] : [];
  else throw new Error("This action is unavailable in the synthetic preview.");
  return result as T;
}

export function useApi() {
  return { request };
}
