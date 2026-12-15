import React, { useEffect, useState } from "react";
import { Bookmark, Download, FileText, Image as ImageIcon, Loader2, Sparkles } from "lucide-react";
import {
  buildChart,
  exportChartBlob,
  saveChart,
  sendAiChat,
  triggerBlobDownload,
} from "../api/client";
import { PlotlyChart } from "../components/PlotlyChart";
import type { ChartConfig, ChartPayload, OverviewResponse } from "../types";

const CHART_TYPES = [
  "Line Chart",
  "Bar Chart",
  "Horizontal Bar Chart",
  "Pie Chart",
  "Donut Chart",
  "Scatter Plot",
  "Histogram",
  "Box Plot",
  "Area Chart",
  "Heatmap",
  "Correlation Matrix",
  "Distribution Plot",
];

interface VisualizationsPageProps {
  datasetId: string | null;
  overview: OverviewResponse | null;
  darkMode: boolean;
  onExplainChart?: (cfg: ChartConfig) => void;
}

export const VisualizationsPage: React.FC<VisualizationsPageProps> = ({
  datasetId,
  overview,
  darkMode,
  onExplainChart,
}) => {
  const numericCols = overview?.overview.column_types.numeric || [];
  const catCols = overview?.overview.column_types.categorical || [];
  const dtCols = overview?.overview.column_types.datetime || [];
  const allCols = overview?.columns || [];

  const [config, setConfig] = useState<ChartConfig>({
    chart_type: "Bar Chart",
    x_col: catCols[0] || allCols[0] || null,
    y_col: numericCols[0] || "(Row Count)",
    color_col: "None",
    aggregation: "sum",
    top_n: 12,
    title: "",
    x_label: "",
    y_label: "",
    filter_col: "None",
    filter_val: "All",
    theme_mode: darkMode ? "dark" : "light",
  });

  const [payload, setPayload] = useState<ChartPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [aiPrompt, setAiPrompt] = useState("");
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [filterValues, setFilterValues] = useState<string[]>([]);

  useEffect(() => {
    if (!overview) return;
    setConfig((prev) => ({
      ...prev,
      x_col: dtCols[0] || catCols[0] || allCols[0] || null,
      y_col: numericCols[0] || "(Row Count)",
      theme_mode: darkMode ? "dark" : "light",
    }));
  }, [overview?.dataset.id, darkMode]);

  useEffect(() => {
    if (!datasetId || !overview) return;
    setLoading(true);
    setError(null);
    buildChart(datasetId, { ...config, theme_mode: darkMode ? "dark" : "light" })
      .then((res) => setPayload(res))
      .catch((err) => {
        setPayload(null);
        setError(err?.message || "Invalid column combination for this chart.");
      })
      .finally(() => setLoading(false));
  }, [datasetId, config, darkMode]);

  useEffect(() => {
    if (!overview || !config.filter_col || config.filter_col === "None") {
      setFilterValues([]);
      return;
    }
    const vals = Array.from(
      new Set(
        overview.preview_rows
          .map((r) => r[config.filter_col!])
          .filter((v) => v !== null && v !== undefined)
          .map(String)
      )
    );
    setFilterValues(vals.slice(0, 25));
  }, [config.filter_col, overview]);

  if (!datasetId || !overview) {
    return (
      <div className="rounded-2xl border border-[#E8EDF4] bg-white p-8 text-center text-sm text-[#8290A5]">
        Upload a dataset to enter the Interactive Visualization Studio.
      </div>
    );
  }

  const handleAiChartPrompt = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!aiPrompt.trim()) return;
    setLoading(true);
    try {
      const res: any = await sendAiChat(datasetId, aiPrompt.trim());
      if (res.meta?.chart_payload) {
        const nextCfg = res.meta.chart_payload.config;
        setConfig((prev) => ({ ...prev, ...nextCfg }));
        setPayload(res.meta.chart_payload);
        setError(null);
      } else {
        setError("Try specifying a chart type and column, e.g., 'Generate a bar chart of Sales by Region'.");
      }
    } catch (err: any) {
      setError(err?.message || "Could not generate chart from prompt.");
    } finally {
      setLoading(false);
    }
  };

  const handleSave = async () => {
    await saveChart(datasetId, {
      ...config,
      title: config.title?.trim() || payload?.config?.title || config.chart_type,
    });
    setSavedNotice("Saved to History & Multi-Chart PDF bundle!");
    setTimeout(() => setSavedNotice(null), 2500);
  };

  const handleQuickExport = async (fmt: "png" | "svg" | "pdf" | "csv") => {
    const { blob, filename } = await exportChartBlob(datasetId, config, fmt);
    triggerBlobDownload(blob, filename);
  };

  const cardCls = darkMode
    ? "border-slate-800 bg-slate-900 text-slate-100"
    : "border-[#E8EDF4] bg-white text-[#17243A] shadow-[0_2px_12px_rgba(23,36,58,0.04)]";

  const xOptions =
    config.chart_type === "Scatter Plot" || config.chart_type === "Histogram" || config.chart_type === "Distribution Plot"
      ? numericCols.length
        ? numericCols
        : allCols
      : [...dtCols, ...catCols, ...numericCols];

  return (
    <div className="space-y-4">
      {/* AI Natural Language Chart Request Bar */}
      <form onSubmit={handleAiChartPrompt} className={`flex flex-wrap items-center gap-3 rounded-2xl border p-3.5 ${cardCls}`}>
        <div className="flex items-center gap-2 text-xs font-bold text-[#7955D9]">
          <Sparkles className="h-4 w-4" />
          <span>AI Chart Studio</span>
        </div>
        <input
          value={aiPrompt}
          onChange={(e) => setAiPrompt(e.target.value)}
          placeholder="Ask AI to build a chart (e.g., 'Generate a donut chart by category' or 'Show monthly trend line')..."
          className={`min-w-[240px] flex-1 rounded-xl border px-3 py-2 text-xs outline-none ${
            darkMode ? "border-slate-700 bg-slate-800 text-white" : "border-[#E8EDF4] bg-[#F6F8FC] text-[#17243A]"
          }`}
        />
        <button
          type="submit"
          className="rounded-xl bg-[#7955D9] px-4 py-2 text-xs font-semibold text-white hover:bg-[#6642C4]"
        >
          Generate with AI
        </button>
      </form>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Left Chart Canvas + Export Bar (Screenshot 7) */}
        <div className="space-y-4 lg:col-span-8">
          {loading && (
            <div className="flex h-80 items-center justify-center rounded-2xl border border-[#E8EDF4] bg-white">
              <Loader2 className="h-6 w-6 animate-spin text-[#3765E8]" />
            </div>
          )}

          {!loading && error && (
            <div className="rounded-2xl border border-amber-200 bg-amber-50 p-6 text-xs text-amber-900">
              <b>Chart Configuration Notice:</b> {error}
            </div>
          )}

          {!loading && payload && (
            <>
              <PlotlyChart
                datasetId={datasetId}
                payload={payload}
                height={430}
                darkMode={darkMode}
                onExplainChart={onExplainChart}
              />

              {/* Dedicated Visible Export Toolbar (Screenshot 9 / Phase 11) */}
              <div className={`flex flex-wrap items-center justify-between gap-2 rounded-2xl border p-3.5 ${cardCls}`}>
                <span className="text-xs font-semibold text-[#8290A5]">Export this visualization:</span>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    onClick={() => handleQuickExport("png")}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-[#E8EDF4] px-3 py-1.5 text-xs font-semibold hover:bg-[#EEF3FD] hover:text-[#3765E8]"
                  >
                    <ImageIcon className="h-3.5 w-3.5 text-[#3765E8]" />
                    PNG
                  </button>
                  <button
                    onClick={() => handleQuickExport("svg")}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-[#E8EDF4] px-3 py-1.5 text-xs font-semibold hover:bg-[#F3EFFC] hover:text-[#7955D9]"
                  >
                    <ImageIcon className="h-3.5 w-3.5 text-[#7955D9]" />
                    SVG
                  </button>
                  <button
                    onClick={() => handleQuickExport("pdf")}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-[#E8EDF4] px-3 py-1.5 text-xs font-semibold hover:bg-[#E9F7F2] hover:text-[#21A67A]"
                  >
                    <FileText className="h-3.5 w-3.5 text-[#21A67A]" />
                    Chart PDF
                  </button>
                  <button
                    onClick={() => handleQuickExport("csv")}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-[#E8EDF4] px-3 py-1.5 text-xs font-semibold hover:bg-[#EAF8F7] hover:text-[#35B6B1]"
                  >
                    <Download className="h-3.5 w-3.5 text-[#35B6B1]" />
                    Data CSV
                  </button>
                  <button
                    onClick={handleSave}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-[#3765E8] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#2954D1]"
                  >
                    <Bookmark className="h-3.5 w-3.5" />
                    Save Chart
                  </button>
                </div>
              </div>
              {savedNotice && <div className="rounded-xl bg-[#E9F7F2] px-3 py-2 text-xs text-[#21A67A]">{savedNotice}</div>}
            </>
          )}
        </div>

        {/* Right Interactive Controls Drawer (Screenshot 7) */}
        <div className={`space-y-3 rounded-2xl border p-4 lg:col-span-4 ${cardCls}`}>
          <h3 className="text-sm font-bold">Chart Configuration</h3>

          <div>
            <label className="text-[11px] font-semibold text-[#8290A5]">Chart Type (12 Types)</label>
            <select
              value={config.chart_type}
              onChange={(e) => setConfig({ ...config, chart_type: e.target.value })}
              className="mt-1 w-full rounded-xl border border-[#E8EDF4] bg-white px-3 py-2 text-xs font-medium text-[#17243A]"
            >
              {CHART_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>

          {config.chart_type !== "Correlation Matrix" && (
            <>
              {config.chart_type !== "Box Plot" && (
                <div>
                  <label className="text-[11px] font-semibold text-[#8290A5]">X-Axis / Category</label>
                  <select
                    value={config.x_col || ""}
                    onChange={(e) => setConfig({ ...config, x_col: e.target.value })}
                    className="mt-1 w-full rounded-xl border border-[#E8EDF4] bg-white px-3 py-2 text-xs text-[#17243A]"
                  >
                    {xOptions.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {!["Histogram", "Distribution Plot"].includes(config.chart_type) && (
                <div>
                  <label className="text-[11px] font-semibold text-[#8290A5]">Y-Axis / Metric</label>
                  <select
                    value={config.y_col || ""}
                    onChange={(e) => setConfig({ ...config, y_col: e.target.value })}
                    className="mt-1 w-full rounded-xl border border-[#E8EDF4] bg-white px-3 py-2 text-xs text-[#17243A]"
                  >
                    {config.chart_type === "Scatter Plot" || config.chart_type === "Box Plot" ? (
                      numericCols.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))
                    ) : config.chart_type === "Heatmap" ? (
                      allCols.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))
                    ) : (
                      <>
                        <option value="(Row Count)">(Row Count)</option>
                        {numericCols.map((c) => (
                          <option key={c} value={c}>
                            {c}
                          </option>
                        ))}
                      </>
                    )}
                  </select>
                </div>
              )}

              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <label className="text-[11px] font-semibold text-[#8290A5]">Group / Color</label>
                  <select
                    value={config.color_col || "None"}
                    onChange={(e) => setConfig({ ...config, color_col: e.target.value })}
                    className="mt-1 w-full rounded-xl border border-[#E8EDF4] bg-white px-2.5 py-2 text-xs text-[#17243A]"
                  >
                    <option value="None">None</option>
                    {catCols.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="text-[11px] font-semibold text-[#8290A5]">Aggregation</label>
                  <select
                    value={config.aggregation || "sum"}
                    onChange={(e) => setConfig({ ...config, aggregation: e.target.value })}
                    className="mt-1 w-full rounded-xl border border-[#E8EDF4] bg-white px-2.5 py-2 text-xs text-[#17243A]"
                  >
                    <option value="sum">Sum</option>
                    <option value="mean">Average</option>
                    <option value="median">Median</option>
                    <option value="max">Max</option>
                    <option value="min">Min</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="text-[11px] font-semibold text-[#8290A5]">Top Categories: {config.top_n}</label>
                <input
                  type="range"
                  min={5}
                  max={25}
                  value={config.top_n || 12}
                  onChange={(e) => setConfig({ ...config, top_n: Number(e.target.value) })}
                  className="mt-1 w-full accent-[#3765E8]"
                />
              </div>
            </>
          )}

          <div className="grid grid-cols-2 gap-2.5 border-t border-[#E8EDF4] pt-3">
            <div>
              <label className="text-[11px] font-semibold text-[#8290A5]">Filter Column</label>
              <select
                value={config.filter_col || "None"}
                onChange={(e) => setConfig({ ...config, filter_col: e.target.value, filter_val: "All" })}
                className="mt-1 w-full rounded-xl border border-[#E8EDF4] bg-white px-2.5 py-2 text-xs text-[#17243A]"
              >
                <option value="None">No filter</option>
                {catCols.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-[11px] font-semibold text-[#8290A5]">Filter Value</label>
              <select
                value={config.filter_val || "All"}
                disabled={!config.filter_col || config.filter_col === "None"}
                onChange={(e) => setConfig({ ...config, filter_val: e.target.value })}
                className="mt-1 w-full rounded-xl border border-[#E8EDF4] bg-white px-2.5 py-2 text-xs text-[#17243A] disabled:opacity-50"
              >
                <option value="All">All</option>
                {filterValues.map((v) => (
                  <option key={v} value={v}>
                    {v}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="space-y-2 border-t border-[#E8EDF4] pt-3">
            <input
              value={config.title || ""}
              onChange={(e) => setConfig({ ...config, title: e.target.value })}
              placeholder="Custom chart title..."
              className="w-full rounded-xl border border-[#E8EDF4] bg-[#F6F8FC] px-3 py-2 text-xs text-[#17243A] outline-none"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                value={config.x_label || ""}
                onChange={(e) => setConfig({ ...config, x_label: e.target.value })}
                placeholder="X-axis label"
                className="rounded-xl border border-[#E8EDF4] bg-[#F6F8FC] px-2.5 py-1.5 text-xs text-[#17243A] outline-none"
              />
              <input
                value={config.y_label || ""}
                onChange={(e) => setConfig({ ...config, y_label: e.target.value })}
                placeholder="Y-axis label"
                className="rounded-xl border border-[#E8EDF4] bg-[#F6F8FC] px-2.5 py-1.5 text-xs text-[#17243A] outline-none"
              />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

