import { createContext, useContext } from "react";

export interface OperatorAuthContextValue {
  token: string;
  setToken: (next: string) => void;
  clearToken: () => void;
}

export const OperatorAuthContext = createContext<OperatorAuthContextValue>({
  token: "",
  setToken: () => undefined,
  clearToken: () => undefined,
});

export function useOperatorAuth() {
  return useContext(OperatorAuthContext);
}
