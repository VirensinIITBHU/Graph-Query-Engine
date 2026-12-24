"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useReducer, type ReactNode } from "react";
import { api } from "./api";
import { appReducer, initialAppState, type AppState, type Tab } from "./app-state";

interface AppContextValue extends AppState {
  openTab: (tab: Tab) => void;
  showInGraph: (ids: string[]) => void;
  highlight: (ids: string[]) => void;
  clearHighlight: () => void;
  selectNode: (id: string | null) => void;
  checkForNewData: () => void;
}

const POLL_MS = 10_000;

const AppContext = createContext<AppContextValue | null>(null);

export function AppStateProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(appReducer, initialAppState);

  const openTab = useCallback((tab: Tab) => dispatch({ type: "tab", tab }), []);
  const showInGraph = useCallback((ids: string[]) => dispatch({ type: "showInGraph", ids }), []);
  const highlight = useCallback((ids: string[]) => dispatch({ type: "highlight", ids }), []);
  const clearHighlight = useCallback(() => dispatch({ type: "clearHighlight" }), []);
  const selectNode = useCallback((id: string | null) => dispatch({ type: "select", id }), []);

  const checkForNewData = useCallback(() => {
    api
      .revision()
      .then(({ revision }) => dispatch({ type: "revision", revision }))
      .catch(() => {}); // StatusBanner already reports an unreachable backend
  }, []);

  // Data can also arrive from another tab or system, so look for changes regularly.
  useEffect(() => {
    checkForNewData();
    const timer = setInterval(() => !document.hidden && checkForNewData(), POLL_MS);
    return () => clearInterval(timer);
  }, [checkForNewData]);

  const value = useMemo(
    () => ({ ...state, openTab, showInGraph, highlight, clearHighlight, selectNode, checkForNewData }),
    [state, openTab, showInGraph, highlight, clearHighlight, selectNode, checkForNewData],
  );
  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useAppState(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useAppState must be used inside AppStateProvider");
  return ctx;
}
