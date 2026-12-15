export type PageId =
  | "overview"
  | "data"
  | "analysis"
  | "visualizations"
  | "ai-assistant"
  | "insights"
  | "reports"
  | "history"
  | "settings"
  | "help";

export interface DatasetListItem {
  id: string;
  name: string;
  file_format: string;
  file_size_bytes: number;
  row_count: number;
  col_count: number;
  is_document: boolean;
  use_cleaned: boolean;
  has_cleaned: boolean;
  created_at: string;
  updated_at: string;
}

export interface KpiItem {
  id: string;
  label: string;
  value: string;
  subtitle: string;
  color: "blue" | "purple" | "teal" | "green";
  icon: string;
  sparkline: number[];
}

export interface ChartConfig {
  chart_type: string;
  x_col?: string | null;
  y_col?: string | null;
  color_col?: string | null;
  aggregation?: string;
  top_n?: number;
  title?: string | null;
  x_label?: string | null;
  y_label?: string | null;
  theme_mode?: "light" | "dark";
  filter_col?: string | null;
  filter_val?: string | null;
}

export interface ChartPayload {
  slot?: string;
  figure: {
    data: Record<string, unknown>[];
    layout: Record<string, unknown>;
  };
  data_rows: Record<string, unknown>[];
  config: ChartConfig;
}

export interface StatisticalFinding {
  category: string;
  severity: "Good" | "Warning" | "Info" | string;
  title: string;
  evidence: string;
}

export interface OverviewResponse {
  dataset: {
    id: string;
    name: string;
    file_format: string;
    file_size_bytes: number;
    row_count: number;
    col_count: number;
    is_document: boolean;
    use_cleaned: boolean;
    has_cleaned: boolean;
    updated_at: string;
    warnings: string[];
    metadata: Record<string, any>;
    document_info: Record<string, any>;
  };
  overview: {
    total_rows: number;
    total_columns: number;
    total_missing: number;
    missing_pct: number;
    duplicate_rows: number;
    numeric_count: number;
    categorical_count: number;
    datetime_count: number;
    boolean_count: number;
    column_types: {
      numeric: string[];
      categorical: string[];
      datetime: string[];
      boolean: string[];
    };
  };
  kpis: KpiItem[];
  quality: Record<string, any>;
  findings: StatisticalFinding[];
  charts: ChartPayload[];
  preview_rows: Record<string, any>[];
  columns: string[];
  date_bounds?: { column: string; min: string; max: string } | null;
}

export interface ChatMessage {
  id?: number;
  role: "user" | "assistant";
  content: string;
  created_at?: string;
  meta?: {
    used_gemini?: boolean;
    model_used?: string;
    verified_facts?: Record<string, any>;
    table_data?: Record<string, any>[];
    table_caption?: string;
    chart_payload?: ChartPayload | null;
    follow_up_questions?: string[];
    error_message?: string | null;
    redacted_columns?: string[];
  };
}

export interface AppSettings {
  theme: "light" | "dark";
  gemini_model: string;
  redact_sensitive: boolean;
  user_name: string;
  user_email: string;
  user_role: string;
}

