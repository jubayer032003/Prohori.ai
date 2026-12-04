import { useState, type PropsWithChildren } from "react";
import { OperatorAuthContext, useOperatorAuth } from "./operatorAuthContext";

const STORAGE_KEY = "prohori_operator_token";

export function OperatorAuthProvider({ children }: PropsWithChildren) {
  const [token, setTokenState] = useState<string>(() => {
    try {
      return window.sessionStorage.getItem(STORAGE_KEY) ?? "";
    } catch {
      return "";
    }
  });

  function setToken(next: string) {
    setTokenState(next);
    try {
      if (next) {
        window.sessionStorage.setItem(STORAGE_KEY, next);
      } else {
        window.sessionStorage.removeItem(STORAGE_KEY);
      }
    } catch {
      // Ignore sessionStorage restrictions
    }
  }

  function clearToken() {
    setToken("");
  }

  return (
    <OperatorAuthContext.Provider value={{ token, setToken, clearToken }}>
      {children}
    </OperatorAuthContext.Provider>
  );
}

export function OperatorTokenBar({ compact = false }: { compact?: boolean }) {
  const { token, setToken, clearToken } = useOperatorAuth();
  const [draft, setDraft] = useState(token);

  return (
    <div className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs">
      <span className="font-medium text-slate-300">
        {compact ? "Operator token" : "Development operator token"}
      </span>
      <input
        aria-label="Operator token"
        type="password"
        autoComplete="off"
        placeholder="Paste local operator token"
        className="w-56 rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200"
        value={draft}
        onChange={(e) => {
          setDraft(e.target.value);
          setToken(e.target.value);
        }}
      />
      {token ? (
        <>
          <span className="rounded bg-emerald-500/15 px-2 py-1 text-emerald-300">Unlocked</span>
          <button
            type="button"
            onClick={() => {
              setDraft("");
              clearToken();
            }}
            className="rounded border border-slate-700 px-2 py-1 text-slate-400 hover:text-white"
          >
            Clear
          </button>
        </>
      ) : (
        <span className="rounded bg-amber-500/15 px-2 py-1 text-amber-300">
          Required for launches &amp; approvals
        </span>
      )}
    </div>
  );
}
