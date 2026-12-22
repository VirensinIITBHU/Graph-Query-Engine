"use client";

import { createContext, useCallback, useContext, useMemo, useReducer, type ReactNode } from "react";
import { appReducer, initialAppState, type AppState, type Tab } from "./app-state";

interface AppContextValue extends AppState {
  openTab: (tab: Tab) => void;
  showInGraph: (ids: string[]) => void;
  highlight: (ids: string[]) => void;
  clearHighlight: () => void;
  selectNode: (id: string | null) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppStateProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(appReducer, initialAppState);

  const openTab = useCallback((tab: Tab) => dispatch({ type: "tab", tab }), []);
  const showInGraph = useCallback((ids: string[]) => dispatch({ type: "showInGraph", ids }), []);
  const highlight = useCallback((ids: string[]) => dispatch({ type: "highlight", ids }), []);
  const clearHighlight = useCallback(() => dispatch({ type: "clearHighlight" }), []);
  const selectNode = useCallback((id: string | null) => dispatch({ type: "select", id }), []);

  const value = useMemo(
    () => ({ ...state, openTab, showInGraph, highlight, clearHighlight, selectNode }),
    [state, openTab, showInGraph, highlight, clearHighlight, selectNode],
  );
  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useAppState(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useAppState must be used inside AppStateProvider");
  return ctx;
}
