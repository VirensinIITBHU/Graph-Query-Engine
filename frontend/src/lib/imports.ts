// Pure helpers for the "Add data" window.
import type { ImportTable } from "./types";

export const ACCEPTED_FILES = ".json,.jsonl,.ndjson,.csv,.tsv";

/** The content type to send for a file name, or null when the format is not supported. */
export function typeOfFile(name: string): string | null {
  const extension = name.toLowerCase().split(".").pop();
  if (extension === "json") return "application/json";
  if (extension === "jsonl" || extension === "ndjson") return "application/x-ndjson";
  if (extension === "csv") return "text/csv";
  if (extension === "tsv") return "text/tab-separated-values";
  return null;
}

/** Pasted text has no file name: JSON starts with a bracket, anything else is read as a table. */
export function typeOfText(text: string): string {
  return /^\s*[[{]/.test(text) ? "application/json" : "text/csv";
}

/** An empty CSV with a table's columns, the required ones first. */
export function csvTemplate(table: ImportTable): string {
  const optional = table.columns.filter((c) => !table.required.includes(c));
  return [...table.required, ...optional].join(",") + "\n";
}

export function curlExample(apiBase: string, table: string, keyRequired: boolean): string {
  const lines = [`curl -X POST '${apiBase}/api/import${table ? `?table=${table}` : ""}'`, "-H 'Content-Type: text/csv'"];
  if (keyRequired) lines.push("-H 'X-Import-Key: YOUR_KEY'");
  return [...lines, "--data-binary @file.csv"].join(" \\\n  ");
}
