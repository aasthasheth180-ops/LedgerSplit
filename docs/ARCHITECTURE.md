# Architecture and data model

```mermaid
flowchart LR
  Browser --> Nginx
  Nginx -->|same origin API and trusted forwarding| FastAPI
  FastAPI -->|authorization and ledger transactions| PostgreSQL
  FastAPI -->|rate limits and preferences| Redis
  FastAPI -->|recovery mail| SMTP
  OCR[Document worker] -->|claims and review results| PostgreSQL
  OCR --> Tesseract
  Relay -->|claim committed outbox| PostgreSQL
  Relay -->|publish with group key| Kafka
  Kafka --> Consumer
  Consumer -->|deduplicate and trigger reconciliation| PostgreSQL
  Reconciler -->|reports and findings| PostgreSQL
  FastAPI --> Prometheus
  OCR --> Prometheus
  FastAPI --> Jaeger
```

## Financial transaction and delivery

```mermaid
sequenceDiagram
  participant U as Group member
  participant API as FastAPI and service
  participant DB as PostgreSQL
  participant R as Relay
  participant K as Kafka
  participant C as Consumer
  U->>API: Authorized financial mutation
  API->>DB: Lock and check group and relevant rows
  API->>DB: Write mutation, audit, and outbox in one transaction
  DB-->>API: Commit
  API-->>U: Result
  R->>DB: Claim committed event
  R->>K: Publish using group key
  R->>DB: Record acknowledgement
  K->>C: Deliver event (redelivery possible)
  C->>DB: Commit inbox and reconciliation trigger
  C->>K: Acknowledge delivery
```

The PostgreSQL commit establishes the business result. A crash between broker publication and outbox acknowledgement can cause replay. The inbox deduplicates by event and consumer. Database-owned leases allow expired claims to recover. Read [financial events](FINANCIAL_EVENTS.md) and [reconciliation](FINANCIAL_RECONCILIATION.md) for replay, reports, and provenance.

## Database ERD

Solid relationships below represent foreign keys. Repeated references to the same user table identify separate business roles. Nullable links from documents support evidence and receipt stages.

```mermaid
erDiagram
  users ||--o{ groups : owns
  users ||--o{ group_members : joins
  groups ||--o{ group_members : includes
  users ||--o{ expenses : pays
  groups ||--o{ expenses : records
  expenses ||--o{ expense_splits : allocates
  users ||--o{ expense_splits : receives_share
  groups ||--o{ payments : records
  users ||--o{ payments : payer_and_recipient
  groups ||--o{ payment_requests : records
  users ||--o{ payment_requests : request_participants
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
  users ||--o{ zelle_instructions : supplies
  groups ||--o{ zelle_instructions : scopes
  users ||--o{ mock_bank_events : simulates
  groups ||--o{ mock_bank_events : scopes
```

Google challenges, outbox and inbox rows, delivery failures, audit entries, allocations, reconciliation runs and findings have their own durable identifiers. Their logical associations and uniqueness rules are defined in the [SQLAlchemy models](../app/models/) and [migration history](../alembic/versions/). The diagram focuses on enforced foreign keys. A financial event correlation ID can link evidence across components without creating a database FK.
