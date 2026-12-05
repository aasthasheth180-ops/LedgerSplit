import { cardClass, fieldClass, mutedClass } from "./layout/FinancialWorkspace";
import { minorToDecimal, parseMinor } from "../lib/currency";
import type { GroupCurrency } from "../lib/groups";

export type ItemMode = "Items" | "ItemEqual" | "ItemPercent";
export type ReceiptMode = ItemMode | "Equal" | "Percent" | "Exact";
export type Member = { user_id: number; full_name: string | null };
export type Allocation = Record<string, string>;
export type ReceiptItem = { name: string; quantity: string; unit_price: string; line_total: string };
export type EditableReceiptItem = ReceiptItem & { allocations: Partial<Record<ItemMode, Allocation>> };
type Row = { status: string; valid: boolean; quantities: Allocation };

export function isItemMode(mode: ReceiptMode): mode is ItemMode {
  return mode === "Items" || mode === "ItemEqual" || mode === "ItemPercent";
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

export function allocateRow(item: EditableReceiptItem, mode: ItemMode, members: Member[]): Row {
  const invalid = (status: string): Row => ({ status, valid: false, quantities: {} });
  const purchased = units(item.quantity, 3);
  if (!(purchased > 0 && purchased < 10 ** 10)) return invalid("Check purchased quantity");
  const entries = Object.entries(item.allocations[mode] ?? {}).filter(([, value]) => value.trim() !== "");
  const ids = entries.map(([id]) => Number(id));
  if (!ids.length) return invalid("Unassigned");
  if (ids.length > 100 || ids.some(id => !members.some(member => member.user_id === id))) return invalid("Check selected members");
  let status = "Allocated";
  let valid = true;
  let assigned: Allocation;
  if (mode === "ItemEqual") {
    if (ids.length > purchased) return invalid("Quantity too small to share");
    assigned = distributeUnits(purchased, ids);
    if (purchased % ids.length) status = "Allocated with quantity remainder";
  } else {
    const digits = mode === "Items" ? 3 : 2;
    const amounts = entries.map(([, value]) => units(value, digits));
    if (amounts.some(value => !(value >= 0))) return invalid(`Use up to ${digits} decimal places`);
    const sum = amounts.reduce((sum, value) => sum + value, 0);
    const target = mode === "Items" ? purchased : 10_000;
    if (sum > target) return invalid("Overallocated");
    if (sum < target) {
      valid = false;
      status = "Underallocated";
    }
    if (mode === "ItemPercent" && amounts.some(value => (BigInt(value) * BigInt(purchased)) % 10_000n !== 0n)) {
      return invalid("Percentages must convert to quantity exactly. Try Equal per item or Item quantities.");
    }
    assigned = Object.fromEntries(ids.map((id, index) => [
      id, String(mode === "Items" ? amounts[index] : Number(BigInt(amounts[index]) * BigInt(purchased) / 10_000n)),
    ]));
  }
  return {
    valid, status,
    quantities: Object.fromEntries(Object.entries(assigned).filter(([, value]) => Number(value) > 0)
      .map(([id, value]) => [id, String(Number(value) / 1_000)])),
  };
}

function commonDivisor(a: number, b: number): number {
  while (b) [a, b] = [b, a % b];
  return a;
}

export function shareItem(item: EditableReceiptItem, mode: ItemMode, members: Member[]): Allocation | undefined {
  const purchased = units(item.quantity, 3);
  const ids = members.map(member => member.user_id);
  if (!ids.length || ids.length > 100 || !(purchased >= ids.length && purchased < 10 ** 10)) return undefined;
  if (mode === "ItemEqual") return Object.fromEntries(ids.map(id => [id, "1"]));
  const ticks = mode === "ItemPercent" ? commonDivisor(purchased, 10_000) : purchased;
  if (ticks < ids.length) return undefined;
  const raw = distributeUnits(ticks, ids);
  return Object.fromEntries(Object.entries(raw).map(([id, value]) => [
    id, mode === "ItemPercent" ? minorToDecimal(Number(value) * (10_000 / ticks), "USD") : String(Number(value) / 1_000),
  ]));
}

function readMoney(value: string, currency: GroupCurrency): number | undefined {
  try { return parseMinor(value, currency); } catch { return undefined; }
}

export function AllocationSummary({items, rows, members, currency, total, serverShares, receiptWide, ready}: {
  items: EditableReceiptItem[];
  rows: Row[];
  members: Member[];
  currency: GroupCurrency;
  total: string;
  serverShares?: Allocation;
  receiptWide: boolean;
  ready: boolean;
}) {
  const receiptTotal = readMoney(total, currency);
  const amounts = Object.fromEntries(members.map(member => [member.user_id, 0]));
  rows.forEach((row, index) => {
    if (!Object.keys(row.quantities).length) return;
    const lineTotal = readMoney(items[index].line_total, currency);
    if (lineTotal === undefined || lineTotal < 0) return;
    const purchased = BigInt(units(items[index].quantity, 3));
    for (const [id, quantity] of Object.entries(row.quantities)) {
      amounts[id] += Number(BigInt(lineTotal) * BigInt(units(quantity, 3)) / purchased);
    }
  });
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
          : "Provisional item amounts exclude invalid shares, tax, discounts, tips and final rounding."}</p></div>
    <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
      <div><dt>Receipt total</dt><dd className="font-bold">{money(receiptTotal)}</dd></div>
      <div><dt>Allocated</dt><dd className="font-bold">{pending ? "Pending" : money(allocated)}</dd></div>
      <div><dt>Remaining</dt><dd className="font-bold">{pending ? "Pending" : money(receiptTotal === undefined ? undefined : receiptTotal - allocated)}</dd></div>
      {receiptWide ? <div><dt>Receipt-wide assignments</dt><dd className="font-bold">{ready ? "Complete" : "Incomplete"}</dd></div>
        : <div><dt>Incomplete or invalid</dt><dd className="font-bold">{invalid} {invalid === 1 ? "item" : "items"}</dd></div>}
    </dl>
    <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{members.map(member => {
      const amount = amounts[member.user_id];
      const percent = receiptTotal && receiptTotal > 0 ? amount / receiptTotal * 100 : 0;
      const name = member.full_name || "Member " + member.user_id;
      return <li key={member.user_id} className="space-y-1 rounded-xl bg-[#eef4ef] p-3 text-sm dark:bg-[#232b25]">
        <p className="flex flex-wrap justify-between gap-x-3"><strong>{name}</strong><span>{pending ? "Pending" : money(amount)}</span></p>
        {!pending && <div className="flex items-center gap-2">
          <progress className="h-2 w-full appearance-none overflow-hidden rounded-full bg-[#dce7db] [&::-webkit-progress-bar]:bg-[#dce7db] [&::-webkit-progress-value]:bg-[#4a7856] [&::-moz-progress-bar]:bg-[#4a7856] dark:bg-[#35483b] dark:[&::-webkit-progress-bar]:bg-[#35483b] dark:[&::-webkit-progress-value]:bg-[#8dc99c] dark:[&::-moz-progress-bar]:bg-[#8dc99c]" max={100} value={Math.min(percent, 100)} aria-label={name + " share of receipt"} />
          <span className="tabular-nums">{percent.toFixed(1)}%</span>
        </div>}
      </li>;
    })}</ul>
  </section>;
}

