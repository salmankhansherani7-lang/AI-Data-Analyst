import React, { useEffect, useState } from "react";
import {
  ArrowUpDown,
  Check,
  Download,
  FileSpreadsheet,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
} from "lucide-react";
import {
  cleanDataset,
  downloadDatasetExport,
  getDatasetRows,
  switchExcelSheet,
  toggleCleanedView,
} from "../api/client";
import { UploadDropzone } from "../components/UploadDropzone";
import type { DatasetListItem, OverviewResponse } from "../types";

interface DataManagementPageProps {
  datasets: DatasetListItem[];
  activeDatasetId: string | null;
  overview: OverviewResponse | null;
  onSelectDataset: (id: string) => void;
  onDeleteDataset: (id: string) => void;
  onUploaded: (items: DatasetListItem[]) => void;
  onRefreshOverview: () => void;
  globalSearch: string;
  darkMode: boolean;
}

export const DataManagementPage: React.FC<DataManagementPageProps> = ({
  datasets,
  activeDatasetId,
  overview,
  onSelectDataset,
  onDeleteDataset,
  onUploaded,
  onRefreshOverview,
  globalSearch,
  darkMode,
}) => {
  const [rowsData, setRowsData] = useState<{
    total_rows: number;
    page: number;
    total_pages: number;
    columns: string[];
    rows: Record<string, any>[];
  } | null>(null);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [search, setSearch] = useState(globalSearch || "");
  const [sortCol, setSortCol] = useState<string>("");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const [selectedCols, setSelectedCols] = useState<string[]>([]);

  // Cleaning state with confirmation modal
  const [cleanForm, setCleanForm] = useState({
    remove_duplicates: true,
    missing_strategy: "fill_median_mode",
    custom_fill_value: "Unknown",
    trim_whitespace: true,
    drop_empty_columns: true,
    parse_dates: false,
  });
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [cleaningBusy, setCleaningBusy] = useState(false);
  const [cleanMessage, setCleanMessage] = useState<string | null>(null);

  useEffect(() => {
    setSearch(globalSearch || "");
    setPage(1);
  }, [globalSearch]);

  useEffect(() => {
    if (overview?.columns) {
      setSelectedCols(overview.columns);
    }
  }, [overview?.dataset.id, overview?.columns]);

  useEffect(() => {
    if (!activeDatasetId) {
      setRowsData(null);
      return;
    }
    getDatasetRows(activeDatasetId, {
      page,
      pageSize,
      search,
      sortCol: sortCol || undefined,
      sortDir,
      columns: selectedCols,
    })
      .then(setRowsData)
      .catch(() => setRowsData(null));
  }, [activeDatasetId, page, pageSize, search, sortCol, sortDir, selectedCols, overview?.dataset.use_cleaned]);

  const handleSort = (col: string) => {
    if (sortCol === col) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortCol(col);
      setSortDir("asc");
    }
  };

  const runCleaning = async () => {
    if (!activeDatasetId) return;
    setCleaningBusy(true);
    try {
      const res = await cleanDataset(activeDatasetId, cleanForm);
      setCleanMessage(res.audit_log.join(" "));
      setConfirmOpen(false);
      onRefreshOverview();
    } finally {
      setCleaningBusy(false);
    }
  };

  const cardCls = darkMode
    ? "border-slate-800 bg-slate-900 text-slate-100"
    : "border-[#E8EDF4] bg-white text-[#17243A] shadow-[0_2px_12px_rgba(23,36,58,0.04)]";

  return (
    <div className="space-y-5">
      {/* Multi-file Upload */}
      <UploadDropzone onUploaded={onUploaded} compact darkMode={darkMode} />

      {/* Dataset Switcher List */}
      <div className={`rounded-2xl border p-5 ${cardCls}`}>
        <h3 className="text-sm font-bold">Uploaded Datasets & Documents ({datasets.length})</h3>
        {datasets.length === 0 ? (
          <p className="mt-2 text-xs text-[#8290A5]">No files uploaded yet.</p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#E8EDF4] text-[#8290A5]">
                  <th className="py-2 pr-4 font-semibold">File Name</th>
                  <th className="py-2 pr-4 font-semibold">Format</th>
                  <th className="py-2 pr-4 font-semibold">Size</th>
                  <th className="py-2 pr-4 font-semibold">Shape</th>
                  <th className="py-2 pr-4 font-semibold">Active Mode</th>
                  <th className="py-2 text-right font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody>
                {datasets.map((d) => {
                  const isActive = d.id === activeDatasetId;
                  return (
                    <tr key={d.id} className="border-b border-[#F1F5F9]">
                      <td className="py-2.5 pr-4 font-semibold">{d.name}</td>
                      <td className="py-2.5 pr-4">
                        <span className="rounded-md bg-[#EEF3FD] px-2 py-0.5 text-[10.5px] font-bold text-[#3765E8]">
                          {d.file_format}
                        </span>
                      </td>
                      <td className="py-2.5 pr-4 text-[#8290A5]">{(d.file_size_bytes / 1024).toFixed(1)} KB</td>
                      <td className="py-2.5 pr-4">
                        {d.row_count.toLocaleString()} × {d.col_count}
                      </td>
                      <td className="py-2.5 pr-4">
                        <span
                          className={`rounded-md px-2 py-0.5 text-[10.5px] font-semibold ${
                            d.use_cleaned ? "bg-[#E9F7F2] text-[#21A67A]" : "bg-[#F6F8FC] text-[#8290A5]"
                          }`}
                        >
                          {d.use_cleaned ? "Cleaned Copy" : "Original"}
                        </span>
                      </td>
                      <td className="py-2.5 text-right">
                        <div className="inline-flex items-center gap-2">
                          <button
                            onClick={() => onSelectDataset(d.id)}
                            className={`rounded-lg px-2.5 py-1 text-xs font-semibold ${
                              isActive
                                ? "bg-[#3765E8] text-white"
                                : "border border-[#E8EDF4] text-[#3765E8] hover:bg-[#EEF3FD]"
                            }`}
                          >
                            {isActive ? "Active" : "Select"}
                          </button>
                          <button
                            onClick={() => onDeleteDataset(d.id)}
                            title="Delete dataset"
                            className="rounded-lg p-1.5 text-[#8290A5] hover:bg-red-50 hover:text-red-600"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {overview && activeDatasetId && (
        <>
          {/* Multi-sheet Excel Switcher & Document Extract Info */}
          {(overview.dataset.metadata?.sheet_names?.length > 1 || overview.dataset.is_document) && (
            <div className={`flex flex-wrap items-center justify-between gap-4 rounded-2xl border p-4 ${cardCls}`}>
              {overview.dataset.metadata?.sheet_names?.length > 1 && (
                <div className="flex items-center gap-2">
                  <FileSpreadsheet className="h-4 w-4 text-[#21A67A]" />
                  <span className="text-xs font-semibold">Excel Sheet:</span>
                  <select
                    value={overview.dataset.metadata?.selected_sheet || ""}
                    onChange={async (e) => {
                      await switchExcelSheet(activeDatasetId, e.target.value);
                      onRefreshOverview();
                    }}
                    className="rounded-xl border border-[#E8EDF4] bg-white px-3 py-1.5 text-xs"
                  >
                    {overview.dataset.metadata.sheet_names.map((sh: string) => (
                      <option key={sh} value={sh}>
                        {sh}
                      </option>
                    ))}
                  </select>
                </div>
              )}
              {overview.dataset.is_document && (
                <div className="text-xs text-[#8290A5]">
                  Extracted <b>{overview.dataset.document_info?.word_count || 0}</b> words across{" "}
                  <b>{overview.dataset.document_info?.page_count || 1}</b> page(s)
                  {overview.dataset.document_info?.ocr_used ? " (via OCR)" : ""}. Ask the AI Assistant questions about this document!
                </div>
              )}
            </div>
          )}

          {/* Explorer + Downloads */}
          <div className={`rounded-2xl border p-5 ${cardCls}`}>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-bold">Record Explorer & Downloads</h3>
                <p className="text-xs text-[#8290A5]">Search, filter columns, sort, paginate, and export filtered or original files.</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() => downloadDatasetExport(activeDatasetId, "csv_original", `${overview.dataset.name}_original.csv`)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#E8EDF4] px-3 py-1.5 text-xs font-semibold hover:bg-[#F6F8FC]"
                >
                  <Download className="h-3.5 w-3.5 text-[#3765E8]" />
                  Original CSV
                </button>
                <button
                  onClick={() =>
                    downloadDatasetExport(
                      activeDatasetId,
                      search || selectedCols.length < overview.columns.length ? "csv_filtered" : "csv_cleaned",
                      `${overview.dataset.name}_export.csv`,
                      search,
                      selectedCols
                    )
                  }
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#E8EDF4] px-3 py-1.5 text-xs font-semibold hover:bg-[#F6F8FC]"
                >
                  <Download className="h-3.5 w-3.5 text-[#21A67A]" />
                  {search ? "Filtered CSV" : "Working CSV"}
                </button>
                <button
                  onClick={() => downloadDatasetExport(activeDatasetId, "xlsx", `${overview.dataset.name}.xlsx`)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#E8EDF4] px-3 py-1.5 text-xs font-semibold hover:bg-[#F6F8FC]"
                >
                  <Download className="h-3.5 w-3.5 text-[#7955D9]" />
                  Excel (.xlsx)
                </button>
                <button
                  onClick={() => downloadDatasetExport(activeDatasetId, "json", `${overview.dataset.name}.json`)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#E8EDF4] px-3 py-1.5 text-xs font-semibold hover:bg-[#F6F8FC]"
                >
                  <Download className="h-3.5 w-3.5 text-[#35B6B1]" />
                  JSON
                </button>
              </div>
            </div>

            {/* Search & Column Filter */}
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <div className="flex items-center gap-2 rounded-xl border border-[#E8EDF4] bg-[#F6F8FC] px-3 py-1.5">
                <Search className="h-3.5 w-3.5 text-[#8290A5]" />
                <input
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value);
                    setPage(1);
                  }}
                  placeholder="Search records..."
                  className="w-56 bg-transparent text-xs outline-none"
                />
              </div>

              <select
                value={pageSize}
                onChange={(e) => {
                  setPageSize(Number(e.target.value));
                  setPage(1);
                }}
                className="rounded-xl border border-[#E8EDF4] bg-white px-3 py-1.5 text-xs"
              >
                <option value={15}>15 rows / page</option>
                <option value={25}>25 rows / page</option>
                <option value={50}>50 rows / page</option>
              </select>

              {overview.dataset.has_cleaned && (
                <button
                  onClick={async () => {
                    await toggleCleanedView(activeDatasetId, !overview.dataset.use_cleaned);
                    onRefreshOverview();
                  }}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#EEF3FD] px-3 py-1.5 text-xs font-semibold text-[#3765E8]"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Switch to {overview.dataset.use_cleaned ? "Original Data" : "Cleaned Copy"}
                </button>
              )}
            </div>

            {/* Column Toggle Chips */}
            <div className="mt-3 flex flex-wrap gap-1.5">
              {overview.columns.map((col) => {
                const active = selectedCols.includes(col);
                return (
                  <button
                    key={col}
                    onClick={() => {
                      setSelectedCols((prev) =>
                        prev.includes(col) ? (prev.length > 1 ? prev.filter((c) => c !== col) : prev) : [...prev, col]
                      );
                      setPage(1);
                    }}
                    className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-medium transition ${
                      active ? "bg-[#EEF3FD] text-[#3765E8]" : "bg-[#F1F5F9] text-[#8290A5]"
                    }`}
                  >
                    {active && <Check className="h-3 w-3" />}
                    {col}
                  </button>
                );
              })}
            </div>

            {/* Paginated Table */}
            {rowsData && (
              <>
                <div className="mt-4 overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-[#E8EDF4] bg-[#F6F8FC] text-[#8290A5]">
                        {rowsData.columns.map((col) => (
                          <th
                            key={col}
                            onClick={() => handleSort(col)}
                            className="cursor-pointer whitespace-nowrap px-3 py-2.5 font-semibold hover:text-[#3765E8]"
                          >
                            <span className="inline-flex items-center gap-1">
                              {col}
                              <ArrowUpDown className="h-3 w-3" />
                            </span>
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {rowsData.rows.map((row, idx) => (
                        <tr key={idx} className="border-b border-[#F1F5F9] hover:bg-[#F6F8FC]/60">
                          {rowsData.columns.map((col) => (
                            <td key={col} className="max-w-[200px] truncate whitespace-nowrap px-3 py-2">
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

                <div className="mt-3 flex items-center justify-between text-xs text-[#8290A5]">
                  <span>
                    Showing page {rowsData.page} of {rowsData.total_pages} ({rowsData.total_rows.toLocaleString()} matching records)
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      disabled={page <= 1}
                      onClick={() => setPage((p) => Math.max(1, p - 1))}
                      className="rounded-lg border border-[#E8EDF4] px-3 py-1 font-medium disabled:opacity-40"
                    >
                      Previous
                    </button>
                    <button
                      disabled={page >= rowsData.total_pages}
                      onClick={() => setPage((p) => p + 1)}
                      className="rounded-lg border border-[#E8EDF4] px-3 py-1 font-medium disabled:opacity-40"
                    >
                      Next
                    </button>
                  </div>
                </div>
              </>
            )}
          </div>

          {/* Schema & Non-Destructive Cleaning */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
            <div className={`rounded-2xl border p-5 lg:col-span-6 ${cardCls}`}>
              <h3 className="text-sm font-bold">Schema & Data Types</h3>
              <div className="mt-3 max-h-72 overflow-y-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#E8EDF4] text-[#8290A5]">
                      <th className="py-2 pr-2 font-semibold">Column</th>
                      <th className="py-2 pr-2 font-semibold">Role</th>
                      <th className="py-2 pr-2 font-semibold">Type</th>
                      <th className="py-2 pr-2 font-semibold">Missing</th>
                      <th className="py-2 font-semibold">Unique</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(overview.dataset.metadata?.schema || []).map((s: any) => (
                      <tr key={s.Column} className="border-b border-[#F1F5F9]">
                        <td className="py-2 pr-2 font-semibold">{s.Column}</td>
                        <td className="py-2 pr-2 text-[#3765E8]">{s["Detected Role"]}</td>
                        <td className="py-2 pr-2 text-[#8290A5]">{s["Pandas Type"]}</td>
                        <td className="py-2 pr-2">{s.Missing} ({s["Missing (%)"]}%)</td>
                        <td className="py-2">{s["Unique Values"]}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className={`rounded-2xl border p-5 lg:col-span-6 ${cardCls}`}>
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-[#7955D9]" />
                <h3 className="text-sm font-bold">Safe Data Cleaning (Creates Separate Copy)</h3>
              </div>
              <p className="mt-1 text-xs text-[#8290A5]">Your original uploaded dataset is preserved intact.</p>

              <div className="mt-4 grid grid-cols-1 gap-2.5 text-xs sm:grid-cols-2">
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={cleanForm.remove_duplicates}
                    onChange={(e) => setCleanForm({ ...cleanForm, remove_duplicates: e.target.checked })}
                  />
                  Remove duplicate rows
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={cleanForm.trim_whitespace}
                    onChange={(e) => setCleanForm({ ...cleanForm, trim_whitespace: e.target.checked })}
                  />
                  Trim text whitespace
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={cleanForm.drop_empty_columns}
                    onChange={(e) => setCleanForm({ ...cleanForm, drop_empty_columns: e.target.checked })}
                  />
                  Drop empty columns
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={cleanForm.parse_dates}
                    onChange={(e) => setCleanForm({ ...cleanForm, parse_dates: e.target.checked })}
                  />
                  Parse date columns
                </label>
              </div>

              <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="text-[11px] font-semibold text-[#8290A5]">Missing Value Strategy</label>
                  <select
                    value={cleanForm.missing_strategy}
                    onChange={(e) => setCleanForm({ ...cleanForm, missing_strategy: e.target.value })}
                    className="mt-1 w-full rounded-xl border border-[#E8EDF4] bg-white px-3 py-2 text-xs"
                  >
                    <option value="none">Leave unchanged</option>
                    <option value="fill_median_mode">Impute Median / Mode</option>
                    <option value="fill_mean_mode">Impute Mean / Mode</option>
                    <option value="fill_zero_unknown">Fill 0 / Unknown</option>
                    <option value="drop_rows">Drop rows with missing cells</option>
                    <option value="fill_custom">Fill custom value</option>
                  </select>
                </div>
                {cleanForm.missing_strategy === "fill_custom" && (
                  <div>
                    <label className="text-[11px] font-semibold text-[#8290A5]">Custom Fill Value</label>
                    <input
                      value={cleanForm.custom_fill_value}
                      onChange={(e) => setCleanForm({ ...cleanForm, custom_fill_value: e.target.value })}
                      className="mt-1 w-full rounded-xl border border-[#E8EDF4] px-3 py-2 text-xs"
                    />
                  </div>
                )}
              </div>

              <button
                onClick={() => setConfirmOpen(true)}
                className="mt-4 rounded-xl bg-[#3765E8] px-4 py-2 text-xs font-semibold text-white hover:bg-[#2954D1]"
              >
                Create Cleaned Working Copy
              </button>

              {cleanMessage && (
                <div className="mt-3 rounded-xl bg-[#E9F7F2] px-3 py-2 text-xs text-[#21A67A]">{cleanMessage}</div>
              )}
            </div>
          </div>

          {/* Confirmation Modal */}
          {confirmOpen && (
            <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
              <div className="w-full max-w-md rounded-2xl bg-white p-6 text-[#17243A] shadow-2xl">
                <h4 className="text-base font-bold">Confirm Data Cleaning Operation</h4>
                <p className="mt-2 text-xs text-[#8290A5]">
                  This will generate a new cleaned working copy ({cleanForm.missing_strategy.replace(/_/g, " ")}) while keeping your original file safe. Continue?
                </p>
                <div className="mt-5 flex justify-end gap-2">
                  <button
                    onClick={() => setConfirmOpen(false)}
                    className="rounded-xl border border-[#E8EDF4] px-4 py-2 text-xs font-semibold"
                  >
                    Cancel
                  </button>
                  <button
                    disabled={cleaningBusy}
                    onClick={runCleaning}
                    className="rounded-xl bg-[#3765E8] px-4 py-2 text-xs font-semibold text-white hover:bg-[#2954D1]"
                  >
                    {cleaningBusy ? "Applying..." : "Confirm & Clean"}
                  </button>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};

