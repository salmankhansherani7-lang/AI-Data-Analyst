import type { AppSettings, ChartConfig, ChartPayload, DatasetListItem, OverviewResponse } from "../types";

const BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, init);
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      msg = data.detail || data.message || msg;
    } catch {
      // ignore json parse failure
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export async function uploadFiles(files: File[]): Promise<{
  uploaded: DatasetListItem[];
  errors: { file_name: string; error: string }[];
}> {
  const form = new FormData();
  for (const file of files) {
    form.append("files", file);
  }
  return request("/datasets/upload", { method: "POST", body: form });
}

export async function listDatasets(): Promise<DatasetListItem[]> {
  const res = await request<{ datasets: DatasetListItem[] }>("/datasets");
  return res.datasets;
}

export async function deleteDataset(id: string): Promise<void> {
  await request(`/datasets/${id}`, { method: "DELETE" });
}

export async function switchExcelSheet(id: string, sheetName: string): Promise<void> {
  await request(`/datasets/${id}/switch-sheet?sheet_name=${encodeURIComponent(sheetName)}`, {
    method: "POST",
  });
}

export async function getDatasetOverview(
  id: string,
  opts?: { themeMode?: "light" | "dark"; dateCol?: string; dateStart?: string; dateEnd?: string }
): Promise<OverviewResponse> {
  const params = new URLSearchParams();
  if (opts?.themeMode) params.set("theme_mode", opts.themeMode);
  if (opts?.dateCol) params.set("date_col", opts.dateCol);
  if (opts?.dateStart) params.set("date_start", opts.dateStart);
  if (opts?.dateEnd) params.set("date_end", opts.dateEnd);
  return request<OverviewResponse>(`/datasets/${id}/overview?${params.toString()}`);
}

export async function getDatasetRows(
  id: string,
  params: {
    page?: number;
    pageSize?: number;
    search?: string;
    sortCol?: string;
    sortDir?: string;
    columns?: string[];
  }
): Promise<{
  total_rows: number;
  page: number;
  page_size: number;
  total_pages: number;
  columns: string[];
  rows: Record<string, any>[];
}> {
  const qs = new URLSearchParams();
  qs.set("page", String(params.page ?? 1));
  qs.set("page_size", String(params.pageSize ?? 25));
  if (params.search) qs.set("search", params.search);
  if (params.sortCol) qs.set("sort_col", params.sortCol);
  if (params.sortDir) qs.set("sort_dir", params.sortDir);
  if (params.columns?.length) qs.set("columns", params.columns.join(","));
  return request(`/datasets/${id}/rows?${qs.toString()}`);
}

export async function cleanDataset(
  id: string,
  payload: {
    remove_duplicates: boolean;
    missing_strategy: string;
    custom_fill_value: string;
    trim_whitespace: boolean;
    drop_empty_columns: boolean;
    parse_dates: boolean;
  }
): Promise<{ ok: boolean; audit_log: string[]; row_count: number; col_count: number }> {
  return request(`/datasets/${id}/clean`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function toggleCleanedView(id: string, useCleaned: boolean): Promise<void> {
  await request(`/datasets/${id}/toggle-cleaned`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ use_cleaned: useCleaned }),
  });
}

export async function getDatasetAnalysis(id: string, corrMethod = "pearson"): Promise<Record<string, any>> {
  return request(`/datasets/${id}/analysis?corr_method=${encodeURIComponent(corrMethod)}`);
}

export async function runUnivariate(id: string, column: string): Promise<Record<string, any>> {
  return request(`/datasets/${id}/univariate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ column }),
  });
}

export async function runBivariate(id: string, colX: string, colY: string): Promise<Record<string, any>> {
  return request(`/datasets/${id}/bivariate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ col_x: colX, col_y: colY }),
  });
}

export async function runMultivariate(id: string, columns: string[]): Promise<Record<string, any>> {
  return request(`/datasets/${id}/multivariate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ columns }),
  });
}

export async function buildChart(id: string, config: ChartConfig): Promise<ChartPayload> {
  return request<ChartPayload>(`/datasets/${id}/charts/build`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(config),
  });
}

export async function saveChart(id: string, config: ChartConfig): Promise<{ id: string; saved: boolean }> {
  return request(`/datasets/${id}/charts/save`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(config),
  });
}

export async function exportChartBlob(
  id: string,
  config: ChartConfig,
  format: "png" | "svg" | "csv" | "pdf"
): Promise<{ blob: Blob; filename: string }> {
  const res = await fetch(`${BASE}/datasets/${id}/charts/export`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...config, format }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Chart export failed (${res.status})`);
  }
  const blob = await res.blob();
  const slug = (config.title || config.chart_type || "chart").toLowerCase().replace(/[^a-z0-9]+/g, "_");
  const filename = format === "csv" ? `${slug}_data.csv` : `${slug}.${format}`;
  return { blob, filename };
}

export async function getAiHistory(id: string) {
  return request<{ messages: any[] }>(`/datasets/${id}/ai/history`);
}

export async function clearAiHistory(id: string) {
  return request(`/datasets/${id}/ai/history`, { method: "DELETE" });
}

export async function sendAiChat(
  id: string,
  question: string,
  chartContext?: Record<string, any> | null
) {
  return request(`/datasets/${id}/ai/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, chart_context: chartContext ?? null }),
  });
}

export async function getAiInsights(id: string) {
  return request<{
    statistical_findings: any[];
    ai_interpretation: {
      answer: string;
      used_gemini: boolean;
      model_used: string;
      error_message?: string;
      redacted_columns?: string[];
      follow_up_questions?: string[];
    };
  }>(`/datasets/${id}/insights`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
}

export async function generatePdfReportBlob(
  id: string,
  payload: {
    report_type: string;
    include_charts: boolean;
    include_ai_insights: boolean;
    custom_notes: string;
    chart_configs: ChartConfig[];
    inline: boolean;
  }
): Promise<Blob> {
  const res = await fetch(`${BASE}/datasets/${id}/reports/pdf`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `PDF generation failed (${res.status})`);
  }
  return res.blob();
}

export async function downloadDatasetExport(
  id: string,
  fmt: "csv_original" | "csv_cleaned" | "csv_filtered" | "xlsx" | "json",
  filename: string,
  search = "",
  columns: string[] = []
): Promise<void> {
  const qs = new URLSearchParams();
  if (search) qs.set("search", search);
  if (columns.length) qs.set("columns", columns.join(","));
  const res = await fetch(`${BASE}/datasets/${id}/export/${fmt}?${qs.toString()}`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Export failed");
  }
  const blob = await res.blob();
  triggerBlobDownload(blob, filename);
}

export function triggerBlobDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export async function getHistory() {
  return request<{
    datasets: DatasetListItem[];
    visualizations: any[];
    reports: any[];
  }>("/history");
}

export async function getSettings() {
  return request<{
    settings: AppSettings;
    gemini_key_masked: string;
    has_session_key: boolean;
    available_models: string[];
  }>("/settings");
}

export async function updateSettings(payload: Partial<AppSettings> & { session_api_key?: string }) {
  return request<{
    settings: AppSettings;
    gemini_key_masked: string;
    has_session_key: boolean;
    available_models: string[];
  }>("/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function testGeminiHealth(apiKey?: string, model?: string) {
  return request<{
    configured: boolean;
    connected: boolean;
    active_model: string | null;
    message: string;
    available_models: string[];
  }>("/settings/test-gemini", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ api_key: apiKey || null, model: model || null }),
  });
}

