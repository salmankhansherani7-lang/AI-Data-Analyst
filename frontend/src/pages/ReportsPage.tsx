import React, { useEffect, useState } from "react";
import {
  Download,
  FileSpreadsheet,
  FileText,
  Image as ImageIcon,
  Loader2,
  RefreshCw,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import {
  downloadDatasetExport,
  exportChartBlob,
  generatePdfReportBlob,
  getHistory,
  triggerBlobDownload,
} from "../api/client";
import type { ChartConfig, OverviewResponse } from "../types";

interface ReportsPageProps {
  datasetId: string | null;
  overview: OverviewResponse | null;
  darkMode: boolean;
}

export const ReportsPage: React.FC<ReportsPageProps> = ({ datasetId, overview, darkMode }) => {
  const [reportType, setReportType] = useState<"complete" | "executive" | "statistical" | "quality" | "multi_chart">("complete");
  const [includeCharts, setIncludeCharts] = useState(true);
  const [includeAi, setIncludeAi] = useState(true);
  const [customNotes, setCustomNotes] = useState("");
  const [zoom, setZoom] = useState(100);
  const [savedCharts, setSavedCharts] = useState<any[]>([]);
  const [selectedChartIndices, setSelectedChartIndices] = useState<number[]>([0]);

  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [notice, setNotice] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const availableCharts: { label: string; config: ChartConfig }[] = [
    ...(overview?.charts || []).map((c) => ({
      label: c.config?.title || c.config?.chart_type || "Overview Chart",
      config: c.config,
    })),
    ...savedCharts.map((c) => ({
      label: `[Saved] ${c.title}`,
      config: c.config,
    })),
  ];

  useEffect(() => {
    if (!datasetId) return;
    getHistory()
      .then((h) => setSavedCharts((h.visualizations || []).filter((v: any) => v.dataset_id === datasetId)))
      .catch(() => setSavedCharts([]));
  }, [datasetId]);

  const selectedChartConfigs = selectedChartIndices
    .map((idx) => availableCharts[idx]?.config)
    .filter(Boolean);

  const buildPreview = async () => {
    if (!datasetId) return;
    if (reportType === "multi_chart" && selectedChartConfigs.length === 0) {
      setNotice({ type: "error", text: "Select at least one chart for Multi-Chart PDF." });
      return;
    }
    setLoadingPreview(true);
    setNotice(null);
    try {
      const blob = await generatePdfReportBlob(datasetId, {
        report_type: reportType,
        include_charts: includeCharts,
        include_ai_insights: includeAi,
        custom_notes: customNotes,
        chart_configs: reportType === "multi_chart" ? selectedChartConfigs : [],
        inline: true,
      });
      setPreviewUrl((old) => {
        if (old) URL.revokeObjectURL(old);
        return URL.createObjectURL(blob);
      });
    } catch (err: any) {
      setNotice({ type: "error", text: err?.message || "Could not render PDF preview." });
    } finally {
      setLoadingPreview(false);
    }
  };

  useEffect(() => {
    if (datasetId && overview) {
      buildPreview();
    }
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [datasetId, reportType]);

  const handleDownloadPdf = async () => {
    if (!datasetId || !overview) return;
    setDownloading(true);
    setNotice(null);
    try {
      const blob = await generatePdfReportBlob(datasetId, {
        report_type: reportType,
        include_charts: includeCharts,
        include_ai_insights: includeAi,
        custom_notes: customNotes,
        chart_configs: reportType === "multi_chart" ? selectedChartConfigs : [],
        inline: false,
      });
      const base = overview.dataset.name.replace(/\.[^/.]+$/, "");
      triggerBlobDownload(blob, `${base}_${reportType}_report.pdf`);
      setNotice({ type: "success", text: `Downloaded ${base}_${reportType}_report.pdf successfully!` });
    } catch (err: any) {
      setNotice({ type: "error", text: err?.message || "PDF download failed." });
    } finally {
      setDownloading(false);
    }
  };

  if (!datasetId || !overview) {
    return (
      <div className="rounded-2xl border border-[#E8EDF4] bg-white p-8 text-center text-sm text-[#8290A5]">
        Upload a dataset to preview and download PDF reports, PNG/SVG charts, CSV, Excel, and JSON exports.
      </div>
    );
  }

  const cardCls = darkMode
    ? "border-slate-800 bg-slate-900 text-slate-100"
    : "border-[#E8EDF4] bg-white text-[#17243A] shadow-[0_2px_12px_rgba(23,36,58,0.04)]";

  return (
    <div className="space-y-5">
      {/* Top PDF Viewer Toolbar matching Screenshot 9 */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-[#172B4D] px-4 py-3 text-white shadow-md">
        <div className="flex items-center gap-3">
          <button
            onClick={handleDownloadPdf}
            disabled={downloading}
            className="inline-flex items-center gap-2 rounded-xl bg-[#3765E8] px-4 py-2 text-xs font-bold uppercase tracking-wide text-white shadow hover:bg-[#2954D1] disabled:opacity-60"
          >
            <Download className="h-4 w-4" />
            <span>{downloading ? "Building PDF..." : "Download PDF"}</span>
          </button>
          <select
            value={reportType}
            onChange={(e) => setReportType(e.target.value as any)}
            className="rounded-xl border border-white/15 bg-white/10 px-3 py-2 text-xs font-semibold text-white outline-none"
          >
            <option value="complete" className="text-[#17243A]">Complete Analytics Report</option>
            <option value="executive" className="text-[#17243A]">Executive Summary Report</option>
            <option value="statistical" className="text-[#17243A]">Statistical Analysis Report</option>
            <option value="quality" className="text-[#17243A]">Data Quality Report</option>
            <option value="multi_chart" className="text-[#17243A]">Multi-Chart PDF Bundle</option>
          </select>
        </div>

        <div className="flex items-center gap-2 text-xs">
          <button
            onClick={() => setZoom((z) => Math.max(75, z - 15))}
            className="rounded-lg bg-white/10 p-1.5 hover:bg-white/20"
            title="Zoom out"
          >
            <ZoomOut className="h-4 w-4" />
          </button>
          <span className="w-12 text-center font-semibold">{zoom}%</span>
          <button
            onClick={() => setZoom((z) => Math.min(130, z + 15))}
            className="rounded-lg bg-white/10 p-1.5 hover:bg-white/20"
            title="Zoom in"
          >
            <ZoomIn className="h-4 w-4" />
          </button>
          <button
            onClick={buildPreview}
            disabled={loadingPreview}
            className="ml-2 inline-flex items-center gap-1.5 rounded-lg bg-white/10 px-3 py-1.5 font-medium hover:bg-white/20"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loadingPreview ? "animate-spin" : ""}`} />
            Refresh Preview
          </button>
        </div>
      </div>

      {notice && (
        <div
          className={`rounded-xl px-4 py-2.5 text-xs font-semibold ${
            notice.type === "success" ? "bg-[#E9F7F2] text-[#21A67A]" : "bg-red-50 text-red-700"
          }`}
        >
          {notice.text}
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Live Embedded PDF Preview matching Screenshot 9 */}
        <div className={`overflow-hidden rounded-2xl border p-3 lg:col-span-8 ${cardCls}`}>
          {loadingPreview ? (
            <div className="flex h-[580px] flex-col items-center justify-center gap-2 text-xs text-[#8290A5]">
              <Loader2 className="h-7 w-7 animate-spin text-[#3765E8]" />
              <span>Rendering multi-page ReportLab PDF preview...</span>
            </div>
          ) : previewUrl ? (
            <div className="h-[600px] w-full overflow-auto rounded-xl bg-slate-800/90 p-3">
              <iframe
                src={`${previewUrl}#zoom=${zoom}`}
                title="PDF Report Preview"
                className="h-full w-full rounded-lg bg-white shadow-2xl"
              />
            </div>
          ) : (
            <div className="flex h-[580px] items-center justify-center text-xs text-[#8290A5]">
              Click Refresh Preview to render PDF.
            </div>
          )}
        </div>

        {/* Right Controls + Chart & Dataset Export System */}
        <div className="space-y-4 lg:col-span-4">
          <div className={`space-y-3 rounded-2xl border p-4 ${cardCls}`}>
            <h3 className="text-sm font-bold">Report Configuration</h3>
            <label className="flex items-center gap-2 text-xs">
              <input
                type="checkbox"
                checked={includeCharts}
                onChange={(e) => setIncludeCharts(e.target.checked)}
              />
              Include embedded summary charts
            </label>
            <label className="flex items-center gap-2 text-xs">
              <input
                type="checkbox"
                checked={includeAi}
                onChange={(e) => setIncludeAi(e.target.checked)}
              />
              Include AI insights & recommendations
            </label>

            {reportType === "multi_chart" && (
              <div className="space-y-1.5 border-t border-[#E8EDF4] pt-2">
                <p className="text-[11px] font-semibold text-[#8290A5]">Select Charts for Bundle:</p>
                {availableCharts.map((c, idx) => (
                  <label key={idx} className="flex items-center gap-2 text-xs">
                    <input
                      type="checkbox"
                      checked={selectedChartIndices.includes(idx)}
                      onChange={(e) =>
                        setSelectedChartIndices((prev) =>
                          e.target.checked ? [...prev, idx] : prev.filter((x) => x !== idx)
                        )
                      }
                    />
                    <span className="truncate">{c.label}</span>
                  </label>
                ))}
              </div>
            )}

            <textarea
              value={customNotes}
              onChange={(e) => setCustomNotes(e.target.value)}
              rows={3}
              placeholder="Optional analyst notes or executive recommendations..."
              className="w-full rounded-xl border border-[#E8EDF4] bg-[#F6F8FC] p-2.5 text-xs text-[#17243A] outline-none"
            />
            <button
              onClick={buildPreview}
              className="w-full rounded-xl bg-[#EEF3FD] py-2 text-xs font-semibold text-[#3765E8] hover:bg-[#E1EBFC]"
            >
              Update PDF Preview
            </button>
          </div>

          {/* Dataset Exports */}
          <div className={`space-y-2.5 rounded-2xl border p-4 ${cardCls}`}>
            <h3 className="text-sm font-bold">Dataset Exports</h3>
            <div className="grid grid-cols-2 gap-2">
              <button
                onClick={() => downloadDatasetExport(datasetId, "csv_original", `${overview.dataset.name}_original.csv`)}
                className="flex items-center justify-center gap-1.5 rounded-xl border border-[#E8EDF4] py-2 text-xs font-semibold hover:bg-[#F6F8FC]"
              >
                <FileSpreadsheet className="h-3.5 w-3.5 text-[#3765E8]" />
                Original CSV
              </button>
              <button
                onClick={() => downloadDatasetExport(datasetId, "csv_cleaned", `${overview.dataset.name}_cleaned.csv`)}
                className="flex items-center justify-center gap-1.5 rounded-xl border border-[#E8EDF4] py-2 text-xs font-semibold hover:bg-[#F6F8FC]"
              >
                <FileSpreadsheet className="h-3.5 w-3.5 text-[#21A67A]" />
                Cleaned CSV
              </button>
              <button
                onClick={() => downloadDatasetExport(datasetId, "xlsx", `${overview.dataset.name}.xlsx`)}
                className="flex items-center justify-center gap-1.5 rounded-xl border border-[#E8EDF4] py-2 text-xs font-semibold hover:bg-[#F6F8FC]"
              >
                <FileSpreadsheet className="h-3.5 w-3.5 text-[#7955D9]" />
                Excel (.xlsx)
              </button>
              <button
                onClick={() => downloadDatasetExport(datasetId, "json", `${overview.dataset.name}.json`)}
                className="flex items-center justify-center gap-1.5 rounded-xl border border-[#E8EDF4] py-2 text-xs font-semibold hover:bg-[#F6F8FC]"
              >
                <FileText className="h-3.5 w-3.5 text-[#35B6B1]" />
                JSON
              </button>
            </div>
          </div>

          {/* Individual Chart Exports (PNG / SVG / PDF) */}
          <div className={`space-y-2.5 rounded-2xl border p-4 ${cardCls}`}>
            <h3 className="text-sm font-bold">Individual Chart Exports</h3>
            {availableCharts.length === 0 ? (
              <p className="text-xs text-[#8290A5]">No charts available for this dataset.</p>
            ) : (
              <div className="max-h-56 space-y-2 overflow-y-auto pr-1">
                {availableCharts.map((c, idx) => (
                  <div key={idx} className="rounded-xl border border-[#E8EDF4] bg-[#F6F8FC] p-2.5">
                    <p className="truncate text-xs font-semibold text-[#17243A]">{c.label}</p>
                    <div className="mt-2 flex gap-1.5">
                      {(["png", "svg", "pdf", "csv"] as const).map((fmt) => (
                        <button
                          key={fmt}
                          onClick={async () => {
                            const { blob, filename } = await exportChartBlob(datasetId, c.config, fmt);
                            triggerBlobDownload(blob, filename);
                          }}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#E8EDF4] bg-white px-2 py-1 text-[10.5px] font-bold uppercase text-[#3765E8] hover:bg-[#EEF3FD]"
                        >
                          <ImageIcon className="h-3 w-3" />
                          {fmt}
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

