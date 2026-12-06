# LedgerSplit

A concurrency-safe, full-stack expense management platform featuring transactional financial accounting, event-driven processing, secure authentication, and OCR-assisted receipt allocation.

LedgerSplit addresses the friction of shared spending: groups need a reliable answer to who paid, each member's share, and which repayments have actually settled. It combines everyday group expense management with a PostgreSQL-backed ledger, recipient-confirmed repayments, and receipt-assisted allocation that always requires human review before recording money.

## Live demo

- **Public application:** [ledgersplit-v2.vercel.app](https://ledgersplit-v2.vercel.app)
- **Backend readiness:** [health/ready](https://ledgersplit-v2.vercel.app/api/health/ready)

The public profile uses free hosting. The backend may sleep while idle, so the first request can take time to cold-start. Readiness reports configured dependency health; it does not prove that authenticated financial writes, OCR, email delivery, or separate workers are working.

## Technology badges

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=20232A)
![TypeScript](https://img.shields.io/badge/TypeScript-typed_UI-3178C6?logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-rate_limits_and_cache-DC382D?logo=redis&logoColor=white)
![Kafka](https://img.shields.io/badge/Kafka-event_delivery-231F20?logo=apachekafka&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose_and_CI-2496ED?logo=docker&logoColor=white)

## Application screenshots

The product screens below use checked-in demo imagery or synthetic preview data. Preview screenshots are explicitly labeled in their filenames and are not captures of customer records. The authentication image shows the account-creation state; a dedicated sign-in-state capture would be a useful optional addition. The receipt, allocation, and Financial History previews use local synthetic data rather than a live backend session.

![LedgerSplit landing page showing an example shared expense and member breakdown](docs/images/landing.png)

| Authentication | Groups | Expenses |
| --- | --- | --- |
| <img src="docs/images/login.png" alt="LedgerSplit account-creation form" width="300"> | <img src="docs/images/Groups.png" alt="Group workspace and group balances" width="300"> | <img src="docs/images/Expense.png" alt="Expense overview and recorded group expenses" width="300"> |

| Balances and settlements | Payment requests | Receipt scanning and review |
| --- | --- | --- |
| <img src="docs/images/balance.png" alt="Balances, settlement summary and group analytics" width="300"> | <img src="docs/images/payment_Request.png" alt="Payment requests and settlement activity" width="300"> | <img src="docs/images/receipt-review-preview.png" alt="Synthetic receipt review with OCR suggestions and editable line items" width="300"> |

| Flexible item allocation | Financial History |
| --- | --- |
| <img src="docs/images/item-allocation-preview.png" alt="Synthetic receipt allocation table with per-item quantity assignments" width="420"> | <img src="docs/images/financial-history-preview.png" alt="Synthetic owner Financial History with audit events and reconciliation findings" width="420"> |

## Product features

| Area | What users can do |
| --- | --- |
| Groups and expenses | Organize spending by group, manage members and roles, create expenses, and split by equal shares, percentages, or exact amounts. Filter expenses and export results as CSV. |
| Balances and settlements | View per-member net balances and suggested settlements. Create payment requests and report repayments; only the recipient can confirm or reject a reported payment. |
| Receipt-assisted expenses | Upload PNG or JPEG bills, correct OCR suggestions, reconcile totals, allocate items, review a server-calculated preview, and explicitly create the ledger expense. Non-itemized bills can be split by final amount. |
| Four per-item methods | Independently allocate each line by purchased quantity, equal shares, percentages, or exact amounts. Financial sharing does not change the quantity purchased. |
| Payment evidence | Upload a payment screenshot for recipient review, inspect OCR suggestions and possible request matches, and check duplicate evidence. Evidence is not proof of receipt and cannot settle a balance by itself. |
| Financial History | Group owners can inspect the complete audit and reconciliation views. Members see group expense activity and payment/request activity involving them. |
| Account and notifications | Use password or configured Google sign-in, manage preferences, recover a password by email, and view in-app notifications and reminders. |
| Currencies | Group ledgers support USD, EUR, GBP, CAD, JPY, and INR. A group uses one currency; the application does not convert between currencies. |

## Engineering highlights

| Design | How it works and why it matters |
| --- | --- |
| PostgreSQL transactions and row locks | Financial services lock the group and relevant rows before checking balances and mutating state. The transaction keeps the ledger mutation, splits, audit entry, and outbox record consistent when requests overlap. |
| Exact arithmetic and zero-sum ledger | Python `Decimal`, PostgreSQL `NUMERIC`, currency-aware minor units, and deterministic remainder allocation avoid floating-point drift and ensure allocated totals reconcile. |
| Idempotency and duplicate protection | Scoped idempotency keys and database uniqueness constraints make supported retries safe; receipt application also uses the document identity. This prevents a timeout retry from creating a second financial effect. |
| Atomic settlement and recipient confirmation | A reported repayment remains pending. Only the intended recipient can confirm it; the status transition, request fulfillment, audit, and event records commit atomically. |
| Session lifecycle | Argon2 password hashes, short-lived JWT access tokens, rotating refresh tokens, hashed refresh-token records, and revocable PostgreSQL sessions limit the impact of a stolen or reset credential. |
| Redis boundaries | Atomic Redis scripts implement distributed fixed-window authentication limits; preferences use a generation-fenced cache with bounded TTL. PostgreSQL remains authoritative, and authentication fails closed when required rate limiting is unavailable. |
| Transactional outbox and durable inbox | The API commits each supported event alongside its database mutation. A leased relay retries publication; the consumer records an inbox identity before acknowledging. Delivery is at least once, with duplicate handling rather than an unsupported exactly-once claim. |
| Retry and failure handling | Outbox leases, bounded OCR retries, explicit document failure states, and dead-letter reporting preserve work for inspection or replay instead of silently treating failures as success. |
| Background document processing | A separate local worker claims queued images with PostgreSQL row locks and `SKIP LOCKED`, runs Tesseract with bounded inputs and timeouts, then stores structured suggestions for human review. |
| Authorization and data isolation | Group membership, participant, uploader, and owner checks scope financial and document reads. A payment screenshot or mock-provider event cannot bypass recipient confirmation or mutate the ledger. |
| Reconciliation and audit | A repeatable-read reconciliation compares derived balances, current state, audit history, event sequences, and request allocations. Findings have transition history, making discrepancies inspectable without silently changing financial records. |
| Observability | Structured request logs, request/correlation IDs, Prometheus metrics, Grafana dashboards, and allowlisted OpenTelemetry attributes support diagnosis while reducing sensitive request-data exposure. |

## Technology stack

| Layer | Tools and responsibilities |
| --- | --- |
| Web | React, TypeScript, Vite, Tailwind CSS, React Router and Recharts for the responsive application. |
| API and data | Python, FastAPI, SQLAlchemy, PostgreSQL 18 and Alembic for transactional APIs, durable records and schema evolution. |
| Background processing | Redis for rate limiting and non-authoritative caching, Kafka for durable event delivery, and Tesseract for English document OCR. |
| Email | SMTP and Mailpit for local development, with Brevo HTTPS as an opt-in password recovery provider. |
| Infrastructure | Docker Compose, Alpine backend image, Nginx, Kubernetes, Kustomize, kind and Calico. Vercel, Render and Neon serve the public profile. |
| Verification | pytest, Vitest, Playwright, Locust, GitHub Actions, Trivy, Gitleaks and dependency audits. |
| Observability | Prometheus, Grafana, OpenTelemetry and Jaeger. |

## Public cloud deployment architecture

| Component | Public demo role |
| --- | --- |
| Vercel | Serves the Vite build. A server-side function forwards same-origin `/api/*` calls to Render and authenticates proxy requests with a backend-only shared secret. |
| Render | Hosts FastAPI. The API checks trusted forwarding before using the client IP and checks dependency readiness through `/health/ready`. |
| Neon | Hosts the isolated V2 PostgreSQL branch, which holds the ledger and authoritative account state. |
| Render Key Value | Supports Redis-backed rate limits and cache use. |
| OCR and recovery email | The cloud launcher can run a small embedded OCR worker when enabled. Brevo can send reset mail over HTTPS when configured with a verified sender. These runtime options require separate verification. |

The readiness link checks the configured API dependencies. It does not exercise authenticated transactions, OCR, email delivery, or dedicated workers. The free-tier profile has cold-start and proxy payload constraints. The full Kafka, worker and observability topology is provided by Compose and Kubernetes. [V2 cloud deployment runbook](docs/V2_CLOUD_DEPLOYMENT.md)

```mermaid
flowchart LR
  Browser[Browser] --> Vercel[Vercel static Vite app]
  Vercel -->|same-origin /api proxy with server-only assertion| Render[Render FastAPI]
  Render --> Neon[(Neon PostgreSQL)]
  Render --> KV[(Render Key Value / Redis)]
  Render -. optional when explicitly enabled .-> OCR[Embedded OCR worker]
  Render -. optional provider configuration .-> Brevo[Brevo HTTPS email]
```

The public profile does not imply a deployed Kafka cluster, separate OCR/reconciliation/reminder workers, Mailpit, Prometheus, Grafana, Jaeger, or Kubernetes. Embedded OCR and Brevo are configuration-dependent and must be verified in the target service before relying on them.

## Full Docker Compose and Kubernetes architecture

| Profile | Topology and startup behavior |
| --- | --- |
| Base Compose | Nginx serves React and forwards API traffic to FastAPI. PostgreSQL and Redis use named volumes, and Mailpit catches development email. Alembic runs as a one-shot service before the API starts. Separate workers handle reminders, receipt OCR and financial reconciliation. |
| Kafka overlay | Adds a local broker, topic initialization, the outbox relay and the event consumer. |
| Monitoring overlay | Adds Prometheus scraping and rules, provisioned Grafana dashboards and Jaeger trace collection. |
| Load overlay | Runs the load workload against an isolated Compose project and synthetic accounts. |
| Kubernetes | Kustomize overlays define reduced local and disposable CI profiles. Nginx, API and workers run separately, with in-cluster PostgreSQL, Redis, Kafka and Mailpit. Migration and topic Jobs gate the application rollout. PVCs retain state across workload restarts. |
| Kubernetes CI and monitoring | Hosted kind uses Calico to enforce ingress NetworkPolicy. Smoke tests cover spoofed forwarding, unauthorized Pod access, readiness, worker restarts and recovery. The monitoring overlay keeps discovery and dashboards internal. |

See [Compose operations](docs/OPERATIONS.md), [Kubernetes deployment](k8s/README.md), and the [tracked Kubernetes manifests](k8s/).

The local Compose profile is the complete development topology. Overlays add Kafka and monitoring; the CI workflow uses disposable service containers and a kind cluster rather than the public cloud deployment.

```mermaid
flowchart TB
  subgraph Local["Local Docker Compose"]
    Browser[Browser] --> Nginx[Nginx frontend and API proxy]
    Nginx --> API[FastAPI]
    API --> DB[(PostgreSQL)]
    API --> Redis[(Redis: rate limits and preferences cache)]
    API --> Mailpit[Mailpit SMTP catcher]
    DocWorker[Document worker] --> DB
    DocWorker --> Tesseract[Tesseract OCR]
    Reminder[Reminder worker] --> DB
    Reconcile[Reconciliation worker] --> DB
    API -->|same transaction as ledger change| Outbox[(PostgreSQL outbox)]
    Relay[Outbox relay] --> Outbox
    Relay --> Kafka[(Kafka)]
    Kafka --> Consumer[Durable inbox consumer]
    Consumer --> DB
    Prometheus[Prometheus] -. scrapes .-> API
    Prometheus -. scrapes .-> DocWorker
    Prometheus --> Grafana[Grafana]
    API -. sanitized traces .-> Jaeger[Jaeger]
  end
```

```mermaid
flowchart LR
  subgraph CI["Hosted GitHub Actions"]
    Actions[GitHub Actions] --> Services[Disposable PostgreSQL, Redis and Kafka]
    Services --> Tests[Backend tests and both migration checks]
    OCRImage[Candidate OCR image with Tesseract] --> OCRTests[Real financial-document OCR suite]
    Tests --> Kind[Disposable kind cluster with Calico]
    Images[Build Git-addressed backend and frontend images] --> Kind
    Kind --> BrowserTests[Desktop and mobile Playwright journeys]
    Kind --> Scans[Image and Kubernetes manifest scans]
    Actions --> SecretScan[History and source secret scan]
  end
```

These are verification environments, not production services. Hosted workflow results below identify the source commit they tested.

## Deployment

The public profile separates the Vercel-hosted Vite application and same-origin API proxy from the Render FastAPI service. Render connects to the V2 Neon PostgreSQL database and Render Key Value for Redis-backed features. PostgreSQL remains the authority for ledger, account, and session state. Brevo HTTPS email and an embedded OCR worker are optional configuration paths, not assumed active services.

The public deployment is intentionally smaller than local Compose and hosted CI. Kafka, the separate document/reminder/reconciliation workers, Mailpit, Prometheus, Grafana, Jaeger, and Kubernetes are not implied to be running publicly. The [cloud deployment runbook](docs/V2_CLOUD_DEPLOYMENT.md) records environment-specific configuration, proxy boundaries, and manual verification steps.

## Database architecture

PostgreSQL owns money, authorization, session state and settlement state. SQLAlchemy models and Alembic revisions define constraints and relationships. Balances are derived from recorded expenses, member splits and confirmed payments, which avoids synchronizing a second balance store.

| Domain | Durable records |
| --- | --- |
| Identity | Users, OAuth identities, authentication sessions, refresh-token hashes, Google challenges and password-reset token hashes. |
| Group ledger | Groups, memberships, expenses, per-user expense splits, payments, payment requests and fulfillment allocations. |
| Documents | Uploader-scoped financial documents, OCR and review state, and optional links to expenses, payments or requests. |
| Audit and reconciliation | Append-only financial events in the audit trail, reconciliation runs and findings, including opening-baseline provenance. |
| Event delivery | Versioned transactional outbox messages, durable consumer inbox records and delivery failure state. |

[Database relationships](docs/ARCHITECTURE.md#database-erd) · [SQLAlchemy models](app/models/) · [Alembic migrations](alembic/versions/)

### Database entity relationships

The diagram below includes enforced SQL foreign keys from the current SQLAlchemy models. Event, audit, reconciliation and allocation records use logical identifiers without foreign-key constraints, so their references are intentionally not drawn as FK relationships.

```mermaid
erDiagram
  users ||--o{ groups : creates
  users ||--o{ group_members : joins
  groups ||--o{ group_members : includes
  groups ||--o{ expenses : records
  users ||--o{ expenses : pays
  expenses ||--o{ expense_splits : allocates
  users ||--o{ expense_splits : receives_share
  groups ||--o{ payments : records
  users ||--o{ payments : sends
  users ||--o{ payments : receives
  groups ||--o{ payment_requests : scopes
  users ||--o{ payment_requests : requests
  users ||--o{ payment_requests : owes
  users ||--o{ auth_sessions : opens
  auth_sessions ||--o{ refresh_tokens : rotates
  users ||--o{ oauth_identities : links
  users ||--o{ password_reset_tokens : resets
  users ||--o{ notifications : receives
  users ||--o{ financial_documents : uploads
  groups ||--o{ financial_documents : scopes
  payments o|--o{ financial_documents : evidence_for
  payment_requests o|--o{ financial_documents : evidence_for
  expenses o|--o| financial_documents : created_from
  groups ||--o{ zelle_instructions : scopes
  users ||--o{ zelle_instructions : supplies
  groups ||--o{ mock_bank_events : scopes
  users ||--o{ mock_bank_events : simulates
```

Additional tables include Google challenges, financial audit and payment allocations, event sequences/outbox/inbox, delivery failures, reconciliation triggers/runs/findings/transitions. See the [complete model directory](app/models/) and [ERD notes](docs/ARCHITECTURE.md#database-erd).

## Financial accounting, concurrency control and idempotency

For each group member, LedgerSplit derives the net balance from authoritative expenses, splits, and recipient-confirmed repayments:

### Financial mutation transaction

The expense-create path authenticates the caller, locks the group, checks membership, handles idempotent retries, validates financial rules, then commits the expense, splits, audit and outbox records atomically. Request errors roll back the open request transaction; write or commit errors explicitly roll back in the service.

```mermaid
sequenceDiagram
  actor Member
  participant API as FastAPI expense route
  participant DB as PostgreSQL
  Member->>API: POST group expense with access token and optional idempotency key
  API->>API: Authenticate current user and validate request schema
  alt Authentication or request schema fails
    API-->>Member: 401 or 422
  else Authenticated request
    API->>DB: SELECT group FOR UPDATE
    alt Group missing
      API-->>Member: 404 Not Found
      Note over API,DB: Request dependency rolls back the open transaction
    else Group found
      API->>API: Verify group is active
      alt Group inactive
        API-->>Member: Reject inactive group
        Note over API,DB: Request dependency rolls back the open transaction
      else Active group
        API->>DB: Read group member IDs
        DB-->>API: Member IDs
        API->>API: Authorize caller membership
        alt Caller is not a member
          API-->>Member: 403 Forbidden
          Note over API,DB: Request dependency rolls back the open transaction
        else Authorized member
          API->>DB: Find prior expense by group, payer and key (when supplied)
          alt Matching idempotent retry
            DB-->>API: Existing expense and splits
            API->>DB: COMMIT read transaction
            API-->>Member: Return original 201 response
          else Key reused for different or voided expense
            API-->>Member: 409 Conflict
            Note over API,DB: Request dependency rolls back the open transaction
          else New request or no existing key
            API->>API: Validate currency, participants, shares and description
            alt Business validation fails
              API-->>Member: 4xx validation response
              Note over API,DB: Request dependency rolls back; JPY validation rolls back explicitly
            else Valid mutation
              alt Database writes and commit succeed
                API->>DB: INSERT expense and splits; flush
                API->>DB: Add event sequence, outbox and audit records
                API->>DB: COMMIT all financial changes
                DB-->>API: Commit confirmed
                API-->>Member: 201 Created
              else Write or commit fails
                API->>DB: ROLLBACK
                API-->>Member: Error response
              end
            end
          end
        end
      end
    end
  end
```

> **Net balance = expenses paid - personal expense shares + confirmed repayments sent - confirmed repayments received**

Positive balances represent money owed to the member; negative balances represent amounts the member owes. Group member balances sum to zero. Pending or rejected repayments do not affect balances. Voided expenses remain in history and audit records but are excluded from active balance calculations.

- **Exact money.** Monetary values use Decimal and PostgreSQL numeric fields. Receipt allocations use integer minor units, including whole yen. Deterministic remainder allocation keeps individual shares equal to the confirmed total after tax, discounts and tips.
- **Concurrent writes.** Services lock the group and relevant rows before validating and updating financial state. Database uniqueness and check constraints protect membership, splits and settlement invariants.
- **Safe retries.** Scoped idempotency keys protect supported create operations. Receipt confirmation uses the document ID as its idempotency key and creates the expense, splits, audit and outbox records in the same PostgreSQL transaction.
- **Settlement authority.** Only confirmed payments affect balances. An uploaded screenshot or simulated bank event cannot settle a debt.
- **Auditability.** Supported writes add actor and correlation context to the audit trail. Reconciliation checks the ledger, reports discrepancies and preserves the opening baseline's provenance.

[Financial rules, event delivery and reconciliation](docs/FINANCIAL_SYSTEM.md)

## Authentication and security

| Boundary | Design |
| --- | --- |
| Sign-in | Argon2 password hashing and optional Google sign-in with a single-use browser-bound challenge. |
| Sessions | Short-lived access tokens, rotating refresh tokens and server-side session revocation. Browser refresh cookies are HttpOnly and use Secure in the production configuration. |
| Browser requests | Trusted-origin checks protect sensitive operations. Cloud forwarding trusts platform-supplied client information only through the authenticated proxy path. |
| Abuse controls | Redis supports distributed IP and account limits, with scoped identifiers and fail-closed handling for protected authentication flows when rate limiting is required. |
| Password recovery | Eligible accounts get hashed, expiring, single-use tokens. The public response stays generic. The reset link carries the token in its fragment, and a successful reset revokes existing sessions. Mailpit supports local testing and Brevo is optional. |
| Sensitive data | Document access is scoped to authorized users. Recovery failures are logged generically, and secrets are supplied through server-side configuration. Brevo tracking opt-out and pixel removal depend on account support. |

[Security model](docs/SECURITY.md) · [Cloud proxy and Brevo setup](docs/V2_CLOUD_DEPLOYMENT.md)

## Receipt OCR, document processing and interactive item allocation

**Upload → OCR → Review → Reconciliation → Item allocation → Server preview → Confirmation → Ledger update**

1. A group member uploads a bounded, single-frame PNG or JPEG. The API validates, normalizes, and stores the image privately in PostgreSQL, then queues it for background OCR.
2. The document worker runs Tesseract with English trained data. Extraction suggestions can include merchant, date, currency, subtotal, adjustments, total, and line items; confidence and uncertainty are presented for review.
3. The user corrects the fields and reconciles quantities, unit prices, line totals, subtotal, tax, discounts, tip, and final total. OCR is provisional: image quality and layout affect results, and ambiguous or missing values require manual review.
4. For itemized receipts, each line independently supports **quantity**, **equal**, **percentage**, or **exact amount** allocation. Equal, percentage, and exact modes divide the item's financial cost without altering its purchased quantity. Quantity allocations must account for the full purchased quantity.
5. Tax, discount, and tip are apportioned across member item subtotals using deterministic minor-unit rounding. The API calculates a server-side preview; the client cannot declare its own totals authoritative.
6. After explicit confirmation, expense, member shares, receipt linkage, audit entry, and event record are committed in the same PostgreSQL transaction. A retained receipt can be reopened from its expense.

Non-itemized bills use receipt-wide equal, percentage, or exact shares against the reviewed final amount. Supported group currencies are USD, EUR, GBP, CAD, JPY, and INR; JPY uses whole-unit precision. OCR is configured for English and is not guaranteed accurate across languages, layouts, or scan quality. It is an assistance tool, not an unattended accounting decision-maker.

Payment screenshots follow a separate review path. Matching is based on available request details and duplicate guards, including normalized file and payment-reference checks. Bank and Zelle assistance can show recipient-supplied information. Mock banking events are simulations. [Financial document workflows](docs/FINANCIAL_SYSTEM.md#financial-documents-and-payment-assistance)

## Kafka, transactional outbox and durable consumer inbox

1. A supported financial mutation writes ledger data, its audit entry and a versioned outbox message in PostgreSQL.
2. The relay leases committed outbox records, publishes with the group key and records acknowledgement. Retry, lease expiry and failure records support recovery and replay.
3. The consumer commits a unique inbox entry and its database effects before acknowledging delivery. Duplicate events are handled through the inbox.

Delivery is **at least once**. A relay crash after broker acknowledgement can cause replay. Ordering is group-scoped, and PostgreSQL remains the authority if Kafka is unavailable. [Delivery and recovery runbook](docs/FINANCIAL_SYSTEM.md#local-financial-event-delivery)

## Reliability, recovery and observability

| Mechanism | Evidence or operational role |
| --- | --- |
| Probes and migration gates | Readiness checks reflect dependency availability. Kubernetes checks migration and topic initialization before rollout. Worker heartbeat checks help identify stalled background processing. |
| Failure recovery | Hosted synthetic drills cover worker restarts, interrupted Redis and Kafka, duplicate concurrent submissions, outbox drain after recovery and restoration into a separate PostgreSQL database. |
| Metrics | Prometheus collects HTTP, database pool, worker, document queue and event-delivery signals. Grafana displays them. Alert exercises cover firing and recovery. |
| Tracing | OpenTelemetry exports sanitized API traces to Jaeger. Request and correlation identifiers help relate a request to background work and financial history. |

These exercises demonstrate recovery for the tested fixtures and environments. [Operations runbooks](docs/OPERATIONS.md) · [Reliability evidence](docs/TESTING.md#reliability-checkpoint)

## Automated testing, CI/CD and container security

Latest verified source checkpoint: [`2729637`](https://github.com/aasthasheth180-ops/LedgerSplit/commit/272963787897c1db6871e3e1cb62119375a7c54a) on `feature/ledgersplit-v2`.

LedgerSplit CI, LedgerSplit Alpine Verification, and Secret Security Scan all completed successfully for this commit.

| Check | Verified result and scope |
| --- | --- |
| Backend regression | **945 passed**, 2 warnings, zero failures or skips. Hosted services include isolated PostgreSQL, Redis DB 15, Kafka and Tesseract. Both migration paths passed. [Main CI](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47591004418) |
| Frontend regression | **144 passed** across 16 files. The hosted frontend job also passed lint, dependency audit and build. [Frontend job](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47591004418/job/145897118040) |
| Alpine runtime | **945 passed**, 2 warnings, zero failures or skips. At commit `2729637`, the hosted financial-document gate covered **23 tests** with real Tesseract. The current working-tree suite has expanded to 28 collected cases; its updated 28-test gate has not yet had a hosted run. The candidate image passed its Trivy high/critical gate. [Alpine verification](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47591004410) |
| Secret scanning | Gitleaks passed on the same source checkpoint. [Secret scan](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47591004467) |
| Kubernetes, browser and monitoring | Migration gating, policy enforcement, worker and database recovery, and Prometheus, Grafana and Jaeger checks passed. All **5** hosted Playwright tests passed, including desktop and mobile flows. [Kubernetes job](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47591004418/job/145897118224) |
| Hosted load measurement | The three-user, 45-second Locust run recorded **76 requests**, **0 failures**, **1.70 requests/s**, and p50/p95/p99 of **11/200/210 ms** in the final console summary. The periodic CSV recorded 75 requests and 0 failures. This short synthetic sample does not establish production capacity. [Load job log](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47591004418/job/145897118224) |
| Combined image and manifest scan | The Trivy gate passed with **0 high** and **0 critical** findings in the scanned backend and frontend images and Kubernetes manifests. [Security job log](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47591004418/job/145897118224) |

GitHub Actions uses isolated synthetic services and disposable runners. It builds and checks Git-addressed images, runs browser journeys, scans dependencies and container manifests, and publishes limited-retention reports. The Alpine image includes Tesseract, and scan results remain specific to the built image and advisory data available at scan time. The workflows have no production release step. [CI definitions](.github/workflows/) · [Container security evidence](docs/SECURITY.md)

### Latest local focused checkpoint

The latest local receipt and allocation checkpoint is separate from the hosted full regression above:

- **42 focused backend tests passed** with isolated PostgreSQL and real Tesseract. This is a focused selection, not the complete backend regression count.
- **156 frontend tests passed**; TypeScript and the production-compatible build passed.
- One database-backed Chromium journey passed for receipt review and payment evidence.
- Four synthetic long-receipt Chromium preview checks exercised the last-member allocation on item 32 across desktop/mobile widths and four/eight-member layouts.
- The owner reports **15/15 manual functional acceptance checks passed**. Manual acceptance is distinct from automated test counts.

The local changes at this checkpoint were not included in the hosted CI commit above. The hosted counts are kept tied to the exact Git SHA and successful workflow runs.

The current financial-document test file collects **28 cases**. The previously hosted workflow at `2729637` enforced **23**; five cases have since been added locally. The changed workflow now requires all 28, but that expanded gate still needs a hosted run before it can be reported as hosted-passing.

## Verified performance engineering results

### Historical local Locust study

| Users and run | Requests | Failures | Error rate | Mean | P95 | Requests/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 16 | 0 | 0% | 249 ms | 2,700 ms | 0.57 |
| 10 | 303 | 0 | 0% | 128 ms | 210 ms | 5.13 |
| 50 | 1,355 | 0 | 0% | 265 ms | 1,500 ms | 22.75 |
| 100, initial | 162 | 22 | 13.58% | 20,038 ms | 35,000 ms | 3.63 |
| 100, diagnostic | 132 | 32 | 24.24% | 15,033 ms | 36,000 ms | 3.04 |
| 100, optimized | 1,401 | 0 | 0% | 2,397 ms | 8,400 ms | 23.52 |

Timeouts made connection pressure the leading hypothesis. The experiment raised SQLAlchemy's pool from 5 to 20 per engine and kept overflow at 10 and timeout at 30 seconds. The exact cause of the timeouts was not independently established. These short synthetic runs include signup and login and have different completed-request mixes and potentially different observation intervals. The separate 298-request, zero-failure 10-user CSV is a distinct result. None of these figures establish Alpine, public cloud or production capacity.

### Historical hosted Kubernetes samples

| Run | Workload | Requests | Failures | Requests/s | P50 / P95 / P99 |
| --- | --- | ---: | ---: | ---: | ---: |
| [47036221789](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47036221789) | 3 users, 45 s | 75 | 0 | 1.69 | 10 / 130 / 140 ms |
| [47038289245](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47038289245) | 3 users, 45 s | 75 | 0 | 1.68 | 9 / 85 / 200 ms |
| [47040327435](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47040327435) | 3 users, 45 s | 73 | 0 | 1.64 | 10 / 100 / 120 ms |

The first sample's periodic CSV captured 74 requests, while the table above uses its final console result. These samples exercise the workload and instrumentation. The latency variation does not establish a performance trend. [Benchmark setup and reproduction](docs/TESTING.md)

## Local development and testing

Install Git, Docker and Compose. Native checks also use Python and Node.js versions aligned with the CI workflow. From a fresh checkout, copy the placeholder example only when the private files do not already exist. Set local values for `POSTGRES_PASSWORD` and `DOCKER_JWT_SECRET` in `.env.docker`, and configure `DATABASE_URL` and `JWT_SECRET_KEY` in `.env` for native execution. Never commit either file. Compose uses the password to build the container's `DATABASE_URL` for user `ledger`, host `db:5432` and database `ledger`; it injects `DOCKER_JWT_SECRET` into the backend as `JWT_SECRET_KEY`. [CI workflow](.github/workflows/ci.yml)

```powershell
git clone https://github.com/aasthasheth180-ops/LedgerSplit.git
cd LedgerSplit
git switch feature/ledgersplit-v2
if (-not (Test-Path .env.docker)) { Copy-Item .env.example .env.docker }
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

After configuring the local environment, validate and start the base and Kafka services. Add `-f compose.monitoring.yaml` to both commands to include monitoring.

```powershell
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml config --quiet
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml up -d --build --wait
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml ps
docker compose --env-file .env.docker port mailpit 8025
```

Open [the local web app](http://localhost:8080). Compose binds the frontend to `127.0.0.1:8080`. Its one-shot `migrate` service runs `alembic upgrade head` after PostgreSQL is healthy and before the backend starts. If you need to re-run that migration explicitly, use `docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml run --rm --no-deps migrate`. The last command above reports the loopback Mailpit UI port. For frontend work and a credential-free synthetic visual preview, run the following from the repository root.

```powershell
npm ci --prefix frontend
npm run test --prefix frontend
npm run build --prefix frontend
npm run dev --prefix frontend -- --host 127.0.0.1 --port 4173 --mode ui-preview
```

Open [the synthetic preview](http://127.0.0.1:4173/preview/). For native backend integration, provide a host-reachable isolated PostgreSQL test service; the Compose PostgreSQL service is internal-only and is for the local app. Set `DATABASE_URL` for a development database and `TEST_DATABASE_URL` for a distinct database named `ledgersplit_test_db`. Set `JWT_SECRET_KEY` in the native environment. Verify the database name on the server before tests; never point `TEST_DATABASE_URL` at development or production data. Alembic uses `TEST_DATABASE_URL` with `alembic_test.ini` when that variable is set.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m alembic -c alembic_test.ini upgrade head
python -m alembic -c alembic_test.ini check
$redisBinding = docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml port redis 6379
if ($redisBinding -notmatch ':(\d+)$') { throw 'Local Redis binding unavailable' }
$env:TEST_REDIS_URL = 'redis://127.0.0.1:' + $Matches[1] + '/15'
$env:TEST_KAFKA_BOOTSTRAP_SERVERS = '127.0.0.1:19092'
$env:TEST_DOCUMENT_OCR_CONTAINER = docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml ps -q document-worker
python -m pytest -q -p no:cacheprovider
```

[Backend and runtime verification](docs/TESTING.md) · [Frontend guide](frontend/README.md) · [Kubernetes prerequisites and rollout](k8s/README.md)

## Repository structure

```text
.
├── app/
│   ├── api/                 FastAPI routes and authorization boundaries
│   ├── core/                Configuration, security, cache and observability
│   ├── db/                  SQLAlchemy setup and database lifecycle
│   ├── models/              PostgreSQL entities and constraints
│   ├── schemas/             Request and response validation
│   └── services/            Ledger, auth, OCR, events and reconciliation
├── alembic/                 Schema migrations
├── docs/                    Architecture, operations, security and testing
├── frontend/
│   ├── api/                 Vercel same-origin API proxy
│   ├── e2e/                 Playwright browser journeys
│   └── src/                 React application
├── k8s/                     Kustomize base and deployment overlays
├── monitoring/              Prometheus rules and Grafana provisioning
├── performance/             Locust workloads and historical reports
├── tests/                   Backend unit and integration tests
├── .github/workflows/       CI, runtime comparison and secret scanning
├── compose*.yaml            Local services and optional overlays
└── Dockerfile               Backend runtime image
```

## Engineering challenges, design decisions and solutions

| Challenge | Decision and tradeoff |
| --- | --- |
| Retries and concurrent settlement could double-count money. | Serialize competing writes around the group boundary and use scoped idempotency keys and database constraints. Contended writes may wait, while the ledger remains consistent. |
| A broker outage could lose a committed change. | Write the outbox with the ledger mutation and use a durable inbox to handle replay. The API can commit independently of Kafka, and downstream visibility is eventual. |
| OCR can misread totals, quantities or tender lines. | Keep extraction provisional, require human review, and validate exact allocations server-side. Ambiguous or unsupported formats may take manual effort. |
| Derived balances and caches can disagree with monetary records. | Calculate balances from authoritative records and keep Redis outside the ledger and session authority. Read cost and database pool demand remain measurable tradeoffs. |
| A free public demo and a reproducible distributed system have different operating constraints. | Keep the public deployment small and use Compose and hosted kind for failure injection, isolation and monitoring. |
| Email providers differ in availability and tracking. | Keep SMTP and Mailpit for local testing and offer HTTPS delivery through Brevo. Verify tracking and reset-link behavior at the account level. |

[Engineering decision records](docs/ENGINEERING_DECISIONS.md)

## Documentation

| Guide | Contents |
| --- | --- |
| [Architecture](docs/ARCHITECTURE.md) and [API](docs/API.md) | Context, entity relationships, write flows and interface contracts |
| [Financial system](docs/FINANCIAL_SYSTEM.md) and [security](docs/SECURITY.md) | Ledger invariants, reconciliation, document privacy and authentication |
| [Operations](docs/OPERATIONS.md) and [V2 cloud deployment](docs/V2_CLOUD_DEPLOYMENT.md) | Local services, monitoring, recovery and cloud configuration |
| [Testing and performance](docs/TESTING.md) and [Kubernetes](k8s/README.md) | Evidence, benchmark reproduction, deployment gates and isolation |
| [Engineering decisions](docs/ENGINEERING_DECISIONS.md), [roadmap](ROADMAP.md), and [progress](PROGRESS.md) | Tradeoffs, scope and checkpoint history |

## Current limitations

- The free-tier deployment can cold-start. Public uptime, throughput, sustained capacity and disaster recovery objectives remain unverified.
- The full infrastructure is not deployed publicly. Whether optional embedded OCR, separate workers, Redis rate limiting, Brevo recovery mail, and monitoring are enabled must be checked in the target service; the local and CI topology does not prove public availability.
- OCR accepts PNG and JPEG, uses English Tesseract data, and requires human review. Accuracy varies with image quality, layout, language, and ambiguous dates or currency symbols. The supported ledger currencies are USD, EUR, GBP, CAD, JPY, and INR; the application does not provide currency conversion.
- Bank and Zelle transfers occur outside LedgerSplit. Payment screenshots and OCR matches are evidence for review, not independent proof or settlement authorization. The recipient must confirm a reported repayment. The application does not initiate transfers or connect to real banking APIs.
- Kafka uses at-least-once delivery. The local broker and disposable clusters do not establish production high availability or exactly-once processing.
- The short local and hosted synthetic benchmarks do not establish production-scale throughput, capacity, or availability.
- Security findings and scan results depend on the tested revision and advisory databases, particularly for custom-built Tesseract.

## Author

**Aastha Sheth**
