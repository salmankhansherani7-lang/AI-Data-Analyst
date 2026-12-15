import React, { useState } from "react";
import { Database, FileText, Sparkles } from "lucide-react";
import { AiPanel } from "../components/AiPanel";
import type { ChartConfig, OverviewResponse } from "../types";

interface AiAssistantPageProps {
  datasetId: string | null;
  overview: OverviewResponse | null;
  pendingExplainConfig: ChartConfig | null;
  onClearExplainConfig: () => void;
  darkMode: boolean;
}

export const AiAssistantPage: React.FC<AiAssistantPageProps> = ({
  datasetId,
  overview,
  pendingExplainConfig,
  onClearExplainConfig,
  darkMode,
}) => {
  const [queuedPrompt, setQueuedPrompt] = useState<{ question: string; chartContext?: Record<string, any> | null } | null>(
    pendingExplainConfig
      ? {
          question: `Explain this ${pendingExplainConfig.chart_type} (${pendingExplainConfig.title || ""}) and give recommendations.`,
          chartContext: pendingExplainConfig,
        }
      : null
  );

  if (!datasetId || !overview) {
    return (
      <div className="rounded-2xl border border-[#E8EDF4] bg-white p-8 text-center text-sm text-[#8290A5]">
        Upload a dataset or document (CSV, Excel, JSON, PDF, DOCX, TXT) first to chat with the AI Data Analyst.
      </div>
    );
  }

  const numCols = overview.overview.column_types.numeric;
  const catCols = overview.overview.column_types.categorical;

  const quickChips = [
    "What is this dataset about? Summarize my data.",
    numCols[0] ? `Calculate average, total, and max ${numCols[0]}` : "Show the top 10 records",
    catCols[0] && numCols[0] ? `Which ${catCols[0]} performs best by ${numCols[0]}?` : "Show the top 5 records",
    "Identify missing values and duplicate records",
    "Find unusual values and calculate correlations",
    catCols[0] ? `Generate a bar chart of ${numCols[0] || "records"} by ${catCols[0]}` : "Generate a histogram",
    "Give me five important insights and recommended actions",
  ];

  const cardCls = darkMode
    ? "border-slate-800 bg-slate-900 text-slate-100"
    : "border-[#E8EDF4] bg-white text-[#17243A] shadow-[0_2px_12px_rgba(23,36,58,0.04)]";

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
      {/* Left Context & Quick Actions */}
      <div className="space-y-4 lg:col-span-5">
        <div className={`rounded-2xl border p-5 ${cardCls}`}>
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#EEF3FD] text-[#3765E8]">
              {overview.dataset.is_document ? <FileText className="h-5 w-5" /> : <Database className="h-5 w-5" />}
            </div>
            <div>
              <h3 className="text-sm font-bold">{overview.dataset.name}</h3>
              <p className="text-xs text-[#8290A5]">
                {overview.dataset.row_count.toLocaleString()} rows × {overview.dataset.col_count} columns ({overview.dataset.file_format})
              </p>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap gap-1.5">
            {overview.columns.slice(0, 14).map((col) => (
              <span key={col} className="rounded-lg bg-[#F6F8FC] px-2.5 py-1 text-[11px] font-medium text-[#17243A]">
                {col}
              </span>
            ))}
          </div>
        </div>

        <div className={`rounded-2xl border p-5 ${cardCls}`}>
          <div className="mb-3 flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-[#7955D9]" />
            <h4 className="text-sm font-bold">Analytical Question Shortcuts</h4>
          </div>
          <div className="space-y-2">
            {quickChips.map((q) => (
              <button
                key={q}
                onClick={() => setQueuedPrompt({ question: q })}
                className={`flex w-full items-center justify-between rounded-xl border px-3 py-2.5 text-left text-xs font-medium transition ${
                  darkMode
                    ? "border-slate-800 bg-slate-800/50 hover:border-[#3765E8]"
                    : "border-[#E8EDF4] bg-[#F6F8FC] hover:border-[#3765E8] hover:bg-white"
                }`}
              >
                <span>{q}</span>
                <Sparkles className="h-3.5 w-3.5 shrink-0 text-[#3765E8]" />
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Right Full-Page AI Analyst Panel */}
      <div className="lg:col-span-7">
        <AiPanel
          datasetId={datasetId}
          datasetName={overview.dataset.name}
          columns={overview.columns}
          numericColumns={numCols}
          categoricalColumns={catCols}
          pendingQuestion={queuedPrompt}
          onConsumePending={() => {
            setQueuedPrompt(null);
            onClearExplainConfig();
          }}
          fullPage
          darkMode={darkMode}
        />
      </div>
    </div>
  );
};

