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
