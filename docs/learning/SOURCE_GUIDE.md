# File-by-file source guide

Use this index with the [reconstruction course](RECONSTRUCTION.md). Each entry links to the owning file and gives named navigation points. Read route and corresponding test files together, then trace the service transaction and schema. Test files list representative test cases. Frontend test files are covered alongside implementation.

## alembic

- [alembic/env.py](../../alembic/env.py) - `run_migrations_offline`, `run_migrations_online`

## alembic/versions

- [alembic/versions/11a4cf470a91_create_authentication_sessions_and_.py](../../alembic/versions/11a4cf470a91_create_authentication_sessions_and_.py) - `create authentication sessions and refresh tokens`
- [alembic/versions/195f526457a7_extend_group_categories_and_preferences.py](../../alembic/versions/195f526457a7_extend_group_categories_and_preferences.py) - `extend group categories and preferences`
- [alembic/versions/1c5863d3d4fe_add_oauth_identities_and_support_.py](../../alembic/versions/1c5863d3d4fe_add_oauth_identities_and_support_.py) - `Add OAuth identities and support passwordless accounts`
- [alembic/versions/286205e72737_create_users_table.py](../../alembic/versions/286205e72737_create_users_table.py) - `create users table`
- [alembic/versions/298879265b54_create_payments_table.py](../../alembic/versions/298879265b54_create_payments_table.py) - `create payments table`
- [alembic/versions/6404686873ec_add_idempotency_keys_to_expenses_and_.py](../../alembic/versions/6404686873ec_add_idempotency_keys_to_expenses_and_.py) - `Add idempotency keys to expenses and payments`
- [alembic/versions/6c0af87de101_financial_events.py](../../alembic/versions/6c0af87de101_financial_events.py) - `Transactional financial event delivery.`
- [alembic/versions/6c0af87de102_financial_audit_and_reconciliation.py](../../alembic/versions/6c0af87de102_financial_audit_and_reconciliation.py) - `financial audit and reconciliation`
- [alembic/versions/6c0af87de103_private_financial_documents.py](../../alembic/versions/6c0af87de103_private_financial_documents.py) - `private financial documents`
- [alembic/versions/6c0af87de104_payment_evidence_and_local_banking_.py](../../alembic/versions/6c0af87de104_payment_evidence_and_local_banking_.py) - `payment evidence and local banking assistance`
- [alembic/versions/932cebfe4301_add_password_reset_tokens_table.py](../../alembic/versions/932cebfe4301_add_password_reset_tokens_table.py) - `add password reset tokens table`
- [alembic/versions/a89855417b9b_create_groups_and_group_members_tables.py](../../alembic/versions/a89855417b9b_create_groups_and_group_members_tables.py) - `create groups and group members tables`
- [alembic/versions/b8962d851ab4_add_payment_requests_expense_metadata_.py](../../alembic/versions/b8962d851ab4_add_payment_requests_expense_metadata_.py) - `add payment requests expense metadata and group idempotency`
- [alembic/versions/bca06b0bc606_add_inr_currency_support.py](../../alembic/versions/bca06b0bc606_add_inr_currency_support.py) - `add INR currency support`
- [alembic/versions/bf4be367399e_add_group_lifecycle_and_expense_voiding.py](../../alembic/versions/bf4be367399e_add_group_lifecycle_and_expense_voiding.py) - `Add group lifecycle and expense voiding`
- [alembic/versions/c9a01f27b001_user_preferences.py](../../alembic/versions/c9a01f27b001_user_preferences.py) - `upgrade`, `downgrade`
- [alembic/versions/c9a01f27b002_notifications.py](../../alembic/versions/c9a01f27b002_notifications.py) - `upgrade`, `downgrade`
- [alembic/versions/cec6a64bde27_create_expenses_and_expense_splits_.py](../../alembic/versions/cec6a64bde27_create_expenses_and_expense_splits_.py) - `create expenses and expense splits tables`
- [alembic/versions/de05551bf8cb_add_single_use_google_authentication_.py](../../alembic/versions/de05551bf8cb_add_single_use_google_authentication_.py) - `Add single use Google authentication challenges`

## app

- [app/__init__.py](../../app/__init__.py) - Package initialization.
- [app/document_worker.py](../../app/document_worker.py) - `main`
- [app/financial_event_worker.py](../../app/financial_event_worker.py) - `publish`, `log_failure`, `relay_once`, `relay_forever`, `record_failure`
- [app/financial_reconciliation_worker.py](../../app/financial_reconciliation_worker.py) - `sweep`, `main`
- [app/main.py](../../app/main.py) - `lifespan`, `root`, `health_check`
- [app/reminder_worker.py](../../app/reminder_worker.py) - `main`

## app/api

- [app/api/__init__.py](../../app/api/__init__.py) - Package initialization.
- [app/api/auth.py](../../app/api/auth.py) - `create_login_response`, `register_user`, `login_user`, `forgot_password`, `send_password_reset_email_safely`
- [app/api/balances.py](../../app/api/balances.py) - `get_group_balances`
- [app/api/dependencies.py](../../app/api/dependencies.py) - `get_current_user`
- [app/api/expenses.py](../../app/api/expenses.py) - `create_group_expense`, `list_group_expenses`, `retrieve_expense_details`, `edit_expense`, `delete_existing_expense`
- [app/api/financial_documents.py](../../app/api/financial_documents.py) - `summary`, `upload`, `read_document`, `read_image`, `preview_receipt`
- [app/api/financial_reports.py](../../app/api/financial_reports.py) - `authorize`, `audit_history`, `reconciliation_summary`, `reconciliation_history`
- [app/api/groups.py](../../app/api/groups.py) - `create_new_group`, `list_my_groups`, `add_member_to_group`, `list_group_members`, `delete_group_member`
- [app/api/notifications.py](../../app/api/notifications.py) - `list_notifications`, `read_all`, `mark_read`
- [app/api/payment_assistance.py](../../app/api/payment_assistance.py) - `EvidenceReview`, `eligible_requests`, `match`, `review_payment`, `recipient_evidence`
- [app/api/payment_requests.py](../../app/api/payment_requests.py) - `create_group_payment_request`, `get_group_payment_requests`, `cancel_group_payment_request`, `edit_payment_request`
- [app/api/payments.py](../../app/api/payments.py) - `report_group_payment`, `confirm_group_payment`, `reject_group_payment`, `get_group_payment_history`
- [app/api/settlements.py](../../app/api/settlements.py) - `get_group_settlements`
- [app/api/users.py](../../app/api/users.py) - `get_my_profile`, `update_profile`, `preferences`, `update_preferences`, `change_password`

