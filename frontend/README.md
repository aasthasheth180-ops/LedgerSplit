# LedgerSplit

**A concurrency-safe shared expense ledger and payment reconciliation platform.**

LedgerSplit is a full-stack financial software engineering project that helps roommates, students, and groups manage shared expenses, calculate outstanding balances, and reconcile externally completed payments.

The platform emphasizes financial correctness, transactional integrity, secure authentication, concurrent request handling, and operational reliability.

![Python](https://img.shields.io/badge/Python-3.14-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![React](https://img.shields.io/badge/React-Frontend-61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-Frontend-3178C6)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-4169E1)
![Docker](https://img.shields.io/badge/Docker-Containerized-2496ED)
![Pytest](https://img.shields.io/badge/Pytest-Testing-green)
![Playwright](https://img.shields.io/badge/Playwright-E2E-green)

## 1. Problem Statement

Managing shared expenses involves more than calculating how much each person owes.

Common challenges include:

- Forgotten reimbursements and payment confirmations.
- Incorrect balances caused by duplicate submissions.
- Inconsistent financial records during concurrent operations.
- Difficulty tracking outstanding payment requests.
- Limited visibility into historical transactions.
- Unreliable recovery following application or database failures.

LedgerSplit addresses these problems through a centralized financial ledger with explicit transaction rules, payment reconciliation, persistent records, and automated verification.

## 2. Product Features

| Feature | Implementation |
|---|---|
| Authentication | Email/password registration, JWT authentication and Google Sign-In |
| Session management | Refresh-token rotation, session revocation and reuse detection |
| Group management | Create, edit, archive and manage group memberships |
| Expense tracking | Record shared expenses with category, date and reference |
| Expense splitting | Equal, exact-amount and percentage-based allocations |
| Balance calculation | Calculate outstanding obligations from financial records |
| Settlement optimization | Generate suggested repayments between group members |
| Payment requests | Create, edit, cancel and track reimbursement requests |
| Payment reconciliation | Two-sided reporting and confirmation of external payments |
| Notifications | Persistent in-app notifications and scheduled payment reminders |
| Currency support | USD, EUR, GBP, CAD, JPY and INR |
| Account settings | Profile management, password changes and notification preferences |
| Appearance | Responsive interface with light and dark themes |
| Financial safeguards | Idempotency, transaction rollback and concurrency control |

LedgerSplit records and reconciles payments made outside the application. It does not initiate bank transfers, process Zelle payments, or independently verify external payment completion.

## 3. Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Data visualization | Recharts |
| Backend | Python, FastAPI, Pydantic |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database migrations | Alembic |
| Authentication | JWT, Google OAuth, Argon2 |
| Reverse proxy | Nginx |
| Background processing | Python reminder worker |
| Containerization | Docker, Docker Compose |
| Backend testing | Pytest |
| Frontend testing | Vitest, React Testing Library |
| Browser automation | Playwright |
| Performance testing | Locust |
| Backup automation | PostgreSQL utilities, PowerShell, Windows Task Scheduler |
| Version control | Git, GitHub |

## 4. System Architecture

```mermaid
flowchart TD
    U[Web Browser] --> N[Nginx Reverse Proxy]
    N --> F[React and TypeScript Frontend]
    N --> A[FastAPI REST API]
    A --> AU[Authentication and Authorization]
    A --> G[Group Management]
    A --> E[Expense and Split Services]
    A --> L[Ledger and Settlement Services]
    A --> P[Payment Reconciliation]
    A --> NO[Notification Services]
    AU --> DB[(PostgreSQL)]
    G --> DB
    E --> DB
    L --> DB
    P --> DB
    NO --> DB
    W[Background Reminder Worker] --> DB
    M[Alembic Migrations] --> DB
    DB --> B[Database Backups]
    A --> O[Health Checks, Metrics and Logs]
```

The application separates presentation, API routing, business logic, persistence, authentication, and operational services.

Docker Compose coordinates five services:

- Frontend
- Backend
- PostgreSQL database
- Database migration service
- Background reminder worker

## 5. Financial Ledger Design

LedgerSplit calculates balances from recorded expenses, participant allocations, and confirmed repayments.

For each group member:

```text
Net balance =
    Expenses paid
    - Assigned expense shares
    + Confirmed payments sent
    - Confirmed payments received
```

A positive balance represents money owed to the member.

A negative balance represents money the member owes.

A zero balance represents a settled position.

### Example

Alice pays $100 for an expense shared equally with Bob.

| Member | Amount paid | Assigned share | Net balance |
|---|---:|---:|---:|
| Alice | $100 | $50 | +$50 |
| Bob | $0 | $50 | -$50 |

Bob reports an external payment of $50.

The outstanding balances remain unchanged until Alice confirms receipt.

After confirmation:

| Member | Final balance |
|---|---:|
| Alice | $0 |
| Bob | $0 |

The system distinguishes reported payments from confirmed settlements, preventing an unconfirmed payment from incorrectly reducing outstanding debt.

## 6. Engineering Design Decisions

### Idempotency

Financial creation operations support idempotency keys to protect against duplicate submissions and retries.

The application checks whether a previously submitted operation has already been processed and rejects conflicting reuse of the same key.

### Concurrency Control

PostgreSQL row-level locking coordinates financial operations affecting the same group.

This reduces the risk of conflicting expense creation, payment confirmation, membership changes, and settlement updates.

### Transaction Safety

Related financial operations are executed within database transactions.

Failed operations are rolled back to prevent partially persisted financial records.

### Financial Precision

Monetary calculations use decimal arithmetic on the backend and integer minor-unit calculations for frontend expense allocation.

This avoids relying on ordinary floating-point arithmetic for financial reconciliation.

### Authorization

Protected endpoints validate authenticated users and applicable group membership, ownership, payer, requester, or payment-recipient permissions.

### Session Security

The authentication system implements:

- Argon2 password hashing.
- Expiring JWT access tokens.
- Persistent authentication sessions.
- Refresh-token rotation.
- Hashed refresh-token storage.
- Refresh-token reuse detection.
- Session revocation.
- HTTP-only refresh cookies.
- Trusted-origin validation.

### Financial History

Group archiving and expense voiding preserve historical records while enforcing financial lifecycle restrictions.

Financially active groups cannot be archived without satisfying settlement and outstanding-request conditions.

## 7. Database Design

PostgreSQL stores authentication, group membership, financial transactions, and notification records.

| Table | Responsibility |
|---|---|
| users | User accounts |
| auth_sessions | Authentication sessions |
| refresh_tokens | Refresh-token lifecycle |
| oauth_identities | External authentication identities |
| google_auth_challenges | Google authentication challenges |
| groups | Shared financial workspaces |
| group_members | User-to-group membership |
| expenses | Recorded expenses |
| expense_splits | Participant expense allocations |
| payments | Reported and confirmed repayments |
| payment_requests | Outstanding reimbursement requests |
| notifications | Persistent user notifications |

Database schema changes are managed through Alembic migrations.

Primary keys, foreign keys, uniqueness constraints, and transaction boundaries support relational and financial integrity.

## 8. Testing and Quality Assurance

The project uses multiple testing layers to verify application behavior.

| Testing layer | Previously verified passing tests |
|---|---:|
| Backend automated tests | 379 |
| Frontend automated tests | 113 |
| Playwright smoke tests | 3 |
| **Total** | **495** |

These counts represent distinct passing tests across completed test runs, rather than a single final regression execution.

### Backend coverage

- Authentication and authorization
- Session expiration and refresh-token rotation
- Google authentication and account linking
- Group creation and membership management
- Expense creation and allocation validation
- Ledger balance calculation
- Settlement generation
- Payment request reconciliation
- Concurrent financial operations
- Duplicate submission protection
- Transaction rollback
- Financial lifecycle restrictions
- Currency validation
- Health checks and observability

### Frontend coverage

- Authentication pages and session behavior
- Protected routing
- API request handling
- Expense allocation calculations
- Financial page behavior
- Group management
- Financial metadata editing
- Lifecycle operations
- Duplicate submission prevention

### Browser automation

Playwright smoke tests verify:

- Backend readiness.
- Protection of eight authenticated application routes.
- Successful landing-page loading.

Comprehensive two-user financial browser automation and final regression verification remain in progress.

## 9. Performance Engineering

Locust was used to evaluate API performance in an isolated Docker environment with synthetic accounts.

### Benchmark results

| Simulated users | Requests | Failures | Mean latency | P95 latency | Requests/sec |
|---:|---:|---:|---:|---:|---:|
| 1 | 16 | 0 | 249 ms | 2,700 ms | 0.57 |
| 10 | 303 | 0 | 128 ms | 210 ms | 5.13 |
| 50 | 1,355 | 0 | 265 ms | 1,500 ms | 22.75 |
| 100 — Initial | 162 | 22 | 20,038 ms | 35,000 ms | 3.63 |
| 100 — Optimized | 1,401 | 0 | 2,397 ms | 8,400 ms | 23.52 |

### Bottleneck investigation

The initial 100-user benchmark produced HTTP 500 errors and repeated timeout exceptions.

Database connection pool exhaustion was identified as the leading hypothesis.

The SQLAlchemy connection pool was adjusted from 5 persistent connections to 20, while retaining a maximum overflow of 10.

### Observed improvements

- Approximately 88% lower aggregate mean latency.
- Approximately 76% lower P95 latency.
- Zero observed failures in the optimized 100-user run.
- 1,401 successfully completed requests.
- 100 successful registrations, logins, and group creations.
- 170 successful expense creation requests.
- 11 passing targeted database and concurrency regression tests.

These results were obtained from short-duration local benchmarks. The completed request distributions differed between runs, and the exact timeout source was not independently established. Results should not be interpreted as production capacity guarantees.

Full methodology: [Performance Testing](../docs/TESTING.md)

## 10. Observability and Reliability

LedgerSplit implements operational visibility through:

- Structured application logs.
- Unique request identifiers.
- Request duration tracking.
- Error-rate metrics.
- Sanitized API error responses.
- Application liveness checks.
- Database readiness checks.

| Endpoint | Purpose |
|---|---|
| `/api/health/live` | Application liveness |
| `/api/health/ready` | Database connectivity |
| `/api/metrics` | Request counts, latency and error rate |

Current metrics are maintained in application memory. External monitoring dashboards and automated incident alerts remain future improvements.

## 11. Backup and Disaster Recovery

The project includes PostgreSQL backup automation using custom-format database archives.

Implemented capabilities:

- Timestamped database backups.
- SHA-256 checksum generation.
- Seven-day retention.
- Scheduled local backup configuration.
- Archive readability verification.
- Restoration into separate recovery databases.
- Financial record integrity verification.

### Verified recovery results

| Recovery metric | Result |
|---|---|
| Database tables backed up | 13 |
| Initial measured restoration time | 1.709 seconds |
| Initial core table fingerprint comparisons | 7/7 matched |
| Restoration errors | 0 |
| Confirmed payment restoration | Passed |
| Backup retention test | Passed |
| Scheduled task manual execution | Passed |

### Database failure simulation

During a controlled PostgreSQL shutdown:

- Application liveness remained HTTP 200.
- Database readiness correctly returned HTTP 503.
- Readiness recovered to HTTP 200 after PostgreSQL restarted.
- No backend restart was required.
- Inspected database record counts remained unchanged.

The recovery tests use local infrastructure and small datasets. Off-device encrypted backups, production failover, and in-flight transaction failure testing remain future improvements.

Documentation:

- [Backup and Recovery](../docs/OPERATIONS.md)
- [Failure Recovery](../docs/OPERATIONS.md)

## 12. Repository Structure

```text
LedgerSplit/
├── app/
│   ├── api/
│   ├── core/
│   ├── db/
│   ├── models/
│   ├── schemas/
│   ├── services/
│   ├── main.py
│   └── reminder_worker.py
├── alembic/
├── frontend/
│   ├── src/
│   ├── e2e/
│   ├── Dockerfile
│   └── nginx.conf
├── tests/
├── scripts/
│   ├── backup.ps1
│   └── locustfile.py
├── docs/
├── performance/
├── compose.yaml
├── compose.load.yaml
├── Dockerfile
├── requirements.txt
├── requirements-load.txt
└── README.md
```

## 13. Getting Started

### Prerequisites

- Git
- Docker Desktop
- Docker Compose
- Available local port 8080

### Clone the repository

```bash
git clone https://github.com/aasthasheth180-ops/LedgerSplit.git
cd LedgerSplit
```

Use the branch containing the latest implementation if it has not yet been merged into the default branch.

### Configure environment variables

Create a private `.env.docker` file in the repository root.

```dotenv
POSTGRES_PASSWORD=replace-with-a-strong-password
DOCKER_JWT_SECRET=replace-with-a-long-random-secret
GOOGLE_CLIENT_ID=
```

Generate a secure JWT secret:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Google Sign-In requires a configured Google OAuth client ID and authorized browser origin.

Never commit environment files, database passwords, signing secrets, or backup archives.

### Start the application

```bash
docker compose --env-file .env.docker config --quiet

docker compose --env-file .env.docker up --build -d
```

Check service status:

```bash
docker compose --env-file .env.docker ps
```

Open the application:

**http://localhost:8080**

Interactive API documentation:

**http://localhost:8080/api/docs**

### Verify application health

```bash
curl http://localhost:8080/api/health/live
curl http://localhost:8080/api/health/ready
```

### Stop the application

```bash
docker compose --env-file .env.docker down
```

Database storage is preserved unless volumes are explicitly removed.

Full deployment instructions: [Deployment Guide](../docs/OPERATIONS.md)

## 14. Running Tests

### Backend

Configure a separate PostgreSQL test database using the application environment settings.

```bash
python -m pip install -r requirements.txt
python -m pytest tests/ -q
```

### Frontend

```bash
cd frontend
npm ci
npm run test
npm run build
```

### Playwright

Start the isolated application environment from the repository root:

```bash
docker compose -p ledgersplit-load --env-file .env.docker -f compose.yaml -f compose.load.yaml up -d --build
```

Then:

```bash
cd frontend
npx playwright install chromium
npx playwright test
```

Browser tests target the isolated application on port 8081.

### Performance testing

From the repository root:

```bash
python -m pip install -r requirements-load.txt

python -m locust -f scripts/locustfile.py --headless --host http://localhost:8081 -u 100 -r 10 -t 60s
```

Use the isolated environment rather than a database containing real user information.

## 15. Engineering Documentation

| Document | Description |
|---|---|
| [Deployment Guide](../docs/OPERATIONS.md) | Containerized application setup |
| [Performance Testing](../docs/TESTING.md) | Load testing and database pool optimization |
| [Backup and Recovery](../docs/OPERATIONS.md) | Backup automation and restoration verification |
| [Failure Recovery](../docs/OPERATIONS.md) | Database outage simulation |
| [Troubleshooting](../docs/OPERATIONS.md) | Operational diagnostics and monitoring |

## 16. Current Status and Future Improvements

LedgerSplit has a working full-stack implementation and a verified local containerized deployment.

Remaining improvements include:

- Comprehensive browser-based financial workflow verification.
- Final mobile and accessibility validation.
- Public cloud deployment with HTTPS.
- Production PostgreSQL infrastructure.
- External monitoring and automated alerts.
- Off-device encrypted backups.
- Extended performance and resilience testing.

## 17. Engineering Objectives

LedgerSplit demonstrates practical software engineering skills across:

- REST API development
- Relational database modeling
- Financial transaction processing
- Concurrency control
- Idempotent API design
- Authentication and authorization
- Full-stack application integration
- Automated software testing
- Performance investigation and optimization
- Containerized deployment
- Observability and disaster recovery

The project focuses on building reliable software that remains correct when users retry requests, perform concurrent operations, or encounter infrastructure failures.