import json
import os
import re
import subprocess
from contextlib import closing
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import BytesIO
from uuid import uuid4

import pytest
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from sqlalchemy import select

from app.financial_event_worker import publish
from app.api.dependencies import get_current_user
from app.main import app
from app.models.financial_document import FinancialDocument
from app.models.financial_event import FinancialOutbox
from app.models.payment import Payment
from app.models.user import User
from app.services.document_extraction import extract_document
from app.services.document_image import InvalidDocumentImage, normalize_image
from app.services.document_ocr import OCRFailure, RecognizedLine, RecognizedWord, TesseractOCR
from app.services.document_service import expire_documents, process_next
from app.services.financial_delivery_service import consume_event
from app.services.financial_event_service import FinancialEvent
from app.services.financial_reconciliation_service import inspect_ledger
from app.services.ledger_service import calculate_group_balances
from app.services.receipt_allocation import ReceiptReview, allocate_receipt
from tests.test_financial_audit import historical_group
from tests.test_payment_request_reconciliation import report
from tests.test_payment_requests import request as create_request
from tests.test_payment_service import payment_setup


def synthetic_image(lines):
    image = Image.new("RGB", (800, max(420, 80 + 49 * len(lines))), "white")
    drawing = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=35)
    for index, line in enumerate(lines):
        drawing.text((40, 30 + 49 * index), line, fill="black", font=font)
    data = BytesIO()
    image.save(data, format="PNG")
    return data.getvalue()


class FixtureOCR:
    def __init__(self, lines):
        self.lines = lines

    def recognize(self, image):
        assert image.startswith(b"\x89PNG")
        if os.getenv("TEST_DOCUMENT_OCR_DIRECT") == "1":
            return TesseractOCR().recognize(image)

        container = os.getenv("TEST_DOCUMENT_OCR_CONTAINER")
        if container:
            result = subprocess.run(
                ["docker", "exec", "-i", container, "python", "-c",
                 "import sys,json; from dataclasses import asdict; "
                 "from app.services.document_ocr import TesseractOCR; "
                 "print(json.dumps([asdict(x) for x in TesseractOCR().recognize(sys.stdin.buffer.read())]))"],
                input=image, capture_output=True, check=True, timeout=30,
            )
            return [RecognizedLine(line["text"], line["confidence"],
                                   tuple(RecognizedWord(**word) for word in line.get("words", [])))
                    for line in json.loads(result.stdout)]
        return [RecognizedLine(line, 98) for line in self.lines]


@pytest.fixture
def as_user(db_session):
    def active(user_id):
        app.dependency_overrides[get_current_user] = lambda: db_session.get(User, user_id)
    try:
        yield active
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_image_limits_and_ambiguous_fields():
    with pytest.raises(InvalidDocumentImage):
        normalize_image(b"broken", max_pixels=100, max_dimension=100, max_bytes=10000)
    with pytest.raises(InvalidDocumentImage):
        normalize_image(synthetic_image(["TEST"]), max_pixels=100, max_dimension=100,
                        max_bytes=100000)
    result = extract_document("payment", [
        RecognizedLine("AMOUNT: USD 15.00", 97), RecognizedLine("AMOUNT: USD 16.00", 55),
        RecognizedLine("01/02/2026", 96),
    ])
    assert {"ambiguous_amount", "ambiguous_date"}.issubset(result["warnings"])


def test_quantity_price_columns_extract_only_explicit_values():
    result = extract_document("receipt", [
        RecognizedLine("SYNTHETIC MARKET", 99),
        RecognizedLine("2 Bread 3.00 6.00", 89),
        RecognizedLine("Tea 2.00", 90),
        RecognizedLine("TOTAL USD 8.00", 98),
    ])
    assert result["items"][0] == {
        "name": "Bread", "quantity": "2", "unit_price": "3.00",
        "line_total": "6.00", "confidence": 89,
    }
    assert result["items"][1]["quantity"] == ""
    assert "tax" not in result["fields"]


def test_maple_market_receipt_ocr():
    lines = [
        "MAPLE MARKET", "ITEM QTY AMOUNT", "Milk 2 8.00", "Bread 2 6.00",
        "Eggs    1    6.00", "Rice 1 20.00", "Vegetables 1 16.00", "Chicken 2 24.00",
        "Fruit 1 12.00", "Juice 2 8.00", "SUBTOTAL 100.00",
        # Use a delimited label to help OCR separate the short tax row from adjacent totals.
        "SALES TAX: 0.00", "TOTAL USD 100.00",
    ]
    recognized = FixtureOCR(lines).recognize(synthetic_image(lines))
    result = extract_document("receipt", recognized)
    diagnostic = "Recognized synthetic lines (confidence and text):\n" + "\n".join(
        f"  {line.confidence}: {line.text!r}" for line in recognized
    ) + f"\nExtraction warnings: {result['warnings']}"
    assert [(item["name"].casefold(), item["quantity"], item["unit_price"], item["line_total"])
            for item in result["items"]] == [
        ("milk", "2", "4.00", "8.00"), ("bread", "2", "3.00", "6.00"),
        ("eggs", "1", "6.00", "6.00"), ("rice", "1", "20.00", "20.00"),
        ("vegetables", "1", "16.00", "16.00"), ("chicken", "2", "12.00", "24.00"),
        ("fruit", "1", "12.00", "12.00"), ("juice", "2", "4.00", "8.00"),
    ], diagnostic
    assert result["fields"] == {
        "merchant": "MAPLE MARKET", "subtotal": "100.00", "tax": "0.00",
        "currency": "USD", "total": "100.00",
    }, diagnostic
    assert "incomplete_item_details" not in result["warnings"], diagnostic


