import { useCallback, useState, type PropsWithChildren } from "react";
import { AlertTriangle, CheckCircle2, Info, X } from "lucide-react";
import { cn } from "../../lib/utils";
import { ToastContext, type ToastItem } from "./toastContext";

export function ToastProvider({ children }: PropsWithChildren) {
  const [items, setItems] = useState<ToastItem[]>([]);

  const push = useCallback((toast: Omit<ToastItem, "id">) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setItems((prev) => [...prev.slice(-3), { ...toast, id }]);
    window.setTimeout(() => {
      setItems((prev) => prev.filter((item) => item.id !== id));
    }, 4200);
  }, []);

  return (
    <ToastContext.Provider value={{ push }}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed bottom-4 right-4 z-50 flex w-full max-w-sm flex-col gap-2 px-4 sm:px-0"
      >
        {items.map((item) => (
          <div
            key={item.id}
            role="status"
            className={cn(
              "pointer-events-auto flex items-start gap-2.5 rounded-lg border bg-surface px-3.5 py-2.5 shadow-lg",
              item.tone === "success" && "border-emerald-500/40",
              item.tone === "error" && "border-red-500/40",
              item.tone === "info" && "border-sky-500/40",
            )}
          >
            {item.tone === "success" && <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-tone-success" />}
            {item.tone === "error" && <AlertTriangle className="mt-0.5 size-4 shrink-0 text-tone-danger" />}
            {item.tone === "info" && <Info className="mt-0.5 size-4 shrink-0 text-tone-info" />}
            <div className="min-w-0 flex-1 text-xs">
              <div className="font-medium text-ink-primary">{item.title}</div>
              {item.detail && <div className="mt-0.5 break-words text-ink-secondary">{item.detail}</div>}
            </div>
            <button
              type="button"
              onClick={() => setItems((prev) => prev.filter((x) => x.id !== item.id))}
              aria-label="Dismiss notification"
              className="rounded p-0.5 text-ink-muted hover:bg-surface-secondary hover:text-ink-primary"
            >
              <X className="size-3.5" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}