## app/core

- [app/core/__init__.py](../../app/core/__init__.py) - Package initialization.
- [app/core/account_security.py](../../app/core/account_security.py) - `normalize_email`, `enforce_account_rate_limit`
- [app/core/cache.py](../../app/core/cache.py) - `get_cache_generation`, `get_cached_json_if_generation`, `get_cached_json`, `set_cached_json`, `set_cached_json_if_generation`
- [app/core/client_identity.py](../../app/core/client_identity.py) - `ClientIdentityError`, `get_client_ip`
- [app/core/config.py](../../app/core/config.py) - `Settings`
- [app/core/cookies.py](../../app/core/cookies.py) - `set_refresh_cookie`, `clear_refresh_cookie`
- [app/core/correlation.py](../../app/core/correlation.py) - Read the top-level configuration, imports and callers.
- [app/core/csrf.py](../../app/core/csrf.py) - `require_trusted_origin`
- [app/core/database_metrics.py](../../app/core/database_metrics.py) - `DatabasePoolCollector`
- [app/core/database_readiness.py](../../app/core/database_readiness.py) - `DatabaseReadinessCollector`
- [app/core/database_tracing.py](../../app/core/database_tracing.py) - `install_database_tracing`, `uninstall_database_tracing`
- [app/core/financial_metrics.py](../../app/core/financial_metrics.py) - `FinancialDeliveryCollector`
- [app/core/observability.py](../../app/core/observability.py) - `get_metric_method`, `get_metric_route`, `install_observability`
- [app/core/prometheus_metrics.py](../../app/core/prometheus_metrics.py) - `PrometheusMetrics`
- [app/core/rate_limit.py](../../app/core/rate_limit.py) - `RateLimitResult`, `RateLimitUnavailableError`, `build_rate_limit_key`, `check_rate_limit`
- [app/core/rate_limit_dependencies.py](../../app/core/rate_limit_dependencies.py) - `enforce_rate_limit`, `enforce_ip_rate_limit`
- [app/core/redis_client.py](../../app/core/redis_client.py) - `initialize_redis`, `get_redis_client`, `close_redis`
- [app/core/secure_trace_exporter.py](../../app/core/secure_trace_exporter.py) - `SecureTraceExporter`
- [app/core/security.py](../../app/core/security.py) - `hash_password`, `verify_password`, `create_access_token`, `generate_refresh_token`, `hash_refresh_token`
- [app/core/tracing.py](../../app/core/tracing.py) - `create_tracer_provider`, `install_tracing`
- [app/core/trusted_proxy.py](../../app/core/trusted_proxy.py) - `TrustedProxyMiddleware`
- [app/core/worker_health.py](../../app/core/worker_health.py) - `is_worker_healthy`, `main`
- [app/core/worker_lifecycle.py](../../app/core/worker_lifecycle.py) - `WorkerLifecycle`

## app/db

- [app/db/__init__.py](../../app/db/__init__.py) - Package initialization.
- [app/db/database.py](../../app/db/database.py) - `Base`, `get_db`

## app/models

- [app/models/__init__.py](../../app/models/__init__.py) - Package initialization.
- [app/models/auth_session.py](../../app/models/auth_session.py) - `AuthSession`
- [app/models/expense.py](../../app/models/expense.py) - `Expense`
- [app/models/expense_split.py](../../app/models/expense_split.py) - `ExpenseSplit`
- [app/models/financial_audit.py](../../app/models/financial_audit.py) - `FinancialAudit`, `PaymentAllocation`, `FinancialReconciliation`, `FinancialFinding`, `FinancialFindingTransition`
- [app/models/financial_document.py](../../app/models/financial_document.py) - `FinancialDocument`, `ZelleInstructions`, `MockBankEvent`
- [app/models/financial_event.py](../../app/models/financial_event.py) - `FinancialEventSequence`, `FinancialOutbox`, `FinancialInbox`, `ReconciliationTrigger`, `FinancialDeliveryFailure`
- [app/models/google_auth_challenge.py](../../app/models/google_auth_challenge.py) - `GoogleAuthChallenge`
- [app/models/group.py](../../app/models/group.py) - `Group`
- [app/models/group_member.py](../../app/models/group_member.py) - `GroupMember`
- [app/models/notification.py](../../app/models/notification.py) - `Notification`
- [app/models/oauth_identity.py](../../app/models/oauth_identity.py) - `OAuthIdentity`
- [app/models/password_reset_token.py](../../app/models/password_reset_token.py) - `PasswordResetToken`
- [app/models/payment.py](../../app/models/payment.py) - `Payment`
- [app/models/payment_request.py](../../app/models/payment_request.py) - `PaymentRequest`
- [app/models/refresh_token.py](../../app/models/refresh_token.py) - `RefreshToken`
- [app/models/user.py](../../app/models/user.py) - `User`

## app/schemas

- [app/schemas/__init__.py](../../app/schemas/__init__.py) - Package initialization.
- [app/schemas/expense.py](../../app/schemas/expense.py) - `ExpenseSplitCreate`, `ExpenseCreate`, `ExpenseSplitResponse`, `ExpenseResponse`, `ExpenseUpdate`
- [app/schemas/group.py](../../app/schemas/group.py) - `GroupCreate`, `GroupResponse`, `GroupMemberAdd`, `GroupMemberResponse`, `GroupUpdate`
- [app/schemas/payment.py](../../app/schemas/payment.py) - `PaymentCreate`, `PaymentResponse`
- [app/schemas/payment_request.py](../../app/schemas/payment_request.py) - `PaymentRequestCreate`, `PaymentRequestResponse`, `PaymentRequestUpdate`
- [app/schemas/user.py](../../app/schemas/user.py) - `UserCreate`, `UserResponse`, `UserLogin`, `GoogleLogin`, `ProfileUpdate`

