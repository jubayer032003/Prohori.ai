import type { PropsWithChildren, ReactNode } from "react";

export function Panel({ title, aside, children }: PropsWithChildren<{ title: string; aside?: ReactNode }>) {
  return (
    <section className="rounded-xl border border-slate-800 bg-surface-900/80 shadow-2xl shadow-black/10">
      <header className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
        <h2 className="text-sm font-semibold text-slate-100">{title}</h2>
        {aside}
      </header>
      <div className="p-5">{children}</div>
    </section>
  );
}
