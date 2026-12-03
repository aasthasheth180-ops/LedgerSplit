# HTTP API

FastAPI serves Swagger UI at `/docs`, ReDoc at `/redoc`, and the machine-readable OpenAPI contract at `/openapi.json` on the direct backend. The frontend's same-origin requests use the `/api` proxy prefix. Check the live schema for request and response fields, validation constraints, and operation-specific status codes.

## Client behavior

- Follow the authentication response and session-cookie contract. Send the Bearer token for authenticated routes and include cookies and the expected origin on cookie-dependent session flows. Preserve the route-specific origin and CSRF controls.
- Group-scoped operations check membership and mutations enforce the relevant role or participant. Financial history is owner-scoped. A caller who can upload evidence does not acquire permission to confirm payment.
- Supply the same idempotency key when retrying a supported mutation after an uncertain response. A changed operation needs a new key. Check the route schema and tests for conflict behavior.
- Use decimal strings at boundaries that accept money and inspect the response contract before converting values for display. Avoid floating-point arithmetic for allocation or reconciliation.
- Document upload accepts authenticated image bytes within configured byte and pixel bounds. Poll the document review endpoint, correct the extracted fields, preview shares and apply the receipt. Evidence is a separate path from confirmation.
- Session failure, access denial, invalid payloads, conflicts and throttling need distinct UI behavior. Read the error body and route-specific status instead of assuming all validation failures have one format.

## Route inventory

The routes below are extracted from the router declarations. The application also exposes `GET /`, `GET /health`, `GET /health/live`, `GET /health/ready`, `GET /metrics`, and `GET /metrics/prometheus`. See the [observability guide](OBSERVABILITY.md) for the probe and scrape semantics.