## app/services

- [app/services/__init__.py](../../app/services/__init__.py) - Package initialization.
- [app/services/authentication_services.py](../../app/services/authentication_services.py) - `authenticate_user`
- [app/services/banking_provider.py](../../app/services/banking_provider.py) - `ManualExternalProvider`, `SimulatedEvent`, `MockBankProvider`
- [app/services/document_extraction.py](../../app/services/document_extraction.py) - `extract_document`
- [app/services/document_image.py](../../app/services/document_image.py) - `InvalidDocumentImage`, `normalize_image`
- [app/services/document_ocr.py](../../app/services/document_ocr.py) - `RecognizedLine`, `OCRProvider`, `OCRFailure`, `TesseractOCR`
- [app/services/document_service.py](../../app/services/document_service.py) - `limit`, `authorize_group`, `save_document`, `owned_document`, `process_next`
- [app/services/email_service.py](../../app/services/email_service.py) - `EmailDeliveryError`, `build_password_reset_url`, `send_password_reset_email`
- [app/services/expense_service.py](../../app/services/expense_service.py) - `create_expense`, `get_group_expenses`, `get_expense_details`, `update_expense`
- [app/services/financial_audit_service.py](../../app/services/financial_audit_service.py) - `current_financial_state`, `record_financial_mutation`
- [app/services/financial_delivery_service.py](../../app/services/financial_delivery_service.py) - `OutboxClaim`, `backoff`, `claim_next`, `finish_claim`, `SequenceGap`
- [app/services/financial_event_service.py](../../app/services/financial_event_service.py) - `FinancialEvent`, `record_financial_event`
- [app/services/financial_reconciliation_service.py](../../app/services/financial_reconciliation_service.py) - `inspect_ledger`, `reconcile_group`, `reconcile_snapshot`
- [app/services/google_auth_service.py](../../app/services/google_auth_service.py) - `InvalidGoogleCredentialError`, `GoogleAuthUnavailableError`, `GoogleIdentity`, `verify_google_credential`
- [app/services/google_challenge_service.py](../../app/services/google_challenge_service.py) - `InvalidGoogleChallengeError`, `create_google_challenge`, `consume_google_challenge`
- [app/services/group_service.py](../../app/services/group_service.py) - `get_active_user_by_email`, `lock_group`, `require_active_group`, `get_membership`, `create_group`
- [app/services/ledger_service.py](../../app/services/ledger_service.py) - `calculate_group_balances`
- [app/services/lifecycle_service.py](../../app/services/lifecycle_service.py) - `require_owner`, `has_financial_history`, `delete_group`, `archive_group`, `void_expense`
- [app/services/notification_service.py](../../app/services/notification_service.py) - `notify`, `generate_reminders`
- [app/services/oauth_account_service.py](../../app/services/oauth_account_service.py) - `AccountLinkRequiredError`, `InactiveAccountError`, `TermsAcceptanceRequiredError`, `InvalidLinkPasswordError`, `find_google_user`
- [app/services/password_reset_service.py](../../app/services/password_reset_service.py) - `create_password_reset_token`, `InvalidPasswordResetTokenError`, `reset_password`
- [app/services/payment_request_service.py](../../app/services/payment_request_service.py) - `create_payment_request`, `list_payment_requests`, `cancel_payment_request`, `reconcile_payment_request`, `update_payment_request`
- [app/services/payment_service.py](../../app/services/payment_service.py) - `create_payment`, `confirm_payment`, `reject_payment`, `list_group_payments`
- [app/services/receipt_allocation.py](../../app/services/receipt_allocation.py) - `ItemAssignment`, `ReceiptItem`, `ReceiptShare`, `ReceiptReview`, `distribute`
- [app/services/session_service.py](../../app/services/session_service.py) - `InvalidRefreshTokenError`, `RefreshTokenReuseError`, `create_auth_session`, `validate_refresh_token`, `rotate_refresh_token`
- [app/services/settlement_service.py](../../app/services/settlement_service.py) - `simplify_debts`
- [app/services/user_service.py](../../app/services/user_service.py) - `EmailAlreadyRegisteredError`, `create_user`

## frontend/e2e

- [frontend/e2e/documents.spec.ts](../../frontend/e2e/documents.spec.ts) - `sameOrigin`, `base`, `api`, `password`, `image`
- [frontend/e2e/financial.spec.ts](../../frontend/e2e/financial.spec.ts) - `password`, `baseURL`, `register`, `login`
- [frontend/e2e/smoke.spec.ts](../../frontend/e2e/smoke.spec.ts) - Read the top-level configuration, imports and callers.

## frontend/src

