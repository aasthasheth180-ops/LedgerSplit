import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import type { ReactNode } from "react";

import ForgotPasswordPage from "./ForgotPasswordPage";
import ResetPasswordPage from "./ResetPasswordPage";
import { apiRequest } from "../lib/api";

vi.mock("../components/auth/AuthLayout", () => ({
  default: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));

vi.mock("../lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../lib/api")>();
  return {
    ...actual,
    apiRequest: vi.fn(),
  };
});

const mockApi = vi.mocked(apiRequest);

describe("Password recovery pages", () => {
  beforeEach(() => {
    mockApi.mockReset();
  });

  afterEach(cleanup);

  it("submits the forgot-password request and shows the generic result", async () => {
    mockApi.mockResolvedValue({
      message: "If an eligible account exists for that email, password reset instructions have been sent.",
    });

    render(
      <MemoryRouter initialEntries={["/forgot-password"]}>
        <ForgotPasswordPage />
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "user@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send reset instructions" }));

    expect(await screen.findByRole("status")).toBeTruthy();
    expect(mockApi).toHaveBeenCalledWith(
      "/auth/forgot-password",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("rejects mismatched reset passwords", () => {
    render(
      <MemoryRouter initialEntries={["/reset-password#token=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"]}>
        <ResetPasswordPage />
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "NewPassword123!" },
    });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "DifferentPassword123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Reset password" }));

    expect(screen.getByRole("alert").textContent).toContain("Passwords do not match");
    expect(mockApi).not.toHaveBeenCalled();
  });

  it("submits a reset token and new password", async () => {
    mockApi.mockResolvedValue({
      message: "Your password has been reset. Please sign in again.",
    });

    render(
      <MemoryRouter initialEntries={["/reset-password#token=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"]}>
        <Routes>
          <Route path="/reset-password" element={<ResetPasswordPage />} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "NewPassword123!" },
    });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "NewPassword123!" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Reset password" }));

    expect(await screen.findByRole("status")).toBeTruthy();
    expect(mockApi).toHaveBeenCalledWith(
      "/auth/reset-password",
      expect.objectContaining({ method: "POST" }),
    );
  });
});
