
import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";

import { AuthProvider } from "./context/AuthContext";
import { workspaceRoutes } from "./workspaceRoutes";
import ProtectedRoute from "./components/auth/ProtectedRoute";

const LandingPage = lazy(() => import("./pages/LandingPage"));
const LoginPage = lazy(() => import("./pages/LoginPage"));
const RegisterPage = lazy(() => import("./pages/RegisterPage"));
const ForgotPasswordPage = lazy(() => import("./pages/ForgotPasswordPage"));
const ResetPasswordPage = lazy(() => import("./pages/ResetPasswordPage"));
const FAQPage = lazy(() => import("./pages/FAQPage"));

function PageLoader() {
  return (
    <div
      role="status"
      className="flex min-h-screen items-center justify-center bg-[#f9f8f6] text-[#4a7856] dark:bg-[#141715] dark:text-[#a1d5ae]"
    >
      <div className="flex flex-col items-center gap-4">
        <div
          aria-hidden="true"
          className="size-10 animate-spin rounded-full border-4 border-current border-r-transparent motion-reduce:animate-none"
        />
        <span className="text-sm font-medium">
          Loading LedgerSplit...
        </span>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Suspense fallback={<PageLoader />}>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/reset-password" element={<ResetPasswordPage />} />
            <Route path="/faq" element={<FAQPage />} />

            <Route element={<ProtectedRoute />}>
              {workspaceRoutes.map(route => <Route key={route.path} {...route} />)}
            </Route>
          </Routes>
        </Suspense>
      </AuthProvider>
    </BrowserRouter>
  );
}
