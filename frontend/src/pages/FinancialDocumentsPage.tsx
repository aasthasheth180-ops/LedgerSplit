import { useCallback, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ClipboardCheck, FileScan, FileUp, Pencil, Plus, ReceiptText, Trash2 } from "lucide-react";
import { useApi } from "../hooks/useApi";
import { useGroups } from "../hooks/useGroups";
import FinancialWorkspace, { actionClass, cardClass, fieldClass, mutedClass, WorkspaceSkeleton } from "../components/layout/FinancialWorkspace";

import ReceiptAllocationTable, {
  AllocationSummary, allocateRow, isItemMode, itemMethods, shareItem,
  type Allocation, type EditableReceiptItem, type ReceiptItem as Item, type ReceiptMode,
} from "../components/ReceiptAllocationTable";
import { minorToDecimal, parseMinor } from "../lib/currency";
import { deriveReceiptUnitPrice, receiptItemErrors } from "../lib/receiptReview";

type EditableItem = EditableReceiptItem & { suggestQuantity?: boolean; derivedPrice?: boolean };

type Document = {
  id: string;
  expense_id?: number | null;
  saved_shares?: Record<string, string>;
  reviewed?: { merchant: string | null; description?: string; date?: string; currency: string; total: string; tax?: string; discount?: string; tip?: string; items: Item[] } | null;
  status: "queued" | "review" | "failed" | "applied";
  extraction: { fields: Record<string, string>; warnings: string[]; confidence: Record<string, number>;
    items: (Item & { quantity_unreadable?: boolean; inferred_unit_price?: boolean })[] } | null;
};
type DocumentList = { items: Document[]; next_cursor: string | null };
type SplitPreview = {
  shares: Record<string, string>;
  breakdown?: Record<string, { subtotal: string; tax: string; discount: string; tip: string }>;
};

type Request = { id: number; debtor_id: number; requester_id: number; amount: string; status: string };
type Payment = { id: number; from_user_id: number; to_user_id: number; amount: string; status: string };
type Match = { warnings: string[]; candidate_request_ids: number[]; status: string };

const control = fieldClass;
const button = actionClass;
const panel = cardClass + " space-y-4";
const documentLimit = 4_000_000;
const statusLabel = { queued: "Queued for OCR", review: "Ready for review", failed: "OCR failed", applied: "Applied" };
const blankItem: EditableItem = { name: "", quantity: "", unit_price: "", line_total: "", allocations: {} };
const totals = ["subtotal", "tax", "discount", "tip", "total"];
const json = (body: unknown, method = "POST") => ({ method, body: JSON.stringify(body) });

const receiptCurrencies = {
  USD: "US Dollar ($)", CAD: "Canadian Dollar ($)", EUR: "Euro (€)",
  GBP: "British Pound (£)", INR: "Indian Rupee (₹)", JPY: "Japanese Yen (¥)",
};

function receiptMoney(value: string | undefined, currency: Parameters<typeof parseMinor>[1]) {
  try { return parseMinor(value ?? "", currency); } catch { return undefined; }
}

function exactSharesMatch(shares: [string, string][], total: string, currency: Parameters<typeof parseMinor>[1]) {
  try {
    const values = shares.map(([, value]) => parseMinor(value, currency));
    return values.every(value => value >= 0) && values.reduce((sum, value) => sum + value, 0) === parseMinor(total, currency);
  } catch {
    return false;
  }
}

function Field({ children, label }: { children: ReactNode; label: string }) {
  return <label className="block space-y-1"><span className="block text-sm font-semibold">{label}</span>{children}</label>;
}

const itemColumns = [
  ["name", "Item name"], ["quantity", "Quantity"], ["unit_price", "Unit price"], ["line_total", "Line total"],
] as const;
const itemAction = "inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-[#dce7db] px-2.5 text-sm font-semibold hover:bg-[#eef4ef] focus-visible:outline-[#4a7856] dark:border-[#35483b] dark:hover:bg-[#29372e]";

function ReceiptItems({items, patch, remove, review}: {
  items: Item[];
  patch?: (index: number, values: Partial<EditableItem>) => void;
  remove?: (index: number) => void;
  review?: { errors: ReturnType<typeof receiptItemErrors>; suggestQuantity?: boolean; derivedPrice?: boolean; calculatedPrice: string }[];
}) {
  const table = useRef<HTMLTableElement>(null);
  return <table ref={table} className="block w-full text-left text-sm xl:table xl:table-fixed">
    <caption className="sr-only">Itemized receipt</caption>
    <thead className="sr-only bg-[#eef4ef] xl:not-sr-only dark:bg-[#232b25]">
      <tr>{itemColumns.map(([key, label]) => <th key={key} scope="col" className={key === "name" ? "w-[34%] p-2" : "p-2"}>{label}</th>)}
        {patch && <th scope="col" className="w-24 p-2">Actions</th>}
      </tr>
    </thead>
    <tbody className="block space-y-3 xl:table-row-group xl:space-y-0">
      {items.map((item, index) => <tr key={index} className="grid grid-cols-2 gap-2 rounded-xl border border-[#dce7db] p-3 xl:table-row xl:border-x-0 dark:border-[#35483b]">
        {itemColumns.map(([key, label]) => <td key={key} className={key === "name" ? "col-span-2 min-w-0 break-words xl:p-2" : "min-w-0 break-words tabular-nums xl:p-2"}>
          <span className="mb-1 block text-xs font-semibold xl:hidden">{label}</span>
          {patch ? <input aria-label={label + " for item " + (index + 1)} data-item-name={key === "name" ? index : undefined}
            className={control + " !px-2 xl:!py-1.5 " + (key === "name" ? "" : "text-right tabular-nums") +
              (review?.[index].errors[key] ? " !border-[#bd655c] dark:!border-[#d58b81]" : "")}
            inputMode={key === "name" ? "text" : "decimal"} value={item[key]}
            aria-invalid={Boolean(review?.[index].errors[key])}
            aria-describedby={review?.[index].errors[key] ? `receipt-item-${index}-${key}` : undefined}
            onChange={event => patch(index, { [key]: event.target.value })} /> : item[key]}
          {key === "quantity" && review?.[index].suggestQuantity && !item.quantity.trim() && !review[index].errors.line_total && <>
            <p className={mutedClass}>No printed quantity recognized. Suggested quantity: 1.</p>
            <button type="button" className="min-h-10 text-xs font-semibold underline"
              aria-label={"Confirm suggested quantity 1 for item " + (index + 1)}
              onClick={() => patch?.(index, { quantity: "1" })}>Use quantity 1</button>
          </>}
          {key === "unit_price" && review?.[index].derivedPrice && item.unit_price &&
            <p className={mutedClass}>Inferred from the quantity and line total. Review or edit this price.</p>}
          {key === "unit_price" && review?.[index].calculatedPrice &&
            <button type="button" className="min-h-10 text-xs font-semibold underline"
              aria-label={"Use calculated unit price for item " + (index + 1)}
              onClick={() => patch?.(index, { unit_price: review[index].calculatedPrice, derivedPrice: true })}>
              Calculate unit price
            </button>}
          {review?.[index].errors[key] && <p id={`receipt-item-${index}-${key}`}
            className="mt-1 text-xs text-[#9a3d37] dark:text-[#ffc0b7]">{review[index].errors[key]}</p>}
        </td>)}
        {patch && <td className="col-span-2 xl:p-2">
          <div className="flex flex-wrap gap-1">
            <button type="button" className={itemAction} aria-label={"Edit item " + (index + 1)}
              onClick={() => table.current?.querySelector<HTMLInputElement>('[data-item-name="' + index + '"]')?.focus()}>
              <Pencil size={15} aria-hidden="true" /><span className="xl:sr-only">Edit</span>
            </button>
            <button type="button" className={itemAction + " text-[#a64c4c] dark:text-[#f0a5a5]"}
              aria-label={"Remove item " + (index + 1)} onClick={() => remove?.(index)}>
              <Trash2 size={15} aria-hidden="true" /><span className="xl:sr-only">Remove</span>
            </button>
          </div>
        </td>}
      </tr>)}
    </tbody>
  </table>;
}

