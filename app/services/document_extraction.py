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


CURRENCY_MARK = r"(?:USD|EUR|GBP|CAD|JPY|INR|C\$|US\$|[$\u20ac\u00a3\u00a5\uffe5\u20b9])"
NUMBER = r"-?\d[\d.,]{0,24}"
MONEY_TOKEN = rf"(?:{CURRENCY_MARK}\s*){{0,2}}{NUMBER}(?:\s*{CURRENCY_MARK}){{0,2}}"
MONEY_PATTERN = re.compile(
    rf"(?P<prefix>(?:{CURRENCY_MARK}\s*){{0,2}})(?P<number>{NUMBER})(?P<suffix>(?:\s*{CURRENCY_MARK}){{0,2}})",
    re.IGNORECASE,
)
SYMBOLS = {"US$": "USD", "C$": "CAD", "\u20ac": "EUR", "\u00a3": "GBP", "\u20b9": "INR"}
AMBIGUOUS_SYMBOLS = {"$": {"USD", "CAD"}, "\u00a5": {"JPY"}, "\uffe5": {"JPY"}}
QTY = r"\d{1,10}(?:[.,]\d{1,3})?"
ITEM_PATTERNS = {
    "explicit": re.compile(rf"(?P<qty>{QTY})\s*[x\u00d7]\s+(?P<name>.+?)\s+@\s*(?P<unit>{MONEY_TOKEN})\s+(?P<total>{MONEY_TOKEN})", re.I),
    "leading": re.compile(rf"(?P<qty>{QTY})\s+(?P<name>[^\W\d_].*?)\s+(?P<unit>{MONEY_TOKEN})\s+(?P<total>{MONEY_TOKEN})", re.I),
    "trailing": re.compile(rf"(?P<name>.+?)\s+(?P<qty>{QTY})\s+(?P<unit>{MONEY_TOKEN})\s+(?P<total>{MONEY_TOKEN})", re.I),
    "quantity": re.compile(rf"(?P<name>.+?)\s+(?P<qty>{QTY})\s+(?P<total>{MONEY_TOKEN})", re.I),
    "amount": re.compile(rf"(?P<name>.+?)\s+(?P<total>{MONEY_TOKEN})", re.I),
}
ITEM_HEADER = re.compile(
    r"(?P<leading>qty|quantity)?\s*(?:item(?: description)?|description|product)"
    r"(?:\s+(?P<trailing>qty|quantity))?(?:\s+(?P<unit>unit price|price|rate))?"
    r"\s+(?:line total|total price|amount|total)", re.I,
)
FIELD_LINE = re.compile(
    r"(?P<label>sub\s*total|grand\s+total|invoice\s+total|total\s+due|amount\s+(?:due|payable)|balance\s+due|"
    r"(?:total|combined)\s+tax|tax\s+total|total|sales\s+tax|tax|GST|PST|HST|VAT|discount|tip|gratuity)\b"
    r"(?:\s+\(?\d+(?:[.,]\d+)?\s*%\)?)?\s*:?\s*(?P<value>.+)", re.I,
)
RECEIPT_DATE = re.compile(
    r"^(?:(?:purchase\s+|invoice\s+|transaction\s+|receipt\s+)?date\s*:?\s*)?"
    r"(?P<date>\d{4}(?P<iso_sep>[-/])\d{2}(?P=iso_sep)\d{2}|"
    r"\d{1,2}(?P<sep>[/.-])\d{1,2}(?P=sep)(?:\d{4}|\d{2}))\b",
    re.I,
)
PAYMENT_METHOD = r"(?:visa|master\s*card|american\s+express|amex|discover|debit|credit|cash)(?:\s+(?:debit|credit|card))?"
PAYMENT_AMOUNT = re.compile(rf"{PAYMENT_METHOD}(?:\s*:\s*|\s+){MONEY_TOKEN}", re.I)
TENDER_AMOUNT = re.compile(
    rf"(?:tender(?:ed)?|(?:cash\s+)?change\s+due|cash\s+tendered)(?:\s*:\s*|\s+){MONEY_TOKEN}", re.I,
)
PAYMENT_REFERENCE = re.compile(
    r"(?:card\s*(?:\#|no\.?\b|number\b)\s*:?|"
    r"auth(?:orization)?\s*(?:\#\s*:?|:|\s+(?:no\.?|number|code)\s*:?)|"
    r"(?:transaction\s+)?approval\s+code\b\s*:?)\s*[\w*#-]+(?:\s+[\w*#-]+)*", re.I,
)
PAYMENT_LABEL = re.compile(rf"payment(?:\s+method)?\s*:\s*{PAYMENT_METHOD}(?:\s+{MONEY_TOKEN})?", re.I)
AUTH_NUMBER = re.compile(r"auth(?:orization)?\s+\d{3,}", re.I)
MASKED_CARD = re.compile(r"(?:[*xX•]{2,}[ -]*)+\d{4}")
RECEIPT_TITLE = re.compile(
    r"(?:sales\s+|tax\s+)?(?:receipt|invoice)|(?:utility\s+)?bill|statement|"
    r"(?:customer|merchant)\s+copy|welcome|thank\s+you|"
    r"(?:receipt|order|transaction|terminal|register|invoice|check|table)\s*(?:[#:]\s*|no\.?\s*)?\d+", re.I,
)
MERCHANT_HEADER = re.compile(r"[^\W\d_][\w .&'’/()!-]{1,119}", re.UNICODE)
MERCHANT_LABEL = re.compile(r"(?:merchant|store)\s*:\s*(.+)", re.I)
DOCUMENT_REFERENCE = re.compile(
    r"(?:account|invoice|statement|reservation|folio|booking|order)\s*(?:#|number|no\.?|:)\s*[\w -]+", re.I,
)
TOTAL_LABELS = {"grand total", "invoice total", "total due", "amount due", "amount payable", "balance due", "total"}


