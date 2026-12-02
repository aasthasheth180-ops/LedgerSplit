import { useEffect, useState, type FormEvent } from "react";
import { Link, useLocation } from "react-router-dom";

import AuthLayout from "../components/auth/AuthLayout";
import { apiRequest } from "../lib/api";

export default function ResetPasswordPage() {
  const location = useLocation();
  const [token] = useState(
    () => new URLSearchParams(location.hash.slice(1)).get("token") ?? "",
  );
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (location.hash) {
      window.history.replaceState(
        window.history.state,
        "",
        `${location.pathname}${location.search}`,
      );
    }
  }, [location.hash, location.pathname, location.search]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setMessage("");

    if (password !== confirmation) {
      setError("Passwords do not match.");
      return;
    }

    setIsLoading(true);
    try {
      const result = await apiRequest<{ message: string }>(
        "/auth/reset-password",
        {
          method: "POST",
          body: JSON.stringify({
            token,
            new_password: password,
          }),
        },
      );
      setMessage(result.message);
      setPassword("");
      setConfirmation("");
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Unable to reset your password.",
      );
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <AuthLayout>
      <div className="w-full text-[#1f2421] dark:text-[#edf3ed]">
        <div className="mb-7">
          <h1 className="text-[28px] font-bold tracking-tight">
            Set a new password
          </h1>
          <p className="mt-2 text-sm leading-6 text-[#656a65] dark:text-[#b5c4b8]">
            Choose a strong password you have not used before.
          </p>
        </div>

        {!token ? (
          <div role="alert" className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-[#442c2c] dark:text-[#ffb4b4]">
            This reset link is missing or incomplete.
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label htmlFor="reset-password" className="mb-2 block text-xs font-semibold uppercase tracking-wider">
                New password
              </label>
              <input
                id="reset-password"
                type="password"
                autoComplete="new-password"
                minLength={12}
                maxLength={128}
                required
                value={password}
                disabled={isLoading}
                onChange={(event) => setPassword(event.target.value)}
                className="w-full rounded-xl border border-[#dce5dc] bg-white/85 px-4 py-3 text-sm outline-none transition focus:border-[#4a7856] focus:ring-2 focus:ring-[#4a7856]/20 dark:border-[#35483b] dark:bg-[#242e27]"
              />
            </div>
            <div>
              <label htmlFor="reset-confirmation" className="mb-2 block text-xs font-semibold uppercase tracking-wider">
                Confirm password
              </label>
              <input
                id="reset-confirmation"
                type="password"
                autoComplete="new-password"
                minLength={12}
                maxLength={128}
                required
                value={confirmation}
                disabled={isLoading}
                onChange={(event) => setConfirmation(event.target.value)}
                className="w-full rounded-xl border border-[#dce5dc] bg-white/85 px-4 py-3 text-sm outline-none transition focus:border-[#4a7856] focus:ring-2 focus:ring-[#4a7856]/20 dark:border-[#35483b] dark:bg-[#242e27]"
              />
            </div>

            {message && (
              <div role="status" className="rounded-xl bg-emerald-50 px-4 py-3 text-sm text-emerald-800 dark:bg-[#203127] dark:text-[#bde0c6]">
                {message}
              </div>
            )}
            {error && (
              <div role="alert" className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-[#442c2c] dark:text-[#ffb4b4]">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={isLoading}
              className="w-full rounded-xl bg-[#4a7856] px-5 py-3.5 text-sm font-bold text-white transition hover:bg-[#365940] disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isLoading ? "Resetting..." : "Reset password"}
            </button>
          </form>
        )}

        <div className="mt-8 text-center text-sm">
          <Link to="/login" className="font-semibold text-[#4a7856] hover:underline dark:text-[#a4d6ae]">
            Back to sign in
          </Link>
        </div>
      </div>
    </AuthLayout>
  );
}
