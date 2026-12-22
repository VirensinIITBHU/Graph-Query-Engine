"use client";

import { createContext, useCallback, useContext, useMemo, useReducer, type ReactNode } from "react";
import { appReducer, initialAppState, type AppState } from "./app-state";

interface AppContextValue extends AppState {
  highlight: (ids: string[]) => void;
  clearHighlight: () => void;
  selectNode: (id: string | null) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppStateProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(appReducer, initialAppState);

  const highlight = useCallback((ids: string[]) => dispatch({ type: "highlight", ids }), []);
  const clearHighlight = useCallback(() => dispatch({ type: "clearHighlight" }), []);
  const selectNode = useCallback((id: string | null) => dispatch({ type: "select", id }), []);

  const value = useMemo(
    () => ({ ...state, highlight, clearHighlight, selectNode }),
    [state, highlight, clearHighlight, selectNode],
  );
  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useAppState(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useAppState must be used inside AppStateProvider");
  return ctx;
}
