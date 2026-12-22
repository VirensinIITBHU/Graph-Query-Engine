// Pure helpers for chat sessions. Storage (localStorage) is handled by the component.
import type { ChatMessage, ChatSession } from "./types";

export const MAX_TITLE_LENGTH = 40;

export function newSession(now: number = Date.now()): ChatSession {
  return {
    id: `s-${now}-${Math.random().toString(36).slice(2, 8)}`,
    title: "New chat",
    messages: [],
    updatedAt: now,
  };
}

/** Title for a session: the first question, trimmed to a readable length. */
export function titleFrom(question: string): string {
  const clean = question.replace(/\s+/g, " ").trim();
  return clean.length > MAX_TITLE_LENGTH ? `${clean.slice(0, MAX_TITLE_LENGTH - 1)}…` : clean;
}

export function appendMessage(
  sessions: ChatSession[],
  sessionId: string,
  message: ChatMessage,
  now: number = Date.now(),
): ChatSession[] {
  return sessions.map((s) => {
    if (s.id !== sessionId) return s;
    const isFirstUserMessage = message.role === "user" && s.messages.length === 0;
    return {
      ...s,
      title: isFirstUserMessage ? titleFrom(message.text) : s.title,
      messages: [...s.messages, message],
      updatedAt: now,
    };
  });
}

/** Newest activity first. */
export function sortSessions(sessions: ChatSession[]): ChatSession[] {
  return [...sessions].sort((a, b) => b.updatedAt - a.updatedAt);
}

/** Parses stored sessions defensively: a corrupt value must not break the page. */
export function parseStoredSessions(raw: string | null): ChatSession[] {
  if (!raw) return [];
  try {
    const data = JSON.parse(raw);
    if (!Array.isArray(data)) return [];
    return data.filter(
      (s): s is ChatSession =>
        typeof s?.id === "string" && typeof s?.title === "string" && Array.isArray(s?.messages),
    );
  } catch {
    return [];
  }
}
