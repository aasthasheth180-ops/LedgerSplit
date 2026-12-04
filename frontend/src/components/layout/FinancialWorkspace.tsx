import { useState, type ReactNode } from "react";
import AppHeader from "./AppHeader";
import AppSidebar from "./AppSidebar";
import WavyBackground from "../background/WavyBackground";

export const fieldClass = "w-full min-w-0 rounded-xl border border-[#dce7db] bg-[#f7f9f6] px-3 py-2.5 text-sm outline-none focus-visible:ring-2 focus-visible:ring-[#4a7856] dark:border-[#35483b] dark:bg-[#232b25]";
export const cardClass = "min-w-0 rounded-2xl border border-[#e2e8df] bg-white p-5 shadow-sm dark:border-[#35483b] dark:bg-[#1b201d] sm:p-6";
export const actionClass = "inline-flex items-center justify-center rounded-xl bg-[#406b4c] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#325f3f] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#4a7856] disabled:opacity-50 dark:bg-[#a4d5af] dark:text-[#203b29] dark:hover:bg-[#c4e4ca]";
export const mutedClass = "text-sm text-[#566b59] dark:text-[#b9cbbd]";

export function WorkspaceSkeleton({ label }: { label: string }) {
  return <div className={cardClass} role="status">
    <span className="sr-only">{label}</span>
    <div aria-hidden="true" className="space-y-4 motion-safe:animate-pulse">
      <div className="h-5 w-40 rounded bg-[#e3efe5] dark:bg-[#35483b]" />
      <div className="h-10 rounded-xl bg-[#eef4ef] dark:bg-[#232b25]" />
      <div className="h-10 rounded-xl bg-[#eef4ef] dark:bg-[#232b25]" />
    </div>
  </div>;
}

export default function FinancialWorkspace({ title, description, icon, children }: {
  title: string; description: string; icon: ReactNode; children: ReactNode;
}) {
  const [drawer, setDrawer] = useState(false);
  return <div className="relative isolate min-h-screen bg-[#f9f8f6] text-[#22352a] dark:bg-[#141715] dark:text-[#f3f5f2] lg:grid lg:grid-cols-[16rem_minmax(0,1fr)]" style={{ fontFamily: '"Plus Jakarta Sans", system-ui, sans-serif' }}>
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 -z-10 opacity-40 dark:opacity-70"><WavyBackground /></div>
    <AppSidebar desktopExpanded open={drawer} onClose={() => setDrawer(false)} />
    <div className="min-w-0">
    <AppHeader desktopSidebar sidebarOpen={drawer} onMenuClick={() => setDrawer(true)} />
    <main className="mx-auto max-w-[1450px] space-y-5 px-4 pb-12 pt-6 sm:px-8 sm:pt-8">
      <header className="flex items-start gap-4">
        <div aria-hidden="true" className="grid size-12 shrink-0 place-items-center rounded-2xl bg-[#e3efe5] text-[#325f3f] dark:bg-[#304236] dark:text-[#a4d5af]">{icon}</div>
        <div><h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{title}</h1>
          <p className={`mt-1 max-w-prose ${mutedClass}`}>{description}</p></div>
      </header>
      {children}
    </main>
    </div>
  </div>;
}
