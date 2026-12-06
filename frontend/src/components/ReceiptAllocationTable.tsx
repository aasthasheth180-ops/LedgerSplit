import { cardClass, fieldClass, mutedClass } from "./layout/FinancialWorkspace";
import { minorToDecimal, parseMinor } from "../lib/currency";
import type { GroupCurrency } from "../lib/groups";

export type ItemMode = "Items" | "ItemEqual" | "ItemPercent" | "ItemExact";
export type ReceiptMode = ItemMode | "Equal" | "Percent" | "Exact";
export type Member = { user_id: number; full_name: string | null };
export type Allocation = Record<string, string>;
export type ReceiptItem = { name: string; quantity: string; unit_price: string; line_total: string };
export type EditableReceiptItem = ReceiptItem & { allocations: Partial<Record<ItemMode, Allocation>>; allocationMode?: ItemMode };
type Row = { status: string; valid: boolean; provisional?: Record<string, number>; assignments?: { user_id: number; quantity?: string; value?: string }[] };
export const itemMethods = { Items: "quantity", ItemEqual: "equal", ItemPercent: "percentage", ItemExact: "exact" } as const;

export function isItemMode(mode: ReceiptMode): mode is ItemMode {
  return mode === "Items" || mode === "ItemEqual" || mode === "ItemPercent" || mode === "ItemExact";
}

function units(value: string, digits: number): number {
  const match = new RegExp(`^(\\d{1,9})(?:\\.(\\d{1,${digits}}))?$`).exec(value.trim().replace(/^\./, "0."));
  return match ? Number(match[1]) * 10 ** digits + Number((match[2] ?? "").padEnd(digits, "0")) : NaN;
}

function distributeUnits(total: number, ids: number[]): Allocation {
  const share = Math.floor(total / ids.length);
  const remainder = total % ids.length;
  return Object.fromEntries([...ids].sort((a, b) => a - b).map((id, index) => [
    id, String(share + Number(index < remainder)),
  ]));
}

export function allocateRow(item: EditableReceiptItem, mode: ItemMode, members: Member[], currency: GroupCurrency): Row {
  const invalid = (status: string): Row => ({ status, valid: false });
  const purchased = units(item.quantity, 3);
  if (!(purchased > 0 && purchased < 10 ** 10)) return invalid("Check purchased quantity");
  const entries = Object.entries(item.allocations[mode] ?? {}).filter(([, value]) => value.trim() !== "");
  const ids = entries.map(([id]) => Number(id));
  if (!ids.length) return invalid("Unassigned");
  if (ids.length > 100 || ids.some(id => !members.some(member => member.user_id === id))) return invalid("Check selected members");
  const total = readMoney(item.line_total, currency);
  if (total === undefined || total < 0) return invalid("Check line total");
  const values = entries.map(([, value]) => mode === "ItemEqual" ? 1 :
    mode === "ItemExact" ? readMoney(value, currency) : units(value, mode === "Items" ? 3 : 2));
  if (values.some(value => value === undefined || !(value >= 0))) return invalid("Check share precision and amount");
  const weights = values.map(value => value ?? 0);
  const sum = weights.reduce((a, b) => a + b, 0);
  const target = mode === "Items" ? purchased : mode === "ItemPercent" ? 10_000 : mode === "ItemExact" ? total : ids.length;
  if (sum > target || (mode === "Items" && weights.includes(0))) {
    return invalid(mode === "Items" && weights.includes(0) ? "Enter positive quantities or clear unused members" :
      "Overallocated");
  }
  const complete = sum === target;
  const denominator = BigInt(target || 1);
  const ranked = ids.map((id, index) => {
    const weighted = BigInt(total) * BigInt(weights[index]);
    return { id, amount: mode === "ItemExact" ? weights[index] : Number(weighted / denominator),
      remainder: mode === "ItemExact" ? 0n : weighted % denominator };
  }).sort((a, b) => a.remainder === b.remainder ? a.id - b.id : a.remainder > b.remainder ? -1 : 1);
  const remainder = complete ? total - ranked.reduce((amount, share) => amount + share.amount, 0) : 0;
  return {
    valid: complete, status: complete ? "Allocated" : "Underallocated",
    provisional: Object.fromEntries(ranked.map(({ id, amount }, index) => [id, amount + Number(index < remainder)])),
    assignments: ids.map((user_id, index) => ({
      user_id, ...(mode === "Items" ? { quantity: String(weights[index] / 1_000) } :
        mode === "ItemPercent" ? { value: minorToDecimal(weights[index], "USD") } :
        mode === "ItemExact" ? { value: minorToDecimal(weights[index], currency) } : {}),
    })),
  };
}

