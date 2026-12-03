# Resume and portfolio workshop

Select only work you can demonstrate and explain as your own. Use project-level phrasing for functionality built collaboratively. Add an individual claim only after recording your concrete contribution and the evidence behind it.

## Project description

LedgerSplit is a shared-expense application built with FastAPI, PostgreSQL, React and TypeScript. It combines exact expense allocation and role-scoped payments with OCR-assisted receipt review, audit and reconciliation, and asynchronous financial event delivery.

## Candidate resume bullets

- Built or contributed to shared-expense workflows with exact monetary allocation, membership-scoped authorization and recipient-confirmed payments. Name the routes, services and tests you personally changed.
- Implemented or contributed to a PostgreSQL transactional outbox and Kafka consumer with durable deduplication. Explain the acknowledgement failure windows and cite the regression you owned.
- Verified or contributed to isolated integration checks covering PostgreSQL, Redis, Kafka, Tesseract and a disposable Kubernetes cluster. Cite the published commit and identify exactly which checks you ran or wrote.

## Portfolio demo

1. Show a synthetic group expense with item and quantity allocation. Reconcile every share to the total.
2. Upload synthetic payment evidence and show that the balance remains unchanged until the recipient confirms.
3. Show an owner-only audit record plus a reconciliation result. Explain a duplicate event and its durable inbox behavior.
4. Open the published CI run. Identify the 916 backend, 119 frontend, and five browser results, then show why the published security gates failed.
5. Discuss actual limitations. The OCR fixture set is small, the development Kafka setup uses one broker, and payment instructions and simulation do not represent bank integration or a production SLA.
