from datetime import date
from decimal import Decimal
import re

from app.services.document_ocr import RecognizedLine


AMOUNT = r"(?:[A-Z]{3}\s*|[$\u20ac\u00a3]\s*)?(-?\d{1,10}(?:,\d{3})*(?:\.\d{2})?)"
RECEIPT_FIELDS = {
    "subtotal": "subtotal",
    "tax": "tax",
    "discount": "discount",
    "tip": "tip",
    "total": "total",
}
CURRENCIES = {"USD", "EUR", "GBP", "CAD", "INR", "JPY"}


def extract_document(kind: str, lines: list[RecognizedLine]) -> dict:
    fields = {}
    confidence = {}
    warnings = set()
    items = []

    def assign(key, value, confidence_value):
        if key in fields and fields[key] != value:
            warnings.add(f"ambiguous_{key}")
            return
        fields[key] = value
        confidence[key] = confidence_value

    for index, line in enumerate(lines):
        text = line.text.strip()
        lower = text.casefold()
        for match in re.finditer(r"\b\d{4}-\d{2}-\d{2}\b", text):
            try:
                assign("date", date.fromisoformat(match.group()).isoformat(), line.confidence)
            except ValueError:
                warnings.add("invalid_date")
        if re.search(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b", text):
            warnings.add("ambiguous_date")
        for token in re.findall(r"\b[A-Z]{3}\b", text):
            if token in CURRENCIES:
                assign("currency", token, line.confidence)
        if kind == "payment":
            amount = re.fullmatch(rf"(?i:amount(?: paid)?|total)\s*:?\s*{AMOUNT}", text)
            reference = re.fullmatch(r"(?i:(?:transaction )?(?:reference|ref|confirmation))\s*[:#]\s*([\w-]{3,80})", text)
            if amount:
                assign("amount", amount[1].replace(",", ""), line.confidence)
            if reference:
                assign("reference", reference[1], line.confidence)
            if re.search(r"\bzelle\b", lower):
                assign("provider", "Zelle", line.confidence)
            continue
        for label, key in RECEIPT_FIELDS.items():
            match = re.fullmatch(rf"(?i:{label})\s*:?\s*{AMOUNT}", text)
            if match:
                assign(key, match[1].replace(",", "").lstrip("-") if key == "discount"
                       else match[1].replace(",", ""), line.confidence)
                break
        else:
            item = re.fullmatch(rf"(\d+(?:\.\d{{1,3}})?)\s*[xX]\s+(.+?)\s+@\s*{AMOUNT}\s+{AMOUNT}", text)
            if item is None:
                item = re.fullmatch(
                    r"(\d+(?:\.\d{1,3})?)\s+([A-Za-z][\w .&'-]{0,100}?)\s+"
                    r"(\d{1,10}\.\d{2})\s+(\d{1,10}\.\d{2})", text,
                )
            if item:
                items.append({
                    "quantity": item[1], "name": item[2][:120],
                    "unit_price": item[3].replace(",", ""), "line_total": item[4].replace(",", ""),
                    "confidence": line.confidence,
                })
            elif index == 0 and text and not re.search(r"\d", text):
                assign("merchant", text[:120], line.confidence)
            else:
                simple = re.fullmatch(rf"([A-Za-z][\w .&'-]{{1,100}}?)\s+(\d{{1,10}}\.\d{{2}})", text)
                if simple:
                    items.append({
                        "name": simple[1], "line_total": simple[2],
                        "quantity": "", "unit_price": "", "confidence": line.confidence,
                    })
                    warnings.add("incomplete_item_details")
    required = ("merchant", "total", "currency") if kind == "receipt" else ("amount", "currency")
    warnings.update(f"missing_{key}" for key in required if key not in fields)
    if kind == "receipt":
        if not items:
            warnings.add("missing_items")
        elif "subtotal" in fields and sum(Decimal(item["line_total"]) for item in items) != Decimal(fields["subtotal"]):
            warnings.add("item_subtotal_discrepancy")
        if all(key in fields for key in RECEIPT_FIELDS.values()):
            subtotal, tax, discount, tip, total = (Decimal(fields[key]) for key in RECEIPT_FIELDS.values())
            if subtotal + tax - discount + tip != total:
                warnings.add("receipt_total_discrepancy")
    if any(value < 70 for value in confidence.values()) or any(item["confidence"] < 70 for item in items):
        warnings.add("low_confidence")
    return {"fields": fields, "confidence": confidence, "warnings": sorted(warnings), "items": items}