def receipt_from_lines(*lines):
    return extract_document("receipt", [RecognizedLine(line, 96) for line in ("MARKET", *lines)])


def test_spatial_receipt_rejoins_aligned_amounts_only():
    def cell(text, left, top):
        return RecognizedLine(text, 91, (RecognizedWord(text, 91, left, top, 65, 20),))

    result = extract_document("receipt", [
        cell("Corner Kitchen", 10, 5), cell("Noodle bowl", 10, 50), cell("9.50", 350, 51),
        cell("Total", 10, 90), cell("USD 9.50", 350, 91), cell("777.00", 350, 130),
    ])
    assert result["fields"]["total"] == "9.50"
    assert [(row["name"], row["line_total"]) for row in result["items"]] == [("Noodle bowl", "9.50")]


@pytest.mark.parametrize(("lines", "currency", "total", "expected_items", "blur"), [
    (["UTILITY BILL", "NORTH RIVER ENERGY", "Account: TEST 001", "DUE DATE 2026-12-28",
      "AMOUNT PAYABLE USD 71.25"], "USD", "71.25", [], 0.4),
    (["HOTEL INVOICE", "BIRCH HOUSE", "Folio: ROOM 17", "Room service 12.25",
      "Room charge 110.00", "INVOICE TOTAL    EUR 122.25"], "EUR", "122.25", ["room service", "room charge"], 0),
    (["WILLOW BISTRO", "Soup 8.00", "Cake 6.00", "SUBTOTAL 14.00", "GRATUITY 2.00",
      "GRAND TOTAL CAD 16.00"], "CAD", "16.00", ["soup", "cake"], 0.55),
])
def test_document_layout_samples(lines, currency, total, expected_items, blur):
    # Synthetic document with separated label and amount columns.
    image = Image.new("L", (1600, 120 + len(lines) * 100), 255)
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=60)

    for index, line in enumerate(lines):
        label, _, amount = line.rpartition(" ")
        y = 40 + index * 100

        if re.fullmatch(r"\d+\.\d{2}", amount):
            draw.text((60, y), label, font=font, fill=0)

            amount_x = max(
                850 + index % 2 * 50,
                120 + int(draw.textlength(label, font=font))
            )

            draw.text(
                (amount_x, y),
                amount,
                font=font,
                fill=0
            )
        else:
            draw.text((60, y), line, font=font, fill=0)

    data = BytesIO()
    image.filter(ImageFilter.GaussianBlur(blur)).save(
        data, format="PNG"
    )

    recognized = FixtureOCR(lines).recognize(data.getvalue())
    result = extract_document("receipt", recognized)

    assert (
        result["fields"].get("currency"),
        result["fields"].get("total")
    ) == (currency, total), [
        line.text for line in recognized
    ]

    assert [
        row["name"].casefold()
        for row in result["items"]
    ] == expected_items, recognized
def test_non_itemized_document_creates_one_expense_without_synthetic_items(client, db_session, historical_group, as_user):
    data = historical_group
    as_user(data["alice_id"])
    base = f"/groups/{data['group_id']}/documents"
    upload = client.post(base + "/receipt", content=synthetic_image(["UTILITY BILL", "AMOUNT DUE USD 40.00"]))
    assert upload.status_code == 201
    doc = base + "/" + upload.json()["id"]
    assert client.post(doc + "/manual-review").status_code == 200
    draft = {"merchant": None, "description": "Utility bill", "currency": "USD", "total": "40.00",
             "subtotal": None, "tax": None, "tip": None, "discount": None, "items": [],
             "split_mode": "Items", "shares": []}
    assert client.post(doc + "/receipt-preview", json=draft).status_code == 422
    draft["shares"] = [{"user_id": data["alice_id"], "value": "65"}, {"user_id": data["bob_id"], "value": "35"}]
    for mode, expected in [("Equal", ["20.00", "20.00"]), ("Percent", ["26.00", "14.00"]),
                           ("Exact", ["26.00", "14.00"])]:
        draft["split_mode"] = mode
        if mode == "Exact":
            for share, amount in zip(draft["shares"], expected, strict=True):
                share["value"] = amount
        response = client.post(doc + "/receipt-preview", json=draft)
        assert response.status_code == 200
        assert {key: Decimal(value) for key, value in response.json()["shares"].items()} == dict(zip(
            (str(data["alice_id"]), str(data["bob_id"])), map(Decimal, expected), strict=True,
        ))
    inconsistent = {**draft, "subtotal": "38.00"}
    assert client.post(doc + "/receipt-preview", json=inconsistent).status_code == 422
    expenses_before = {item["id"] for item in client.get(f"/groups/{data['group_id']}/expenses").json()}
    assert client.post(doc + "/apply-receipt", json=inconsistent).status_code == 422
    assert client.get(doc).json()["status"] == "review"
    assert {item["id"] for item in client.get(f"/groups/{data['group_id']}/expenses").json()} == expenses_before
    result = client.post(doc + "/apply-receipt", json=draft)
    assert result.status_code == 200
    assert client.post(doc + "/apply-receipt", json=draft).json() == result.json()
    saved = client.get(doc).json()
    assert saved["reviewed"]["items"] == []
    assert saved["reviewed"]["subtotal"] is None