- [frontend/src/App.css](../../frontend/src/App.css) - `.counter`, `.hero`, `#center`, `#next-steps`, `#docs`
- [frontend/src/App.tsx](../../frontend/src/App.tsx) - `LandingPage`, `LoginPage`, `RegisterPage`, `ForgotPasswordPage`, `ResetPasswordPage`
- [frontend/src/components/EditLedgerMetadata.tsx](../../frontend/src/components/EditLedgerMetadata.tsx) - `Props`, `EditLedgerMetadata`
- [frontend/src/components/GoogleSignIn.tsx](../../frontend/src/components/GoogleSignIn.tsx) - `GoogleSignInProps`, `GoogleAuthResponse`, `GoogleChallengeResponse`, `GoogleSignIn`
- [frontend/src/components/LedgerActions.test.tsx](../../frontend/src/components/LedgerActions.test.tsx) - `onChanged`, `change`, `setupGroup`, `setupExpense`, `setupRequest`
- [frontend/src/components/LifecycleAction.tsx](../../frontend/src/components/LifecycleAction.tsx) - `Props`, `LifecycleAction`
- [frontend/src/components/auth/AuthLayout.css](../../frontend/src/components/auth/AuthLayout.css) - `.auth-page`, `.auth-story-image`, `.auth-handwriting`, `.auth-handwriting-subtitle`
- [frontend/src/components/auth/AuthLayout.tsx](../../frontend/src/components/auth/AuthLayout.tsx) - `AuthLayoutProps`, `AuthLayout`
- [frontend/src/components/auth/ProtectedRoute.tsx](../../frontend/src/components/auth/ProtectedRoute.tsx) - `ProtectedRoute`
- [frontend/src/components/background/WavyBackground.tsx](../../frontend/src/components/background/WavyBackground.tsx) - `WavyBackground`
- [frontend/src/components/groups/EditGroup.tsx](../../frontend/src/components/groups/EditGroup.tsx) - `Category`, `Props`, `EditGroup`
- [frontend/src/components/groups/GroupMembers.tsx](../../frontend/src/components/groups/GroupMembers.tsx) - `Props`, `GroupMembers`
- [frontend/src/components/landing/LandingNavbar.tsx](../../frontend/src/components/landing/LandingNavbar.tsx) - `links`, `LandingNavbar`
- [frontend/src/components/layout/AccountHeader.tsx](../../frontend/src/components/layout/AccountHeader.tsx) - `Item`, `Feed`, `AccountHeader`
- [frontend/src/components/layout/AppHeader.tsx](../../frontend/src/components/layout/AppHeader.tsx) - `AppHeaderProps`, `AppHeader`
- [frontend/src/components/layout/AppSidebar.tsx](../../frontend/src/components/layout/AppSidebar.tsx) - `AppSidebarProps`, `navigation`, `AppSidebar`
- [frontend/src/components/ui/velaris.tsx](../../frontend/src/components/ui/velaris.tsx) - `vertex`, `fragment`, `VelarisProps`, `defaultColors`, `rgb`
- [frontend/src/context/AuthContext.test.tsx](../../frontend/src/context/AuthContext.test.tsx) - `mockApiRequest`, `createToken`, `dispatchStorageChange`
- [frontend/src/context/AuthContext.tsx](../../frontend/src/context/AuthContext.tsx) - `AuthContextType`, `AuthContext`, `AuthProvider`, `useAuth`
- [frontend/src/context/ThemeContext.tsx](../../frontend/src/context/ThemeContext.tsx) - `Theme`, `ResolvedTheme`, `ThemeContextType`, `ThemeContext`, `STORAGE_KEY`
- [frontend/src/hooks/useApi.test.tsx](../../frontend/src/hooks/useApi.test.tsx) - `mockApiRequest`, `mockUseAuth`, `mockRefreshSession`, `configureAuth`
- [frontend/src/hooks/useApi.ts](../../frontend/src/hooks/useApi.ts) - `useApi`
- [frontend/src/hooks/useAuthSubmission.test.ts](../../frontend/src/hooks/useAuthSubmission.test.ts) - `useAuthSubmission`, `starts in an idle state`, `allows the first submission`, `rejects immediate duplicate submissions`, `blocks Google while email submission is active`
- [frontend/src/hooks/useAuthSubmission.ts](../../frontend/src/hooks/useAuthSubmission.ts) - `useAuthSubmission`
- [frontend/src/hooks/useGroupFinances.ts](../../frontend/src/hooks/useGroupFinances.ts) - `GroupFinances`, `useGroupFinances`
- [frontend/src/hooks/useGroups.ts](../../frontend/src/hooks/useGroups.ts) - `GroupWithMembers`, `useGroups`
- [frontend/src/index.css](../../frontend/src/index.css) - `:root`, `.dark`, `.amount`, `.page-handwriting-title`
- [frontend/src/lib/api.ts](../../frontend/src/lib/api.ts) - `API_BASE_URL`, `ApiError`, `apiRequest`
- [frontend/src/lib/authSession.test.ts](../../frontend/src/lib/authSession.test.ts) - `mockApiRequest`
- [frontend/src/lib/authSession.ts](../../frontend/src/lib/authSession.ts) - `RefreshResponse`, `AUTH_LOCK_NAME`, `AUTH_GENERATION_KEY`, `refreshPromises`, `getAuthGeneration`
- [frontend/src/lib/balances.ts](../../frontend/src/lib/balances.ts) - `BalanceResponse`, `Settlement`, `SettlementResponse`
- [frontend/src/lib/currency.ts](../../frontend/src/lib/currency.ts) - `currencyDigits`, `parseMinor`, `minorToDecimal`, `formatMoney`
- [frontend/src/lib/expenses.ts](../../frontend/src/lib/expenses.ts) - `ExpenseSplitCreate`, `ExpenseSplitResponse`, `ExpenseCreate`, `ExpenseResponse`
- [frontend/src/lib/finances.test.ts](../../frontend/src/lib/finances.test.ts) - `people`
- [frontend/src/lib/groups.ts](../../frontend/src/lib/groups.ts) - `GroupCategory`, `GroupCurrency`, `GroupSplitMethod`, `GroupRole`, `GroupCreateRequest`
- [frontend/src/lib/idempotency.ts](../../frontend/src/lib/idempotency.ts) - `createIdempotencyTracker`, `idempotentPost`
- [frontend/src/lib/inr.test.ts](../../frontend/src/lib/inr.test.ts) - `people`
- [frontend/src/lib/payments.ts](../../frontend/src/lib/payments.ts) - `PaymentCreate`, `PaymentResponse`, `PaymentRequestCreate`, `PaymentRequestResponse`
- [frontend/src/lib/splits.ts](../../frontend/src/lib/splits.ts) - `SplitParticipant`, `calculateSplits`
- [frontend/src/lib/utils.ts](../../frontend/src/lib/utils.ts) - `cn`
- [frontend/src/main.tsx](../../frontend/src/main.tsx) - `googleClientId`
- [frontend/src/pages/AddExpensePage.tsx](../../frontend/src/pages/AddExpensePage.tsx) - `SplitMode`, `categories`, `segmentColors`, `Icon`, `AddExpensePage`
- [frontend/src/pages/AuthPages.test.tsx](../../frontend/src/pages/AuthPages.test.tsx) - `GoogleCallbacks`, `mocks`, `mockApi`, `defaultApiResponse`, `renderPage`
- [frontend/src/pages/BalancesPage.tsx](../../frontend/src/pages/BalancesPage.tsx) - `Period`, `SummaryCard`, `BalancesPage`
- [frontend/src/pages/CreateGroupPage.tsx](../../frontend/src/pages/CreateGroupPage.tsx) - `Member`, `GroupType`, `SplitMethod`, `groupTypes`, `colors`
- [frontend/src/pages/CreatePaymentRequestPage.tsx](../../frontend/src/pages/CreatePaymentRequestPage.tsx) - `inputClass`, `CreatePaymentRequestPage`
- [frontend/src/pages/ExpensesPage.tsx](../../frontend/src/pages/ExpensesPage.tsx) - Read the top-level configuration, imports and callers.
- [frontend/src/pages/FAQPage.tsx](../../frontend/src/pages/FAQPage.tsx) - `faqs`, `FAQPage`
- [frontend/src/pages/FinancialAuditPage.test.tsx](../../frontend/src/pages/FinancialAuditPage.test.tsx) - `request`
- [frontend/src/pages/FinancialAuditPage.tsx](../../frontend/src/pages/FinancialAuditPage.tsx) - `Event`, `Finding`, `Summary`, `pageSize`, `Report`
- [frontend/src/pages/FinancialDocumentsPage.test.tsx](../../frontend/src/pages/FinancialDocumentsPage.test.tsx) - `uploads a private receipt and previews corrected allocations`, `shows payment matching warnings without confirming the payment`
- [frontend/src/pages/FinancialDocumentsPage.tsx](../../frontend/src/pages/FinancialDocumentsPage.tsx) - `Document`, `Item`, `EditableItem`, `Request`, `Payment`
- [frontend/src/pages/FinancialPages.test.tsx](../../frontend/src/pages/FinancialPages.test.tsx) - `date`, `group`, `members`, `expense`, `payment`
- [frontend/src/pages/ForgotPasswordPage.tsx](../../frontend/src/pages/ForgotPasswordPage.tsx) - `ForgotPasswordPage`
- [frontend/src/pages/GroupsPage.test.tsx](../../frontend/src/pages/GroupsPage.test.tsx) - `group`, `owner`, `member`, `setup`
- [frontend/src/pages/GroupsPage.tsx](../../frontend/src/pages/GroupsPage.tsx) - `initials`, `typeIcon`, `GroupsPage`, `Metric`
- [frontend/src/pages/LandingPage.css](../../frontend/src/pages/LandingPage.css) - Read the top-level configuration, imports and callers.
- [frontend/src/pages/LandingPage.tsx](../../frontend/src/pages/LandingPage.tsx) - `money`, `members`, `story`, `features`, `steps`
- [frontend/src/pages/LoginPage.tsx](../../frontend/src/pages/LoginPage.tsx) - `LoginPage`
- [frontend/src/pages/PasswordRecoveryPages.test.tsx](../../frontend/src/pages/PasswordRecoveryPages.test.tsx) - `mockApi`
- [frontend/src/pages/PaymentRequestsPage.tsx](../../frontend/src/pages/PaymentRequestsPage.tsx) - `SummaryCard`, `PaymentRequestsPage`
- [frontend/src/pages/RegisterPage.tsx](../../frontend/src/pages/RegisterPage.tsx) - `RegisterPage`
- [frontend/src/pages/ResetPasswordPage.tsx](../../frontend/src/pages/ResetPasswordPage.tsx) - `ResetPasswordPage`
- [frontend/src/pages/SettingsPage.tsx](../../frontend/src/pages/SettingsPage.tsx) - `Preferences`, `Profile`, `field`, `button`, `panel`
- [frontend/src/pagesPaymentRequestsPage.tsx](../../frontend/src/pagesPaymentRequestsPage.tsx) - Read the top-level configuration, imports and callers.

