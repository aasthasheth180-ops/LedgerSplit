# LedgerSplit Financial System


---

# Financial documents and payment assistance

Receipt review supports itemized charges and splitting the final amount only. With itemized charges, the server checks every line against quantity and unit price and reconciles the line sum, adjustments and total. With final-amount review, the reviewer can supply a description if the merchant is unknown. Unrecorded adjustments stay blank. Entering a subtotal requires confirming that the entered amounts reconcile. Both paths use the same receipt ownership, expense transaction and duplicate protection.

Tesseract supplies word positions and confidence. The receipt parser can rejoin separated numeric cells when they align with a single label on the same row. OCR values remain provisional, calculated unit prices are labeled as inferred, and the expense is recorded only after preview and confirmation. The hosted document suite includes synthetic grocery, cafe, utility, hotel and restaurant layouts. The newer fixtures include separated amount columns and mild blur. They cover known failure modes and do not establish an independent real-world accuracy rate.

To evaluate held-out documents locally, create a JSON array under a private corpus directory. Each record contains a relative `image` path, a `fields` object with the expected reviewed values, and an `items` array with `name`, `quantity`, `unit_price` and `line_total` for each printed line. Use an empty array for a non-itemized bill and an empty string for a field expected to be absent. Freeze the labels before running the evaluator and keep these samples separate from parser fixtures. Include readable photos and scans with varied spacing, light, blur and resolution. Use synthetic or consented, sanitized documents and keep the corpus out of Git.

```powershell
python -m scripts.evaluate_receipt_ocr path\to\private-corpus\manifest.json
```

The report contains document field match counts, item field match counts, exact item matches and OCR or image failures. Item field scoring matches values against the normalized item name, so a misread name also affects scores for that row's numeric fields. It prints no recognized text, file names or document values. Run the same frozen corpus after parser changes for a comparable result.

## Local setup

Start the existing stack with the Kafka overlay. The Docker build installs the free Tesseract CLI and its English model. The OCR worker runs separately with one CPU, a memory limit and an execution timeout. Native Windows development can use the Docker worker, or set DOCUMENT_TESSERACT to an installed Tesseract executable and run the Python worker locally.

For a native Windows setup, install the free Windows build and verify that it lists `eng`. Start the worker in the same isolated database configuration as the local API. English trained data is sufficient for the current OCR configuration.

```powershell
winget install --id UB-Mannheim.TesseractOCR --exact --source winget
$env:DOCUMENT_TESSERACT = 'C:\Program Files\Tesseract-OCR\tesseract.exe'
& $env:DOCUMENT_TESSERACT --list-langs
.venv\Scripts\python.exe -m app.document_worker
```

Financial History shows owners their administrative audit and reconciliation reports. Regular members see an activity feed with group expenses and payment activity in which they participated. The member response omits raw snapshots, actor identifiers and reconciliation details.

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

---

# Local financial event delivery

PostgreSQL commits the financial change, group sequence and outbox row together. Kafka carries only typed event metadata to the reconciliation consumer. The API's financial readiness depends on PostgreSQL. A broker outage delays delivery while authorized financial writes continue to append events.

## Start and observe

Run from the workspace root:

```powershell
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml config --quiet
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml up -d --build
```

The overlay starts a single Kafka KRaft broker with a named volume, initializes topics, and starts the relay and consumer after migration. The container listener is kafka:29092. The host listener binds to loopback on port 19092 by default. Set KAFKA_HOST_PORT when that port is already occupied. The default topic has three partitions. Keep its partition count fixed to preserve group key routing.

The API Prometheus endpoint exposes pending events, oldest unpublished age, retrying events, consumer sequence lag, sequence gaps and durable dead-letter counts when the overlay enables collection. Worker warnings report failure classes without payloads. Request correlation IDs link the outbox envelope to HTTP logging and tracing.

## Delivery and recovery

The relay publishes each group's unpublished head first. PostgreSQL claim tokens fence acknowledgments after a lease expires. A retry may publish an event again after an ambiguous broker acknowledgment. Consumers record event IDs and sequence in PostgreSQL with their effect before committing offsets. A stale duplicate is harmless. An event ahead of a missing sequence retries with backoff, then goes to the dead-letter topic. The missing sequence still prevents application of later events for the same group. Other groups can continue.

