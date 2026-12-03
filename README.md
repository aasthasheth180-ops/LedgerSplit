# LedgerSplit

LedgerSplit is a shared-expense application for tracking group expenses, balances, payment requests, and settlements. Members can review OCR-assisted receipts, split costs by item or quantity, and attach payment evidence. The recipient confirms receipt before evidence can affect the ledger.

## What to explore

- Group membership and role-scoped expenses, payments, balances, and settlement suggestions.
- Exact decimal accounting, transactional audit records, and owner-only financial and reconciliation history.
- Password and Google sign-in, session rotation and revocation, and single-use email recovery.
- Private document uploads, synthetic banking simulation, and recipient-provided Zelle instructions for transfers completed externally.

## Architecture

React and TypeScript serve the browser UI. FastAPI handles authorization and application workflows. PostgreSQL owns financial, identity, and session state. Redis supports rate limits and caching. Kafka distributes committed financial events through an outbox and durable consumer inbox. A separate worker runs Tesseract on normalized private images.

See the [architecture and database diagrams](docs/ARCHITECTURE.md), [API reference](docs/API.md), [engineering operations](docs/OPERATIONS.md), and [threat model](docs/THREAT_MODEL.md).

## Local development

Install Docker with Compose and copy `.env.example` to `.env.docker`. Configure local-only database and signing credentials using the [container setup](docs/container-setup.md). Keep local environment files outside Git. With local startup authorized, run:

```powershell
docker compose --env-file .env.docker config --quiet
docker compose --env-file .env.docker -f compose.yaml -f compose.kafka.yaml up -d --build --wait
docker compose --env-file .env.docker ps
```

Use the frontend port shown by Compose. For browser development and separate service startup, consult the [container setup](docs/container-setup.md) and [frontend package scripts](frontend/package.json). The [Kubernetes guide](k8s/README.md) describes the development and CI profiles.

## Verification

Published commit `554f67ce9ef49603e9f2ebb96fef6027a84ec379` passed 916 backend tests, 119 frontend tests, five Playwright tests, and the disposable Kubernetes runtime checks. Hosted tests exercised real PostgreSQL, Redis, Kafka, and Tesseract. The published image and manifest security gates failed. See [baseline CI](https://github.com/aasthasheth180-ops/LedgerSplit/actions/runs/47040327435) and [current verification status](PROGRESS.md).

The project exercises single-broker, synthetic recovery and load scenarios. OCR needs user review, and measured development behavior does not establish production capacity or availability.