def test_starbucks_receipt_ocr_excludes_card_tender():
    lines = [
        "STARBUCKS", "09/27/26", "Grande Iced Coffee 4.95", "Blueberry Muffin 4.25",
        "Subtotal 9.20", "Tax 7.75% 0.71", "Total 9.91",
        "Visa 9.91", "Card #: **** **** **** 0000", "Auth #: 000000",
    ]
    recognized = FixtureOCR(lines).recognize(synthetic_image(lines))
    result = extract_document("receipt", recognized)
    diagnostic = f"Recognized synthetic lines: {recognized!r}; warnings: {result['warnings']}"
    assert result["fields"] == {
        "merchant": "STARBUCKS", "date": "2026-09-27", "subtotal": "9.20", "tax": "0.71", "total": "9.91",
    }, diagnostic
    assert [(item["name"].casefold(), item["quantity"], item["unit_price"], item["line_total"])
            for item in result["items"]] == [
        ("grande iced coffee", "", "", "4.95"), ("blueberry muffin", "", "", "4.25"),
    ], diagnostic
    assert "incomplete_item_details" in result["warnings"]
    assert "item_subtotal_discrepancy" not in result["warnings"]


def test_receipt_headers_dates_and_payment_labels_use_context():
    lines = [
        "", "CUSTOMER COPY", "MIXED SHOP", "27/09/26", "Visa Gift Card 4.00", "Tender Chicken 6.00",
        "Authentic Bread 10.00", "TOTAL USD 20.00", "Mastercard 20.00", "American Express 20.00",
        "Discover 20.00", "Debit 20.00", "Credit 20.00", "Cash 20.00", "Tender 20.00",
        "Change due 0.00", "Authorization code: DEMO", "Card number: XXXX 0000",
    ]
    result = extract_document("receipt", [RecognizedLine(line, 96) for line in lines])
    assert result["fields"]["merchant"] == "MIXED SHOP"
    assert result["fields"]["date"] == "2026-09-27"
    assert [item["name"] for item in result["items"]] == ["Visa Gift Card", "Tender Chicken", "Authentic Bread"]
    ambiguous = extract_document("receipt", [RecognizedLine(line, 96) for line in [
        "SALES RECEIPT", "01/02/26", "Coffee 4.00", "TOTAL EUR 4.00",
    ]])
    assert "date" not in ambiguous["fields"] and "merchant" not in ambiguous["fields"]
    assert {"ambiguous_date", "missing_merchant"} <= set(ambiguous["warnings"])
    assert receipt_from_lines("12/31/99")["fields"]["date"] == "2099-12-31"


def test_receipt_layouts_preserve_numeric_product_names():
    for header, line, name, quantity, price in [
        ("Item Quantity Unit Price Amount", "Model 2 2 4.00 8.00", "Model 2", "2", "4.00"),
        ("Qty Item Unit Price Total", "2 iPhone 15 4.00 8.00", "iPhone 15", "2", "4.00"),
        ("Item Amount", "Model 2 8.00", "Model 2", "", ""),
        ("Item Qty Amount", "Vitamin B12 2 8.00", "Vitamin B12", "2", "4.00"),
        ("Item Qty Amount", "Model 2 2 8.00", "Model 2", "2", "4.00"),
        ("", "2 \u00d7 Vitamin B12 @ 4.00 8.00", "Vitamin B12", "2", "4.00"),
        ("", "iPhone 15 8.00", "iPhone 15", "", ""),
        ("", "Vitamin B12 8.00", "Vitamin B12", "", ""),
    ]:
        result = receipt_from_lines(header, line, "TOTAL USD 8.00")
        assert result["items"] == [{
            "name": name, "quantity": quantity, "unit_price": price, "line_total": "8.00", "confidence": 96,
            **({"inferred_unit_price": True} if header == "Item Qty Amount" else {}),
        }], (header, line)


def test_receipt_six_currencies_and_regional_amounts():
    for text, currency, amount in [
        ("USD 1,250.50", "USD", "1250.50"), ("EUR 1.250,50", "EUR", "1250.50"),
        ("\u20ac100,50", "EUR", "100.50"), ("\u00a3100.50", "GBP", "100.50"),
        ("C$100.50", "CAD", "100.50"), ("CAD 100.50", "CAD", "100.50"),
        ("JPY 1,500", "JPY", "1500"), ("\u00a51,500", None, None),
        ("JPY \u00a51,500", "JPY", "1500"), ("\u00a51,500 JPY", "JPY", "1500"),
        ("\u20b91,250.50", "INR", "1250.50"), ("INR 1,25,000.50", "INR", "125000.50"),
    ]:
        fields = receipt_from_lines("TOTAL " + text)["fields"]
        assert fields.get("currency") == currency, text
        assert fields.get("total") == amount, text
    jpy = receipt_from_lines("ITEM QTY AMOUNT", "Tea 2 1500", "TOTAL JPY 1500")
    assert jpy["items"][0]["unit_price"] == "750"
    fractional = receipt_from_lines("TOTAL JPY 1.50")
    assert "total" not in fractional["fields"]
    assert "receipt_currency_precision" in fractional["warnings"]