Malformed deliveries and unsupported versions dead-letter immediately. The dead-letter message references the source topic, partition and offset, with a stable source key and a restricted reason code. If publishing fails, the consumer leaves the source offset pending. A crash after publishing and before recording dead-letter state can duplicate the dead-letter message. Operators can correlate duplicates by source key. Kafka source retention bounds inspection of malformed messages.

For a recognized stream gap, restore the worker or schema first. Stop the relay and consumer, replay the affected group with the original event IDs, then resume both services:

```powershell
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml stop kafka-relay kafka-consumer
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml run --rm --no-deps kafka-relay python -m app.financial_event_worker replay --group-id GROUP_ID
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml start kafka-relay kafka-consumer
```

For broker replacement, create the topics and use the retained outbox to replay each affected group before resuming workers. PostgreSQL inbox state makes already applied events safe to replay. Keep outbox rows available for the required replay horizon. The current local implementation retains them indefinitely. Single-node Kafka has no replication redundancy. Delivery is at least once across database and broker.

## Verification

Set TEST_KAFKA_BOOTSTRAP_SERVERS to the local Kafka listener for real broker tests. Integration tests use unique topics and consumer groups. They do not share the runtime financial topic.

---

# Financial audit and reconciliation

PostgreSQL remains authoritative for balances, payments, payment requests, expenses and group authorization. The existing payment path requires the intended recipient to confirm before a payment affects balances. The reconciliation worker checks financial records without writing to the ledger.

## Cutover and audit

The additive migration takes a consistent snapshot of existing groups, memberships, expenses and splits, payments and requests while it excludes concurrent writes. Opening entries record migration observation time, sequence zero and historical_cutover provenance. Their actor is unknown. The snapshot records existing fulfillment totals without inferring which historical payments produced them.

The API captures actual before and after state of new financial changes, plus the authenticated actor, event ID and correlation ID. Audit rows, financial allocations, outbox events and the underlying mutation share one commit. The audit records the effects of a payment confirmation and its request application separately. A per-payment allocation records the exact applied portion and links the changed request. Database triggers prevent update, deletion and truncation of audit records, payment allocations and finding transitions by normal application writes. Database owners can still alter database objects. This is operational audit history, with backups and database access controls required for administrative integrity.

The Kafka envelope carries identifiers and event metadata. It omits payment amounts, descriptions and receipt references. Audit snapshots retain relevant financial metadata in PostgreSQL and are available through the owner-scoped API. There are no banking feeds, simulated payments, OCR features or screenshot authority in this implementation.

## Run and inspect

The base Compose stack runs a reconciliation worker. The Kafka overlay adds event-triggered checks to the periodic PostgreSQL scan. The worker scans active and archived groups, with a full scan every five minutes after the preceding scan ends. Each check reads one repeatable-read snapshot and serializes report writers with a per-group advisory lock. Kafka delays do not block scheduled or on-demand checks. Each run records its checked sequence and the derived balances.

To check a group on demand:

```powershell
docker compose --env-file .env.docker exec reconciliation-worker python -m app.financial_reconciliation_worker --group-id GROUP_ID
```

Authenticated current group owners can use the following reads.

| Endpoint | Result |
| --- | --- |
| GET /groups/{group_id}/financial-audit | Audit entries, ordered by ID with after_id and limit |
| GET /groups/{group_id}/financial-reconciliation | Latest report and findings, with offset and limit |
| GET /groups/{group_id}/financial-reconciliation/history | Finding lifecycle, ordered by ID with after_id and limit |

Checks compare independently posted balances with the existing balance service. They verify split totals, participant membership, JPY precision, payment status and timestamp, request status and allocation totals, audit continuity and the correspondence between audit entries and outbox events. Findings keep stable group, rule and entity identities. Transition history records when a finding first opened, resolved and reopened. Re-running a check can update freshness without duplicating an unchanged finding.

## Resolve a discrepancy

Review the finding's entity and sequence against the audit history, and distinguish a structural problem from a historical opening amount with incomplete provenance. For eligible expense corrections, the original payer can void the expense and enter the corrected expense under existing rules. A request owner can cancel an eligible pending request. Confirm or reject pending payments through the existing recipient-only actions. Confirmed payment reversal and corrections in groups where voiding is prohibited require an explicitly designed and authorized compensating workflow. Preserve the original records and escalate those cases for review. Re-run the check after an authorized correction to record the result.

Local reconciliation reads the full audited history of one group at a time. Retention, archive strategy, bounded scans at larger scale and production database-role hardening require separate verification. Database migrations that remove audit storage would discard history. Use a forward repair for a live ledger and preserve backups.
