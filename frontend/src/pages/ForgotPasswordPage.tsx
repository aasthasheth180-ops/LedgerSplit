import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import AuthLayout from "../components/auth/AuthLayout";
import { apiRequest } from "../lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsLoading(true);
    setMessage("");
    setError("");

    try {
      const result = await apiRequest<{ message: string }>(
        "/auth/forgot-password",
        {
          method: "POST",
          body: JSON.stringify({ email }),
        },
      );
      setMessage(result.message);
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Unable to process this request.",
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
            Forgot your password?
          </h1>
          <p className="mt-2 text-sm leading-6 text-[#656a65] dark:text-[#b5c4b8]">
            Enter your email and we will send reset instructions if an eligible account exists.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label htmlFor="forgot-email" className="mb-2 block text-xs font-semibold uppercase tracking-wider">
              Email address
            </label>
            <input
              id="forgot-email"
              type="email"
              autoComplete="email"
              required
              value={email}
              disabled={isLoading}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="you@example.com"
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
            {isLoading ? "Sending..." : "Send reset instructions"}
          </button>
        </form>

        <div className="mt-8 text-center text-sm">
          <Link to="/login" className="font-semibold text-[#4a7856] hover:underline dark:text-[#a4d6ae]">
            Back to sign in
          </Link>
        </div>
      </div>
    </AuthLayout>
  );
}