export function shareItem(item: EditableReceiptItem, mode: ItemMode, members: Member[], currency: GroupCurrency): Allocation | undefined {
  const purchased = units(item.quantity, 3);
  const ids = members.map(member => member.user_id);
  if (!ids.length || ids.length > 100 || !(purchased > 0 && purchased < 10 ** 10)) return undefined;
  if (mode === "ItemExact") {
    const total = readMoney(item.line_total, currency);
    if (total === undefined || total < 0) return undefined;
    return Object.fromEntries(Object.entries(distributeUnits(total, ids)).map(([id, value]) => [id, minorToDecimal(Number(value), currency)]));
  }
  if (purchased < ids.length && mode === "Items") return undefined;
  if (mode === "ItemEqual") return Object.fromEntries(ids.map(id => [id, "1"]));
  const ticks = mode === "ItemPercent" ? 10_000 : purchased;
  if (ticks < ids.length) return undefined;
  const raw = distributeUnits(ticks, ids);
  return Object.fromEntries(Object.entries(raw).map(([id, value]) => [
    id, mode === "ItemPercent" ? minorToDecimal(Number(value), "USD") : String(Number(value) / 1_000),
  ]));
}

function readMoney(value: string, currency: GroupCurrency): number | undefined {
  try { return parseMinor(value, currency); } catch { return undefined; }
}