def _spatial_rows(lines):
    """Combine split OCR cells only when a single label aligns with right-hand numeric cells."""
    bounds = {
        index: (
            min(word.left for word in line.words),
            max(word.left + word.width for word in line.words),
            min(word.top for word in line.words),
            max(word.top + word.height for word in line.words),
        )
        for index, line in enumerate(lines) if line.words
    }
    matches = {}
    for index, (left, _, top, bottom) in bounds.items():
        if not (MONEY_PATTERN.fullmatch(lines[index].text)
                or all(MONEY_PATTERN.fullmatch(word.text) for word in lines[index].words)):
            continue
        candidates = [
            label for label, (_, right, y1, y2) in bounds.items()
            if right <= left and max(0, min(y2, bottom) - max(y1, top)) * 2 >= min(y2 - y1, bottom - top)
            and y2 > y1 and bottom > top
            and re.search(r"[^\W\d_]", lines[label].text)
            and not MONEY_PATTERN.fullmatch(lines[label].text)
            and not re.search(r"[.,]\d{2}\s*$", lines[label].text)
            and not PAYMENT_REFERENCE.fullmatch(lines[label].text)
        ]
        if len(candidates) == 1:
            matches.setdefault(candidates[0], []).append(index)
    consumed = {index for group in matches.values() for index in group}
    for index, line in enumerate(lines):
        if index in consumed:
            continue
        if index not in matches:
            yield line
            continue
        parts = [line, *(lines[cell] for cell in sorted(matches[index], key=lambda cell: bounds[cell][0]))]
        yield RecognizedLine(" ".join(part.text for part in parts)[:500], min(part.confidence for part in parts))


