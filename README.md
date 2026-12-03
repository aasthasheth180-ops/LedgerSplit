# LedgerSplit

A concurrency-safe expense management platform built around transactional financial accounting, secure authentication, asynchronous event processing, and automated infrastructure verification.

## Features

- Group expense management, flexible expense splitting, balances, and settlement suggestions.
- Payment requests and recipient-confirmed settlements.
- OCR-assisted receipt processing and item-level expense allocation.
- Payment screenshot review and duplicate evidence detection.
- Password and Google authentication, session management, and email-based password recovery.
- Financial audit trails and automated reconciliation.
- Event-driven financial processing with retry, replay, and duplicate-delivery protection.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI, SQLAlchemy |
| Database | PostgreSQL, Alembic |
| Caching and rate limiting | Redis |
| Event processing | Apache Kafka |
| Document processing | Tesseract OCR |
| Infrastructure | Docker, Alpine Linux, Kubernetes, Nginx |
| Observability | Prometheus, Grafana, OpenTelemetry, Jaeger |
| Testing | pytest, Vitest, Playwright, Locust |
| CI and security | GitHub Actions, Trivy, Gitleaks |

## Architecture

```mermaid
flowchart TD
    U[Browser] --> N[Nginx]
    N --> R[React Frontend]
    N --> A[FastAPI]
    A --> P[(PostgreSQL)]
    A --> C[(Redis)]
    P --> O[Transactional Outbox Relay]
    O --> K[Kafka]
    K --> W[Event Consumer]
    W --> P
    D[Document OCR Worker] --> P
    F[Reconciliation Worker] --> P
    A --> M[Observability]
    W --> M
    D --> M
    F --> M
```

PostgreSQL is the authoritative store for financial records, authentication sessions, and audit history. Financial mutations use database transactions, exact decimal arithmetic, concurrency controls, and idempotency safeguards.

Kafka distributes committed financial events through a transactional outbox and durable consumer inbox. Redis supports distributed rate limiting and caching without becoming the authoritative financial store.

## Local Development

Requirements: Git, Docker, and Docker Compose.

```powershell
git clone https://github.com/aasthasheth180-ops/LedgerSplit.git
cd LedgerSplit
git switch feature/ledgersplit-v2
Copy-Item .env.example .env.docker
```

Configure local database and signing credentials in `.env.docker` before starting the application. Never commit environment secrets.

```powershell
docker compose --env-file .env.docker config --quiet
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml up -d --build --wait
docker compose --env-file .env.docker ps
```

Use the frontend port reported by Docker Compose.

## Testing and Verification

Verified application checkpoint: `1ee2e33` (December 3, 2026).

| Verification | Result |
|---|---|
| Backend regression inside Alpine | 916 passed, zero failures or skips |
| Frontend regression | 119 passed |
| Browser acceptance | 5 Playwright tests passed |
| Financial document integration | 11 passed |
| Kubernetes integration | Passed |
| Database backup and recovery | Passed |
| Container and manifest security gates | Passed |
| Secret scanning | Passed |

- [Complete CI verification](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47190457860)
- [Alpine runtime verification](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47190457923)

## Performance Engineering

Historical local load testing identified database connection management as a potential bottleneck. After connection pool configuration changes, the optimized 100-user benchmark recorded:

| Metric | Initial | Optimized |
|---|---:|---:|
| Successful requests | 140 | 1,401 |
| Error rate | 13.58% | 0% |
| Mean response time | 20.04 s | 2.40 s |
| P95 response time | 35.0 s | 8.4 s |
| Throughput | 3.63 req/s | 23.52 req/s |

These are short-duration historical benchmarks with different completed request distributions. They do not establish production capacity or equivalent performance on the newer Alpine runtime.

## Documentation

- [System architecture](docs/ARCHITECTURE.md)
- [API reference](docs/API.md)
- [Financial system](docs/FINANCIAL_SYSTEM.md)
- [Security](docs/SECURITY.md)
- [Deployment and operations](docs/OPERATIONS.md)
- [Testing and performance](docs/TESTING.md)
- [Engineering decisions](docs/ENGINEERING_DECISIONS.md)
- [Frontend development](frontend/README.md)
- [Kubernetes deployment](k8s/README.md)

## Limitations

- Banking integrations are simulated; real transfers are completed externally.
- OCR output requires user review. Payment evidence does not independently authorize settlement.
- Kafka delivery is at least once, with application-level duplicate handling.
- Security scan results reflect the tested images and available advisory databases. Custom-built Tesseract requires separate upstream advisory monitoring.
- Kubernetes verification uses a disposable test cluster. Production availability, capacity, and disaster recovery guarantees have not been established.