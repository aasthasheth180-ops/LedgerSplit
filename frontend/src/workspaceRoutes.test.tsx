import { Suspense } from "react";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import { ThemeProvider } from "./context/ThemeContext";
import { workspaceRoutes } from "./workspaceRoutes";

vi.mock("./context/AuthContext", () => import("../preview/mockAuth"));
vi.mock("./hooks/useApi", () => import("../preview/mockApi"));
vi.mock("./components/background/WavyBackground", () => ({ default: () => null }));
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("opens the original workspace pages and selects only the matching sidebar entry", async () => {
  vi.stubGlobal("matchMedia", () => ({
    matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn(),
  }));
  render(<MemoryRouter initialEntries={["/financial-documents"]}>
    <ThemeProvider><Suspense fallback={null}><Routes>
      {workspaceRoutes.map(route => <Route key={route.path} {...route} />)}
    </Routes></Suspense></ThemeProvider>
  </MemoryRouter>);

  await screen.findByRole(
    "heading",
    { name: "Receipts and payment evidence", level: 1 },
    { timeout: 10000 }
  );
  const sidebar = () => within(screen.getByRole("complementary", { name: "Main navigation" }));
  const verifyActive = (label: string) => {
    expect(sidebar().getAllByRole("link", { current: "page" }).map(link => link.textContent)).toEqual([label]);
  };
  verifyActive("Receipts and evidence");

  for (const [label, path, heading] of [
    ["Balances & Settlements", "/balances", "Balances & Settlements"],
    ["Expenses", "/expenses", "Expenses Overview"],
    ["Payment Requests", "/payment-requests", "Payment Requests"],
    ["Groups", "/groups", "Your Groups"],
    ["Settings", "/settings", "Settings"],
    ["Financial history", "/financial-history", "Financial history"],
    ["Receipts and evidence", "/financial-documents", "Receipts and payment evidence"],
  ]) {
    const open = screen.queryByRole("button", { name: "Open navigation" });
    if (open) fireEvent.click(open);
    const link = sidebar().getByRole("link", { name: label });
    expect(link.getAttribute("href")).toBe(path);
    fireEvent.click(link);
    await screen.findByRole("heading", { name: heading, level: 1 }, { timeout: 10000 });
    verifyActive(label);
  }
}, 30000);
