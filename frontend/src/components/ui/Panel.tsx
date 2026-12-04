import type { PropsWithChildren, ReactNode } from "react";
import { cn } from "../../lib/utils";

export function Panel({
  title,
  subtitle,
  aside,
  dense = false,
  className,
  children,
}: PropsWithChildren<{
  title: ReactNode;
  subtitle?: string;
  aside?: ReactNode;
  dense?: boolean;
  className?: string;
}>) {
  return (
    <section
      className={cn(
        "rounded-lg border border-border-subtle bg-surface shadow-sm",
        className,
      )}
    >
      <header
        className={cn(
          "flex flex-wrap items-center justify-between gap-2 border-b border-border-subtle",
          dense ? "px-4 py-2.5" : "px-5 py-3.5",
        )}
      >
        <div className="min-w-0">
          <h2 className="text-sm font-semibold tracking-tight text-ink-primary">{title}</h2>
          {subtitle && <p className="mt-0.5 text-xs text-ink-secondary">{subtitle}</p>}
        </div>
        {aside && <div className="flex flex-wrap items-center gap-2">{aside}</div>}
      </header>
      <div className={dense ? "p-4" : "p-5"}>{children}</div>
    </section>
  );
}
