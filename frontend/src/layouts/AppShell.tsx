import type { PropsWithChildren } from "react";

const navigation = [
  "Overview",
  "Service Mesh",
  "Audit History",
  "Scenario Lab",
  "Settings",
];

export function AppShell({ children }: PropsWithChildren) {
  return (
    <div className="min-h-screen bg-surface-950 text-slate-300">
      <aside className="fixed inset-y-0 hidden w-64 border-r border-slate-800 bg-surface-900 lg:block">
        <div className="border-b border-slate-800 px-6 py-6">
          <div className="flex items-center gap-3">
            <span className="grid size-9 place-items-center rounded-lg border border-emerald-500/30 bg-emerald-500/10 font-bold text-emerald-300">P</span>
            <div>
              <div className="font-semibold tracking-[0.12em] text-white">PROHORI.AI</div>
              <div className="text-[10px] uppercase tracking-[0.18em] text-emerald-400">Observe · Reason · Protect</div>
            </div>
          </div>
        </div>
        <nav className="space-y-1 p-3">
          {navigation.map((item, index) => (
            <div
              key={item}
              className={`flex items-center justify-between rounded-md px-3 py-2.5 text-sm ${index === 0 ? "bg-slate-800 text-white" : "text-slate-500"}`}
            >
              {item}
              {index > 0 && <span className="text-[9px] uppercase text-slate-600">Later</span>}
            </div>
          ))}
          <a href="#reliability" className="block rounded-md px-3 py-2.5 text-sm text-emerald-300">Reliability</a>
          <a href="#investigations" className="block rounded-md px-3 py-2.5 text-sm text-emerald-300">Investigations</a>
          <a href="#agent" className="block rounded-md px-3 py-2.5 text-sm text-emerald-300">AI Agent</a>
          <a href="#safety" className="block rounded-md px-3 py-2.5 text-sm text-emerald-300">Operational safety</a>
          <a href="#platform" className="block rounded-md px-3 py-2.5 text-sm text-emerald-300">Platform health</a>
          <a href="#remediation" className="block rounded-md px-3 py-2.5 text-sm text-emerald-300">Remediation</a>
        </nav>
      </aside>
      <main className="lg:pl-64">
        <header className="flex min-h-16 items-center justify-between border-b border-slate-800 px-5 lg:px-8">
          <div className="text-xs uppercase tracking-[0.14em] text-slate-500">Kolapata Pay · Engineering Foundation</div>
        </header>
        <div className="mx-auto max-w-7xl p-5 lg:p-8">{children}</div>
      </main>
    </div>
  );
}