const secondary = "min-h-10 rounded-lg border border-[#dce7db] px-2.5 text-xs font-semibold hover:bg-[#eef4ef] focus-visible:outline-[#4a7856] dark:border-[#35483b] dark:hover:bg-[#29372e]";

export default function ReceiptAllocationTable({items, rows, members, mode, onChange, onBulk}: {
  items: EditableReceiptItem[];
  rows: Row[];
  members: Member[];
  mode: ItemMode;
  onChange: (index: number, values: Allocation) => void;
  onBulk: (share: boolean, index?: number) => void;
}) {
  const inputKind = mode === "ItemPercent" ? "Percentage" : mode === "Items" ? "Quantity" : "Select";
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
          const values = item.allocations[mode] ?? {};
          return <tr key={index} className="odd:bg-[#f7f9f6] dark:odd:bg-[#232b25]">
            <th scope="row" className="sticky left-0 z-10 max-w-28 break-words border-t border-[#dce7db] bg-white p-2 shadow-[2px_0_4px_#0001] dark:border-[#35483b] dark:bg-[#1b201d] sm:max-w-44">
              {label}<span className="block text-[11px] font-normal sm:hidden">Qty {item.quantity || "—"} · Unit {item.unit_price || "—"} · Total {item.line_total || "—"}</span>
              <span aria-hidden="true" className="block text-[11px] font-normal sm:hidden">{rows[index].status}</span>
            </th>
            {[item.quantity, item.unit_price, item.line_total].map((value, position) =>
              <td key={position} className="hidden p-2 tabular-nums sm:table-cell">{value || "—"}</td>)}
            {members.map(member => {
              const name = member.full_name || "Member " + member.user_id;
              const accessibleName = `${inputKind} for ${name}: ${label} (item ${index + 1})`;
              return <td key={member.user_id} className="p-2">
                {mode === "ItemEqual"
                  ? <label className="inline-flex size-11 cursor-pointer items-center justify-center"><input
                    type="checkbox" className="size-5 accent-[#4a7856]" aria-label={accessibleName}
                    checked={values[member.user_id] === "1"}
                    onChange={event => onChange(index, { ...values, [member.user_id]: event.target.checked ? "1" : "" })} /></label>
                  : <input className={fieldClass + " min-h-11 w-24 tabular-nums"} inputMode="decimal"
                    aria-label={accessibleName} value={values[member.user_id] ?? ""}
                    onChange={event => onChange(index, { ...values, [member.user_id]: event.target.value })} />}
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