def _receipt_amount(raw, currency, warnings):
    number = MONEY_PATTERN.fullmatch(raw)["number"]
    if re.fullmatch(r"-?\d+(?:[.,]\d{1,2})?", number):
        normalized = number.replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(?:,\d{3})+\.\d{1,2}", number):
        normalized = number.replace(",", "")
    elif re.fullmatch(r"-?\d{1,3}(?:\.\d{3})+,\d{1,2}", number):
        normalized = number.replace(".", "").replace(",", ".")
    elif currency == "INR" and re.fullmatch(r"-?\d{1,2}(?:,\d{2})+,\d{3}(?:\.\d{1,2})?", number):
        normalized = number.replace(",", "")
    elif re.fullmatch(r"-?\d{1,3}(?:,\d{3})+", number) and (
        currency in {"USD", "CAD", "GBP", "JPY", "INR"} or number.count(",") > 1
    ):
        normalized = number.replace(",", "")
    elif re.fullmatch(r"-?\d{1,3}(?:\.\d{3})+", number) and number.count(".") > 1:
        normalized = number.replace(".", "")
    else:
        warnings.add("ambiguous_amount_format")
        return None
    value = Decimal(normalized)
    if abs(value) >= 10**10:
        warnings.add("invalid_receipt_amount")
        return None
    if currency == "JPY" and value != value.to_integral_value():
        warnings.add("receipt_currency_precision")
        return None
    return value


def _receipt_date(raw, warnings):
    if re.fullmatch(r"\d{4}[-/]\d{2}[-/]\d{2}", raw):
        try:
            return date.fromisoformat(raw.replace("/", "-")).isoformat()
        except ValueError:
            warnings.add("invalid_date")
            return None
    first, second, year_text = re.split(r"[/.-]", raw)
    first, second, year = int(first), int(second), int(year_text)
    if 1 <= first <= 12 and 1 <= second <= 12 and first != second:
        warnings.add("ambiguous_date")
        return None
    # A two-digit receipt year is always in 2000–2099. Historic years need manual correction.
    year = year + 2000 if len(year_text) == 2 else year
    day, month = (first, second) if first > 12 else (second, first)
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        warnings.add("invalid_date")
    return None


def _receipt_item(match, confidence, currency, warnings):
    row = match.groupdict()
    total = _receipt_amount(row["total"], currency, warnings)
    unit = _receipt_amount(row["unit"], currency, warnings) if row.get("unit") else None
    inferred_price = False
    raw_quantity = row.get("qty")
    qty = None
    if raw_quantity and re.search(r",\d{3}$", raw_quantity):
        warnings.add("ambiguous_item_quantity")
    elif raw_quantity:
        qty = Decimal(raw_quantity.replace(",", "."))
    if qty is not None and (qty <= 0 or qty >= 10**7):
        warnings.add("invalid_item_quantity")
        qty = None
    if total is not None and total < 0:
        warnings.add("invalid_receipt_amount")
        total = None
    if unit is not None and unit < 0:
        warnings.add("invalid_receipt_amount")
        unit = None
    if unit is None and not row.get("unit") and qty is not None and total is not None:
        scale = Decimal("1") if currency == "JPY" else Decimal("0.01")
        candidate = (total / qty).quantize(scale)
        if candidate * qty == total and candidate < 10**10:
            unit = candidate
            inferred_price = True
        else:
            warnings.add("inexact_item_unit_price")
    if qty is not None and unit is not None and total is not None and qty * unit != total:
        warnings.add("item_price_discrepancy")
    if any(value is None for value in (qty, unit, total)):
        warnings.add("incomplete_item_details")
    return {
        "name": row["name"][:120], "quantity": str(qty) if qty is not None else "",
        "unit_price": format(unit, "f") if unit is not None else "",
        "line_total": format(total, "f") if total is not None else "", "confidence": confidence,
        **({"quantity_unreadable": True} if raw_quantity and qty is None else {}),
        **({"inferred_unit_price": True} if inferred_price else {}),
    }


