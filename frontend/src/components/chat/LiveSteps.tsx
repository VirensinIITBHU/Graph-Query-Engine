import { Check, Loader2 } from "lucide-react";
import type { AnswerStep } from "@/lib/types";

const TEXT: Record<AnswerStep, string> = {
  understanding: "Understanding your question",
  writing: "Writing a database query",
  reading: "Reading the matching records",
  answering: "Writing and checking the answer",
};

/** The steps taken so far; the last one is still running. */
export default function LiveSteps({ steps }: { steps: AnswerStep[] }) {
  return (
    <ol aria-live="polite" className="w-fit space-y-1 rounded-2xl rounded-bl-sm bg-slate-100 px-3 py-2.5 text-xs">
      {steps.map((step, i) => {
        const running = i === steps.length - 1;
        const retry = step === "writing" && steps.indexOf("writing") < i;
        return (
          <li key={i} className={`flex items-center gap-2 ${running ? "text-slate-800" : "text-slate-500"}`}>
            {running ? <Loader2 size={12} className="animate-spin" /> : <Check size={12} />}
            {retry ? "Fixing the query and trying again" : TEXT[step]}
          </li>
        );
      })}
    </ol>
  );
}
