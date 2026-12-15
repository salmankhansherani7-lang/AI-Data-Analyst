import React, { useEffect, useRef, useState } from "react";
import Plotly from "plotly.js-dist-min";
import { Download, FileSpreadsheet, FileText, Image as ImageIcon, MoreHorizontal, Sparkles } from "lucide-react";
import type { ChartConfig, ChartPayload } from "../types";
import { exportChartBlob, triggerBlobDownload } from "../api/client";

interface PlotlyChartProps {
  datasetId: string;
  payload: ChartPayload;
  height?: number;
  darkMode?: boolean;
  onExplainChart?: (config: ChartConfig) => void;
}

export const PlotlyChart: React.FC<PlotlyChartProps> = ({
  datasetId,
  payload,
  height = 320,
  darkMode = false,
  onExplainChart,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const [exporting, setExporting] = useState<string | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || !payload?.figure) return;

    const layout = {
      ...payload.figure.layout,
      autosize: true,
      height,
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: darkMode ? "rgba(15, 23, 42, 0.3)" : "#FFFFFF",
      font: {
        ...(payload.figure.layout?.font as object),
        color: darkMode ? "#F1F5F9" : "#17243A",
        family: "Inter, sans-serif",
      },
    };

    Plotly.newPlot(el, payload.figure.data as any[], layout as any, {
      responsive: true,
      displayModeBar: true,
      displaylogo: false,
      modeBarButtonsToRemove: ["lasso2d", "select2d"],
    });

    const observer = new ResizeObserver(() => {
      if (el) Plotly.Plots.resize(el);
    });
    observer.observe(el);

    return () => {
      observer.disconnect();
      Plotly.purge(el);
    };
  }, [payload, height, darkMode]);

  const handleExport = async (fmt: "png" | "svg" | "csv" | "pdf") => {
    setExporting(fmt);
    setExportError(null);
    try {
      const { blob, filename } = await exportChartBlob(datasetId, payload.config, fmt);
      triggerBlobDownload(blob, filename);
      setMenuOpen(false);
    } catch (err: any) {
      setExportError(err?.message || "Export failed");
    } finally {
      setExporting(null);
    }
  };

  const title = payload.config?.title || payload.config?.chart_type || "Chart";

  return (
    <div
      className={`relative rounded-2xl border p-4 transition-shadow ${
        darkMode
          ? "border-slate-700/80 bg-slate-900 shadow-sm"
          : "border-[#E8EDF4] bg-white shadow-[0_2px_12px_rgba(23,36,58,0.04)] hover:shadow-[0_6px_20px_rgba(23,36,58,0.06)]"
      }`}
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <div className="min-w-0">
          <h4 className={`truncate text-sm font-semibold ${darkMode ? "text-slate-100" : "text-[#17243A]"}`}>
            {title}
          </h4>
          <p className="text-xs text-[#8290A5]">{payload.config?.chart_type}</p>
        </div>
        <div className="flex items-center gap-1.5">
          {onExplainChart && (
            <button
              onClick={() => onExplainChart(payload.config)}
              title="Ask AI to explain this chart"
              className="inline-flex items-center gap-1 rounded-lg border border-[#E8EDF4] bg-[#F6F8FC] px-2.5 py-1.5 text-xs font-medium text-[#3765E8] transition hover:bg-[#EEF3FD]"
            >
              <Sparkles className="h-3.5 w-3.5" />
              Explain
            </button>
          )}
          <div className="relative">
            <button
              onClick={() => setMenuOpen((prev) => !prev)}
              title="Export chart"
              className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                darkMode
                  ? "border-slate-700 bg-slate-800 text-slate-200 hover:bg-slate-700"
                  : "border-[#E8EDF4] bg-white text-[#17243A] hover:bg-[#F6F8FC]"
              }`}
            >
              <Download className="h-3.5 w-3.5 text-[#3765E8]" />
              <span>Export</span>
              <MoreHorizontal className="h-3.5 w-3.5 text-[#8290A5]" />
            </button>
            {menuOpen && (
              <div
                className={`absolute right-0 z-30 mt-1.5 w-48 rounded-xl border p-1.5 shadow-lg ${
                  darkMode ? "border-slate-700 bg-slate-800 text-slate-100" : "border-[#E8EDF4] bg-white text-[#17243A]"
                }`}
              >
                <button
                  disabled={!!exporting}
                  onClick={() => handleExport("png")}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs font-medium hover:bg-[#F6F8FC] hover:text-[#3765E8]"
                >
                  <ImageIcon className="h-3.5 w-3.5 text-[#3765E8]" />
                  {exporting === "png" ? "Exporting PNG..." : "Download PNG"}
                </button>
                <button
                  disabled={!!exporting}
                  onClick={() => handleExport("svg")}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs font-medium hover:bg-[#F6F8FC] hover:text-[#7955D9]"
                >
                  <ImageIcon className="h-3.5 w-3.5 text-[#7955D9]" />
                  {exporting === "svg" ? "Exporting SVG..." : "Download SVG"}
                </button>
                <button
                  disabled={!!exporting}
                  onClick={() => handleExport("pdf")}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs font-medium hover:bg-[#F6F8FC] hover:text-[#21A67A]"
                >
                  <FileText className="h-3.5 w-3.5 text-[#21A67A]" />
                  {exporting === "pdf" ? "Generating PDF..." : "Export Chart PDF"}
                </button>
                <button
                  disabled={!!exporting}
                  onClick={() => handleExport("csv")}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs font-medium hover:bg-[#F6F8FC] hover:text-[#35B6B1]"
                >
                  <FileSpreadsheet className="h-3.5 w-3.5 text-[#35B6B1]" />
                  {exporting === "csv" ? "Exporting CSV..." : "Download Data CSV"}
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {exportError && (
        <div className="mb-2 rounded-lg bg-red-50 px-2.5 py-1 text-xs text-red-600">{exportError}</div>
      )}

      <div ref={containerRef} className="w-full" style={{ minHeight: height }} />
    </div>
  );
};