def test_receipt_ambiguities_require_manual_review():
    dollar = receipt_from_lines("TOTAL $100.50", "01/02/2026")
    assert "currency" not in dollar["fields"] and "date" not in dollar["fields"]
    assert {"ambiguous_currency_symbol", "ambiguous_date"} <= set(dollar["warnings"])
    unknown = receipt_from_lines("ITEM QTY AMOUNT", "Tea 2 3.00", "Coffee 3 10.00", "TOTAL $13.00")
    assert "currency" not in unknown["fields"]
    assert [item["unit_price"] for item in unknown["items"]] == ["1.50", ""]
    assert receipt_from_lines("CAD", "TOTAL $100.50")["fields"]["currency"] == "CAD"
    conflict = receipt_from_lines("SUBTOTAL USD 2.00", "TOTAL CAD 2.00")
    assert "currency" not in conflict["fields"] and "ambiguous_currency" in conflict["warnings"]
    ambiguous = receipt_from_lines("TOTAL EUR 1,250")
    assert "total" not in ambiguous["fields"] and "ambiguous_amount_format" in ambiguous["warnings"]
    assert receipt_from_lines("02/13/2026")["fields"]["date"] == "2026-02-13"
    assert receipt_from_lines("13/02/2026")["fields"]["date"] == "2026-02-13"
    incomplete = receipt_from_lines(
        "ITEM QTY AMOUNT", "Milk 0 8.00", "Bread 3 10.00", "Tea 4.00", "Coffee 1,000 4.00", "TOTAL USD 26.00",
    )
    assert [(item["quantity"], item["unit_price"]) for item in incomplete["items"]] == [
        ("", ""), ("3", ""), ("", ""), ("", ""),
    ]
    assert {"invalid_item_quantity", "ambiguous_item_quantity", "inexact_item_unit_price",
            "incomplete_item_details"} <= set(incomplete["warnings"])
    assert receipt_from_lines("ITEM QTY AMOUNT", "Tea 2 3", "TOTAL JPY 3")["items"][0]["unit_price"] == ""


def test_receipt_adjustments_avoid_counting_tax_twice_and_preserve_payment_parser():
    assert receipt_from_lines("TAX 0.00")["fields"]["tax"] == "0.00"
    for tax_label in ("Tax", "Sales tax", "GST (5%)", "VAT 5%"):
        assert receipt_from_lines(tax_label + " USD 5.00")["fields"]["tax"] == "5.00"
    result = receipt_from_lines(
        "SUB TOTAL USD 100.00", "GST 4.00", "VAT 3.00", "TOTAL TAX 7.00",
        "DISCOUNT -2.00", "GRATUITY 5.00", "GRAND TOTAL USD 110.00",
    )
    assert {key: result["fields"][key] for key in ("subtotal", "tax", "discount", "tip", "total")} == {
        "subtotal": "100.00", "tax": "7.00", "discount": "2.00", "tip": "5.00", "total": "110.00",
    }
    assert "receipt_total_discrepancy" not in result["warnings"]
    assert "ambiguous_tax" in receipt_from_lines("VAT 5.00", "GST 3.00")["warnings"]
    assert "ambiguous_tax" in receipt_from_lines("TOTAL TAX 2.00", "VAT 5.00")["warnings"]
    payment = extract_document("payment", [
        RecognizedLine(line, 96) for line in ("Zelle", "AMOUNT PAID USD 12.50", "2026-02-13", "Ref: TEST-15")
    ])
    assert payment["fields"] == {
        "provider": "Zelle", "currency": "USD", "amount": "12.50", "date": "2026-02-13", "reference": "TEST-15",
    }


def test_upload_history_paginates_private_active_documents(client, historical_group, as_user):
    group = historical_group
    base = f"/groups/{group['group_id']}/documents"
    as_user(group["alice_id"])
    ids = []
    for label in ("SYNTHETIC ONE", "SYNTHETIC TWO"):
        response = client.post(base + "/receipt", content=synthetic_image([label]))
        assert response.status_code == 201
        ids.append(response.json()["id"])
    first = client.get(base, params={"limit": 1})
    assert first.status_code == 200
    assert first.headers["cache-control"] == "no-store"
    first_page = first.json()
    second = client.get(base, params={"limit": 1, "after_id": first_page["next_cursor"]}).json()
    assert [first_page["items"][0]["id"], second["items"][0]["id"]] == sorted(ids)
    assert "extraction" not in first_page["items"][0]
    assert second["next_cursor"] is None
    manual = client.post(f"{base}/{ids[0]}/manual-review")
    assert manual.status_code == 200
    assert manual.json()["status"] == "review"
    assert manual.json()["extraction"] is None
    as_user(group["bob_id"])
    assert client.get(base).json() == {"items": [], "next_cursor": None}
    assert client.post(f"{base}/{ids[0]}/manual-review").status_code == 404


