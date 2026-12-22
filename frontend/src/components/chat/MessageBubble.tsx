import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { ChatMessage } from "@/lib/types";
import AnswerCard from "./AnswerCard";

export default function MessageBubble({ message }: { message: ChatMessage }) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-sm bg-sky-600 px-3 py-2 text-sm text-white">
          {message.text}
        </div>
      </div>
    );
  }

  const tone = message.failed
    ? "border border-amber-200 bg-amber-50 text-amber-900"
    : "bg-slate-100 text-slate-800";

  return (
    <div className="flex justify-start">
      <div className={`max-w-[95%] rounded-2xl rounded-bl-sm px-3 py-2 text-sm ${tone}`}>
        <div className="space-y-2 leading-relaxed [&_li]:ml-4 [&_li]:list-disc [&_p]:m-0 [&_strong]:font-semibold [&_table]:my-1 [&_table]:w-full [&_table]:border-collapse [&_td]:border-t [&_td]:border-slate-200 [&_td]:py-1 [&_td]:pr-2 [&_th]:border-b [&_th]:border-slate-300 [&_th]:py-1 [&_th]:pr-2 [&_th]:text-left [&_th]:font-semibold">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.text}</ReactMarkdown>
        </div>
        {message.answer && <AnswerCard answer={message.answer} />}
      </div>
    </div>
  );
}
