import { createRoot } from "react-dom/client";
import { HashRouter, Link, Navigate, Route, Routes } from "react-router-dom";
import { ThemeProvider, useTheme } from "../src/context/ThemeContext";
import { Suspense } from "react";
import { workspaceRoutes } from "../src/workspaceRoutes";
import "../src/index.css";

export function Preview() {
  const { resolvedTheme, setTheme } = useTheme();
  return <>
    <nav aria-label="Preview controls" className="flex flex-wrap items-center gap-4 bg-[#304236] px-4 py-2 text-sm text-white">
      <strong>Synthetic preview</strong>
      <Link className="underline" to="/financial-documents">Receipts</Link>
      <Link className="underline" to="/financial-history">Financial history</Link>
      <button className="rounded border px-2 py-1" type="button" onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}>Toggle theme</button>
    </nav>
    <Suspense fallback={<p role="status">Loading preview?</p>}>
      <Routes>
        {workspaceRoutes.map(route => <Route key={route.path} {...route} />)}
        <Route index element={<Navigate to="/financial-documents" replace />} />
        <Route path="*" element={<p>Page unavailable in the synthetic preview.</p>} />
      </Routes>
    </Suspense>
  </>;
}

createRoot(document.getElementById("root")!).render(<HashRouter><ThemeProvider><Preview /></ThemeProvider></HashRouter>);
