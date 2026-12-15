import React, { useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Database,
  FileText,
  Send,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import type { ChartConfig, DatasetListItem, OverviewResponse, PageId } from "../types";
import { AiPanel } from "../components/AiPanel";
import { KpiCard } from "../components/KpiCard";
import { PlotlyChart } from "../components/PlotlyChart";
import { UploadDropzone } from "../components/UploadDropzone";

interface OverviewPageProps {
  overview: OverviewResponse | null;
  loading: boolean;
  onUploaded: (items: DatasetListItem[]) => void;
  onNavigate: (page: PageId) => void;
  onExplainChart: (config: ChartConfig) => void;
  aiDrawerOpen: boolean;
  darkMode: boolean;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({
  overview,
  loading,
  onUploaded,
  onNavigate,
  onExplainChart,
  aiDrawerOpen,
  darkMode,
}) => {
  const [quickPrompt, setQuickPrompt] = useState("");
  const [pendingQ, setPendingQ] = useState<{ question: string; chartContext?: Record<string, any> | null } | null>(null);

  // Empty State: Clean Upload Workspace (ZERO fake/random data!)
  if (!overview && !loading) {
    return (
      <div className="mx-auto max-w-5xl space-y-6 py-4">
        <div
          className={`rounded-2xl border p-8 text-center ${
            darkMode ? "border-slate-800 bg-slate-900" : "border-[#E8EDF4] bg-white shadow-[0_2px_12px_rgba(23,36,58,0.04)]"
          }`}
        >
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EEF3FD] px-3 py-1 text-xs font-semibold text-[#3765E8]">
            <Sparkles className="h-3.5 w-3.5" />
            AI-Powered Data Analytics Platform
          </span>
          <h2 className={`mt-3 text-2xl font-bold tracking-tight ${darkMode ? "text-white" : "text-[#17243A]"}`}>
            Upload Your Data. Ask Anything. Discover Insights.
          </h2>
          <p className="mx-auto mt-2 max-w-2xl text-sm text-[#8290A5]">
            No preloaded fake metrics — upload your own CSV, Excel, JSON, TSV, Parquet, XML, PDF, DOCX, or TXT files to compute real KPIs, interactive charts, and AI explanations.
          </p>

          <div className="mt-6">
            <UploadDropzone onUploaded={onUploaded} darkMode={darkMode} />
          </div>
        </div>

        {/* 3 Clean Capability Cards inspired by Screenshot 8 */}
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {[
            {
              title: "Power up with AI",
              desc: "Ask questions in plain English. Every figure is verified by Pandas before Google Gemini explains trends and recommendations.",
              gradient: "from-[#35B6B1]/20 via-[#3765E8]/15 to-[#7955D9]/20",
              icon: Sparkles,
              color: "text-[#3765E8]",
            },
            {
              title: "Visualize your data",
              desc: "Explore 12 interactive chart types with live tooltips and export any chart directly as PNG, SVG, CSV, or PDF.",
              gradient: "from-[#7955D9]/20 via-[#EC4899]/10 to-[#3765E8]/20",
              icon: BarChart3,
              color: "text-[#7955D9]",
            },
            {
              title: "Quality & Reports",
              desc: "Automatically detect missing cells, duplicates, and outliers, then download complete multi-page executive PDF reports.",
              gradient: "from-[#21A67A]/20 via-[#35B6B1]/15 to-[#F59E0B]/15",
              icon: ShieldCheck,
              color: "text-[#21A67A]",
            },
          ].map((card) => {
            const Icon = card.icon;
            return (
              <div
                key={card.title}
                className={`rounded-2xl border p-5 transition hover:shadow-md ${
                  darkMode ? "border-slate-800 bg-slate-900" : "border-[#E8EDF4] bg-white"
                }`}
              >
                <div className={`mb-4 flex h-24 items-center justify-center rounded-xl bg-gradient-to-br ${card.gradient}`}>
                  <Icon className={`h-9 w-9 ${card.color}`} />
                </div>
                <h3 className={`text-sm font-bold ${darkMode ? "text-white" : "text-[#17243A]"}`}>{card.title}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-[#8290A5]">{card.desc}</p>
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  if (loading || !overview) {
    return (
      <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="h-28 animate-pulse rounded-2xl border border-[#E8EDF4] bg-white p-4" />
        ))}
      </div>
    );
  }

  const { dataset, overview: ov, kpis, quality, findings, charts, preview_rows, columns } = overview;

  const submitQuickAsk = (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickPrompt.trim()) return;
    setPendingQ({ question: quickPrompt.trim() });
    setQuickPrompt("");
  };

  return (
    <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
      {/* Main Left Dashboard */}
      <div className={`${aiDrawerOpen ? "xl:col-span-8" : "xl:col-span-12"} space-y-5`}>
        {/* Top Metadata + Quick AI Strip (Screenshot 4) */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div
            className={`flex flex-wrap items-center justify-between gap-3 rounded-2xl border p-4 lg:col-span-6 ${
              darkMode ? "border-slate-800 bg-slate-900" : "border-[#E8EDF4] bg-white shadow-[0_2px_12px_rgba(23,36,58,0.04)]"
            }`}
          >
            <div className="flex items-center gap-3">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#E9F7F2] text-[#21A67A]">
                {dataset.is_document ? <FileText className="h-5 w-5" /> : <Database className="h-5 w-5" />}
              </div>
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className={`truncate text-sm font-bold ${darkMode ? "text-white" : "text-[#17243A]"}`}>
                    {dataset.name}
                  </span>
                  <span className="rounded-md bg-[#EEF3FD] px-2 py-0.5 text-[10px] font-bold text-[#3765E8]">
                    {dataset.file_format}
                  </span>
                </div>
                <p className="mt-0.5 text-xs text-[#8290A5]">
                  {(dataset.file_size_bytes / 1024).toFixed(1)} KB • {dataset.row_count.toLocaleString()} rows × {dataset.col_count} cols
                </p>
                <div className="mt-1 flex items-center gap-2 text-[11px] font-medium text-[#21A67A]">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  <span>{dataset.use_cleaned ? "Cleaned Copy Active" : "Ready & Verified"}</span>
                  <span className="text-[#8290A5]">• Updated {dataset.updated_at}</span>
                </div>
              </div>
            </div>
          </div>

          <form
            onSubmit={submitQuickAsk}
            className={`flex flex-col justify-between rounded-2xl border p-4 lg:col-span-6 ${
              darkMode ? "border-slate-800 bg-slate-900" : "border-[#E8EDF4] bg-white shadow-[0_2px_12px_rgba(23,36,58,0.04)]"
            }`}
          >
            <p className="text-xs font-semibold text-[#8290A5]">Ask a question about your data</p>
            <div className="mt-2 flex items-center gap-2">
              <input
                value={quickPrompt}
                onChange={(e) => setQuickPrompt(e.target.value)}
                placeholder="e.g., Summarize trends, find outliers, or generate a bar chart..."
                className={`flex-1 rounded-xl border px-3 py-2 text-xs outline-none ${
                  darkMode ? "border-slate-700 bg-slate-800 text-white" : "border-[#E8EDF4] bg-[#F6F8FC] text-[#17243A]"
                }`}
              />
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#3765E8] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#2954D1]"
              >
                <Send className="h-3.5 w-3.5" />
                <span>Ask</span>
              </button>
            </div>
          </form>
        </div>

        {/* Dynamic KPI Cards */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {kpis.slice(0, 4).map((kpi) => (
            <KpiCard key={kpi.id} item={kpi} darkMode={darkMode} />
          ))}
        </div>

        {/* Main Charts Grid */}
        {charts.length > 0 && (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {charts.slice(0, 4).map((chart, idx) => (
              <PlotlyChart
                key={`${chart.slot}-${idx}`}
                datasetId={dataset.id}
                payload={chart}
                height={300}
                darkMode={darkMode}
                onExplainChart={(cfg) => {
                  onExplainChart(cfg);
                  setPendingQ({
                    question: `Explain this ${cfg.chart_type} (${cfg.title || ""}) and highlight key takeaways.`,
                    chartContext: cfg,
                  });
                }}
              />
            ))}
          </div>
        )}

        {/* Correlation Heatmap + Insights + Data Quality */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          {charts[4] && (
            <div className="lg:col-span-7">
              <PlotlyChart
                datasetId={dataset.id}
                payload={charts[4]}
                height={320}
                darkMode={darkMode}
                onExplainChart={(cfg) =>
                  setPendingQ({
                    question: "Explain the strongest correlations shown in this correlation matrix.",
                    chartContext: cfg,
                  })
                }
              />
            </div>
          )}

          <div className={`${charts[4] ? "lg:col-span-5" : "lg:col-span-12"} space-y-4`}>
            {/* Data Quality Summary */}
            <div
              className={`rounded-2xl border p-4 ${
                darkMode ? "border-slate-800 bg-slate-900" : "border-[#E8EDF4] bg-white shadow-[0_2px_12px_rgba(23,36,58,0.04)]"
              }`}
            >
              <div className="flex items-center justify-between">
                <h4 className={`text-sm font-bold ${darkMode ? "text-white" : "text-[#17243A]"}`}>
                  Data Quality & Profile
                </h4>
                <span className="rounded-lg bg-[#E9F7F2] px-2.5 py-0.5 text-xs font-bold text-[#21A67A]">
                  {quality.completeness_pct}% Complete
                </span>
              </div>
              <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-[#E8EDF4]">
                <div
                  className="h-full rounded-full bg-[#21A67A]"
                  style={{ width: `${Math.min(100, quality.completeness_pct)}%` }}
                />
              </div>
              <div className="mt-3 grid grid-cols-3 gap-2 text-center text-xs">
                <div className="rounded-xl bg-[#F6F8FC] p-2">
                  <div className="font-bold text-[#17243A]">{ov.numeric_count}</div>
                  <div className="text-[11px] text-[#8290A5]">Numeric</div>
                </div>
                <div className="rounded-xl bg-[#F6F8FC] p-2">
                  <div className="font-bold text-[#17243A]">{ov.categorical_count}</div>
                  <div className="text-[11px] text-[#8290A5]">Categorical</div>
                </div>
                <div className="rounded-xl bg-[#F6F8FC] p-2">
                  <div className="font-bold text-[#17243A]">{ov.datetime_count}</div>
                  <div className="text-[11px] text-[#8290A5]">Datetime</div>
                </div>
              </div>
            </div>

            {/* Automated Statistical Findings */}
            <div
              className={`rounded-2xl border p-4 ${
                darkMode ? "border-slate-800 bg-slate-900" : "border-[#E8EDF4] bg-white shadow-[0_2px_12px_rgba(23,36,58,0.04)]"
              }`}
            >
              <div className="mb-3 flex items-center justify-between">
                <h4 className={`text-sm font-bold ${darkMode ? "text-white" : "text-[#17243A]"}`}>
                  Verified Findings
                </h4>
                <button
                  onClick={() => onNavigate("insights")}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-[#3765E8] hover:underline"
                >
                  <span>View AI Insights</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </div>
              <div className="space-y-2">
                {findings.slice(0, 4).map((f, idx) => (
                  <div
                    key={idx}
                    className={`flex items-start gap-2.5 rounded-xl border p-2.5 text-xs ${
                      darkMode ? "border-slate-800 bg-slate-800/50" : "border-[#E8EDF4] bg-[#F6F8FC]"
                    }`}
                  >
                    {f.severity === "Warning" ? (
                      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" />
                    ) : (
                      <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-[#3765E8]" />
                    )}
                    <div>
                      <p className={`font-semibold ${darkMode ? "text-white" : "text-[#17243A]"}`}>{f.title}</p>
                      <p className="mt-0.5 text-[11px] text-[#8290A5]">{f.evidence}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* Data Preview Table */}
        <div
          className={`rounded-2xl border p-4 ${
            darkMode ? "border-slate-800 bg-slate-900" : "border-[#E8EDF4] bg-white shadow-[0_2px_12px_rgba(23,36,58,0.04)]"
          }`}
        >
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h4 className={`text-sm font-bold ${darkMode ? "text-white" : "text-[#17243A]"}`}>Data Preview</h4>
              <p className="text-xs text-[#8290A5]">
                Showing first {preview_rows.length} of {dataset.row_count.toLocaleString()} records
              </p>
            </div>
            <button
              onClick={() => onNavigate("data")}
              className="rounded-xl border border-[#E8EDF4] px-3 py-1.5 text-xs font-semibold text-[#3765E8] hover:bg-[#EEF3FD]"
            >
              Open Full Data Explorer
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#E8EDF4] bg-[#F6F8FC] text-[#8290A5]">
                  {columns.slice(0, 8).map((col) => (
                    <th key={col} className="whitespace-nowrap px-3 py-2.5 font-semibold">
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview_rows.slice(0, 7).map((row, rIdx) => (
                  <tr
                    key={rIdx}
                    className={`border-b ${darkMode ? "border-slate-800" : "border-[#F1F5F9] hover:bg-[#F6F8FC]/60"}`}
                  >
                    {columns.slice(0, 8).map((col) => (
                      <td key={col} className="max-w-[180px] truncate whitespace-nowrap px-3 py-2">
                        {row[col] === null || row[col] === undefined ? (
                          <span className="italic text-[#8290A5]">NULL</span>
                        ) : (
                          String(row[col])
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Right-side Dedicated Ask AI Panel (Screenshot 6) */}
      {aiDrawerOpen && (
        <div className="xl:col-span-4">
          <div className="sticky top-20">
            <AiPanel
              datasetId={dataset.id}
              datasetName={dataset.name}
              columns={columns}
              numericColumns={ov.column_types.numeric}
              categoricalColumns={ov.column_types.categorical}
              pendingQuestion={pendingQ}
              onConsumePending={() => setPendingQ(null)}
              darkMode={darkMode}
            />
          </div>
        </div>
      )}
    </div>
  );
};