def test_receipt_upload_ocr_review_and_atomic_expense(client, db_session, historical_group, as_user):
    data = historical_group
    group_id = data["group_id"]
    as_user(data["alice_id"])
    base = f"/groups/{group_id}/documents"
    lines = ["SYNTHETIC MARKET", "2026-12-02", "10 x BREAD @ 1.00 10.00",
             "SUBTOTAL USD 10.00", "TAX USD 0.01", "TOTAL USD 10.01"]
    image = synthetic_image(lines)
    assert client.post(f"{base}/receipt", content=b"bad").status_code == 422
    uploaded = client.post(f"{base}/receipt", content=image)
    assert uploaded.status_code == 201
    doc = f"{base}/{uploaded.json()['id']}"
    assert uploaded.json()["status"] == "queued"
    assert client.post(f"{base}/receipt", content=image).status_code == 409
    as_user(data["bob_id"])
    assert client.get(doc).status_code == 404
    as_user(data["alice_id"])
    assert process_next(db_session, FixtureOCR(lines))
    db_session.commit()
    state = client.get(doc).json()
    assert state["status"] == "review"
    assert state["extraction"]["fields"]["total"] == "10.01"
    review = {
        "merchant": "Corrected Market", "date": "2026-12-02", "currency": "USD",
        "subtotal": "10.00", "tax": "0.01", "discount": "0", "tip": "0", "total": "10.01",
        "items": [{
            "name": "Bread", "quantity": "10", "unit_price": "1.00", "line_total": "10.00",
            "assignments": [{"user_id": data["alice_id"], "quantity": "3"},
                            {"user_id": data["bob_id"], "quantity": "7"}],
        }],
    }
    preview = client.post(doc + "/receipt-preview", json=review)
    assert preview.status_code == 200
    assert list(preview.json()["shares"].values()) == ["3", "7.01"]
    mixed = {**review, "items": [
        {"name": "Shared bread", "quantity": "1", "unit_price": "5.00", "line_total": "5.00",
         "allocation_method": "exact", "assignments": [
             {"user_id": data["alice_id"], "value": "3.00"}, {"user_id": data["bob_id"], "value": "2.00"},
         ]},
        {"name": "Personal bread", "quantity": "1", "unit_price": "5.00", "line_total": "5.00",
         "allocation_method": "equal", "assignments": [{"user_id": data["bob_id"]}]},
    ]}
    assert client.post(doc + "/receipt-preview", json=mixed).json() == preview.json()
    mixed["items"][1]["assignments"][0]["user_id"] = data["outsider_id"]
    assert client.post(doc + "/apply-receipt", json=mixed).status_code == 422
    assert client.get(doc).json()["status"] == "review"
    mixed["items"][1]["assignments"][0]["user_id"] = data["bob_id"]
    applied = client.post(doc + "/apply-receipt", json=mixed)
    assert applied.status_code == 200
    assert client.delete(doc).status_code == 409
    detail = client.get(doc).json()
    assert detail["reviewed"]["items"] == mixed["items"]
    assert {
                user_id: Decimal(amount)
                for user_id, amount in detail["saved_shares"].items()
    } == {
                user_id: Decimal(amount)
                for user_id, amount in applied.json()["shares"].items()
    }

    expense_list = client.get(f"/groups/{group_id}/expenses").json()
    receipt_expense = next(item for item in expense_list if item["id"] == applied.json()["expense_id"])
    assert receipt_expense["receipt_document_id"] == detail["id"]
    assert client.post(doc + "/apply-receipt", json=mixed).json() == applied.json()
    assert client.post(doc + "/apply-receipt", json={**mixed, "merchant": "Changed"}).status_code == 409
    expenses_after_retry = client.get(f"/groups/{group_id}/expenses").json()
    assert {item["id"] for item in expenses_after_retry} == {item["id"] for item in expense_list}
    balances, issues = inspect_ledger(db_session, group_id)
    assert issues == {}
    assert Decimal(balances[str(data["alice_id"])]) == Decimal("57.01")


def deliver_evidence_events(db, group_id):
    bootstrap = os.getenv("TEST_KAFKA_BOOTSTRAP_SERVERS")
    if not bootstrap:
        return
    from kafka import KafkaConsumer, KafkaProducer
    from kafka.admin import KafkaAdminClient, NewTopic

    suffix = uuid4().hex
    topic = "ledgersplit.test.documents." + suffix
    envelopes = list(db.scalars(select(FinancialOutbox.envelope).where(
        FinancialOutbox.group_id == group_id,
    ).order_by(FinancialOutbox.sequence)))
    with closing(KafkaAdminClient(bootstrap_servers=bootstrap)) as admin:
        admin.create_topics([NewTopic(topic, 1, 1, topic_configs={"retention.ms": "3600000"})])
    with closing(KafkaProducer(bootstrap_servers=bootstrap, acks="all")) as producer:
        for envelope in [*envelopes, envelopes[-1]]:
            publish(producer, topic, str(group_id).encode(), envelope)
    with closing(KafkaConsumer(
        topic, bootstrap_servers=bootstrap, auto_offset_reset="earliest",
        enable_auto_commit=False, consumer_timeout_ms=10000,
    )) as consumer:
        results = []
        for record in consumer:
            event = FinancialEvent.model_validate_json(record.value)
            results.append(consume_event(db, suffix, event))
            db.flush()
            if len(results) == len(envelopes) + 1:
                break
        assert results == [True] * len(envelopes) + [False]


def test_payment_evidence_cannot_confirm_and_duplicate_never_posts(client, db_session, historical_group, as_user):
    data = historical_group
    group_id = data["group_id"]
    base = f"/groups/{group_id}"
    pending = create_request(db_session, data)
    payment = report(db_session, data, "10.00")
    initial = calculate_group_balances(db_session, group_id)
    lines = ["ZELLE", "AMOUNT: USD 10.00", "2026-12-02", "REFERENCE: SYNTHETIC123"]
    as_user(data["bob_id"])
    uploaded = client.post(f"{base}/documents/payment?payment_id={payment.id}&request_id={pending.id}",
                           content=synthetic_image(lines))
    assert uploaded.status_code == 201
    assert client.post(f"{base}/documents/payment?payment_id={payment.id}&request_id={pending.id}",
                       content=synthetic_image(lines)).status_code == 409
    assert process_next(db_session, FixtureOCR(lines))
    db_session.commit()
    doc = f"{base}/documents/{uploaded.json()['id']}"
    assert client.delete(doc).status_code == 409
    assert client.get(doc).json()["extraction"]["fields"]["amount"] == "10.00"
    review = {"amount": "10", "currency": "USD", "reference": "SYNTHETIC123", "provider": "Zelle"}
    assert "currency_mismatch" in client.post(doc + "/review-payment", json={**review, "currency": "EUR"}).json()["warnings"]
    assert "payment_amount_or_status_mismatch" in client.post(
        doc + "/review-payment", json={**review, "amount": "9.99"},
    ).json()["warnings"]
    as_user(data["alice_id"])
    assert client.post(doc + "/review-payment?submit=true", json=review).status_code == 404
    as_user(data["bob_id"])
    assert client.post(doc + "/review-payment?submit=true", json=review).status_code == 200
    assert client.post(doc + "/review-payment?submit=true", json=review).status_code == 200
    assert calculate_group_balances(db_session, group_id) == initial
    assert db_session.get(Payment, payment.id).status == "pending"
    assert client.post(f"{base}/payments/{payment.id}/confirm").status_code == 403
    envelopes = list(db_session.scalars(select(FinancialOutbox.envelope).where(
        FinancialOutbox.group_id == group_id,
    )))
    assert sum(e["event_type"] == "payment.evidence_attached" for e in envelopes) == 1
    assert "SYNTHETIC123" not in json.dumps(envelopes)
    deliver_evidence_events(db_session, group_id)
    as_user(data["alice_id"])
    assert len(client.get(base + "/payment-evidence").json()) == 1
    assert client.post(f"{base}/payments/{payment.id}/confirm").status_code == 200
    assert client.post(f"{base}/payments/{payment.id}/confirm").status_code == 409
    assert calculate_group_balances(db_session, group_id)[data["alice_id"]] == Decimal("40.00")
    assert inspect_ledger(db_session, group_id)[1] == {}


