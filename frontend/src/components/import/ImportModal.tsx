"use client";

import { useEffect, useRef, useState, type DragEvent } from "react";
import { AlertTriangle, CheckCircle2, Download, FileUp, Loader2, X } from "lucide-react";
import { api, API_BASE, ApiError, describeError } from "@/lib/api";
import { useAppState } from "@/lib/app-context";
import { ACCEPTED_FILES, csvTemplate, curlExample, typeOfFile, typeOfText } from "@/lib/imports";
import { formatCell } from "@/lib/orders";
import type { ImportResult, ImportTable } from "@/lib/types";

interface Source {
  name: string;
  body: Blob;
  type: string;
}

type Outcome = { result: ImportResult } | { error: string; problems: string[] };

const BUTTON = "rounded-md px-3 py-1.5 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50";

function download(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}

/** Add records from a file or pasted text. Everything is checked and previewed before it is saved. */
export default function ImportModal({ onClose }: { onClose: () => void }) {
  const { checkForNewData, selectNode, openTab } = useAppState();
  const [tables, setTables] = useState<ImportTable[]>([]);
  const [keyRequired, setKeyRequired] = useState(false);
  const [key, setKey] = useState("");
  const [table, setTable] = useState(""); // empty = work it out from the columns
  const [source, setSource] = useState<Source | null>(null);
  const [pasted, setPasted] = useState("");
  const [busy, setBusy] = useState<"checking" | "importing" | null>(null);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [dragging, setDragging] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const latest = useRef(0); // a slow check must not replace the result of a newer one

  useEffect(() => {
    let cancelled = false;
    api
      .importTables()
      .then((info) => {
        if (cancelled) return;
        setTables(info.tables);
        setKeyRequired(info.key_required);
      })
      .catch((err) => !cancelled && setOutcome({ error: describeError(err), problems: [] }));
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && busy !== "importing" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [busy, onClose]);

  const send = async (from: Source, into: string, dryRun: boolean) => {
    const run = ++latest.current;
    setBusy(dryRun ? "checking" : "importing");
    setOutcome(null);
    let next: Outcome;
    try {
      next = { result: await api.importData(from.body, from.type, { table: into, dryRun, key }) };
      if (!dryRun) checkForNewData();
    } catch (err) {
      next = { error: describeError(err), problems: err instanceof ApiError ? err.problems : [] };
    }
    if (run !== latest.current) return;
    setOutcome(next);
    setBusy(null);
  };

  const check = (next: Source) => {
    setSource(next);
    void send(next, table, true);
  };

  const chooseFile = (file: File | undefined) => {
    if (!file || busy === "importing") return;
    const type = typeOfFile(file.name);
    if (type) {
      check({ name: file.name, body: file, type });
      return;
    }
    latest.current++;
    setBusy(null);
    setSource(null);
    setOutcome({
      error: `${file.name} is not a JSON or CSV file.`,
      problems: ["To import an Excel sheet, save it as “CSV UTF-8” first."],
    });
  };

  const drop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    chooseFile(e.dataTransfer.files[0]);
  };

  const result = outcome && "result" in outcome ? outcome.result : null;
  const chosen = tables.find((t) => t.name === table);
  const newOrder = result?.tables.find((t) => t.table === "sales_order_headers")?.preview[0]?.salesOrder;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="import-title"
        className="flex max-h-[88vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl bg-white text-sm text-slate-700 shadow-2xl"
      >
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
          <h2 id="import-title" className="text-lg font-semibold text-slate-900">Add data</h2>
          <button
            onClick={onClose}
            disabled={busy === "importing"}
            aria-label="Close add data"
            className="rounded p-1 text-slate-500 hover:bg-slate-100 disabled:opacity-40"
          >
            <X size={18} />
          </button>
        </div>

        <div className="space-y-4 overflow-y-auto px-5 py-4">
          <div className="flex flex-wrap items-end gap-3">
            <label className="flex flex-col gap-1">
              <span className="text-xs font-medium text-slate-600">Type of records</span>
              <select
                value={table}
                disabled={busy === "importing"}
                onChange={(e) => {
                  setTable(e.target.value);
                  if (source && !result?.imported) void send(source, e.target.value, true);
                }}
                className="rounded-md border border-slate-300 bg-white px-2 py-1.5"
              >
                <option value="">Detect from the columns</option>
                {tables.map((t) => (
                  <option key={t.name} value={t.name}>{t.title}</option>
                ))}
              </select>
            </label>
            {chosen && (
              <button
                onClick={() => download(`${chosen.name}.csv`, csvTemplate(chosen))}
                className={`${BUTTON} flex items-center gap-1.5 border border-slate-300 hover:bg-slate-50`}
              >
                <Download size={14} /> CSV template
              </button>
            )}
            {keyRequired && (
              <label className="flex flex-col gap-1">
                <span className="text-xs font-medium text-slate-600">Import key</span>
                <input
                  type="password"
                  autoComplete="off"
                  value={key}
                  onChange={(e) => setKey(e.target.value)}
                  className="rounded-md border border-slate-300 px-2 py-1.5"
                />
              </label>
            )}
          </div>
          {chosen && <p className="text-xs text-slate-500">Needed for a new record: {chosen.required.join(", ")}</p>}

          <button
            onClick={() => fileInput.current?.click()}
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={drop}
            disabled={busy === "importing"}
            className={`flex w-full flex-col items-center gap-1 rounded-xl border-2 border-dashed px-4 py-6 hover:bg-slate-50 ${
              dragging ? "border-sky-500 bg-sky-50" : "border-slate-300"
            }`}
          >
            <FileUp size={22} className="text-slate-400" />
            <span className="font-medium text-slate-900">{source?.name ?? "Drop a file here, or click to choose one"}</span>
            <span className="text-xs text-slate-500">JSON, JSON Lines, CSV or TSV, up to 10 MB</span>
          </button>
          <input
            ref={fileInput}
            type="file"
            accept={ACCEPTED_FILES}
            aria-label="File to import"
            className="hidden"
            onChange={(e) => {
              chooseFile(e.target.files?.[0]);
              e.target.value = ""; // so the same file can be chosen again after fixing it
            }}
          />

          <details>
            <summary className="cursor-pointer text-slate-600 hover:text-slate-900">Paste text instead</summary>
            <textarea
              value={pasted}
              onChange={(e) => setPasted(e.target.value)}
              aria-label="JSON or CSV text"
              rows={5}
              spellCheck={false}
              placeholder={"salesOrder,soldToParty,creationDate,totalNetAmount\n900001,320000083,2025-08-01,1500"}
              className="mt-2 w-full rounded-md border border-slate-300 p-2 font-mono text-xs"
            />
            <button
              onClick={() => check({ name: "Pasted text", body: new Blob([pasted]), type: typeOfText(pasted) })}
              disabled={!pasted.trim() || busy !== null}
              className={`${BUTTON} border border-slate-300 hover:bg-slate-50`}
            >
              Check text
            </button>
          </details>

          <div aria-live="polite" className="space-y-3">
            {busy && (
              <p className="flex items-center gap-2 text-slate-500">
                <Loader2 size={15} className="animate-spin" />
                {busy === "checking" ? "Checking the records…" : "Adding the records…"}
              </p>
            )}
            {outcome && "error" in outcome && (
              <div className="rounded-lg bg-rose-50 px-3 py-2 text-rose-800">
                <p className="font-medium">{outcome.error}</p>
                {outcome.problems.length > 0 && (
                  <ul className="mt-1 list-disc pl-5 text-xs">
                    {outcome.problems.map((p) => <li key={p}>{p}</li>)}
                  </ul>
                )}
              </div>
            )}
            {result?.imported && (
              <p className="flex items-center gap-2 rounded-lg bg-emerald-50 px-3 py-2 font-medium text-emerald-800">
                <CheckCircle2 size={16} /> Added. The overview, network and chat now use this data.
              </p>
            )}
            {result?.tables.map((t) => <TableSummary key={t.table} table={t} />)}
            {result && result.warnings.length > 0 && (
              <ul className="space-y-1 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">
                {result.warnings.map((w) => (
                  <li key={w} className="flex gap-2"><AlertTriangle size={14} className="shrink-0" /> {w}</li>
                ))}
              </ul>
            )}
          </div>

          <details>
            <summary className="cursor-pointer text-slate-600 hover:text-slate-900">Send data from another system</summary>
            <p className="mt-2 text-xs">
              Post the same files to the API. Use <code>application/json</code> for JSON, and add{" "}
              <code>dry_run=true</code> to the address to check without saving.
            </p>
            <pre className="mt-2 overflow-x-auto rounded-md bg-slate-900 p-3 text-xs text-slate-100">
              {curlExample(API_BASE, table, keyRequired)}
            </pre>
          </details>
        </div>

        <div className="flex justify-end gap-2 border-t border-slate-200 px-5 py-3">
          {result?.imported ? (
            <>
              {typeof newOrder === "string" && (
                <button
                  onClick={() => {
                    selectNode(newOrder);
                    openTab("overview");
                    onClose();
                  }}
                  className={`${BUTTON} border border-slate-300 hover:bg-slate-50`}
                >
                  See order {newOrder}
                </button>
              )}
              <button onClick={onClose} className={`${BUTTON} bg-slate-900 text-white hover:bg-slate-700`}>Done</button>
            </>
          ) : (
            <button
              onClick={() => source && void send(source, table, false)}
              disabled={!source || !result || busy !== null}
              className={`${BUTTON} bg-slate-900 text-white hover:bg-slate-700`}
            >
              Add to the graph
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

function TableSummary({ table }: { table: ImportResult["tables"][number] }) {
  const columns = [...new Set(table.preview.flatMap((row) => Object.keys(row)))];
  return (
    <section className="rounded-lg border border-slate-200">
      <p className="px-3 py-2">
        <strong className="text-slate-900">{table.title}</strong>: {table.new} new, {table.updated} updated,{" "}
        {table.unchanged} unchanged
        {table.ignored_columns.length > 0 && (
          <span className="block text-xs text-amber-800">Columns not used: {table.ignored_columns.join(", ")}</span>
        )}
      </p>
      <div className="overflow-x-auto border-t border-slate-100">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 text-slate-500">
            <tr>{columns.map((c) => <th key={c} className="whitespace-nowrap px-3 py-1 font-medium">{c}</th>)}</tr>
          </thead>
          <tbody>
            {table.preview.map((row, i) => (
              <tr key={i} className="border-t border-slate-100">
                {columns.map((c) => <td key={c} className="whitespace-nowrap px-3 py-1">{formatCell(row[c])}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {table.rows > table.preview.length && (
        <p className="px-3 py-1 text-xs text-slate-500">First {table.preview.length} of {table.rows} rows</p>
      )}
    </section>
  );
}
