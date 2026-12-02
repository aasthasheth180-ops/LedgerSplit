import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { useGroups } from "../hooks/useGroups";

type Document = {
  id: string;
  status: "queued" | "review" | "failed" | "applied";
  extraction: { fields: Record<string, string>; warnings: string[]; confidence: Record<string, number>; items: Item[] } | null;
};
type Item = { name: string; quantity: string; unit_price: string; line_total: string };
type EditableItem = Item & { quantities: Record<string, string> };
type Request = { id: number; debtor_id: number; requester_id: number; amount: string; status: string };
type Payment = { id: number; from_user_id: number; to_user_id: number; amount: string; status: string };
type Match = { warnings: string[]; candidate_request_ids: number[]; status: string };

const control = "w-full rounded-lg border border-[#b7c4b8] bg-transparent px-3 py-2";
const button = "rounded-lg bg-[#4a7856] px-4 py-2 text-white disabled:opacity-50";
const panel = "space-y-4 rounded-xl border border-[#b7c4b8] p-4";
const blankItem: EditableItem = { name: "", quantity: "", unit_price: "", line_total: "", quantities: {} };
const totals = ["subtotal", "tax", "discount", "tip", "total"];
const json = (body: unknown, method = "POST") => ({ method, body: JSON.stringify(body) });

function Field({ children, label }: { children: ReactNode; label: string }) {
  return <label className="block space-y-1"><span className="text-sm font-medium">{label}</span>{children}</label>;
}

