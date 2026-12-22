"use client";

import { useEffect, useState } from "react";
import { WifiOff, TriangleAlert } from "lucide-react";
import { api, ApiError } from "@/lib/api";

type Status = "checking" | "ok" | "unreachable" | "database";

const POLL_MS = 20_000;

/** Tells the user when the backend or its database is not answering, instead of failing silently. */
export default function StatusBanner() {
  const [status, setStatus] = useState<Status>("checking");

  useEffect(() => {
    let cancelled = false;
    const check = () =>
      api
        .health()
        .then(() => !cancelled && setStatus("ok"))
        .catch((err) => {
          if (cancelled) return;
          if (err instanceof ApiError && err.status === 503) setStatus("database");
          else setStatus("unreachable");
        });
    void check();
    const timer = setInterval(check, POLL_MS);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, []);

  if (status === "ok" || status === "checking") return null;

  const isDown = status === "unreachable";
  return (
    <div
      role="alert"
      className={`mb-3 flex items-center gap-2 rounded-lg px-3 py-2 text-sm ${
        isDown ? "bg-rose-50 text-rose-800" : "bg-amber-50 text-amber-900"
      }`}
    >
      {isDown ? <WifiOff size={16} /> : <TriangleAlert size={16} />}
      {isDown
        ? "The backend is not reachable. Start it with `make up`, then refresh."
        : "The backend is running, but the database is not reachable. Check the Neo4j container."}
    </div>
  );
}