export function AllocationSummary({rows, members, currency, total, subtotal, serverShares, receiptWide, ready}: {
  rows: Row[];
  members: Member[];
  currency: GroupCurrency;
  total: string;
  subtotal?: string;
  serverShares?: Allocation;
  receiptWide: boolean;
  ready: boolean;
}) {
  const receiptTotal = readMoney(total, currency);
  const amounts = Object.fromEntries(members.map(member => [member.user_id, 0]));
  for (const row of rows) {
    for (const [id, amount] of Object.entries(row.provisional ?? {})) amounts[id] += amount;
  }
  const allocatedItems = Object.values(amounts).reduce((sum, value) => sum + value, 0);
  const itemSubtotal = readMoney(subtotal ?? "", currency);
  if (serverShares) {
    for (const member of members) amounts[member.user_id] = readMoney(serverShares[member.user_id] ?? "0", currency) ?? 0;
  }
  const allocated = Object.values(amounts).reduce((sum, value) => sum + value, 0);
  const invalid = rows.filter(row => !row.valid).length;
  const pending = receiptWide && !serverShares;
  const money = (value?: number) => value === undefined || !Number.isSafeInteger(value) ? "Unavailable" : minorToDecimal(value, currency) + " " + currency;
  return <section className={cardClass + " space-y-4"} aria-label="Allocation summary">
    <div><h3 className="font-bold">Allocation summary</h3>
      <p className={mutedClass}>{serverShares
        ? "Server-calculated preview includes tax, discounts, tips and rounding."
        : receiptWide ? (ready ? "Waiting for the server to calculate the receipt-wide split." : "Complete the receipt-wide assignments to calculate shares.")
          : "Provisional amounts show assigned item costs before tax, discounts and tips."}</p></div>
    <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
      <div><dt>Receipt total</dt><dd className="font-bold">{money(receiptTotal)}</dd></div>
      <div><dt>{receiptWide ? "Allocated" : "Allocated item subtotal"}</dt><dd className="font-bold">{pending ? "Pending" : money(receiptWide ? allocated : allocatedItems)}</dd></div>
      <div><dt>{receiptWide ? "Remaining" : "Unallocated item amounts"}</dt><dd className="font-bold">{pending ? "Pending" : money(receiptWide ? receiptTotal === undefined ? undefined : receiptTotal - allocated : itemSubtotal === undefined ? undefined : itemSubtotal - allocatedItems)}</dd></div>
      {receiptWide ? <div><dt>Receipt-wide assignments</dt><dd className="font-bold">{ready ? "Complete" : "Incomplete"}</dd></div>
        : <div><dt>Incomplete or invalid</dt><dd className="font-bold">{invalid} {invalid === 1 ? "item" : "items"}</dd></div>}
    </dl>
    <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{members.map(member => {
      const amount = amounts[member.user_id];
      const denominator = serverShares || receiptWide ? receiptTotal : itemSubtotal;
      const percent = denominator && denominator > 0 ? amount / denominator * 100 : 0;
      const name = member.full_name || "Member " + member.user_id;
      return <li key={member.user_id} className="space-y-1 rounded-xl bg-[#eef4ef] p-3 text-sm dark:bg-[#232b25]">
        <p className="flex flex-wrap justify-between gap-x-3"><strong>{name}</strong><span>{pending ? "Pending" : money(amount)}</span></p>
        {!pending && <div className="flex items-center gap-2">
          <progress className="h-2 w-full appearance-none overflow-hidden rounded-full bg-[#dce7db] [&::-webkit-progress-bar]:bg-[#dce7db] [&::-webkit-progress-value]:bg-[#4a7856] [&::-moz-progress-bar]:bg-[#4a7856] dark:bg-[#35483b] dark:[&::-webkit-progress-bar]:bg-[#35483b] dark:[&::-webkit-progress-value]:bg-[#8dc99c] dark:[&::-moz-progress-bar]:bg-[#8dc99c]" max={100} value={Math.min(percent, 100)} aria-label={name + (serverShares ? " share of receipt total" : " share of item subtotal")} />
          <span className="tabular-nums">{percent.toFixed(1)}%</span>
        </div>}
      </li>;
    })}</ul>
  </section>;
}

const secondary = "min-h-10 rounded-lg border border-[#dce7db] px-2.5 text-xs font-semibold hover:bg-[#eef4ef] focus-visible:outline-[#4a7856] dark:border-[#35483b] dark:hover:bg-[#29372e]";

