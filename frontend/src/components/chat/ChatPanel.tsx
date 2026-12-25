"use client";

import { useEffect, useRef, useState } from "react";
import { History, Mic, MicOff, Plus, Send, Trash2 } from "lucide-react";
import { api, describeError } from "@/lib/api";
import { useAppState } from "@/lib/app-context";
import {
  appendMessage,
  newSession,
  parseStoredSessions,
  sortSessions,
} from "@/lib/chat-sessions";
import type { AnswerStep, ChatMessage, ChatSession } from "@/lib/types";
import LiveSteps from "./LiveSteps";
import MessageBubble from "./MessageBubble";
import SuggestedQuestions from "./SuggestedQuestions";

const STORAGE_KEY = "chat_sessions_v2";
const MAX_STORED_SESSIONS = 30;

// Minimal typings for the browser's speech recognition (not in the standard DOM typings).
interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

function speechConstructor(): (new () => SpeechRecognitionLike) | null {
  const w = window as unknown as {
    SpeechRecognition?: new () => SpeechRecognitionLike;
    webkitSpeechRecognition?: new () => SpeechRecognitionLike;
  };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

const uid = () => `m-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;

export default function ChatPanel() {
  const { selectedId, highlight, clearHighlight } = useAppState();
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [input, setInput] = useState("");
  const [steps, setSteps] = useState<AnswerStep[]>([]); // empty when no question is running
  const pending = steps.length > 0;
  const [historyOpen, setHistoryOpen] = useState(false);
  const [voiceLang, setVoiceLang] = useState<"en-IN" | "hi-IN">("en-IN");
  const [listening, setListening] = useState(false);
  const [voiceSupported, setVoiceSupported] = useState(false);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  // Load saved chats after mount (localStorage is not available during server rendering).
  useEffect(() => {
    const stored = sortSessions(parseStoredSessions(localStorage.getItem(STORAGE_KEY)));
    const first = stored[0] ?? newSession();
    // The first render must match the server's, so this one extra render is intended.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSessions(stored.length > 0 ? stored : [first]);
    setActiveId(first.id);
    setVoiceSupported(speechConstructor() !== null);
    setLoaded(true);
  }, []);

  useEffect(() => {
    if (loaded) {
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions.slice(0, MAX_STORED_SESSIONS)));
      } catch {
        // Storage is full or blocked: the chat still works, it just is not saved.
      }
    }
  }, [sessions, loaded]);

  const active = sessions.find((s) => s.id === activeId) ?? null;

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [active?.messages.length, steps.length]);

  const newChat = () => {
    const fresh = newSession();
    setSessions((prev) => [fresh, ...prev]);
    setActiveId(fresh.id);
    setHistoryOpen(false);
    clearHighlight();
  };

  const deleteChat = (id: string) => {
    const rest = sessions.filter((s) => s.id !== id);
    if (rest.length === 0) {
      const fresh = newSession();
      setSessions([fresh]);
      setActiveId(fresh.id);
      return;
    }
    setSessions(rest);
    if (id === activeId) setActiveId(sortSessions(rest)[0].id);
  };

  const send = async (raw: string) => {
    const question = raw.trim();
    if (!question || pending || !activeId) return;
    const sid = activeId;

    setSessions((prev) => appendMessage(prev, sid, { id: uid(), role: "user", text: question }));
    setInput("");
    setSteps(["understanding"]);

    try {
      const answer = await api.chatStream(
        {
          query: question,
          session_id: sid,
          context: selectedId
            ? `The user has record ${selectedId} open. Use it only if the question refers to "this" record without naming one.`
            : null,
        },
        (step) => setSteps((prev) => (prev[prev.length - 1] === step ? prev : [...prev, step])),
      );
      const message: ChatMessage = { id: uid(), role: "agent", text: answer.text, answer };
      setSessions((prev) => appendMessage(prev, sid, message));
      if (answer.nodes.length > 0) highlight(answer.nodes.map((n) => n.id));
      else clearHighlight();
    } catch (err) {
      const message: ChatMessage = { id: uid(), role: "agent", text: describeError(err), failed: true };
      setSessions((prev) => appendMessage(prev, sid, message));
    } finally {
      setSteps([]);
    }
  };

  const toggleMic = () => {
    if (listening) {
      recognitionRef.current?.stop();
      return;
    }
    const Ctor = speechConstructor();
    if (!Ctor) return;
    const rec = new Ctor();
    rec.lang = voiceLang;
    rec.interimResults = false;
    rec.onresult = (e) => {
      const transcript = e.results[0]?.[0]?.transcript ?? "";
      setInput((prev) => (prev ? `${prev} ${transcript}` : transcript));
    };
    rec.onend = () => setListening(false);
    recognitionRef.current = rec;
    setListening(true);
    rec.start();
  };

  const messages = active?.messages ?? [];

  return (
    <div className="relative flex h-full min-h-0 w-full flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl">
      <header className="flex items-center gap-2 border-b border-slate-200 px-3 py-2">
        <h2 className="min-w-0 flex-1 truncate text-sm font-semibold text-slate-800">
          {active?.title ?? "Chat"}
        </h2>
        <button
          onClick={() => setHistoryOpen((o) => !o)}
          aria-expanded={historyOpen}
          aria-label="Chat history"
          className="rounded p-1.5 text-slate-500 hover:bg-slate-100"
        >
          <History size={16} />
        </button>
        <button
          onClick={newChat}
          aria-label="New chat"
          className="flex items-center gap-1 rounded-md bg-slate-900 px-2 py-1 text-xs font-medium text-white hover:bg-slate-700"
        >
          <Plus size={13} /> New
        </button>

        {historyOpen && (
          <ul className="absolute right-3 top-12 z-30 max-h-80 w-64 overflow-auto rounded-lg border border-slate-200 bg-white p-1 shadow-xl">
            {sortSessions(sessions).map((s) => (
              <li key={s.id} className="group flex items-center rounded hover:bg-slate-50">
                <button
                  onClick={() => {
                    setActiveId(s.id);
                    setHistoryOpen(false);
                  }}
                  className={`min-w-0 flex-1 truncate px-2 py-1.5 text-left text-xs ${
                    s.id === activeId ? "font-semibold text-sky-700" : "text-slate-700"
                  }`}
                >
                  {s.title}
                </button>
                <button
                  onClick={() => deleteChat(s.id)}
                  aria-label={`Delete chat ${s.title}`}
                  className="mr-1 rounded p-1 text-slate-400 opacity-0 hover:text-rose-600 group-hover:opacity-100"
                >
                  <Trash2 size={12} />
                </button>
              </li>
            ))}
          </ul>
        )}
      </header>

      <div className="min-h-0 flex-1 space-y-3 overflow-y-auto px-3 py-3">
        {messages.length === 0 && loaded && <SuggestedQuestions onPick={send} />}
        {messages.map((m) => (
          <MessageBubble key={m.id} message={m} />
        ))}
        {pending && <LiveSteps steps={steps} />}
        <div ref={endRef} />
      </div>

      {selectedId && (
        <p className="border-t border-slate-100 bg-sky-50 px-3 py-1.5 text-xs text-sky-800">
          You can ask about “this” record: <span className="font-mono">{selectedId}</span>
        </p>
      )}

      <form
        className="flex items-center gap-2 border-t border-slate-200 p-3"
        onSubmit={(e) => {
          e.preventDefault();
          void send(input);
        }}
      >
        {voiceSupported && (
          <button
            type="button"
            onClick={toggleMic}
            aria-label={listening ? "Stop voice input" : "Start voice input"}
            className={`rounded-md p-2 ${listening ? "bg-rose-100 text-rose-700" : "text-slate-500 hover:bg-slate-100"}`}
          >
            {listening ? <MicOff size={16} /> : <Mic size={16} />}
          </button>
        )}
        {voiceSupported && (
          <button
            type="button"
            disabled={listening}
            onClick={() => setVoiceLang((l) => (l === "en-IN" ? "hi-IN" : "en-IN"))}
            aria-label={`Voice language: ${voiceLang === "en-IN" ? "English" : "Hindi"}. Click to change.`}
            title="Voice input language"
            className="w-9 rounded-md border border-slate-300 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-100 disabled:opacity-50"
          >
            {voiceLang === "en-IN" ? "EN" : "हिं"}
          </button>
        )}
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask in English, Hindi or Hinglish…"
          aria-label="Ask a question"
          maxLength={1000}
          className="min-w-0 flex-1 rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-sky-500 focus:outline-none focus:ring-1 focus:ring-sky-500"
        />
        <button
          type="submit"
          disabled={pending || input.trim() === ""}
          aria-label="Send"
          className="rounded-md bg-sky-600 p-2 text-white hover:bg-sky-700 disabled:bg-slate-300"
        >
          <Send size={16} />
        </button>
      </form>
    </div>
  );
}