function ImagePreview({ file, large = false, zoom = false }: { file: Blob; large?: boolean; zoom?: boolean }) {
  const image = useRef<HTMLImageElement>(null);
  useEffect(() => {
    const url = URL.createObjectURL(file);
    if (image.current) image.current.src = url;
    return () => URL.revokeObjectURL(url);
  }, [file]);
  return <img ref={image} alt={large ? "Original receipt" : "Selected document preview"} className={(zoom ? "w-[200%] max-w-none" : large ? "max-h-96 w-full" : "h-24 w-24 shrink-0") + " rounded-xl border border-[#dce7db] object-contain dark:border-[#35483b]"} />;
}

export default function FinancialDocumentsPage() {
  const { request } = useApi();
  const groups = useGroups();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const [groupId, setGroupId] = useState(() => params.get("group") ?? "");
  const [kind, setKind] = useState<"receipt" | "payment">("receipt");
  const [file, setFile] = useState<File>();
  const [fileError, setFileError] = useState("");
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [original, setOriginal] = useState<Blob>();
  const [step, setStep] = useState(2);
  const [history, setHistory] = useState<DocumentList>();
  const [historyError, setHistoryError] = useState("");
  const [historyRevision, setHistoryRevision] = useState(0);
  const [uploaded, setUploaded] = useState<{ groupId: string; kind: typeof kind; record: Document }[]>([]);
  const [pollRevision, setPollRevision] = useState(0);
  const [pollPaused, setPollPaused] = useState(false);
  const [document, setDocument] = useState<Document>();
  const [fields, setFields] = useState<Record<string, string>>({});
  const [splitMode, setSplitMode] = useState<ReceiptMode>("Items");
  const [useLineItems, setUseLineItems] = useState(true);
  const [receiptShares, setReceiptShares] = useState<Partial<Record<ReceiptMode, Allocation>>>({});
  const shares = receiptShares[splitMode] ?? {};
  const [items, setItems] = useState<EditableItem[]>([]);
  const [previewSnapshot, setPreview] = useState<{ key: string; result: SplitPreview }>();
  const previewGeneration = useRef<symbol | null>(null);
  const [match, setMatch] = useState<Match>();
  const [requests, setRequests] = useState<Request[]>([]);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [requestId, setRequestId] = useState("");
  const [paymentId, setPaymentId] = useState("");
  const [reportedAmount, setReportedAmount] = useState("");
  const reportingKey = useRef<{ signature: string; key: string } | null>(null);
  const [contact, setContact] = useState("");
  const [qr, setQr] = useState<File>();
  const [instructions, setInstructions] = useState<{ contact: string; qr_base64: string | null; instructions: string }>();
  const [recipientEvidence, setRecipientEvidence] = useState<{ id: string; payment_id: number | null; request_id: number | null; reviewed: Record<string, string> }[]>([]);
  const [mock, setMock] = useState<{ transfer_id: string; event_id: string; sequence: number; status: string; delay_seconds: number }>();
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const deletedDocuments = useRef(new Set<string>());
  const group = groups.isLoading || groups.error ? undefined : groups.groups.find((record) => String(record.id) === groupId);
  const base = "/groups/" + groupId;
  const docPath = base + "/documents/" + document?.id;
  const historyPath = base + "/documents?kind=" + kind;

  useEffect(() => {
    if (!group) return;
    const controller = new AbortController();
    void request<DocumentList>(historyPath, { signal: controller.signal }).then(result => {
      if (!controller.signal.aborted) { setHistory(result); setHistoryError(""); }
    }).catch((err: unknown) => {
      if (!controller.signal.aborted) setHistoryError(err instanceof Error ? err.message : "Unable to load uploads.");
    });
    return () => controller.abort();
  }, [group, historyPath, historyRevision, request]);

  async function act(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    setNotice("");
    try { await work(); }
    catch (err) { setError(err instanceof Error ? err.message : "Request failed"); }
    finally { setBusy(false); }
  }

  const saveStatus = useCallback((record: Document) => {
    setUploaded(previous => [
      { groupId, kind, record },
      ...previous.filter(entry => entry.record.id !== record.id || entry.groupId !== groupId),
    ]);
  }, [groupId, kind]);

  const adopt = useCallback((record: Document) => {
    if (deletedDocuments.current.has(record.id)) return;
    setDocument(record);
    saveStatus(record);
    setPollPaused(false);
    const extracted = record.extraction?.fields ?? {};
    setFields(record.extraction?.warnings.includes("ambiguous_tax") ? { ...extracted, tax: "" } : extracted);
    setStep(2);
    setSplitMode(record.extraction?.items.length ? "Items" : "Equal");
    setUseLineItems(Boolean(record.extraction?.items.length));
    setReceiptShares({});
    setItems(record.extraction?.items.map(({ name, quantity, unit_price, line_total, quantity_unreadable, inferred_unit_price }) => ({
      name, quantity, unit_price, line_total, allocations: {}, suggestQuantity: !quantity && !quantity_unreadable,
      derivedPrice: inferred_unit_price,
    })) ?? []);
    setPreview(undefined);
    setMatch(undefined);
  }, [saveStatus]);

  const openDocument = useCallback(async (id: string, signal?: AbortSignal) => {
    const path = base + "/documents/" + encodeURIComponent(id);
    const record = await request<Document>(path, { signal });
    if (signal?.aborted || deletedDocuments.current.has(id)) return;
    adopt(record);
    setOriginal(undefined);
    try {
      const blob = await request<Blob>(path + "/image", { signal, headers: { Accept: "image/png" } });
      if (!signal?.aborted && !deletedDocuments.current.has(id)) setOriginal(blob);
    } catch {
      // Metadata and manual review remain available if the image cannot be retrieved.
    }
  }, [adopt, base, request]);

  const linkedDocument = params.get("receipt");
  useEffect(() => {
    if (!group || !linkedDocument || params.get("group") !== groupId) return;
    const controller = new AbortController();
    void openDocument(linkedDocument, controller.signal).catch((err: unknown) => {
      if (!controller.signal.aborted) setError(err instanceof Error ? err.message : "Unable to open receipt.");
    });
    return () => controller.abort();
  }, [group, groupId, linkedDocument, openDocument, params]);

  function chooseFile(candidate?: File) {
    setFile(undefined);
    setFileError("");
    if (!candidate) return;
    if (!["image/png", "image/jpeg"].includes(candidate.type)) {
      setFileError("Choose a PNG or JPEG image.");
    } else if (candidate.size === 0 || candidate.size > documentLimit) {
      setFileError("Choose a nonempty image no larger than 4 MB.");
    } else {
      setFile(candidate);
    }
  }

  function backToUploads() {
    setParams({});
    setDocument(undefined);
    setOriginal(undefined);
    chooseFile();
    setError("");
    setNotice("");
  }

  useEffect(() => {
    if (!group || document?.status !== "queued") return;
    const controller = new AbortController();
    let timer: number;
    const deadline = Date.now() + 30_000;
    const stop = window.setTimeout(() => {
      controller.abort();
      setPollPaused(true);
    }, 30_000);
    function poll() {
      void request<Document>(docPath, { signal: controller.signal })
        .then((record) => {
          if (controller.signal.aborted) return;
          if (record.status !== "queued") adopt(record);
          else if (Date.now() < deadline) timer = window.setTimeout(poll, 1500);
        })
        .catch(() => { if (!controller.signal.aborted) setPollPaused(true); });
    }
    timer = window.setTimeout(poll, 1500);
    return () => { window.clearTimeout(timer); window.clearTimeout(stop); controller.abort(); };
  }, [adopt, docPath, document?.status, group, pollRevision, request]);

  function changeField(name: string, value: string) {
    setFields((previous) => ({ ...previous, [name]: value }));
    setPreview(undefined);
    setMatch(undefined);
  }

  function patchItem(index: number, patch: Partial<EditableItem>) {
    setItems((previous) => previous.map((item, i) => {
      if (i !== index) return item;
      const updated = { ...item, ...patch };
      if (patch.unit_price !== undefined) updated.derivedPrice = patch.derivedPrice ?? false;
      if (group && (patch.quantity !== undefined || patch.line_total !== undefined) && (!updated.unit_price || updated.derivedPrice)) {
        updated.unit_price = deriveReceiptUnitPrice(updated.quantity, updated.line_total, group.currency);
        updated.derivedPrice = Boolean(updated.unit_price);
      }
      return updated;
    }));
    setPreview(undefined);
  }

  function receivePayment(action: "confirm" | "reject", id: number) {
    void act(async () => {
      await request(base + "/payments/" + id + "/" + action, { method: "POST" });
      setPayments(await request<Payment[]>(base + "/payments"));
      setNotice(action === "confirm" ? "Receipt of payment confirmed." : "Payment rejected.");
    });
  }

  function deleteReceipt(record: Document) {
    if (busy || !writable || kind !== "receipt" ||
        record.status === "applied" || record.expense_id != null ||
        record.reviewed != null) return;
    if (!window.confirm("Delete this receipt permanently? This will remove the uploaded image and extracted details. Existing expenses and balances will not change.")) return;
    void act(async () => {
      await request(base + "/documents/" + encodeURIComponent(record.id), { method: "DELETE" });
      deletedDocuments.current.add(record.id);
      setUploaded(previous => previous.filter(entry => entry.record.id !== record.id));
      setHistory(previous => previous ? {
        ...previous, items: previous.items.filter(item => item.id !== record.id),
      } : previous);
      if (document?.id === record.id) {
        setDocument(undefined);
        setOriginal(undefined);
        setFields({});
        setItems([]);
        setReceiptShares({});
        setPreview(undefined);
        setMatch(undefined);
        setPollPaused(false);
        setStep(2);
        setParams({});
      }
      setHistoryRevision(value => value + 1);
      setNotice("Receipt deleted successfully.");
    });
  }

  function downloadImage(path: string) {
    void act(async () => {
      const image = await request<Blob>(path, { headers: { Accept: "image/png" } });
      const url = URL.createObjectURL(image);
      const link = window.document.createElement("a");
      link.href = url;
      link.download = "ledger-document.png";
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 0);
    });
  }

  const requiresTaxEntry = kind === "receipt" && document?.extraction?.warnings.includes("ambiguous_tax");

  const memberList = group?.members ?? [];
  const itemReview = group ? items.map(item => ({
    errors: receiptItemErrors(item, group.currency), suggestQuantity: item.suggestQuantity, derivedPrice: item.derivedPrice,
    calculatedPrice: item.unit_price.trim() ? "" : deriveReceiptUnitPrice(item.quantity, item.line_total, group.currency),
  })) : [];
  const itemsReady = !useLineItems || (items.length > 0 && itemReview.every(item => !Object.keys(item.errors).length));
  const itemMode = useLineItems && isItemMode(splitMode) ? splitMode : undefined;
  const rows = itemMode && group ? items.map(item => allocateRow(item, item.allocationMode ?? itemMode, memberList, group.currency)) : [];
  const selectedShares = Object.entries(shares)
    .filter(([id, value]) => value !== "" && memberList.some(member => String(member.user_id) === id));
  const groupSharesReady = selectedShares.length > 0 && selectedShares.length <= 100 &&
    (splitMode === "Equal" || (splitMode === "Percent" && selectedShares.every(([, value]) => /^\d{1,3}(?:\.\d{1,2})?$/.test(value.trim())) &&
      selectedShares.reduce((sum, [, value]) => sum + parseMinor(value, "USD"), 0) === 10_000) ||
      (splitMode === "Exact" && group !== undefined && exactSharesMatch(selectedShares, fields.total, group.currency)));
  const assignmentsReady = itemsReady && (itemMode ? rows.every(row => row.valid) : groupSharesReady);

  function updateAllocation(index: number, values: Allocation) {
    if (!itemMode) return;
    patchItem(index, { allocations: { ...items[index].allocations, [items[index].allocationMode ?? itemMode]: values } });
  }

  function bulkAssignment(share: boolean, index?: number) {
    if (!itemMode || !group) return;
    const updates = items.map((item, position) => {
      if (index !== undefined && index !== position) return item;
      const method = item.allocationMode ?? itemMode;
      const values = share ? shareItem(item, method, memberList, group.currency) : {};
      return values ? { ...item, allocations: { ...item.allocations, [method]: values } } : undefined;
    });
    if (updates.some(item => item === undefined)) {
      setError("Some items cannot be shared across every member with the selected method. Check the amounts or choose Equal per item.");
      return;
    }
    setError("");
    setItems(updates as EditableItem[]);
    setPreview(undefined);
  }

  function receiptPayload() {
    return {
      merchant: fields.merchant?.trim() || null, date: fields.date || null,
      description: fields.description?.trim() || null,
      currency: fields.currency || "", split_mode: itemMode ? "Items" : splitMode,
      shares: itemMode ? [] : selectedShares.map(([user_id, value]) => ({ user_id: Number(user_id), value })),
      ...Object.fromEntries(totals.map((name) => [name, fields[name] ||
        (useLineItems ? (["tip", "discount"].includes(name) ? "0" : "") : null)])),
      tax: fields.tax?.trim() || (useLineItems ? (requiresTaxEntry ? "" : "0") : null),
      items: (useLineItems ? items : []).map(({ name, quantity, unit_price, line_total }, index) => ({
        name, quantity, unit_price, line_total, assignments: rows[index]?.assignments ?? [],
        ...(itemMode ? { allocation_method: itemMethods[items[index].allocationMode ?? itemMode] } : {}),
      })),
    };
  }

  const currency = group?.currency ?? "USD";
  const scanned = document?.extraction;
  const detectedCode = scanned?.fields.currency;
  const detectedCurrency = detectedCode && Object.hasOwn(receiptCurrencies, detectedCode)
    ? detectedCode as keyof typeof receiptCurrencies : "USD";
  const hasFinancials = scanned && [
    ...totals.map(name => scanned.fields[name]),
    ...scanned.items.flatMap(item => [item.line_total, item.unit_price]),
  ].some(value => { const amount = receiptMoney(value, detectedCurrency); return amount !== undefined && amount > 0; });
  const subtotal = receiptMoney(fields.subtotal, currency);
  const finalTotal = receiptMoney(fields.total, currency);
  const adjustments = ["tax", "discount", "tip"].map(name => receiptMoney(fields[name]?.trim() || "0", currency));
  const [tax, discount, tip] = adjustments;
  const itemAmounts = items.map(item => receiptMoney(item.line_total, currency));
  const itemSubtotal = itemAmounts.every(amount => amount !== undefined)
    ? itemAmounts.reduce<number>((sum, amount) => sum + (amount ?? 0), 0) : undefined;
  const itemDifference = useLineItems && items.length && itemSubtotal !== undefined && subtotal !== undefined
    ? itemSubtotal - subtotal : 0;
  const totalsDisagree = subtotal !== undefined && finalTotal !== undefined &&
    tax !== undefined && discount !== undefined && tip !== undefined &&
    (subtotal <= 0 || discount > subtotal || subtotal + tax - discount + tip !== finalTotal);
  const reconciliationError = itemDifference
    ? `Reviewed items are ${minorToDecimal(Math.abs(itemDifference), currency)} ${currency} ${itemDifference > 0 ? "above" : "below"} the receipt subtotal. Check the original and correct the item amounts or subtotal.`
    : totalsDisagree ? "The subtotal and adjustments do not match the final total. Check the amounts against the original." : "";
  const incompleteScan = scanned && (scanned.warnings.length > 0 || !scanned.fields.total ||
    !scanned.fields.merchant || !scanned.fields.date || !scanned.fields.currency || (scanned.items.length > 0 && !scanned.fields.subtotal));
  const scanHeading = !scanned ? "Manual receipt review"
    : !hasFinancials ? "No usable financial information detected"
    : reconciliationError || scanned.warnings.some(warning => ["item_subtotal_discrepancy", "receipt_total_discrepancy"].includes(warning))
      ? "Financial reconciliation discrepancy"
      : incompleteScan ? "Partial extraction" : "Receipt scanned — review required";
  const scanDetail = !scanned ? "Enter the details from the original image."
    : !hasFinancials ? "The scan found no usable amounts or item prices. Enter the details yourself or upload another image."
    : reconciliationError || scanHeading === "Financial reconciliation discrepancy"
      ? "Check the item amounts, subtotal and adjustments against the original."
      : incompleteScan ? "Some details are missing or uncertain. Check the original and fill in or correct the marked fields."
        : "Check the scanned details against the original before assigning shares.";
  const invalidAdjustments = adjustments.some(value => value === undefined || value < 0);
  const invalidSubtotal = (useLineItems || Boolean(fields.subtotal?.trim())) && subtotal === undefined;

  const writable = Boolean(group && !group.archived_at);
  const draft = JSON.stringify(receiptPayload());
  const previewKey = JSON.stringify([docPath, kind, splitMode, draft, memberList.map(member => member.user_id).sort((a, b) => a - b)]);
  const preview = previewSnapshot?.key === previewKey ? previewSnapshot.result : undefined;
  const canPreview = Boolean(document && kind === "receipt" && step === 3 && assignmentsReady);
  useLayoutEffect(() => { setPreview(undefined); }, [previewKey]);
  useLayoutEffect(() => {
    previewGeneration.current = Symbol();
    return () => { previewGeneration.current = null; };
  }, [previewKey, step]);
  useEffect(() => {
    if (!canPreview || busy) return;
    const generation = previewGeneration.current;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      void request<SplitPreview>(docPath + "/receipt-preview", {
        method: "POST", body: draft, signal: controller.signal,
      }).then(result => {
        if (!controller.signal.aborted && previewGeneration.current === generation) setPreview({ key: previewKey, result });
      }).catch(() => {
        if (!controller.signal.aborted && previewGeneration.current === generation) setPreview(undefined);
      });
    }, 400);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [busy, canPreview, docPath, draft, previewKey, request]);
  const visit = uploaded.filter(entry => entry.groupId === groupId && entry.kind === kind);
  const visibleUploads = group ? [...visit, ...(history?.items ?? [])
    .filter(record => !visit.some(entry => entry.record.id === record.id))
    .map(record => ({ groupId, kind, record }))].filter(entry => !deletedDocuments.current.has(entry.record.id)) : [];
  const activeStep = !document ? 1 : document.status === "applied" ? 5 : document.status === "queued" ? 2 : step;
  const pendingRequests = requests.filter((record) => record.status === "pending" && record.debtor_id === groups.currentUserId);
  const field = (name: string, title = name, type = "text") => (
    <Field key={name} label={title}>
      {kind === "receipt" && name === "currency" ? <>
        <select className={control} value={fields.currency ?? ""} onChange={e => changeField(name, e.target.value)}>
          <option value="">Select receipt currency</option>
          {Object.entries(receiptCurrencies).map(([code, label]) => <option key={code} value={code}>{code} — {label}</option>)}
        </select>
        {group && <span className={mutedClass}>Suggested group currency: {group.currency}.</span>}
      </> : <input className={control} type={type} value={fields[name] ?? ""} onChange={e => changeField(name, e.target.value)} />}
      {name === "tax" && requiresTaxEntry && !fields.tax?.trim() &&
        <span className={mutedClass}>Check the receipt and enter the tax amount. Enter 0 if there is no tax.</span>}
      {kind === "receipt" && scanned && ["merchant", "date", "currency", "total"].includes(name) &&
        (!fields[name] || (scanned.fields[name] === fields[name] && (scanned.confidence[name] ?? 100) < 65)) &&
        <span className={mutedClass}>{fields[name] ? "Check against the original" : "Not detected"}</span>}
    </Field>
  );

  return (
    <FinancialWorkspace title="Receipts and payment evidence" description="Turn a receipt into a shared expense, or submit a screenshot for the payment recipient to review." icon={<ReceiptText size={23} />}>
      {kind === "receipt" && <ol aria-label="Receipt workflow" className={cardClass + " flex flex-wrap gap-x-6 gap-y-3"}>
        {["Upload receipt", "Review extracted items", "Assign members", "Review expense", "Confirm"].map((label, index) =>
          <li key={label} aria-current={activeStep === index + 1 ? "step" : undefined} className="flex items-center gap-2 text-sm font-semibold">
            <span className={`grid size-7 place-items-center rounded-full ${activeStep === index + 1 ? "bg-[#406b4c] text-white" : "bg-[#e3efe5] text-[#325f3f] dark:bg-[#304236] dark:text-[#d4efda]"}`}>{index + 1}</span>{label}
          </li>)}
      </ol>}
      {groups.isLoading && <WorkspaceSkeleton label="Loading groups" />}
      {groups.error && <section className={panel}><p role="alert">{groups.error}</p><button type="button" className={button} onClick={groups.reload}>Retry</button></section>}
      {!groups.isLoading && !groups.error && groups.groups.length === 0 && <section className={panel}>
        <p>Join or create a group to upload a document.</p><Link className="font-semibold underline" to="/groups">View groups</Link>
      </section>}
      {error && <p role="alert" className={cardClass + " text-red-700 dark:text-red-300"}>{error}</p>}
      {notice && <p role="status" className="rounded-xl bg-[#e3efe5] p-4 text-sm font-semibold text-[#325f3f] dark:bg-[#304236] dark:text-[#d4efda]">{notice}</p>}
      {kind === "receipt" && group && document ? <section className={cardClass + " flex flex-wrap items-center justify-between gap-3"}>
        <div><h2 className="font-bold">{group.name}</h2><p className={mutedClass}>Paid by {group.members.find(member => member.user_id === groups.currentUserId)?.full_name || "you"}</p></div>
        <button type="button" className="text-sm font-semibold underline" disabled={busy} onClick={backToUploads}>Back to uploads</button>
      </section> : <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.65fr)_minmax(0,1fr)]">
      <section className={panel}>
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold">Upload an image</h2>
            <p className={"mt-1 " + mutedClass}>Add a receipt or payment screenshot to a group.</p>
          </div>
          <span className="shrink-0 rounded-lg bg-[#e3efe5] px-2.5 py-1 text-xs font-bold text-[#325f3f] dark:bg-[#304236] dark:text-[#d4efda]">4 MB max</span>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
      <Field label="Group">
        <select className={control} value={groupId} onChange={(e) => {
          setParams({}); setHistory(undefined); setHistoryError(""); setOriginal(undefined);
          if (groupId) chooseFile();
          setGroupId(e.target.value); setDocument(undefined); setRequests([]); setPayments([]);
          setRequestId(""); setPaymentId(""); setReportedAmount(""); setInstructions(undefined); setContact(""); setQr(undefined);
          setMock(undefined); setRecipientEvidence([]); setError(""); setNotice("");
        }} disabled={busy || groups.isLoading || Boolean(groups.error) || !groups.groups.length}>
          <option value="">Select a group</option>
          {groups.groups.map((record) => <option key={record.id} value={record.id}>{record.name}</option>)}
        </select>
      </Field>
        <Field label="Document type">
          <select className={control} value={kind} disabled={busy} onChange={(e) => {
            setParams({}); setHistory(undefined); setHistoryError(""); setOriginal(undefined);
            setKind(e.target.value as "receipt" | "payment"); setDocument(undefined); chooseFile();
          }}>
            <option value="receipt">Receipt</option><option value="payment">Payment screenshot</option>
          </select>
        </Field>
        </div>
        {group && kind === "receipt" && <Field label="Paid by">
          <select className={control} value={groups.currentUserId ?? ""} disabled>
            {group.members.filter(member => member.user_id === groups.currentUserId).map(member =>
              <option key={member.user_id} value={member.user_id}>{member.full_name || "You"}</option>)}
          </select>
        </Field>}
        {group && kind === "payment" && <>
          <p>Send money outside LedgerSplit. Screenshot evidence requires recipient confirmation.</p>
          <button className={button} type="button" disabled={busy} onClick={() => void act(async () => {
            const [pending, reported, evidence] = await Promise.all([
              request<Request[]>(base + "/payment-requests"),
              request<Payment[]>(base + "/payments"),
              request<typeof recipientEvidence>(base + "/payment-evidence"),
            ]);
            setRequests(pending); setPayments(reported); setRecipientEvidence(evidence);
          })}>Load payment requests and reports</button>
          <Field label="Pending request">
            <select className={control} value={requestId} onChange={(e) => { setRequestId(e.target.value); setInstructions(undefined); }}>
              <option value="">Select a request</option>
              {pendingRequests.map((record) => <option key={record.id} value={record.id}>Request {record.id} / {record.amount}</option>)}
            </select>
          </Field>
          {requestId && <Field label="Amount sent outside LedgerSplit">
            <input className={control} inputMode="decimal" value={reportedAmount} onChange={(e) => setReportedAmount(e.target.value)} />
          </Field>}
          {requestId && <div className="flex flex-wrap gap-2">
            <button className={button} type="button" disabled={busy} onClick={() => void act(async () => {
              setInstructions(await request(base + "/payment-requests/" + requestId + "/zelle-instructions"));
            })}>View Zelle instructions</button>
            <button className={button} type="button" disabled={!writable || busy || !reportedAmount} onClick={() => void act(async () => {
              const pending = pendingRequests.find((record) => String(record.id) === requestId);
              if (!pending) return;
              const signature = [groupId, requestId, reportedAmount].join(":");
              if (reportingKey.current?.signature !== signature) {
                reportingKey.current = { signature, key: crypto.randomUUID() };
              }
              const reported = await request<Payment>(base + "/payments", {
                ...json({ to_user_id: pending.requester_id, amount: reportedAmount }),
                headers: { "Idempotency-Key": reportingKey.current.key },
              });
              setPayments(await request<Payment[]>(base + "/payments"));
              reportingKey.current = null;
              setReportedAmount("");
              setPaymentId(String(reported.id));
              setNotice("External payment reported. The recipient must confirm receipt.");
            })}>Report external payment</button>
          </div>}
          {instructions && <div className={panel}>
            <p>{instructions.instructions}</p><p>{instructions.contact}</p>
            {instructions.qr_base64 && <img className="max-w-56" alt="Recipient-provided Zelle QR" src={"data:image/png;base64," + instructions.qr_base64} />}
          </div>}
          <Field label="Pending payment">
            <select className={control} value={paymentId} onChange={(e) => setPaymentId(e.target.value)}>
              <option value="">Select a reported payment</option>
              {payments.filter((record) => record.status === "pending" && record.from_user_id === groups.currentUserId)
                .map((record) => <option key={record.id} value={record.id}>Payment {record.id} / {record.amount}</option>)}
            </select>
          </Field>
        </>}
        <div
          className={`rounded-2xl border-2 border-dashed p-4 sm:p-6 ${dragging ? "border-[#4a7856] bg-[#e3efe5] dark:bg-[#304236]" : "border-[#a9bea9] bg-[#f7f9f6] dark:border-[#49604e] dark:bg-[#232b25]"}`}
          onDragOver={event => { event.preventDefault(); if (!group?.archived_at && !busy) setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={event => {
            event.preventDefault();
            setDragging(false);
            if (!group?.archived_at && !busy) {
              if (event.dataTransfer.files.length > 1) {
                setFile(undefined); setFileError("Choose one image at a time.");
              } else chooseFile(event.dataTransfer.files[0]);
            }
          }}
        >
          <div className="flex flex-wrap items-center gap-4">
            {file ? <ImagePreview file={file} /> : <span className="grid size-12 shrink-0 place-items-center rounded-xl bg-[#e3efe5] text-[#325f3f] dark:bg-[#304236] dark:text-[#a4d5af]"><FileUp size={22} aria-hidden="true" /></span>}
            <div className="min-w-0 flex-1">
              <p className="break-words font-semibold">{file?.name ?? "Drop an image here"}</p>
              <p id="document-upload-hint" className={mutedClass}>PNG or JPEG, up to 4 MB.</p>
              <label className="mt-2 inline-flex cursor-pointer rounded-lg border border-[#a9bea9] px-3 py-1.5 text-sm font-semibold focus-within:ring-2 focus-within:ring-[#4a7856]">
                {file ? "Replace image" : "Browse files"}
                <input className="sr-only" aria-label="PNG or JPEG image" aria-describedby="document-upload-hint" type="file" accept="image/png,image/jpeg" disabled={Boolean(group?.archived_at) || busy} onChange={event => { chooseFile(event.target.files?.[0]); event.target.value = ""; }} />
              </label>
              {file && <button type="button" disabled={busy} className="ml-3 text-sm font-semibold underline" onClick={() => chooseFile()}>Remove image</button>}
            </div>
          </div>
          {fileError && <p role="alert" className="mt-3 text-sm text-red-700 dark:text-red-300">{fileError}</p>}
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#e2e8df] pt-4 dark:border-[#35483b]">
        {!writable && <p className={mutedClass}>{group ? "This group is archived. Uploads are disabled." : "Select an active group to enable upload."}</p>}
        <button className={button} type="button" disabled={!file || !writable || busy} onClick={() => void act(async () => {
          if (!file) return;
          const query = new URLSearchParams();
          if (kind === "payment" && paymentId) query.set("payment_id", paymentId);
          if (kind === "payment" && requestId) query.set("request_id", requestId);
          setUploading(true);
          try {
            adopt(await request<Document>(base + "/documents/" + kind + "?" + query, {
              method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: file,
            }));
            setOriginal(file);
            chooseFile();
          } finally {
            setUploading(false);
          }
        })}>{uploading ? "Uploading image…" : kind === "receipt" ? "Scan Receipt" : "Upload for OCR"}</button>
        </div>
        {uploading && <progress className="block w-full accent-[#4a7856]" aria-label="Uploading image" />}
      </section>
      <aside className={panel} aria-labelledby="document-workflow">
        <h2 id="document-workflow" className="text-lg font-bold">From image to review</h2>
        <ol className="divide-y divide-[#e2e8df] dark:divide-[#35483b]">
          {[
            { icon: FileUp, title: "Upload a clear image", detail: "Choose the group and document type. Keep the amount and date visible." },
            { icon: FileScan, title: "Wait for OCR", detail: "LedgerSplit queues the image and shows its status while text is extracted." },
            { icon: ClipboardCheck, title: "Check the extracted details", detail: "Correct receipt fields and review the split, or check payment evidence before submitting it." },
          ].map(step => <li key={step.title} className="flex gap-3 py-3">
            <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-[#e3efe5] text-[#325f3f] dark:bg-[#304236] dark:text-[#a4d5af]"><step.icon size={17} aria-hidden="true" /></span>
            <div><p className="text-sm font-semibold">{step.title}</p><p className={"mt-0.5 " + mutedClass}>{step.detail}</p></div>
          </li>)}
        </ol>
        <p className={"rounded-xl bg-[#eef4ef] p-3 dark:bg-[#232b25] " + mutedClass}>Payment screenshots require recipient confirmation before settlement.</p>
      </aside>
      </div>}
      <section className={panel}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div><h2 className="text-lg font-bold">Your uploads</h2><p className={mutedClass}>Receipts and payment evidence you uploaded to this group.</p></div>
          {group && visibleUploads.length > 0 && <dl aria-label="Loaded upload status totals" className="flex flex-wrap gap-2 text-xs">
            {Object.entries(statusLabel).map(([status, label]) => <div key={status} className="flex items-center gap-2 rounded-lg bg-[#eef4ef] px-2.5 py-1.5 dark:bg-[#232b25]">
              <dt>{label}</dt><dd className="font-bold tabular-nums">{visibleUploads.filter(entry => entry.record.status === status).length}</dd>
            </div>)}
          </dl>}
        </div>
        {group && historyError && <p role="alert">{historyError} <button className="underline" type="button" onClick={() => setHistoryRevision(value => value + 1)}>Retry uploads</button></p>}
        {group && !history && !historyError && <p role="status">Loading previous uploads…</p>}
        {visibleUploads.length === 0 && (!group || history) &&
          <p className={"rounded-xl border border-dashed border-[#dce7db] p-4 dark:border-[#35483b] " + mutedClass}>{group ? "No uploads of this type." : "Choose a group to see your uploads."}</p>}
        {visibleUploads.length > 0 && <ul className="divide-y divide-[#e2e8df] rounded-xl border border-[#e2e8df] dark:divide-[#35483b] dark:border-[#35483b]">{visibleUploads.map(({ record }) =>
          <li key={record.id} className="flex flex-wrap items-center justify-between gap-2 p-3">
            <button type="button" className="break-all text-left text-sm font-semibold underline" disabled={busy} onClick={() => { if (document?.id !== record.id) void act(() => openDocument(record.id)); }}>
              {record.extraction?.fields.merchant || (kind === "receipt" ? "Receipt " : "Payment evidence ") + record.id.slice(0, 8)}
            </button>
            <div className="flex flex-wrap items-center gap-3">
              <span className="rounded-full bg-[#e3efe5] px-3 py-1 text-xs font-semibold text-[#325f3f] dark:bg-[#304236] dark:text-[#d4efda]">{statusLabel[record.status]}</span>
              {kind === "receipt" && writable && record.status !== "applied" &&
                record.expense_id == null && record.reviewed == null && (
                  <button type="button" className={itemAction + " text-[#a64c4c] dark:text-[#f0a5a5]"}
                    aria-label={"Delete receipt " + record.id} title="Delete receipt"
                    disabled={busy} onClick={() => deleteReceipt(record)}>
                    <Trash2 size={16} aria-hidden="true" /><span>Delete</span>
                  </button>
                )}
            </div>
          </li>)}</ul>}
        {history?.next_cursor && <button type="button" className={button} disabled={busy} onClick={() => void act(async () => {
          const next = await request<DocumentList>(historyPath + "&after_id=" + history.next_cursor);
          setHistory({ items: [...history.items, ...next.items], next_cursor: next.next_cursor });
        })}>Load more uploads</button>}
      </section>
      {group && document?.status === "queued" && <div className={panel}>
        <div className="grid gap-5 sm:grid-cols-2">
          {original && <ImagePreview file={original} large />}
          <div className="space-y-3"><h2 className="text-lg font-bold">Processing your {kind === "receipt" ? "receipt" : "image"}</h2>
        <p role="status">{pollPaused ? "OCR is still queued. Check again when the worker is available." : "Reading image..."}</p>
        {!pollPaused && <progress className="w-full accent-[#4a7856]" aria-label="Waiting for OCR" />}
        {pollPaused && <button type="button" className={button} onClick={() => { setPollPaused(false); setPollRevision(value => value + 1); }}>Check OCR status</button>}
        {kind === "receipt" && <button type="button" className="ml-3 underline" disabled={!writable || busy} onClick={() => void act(async () => {
          adopt(await request<Document>(docPath + "/manual-review", { method: "POST" }));
        })}>Enter manually</button>}
          </div>
        </div>
      </div>}
      {group && document?.status === "failed" && <div className={panel}>
        <div role="status"><h2 className="font-semibold">Scanning failed</h2>
          <p className={mutedClass}>Try a sharp, well-lit image with the full document in frame, or retry this scan.</p>
        </div>
        <div className="flex flex-wrap gap-3">
          <button type="button" className={itemAction} disabled={!writable || busy} onClick={() => void act(async () => {
            adopt(await request<Document>(docPath + "/retry", { method: "POST" }));
          })}>Retry OCR</button>
          {kind === "receipt" && <button type="button" className={itemAction} disabled={!writable || busy} onClick={() => void act(async () => {
            adopt(await request<Document>(docPath + "/manual-review", { method: "POST" }));
          })}>Enter manually</button>}
          <button className={itemAction} type="button" disabled={busy} onClick={backToUploads}>Upload another image</button>
        </div>
      </div>}
      {group && document && (document.status === "review" || document.status === "applied") && <section className={panel}>
        <h2 className="font-semibold">Review {kind === "receipt" ? "receipt" : "payment evidence"}</h2>
        {kind === "payment" && <button className="underline" type="button" disabled={busy} onClick={() => downloadImage(docPath + "/image")}>Download uploaded image</button>}
        {kind === "receipt" && document.status === "review" && step === 2 && <div className="rounded-xl bg-[#eef4ef] p-3 dark:bg-[#29372e]">
          <div role="status"><p className="font-semibold">{scanHeading}</p><p className={mutedClass}>{scanDetail}</p></div>
          <div className="mt-2 flex flex-wrap gap-3">
            <button className={itemAction} type="button" disabled={busy} onClick={backToUploads}>Upload another image</button>
            {!hasFinancials && <Link to="/expenses/add" className={itemAction}>Enter an expense manually</Link>}
          </div>
        </div>}
        {kind === "receipt" && document.status === "applied" ? <div className="space-y-4">
          <div className="grid items-start gap-4 md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
            {original && <div className={panel}><h3 className="font-bold">Original receipt</h3><ImagePreview file={original} large /></div>}
            {document.reviewed && <section className={panel}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div><h3 className="font-bold">{document.reviewed.description || document.reviewed.merchant}</h3>
                  {document.reviewed.description && <p className={mutedClass}>{document.reviewed.merchant}</p>}
                  {document.reviewed.date && <p className={mutedClass}>{document.reviewed.date}</p>}</div>
                <p className="font-bold tabular-nums">{document.reviewed.total} {document.reviewed.currency}</p>
              </div>
              {document.reviewed.items.length > 0 ? <ReceiptItems items={document.reviewed.items} />
                : <p className={mutedClass}>Expense split by final amount.</p>}
            </section>}
          </div>
          {document.saved_shares && Object.keys(document.saved_shares).length > 0 &&
            <section className={panel}><h3 className="font-bold">Saved member breakdown</h3>
              <ul className="divide-y divide-[#dce7db] dark:divide-[#35483b]">
                {Object.entries(document.saved_shares).map(([id, amount]) => <li key={id} className="flex justify-between gap-3 py-2">
                  <span>{group.members.find(member => String(member.user_id) === id)?.full_name || "Member " + id}</span>
                  <span className="font-semibold tabular-nums">{amount} {document.reviewed?.currency || group.currency}</span>
                </li>)}
              </ul>
            </section>}
          <Link to="/expenses" className={button}>View expenses</Link>
        </div> : kind === "receipt" ? <>
          {step === 2 && <div className="grid items-start gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
            <section className={panel}><div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-bold">Original receipt</h3>
              <button className={itemAction} type="button" disabled={busy} onClick={() => downloadImage(docPath + "/image")}>Download</button></div>{original ? <><ImagePreview file={original} large /><details><summary className="cursor-pointer text-sm font-semibold">Enlarge receipt</summary><div className="overflow-auto"><ImagePreview file={original} large zoom /></div></details></> : <p className={mutedClass}>Preview unavailable. Try downloading the uploaded image.</p>}</section>
            <div className="min-w-0 space-y-4">
              <div className="grid gap-3 sm:grid-cols-2">
                {field("merchant", "Merchant")}{field("date", "Purchase date", "date")}{field("currency", "Currency")}
                {field("description", "Expense description")}
                {totals.map((name) => field(name, name.charAt(0).toUpperCase() + name.slice(1)))}
              </div>
              <Field label="Document review">
                <select className={control} value={useLineItems ? "items" : "total"} onChange={event => {
                  const itemized = event.target.value === "items";
                  setUseLineItems(itemized);
                  if (!itemized && isItemMode(splitMode)) setSplitMode("Equal");
                  setPreview(undefined);
                }}>
                  <option value="items">Review itemized charges</option>
                  <option value="total">Split the final amount only</option>
                </select>
              </Field>
              {!useLineItems && <p className={mutedClass}>
                Confirm the final amount and currency. Add a description if the merchant is unknown.
              </p>}
              {useLineItems && <section className={panel}>
                <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="text-lg font-bold">Itemized receipt</h3>
                {items.some((item, index) => item.suggestQuantity && !item.quantity.trim() && !itemReview[index].errors.line_total) &&
                  <button type="button" className={itemAction} onClick={() => {
                    setItems(previous => previous.map((item, index) => {
                      if (!item.suggestQuantity || item.quantity.trim() || itemReview[index].errors.line_total) return item;
                      const unit_price = item.unit_price || deriveReceiptUnitPrice("1", item.line_total, currency);
                      return { ...item, quantity: "1", unit_price, derivedPrice: !item.unit_price && Boolean(unit_price) };
                    }));
                    setPreview(undefined);
                  }}>Confirm all suggested quantities of 1</button>}</div>
                <ReceiptItems items={items} patch={patchItem} review={itemReview} remove={index => {
                  setItems(previous => previous.filter((_, position) => position !== index));
                  setPreview(undefined);
                }} />
                <button type="button" className={itemAction} onClick={() => {
                  setItems(previous => [...previous, blankItem]); setPreview(undefined);
                }}><Plus size={16} aria-hidden="true" />Add item</button>
              </section>}
              {useLineItems && items.length > 0 && <dl className="grid grid-cols-2 gap-3 rounded-xl bg-[#eef4ef] p-3 text-sm dark:bg-[#29372e]">
                <div><dt>Declared receipt subtotal</dt><dd className="font-semibold">{subtotal === undefined ? "Enter subtotal" : minorToDecimal(subtotal, currency) + " " + currency}</dd></div>
                <div><dt>Reviewed item subtotal</dt><dd className="font-semibold">{itemSubtotal === undefined ? "Check item amounts" : minorToDecimal(itemSubtotal, currency) + " " + currency}</dd></div>
              </dl>}
              {reconciliationError && <p className="text-sm font-semibold text-[#9a3d37] dark:text-[#ffc0b7]">{reconciliationError}</p>}
              <button type="button" className={button} disabled={busy || Boolean(reconciliationError) ||
                (!hasFinancials && !(finalTotal !== undefined && finalTotal > 0)) || (useLineItems && !items.length)} onClick={() => {
                if (!fields.currency?.trim()) {
                  setError("Select the receipt currency before assigning members.");
                  return;
                }
                if (fields.currency !== group.currency) {
                  setError("The receipt currency must match the group currency.");
                  return;
                }
                if (requiresTaxEntry && (useLineItems || fields.subtotal) && !fields.tax?.trim()) {
                  setError("Enter the receipt tax before assigning members.");
                  return;
                }
                if (!fields.merchant?.trim() && !fields.description?.trim()) {
                  setError("Enter a merchant or expense description.");
                  return;
                }
                try {
                  if (parseMinor(fields.total ?? "", group.currency) <= 0) throw new Error();
                } catch {
                  setError("Enter a positive final amount using the receipt currency's precision.");
                  return;
                }
                if (invalidSubtotal || invalidAdjustments) {
                  setError("Confirm the subtotal and enter valid, nonnegative adjustments before assigning members.");
                  return;
                }
                if (!itemsReady) {
                  setError("Correct the highlighted item details before assigning members.");
                  return;
                }
                setError("");
                setStep(3);
              }}>Continue to Assign Members</button>
            </div>
          </div>}
          {step === 3 && <>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-lg font-bold">Assign members</h3>
                <p className={mutedClass}>{fields.merchant || fields.description} / {useLineItems ? items.length + " items" : "Final amount only"} / {fields.total} {group.currency}</p>
              </div>
              {original && <details className="max-w-52 text-sm">
                <summary className="cursor-pointer font-semibold underline">View original receipt</summary>
                <ImagePreview file={original} large />
              </details>}
            </div>
            <Field label="Split method">
              <select className={control + " sm:max-w-xs"} value={splitMode} onChange={event => {
                setSplitMode(event.target.value as ReceiptMode); setPreview(undefined); setError("");
              }}>
                {useLineItems && <optgroup label="Split each item">
                  <option value="Items">Item quantities</option>
                  <option value="ItemEqual">Equal per item</option>
                  <option value="ItemPercent">Percentage per item</option>
                  <option value="ItemExact">Exact amounts per item</option>
                </optgroup>}
                <optgroup label="Split the whole receipt">
                  <option value="Equal">Receipt-wide equal</option>
                  <option value="Percent">Receipt-wide percentage</option>
                  <option value="Exact">Receipt-wide exact amounts</option>
                </optgroup>
              </select>
            </Field>
            {itemMode ? <>
              <p className={mutedClass}>Set a default method above, or choose a different method on any row. Percentages and exact amounts share the cost without changing the purchased quantity.</p>
              <ReceiptAllocationTable items={items} rows={rows} mode={itemMode} members={memberList} currency={currency}
                onMethod={(index, method) => patchItem(index, { allocationMode: method })} onChange={updateAllocation} onBulk={bulkAssignment} />
            </> : <div className="grid gap-3 sm:grid-cols-2">
              {memberList.map(member => {
                const update = (value: string) => {
                  setReceiptShares(previous => ({ ...previous, [splitMode]: { ...previous[splitMode], [member.user_id]: value } }));
                  setPreview(undefined);
                };
                return <Field key={member.user_id} label={"Share for " + (member.full_name || member.user_id)}>
                  {splitMode === "Equal"
                    ? <input type="checkbox" checked={shares[member.user_id] === "1"} onChange={event => update(event.target.checked ? "1" : "")} />
                    : <input className={control} inputMode="decimal" value={shares[member.user_id] || ""} onChange={event => update(event.target.value)} />}
                </Field>;
              })}
            </div>}
            <AllocationSummary rows={rows} members={memberList} currency={group.currency}
              total={fields.total ?? ""} subtotal={fields.subtotal} serverShares={preview?.shares} receiptWide={!itemMode} ready={assignmentsReady} />
          </>}
          {step === 4 && <div className="grid items-start gap-4 md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
            {original && <section className={panel}><h3 className="font-bold">Original receipt</h3><ImagePreview file={original} large /></section>}
            <section className={panel}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div><h3 className="text-lg font-bold">Review expense</h3>
                  <p>{fields.description || fields.merchant}</p>
                  {fields.description && <p className={mutedClass}>Merchant {fields.merchant}</p>}
                </div>
                <p className="font-bold tabular-nums">{fields.total} {fields.currency || group.currency}</p>
              </div>
              <p className={mutedClass}>{group.name} · Paid by {group.members.find(member => member.user_id === groups.currentUserId)?.full_name || "you"}{fields.date ? " · " + fields.date : ""}</p>
              {useLineItems && <ReceiptItems items={items} />}
              <p className={mutedClass}>Tax {fields.tax || (useLineItems ? "0" : "unrecorded")} · Tip {fields.tip || (useLineItems ? "0" : "unrecorded")} · Discount {fields.discount || (useLineItems ? "0" : "unrecorded")}</p>
            </section>
          </div>}
          <div className="flex flex-wrap gap-2">
            {step > 2 && <button type="button" className="underline" disabled={busy} onClick={() => { setStep(step - 1); setPreview(undefined); }}>Back</button>}
            {step === 3 && <button type="button" className={button} disabled={busy || !assignmentsReady} onClick={() => void act(async () => {
              const generation = previewGeneration.current;
              try {
                const result = await request<SplitPreview>(docPath + "/receipt-preview", { method: "POST", body: draft });
                if (previewGeneration.current !== generation) return;
                setPreview({ key: previewKey, result });
                setStep(4);
              } catch (error) {
                if (previewGeneration.current === generation) throw error;
              }
            })}>Preview shares</button>}
            {step === 4 && <button type="button" className={button} disabled={!writable || busy || !preview} onClick={() => void act(async () => {
              const result = await request<{ expense_id: number }>(docPath + "/apply-receipt", json(receiptPayload()));
              navigate("/expenses", { state: { receiptExpenseId: result.expense_id } });
            })}>Confirm &amp; Create Expense</button>}
          </div>
          {step === 4 && preview && <section className={panel}>
            <h3 className="font-bold">Split summary</h3>
            <ul className="space-y-2">{Object.entries(preview.shares).map(([id, share]) => {
              const parts = preview.breakdown?.[id];
              return <li key={id} className="rounded-xl bg-[#eef4ef] p-3 dark:bg-[#232b25]">
                <p className="font-semibold">{group.members.find(member => String(member.user_id) === id)?.full_name || id} / {share} {group.currency}</p>
                {parts && <p className={mutedClass}>Items {parts.subtotal} · Tax {parts.tax} · Tip {parts.tip} · Discount {parts.discount}</p>}
              </li>;
            })}</ul>
          </section>}
        </> : <>
          <div className="grid gap-3 sm:grid-cols-2">
            {field("amount", "Amount")}{field("currency", "Currency")}
            {field("date", "Transaction date", "date")}{field("reference", "Transaction reference")}
            <Field label="Provider"><select className={control} value={fields.provider || "Other"} onChange={(e) => changeField("provider", e.target.value)}>
              <option>Other</option><option>Zelle</option>
            </select></Field>
          </div>
          <div className="flex flex-wrap gap-2">{[false, true].map((submit) =>
            <button key={String(submit)} type="button" className={button} disabled={busy || (submit && !writable) || document.status === "applied"} onClick={() => void act(async () => {
              const result = await request<Match>(docPath + "/review-payment?submit=" + submit, json({
                amount: fields.amount, currency: fields.currency || group?.currency, date: fields.date || null,
                reference: fields.reference || null, provider: fields.provider || "Other",
                request_id: requestId ? Number(requestId) : null,
              }));
              setMatch(result);
              if (submit) { setDocument({ ...document, status: "applied" }); saveStatus({ ...document, status: "applied" }); setNotice("Evidence submitted for recipient review."); }
            })}>{submit ? "Submit evidence" : "Check matching"}</button>)}</div>
          {match && <>
            {match.warnings.map((warning) => <p key={warning} role="alert">{warning.replaceAll("_", " ")}</p>)}
            {match.candidate_request_ids.length > 0 && <p>Candidate requests: {match.candidate_request_ids.join(", ")}</p>}
            {match.warnings.length === 0 && <p>No matching warnings.</p>}
          </>}
        </>}
      </section>}
      {group && kind === "payment" && <>
        <section className={panel}>
          <h2 className="font-semibold">Review incoming payments</h2>
          {recipientEvidence.map((entry) => <div key={entry.id}>
            Evidence for {entry.payment_id ? "payment " + entry.payment_id : "request " + entry.request_id} / {entry.reviewed.amount} {entry.reviewed.currency}
            <button className="ml-2 underline" type="button" disabled={busy} onClick={() => downloadImage(base + "/payment-evidence/" + entry.id + "/image")}>Download evidence</button>
          </div>)}
          {payments.filter((payment) => payment.to_user_id === groups.currentUserId && payment.status === "pending").map((payment) =>
            <div className="flex flex-wrap items-center gap-2" key={payment.id}>
              <span>Payment {payment.id} / {payment.amount} {group.currency}</span>
              <button className={button} type="button" disabled={busy} onClick={() => receivePayment("confirm", payment.id)}>Confirm money received</button>
              <button className={button} type="button" disabled={busy} onClick={() => receivePayment("reject", payment.id)}>Reject</button>
            </div>)}
        </section>
        <section className={panel}>
          <h2 className="font-semibold">Share your Zelle instructions</h2>
          <Field label="Recipient-provided email or phone"><input className={control} value={contact} onChange={(e) => setContact(e.target.value)} /></Field>
          <Field label="Optional recipient QR image"><input type="file" accept="image/png,image/jpeg" onChange={(e) => setQr(e.target.files?.[0])} /></Field>
          <button type="button" className={button} disabled={busy || !writable || !contact} onClick={() => void act(async () => {
            if (qr && qr.size > 300000) throw new Error("QR image exceeds 300 KB.");
            const qr_base64 = qr ? btoa(Array.from(new Uint8Array(await qr.arrayBuffer()), (byte) => String.fromCharCode(byte)).join("")) : null;
            await request(base + "/zelle-instructions", json({ contact, qr_base64 }, "PUT"));
            setNotice("Instructions saved for eligible request participants.");
          })}>Save instructions</button>
        </section>
        <section className={panel}>
          <h2 className="font-semibold">Mock bank simulation</h2>
          <p>Simulated events cannot move money or settle a payment.</p>
          <div className="flex flex-wrap gap-2">
            {["succeeded", "failed"].map((status) => <button key={status} className={button} type="button" disabled={busy || !writable} onClick={() => void act(async () => {
              const event = { transfer_id: crypto.randomUUID(), event_id: crypto.randomUUID(), sequence: 2, status, delay_seconds: 2 };
              await request(base + "/mock-bank/events", json(event));
              await request(base + "/mock-bank/events", json({ ...event, event_id: crypto.randomUUID(), sequence: 1, status: "pending", delay_seconds: 0 }));
              setMock(event); setNotice("Simulation queued.");
            })}>Simulate {status === "succeeded" ? "success" : "failure"}</button>)}
            {mock && <>
              <button className={button} type="button" disabled={busy} onClick={() => void act(async () => {
                const result = await request<{ status: string }>(base + "/mock-bank/transfers/" + mock.transfer_id);
                setNotice("Simulated status: " + result.status);
              })}>Check simulation</button>
              <button className={button} type="button" disabled={busy} onClick={() => void act(async () => {
                const result = await request<{ duplicate: boolean }>(base + "/mock-bank/events", json(mock));
                setNotice(result.duplicate ? "Duplicate simulated event ignored." : "Simulation submitted.");
              })}>Replay event</button>
            </>}
          </div>
        </section>
      </>}
    </FinancialWorkspace>
  );
}
