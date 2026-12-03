# Coding, testing, and interview practice

Use a 45-minute format for coding. Spend five minutes clarifying, ten deriving invariants and examples, twenty implementing, and ten testing and analyzing complexity. Write tests yourself before consulting the source guide.

## Amazon-style coding and testing

| Exercise | Contract | Examples and follow-up |
| --- | --- | --- |
| Deterministic allocation | Given a nonnegative total in minor units and positive integral weights, allocate exactly the total. Equal remainder ties use stable participant ID order. | 7 over three equal weights gives 3, 2, 2. Check zero amount, dominant weight, large values and an invalid weight. Analyze sorting versus selecting top remainders. |
| Group event order | Given batches of group-keyed sequence numbers, emit contiguous sequences starting from each group’s expected cursor. Buffer gaps, remove duplicates, and cap buffered events. | Given A2, B1, A1, deliver B1 then A1/A2. Test interleaving, replay, duplicates and a permanently missing event. Explain memory bounds and an eviction policy. |
| Reminder scheduling | Given timestamped reminder candidates and a per-recipient cooldown, choose eligible reminders with deterministic ties. | Test exact cooldown boundaries, repeated candidates, ordering and time-zone representation. Add a heap version for incremental input and explain its complexity. |
| Settlement suggestions | Given one currency and balances that sum to zero, generate transfers that clear all balances without creating value. | Use balances -700, -300, 500, 500. Assert conservation, no self-transfers, and positive transfer amounts. Discuss whether a greedy algorithm guarantees globally minimum count. |

## Existing-code modification drills

- **Exactly-once financial effect.** Add a regression test in a scratch branch for two concurrent submits with the same idempotency key. Trace locks and unique constraints before proposing a change. Test rollback after staged audit capture.
- **New OCR review warning.** Introduce a warning for an ambiguous synthetic field through extraction, API response and UI. Test normalized input, existing data without the field, and a manual correction. Keep extraction advisory.
- **Worker observability.** Add one low-cardinality queue-age metric and alert in a scratch branch. Use rule tests for firing and recovery, then verify discovery separately. Avoid IDs or personal data as labels.
- **Scoped preferences.** Extend the existing preferences schema with a backward-compatible field. Exercise a row without the field, a cache hit, a Redis outage, and two concurrent writes. Verify authorization on both read and update.

## System design interview

Start with requirements and workload assumptions. Name the money authority, identify trust boundaries, sketch write and read paths, then discuss failure windows, observability and operational costs.

1. **Shared expenses at higher volume.** Compare group-key partitioning with a global ledger bottleneck. Explain what requires a row lock, what can be asynchronous, and how to measure hot-group contention.
2. **Reliable financial events.** Draw the commit/publish/acknowledge timelines. Explain at-least-once delivery, duplicate consumer effects, retention, DLQ review, and replay.
3. **Private receipt ingestion.** Estimate memory from byte and pixel limits. Compare database blobs with encrypted object storage and discuss deletion, backup consistency and the review UX.
4. **Regional incident.** Define RPO and RTO targets as assumptions. Explain how to restore into an isolated instance, verify financial invariants, reconcile asynchronous delivery and prevent split brain.

## Behavioral interview

Prepare a STAR story for ownership, customer focus, diving deep, high standards, and learning. Open with the user impact, describe your own actions and decisions, and finish with measured results and what you changed afterward.

| Prompt | Evidence to consult | Follow-up to rehearse |
| --- | --- | --- |
| Tell me about a difficult failure you diagnosed. | [Incident journal](../ENGINEERING_INCIDENT_JOURNAL.md) | Which competing hypotheses did you eliminate, and what evidence changed your mind? |
| Describe a time you held a quality boundary. | [Security checkpoint](../SECURITY_REMEDIATION.md) | How did you communicate a failing gate and keep otherwise verified work useful? |
| Describe a disagreement about a technical trade-off. | [Financial events](../FINANCIAL_EVENTS.md) and [reconciliation](../FINANCIAL_RECONCILIATION.md) | What was your actual contribution, and what would make you choose differently? |
| Tell me about learning a new subsystem quickly. | [Implementation log](../ENGINEERING_IMPLEMENTATION_LOG.md) | Demonstrate the subsystem independently and explain a mistake you corrected. |
