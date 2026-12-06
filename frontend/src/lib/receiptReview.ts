import { currencyDigits, minorToDecimal, parseMinor } from "./currency";
import type { GroupCurrency } from "./groups";
import type { ReceiptItem } from "../components/ReceiptAllocationTable";

type ReviewErrors = Partial<Record<keyof ReceiptItem, string>>;

function quantityUnits(raw: string): number {
  const match = /^(\d{1,7})(?:\.(\d{1,3}))?$/.exec(raw.trim().replace(/^\./, "0."));
  return match ? Number(match[1]) * 1_000 + Number((match[2] ?? "").padEnd(3, "0")) : NaN;
}

function moneyUnits(raw: string, currency: GroupCurrency): number {
  const value = raw.trim().replace(/^\./, "0.");
  if (!/^\d{1,10}(?:\.\d+)?$/.test(value)) return NaN;
  try { return parseMinor(value, currency); } catch { return NaN; }
}

export function deriveReceiptUnitPrice(quantity: string, total: string, currency: GroupCurrency): string {
  const units = quantityUnits(quantity);
  const amount = moneyUnits(total, currency);
  if (!(units > 0) || !Number.isSafeInteger(amount)) return "";
  const scaled = BigInt(amount) * 1_000n;
  const divisor = BigInt(units);
  if (scaled % divisor !== 0n) return "";
  const price = Number(scaled / divisor);
  return price < 10 ** (10 + currencyDigits(currency)) ? minorToDecimal(price, currency) : "";
}

export function receiptItemErrors(item: ReceiptItem, currency: GroupCurrency): ReviewErrors {
  const errors: ReviewErrors = {};
  const quantity = quantityUnits(item.quantity);
  const total = moneyUnits(item.line_total, currency);
  const price = moneyUnits(item.unit_price, currency);
  if (!item.name.trim() || item.name.length > 120) errors.name = "Enter an item name of up to 120 characters.";
  if (!(quantity > 0)) errors.quantity = "Enter or confirm a positive quantity with up to three decimal places.";
  if (!Number.isSafeInteger(total)) errors.line_total = "Enter a valid line total for this currency.";
  if (!Number.isSafeInteger(price)) {
    errors.unit_price = quantity > 0 && Number.isSafeInteger(total) && !item.unit_price.trim()
      ? "The unit price cannot be derived exactly. Check the quantity and line total."
      : "Enter a valid unit price for this currency.";
  } else if (quantity > 0 && Number.isSafeInteger(total) && BigInt(price) * BigInt(quantity) !== BigInt(total) * 1_000n) {
    errors.unit_price = "Quantity × unit price must equal the line total.";
  }
  return errors;
}