def test_retry_expiry_and_mock_events(client, db_session, historical_group, as_user):
    data = historical_group
    group_id = data["group_id"]
    as_user(data["alice_id"])
    base = f"/groups/{group_id}"
    document_id = client.post(base + "/documents/receipt", content=synthetic_image(["RETRY"])).json()["id"]
    from uuid import UUID
    class FailedOCR:
        def recognize(self, image):
            raise OCRFailure
    item = db_session.get(FinancialDocument, UUID(document_id))
    for _ in range(3):
        item.available_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db_session.flush()
        assert process_next(db_session, FailedOCR())
    db_session.commit()
    assert item.status == "failed"
    doc = base + "/documents/" + document_id
    assert client.post(doc + "/retry").status_code == 200
    item.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db_session.flush()
    expire_documents(db_session)
    db_session.commit()
    assert client.get(doc).status_code == 410
    assert item.image is None
    initial = calculate_group_balances(db_session, group_id)
    events = base + "/mock-bank/events"
    transfer = str(uuid4())
    event = {"event_id": str(uuid4()), "transfer_id": transfer, "sequence": 2, "status": "failed"}
    assert client.post(events, json=event).json()["duplicate"] is False
    assert client.post(events, json=event).json()["duplicate"] is True
    assert client.post(events, json={**event, "status": "succeeded"}).status_code == 409
    assert client.post(events, json={**event, "event_id": str(uuid4()), "sequence": 1, "status": "pending"}).status_code == 200
    assert client.get(base + "/mock-bank/transfers/" + transfer).json()["status"] == "failed"
    delayed = {**event, "event_id": str(uuid4()), "sequence": 3, "status": "succeeded", "delay_seconds": 60}
    assert client.post(events, json=delayed).status_code == 200
    assert client.get(base + "/mock-bank/transfers/" + transfer).json()["status"] == "failed"
    assert calculate_group_balances(db_session, group_id) == initial


def test_quantity_discount_tax_and_tip_rounding():
    review = ReceiptReview.model_validate({
        "merchant": "Fixture", "currency": "USD", "subtotal": "19.99", "tax": "0.71",
        "discount": "1.03", "tip": "2.35", "total": "22.02", "items": [
            {"name": "Shared", "quantity": 10, "unit_price": "1.00", "line_total": "10.00",
             "assignments": [{"user_id": 1, "quantity": 3}, {"user_id": 2, "quantity": 2},
                             {"user_id": 3, "quantity": 5}]},
            {"name": "Single", "quantity": 1, "unit_price": "9.99", "line_total": "9.99",
             "assignments": [{"user_id": 2, "quantity": 1}]},
        ],
    })
    shares = allocate_receipt(review)
    assert shares == {1: Decimal("3.31"), 2: Decimal("13.20"), 3: Decimal("5.51")}
    assert sum(shares.values()) == Decimal("22.02")
    assert allocate_receipt(review.model_copy(update={"items": [
        item.model_copy(update={"assignments": list(reversed(item.assignments))})
        for item in reversed(review.items)
    ]})) == shares
    item = review.items[0].model_copy(update={"assignments": review.items[0].assignments[:-1]})
    with pytest.raises(ValueError, match="Assign the full item quantity"):
        allocate_receipt(review.model_copy(update={"items": [item, review.items[1]]}))
    for mode, shares in (
        ("Equal", [{"user_id": 1}, {"user_id": 2}]),
        ("Percent", [{"user_id": 1, "value": "49.99"}, {"user_id": 2, "value": "50.01"}]),
        ("Exact", [{"user_id": 1, "value": "10.00"}, {"user_id": 2, "value": "12.02"}]),
    ):
        alternate = ReceiptReview.model_validate({
            **review.model_dump(), "split_mode": mode, "shares": shares,
        })
        assert sum(allocate_receipt(alternate).values()) == Decimal("22.02")
    with pytest.raises(ValueError, match="do not reconcile"):
        allocate_receipt(review.model_copy(update={"total": Decimal("22.01")}))

    scenarios = [
        ("equal", "14.99", "1", "14.99", [{}, {}], ["7.50", "7.49"]),
        ("equal", "20.00", "1", "20.00", [{}, {}], ["10", "10"]),
        ("equal", "18.00", "1", "18.00", [{}, {}, {}], ["6", "6", "6"]),
        ("percentage", "30.00", "1", "30.00", [{"value": "70"}, {"value": "30"}], ["21", "9"]),
        ("quantity", "12.00", "6", "2.00", [{"quantity": "2"}, {"quantity": "4"}], ["4", "8"]),
        ("exact", "20.00", "1", "20.00", [{"value": "5"}, {"value": "15"}], ["5", "15"]),
        ("equal", "24.00", "1", "24.00", [{}, {}, {}, {}], ["6", "6", "6", "6"]),
        ("equal", "1.00", "1", "1.00", [{}], ["1"]),
    ]
    mixed_items = []
    mixed_shares = {}
    for method, total, quantity, price, assignments, expected in scenarios:
        line = {
            "name": "Sample purchase", "quantity": quantity, "unit_price": price,
            "line_total": total, "allocation_method": method,
            "assignments": [dict(user_id=index, **entry) for index, entry in enumerate(assignments, 1)],
        }
        payload = {"merchant": "Fixture", "currency": "USD", "subtotal": total, "total": total,
                   "tax": "0", "discount": "0", "tip": "0", "items": [line]}
        expected_shares = {index: Decimal(value) for index, value in enumerate(expected, 1)}
        assert allocate_receipt(ReceiptReview.model_validate(payload)) == expected_shares
        if method in ("percentage", "exact"):
            line["assignments"][0]["value"] = "0"
            with pytest.raises(ValueError, match="must total|must equal"):
                allocate_receipt(ReceiptReview.model_validate(payload))
            line["assignments"][0]["value"] = assignments[0]["value"]
        mixed_items.append(line)
        for user, amount in expected_shares.items():
            mixed_shares[user] = mixed_shares.get(user, Decimal(0)) + amount
    mixed_total = sum(Decimal(item["line_total"]) for item in mixed_items)
    merged = ReceiptReview.model_validate({
        "merchant": "Fixture", "currency": "USD", "subtotal": mixed_total, "total": mixed_total,
        "tax": "0", "discount": "0", "tip": "0", "items": mixed_items,
    })
    assert allocate_receipt(merged) == mixed_shares


