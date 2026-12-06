"""Run real OCR against a separate labeled corpus and report aggregate results."""

import argparse
import json
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

from app.services.document_extraction import extract_document
from app.services.document_image import InvalidDocumentImage, normalize_image
from app.services.document_ocr import OCRFailure, TesseractOCR


MONEY_FIELDS = {"quantity", "unit_price", "line_total", "subtotal", "tax", "discount", "tip", "total"}
ITEM_FIELDS = ("name", "quantity", "unit_price", "line_total")


def normalized(field, value):
    if value is None:
        return ""
    text = " ".join(str(value).casefold().split())
    if field in MONEY_FIELDS and text:
        try:
            return Decimal(text).normalize()
        except InvalidOperation:
            pass
    return text


def item_counts(items):
    return Counter(tuple(normalized(key, item.get(key)) for key in ITEM_FIELDS) for item in items)


def item_field_counts(items, field):
    return Counter(
        (normalized("name", item.get("name")), normalized(field, item[field]))
        for item in items if item.get(field) not in (None, "")
    )


def evaluate(manifest: Path, executable: str) -> dict:
    records = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(records, list) or not records:
        raise ValueError("Manifest must contain a nonempty array of labeled images")
    root = manifest.resolve().parent
    provider = TesseractOCR(executable=executable)
    totals = Counter()
    field_scores = {}
    item_field_scores = {field: Counter(expected=0, correct=0) for field in ITEM_FIELDS}
    for record in records:
        path = (root / record["image"]).resolve()
        if not path.is_relative_to(root):
            raise ValueError("Corpus images must be inside the manifest directory")
        expected_fields = record["fields"]
        expected_items = item_counts(record["items"])
        totals["documents"] += 1
        try:
            with path.open("rb") as source:
                content = source.read(4_000_001)
            image = normalize_image(content, max_bytes=4_000_000, max_pixels=8_000_000, max_dimension=4000)
            actual = extract_document("receipt", provider.recognize(image))
        except (OSError, InvalidDocumentImage, OCRFailure):
            totals["ocr_or_image_failures"] += 1
            actual = {"fields": {}, "items": []}
        for field, value in expected_fields.items():
            score = field_scores.setdefault(field, Counter(expected=0, correct=0))
            score["expected"] += 1
            score["correct"] += int(normalized(field, actual["fields"].get(field)) == normalized(field, value))
        actual_items = item_counts(actual["items"])
        totals["items_expected"] += expected_items.total()
        totals["items_extracted"] += actual_items.total()
        totals["items_exact_match"] += (expected_items & actual_items).total()
        for field, score in item_field_scores.items():
            expected_values = item_field_counts(record["items"], field)
            actual_values = item_field_counts(actual["items"], field)
            score["expected"] += expected_values.total()
            score["correct"] += (expected_values & actual_values).total()
    return {"counts": dict(totals), "fields": field_scores, "item_fields": item_field_scores}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="JSON array of image, fields and items records")
    parser.add_argument("--tesseract", default="tesseract", help="Tesseract executable")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.manifest, args.tesseract), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
