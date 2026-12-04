import { lazy } from "react";

const FinancialDocumentsPage = lazy(() => import("./pages/FinancialDocumentsPage"));
const FinancialAuditPage = lazy(() => import("./pages/FinancialAuditPage"));
const ExpensesPage = lazy(() => import("./pages/ExpensesPage"));
const AddExpensePage = lazy(() => import("./pages/AddExpensePage"));
const GroupsPage = lazy(() => import("./pages/GroupsPage"));
const CreateGroupPage = lazy(() => import("./pages/CreateGroupPage"));
const BalancesPage = lazy(() => import("./pages/BalancesPage"));
const PaymentRequestsPage = lazy(() => import("./pages/PaymentRequestsPage"));
const CreatePaymentRequestPage = lazy(
  () => import("./pages/CreatePaymentRequestPage")
);
const SettingsPage = lazy(() => import("./pages/SettingsPage"));

export const workspaceRoutes = [
  { path: "/expenses", element: <ExpensesPage /> },
  { path: "/financial-documents", element: <FinancialDocumentsPage /> },
  { path: "/financial-history", element: <FinancialAuditPage /> },
  { path: "/expenses/add", element: <AddExpensePage /> },
  { path: "/groups", element: <GroupsPage /> },
  { path: "/groups/new", element: <CreateGroupPage /> },
  { path: "/balances", element: <BalancesPage /> },
  { path: "/payment-requests", element: <PaymentRequestsPage /> },
  { path: "/payment-requests/new", element: <CreatePaymentRequestPage /> },
  { path: "/settings", element: <SettingsPage /> },
];