def test_ocr_timeout_is_sanitized(monkeypatch):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("synthetic", 1, output=b"untrusted synthetic text")
    monkeypatch.setattr(subprocess, "run", timeout)
    with pytest.raises(OCRFailure, match="^OCR unavailable$"):
        TesseractOCR(timeout=1).recognize(synthetic_image(["SYNTHETIC"]))


def test_zelle_details_are_visible_only_to_request_participants(client, db_session, historical_group, as_user):
    import base64

    data = historical_group
    base = f"/groups/{data['group_id']}"
    item = create_request(db_session, data)
    as_user(data["alice_id"])
    contact = "synthetic@example.com"
    qr = base64.b64encode(synthetic_image(["SYNTHETIC QR FIXTURE"])).decode()
    assert client.put(base + "/zelle-instructions", json={"contact": contact, "qr_base64": qr}).status_code == 200
    path = f"{base}/payment-requests/{item.id}/zelle-instructions"
    as_user(data["outsider_id"])
    assert client.get(path).status_code == 403
    as_user(data["bob_id"])
    result = client.get(path)
    assert result.status_code == 200
    assert result.headers["cache-control"] == "no-store"
    assert result.json()["contact"] == contact
    assert result.json()["qr_base64"]
    assert "outside LedgerSplit" in result.json()["instructions"]


def test_receipt_expense_failure_keeps_document_in_review(client, db_session, historical_group, as_user, monkeypatch):
    from uuid import UUID
    from app.models.expense import Expense
    from app.services import expense_service

    data = historical_group
    group_id = data["group_id"]
    as_user(data["alice_id"])
    base = f"/groups/{group_id}/documents"
    uploaded = client.post(base + "/receipt", content=synthetic_image(["ROLLBACK FIXTURE"]))
    document_id = uploaded.json()["id"]
    document = db_session.get(FinancialDocument, UUID(document_id))
    document.status = "review"
    db_session.commit()
    review = {
        "merchant": "Synthetic rollback", "currency": "USD", "subtotal": "1", "tax": "0",
        "discount": "0", "tip": "0", "total": "1", "items": [{
            "name": "Fixture", "quantity": "1", "unit_price": "1", "line_total": "1",
            "assignments": [{"user_id": data["alice_id"], "quantity": "1"}],
        }],
    }
    def fail_audit(*args, **kwargs):
        raise RuntimeError("synthetic audit failure")
    monkeypatch.setattr(expense_service, "record_financial_mutation", fail_audit)
    result = client.post(f"{base}/{document_id}/apply-receipt", json=review)
    assert result.status_code == 500
    db_session.expire_all()
    assert document.status == "review" and document.expense_id is None
    assert db_session.scalar(select(Expense.id).where(
        Expense.group_id == group_id, Expense.description == "Synthetic rollback",
    )) is None


def test_unassigned_evidence_reports_ambiguous_requests(client, db_session, historical_group, as_user):
    from app.models.group_member import GroupMember
    from app.models.payment_request import PaymentRequest

    data = historical_group
    group_id = data["group_id"]
    first = create_request(db_session, data)
    db_session.add(GroupMember(group_id=group_id, user_id=data["outsider_id"], role="member"))
    db_session.add(PaymentRequest(
        group_id=group_id, requester_id=data["outsider_id"], debtor_id=data["bob_id"],
        amount=first.amount,
    ))
    db_session.commit()
    as_user(data["bob_id"])
    base = f"/groups/{group_id}/documents"
    uploaded = client.post(base + "/payment", content=synthetic_image(["AMBIGUOUS FIXTURE"]))
    assert uploaded.status_code == 201
    assert process_next(db_session, FixtureOCR(["AMBIGUOUS FIXTURE"]))
    db_session.commit()
    path = f"{base}/{uploaded.json()['id']}/review-payment"
    review = {"amount": str(first.amount), "currency": "USD"}
    response = client.post(path, json=review)
    assert response.json()["warnings"] == ["ambiguous_match"]
    assert len(response.json()["candidate_request_ids"]) == 2
    assert client.post(path + "?submit=true", json=review).status_code == 422