export default function ReceiptAllocationTable({items, rows, members, mode, currency, onChange, onMethod, onBulk}: {
  items: EditableReceiptItem[];
  rows: Row[];
  members: Member[];
  mode: ItemMode;
  currency: GroupCurrency;
  onMethod: (index: number, method: ItemMode) => void;
  onChange: (index: number, values: Allocation) => void;
  onBulk: (share: boolean, index?: number) => void;
}) {
  return <section className="min-w-0 space-y-3">
    <div className="flex flex-wrap gap-2">
      <button type="button" className={secondary} onClick={() => onBulk(true)}>Share all equally</button>
      <button type="button" className={secondary} onClick={() => onBulk(false)}>Clear all assignments</button>
    </div>
    <div tabIndex={0} aria-label="Scrollable receipt allocations" role="region" className="max-h-[34rem] max-w-full overflow-auto rounded-xl border border-[#dce7db] focus-visible:outline-[#4a7856] dark:border-[#35483b]">
      <table className="w-full min-w-max border-separate border-spacing-0 text-left text-sm">
        <caption className="sr-only">Receipt item allocations</caption>
        <thead className="sticky top-0 z-20 bg-[#eef4ef] dark:bg-[#232b25]">
          <tr>
            <th scope="col" className="sticky left-0 z-10 bg-[#eef4ef] p-2 dark:bg-[#232b25]">Item</th>
            <th scope="col" className="hidden p-2 sm:table-cell">Purchased qty</th><th scope="col" className="hidden p-2 sm:table-cell">Unit price</th><th scope="col" className="hidden p-2 sm:table-cell">Line total</th>
            {members.map(member => <th scope="col" key={member.user_id} className="w-28 max-w-36 break-words p-2">{member.full_name || "Member " + member.user_id}</th>)}
            <th scope="col" className="p-2">Validation</th><th scope="col" className="p-2">Row actions</th>
          </tr>
        </thead>
        <tbody>{items.map((item, index) => {
          const label = item.name || "Item " + (index + 1);
          const method = item.allocationMode ?? mode;
          const values = item.allocations[method] ?? {};
          const inputKind = method === "ItemPercent" ? "Percentage" : method === "Items" ? "Quantity" : method === "ItemExact" ? "Exact amount" : "Select";
          return <tr key={index} className="odd:bg-[#f7f9f6] dark:odd:bg-[#232b25]">
            <th scope="row" className="sticky left-0 z-10 max-w-28 break-words border-t border-[#dce7db] bg-white p-2 shadow-[2px_0_4px_#0001] dark:border-[#35483b] dark:bg-[#1b201d] sm:max-w-44">
              {label}<select aria-label={`Split method for ${label} (item ${index + 1})`} className="mt-1 block w-full rounded border bg-transparent text-xs"
                value={method} onChange={e => onMethod(index, e.target.value as ItemMode)}>
                <option value="Items">Quantity</option><option value="ItemEqual">Equal</option>
                <option value="ItemPercent">Percentage</option><option value="ItemExact">Exact amount</option>
              </select><span className="block text-[11px] font-normal sm:hidden">Qty {item.quantity || "—"} · Unit {item.unit_price || "—"} · Total {item.line_total || "—"}</span>
              <span aria-hidden="true" className="block text-[11px] font-normal sm:hidden">{rows[index].status}</span>
            </th>
            {[item.quantity, item.unit_price, item.line_total].map((value, position) =>
              <td key={position} className="hidden p-2 tabular-nums sm:table-cell">{value || "—"}</td>)}
            {members.map(member => {
              const name = member.full_name || "Member " + member.user_id;
              const accessibleName = `${inputKind} for ${name}: ${label} (item ${index + 1})`;
              return <td key={member.user_id} className="p-2">
                {method === "ItemEqual"
                  ? <label className="inline-flex size-11 cursor-pointer items-center justify-center"><input
                    type="checkbox" className="size-5 accent-[#4a7856]" aria-label={accessibleName}
                    checked={values[member.user_id] === "1"}
                    onChange={event => onChange(index, { ...values, [member.user_id]: event.target.checked ? "1" : "" })} /></label>
                  : <input className={fieldClass + " min-h-11 w-24 tabular-nums"} inputMode="decimal"
                    aria-label={accessibleName} value={values[member.user_id] ?? ""}
                    onChange={event => onChange(index, { ...values, [member.user_id]: event.target.value })} />}
                {rows[index].provisional?.[member.user_id] !== undefined &&
                  <span className="block text-xs tabular-nums">{minorToDecimal(rows[index].provisional![member.user_id], currency)} {currency}</span>}
              </td>;
            })}
            <td className={"min-w-32 p-2 text-xs font-semibold " + (rows[index].valid
              ? "text-[#365940] dark:text-[#bce6c5]" : "text-[#9a3d37] dark:text-[#ffc0b7]")}>{rows[index].status}</td>
            <td className="p-2"><div className="flex gap-1">
              <button type="button" className={secondary} aria-label={"Share with all members: " + label} onClick={() => onBulk(true, index)}>Share</button>
              <button type="button" className={secondary} aria-label={"Clear assignments: " + label} onClick={() => onBulk(false, index)}>Clear</button>
            </div></td>
          </tr>;
        })}</tbody>
      </table>
    </div>
  </section>;
}