## scripts

- [scripts/backup.ps1](../../scripts/backup.ps1) - `Invoke`
- [scripts/generate_k8s_secrets.py](../../scripts/generate_k8s_secrets.py) - `generate_secrets`, `main`
- [scripts/k8s_deploy.py](../../scripts/k8s_deploy.py) - `kubectl`, `render`, `planned_stages`, `deploy`, `main`
- [scripts/k8s_monitoring.py](../../scripts/k8s_monitoring.py) - `monitoring_objects`, `forward`, `wait_for_json`, `main`
- [scripts/k8s_smoke.py](../../scripts/k8s_smoke.py) - `k`, `http`, `wait_ready`, `test_cni`, `verify_application_proxy`
- [scripts/k8s_validate.py](../../scripts/k8s_validate.py) - `matches`, `validate`, `main`
- [scripts/locust_summary.py](../../scripts/locust_summary.py) - `summarize`, `main`
- [scripts/locustfile.py](../../scripts/locustfile.py) - `LedgerSplitUser`
- [scripts/phase7_browser_backend.py](../../scripts/phase7_browser_backend.py) - `main`

## tests

- [tests/__init__.py](../../tests/__init__.py) - Package initialization.
- [tests/conftest.py](../../tests/conftest.py) - `validate_test_database`, `db_session`, `client`
- [tests/test_account_normalization.py](../../tests/test_account_normalization.py) - `test_normalize_email_strips_and_lowercases`
- [tests/test_auth.py](../../tests/test_auth.py) - `test_register_user_success`, `test_register_duplicate_email`, `test_login_success`, `test_login_wrong_password`, `test_get_profile_with_valid_token`
- [tests/test_auth_concurrency.py](../../tests/test_auth_concurrency.py) - `committed_auth_session`, `test_committed_session_visible_across_connections`, `test_simultaneous_refresh_requests`, `test_concurrent_refresh_and_logout`, `test_simultaneous_logout_requests`
- [tests/test_auth_rate_limit.py](../../tests/test_auth_rate_limit.py) - `rate_limited_client`, `assert_rate_limited`, `register_payload`, `test_login_within_limit`, `test_login_exceeding_limit`
- [tests/test_balances_api.py](../../tests/test_balances_api.py) - `test_balances_endpoint_requires_authentication`, `test_non_member_cannot_view_group_balances`, `test_group_member_can_view_correct_balances`, `test_balances_for_nonexistent_group_returns_404`, `test_group_balances_are_isolated`
- [tests/test_batch2_final.py](../../tests/test_batch2_final.py) - `test_authenticated_request_journey`, `test_request_history_alone_blocks_member_removal`, `run_blocked`, `committed_users`, `test_concurrent_group_idempotency`
- [tests/test_cache_resilience.py](../../tests/test_cache_resilience.py) - `test_cache_read_falls_back_to_none_on_redis_error`, `test_cache_write_is_best_effort_on_redis_error`, `test_cache_invalidation_is_best_effort_on_redis_error`, `real_cache_redis`, `test_real_cache_expiration`
- [tests/test_client_identity.py](../../tests/test_client_identity.py) - `make_request`, `test_client_ip_normalization`, `test_invalid_client_address`, `test_missing_client_address`, `test_spoofed_headers_are_ignored`
- [tests/test_config.py](../../tests/test_config.py) - `test_rejects_zero_token_expiration`, `test_rejects_negative_token_expiration`, `test_rejects_weak_jwt_secret`, `test_rejects_invalid_trusted_origin`, `test_accepts_valid_trusted_origins`
- [tests/test_cookies.py](../../tests/test_cookies.py) - `get_refresh_cookie`, `test_session_cookie_security`, `test_persistent_cookie`, `test_secure_cookie`, `test_clear_refresh_cookie`
- [tests/test_csrf.py](../../tests/test_csrf.py) - `make_request`, `test_trusted_origin_is_allowed`, `test_untrusted_origin_is_rejected`
- [tests/test_currency_validation.py](../../tests/test_currency_validation.py) - `test_jpy_rejects_fraction`, `test_jpy_accepts_whole_request`
- [tests/test_database.py](../../tests/test_database.py) - `test_get_db_rolls_back_on_exception`, `test_postgresql_rollback_removes_uncommitted_user`
- [tests/test_database_metrics.py](../../tests/test_database_metrics.py) - `monitored_pool`, `metric`, `test_initial_pool_size`, `test_initial_pool_is_empty`, `test_maximum_capacity`
- [tests/test_database_readiness.py](../../tests/test_database_readiness.py) - `create_collector`, `get_readiness`, `test_database_available`, `test_database_unavailable`, `test_database_query_failure`
- [tests/test_database_tracing.py](../../tests/test_database_tracing.py) - `tracing_database`, `test_database_query_span`, `test_database_parent_child_relationship`, `test_database_error_span`, `test_sensitive_sql_not_recorded`
- [tests/test_email_service.py](../../tests/test_email_service.py) - `test_password_reset_url_places_token_in_fragment`, `test_smtp_failure_is_wrapped_without_exposing_raw_exception`
- [tests/test_expense_idempotency_concurrency.py](../../tests/test_expense_idempotency_concurrency.py) - `test_concurrent_expense_retries_create_only_one_expense`
- [tests/test_expense_metadata.py](../../tests/test_expense_metadata.py) - `test_metadata_persistence_and_retry`
- [tests/test_expense_payment_concurrency.py](../../tests/test_expense_payment_concurrency.py) - `test_expense_creation_and_payment_confirmation_are_coordinated`
- [tests/test_expense_payment_rejection_lock.py](../../tests/test_expense_payment_rejection_lock.py) - `test_payment_rejection_waits_for_group_lock`
- [tests/test_expense_rollback.py](../../tests/test_expense_rollback.py) - `test_expense_creation_rolls_back_when_split_flush_fails`
- [tests/test_expenses.py](../../tests/test_expenses.py) - `test_create_expense_successfully`, `test_reject_expense_when_splits_do_not_match_total`, `test_reject_duplicate_expense_participants`, `test_outsider_cannot_create_expense`, `test_reject_expense_participant_outside_group`
- [tests/test_financial_audit.py](../../tests/test_financial_audit.py) - `capture_opening_state`, `historical_group`, `test_confirmation_records_actor_correlation_and_allocation`, `test_audit_and_allocation_roll_back_on_confirmation_failure`, `test_database_enforces_append_only`
- [tests/test_financial_documents.py](../../tests/test_financial_documents.py) - `synthetic_image`, `FixtureOCR`, `as_user`, `test_image_limits_and_ambiguous_fields`, `test_receipt_upload_ocr_review_and_atomic_expense`
- [tests/test_financial_events.py](../../tests/test_financial_events.py) - `test_transaction_rollback_does_not_consume_sequence`, `test_inbox_rollback_duplicate_and_sequence_gap`, `test_claim_expiry_and_group_order`, `test_real_broker_order_and_redelivery`, `test_event_contract_rejects_missing_or_future_version`
- [tests/test_google_auth.py](../../tests/test_google_auth.py) - `google_client_config`, `google_identity`, `google_login`, `test_google_registration`, `test_returning_google_user`
- [tests/test_google_challenge.py](../../tests/test_google_challenge.py) - `configure_google`, `mock_google`, `issue_challenge`, `submit_google`, `test_valid_challenge`
- [tests/test_google_concurrency.py](../../tests/test_google_concurrency.py) - `test_concurrent_google_registration`, `test_concurrent_different_google_subjects_same_email`
- [tests/test_google_token_verification.py](../../tests/test_google_token_verification.py) - `valid_claims`, `mock_google_verification`, `test_valid_google_credential`, `test_invalid_google_claims`, `test_google_verification_rejection`
- [tests/test_group_atomicity.py](../../tests/test_group_atomicity.py) - `new_user`, `test_group_creation_rolls_back_after_flush`, `test_expense_and_removal_serialize`
- [tests/test_group_edit_checkpoint.py](../../tests/test_group_edit_checkpoint.py) - `test_group_edit_locks_before_authorizing`
- [tests/test_group_idempotency.py](../../tests/test_group_idempotency.py) - `test_group_retry_and_conflict`
- [tests/test_group_management.py](../../tests/test_group_management.py) - `create_user`, `login`, `group_setup`, `test_create_group_with_preferences`, `test_invalid_group_preferences`
- [tests/test_groups.py](../../tests/test_groups.py) - `test_create_group_assigns_owner`, `test_list_user_groups`, `test_user_cannot_see_other_users_groups`, `test_owner_can_add_group_member`, `test_regular_member_cannot_add_group_member`
- [tests/test_inr_integration.py](../../tests/test_inr_integration.py) - `test_inr_financial_journey`
- [tests/test_k8s_deploy.py](../../tests/test_k8s_deploy.py) - `test_rollout_waits_for_both_gates`
- [tests/test_k8s_secrets.py](../../tests/test_k8s_secrets.py) - `isolated_root`, `read_values`, `test_generate_local_secrets`, `test_required_secret_keys`, `test_secret_lengths`
- [tests/test_ledger.py](../../tests/test_ledger.py) - `test_calculate_group_balances`, `test_balances_with_multiple_payers`, `test_group_without_expenses_has_zero_balances`, `test_uneven_splits_preserve_decimal_precision`, `test_group_balances_are_isolated`
- [tests/test_lifecycle.py](../../tests/test_lifecycle.py) - `test_delete_empty_group`, `test_non_owner_cannot_delete`, `test_group_with_history_cannot_be_deleted`, `test_unsettled_group_cannot_be_archived`, `test_void_expense_recalculates_balances`
- [tests/test_locust_summary.py](../../tests/test_locust_summary.py) - `test_summary_uses_aggregate_percentiles`, `test_summary_rejects_invalid_runs`
- [tests/test_login_session.py](../../tests/test_login_session.py) - `registered_user`, `test_login_creates_database_session`, `test_login_refresh_cookie`, `test_login_does_not_expose_refresh_token`, `test_login_rejects_untrusted_origin`
- [tests/test_logout_api.py](../../tests/test_logout_api.py) - `logged_in_user`, `test_logout_returns_204`, `test_logout_revokes_database_session`, `test_logout_clears_refresh_cookie`, `test_logout_prevents_refresh`
- [tests/test_main.py](../../tests/test_main.py) - `check_root`, `check_health`, `test_root`, `test_health_check`
- [tests/test_notification_reminders.py](../../tests/test_notification_reminders.py) - `scenario`, `count`, `report`, `test_request_before_48_hours`, `test_request_at_48_hours`
- [tests/test_observability.py](../../tests/test_observability.py) - `TestPayload`, `monitored_client`, `test_liveness`, `test_readiness_success`, `test_readiness_failure_and_recovery`
- [tests/test_password_recovery_api.py](../../tests/test_password_recovery_api.py) - `test_forgot_password_is_generic_for_unknown_account`, `test_forgot_password_creates_token_for_normalized_account`, `test_reset_password_api_single_use`, `test_reset_password_api_rejects_invalid_token`
- [tests/test_password_reset_concurrency.py](../../tests/test_password_reset_concurrency.py) - `committed_reset_user`, `test_simultaneous_password_reset_requests`, `test_password_reset_user_row_lock_contention`
- [tests/test_password_reset_service.py](../../tests/test_password_reset_service.py) - `reset_user`, `test_create_password_reset_token`, `test_reset_token_stored_as_hash`, `test_password_reset_token_expiration`, `test_unknown_email_returns_no_token`
- [tests/test_payment_concurrency.py](../../tests/test_payment_concurrency.py) - `test_simultaneous_confirmations_prevent_overpayment`
- [tests/test_payment_idempotency_concurrency.py](../../tests/test_payment_idempotency_concurrency.py) - `test_concurrent_payment_retries_create_only_one_payment`
- [tests/test_payment_reconciliation.py](../../tests/test_payment_reconciliation.py) - `test_payment_reconciliation_lifecycle`
- [tests/test_payment_request_concurrency.py](../../tests/test_payment_request_concurrency.py) - `test_concurrent_request_creation`
- [tests/test_payment_request_reconciliation.py](../../tests/test_payment_request_reconciliation.py) - `report`, `test_partial_full_and_retry`, `test_rejection_does_not_fulfill`, `test_reconciliation_failure_rolls_back`
- [tests/test_payment_requests.py](../../tests/test_payment_requests.py) - `request`, `test_create_list_retry_cancel`, `test_invalid_request`, `test_duplicate_and_conflicting_key`, `test_list_outsider`
- [tests/test_payment_service.py](../../tests/test_payment_service.py) - `payment_setup`, `test_create_payment_successfully`, `test_payment_group_not_found`, `test_nonmember_cannot_report_payment`, `test_recipient_must_be_group_member`
- [tests/test_payment_status_concurrency.py](../../tests/test_payment_status_concurrency.py) - `test_simultaneous_confirm_and_reject_only_one_succeeds`
- [tests/test_payments_api.py](../../tests/test_payments_api.py) - `test_report_payment_requires_authentication`, `test_group_member_can_report_payment`, `test_nonmember_cannot_report_payment`, `test_recipient_can_confirm_payment_via_api`, `test_recipient_can_reject_payment_via_api`
- [tests/test_prometheus_integration.py](../../tests/test_prometheus_integration.py) - `ExpenseInput`, `monitored_app`, `monitored_client`, `registry`, `test_successful_request_is_recorded`
- [tests/test_prometheus_metrics.py](../../tests/test_prometheus_metrics.py) - `metrics`, `test_successful_request_counter`, `test_multiple_requests_increment_counter`, `test_server_error_counter`, `test_client_error_not_counted_as_server_error`
- [tests/test_rate_limit.py](../../tests/test_rate_limit.py) - `configure_rate_limiting`, `redis_client`, `test_key_does_not_expose_email`, `test_key_does_not_expose_ip`, `test_same_identifier_produces_same_key`
- [tests/test_rate_limit_concurrency.py](../../tests/test_rate_limit_concurrency.py) - `redis_environment`, `execute_concurrent_requests`, `test_concurrent_requests_respect_limit`, `test_concurrent_allowed_counts_are_unique`, `test_blocked_requests_do_not_increment_counter`
- [tests/test_rate_limit_config.py](../../tests/test_rate_limit_config.py) - `clean_rate_limit_environment`, `test_rate_limiting_disabled_by_default`, `test_default_rate_limit_values`, `test_invalid_rate_limit_enabled`, `test_rate_limiting_requires_redis`
- [tests/test_rate_limit_dependencies.py](../../tests/test_rate_limit_dependencies.py) - `enable_rate_limiting`, `limiter`, `make_request`, `test_allowed_request`, `test_blocked_request_returns_429`
- [tests/test_rate_limit_integration.py](../../tests/test_rate_limit_integration.py) - `redis_client`, `test_real_redis_allows_requests_within_limit`, `test_real_redis_blocks_excess_requests`, `test_blocked_requests_do_not_increase_counter`, `test_counter_has_expiration`
- [tests/test_redis_client.py](../../tests/test_redis_client.py) - `reset_redis_client`, `mock_redis`, `test_client_not_initialized`, `test_disabled_redis`, `test_initialize_redis`
- [tests/test_redis_config.py](../../tests/test_redis_config.py) - `clean_redis_environment`, `test_redis_disabled_by_default`, `test_accepts_valid_redis_configuration`, `test_rejects_invalid_redis_enabled`, `test_rejects_invalid_redis_url`
- [tests/test_redis_integration.py](../../tests/test_redis_integration.py) - `real_redis`, `test_real_redis_connection`, `test_real_redis_write_read_delete`, `test_real_redis_ttl`, `test_fastapi_redis_lifecycle`
- [tests/test_refresh_api.py](../../tests/test_refresh_api.py) - `logged_in_user`, `test_refresh_success`, `test_refresh_missing_cookie`, `test_refresh_invalid_cookie`, `test_refresh_rejects_untrusted_origin`
- [tests/test_refresh_reuse.py](../../tests/test_refresh_reuse.py) - `reuse_session`, `test_reused_token_raises_dedicated_error`, `test_reuse_revokes_authentication_session`, `test_revocation_survives_rollback`, `test_replacement_token_becomes_invalid`
- [tests/test_refresh_rotation.py](../../tests/test_refresh_rotation.py) - `rotation_session`, `test_rotation_generates_new_token`, `test_rotation_marks_old_token_as_used`, `test_rotation_persists_new_token_hash`, `test_rotation_preserves_session_expiration`
- [tests/test_refresh_rotation_api.py](../../tests/test_refresh_rotation_api.py) - `login_user`, `test_refresh_replaces_cookie`, `test_refresh_invalidates_old_cookie`, `test_refresh_persists_rotated_token`, `test_refresh_preserves_session_cookie`
- [tests/test_refresh_validation.py](../../tests/test_refresh_validation.py) - `refresh_session`, `test_valid_refresh_token`, `test_invalid_refresh_token`, `test_expired_session`, `test_revoked_session`
- [tests/test_secure_trace_exporter.py](../../tests/test_secure_trace_exporter.py) - `tracing`, `test_sensitive_http_attributes_removed`, `test_passwords_tokens_and_cookies_removed`, `test_exception_details_removed`, `test_sensitive_span_name_removed`
- [tests/test_session_access_tokens.py](../../tests/test_session_access_tokens.py) - `decode_token`, `encode_token`, `get_profile`, `register_and_login`, `authenticated_session`
- [tests/test_session_revocation.py](../../tests/test_session_revocation.py) - `revocation_session`, `test_revoke_session`, `test_revocation_persists_after_rollback`, `test_revoked_token_cannot_be_validated`, `test_revoked_token_cannot_be_rotated`
- [tests/test_session_service.py](../../tests/test_session_service.py) - `session_user`, `test_create_auth_session`, `test_session_expiration`, `test_refresh_token_is_stored_as_hash`, `test_multiple_sessions_have_unique_tokens`
- [tests/test_settlements.py](../../tests/test_settlements.py) - `test_simple_debt_settlement`, `test_multiple_creditors_and_debtors`, `test_zero_balances_require_no_settlements`, `test_unbalanced_ledger_is_rejected`
- [tests/test_settlements_api.py](../../tests/test_settlements_api.py) - `test_settlements_requires_authentication`, `test_nonmember_cannot_view_settlements`, `test_nonexistent_group_settlements`, `test_group_without_expenses_has_no_settlements`, `test_settlements_for_real_expense`
- [tests/test_tracing_integration.py](../../tests/test_tracing_integration.py) - `traced_client`, `test_http_trace_generated`, `test_http_sensitive_data_removed`, `test_http_exception_data_removed`, `test_request_id_correlation`
- [tests/test_trusted_proxy.py](../../tests/test_trusted_proxy.py) - `proxy_client`, `test_forwarding_headers_cannot_authenticate_direct_access`, `test_authenticated_proxy_uses_only_normalized_assertion`, `test_proxy_rejects_ambiguous_addresses`, `test_proxy_rejects_wrong_and_duplicate_credentials`
- [tests/test_worker_health.py](../../tests/test_worker_health.py) - `test_worker_writes_heartbeat`, `test_worker_heartbeat_disabled`, `test_worker_heartbeat_updated`, `test_missing_heartbeat_is_unhealthy`, `test_stale_heartbeat_is_unhealthy`
- [tests/test_worker_lifecycle.py](../../tests/test_worker_lifecycle.py) - `test_worker_scrape_reports_heartbeat_without_labels`, `test_worker_initially_running`, `test_worker_stop_requested`, `test_worker_repeated_stop_is_safe`, `test_worker_wait_without_stop`