| Method | Direct backend path | Handler |
| --- | --- | --- |
| POST | `/auth/register` | [register_user](../app/api/auth.py#L115) |
| POST | `/auth/login` | [login_user](../app/api/auth.py#L141) |
| POST | `/auth/forgot-password` | [forgot_password](../app/api/auth.py#L185) |
| POST | `/auth/reset-password` | [reset_password_endpoint](../app/api/auth.py#L241) |
| POST | `/auth/google` | [google_login](../app/api/auth.py#L277) |
| POST | `/auth/google/challenge` | [issue_google_challenge](../app/api/auth.py#L385) |
| POST | `/auth/refresh` | [refresh_access_token](../app/api/auth.py#L435) |
| POST | `/auth/logout` | [logout_user](../app/api/auth.py#L497) |
| GET | `/groups/{group_id}/balances` | [get_group_balances](../app/api/balances.py#L21) |
| POST | `/groups/{group_id}/expenses` | [create_group_expense](../app/api/expenses.py#L26) |
| GET | `/groups/{group_id}/expenses` | [list_group_expenses](../app/api/expenses.py#L66) |
| GET | `/groups/{group_id}/expenses/{expense_id}` | [retrieve_expense_details](../app/api/expenses.py#L100) |
| PATCH | `/groups/{group_id}/expenses/{expense_id}` | [edit_expense](../app/api/expenses.py#L131) |
| DELETE | `/groups/{group_id}/expenses/{expense_id}` | [delete_existing_expense](../app/api/expenses.py#L146) |
| POST | `/groups/{group_id}/documents/{kind}` | [upload](../app/api/financial_documents.py#L35) |
| GET | `/groups/{group_id}/documents/{document_id}` | [read_document](../app/api/financial_documents.py#L53) |
| GET | `/groups/{group_id}/documents/{document_id}/image` | [read_image](../app/api/financial_documents.py#L62) |
| POST | `/groups/{group_id}/documents/{document_id}/receipt-preview` | [preview_receipt](../app/api/financial_documents.py#L76) |
| POST | `/groups/{group_id}/documents/{document_id}/apply-receipt` | [apply_receipt](../app/api/financial_documents.py#L96) |
| POST | `/groups/{group_id}/documents/{document_id}/retry` | [retry_document](../app/api/financial_documents.py#L123) |
| GET | `/groups/{group_id}/financial-audit` | [audit_history](../app/api/financial_reports.py#L30) |
| GET | `/groups/{group_id}/financial-reconciliation` | [reconciliation_summary](../app/api/financial_reports.py#L40) |
| GET | `/groups/{group_id}/financial-reconciliation/history` | [reconciliation_history](../app/api/financial_reports.py#L55) |
| POST | `/groups` | [create_new_group](../app/api/groups.py#L42) |
| GET | `/groups` | [list_my_groups](../app/api/groups.py#L70) |
| POST | `/groups/{group_id}/members` | [add_member_to_group](../app/api/groups.py#L85) |
| GET | `/groups/{group_id}/members` | [list_group_members](../app/api/groups.py#L105) |
| DELETE | `/groups/{group_id}/members/{user_id}` | [delete_group_member](../app/api/groups.py#L122) |
| PATCH | `/groups/{group_id}` | [edit_group](../app/api/groups.py#L143) |
| DELETE | `/groups/{group_id}` | [delete_existing_group](../app/api/groups.py#L167) |
| POST | `/groups/{group_id}/archive` | [archive_existing_group](../app/api/groups.py#L181) |
| GET | `/notifications` | [list_notifications](../app/api/notifications.py#L13) |
| POST | `/notifications/read-all` | [read_all](../app/api/notifications.py#L19) |
| POST | `/notifications/{notification_id}/read` | [mark_read](../app/api/notifications.py#L25) |
| POST | `/groups/{group_id}/documents/{document_id}/review-payment` | [review_payment](../app/api/payment_assistance.py#L87) |
| GET | `/groups/{group_id}/payment-evidence` | [recipient_evidence](../app/api/payment_assistance.py#L122) |
| GET | `/groups/{group_id}/payment-evidence/{document_id}/image` | [recipient_image](../app/api/payment_assistance.py#L137) |
| PUT | `/groups/{group_id}/zelle-instructions` | [save_zelle](../app/api/payment_assistance.py#L159) |
| GET | `/groups/{group_id}/payment-requests/{request_id}/zelle-instructions` | [read_zelle](../app/api/payment_assistance.py#L178) |
| POST | `/groups/{group_id}/mock-bank/events` | [mock_event](../app/api/payment_assistance.py#L195) |
| GET | `/groups/{group_id}/mock-bank/transfers/{transfer_id}` | [mock_state](../app/api/payment_assistance.py#L200) |
| POST | `/groups/{group_id}/payment-requests` | [create_group_payment_request](../app/api/payment_requests.py#L31) |
| GET | `/groups/{group_id}/payment-requests` | [get_group_payment_requests](../app/api/payment_requests.py#L56) |
| POST | `/groups/{group_id}/payment-requests/{request_id}/cancel` | [cancel_group_payment_request](../app/api/payment_requests.py#L72) |
| PATCH | `/groups/{group_id}/payment-requests/{request_id}` | [edit_payment_request](../app/api/payment_requests.py#L89) |
| POST | `/groups/{group_id}/payments` | [report_group_payment](../app/api/payments.py#L29) |
| POST | `/groups/{group_id}/payments/{payment_id}/confirm` | [confirm_group_payment](../app/api/payments.py#L58) |
| POST | `/groups/{group_id}/payments/{payment_id}/reject` | [reject_group_payment](../app/api/payments.py#L79) |
| GET | `/groups/{group_id}/payments` | [get_group_payment_history](../app/api/payments.py#L101) |
| GET | `/groups/{group_id}/settlements` | [get_group_settlements](../app/api/settlements.py#L18) |
| GET | `/users/me` | [get_my_profile](../app/api/users.py#L32) |
| PATCH | `/users/me` | [update_profile](../app/api/users.py#L38) |
| GET | `/users/me/preferences` | [preferences](../app/api/users.py#L46) |
| PATCH | `/users/me/preferences` | [update_preferences](../app/api/users.py#L98) |
| POST | `/users/me/change-password` | [change_password](../app/api/users.py#L120) |