def _extract_receipt(lines, fields, confidence, warnings, assign):
    layout = None
    item_rows = []
    field_rows = []
    currency_marks = []
    dates = {}
    header_open = True
    payment_section = False
    for index, line in enumerate(_spatial_rows(lines)):
        text = line.text.strip()
        date_line = RECEIPT_DATE.match(text)
        if date_line:
            if extracted_date := _receipt_date(date_line["date"], warnings):
                dates[extracted_date] = line.confidence
            continue
        if DOCUMENT_REFERENCE.fullmatch(text) or re.match(r"^due\s+date\b", text, re.I):
            continue
        if (PAYMENT_REFERENCE.fullmatch(text) or MASKED_CARD.fullmatch(text)
                or TENDER_AMOUNT.fullmatch(text) or PAYMENT_LABEL.fullmatch(text) or AUTH_NUMBER.fullmatch(text)):
            payment_section = True
            header_open = False
            continue
        if payment_section and (PAYMENT_AMOUNT.fullmatch(text) or re.fullmatch(PAYMENT_METHOD, text, re.I)):
            continue
        declared_currency = re.fullmatch(rf"(?:currency\s*:\s*)?({CURRENCY_MARK})", text, re.I)
        if declared_currency:
            currency_marks.append((declared_currency[1].upper(), line.confidence))
            continue
        header = ITEM_HEADER.fullmatch(text)
        if header:
            header_open = False
            if header["leading"]:
                layout = "leading"
            elif header["trailing"]:
                layout = "trailing" if header["unit"] else "quantity"
            else:
                layout = "amount"
            continue
        field_line = FIELD_LINE.fullmatch(text)
        if field_line and MONEY_PATTERN.fullmatch(field_line["value"]):
            label = field_line["label"].casefold()
            field_rows.append((label, field_line["value"], line.confidence))
            header_open = False
            payment_section |= " ".join(label.split()) in TOTAL_LABELS
            continue
        item = ITEM_PATTERNS["explicit"].fullmatch(text)
        if item is None:
            patterns = (layout or "leading", "amount") if layout != "amount" else ("amount",)
            for pattern in patterns:
                item = ITEM_PATTERNS[pattern].fullmatch(text)
                if item is None or not re.search(r"[^\W\d_]", item["name"]):
                    item = None
                    continue
                # Without a header, preserve legacy decimal-price rows without guessing at integer columns.
                if layout is None and pattern == "leading" and not all(
                    re.search(r"[.,]\d{2}(?:\D*)$", item[key]) for key in ("unit", "total")
                ):
                    item = None
                    continue
                if layout != "amount" and pattern == "amount" and not re.search(r"[.,]|[^\d\s]", item["total"]):
                    item = None
                    continue
                break
        if item is not None and re.search(r"[^\W\d_]", item["name"]):
            item_rows.append((item, line.confidence))
            header_open = False
        elif (header_open and index < 6 and "merchant" not in fields
              and not RECEIPT_TITLE.fullmatch(text) and not re.fullmatch(PAYMENT_METHOD, text, re.I)):
            labeled = MERCHANT_LABEL.fullmatch(text)
            candidate = labeled[1].strip() if labeled else text
            if MERCHANT_HEADER.fullmatch(candidate):
                assign("merchant", candidate, line.confidence)

    if len(dates) > 1:
        warnings.add("ambiguous_date")
    if len(dates) == 1 and "ambiguous_date" not in warnings:
        receipt_date, score = next(iter(dates.items()))
        assign("date", receipt_date, score)

    money_values = [(raw, score) for _, raw, score in field_rows]
    money_values.extend((raw, score) for match, score in item_rows
                        for key in ("unit", "total") if (raw := match.groupdict().get(key)))
    for raw, score in money_values:
        token = MONEY_PATTERN.fullmatch(raw)
        currency_marks.extend((mark.upper(), score) for side in ("prefix", "suffix")
                              for mark in re.findall(CURRENCY_MARK, token[side], re.I))
    currencies = {}
    ambiguous = set()
    for mark, score in currency_marks:
        if mark in AMBIGUOUS_SYMBOLS:
            ambiguous.add(mark)
        else:
            code = SYMBOLS.get(mark, mark)
            currencies[code] = max(score, currencies.get(code, 0))
    if len(currencies) > 1 or (currencies and any(not currencies.keys() <= AMBIGUOUS_SYMBOLS[mark] for mark in ambiguous)):
        warnings.add("ambiguous_currency")
    elif currencies:
        code, score = next(iter(currencies.items()))
        assign("currency", code, score)
    elif ambiguous:
        warnings.add("ambiguous_currency_symbol")

    currency = fields.get("currency")
    tax_rows = []
    for label, raw, score in field_rows:
        label = " ".join(label.split())
        value = _receipt_amount(raw, currency, warnings)
        if value is None:
            continue
        if label == "discount":
            value = abs(value)
        if value < 0:
            warnings.add("invalid_receipt_amount")
            continue
        if label in {"tax", "total tax", "combined tax", "tax total", "sales tax", "gst", "pst", "hst", "vat"}:
            tax_rows.append((label, value, score))
            continue
        key = "total" if label in TOTAL_LABELS else {"sub total": "subtotal", "gratuity": "tip"}.get(label, label)
        if key in fields and Decimal(fields[key]) == value:
            continue
        assign(key, format(value, "f"), score)
    if "ambiguous_total" in warnings:
        fields.pop("total", None)
        confidence.pop("total", None)
    _assign_receipt_tax(tax_rows, assign, warnings)
    return [_receipt_item(match, score, currency, warnings) for match, score in item_rows]