export default function FinancialDocumentsPage() {
  const { request } = useApi();
  const groups = useGroups();
  const [groupId, setGroupId] = useState("");
  const [kind, setKind] = useState<"receipt" | "payment">("receipt");
  const [file, setFile] = useState<File>();
  const [document, setDocument] = useState<Document>();
  const [fields, setFields] = useState<Record<string, string>>({});
  const [splitMode, setSplitMode] = useState("Items");
  const [shares, setShares] = useState<Record<string, string>>({});
  const [items, setItems] = useState<EditableItem[]>([]);
  const [preview, setPreview] = useState<Record<string, string>>();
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
  const group = groups.groups.find((record) => String(record.id) === groupId);
  const base = "/groups/" + groupId;
  const docPath = base + "/documents/" + document?.id;

  async function act(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    setNotice("");
    try { await work(); }
    catch (err) { setError(err instanceof Error ? err.message : "Request failed"); }
    finally { setBusy(false); }
  }

  function adopt(record: Document) {
    setDocument(record);
    setFields(record.extraction?.fields ?? {});
    setSplitMode("Items");
    setShares({});
    setItems(record.extraction?.items.map((item) => ({ ...item, quantities: {} })) ?? []);
    setPreview(undefined);
    setMatch(undefined);
  }

  useEffect(() => {
    if (document?.status !== "queued") return;
    const controller = new AbortController();
    const timer = window.setInterval(() => {
      void request<Document>(docPath, { signal: controller.signal })
        .then((record) => {
          if (record.status !== "queued") adopt(record);
        })
        .catch((err) => { if (!controller.signal.aborted) setError(err.message); });
    }, 1500);
    return () => { window.clearInterval(timer); controller.abort(); };
  }, [docPath, document?.status, request]);

  function changeField(name: string, value: string) {
    setFields((previous) => ({ ...previous, [name]: value }));
    setPreview(undefined);
    setMatch(undefined);
  }

  function patchItem(index: number, patch: Partial<EditableItem>) {
    setItems((previous) => previous.map((item, i) => i === index ? { ...item, ...patch } : item));
    setPreview(undefined);
  }

  function receivePayment(action: "confirm" | "reject", id: number) {
    void act(async () => {
      await request(base + "/payments/" + id + "/" + action, { method: "POST" });
      setPayments(await request<Payment[]>(base + "/payments"));
      setNotice(action === "confirm" ? "Receipt of payment confirmed." : "Payment rejected.");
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

  function receiptPayload() {
    return {
      merchant: fields.merchant ?? "", date: fields.date || null,
      currency: fields.currency || group?.currency, split_mode: splitMode,
      shares: Object.entries(shares).filter(([, value]) => value !== "").map(([user_id, value]) => ({ user_id: Number(user_id), value })),
      ...Object.fromEntries(totals.map((name) => [name, fields[name] || (["tax", "tip", "discount"].includes(name) ? "0" : "")])),
      items: items.map(({ quantities, ...item }) => ({
        ...item, assignments: Object.entries(quantities)
          .filter(([, quantity]) => quantity !== "")
          .map(([user_id, quantity]) => ({ user_id: Number(user_id), quantity })),
      })),
    };
  }

  const writable = Boolean(group && !group.archived_at);
  const pendingRequests = requests.filter((record) => record.status === "pending" && record.debtor_id === groups.currentUserId);
  const field = (name: string, title = name, type = "text") => (
    <Field key={name} label={title}>
      <input className={control} type={type} value={fields[name] ?? ""} onChange={(e) => changeField(name, e.target.value)} />
      {document?.extraction?.confidence[name] !== undefined && document.extraction.fields[name] === fields[name] &&
        <span className="text-xs">OCR confidence {document.extraction.confidence[name]}%</span>}
    </Field>
  );

  return (
    <main className="mx-auto max-w-4xl space-y-5 px-4 py-8">
      <Link className="underline" to="/expenses">Back to expenses</Link>
      <h1 className="text-2xl font-bold">Receipts and payment evidence</h1>
      {groups.isLoading && <p role="status">Loading groups</p>}
      {groups.error && <p role="alert">{groups.error}</p>}
      {error && <p role="alert" className="text-red-700 dark:text-red-300">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      <Field label="Group">
        <select className={control} value={groupId} onChange={(e) => {
          setGroupId(e.target.value); setDocument(undefined); setRequests([]); setPayments([]);
          setRequestId(""); setPaymentId(""); setReportedAmount(""); setInstructions(undefined); setContact(""); setQr(undefined);
          setMock(undefined); setRecipientEvidence([]); setError(""); setNotice("");
        }} disabled={busy}>
          <option value="">Select a group</option>
          {groups.groups.map((record) => <option key={record.id} value={record.id}>{record.name}</option>)}
        </select>
      </Field>
      {group && <section className={panel}>
        <h2 className="font-semibold">Upload an image</h2>
        <Field label="Document type">
          <select className={control} value={kind} disabled={busy} onChange={(e) => {
            setKind(e.target.value as "receipt" | "payment"); setDocument(undefined);
          }}>
            <option value="receipt">Receipt</option><option value="payment">Payment screenshot</option>
          </select>
        </Field>
        {kind === "payment" && <>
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
        <Field label="PNG or JPEG image"><input type="file" accept="image/png,image/jpeg" onChange={(e) => setFile(e.target.files?.[0])} /></Field>
        <button className={button} type="button" disabled={!file || !writable || busy} onClick={() => void act(async () => {
          if (!file) return;
          const query = new URLSearchParams();
          if (kind === "payment" && paymentId) query.set("payment_id", paymentId);
          if (kind === "payment" && requestId) query.set("request_id", requestId);
          adopt(await request<Document>(base + "/documents/" + kind + "?" + query, {
            method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: file,
          }));
        })}>Upload for OCR</button>
      </section>}
      {document?.status === "queued" && <p role="status">Reading image...</p>}
      {document?.status === "failed" && <div role="status">
        OCR could not read the image. Enter the details manually or{" "}
        <button type="button" className="underline" disabled={busy} onClick={() => void act(async () => {
          adopt(await request<Document>(docPath + "/retry", { method: "POST" }));
        })}>retry OCR</button>.
      </div>}
      {document && document.status !== "queued" && <section className={panel}>
        <h2 className="font-semibold">Review {kind === "receipt" ? "receipt" : "payment evidence"}</h2>
        <button className="underline" type="button" disabled={busy} onClick={() => downloadImage(docPath + "/image")}>Download uploaded image</button>
        {document.extraction?.warnings.map((warning) => <p key={warning}>{warning.replaceAll("_", " ")}</p>)}
        {kind === "receipt" ? <>
          <div className="grid gap-3 sm:grid-cols-2">
            {field("merchant", "Merchant")}{field("date", "Purchase date", "date")}{field("currency", "Currency")}
            {totals.map((name) => field(name, name.charAt(0).toUpperCase() + name.slice(1)))}
          </div>
          <Field label="Split method">
            <select className={control} value={splitMode} onChange={(e) => {
              setSplitMode(e.target.value); setShares({}); setPreview(undefined);
            }}>
              <option value="Items">Item quantities</option><option>Equal</option><option>Percent</option><option>Exact</option>
            </select>
          </Field>
          {splitMode !== "Items" && group?.members.map((member) => <Field key={member.user_id} label={"Share for " + (member.full_name || member.user_id)}>
            {splitMode === "Equal" ? <input type="checkbox" checked={shares[member.user_id] === "1"} onChange={(e) => {
              setShares({ ...shares, [member.user_id]: e.target.checked ? "1" : "" }); setPreview(undefined);
            }} /> : <input className={control} inputMode="decimal" value={shares[member.user_id] || ""} onChange={(e) => {
              setShares({ ...shares, [member.user_id]: e.target.value }); setPreview(undefined);
            }} />}
          </Field>)}
          {items.map((item, index) => <fieldset className={panel} key={index}>
            <legend>Item {index + 1}</legend>
            <div className="grid gap-3 sm:grid-cols-2">
              {(["name", "quantity", "unit_price", "line_total"] as const).map((name) => (
                <Field key={name} label={name.replaceAll("_", " ")}>
                  <input className={control} value={item[name]} onChange={(e) => patchItem(index, { [name]: e.target.value })} />
                </Field>
              ))}
              {splitMode === "Items" && group?.members.map((member) => <Field key={member.user_id} label={"Quantity for " + (member.full_name || member.user_id)}>
                <input className={control} inputMode="decimal" value={item.quantities[member.user_id] ?? ""} onChange={(e) => {
                  patchItem(index, { quantities: { ...item.quantities, [member.user_id]: e.target.value } });
                }} />
              </Field>)}
            </div>
            <button type="button" className="underline" onClick={() => {
              setItems((previous) => previous.filter((_, i) => i !== index)); setPreview(undefined);
            }}>Remove item</button>
          </fieldset>)}
          <button type="button" className="underline" onClick={() => { setItems((previous) => [...previous, blankItem]); setPreview(undefined); }}>Add item</button>
          <div className="flex flex-wrap gap-2">
            <button type="button" className={button} disabled={busy} onClick={() => void act(async () => {
              const result = await request<{ shares: Record<string, string> }>(docPath + "/receipt-preview", json(receiptPayload()));
              setPreview(result.shares);
            })}>Preview shares</button>
            <button type="button" className={button} disabled={!writable || busy || !preview || document.status === "applied"} onClick={() => void act(async () => {
              const result = await request<{ expense_id: number }>(docPath + "/apply-receipt", json(receiptPayload()));
              setNotice("Expense " + result.expense_id + " created.");
              setDocument({ ...document, status: "applied" });
            })}>Create expense</button>
          </div>
          {preview && <ul>{Object.entries(preview).map(([id, share]) => (
            <li key={id}>{group?.members.find((member) => String(member.user_id) === id)?.full_name || id} / {share} {group?.currency}</li>
          ))}</ul>}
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
              if (submit) { setDocument({ ...document, status: "applied" }); setNotice("Evidence submitted for recipient review."); }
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
    </main>
  );
}
