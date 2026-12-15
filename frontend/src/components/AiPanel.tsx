import React, { useEffect, useRef, useState } from "react";
import { Check, Copy, Database, Loader2, Send, Sparkles, Trash2 } from "lucide-react";
import { clearAiHistory, getAiHistory, sendAiChat } from "../api/client";
import type { ChatMessage } from "../types";
import { PlotlyChart } from "./PlotlyChart";

interface AiPanelProps {
  datasetId: string;
  datasetName: string;
  columns: string[];
  numericColumns: string[];
  categoricalColumns: string[];
  pendingQuestion?: { question: string; chartContext?: Record<string, any> | null } | null;
  onConsumePending?: () => void;
  fullPage?: boolean;
  darkMode?: boolean;
}

export const AiPanel: React.FC<AiPanelProps> = ({
  datasetId,
  datasetName,
  numericColumns,
  categoricalColumns,
  pendingQuestion,
  onConsumePending,
  fullPage = false,
  darkMode = false,
}) => {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!datasetId) return;
    getAiHistory(datasetId)
      .then((res) => setMessages(res.messages || []))
      .catch(() => setMessages([]));
  }, [datasetId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const askQuestion = async (q: string, chartCtx?: Record<string, any> | null) => {
    const trimmed = q.trim();
    if (!trimmed || loading) return;

    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    setInput("");
    setLoading(true);
    try {
      const reply = await sendAiChat(datasetId, trimmed, chartCtx);
      setMessages((prev) => [...prev, reply as ChatMessage]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: err?.message || "Unable to complete AI request.",
          meta: { model_used: "error" },
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (pendingQuestion?.question && datasetId) {
      askQuestion(pendingQuestion.question, pendingQuestion.chartContext);
      onConsumePending?.();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pendingQuestion, datasetId]);

  const handleClear = async () => {
    await clearAiHistory(datasetId);
    setMessages([]);
  };

  const handleCopy = (idx: number, text: string) => {
    navigator.clipboard?.writeText(text);
    setCopiedIdx(idx);
    setTimeout(() => setCopiedIdx(null), 1500);
  };

  const suggestedPrompts = [
    "Summarize my dataset",
    numericColumns[0] ? `Calculate average and max ${numericColumns[0]}` : "Show the top 10 records",
    categoricalColumns[0] && numericColumns[0]
      ? `Which ${categoricalColumns[0]} performs best?`
      : "Identify missing values and duplicates",
    numericColumns[0] ? `Generate a bar chart of ${numericColumns[0]}` : "Give me five important insights",
  ];

  return (
    <div
      className={`flex flex-col rounded-2xl border ${
        fullPage ? "h-[calc(100vh-148px)]" : "h-[calc(100vh-116px)]"
      } ${darkMode ? "border-slate-700 bg-slate-900 text-slate-100" : "border-[#E8EDF4] bg-white shadow-[0_2px_12px_rgba(23,36,58,0.04)]"}`}
    >
      {/* Header */}
      <div className={`flex items-center justify-between border-b px-4 py-3 ${darkMode ? "border-slate-800" : "border-[#E8EDF4]"}`}>
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-[#3765E8] to-[#7955D9] text-white">
            <Sparkles className="h-4 w-4" />
          </div>
          <div>
            <h3 className="text-sm font-bold">Ask AI</h3>
            <p className="truncate text-[11px] text-[#8290A5]">Context: {datasetName}</p>
          </div>
        </div>
        {messages.length > 0 && (
          <button
            onClick={handleClear}
            className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-[#8290A5] transition hover:bg-red-50 hover:text-red-600"
          >
            <Trash2 className="h-3.5 w-3.5" />
            <span>Clear</span>
          </button>
        )}
      </div>

      {/* Messages */}
      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        {messages.length === 0 && (
          <div className="space-y-3 py-4">
            <div className={`rounded-xl border p-3.5 text-xs ${darkMode ? "border-slate-800 bg-slate-800/60" : "border-[#E8EDF4] bg-[#F6F8FC]"}`}>
              <p className="font-semibold text-[#3765E8]">Verified AI Data Analyst</p>
              <p className="mt-1 text-[#8290A5]">
                Ask questions in plain English. All sums, averages, rankings, tables, and charts are computed by Pandas first before Gemini explains them.
              </p>
            </div>
            <p className="text-[11px] font-semibold uppercase tracking-wide text-[#8290A5]">You may ask</p>
            <div className="grid grid-cols-1 gap-2">
              {suggestedPrompts.map((q) => (
                <button
                  key={q}
                  onClick={() => askQuestion(q)}
                  className={`flex items-center justify-between rounded-xl border px-3 py-2.5 text-left text-xs font-medium transition ${
                    darkMode
                      ? "border-slate-800 bg-slate-800/50 hover:border-[#3765E8]"
                      : "border-[#E8EDF4] bg-white hover:border-[#3765E8] hover:bg-[#F6F8FC]"
                  }`}
                >
                  <span>{q}</span>
                  <Sparkles className="h-3.5 w-3.5 shrink-0 text-[#7955D9]" />
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, idx) => (
          <div key={idx} className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}>
            <div
              className={`max-w-[94%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed ${
                msg.role === "user"
                  ? "bg-[#3765E8] text-white"
                  : darkMode
                  ? "border border-slate-700 bg-slate-800 text-slate-100"
                  : "border border-[#E8EDF4] bg-[#F6F8FC] text-[#17243A]"
              }`}
            >
              <div className="whitespace-pre-wrap">{msg.content}</div>

              {msg.role === "assistant" && msg.meta?.error_message && (
                <div className="mt-2 rounded-lg bg-amber-50 px-2.5 py-1.5 text-[11px] text-amber-800">
                  {msg.meta.error_message}
                </div>
              )}

              {/* Embedded Table Result */}
              {msg.role === "assistant" && msg.meta?.table_data && msg.meta.table_data.length > 0 && (
                <div className="mt-3 overflow-x-auto rounded-xl border border-[#E8EDF4] bg-white p-2">
                  {msg.meta.table_caption && (
                    <p className="mb-1.5 text-[11px] font-semibold text-[#3765E8]">{msg.meta.table_caption}</p>
                  )}
                  <table className="w-full text-left text-[11px] text-[#17243A]">
                    <thead>
                      <tr className="border-b border-[#E8EDF4] text-[#8290A5]">
                        {Object.keys(msg.meta.table_data[0]).slice(0, 6).map((col) => (
                          <th key={col} className="px-2 py-1 font-semibold">
                            {col}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {msg.meta.table_data.slice(0, 10).map((row, rIdx) => (
                        <tr key={rIdx} className="border-b border-[#F1F5F9]">
                          {Object.keys(msg.meta!.table_data![0]).slice(0, 6).map((col) => (
                            <td key={col} className="max-w-[120px] truncate px-2 py-1">
                              {String(row[col] ?? "")}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {/* Embedded Interactive Chart */}
              {msg.role === "assistant" && msg.meta?.chart_payload && (
                <div className="mt-3">
                  <PlotlyChart datasetId={datasetId} payload={msg.meta.chart_payload} height={240} darkMode={darkMode} />
                </div>
              )}

              {/* Footer Meta + Copy + Verified Facts */}
              {msg.role === "assistant" && (
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-black/5 pt-1.5 text-[10.5px] text-[#8290A5]">
                  <span className="inline-flex items-center gap-1">
                    <Database className="h-3 w-3" />
                    {msg.meta?.model_used || "verified"}
                  </span>
                  <button
                    onClick={() => handleCopy(idx, msg.content)}
                    className="inline-flex items-center gap-1 hover:text-[#3765E8]"
                  >
                    {copiedIdx === idx ? <Check className="h-3 w-3 text-[#21A67A]" /> : <Copy className="h-3 w-3" />}
                    <span>{copiedIdx === idx ? "Copied" : "Copy"}</span>
                  </button>
                </div>
              )}
            </div>

            {msg.role === "assistant" &&
              idx === messages.length - 1 &&
              msg.meta?.follow_up_questions &&
              msg.meta.follow_up_questions.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {msg.meta.follow_up_questions.slice(0, 3).map((fq) => (
                    <button
                      key={fq}
                      onClick={() => askQuestion(fq)}
                      className="rounded-lg border border-[#E8EDF4] bg-white px-2.5 py-1 text-[11px] font-medium text-[#3765E8] transition hover:bg-[#EEF3FD]"
                    >
                      {fq}
                    </button>
                  ))}
                </div>
              )}
          </div>
        ))}

        {loading && (
          <div className="flex items-center gap-2 rounded-xl bg-[#F6F8FC] px-3 py-2 text-xs text-[#8290A5]">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-[#3765E8]" />
            <span>Computing Pandas statistics & querying Gemini...</span>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          askQuestion(input);
        }}
        className={`flex items-center gap-2 border-t p-3 ${darkMode ? "border-slate-800" : "border-[#E8EDF4]"}`}
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask anything about your uploaded data..."
          className={`flex-1 rounded-xl border px-3 py-2 text-xs outline-none transition ${
            darkMode
              ? "border-slate-700 bg-slate-800 text-white placeholder:text-slate-400 focus:border-[#3765E8]"
              : "border-[#E8EDF4] bg-[#F6F8FC] text-[#17243A] placeholder:text-[#8290A5] focus:border-[#3765E8] focus:bg-white"
          }`}
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-[#3765E8] text-white transition hover:bg-[#2954D1] disabled:opacity-50"
        >
          <Send className="h-4 w-4" />
        </button>
      </form>
    </div>
  );
};

