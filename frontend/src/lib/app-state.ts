// Shared UI state: the open tab, which nodes the last answer highlighted, and which record is selected.
// Kept as a pure reducer so it can be tested without React.

export type Tab = "overview" | "network";

export interface AppState {
  tab: Tab;
  highlightedIds: string[];
  selectedId: string | null;
  revision: string | null; // the data version last seen on the server
  dataVersion: number; // goes up when that changes, so views know to load again
}

export type AppAction =
  | { type: "tab"; tab: Tab }
  | { type: "highlight"; ids: string[] }
  | { type: "showInGraph"; ids: string[] }
  | { type: "clearHighlight" }
  | { type: "revision"; revision: string }
  | { type: "select"; id: string | null };

export const initialAppState: AppState = {
  tab: "overview",
  highlightedIds: [],
  selectedId: null,
  revision: null,
  dataVersion: 0,
};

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
    case "revision":
      if (state.revision === action.revision) return state;
      // The first one seen only sets the starting point: the views have just loaded.
      return {
        ...state,
        revision: action.revision,
        dataVersion: state.dataVersion + (state.revision === null ? 0 : 1),
      };
    default:
      return state;
  }
}