def test_evidence_digest_and_reference_cannot_be_reused_for_new_request(
    client, db_session, historical_group, as_user,
):
    data = historical_group
    group_id = data["group_id"]
    base = f"/groups/{group_id}"
    first = create_request(db_session, data)
    initial = calculate_group_balances(db_session, group_id)
    original = synthetic_image(["SYNTHETIC ORIGINAL", "AMOUNT: USD 10.00"])
    as_user(data["bob_id"])

    def upload(request_id, image):
        return client.post(f"{base}/documents/payment?request_id={request_id}", content=image)

    first_upload = upload(first.id, original)
    assert first_upload.status_code == 201
    assert process_next(db_session, FixtureOCR(["AMOUNT: USD 10.00"]))
    db_session.commit()
    first_path = f"{base}/documents/{first_upload.json()['id']}/review-payment"
    review = {"amount": "10.00", "currency": "USD", "reference": "LOCAL-FIXTURE", "provider": "Zelle"}
    assert client.post(first_path + "?submit=true", json=review).status_code == 200
    as_user(data["alice_id"])
    assert client.post(f"{base}/payment-requests/{first.id}/cancel").status_code == 200
    replacement = create_request(db_session, data)
    as_user(data["bob_id"])
    assert upload(replacement.id, original).status_code == 409
    assert client.post(first_path + "?submit=true", json={**review, "request_id": replacement.id}).status_code == 409
    second = upload(replacement.id, synthetic_image(["SYNTHETIC SECOND IMAGE"]))
    assert second.status_code == 201
    assert process_next(db_session, FixtureOCR(["SYNTHETIC SECOND IMAGE"]))
    db_session.commit()
    second_path = f"{base}/documents/{second.json()['id']}/review-payment"
    duplicate_review = {**review, "reference": "local-fixture"}
    assert "duplicate_reference" in client.post(second_path, json=duplicate_review).json()["warnings"]
    assert client.post(second_path + "?submit=true", json=duplicate_review).status_code == 422
    assert calculate_group_balances(db_session, group_id) == initial


def test_partial_receipt_layout_and_low_confidence():
    incomplete = ["NORTH MARKET", "APPLES 4.50", "02/03/2026", "TOTAL USD 4.50"]
    result = extract_document("receipt", FixtureOCR(incomplete).recognize(synthetic_image(incomplete)))
    assert result["fields"]["total"] == "4.50"
    assert result["items"][0]["quantity"] == ""
    assert "incomplete_item_details" in result["warnings"]
    assert "ambiguous_date" in result["warnings"]
    low = extract_document("receipt", [RecognizedLine("TOTAL USD 4.50", 41)])
    assert "low_confidence" in low["warnings"]
    assert "missing_items" in low["warnings"]

    for unsupported in (
        ["SPRING OPEN HOUSE", "FREE SAMPLES", "SATURDAY ONLY"],
        ["PRODUCT CATALOG", "NOTEBOOK", "PENCIL"],
        ["SHOPPING LIST", "2 APPLES", "1 BREAD"],
        [],
        ["DELIVERY NOTE", "RECEIVED IN GOOD CONDITION"],
    ):
        recognized = FixtureOCR(unsupported).recognize(synthetic_image(unsupported))
        extraction = extract_document("receipt", recognized)
        assert not extraction["items"], recognized
        assert not set(extraction["fields"]) & {"subtotal", "total", "tax", "discount", "tip"}, recognized


@pytest.mark.parametrize("status", ["queued", "review", "failed"])
def test_delete_unused_receipt(
    client, db_session, historical_group, as_user, status
):
    from uuid import UUID

    data = historical_group
    group_id = data["group_id"]
    base = f"/groups/{group_id}/documents"

    as_user(data["alice_id"])
    initial = calculate_group_balances(db_session, group_id)

    image = synthetic_image(["DELETE RECEIPT FIXTURE"])

    uploaded = client.post(base + "/receipt", content=image)
    assert uploaded.status_code == 201

    document_id = uploaded.json()["id"]
    path = f"{base}/{document_id}"

    document = db_session.get(
        FinancialDocument, UUID(document_id)
    )
    document.status = status
    db_session.commit()

    # Another group member cannot delete it.
    as_user(data["bob_id"])
    assert client.delete(path).status_code == 404

    # A non-member cannot delete it.
    as_user(data["outsider_id"])
    assert client.delete(path).status_code == 403

    # The uploader can delete the unused receipt.
    as_user(data["alice_id"])
    assert client.delete(path).status_code == 204

    assert client.get(path).status_code == 404
    assert client.get(path + "/image").status_code == 404
    assert client.delete(path).status_code == 404

    assert db_session.get(
        FinancialDocument, UUID(document_id)
    ) is None

    assert all(
        item["id"] != document_id
        for item in client.get(base).json()["items"]
    )

    # The same image can be uploaded again.
    replacement = client.post(base + "/receipt", content=image)
    assert replacement.status_code == 201
    assert replacement.json()["id"] != document_id

    # Deletion must not change financial balances.
    assert calculate_group_balances(
        db_session, group_id
    ) == initial
