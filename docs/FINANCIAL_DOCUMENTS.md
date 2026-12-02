# Financial documents and payment assistance

## Local setup

Start the existing stack with the Kafka overlay. The Docker build installs the free Tesseract CLI and its English model. The OCR worker runs separately with one CPU, a memory limit and an execution timeout. Native Windows development can use the Docker worker, or set DOCUMENT_TESSERACT to an installed Tesseract executable and run the Python worker locally.

```powershell
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml up -d --build --wait
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml exec -T document-worker tesseract --version
```

Use the Receipts and evidence page in the existing workspace navigation. The usual expense and payment routes remain available.

## Data flow

```mermaid
flowchart LR
    A[Browser and authenticated group member] --> B[Bounded PNG or JPEG upload]
    B --> C[Private PostgreSQL document]
    C --> D[Isolated Tesseract worker]
    D --> E[Structured suggestions and confidence]
    E --> F[User corrects and reviews]
    F --> G[Existing expense transaction]
    F --> H[Payment evidence and notification]
    H --> I[Existing recipient confirmation]
    G --> J[Financial audit and outbox]
    H --> J
    I --> J
    J --> K[Kafka delivery and reconciliation]
    A --> L[Isolated mock events]
```

Tesseract was selected for Apache 2.0 licensing, English printed-text support, CLI execution, TSV confidence, a Debian package and documented Windows builds. It avoids embedding an inference runtime in API processes. PaddleOCR provides layout and model options with a separate CPU runtime and model installation. It remains an alternative if future fixture measurements demonstrate a meaningful improvement. No comparative accuracy benchmark was performed. See the [Tesseract manual](https://tesseract-ocr.github.io/tessdoc/Home.html) and [PaddleOCR installation guide](https://www.paddleocr.ai/main/en/quick_start.html).

## Privacy and recovery

The API reads a bounded raw image body, accepts decoded single-frame PNG or JPEG, verifies the file, applies orientation and re-encodes it without original metadata. Generated UUIDs identify documents and authorized downloads use generic filenames. The normalized SHA-256 detects exact files and some metadata-only changes. No client filename becomes a path. PostgreSQL byte storage keeps the document and processing state atomic and avoids orphaned filesystem writes. The storage tradeoff is database and backup growth.

Keep PostgreSQL and its backups private. Current group membership is checked on document access. Uploader access and reviewed-recipient access are scoped separately; reads return no-store. Raw OCR text is discarded after parsing. Structured suggestions and reviewed fields remain private. Kafka receives entity IDs and event metadata, and monitoring receives aggregate counts. Logs use failure classes without OCR text or evidence. PostgreSQL backups retain earlier document data according to backup policy.

Configure DOCUMENT_MAX_BYTES, DOCUMENT_MAX_PIXELS, DOCUMENT_MAX_DIMENSION, DOCUMENT_MAX_PER_GROUP, DOCUMENT_RETENTION_DAYS and DOCUMENT_OCR_TIMEOUT. Defaults are 5 MB, 8 million pixels, a 4000-pixel edge, 100 unexpired documents per group, 30 days and 15 seconds. The worker uses PostgreSQL row locks with SKIP LOCKED and retries bounded transient failures. Expiry clears images and review data, while hashes and links remain for duplicate detection and history. Failed OCR allows manual review or a controlled retry. If jobs queue up, check the worker status, Tesseract version and queue metric.

## Financial decisions

Receipt review accepts corrected merchant, date, currency, line items and adjustments. Structured suggestions leave unknown quantities and amounts unresolved. The validator rejects contradictory arithmetic and unknown group participants. Item charges and adjustments use integer minor units. Each item is distributed by quantities assigned to its members. Tax, discount and tip are distributed in proportion to the allocated item subtotals. Largest remainder assigns leftover minor units, with user ID as the deterministic tie-breaker. JPY uses whole units. The review also supports equal, percentage, and exact custom shares against the corrected final total. The existing expense service commits the receipt link, expense, shares, audit and outbox together.

The payer attaches evidence to an eligible payment or request. A debtor with open requests can upload before selecting one. An ambiguous result requires explicit selection before submission. Matching checks current status, same group and participant, currency, amount, and a reference digest. Equal dates and amounts alone do not imply duplication. OCR and uploads do not move money. Explicit evidence submission adds a notification and a metadata-only audited event. The recipient must independently verify receipt and use the existing confirmation or rejection action. A recipient can share a contact and optional QR image with eligible pending request participants. The QR image is displayed as provided after image validation. LedgerSplit offers no bank login, transfer initiation, or provider deep link.

The local mock provider records simulated events in a separate table. Event IDs deduplicate redelivery, sequence conflicts fail, delivery time gates visibility, and the highest available sequence controls display. Mock state has no path to the real payment table or the settlement service. A future bank integration would require consent, provider authentication, secret rotation, verified webhooks, idempotent delivery, mapping and reconciliation against provider records, and a review of settlement authority. Simulation does not establish real banking connectivity.

## Verification and limits

Use only synthetic images in testing. Tests submit enabled workflows to the FastAPI app and assert PostgreSQL state. Set TEST_DOCUMENT_OCR_CONTAINER to the running document worker ID to exercise the real Tesseract executable for the receipt and payment tests. Other parser tests use deterministic recognition lines.

```powershell
$env:TEST_DOCUMENT_OCR_CONTAINER = docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml ps -q document-worker
.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_financial_documents.py
```

Current extraction is English and format-dependent. Ambiguous slash dates require correction. Image bytes and metadata changes are detected within one group when they normalize identically. Perceptual similarity and verification of bank transaction authenticity are outside this local implementation. Retention and concurrency need separate operational sizing before broader use.


### Focused OCR observations

Tesseract 5.5.0 recognized the expected total and amount on the clean synthetic receipt and screenshot. A second receipt layout with an unstructured item line yielded the correct total and one item. The parser flagged the slash date as ambiguous and left quantity and unit price unset. The blurred low-contrast version yielded no total or items and flagged the missing data. These observations are limited to the fixtures and do not establish an accuracy rate. Re-encoded copies may match the normalized-byte digest only when decoded pixels normalize identically. Perceptual matching is outside this checkpoint.


### Focused browser check

Start the usual Docker stack and migrate the isolated host test database. Run the browser-test backend from the repository root in a separate terminal.

```powershell
.venv/Scripts/python.exe -m alembic -c alembic_test.ini upgrade head
$env:TEST_DOCUMENT_OCR_CONTAINER = docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml ps -q document-worker
.venv/Scripts/python.exe -m scripts.phase7_browser_backend
```

From the frontend directory, run the focused Playwright case.

```powershell
$env:TEST_PHASE7_BROWSER = '1'
.\node_modules\.bin\playwright.cmd test documents.spec.ts --output node_modules/.cache/phase7-browser
```

The browser loads the Docker-served UI and forwards API calls to the loopback test backend. The test backend checks the isolated database name and invokes Docker Tesseract. Browser accounts and ledger records are synthetic and remain in the test database. The test disables screenshots and traces and uses an ignored results directory. Stop the loopback backend with Ctrl+C after testing.