def _assign_receipt_tax(rows, assign, warnings):
    if not rows:
        return
    aggregate = {"total tax", "combined tax", "tax total"}
    totals = [(value, score) for label, value, score in rows if label in aggregate]
    if not totals:
        totals = [(value, score) for label, value, score in rows if label == "tax"]
    if totals:
        if len({value for value, _ in totals}) > 1 or any(value > totals[0][0] for _, value, _ in rows):
            warnings.add("ambiguous_tax")
        else:
            value, score = max(totals, key=lambda entry: entry[1])
            assign("tax", format(value, "f"), score)
    elif len(rows) == 1:
        _, value, score = rows[0]
        assign("tax", format(value, "f"), score)
    else:
        # Without a combined amount, overlapping labels can represent the same tax.
        warnings.add("ambiguous_tax")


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

    if kind == "receipt":
        items = _extract_receipt(lines, fields, confidence, warnings, assign)
    else:
        for line in lines:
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
            amount = re.fullmatch(rf"(?i:amount(?: paid)?|total)\s*:?\s*{AMOUNT}", text)
            reference = re.fullmatch(r"(?i:(?:transaction )?(?:reference|ref|confirmation))\s*[:#]\s*([\w-]{3,80})", text)
            if amount:
                assign("amount", amount[1].replace(",", ""), line.confidence)
            if reference:
                assign("reference", reference[1], line.confidence)
            if re.search(r"\bzelle\b", lower):
                assign("provider", "Zelle", line.confidence)
    required = ("merchant", "total", "currency") if kind == "receipt" else ("amount", "currency")
    warnings.update(f"missing_{key}" for key in required if key not in fields)
    if kind == "receipt":
        if not items:
            warnings.add("missing_items")
        elif ("subtotal" in fields and all(item["line_total"] for item in items)
              and sum(Decimal(item["line_total"]) for item in items) != Decimal(fields["subtotal"])):
            warnings.add("item_subtotal_discrepancy")
        if all(key in fields for key in RECEIPT_FIELDS.values()):
            subtotal, tax, discount, tip, total = (Decimal(fields[key]) for key in RECEIPT_FIELDS.values())
            if subtotal + tax - discount + tip != total:
                warnings.add("receipt_total_discrepancy")
    if any(value < 70 for value in confidence.values()) or any(item["confidence"] < 70 for item in items):
        warnings.add("low_confidence")
    return {"fields": fields, "confidence": confidence, "warnings": sorted(warnings), "items": items}
