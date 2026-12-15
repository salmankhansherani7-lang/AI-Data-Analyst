import React, { useEffect, useState } from "react";
import { BarChart3, Clock, Database, FileText, Search } from "lucide-react";
import { exportChartBlob, getHistory, triggerBlobDownload } from "../api/client";
import type { PageId } from "../types";

interface HistoryPageProps {
  onSelectDataset: (id: string) => void;
  onNavigate: (page: PageId) => void;
  darkMode: boolean;
}

export const HistoryPage: React.FC<HistoryPageProps> = ({ onSelectDataset, onNavigate, darkMode }) => {
  const [history, setHistory] = useState<{ datasets: any[]; visualizations: any[]; reports: any[] }>({
    datasets: [],
    visualizations: [],
    reports: [],
  });
  const [query, setQuery] = useState("");

  useEffect(() => {
    getHistory().then(setHistory).catch(() => {});
  }, []);

  const q = query.trim().toLowerCase();
  const cardCls = darkMode
    ? "border-slate-800 bg-slate-900 text-slate-100"
    : "border-[#E8EDF4] bg-white text-[#17243A] shadow-[0_2px_12px_rgba(23,36,58,0.04)]";

  return (
    <div className="space-y-5">
      <div className={`flex items-center gap-3 rounded-2xl border p-4 ${cardCls}`}>
        <Search className="h-4 w-4 text-[#8290A5]" />
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search uploaded datasets, saved charts, or generated reports..."
          className="flex-1 bg-transparent text-xs outline-none"
        />
      </div>

      {/* Uploaded Datasets History */}
      <div className={`rounded-2xl border p-5 ${cardCls}`}>
        <h3 className="flex items-center gap-2 text-sm font-bold">
          <Database className="h-4 w-4 text-[#3765E8]" />
          Dataset Sessions ({history.datasets.length})
        </h3>
        {history.datasets.length === 0 ? (
          <p className="mt-2 text-xs text-[#8290A5]">No dataset sessions recorded yet.</p>
        ) : (
          <div className="mt-3 space-y-2">
            {history.datasets
              .filter((d) => !q || d.name.toLowerCase().includes(q))
              .map((d) => (
                <div
                  key={d.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E8EDF4] bg-[#F6F8FC] px-3.5 py-2.5 text-xs text-[#17243A]"
                >
                  <div>
                    <span className="font-bold">{d.name}</span>{" "}
                    <span className="ml-2 rounded bg-[#EEF3FD] px-2 py-0.5 text-[10px] font-bold text-[#3765E8]">
                      {d.file_format}
                    </span>
                    <div className="mt-0.5 flex items-center gap-2 text-[11px] text-[#8290A5]">
                      <Clock className="h-3 w-3" />
                      <span>{d.updated_at}</span>
                      <span>• {d.row_count.toLocaleString()} rows × {d.col_count} cols</span>
                    </div>
                  </div>
                  <button
                    onClick={() => {
                      onSelectDataset(d.id);
                      onNavigate("overview");
                    }}
                    className="rounded-xl bg-[#3765E8] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#2954D1]"
                  >
                    Reopen Session
                  </button>
                </div>
              ))}
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {/* Saved Charts */}
        <div className={`rounded-2xl border p-5 ${cardCls}`}>
          <h3 className="flex items-center gap-2 text-sm font-bold">
            <BarChart3 className="h-4 w-4 text-[#7955D9]" />
            Saved Visualizations ({history.visualizations.length})
          </h3>
          {history.visualizations.length === 0 ? (
            <p className="mt-2 text-xs text-[#8290A5]">Save charts in Visualization Studio to access them here.</p>
          ) : (
            <div className="mt-3 space-y-2">
              {history.visualizations
                .filter((v) => !q || v.title.toLowerCase().includes(q))
                .map((v) => (
                  <div key={v.id} className="flex items-center justify-between rounded-xl border border-[#E8EDF4] bg-[#F6F8FC] px-3 py-2 text-xs text-[#17243A]">
                    <div>
                      <div className="font-semibold">{v.title}</div>
                      <div className="text-[11px] text-[#8290A5]">
                        {v.chart_type} • {v.created_at}
                      </div>
                    </div>
                    <div className="flex gap-1.5">
                      <button
                        onClick={async () => {
                          const { blob, filename } = await exportChartBlob(v.dataset_id, v.config, "png");
                          triggerBlobDownload(blob, filename);
                        }}
                        className="rounded-lg border border-[#E8EDF4] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#3765E8]"
                      >
                        PNG
                      </button>
                      <button
                        onClick={async () => {
                          const { blob, filename } = await exportChartBlob(v.dataset_id, v.config, "pdf");
                          triggerBlobDownload(blob, filename);
                        }}
                        className="rounded-lg border border-[#E8EDF4] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#21A67A]"
                      >
                        PDF
                      </button>
                    </div>
                  </div>
                ))}
            </div>
          )}
        </div>

        {/* Generated Reports */}
        <div className={`rounded-2xl border p-5 ${cardCls}`}>
          <h3 className="flex items-center gap-2 text-sm font-bold">
            <FileText className="h-4 w-4 text-[#21A67A]" />
            Generated PDF Reports ({history.reports.length})
          </h3>
          {history.reports.length === 0 ? (
            <p className="mt-2 text-xs text-[#8290A5]">Generated PDF downloads will appear here.</p>
          ) : (
            <div className="mt-3 space-y-2">
              {history.reports
                .filter((r) => !q || r.title.toLowerCase().includes(q))
                .map((r) => (
                  <div key={r.id} className="flex items-center justify-between rounded-xl border border-[#E8EDF4] bg-[#F6F8FC] px-3 py-2 text-xs text-[#17243A]">
                    <div>
                      <div className="font-semibold">{r.title}</div>
                      <div className="text-[11px] text-[#8290A5]">
                        {r.file_name} • {r.created_at}
                      </div>
                    </div>
                    <button
                      onClick={() => {
                        onSelectDataset(r.dataset_id);
                        onNavigate("reports");
                      }}
                      className="rounded-lg border border-[#E8EDF4] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#3765E8]"
                    >
                      Open Reports
                    </button>
                  </div>
                ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

