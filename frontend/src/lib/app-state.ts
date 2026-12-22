// Shared UI state: which nodes the last answer highlighted, and which node is selected.
// Kept as a pure reducer so it can be tested without React.

export interface AppState {
  highlightedIds: string[];
  selectedId: string | null;
}

export type AppAction =
  | { type: "highlight"; ids: string[] }
  | { type: "clearHighlight" }
  | { type: "select"; id: string | null };

export const initialAppState: AppState = { highlightedIds: [], selectedId: null };

export function appReducer(state: AppState, action: AppAction): AppState {
  switch (action.type) {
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
