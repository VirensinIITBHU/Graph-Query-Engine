// Shared UI state: the open tab, which nodes the last answer highlighted, and which record is selected.
// Kept as a pure reducer so it can be tested without React.

export type Tab = "overview" | "network";

export interface AppState {
  tab: Tab;
  highlightedIds: string[];
  selectedId: string | null;
}

export type AppAction =
  | { type: "tab"; tab: Tab }
  | { type: "highlight"; ids: string[] }
  | { type: "showInGraph"; ids: string[] }
  | { type: "clearHighlight" }
  | { type: "select"; id: string | null };

export const initialAppState: AppState = { tab: "overview", highlightedIds: [], selectedId: null };

export function appReducer(state: AppState, action: AppAction): AppState {
  switch (action.type) {
    case "tab":
      return state.tab === action.tab ? state : { ...state, tab: action.tab };
    case "showInGraph":
      // Close any open record too, so its panel does not cover the answer.
      return { ...state, tab: "network", selectedId: null, highlightedIds: [...new Set(action.ids)] };
    case "highlight":
      return { ...state, highlightedIds: [...new Set(action.ids)] };
    case "clearHighlight":
      return state.highlightedIds.length === 0 ? state : { ...state, highlightedIds: [] };
    case "select":
      return state.selectedId === action.id ? state : { ...state, selectedId: action.id };
    default:
      return state;
  }
}
