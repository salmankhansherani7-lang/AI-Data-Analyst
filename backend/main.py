"""FastAPI backend API and SPA static server for AI Data Analyst."""

from __future__ import annotations

import io
import json
import pickle
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend import database as db
from modules.ai_assistant import (
    ask_dataset_question,
    check_gemini_health,
    generate_executive_insights,
    test_gemini_connection,
)
from modules.config import (
    AVAILABLE_GEMINI_MODELS,
    DOCUMENT_EXTENSIONS,
    FRONTEND_DIST_DIR,
    MAX_FILE_SIZE_MB,
    SUPPORTED_EXTENSIONS,
    UPLOADS_DIR,
    get_configured_api_key,
    mask_api_key,
)
from modules.data_analyzer import (
    compute_automated_findings,
    compute_bivariate_analysis,
    compute_categorical_summary,
    compute_correlation_matrix,
    compute_data_quality_audit,
    compute_distribution_analysis,
    compute_duplicate_analysis,
    compute_dynamic_kpis,
    compute_missing_analysis,
    compute_multivariate_analysis,
    compute_numeric_summary,
    compute_overview_metrics,
    compute_univariate_analysis,
    detect_outliers_iqr,
)
from modules.data_cleaner import (
    apply_cleaning_operations,
    export_dataframe_csv,
    export_dataframe_excel,
    export_dataframe_json,
    get_cleaning_recommendations,
)
from modules.file_handler import classify_column_types, load_dataset_from_bytes
from modules.report_generator import (
    generate_multi_chart_pdf,
    generate_pdf_report,
    generate_single_chart_pdf,
)
from modules.security import detect_sensitive_columns
from modules.visualization import (
    CHART_TYPES,
    _sanitize_json_numbers,
    build_chart_payload,
    extract_chart_dataframe,
    render_chart_image_bytes,
)

@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="AI Data Analyst API", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory session API key override (never written to SQLite or disk)
_SESSION_KEYS: dict[str, str] = {"gemini_api_key": ""}


def _get_api_key(override: str | None = None) -> str:
    candidate = override if (override and override.strip()) else _SESSION_KEYS.get("gemini_api_key", "")
    return get_configured_api_key(candidate)


def _load_df_from_record(rec: dict[str, Any], force_raw: bool = False) -> pd.DataFrame:
    path_str = rec["raw_path"] if (force_raw or not rec.get("use_cleaned") or not rec.get("cleaned_path")) else rec["cleaned_path"]
    p = Path(path_str)
    if not p.exists():
        raise HTTPException(status_code=404, detail="Dataset storage snapshot missing on disk.")
    with p.open("rb") as f:
        return pickle.load(f)


def _get_record_or_404(dataset_id: str) -> dict[str, Any]:
    rec = db.get_dataset_record(dataset_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Dataset '{dataset_id}' not found.")
    return rec


def _safe_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    cleaned = df.copy()
    for col in cleaned.columns:
        if pd.api.types.is_datetime64_any_dtype(cleaned[col]):
            cleaned[col] = cleaned[col].astype(str)
    records = cleaned.where(pd.notna(cleaned), None).to_dict(orient="records")
    return _sanitize_json_numbers(records)


# --- Pydantic Models ---

class CleanRequest(BaseModel):
    remove_duplicates: bool = False
    missing_strategy: str = "none"
    custom_fill_value: str = "Unknown"
    trim_whitespace: bool = False
    drop_empty_columns: bool = False
    parse_dates: bool = False


class ToggleCleanedRequest(BaseModel):
    use_cleaned: bool


class ChartBuildRequest(BaseModel):
    chart_type: str = "Bar Chart"
    x_col: str | None = None
    y_col: str | None = None
    color_col: str | None = None
    aggregation: str = "sum"
    top_n: int = 15
    title: str | None = None
    x_label: str | None = None
    y_label: str | None = None
    theme_mode: str = "light"
    filter_col: str | None = None
    filter_val: str | None = None


class ChartExportRequest(ChartBuildRequest):
    format: str = "png"  # png, svg, csv, pdf


class SaveChartRequest(ChartBuildRequest):
    title: str = "Saved Visualization"


class AIChatRequest(BaseModel):
    question: str
    chart_context: dict[str, Any] | None = None
    api_key_override: str | None = None


class InsightsRequest(BaseModel):
    api_key_override: str | None = None


class ReportRequest(BaseModel):
    report_type: str = "complete"  # complete, executive, statistical, quality, multi_chart
    include_charts: bool = True
    include_ai_insights: bool = True
    custom_notes: str = ""
    chart_configs: list[dict[str, Any]] = Field(default_factory=list)
    inline: bool = False
    api_key_override: str | None = None


class UnivariateRequest(BaseModel):
    column: str


class BivariateRequest(BaseModel):
    col_x: str
    col_y: str


class MultivariateRequest(BaseModel):
    columns: list[str] = Field(default_factory=list)


class SettingsUpdateRequest(BaseModel):
    theme: str | None = None
    gemini_model: str | None = None
    redact_sensitive: bool | None = None
    user_name: str | None = None
    user_email: str | None = None
    user_role: str | None = None
    session_api_key: str | None = None


class TestGeminiRequest(BaseModel):
    api_key: str | None = None
    model: str | None = None


# Lifecycle handled via lifespan above


@app.get("/api/health")
def health_check() -> dict[str, Any]:
    settings = db.get_settings()
    key = _get_api_key()
    return {
        "status": "ok",
        "supported_extensions": list(SUPPORTED_EXTENSIONS),
        "document_extensions": list(DOCUMENT_EXTENSIONS),
        "max_file_size_mb": MAX_FILE_SIZE_MB,
        "chart_types": CHART_TYPES,
        "gemini_configured": bool(key),
        "gemini_key_masked": mask_api_key(key),
        "gemini_model": settings.get("gemini_model", AVAILABLE_GEMINI_MODELS[0]),
        "available_models": AVAILABLE_GEMINI_MODELS,
    }


@app.post("/api/datasets/upload")
async def upload_datasets(files: list[UploadFile] = File(...)) -> dict[str, Any]:
    if not files:
        raise HTTPException(status_code=400, detail="No files received.")

    uploaded_items: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []

    for upload in files:
        file_name = upload.filename or "uploaded_file"
        file_bytes = await upload.read()
        result = load_dataset_from_bytes(file_bytes=file_bytes, file_name=file_name)
        if not result.success or result.df is None:
            errors.append({"file_name": file_name, "error": result.error or "Failed to parse file."})
            continue

        raw_pickle = pickle.dumps(result.df)
        dataset_id = db.save_dataset_record(
            name=file_name,
            file_format=result.metadata.get("file_format", "FILE"),
            file_size_bytes=len(file_bytes),
            row_count=len(result.df),
            col_count=len(result.df.columns),
            is_document=bool(result.document_info.get("is_document")),
            raw_parquet_bytes=raw_pickle,
            metadata=result.metadata,
            document_info=result.document_info,
            warnings=result.warnings,
        )

        # Save original bytes for multi-sheet Excel switching if needed
        if Path(file_name).suffix.lower() in {".xlsx", ".xls"} and len(result.sheet_names) > 1:
            orig_path = UPLOADS_DIR / dataset_id / f"original{Path(file_name).suffix.lower()}"
            orig_path.write_bytes(file_bytes)
            # Store sheet info inside metadata
            rec = db.get_dataset_record(dataset_id)
            if rec:
                meta = rec["metadata"]
                meta["sheet_names"] = result.sheet_names
                with db._get_conn() as conn:
                    conn.execute(
                        "UPDATE datasets SET metadata_json = ? WHERE id = ?",
                        (json.dumps(meta, default=str), dataset_id),
                    )

        uploaded_items.append(
            {
                "id": dataset_id,
                "name": file_name,
                "file_format": result.metadata.get("file_format"),
                "file_size_bytes": len(file_bytes),
                "row_count": len(result.df),
                "col_count": len(result.df.columns),
                "is_document": bool(result.document_info.get("is_document")),
                "warnings": result.warnings,
                "sheet_names": result.sheet_names,
            }
        )

    if not uploaded_items and errors:
        raise HTTPException(status_code=400, detail=errors[0]["error"])

    return {"uploaded": uploaded_items, "errors": errors}


@app.get("/api/datasets")
def get_datasets() -> dict[str, Any]:
    items = db.list_datasets()
    return {
        "datasets": [
            {
                "id": d["id"],
                "name": d["name"],
                "file_format": d["file_format"],
                "file_size_bytes": d["file_size_bytes"],
                "row_count": d["row_count"],
                "col_count": d["col_count"],
                "is_document": d["is_document"],
                "use_cleaned": d["use_cleaned"],
                "has_cleaned": bool(d.get("cleaned_path")),
                "created_at": d["created_at"],
                "updated_at": d["updated_at"],
            }
            for d in items
        ]
    }


@app.post("/api/datasets/{dataset_id}/switch-sheet")
def switch_excel_sheet(dataset_id: str, sheet_name: str = Query(...)) -> dict[str, Any]:
    rec = _get_record_or_404(dataset_id)
    ext = Path(rec["name"]).suffix.lower()
    orig_path = UPLOADS_DIR / dataset_id / f"original{ext}"
    if not orig_path.exists():
        raise HTTPException(status_code=400, detail="Multi-sheet switching not available for this file.")
    res = load_dataset_from_bytes(orig_path.read_bytes(), rec["name"], sheet_name=sheet_name)
    if not res.success or res.df is None:
        raise HTTPException(status_code=400, detail=res.error or "Failed to load sheet.")
    Path(rec["raw_path"]).write_bytes(pickle.dumps(res.df))
    meta = res.metadata
    meta["sheet_names"] = res.sheet_names
    with db._get_conn() as conn:
        conn.execute(
            "UPDATE datasets SET row_count = ?, col_count = ?, use_cleaned = 0, metadata_json = ?, warnings_json = ?, updated_at = ? WHERE id = ?",
            (
                len(res.df),
                len(res.df.columns),
                json.dumps(meta, default=str),
                json.dumps(res.warnings),
                db._utc_now(),
                dataset_id,
            ),
        )
    return {"ok": True, "selected_sheet": res.selected_sheet}


@app.delete("/api/datasets/{dataset_id}")
def delete_dataset(dataset_id: str) -> dict[str, Any]:
    ok = db.delete_dataset_record(dataset_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return {"deleted": True, "id": dataset_id}


@app.get("/api/datasets/{dataset_id}/overview")
def dataset_overview(
    dataset_id: str,
    theme_mode: str = "light",
    date_col: str | None = None,
    date_start: str | None = None,
    date_end: str | None = None,
) -> dict[str, Any]:
    rec = _get_record_or_404(dataset_id)
    df = _load_df_from_record(rec)

    # Optional date range filtering
    if date_col and date_col in df.columns and (date_start or date_end):
        parsed = pd.to_datetime(df[date_col], errors="coerce", format="mixed")
        mask = parsed.notna()
        if date_start:
            mask &= parsed >= pd.to_datetime(date_start)
        if date_end:
            mask &= parsed <= pd.to_datetime(date_end)
        filtered_df = df.loc[mask]
        if not filtered_df.empty:
            df = filtered_df

    overview = compute_overview_metrics(df)
    kpis = compute_dynamic_kpis(df)
    quality = compute_data_quality_audit(df)
    findings = compute_automated_findings(df)
    col_types = overview["column_types"]
    num_cols = col_types["numeric"]
    cat_cols = col_types["categorical"]
    dt_cols = col_types["datetime"]

    # Automatically select up to 5 meaningful overview charts from actual dataset columns
    auto_charts: list[dict[str, Any]] = []

    if dt_cols and num_cols:
        p, _ = build_chart_payload(
            df, "Area Chart", x_col=dt_cols[0], y_col=num_cols[0], title=f"{num_cols[0]} Trend over {dt_cols[0]}", theme_mode=theme_mode
        )
        if p:
            auto_charts.append({"slot": "trend", **p})
    elif cat_cols and num_cols:
        p, _ = build_chart_payload(
            df, "Line Chart", x_col=cat_cols[0], y_col=num_cols[0], title=f"{num_cols[0]} across {cat_cols[0]}", theme_mode=theme_mode
        )
        if p:
            auto_charts.append({"slot": "trend", **p})

    if cat_cols:
        cat_pick = next((c for c in cat_cols if 2 <= df[c].nunique(dropna=True) <= 25), cat_cols[0])
        y_pick = num_cols[0] if num_cols else "(Row Count)"
        p_bar, _ = build_chart_payload(
            df, "Bar Chart", x_col=cat_pick, y_col=y_pick, top_n=10, title=f"{y_pick if y_pick != '(Row Count)' else 'Records'} by {cat_pick}", theme_mode=theme_mode
        )
        if p_bar:
            auto_charts.append({"slot": "bar", **p_bar})

        p_donut, _ = build_chart_payload(
            df, "Donut Chart", x_col=cat_pick, y_col=y_pick, top_n=7, title=f"Share by {cat_pick}", theme_mode=theme_mode
        )
        if p_donut:
            auto_charts.append({"slot": "donut", **p_donut})

    if num_cols:
        p_dist, _ = build_chart_payload(
            df, "Distribution Plot", x_col=num_cols[0], title=f"Distribution of {num_cols[0]}", theme_mode=theme_mode
        )
        if p_dist:
            auto_charts.append({"slot": "distribution", **p_dist})

    if len(num_cols) >= 2:
        p_corr, _ = build_chart_payload(df, "Correlation Matrix", title="Correlation Matrix", theme_mode=theme_mode)
        if p_corr:
            auto_charts.append({"slot": "correlation", **p_corr})

    # Compute date bounds if datetime column exists
    date_bounds = None
    if dt_cols:
        parsed_d = pd.to_datetime(df[dt_cols[0]], errors="coerce", format="mixed").dropna()
        if not parsed_d.empty:
            date_bounds = {
                "column": dt_cols[0],
                "min": parsed_d.min().strftime("%Y-%m-%d"),
                "max": parsed_d.max().strftime("%Y-%m-%d"),
            }

    return {
        "dataset": {
            "id": rec["id"],
            "name": rec["name"],
            "file_format": rec["file_format"],
            "file_size_bytes": rec["file_size_bytes"],
            "row_count": len(df),
            "col_count": len(df.columns),
            "is_document": rec["is_document"],
            "use_cleaned": rec["use_cleaned"],
            "has_cleaned": bool(rec.get("cleaned_path")),
            "updated_at": rec["updated_at"],
            "warnings": rec["warnings"],
            "metadata": rec["metadata"],
            "document_info": {
                k: v for k, v in rec.get("document_info", {}).items() if k != "chunks"
            },
        },
        "overview": overview,
        "kpis": kpis,
        "quality": quality,
        "findings": findings,
        "charts": auto_charts,
        "preview_rows": _safe_records(df.head(12)),
        "columns": list(df.columns),
        "date_bounds": date_bounds,
    }


@app.get("/api/datasets/{dataset_id}/rows")
def dataset_rows(
    dataset_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=5, le=200),
    search: str = Query(""),
    sort_col: str | None = None,
    sort_dir: str = "asc",
    columns: str = "",
) -> dict[str, Any]:
    rec = _get_record_or_404(dataset_id)
    df = _load_df_from_record(rec)

    if columns.strip():
        chosen = [c for c in columns.split(",") if c in df.columns]
        if chosen:
            df = df[chosen]

    if search.strip():
        q = search.strip().lower()
        mask = df.astype(str).apply(lambda col: col.str.lower().str.contains(q, regex=False)).any(axis=1)
        df = df.loc[mask]

    if sort_col and sort_col in df.columns:
        df = df.sort_values(by=sort_col, ascending=(sort_dir.lower() != "desc"), na_position="last")

    total = len(df)
    start = (page - 1) * page_size
    end = start + page_size
    sliced = df.iloc[start:end]

    return {
        "total_rows": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
        "columns": list(df.columns),
        "rows": _safe_records(sliced),
    }


@app.get("/api/datasets/{dataset_id}/analysis")
def dataset_analysis(dataset_id: str, corr_method: str = "pearson") -> dict[str, Any]:
    rec = _get_record_or_404(dataset_id)
    df = _load_df_from_record(rec)
    raw_df = _load_df_from_record(rec, force_raw=True)

    overview = compute_overview_metrics(df)
    num_df = compute_numeric_summary(df)
    cat_df = compute_categorical_summary(df)
    dist_df = compute_distribution_analysis(df)
    missing_df = compute_missing_analysis(df)
    dup_info = compute_duplicate_analysis(df)
    corr_matrix, strong_pairs = compute_correlation_matrix(df, method=corr_method)
    outliers_df = detect_outliers_iqr(df)
    quality = compute_data_quality_audit(df)
    cleaning_recs = get_cleaning_recommendations(raw_df)
    sensitive = detect_sensitive_columns(df)

    corr_payload = None
    if not corr_matrix.empty:
        corr_payload = {
            "columns": list(corr_matrix.columns),
            "rows": _safe_records(corr_matrix.reset_index().rename(columns={"index": "Column"})),
        }

    return {
        "overview": overview,
        "numeric_summary": _safe_records(num_df) if not num_df.empty else [],
        "categorical_summary": _safe_records(cat_df) if not cat_df.empty else [],
        "distribution_summary": _safe_records(dist_df) if not dist_df.empty else [],
        "missing_analysis": _safe_records(missing_df) if not missing_df.empty else [],
        "duplicate_analysis": {
            "duplicate_count": dup_info["duplicate_count"],
            "duplicate_pct": dup_info["duplicate_pct"],
            "involved_rows": dup_info["involved_rows"],
            "sample_duplicates": _safe_records(dup_info["sample_duplicates"]),
        },
        "correlation_matrix": corr_payload,
        "strong_correlations": strong_pairs,
        "outliers": _safe_records(outliers_df) if not outliers_df.empty else [],
        "quality_audit": quality,
        "cleaning_recommendations": cleaning_recs,
        "sensitive_columns": sensitive,
    }


@app.post("/api/datasets/{dataset_id}/univariate")
def univariate_analysis(dataset_id: str, body: UnivariateRequest) -> dict[str, Any]:
    rec = _get_record_or_404(dataset_id)
    df = _load_df_from_record(rec)
    return _sanitize_json_numbers(compute_univariate_analysis(df, body.column))


@app.post("/api/datasets/{dataset_id}/bivariate")
def bivariate_analysis(dataset_id: str, body: BivariateRequest) -> dict[str, Any]:
    rec = _get_record_or_404(dataset_id)
    df = _load_df_from_record(rec)
    return _sanitize_json_numbers(compute_bivariate_analysis(df, body.col_x, body.col_y))


@app.post("/api/datasets/{dataset_id}/multivariate")
def multivariate_analysis(dataset_id: str, body: MultivariateRequest) -> dict[str, Any]:
    rec = _get_record_or_404(dataset_id)
    df = _load_df_from_record(rec)
    return _sanitize_json_numbers(compute_multivariate_analysis(df, body.columns or None))


@app.post("/api/datasets/{dataset_id}/clean")
def clean_dataset(dataset_id: str, body: CleanRequest) -> dict[str, Any]:
    rec = _get_record_or_404(dataset_id)
    raw_df = _load_df_from_record(rec, force_raw=True)
    cleaned_df, audit_log = apply_cleaning_operations(
        raw_df,
        remove_duplicates=body.remove_duplicates,
        missing_strategy=body.missing_strategy,
        custom_fill_value=body.custom_fill_value,
        trim_whitespace=body.trim_whitespace,
        drop_empty_columns=body.drop_empty_columns,
        parse_dates=body.parse_dates,
    )
    db.update_cleaned_dataset(dataset_id, pickle.dumps(cleaned_df), use_cleaned=True)
    return {
        "ok": True,
        "audit_log": audit_log,
        "row_count": len(cleaned_df),
        "col_count": len(cleaned_df.columns),
    }


@app.post("/api/datasets/{dataset_id}/toggle-cleaned")
def toggle_cleaned(dataset_id: str, body: ToggleCleanedRequest) -> dict[str, Any]:
    rec = _get_record_or_404(dataset_id)
    if body.use_cleaned and not rec.get("cleaned_path"):
        raise HTTPException(status_code=400, detail="No cleaned working copy exists yet.")
    db.set_dataset_cleaned_mode(dataset_id, body.use_cleaned)
    return {"ok": True, "use_cleaned": body.use_cleaned}


def _apply_chart_filter(df: pd.DataFrame, filter_col: str | None, filter_val: str | None) -> pd.DataFrame:
    if filter_col and filter_col != "None" and filter_col in df.columns and filter_val and filter_val != "All":
        filtered = df[df[filter_col].astype(str) == filter_val]
        if not filtered.empty:
            return filtered
    return df


@app.post("/api/datasets/{dataset_id}/charts/build")
def build_chart(dataset_id: str, body: ChartBuildRequest) -> dict[str, Any]:
    rec = _get_record_or_404(dataset_id)
    df = _apply_chart_filter(_load_df_from_record(rec), body.filter_col, body.filter_val)
    payload, err = build_chart_payload(
        df=df,
        chart_type=body.chart_type,
        x_col=body.x_col,
        y_col=body.y_col,
        color_col=body.color_col,
        aggregation=body.aggregation,
        top_n=body.top_n,
        title=body.title,
        theme_mode=body.theme_mode,
        x_label=body.x_label,
        y_label=body.y_label,
    )
    if err or payload is None:
        raise HTTPException(status_code=400, detail=err or "Could not build chart.")
    return payload


@app.post("/api/datasets/{dataset_id}/charts/save")
def save_chart(dataset_id: str, body: SaveChartRequest) -> dict[str, Any]:
    _get_record_or_404(dataset_id)
    viz_id = db.save_visualization_record(
        dataset_id=dataset_id,
        title=body.title or body.chart_type,
        chart_type=body.chart_type,
        config=body.model_dump(),
    )
    return {"id": viz_id, "saved": True}


@app.get("/api/charts")
def get_saved_charts(dataset_id: str | None = None) -> dict[str, Any]:
    return {"charts": db.list_visualizations(dataset_id)}


@app.post("/api/datasets/{dataset_id}/charts/export")
def export_chart(dataset_id: str, body: ChartExportRequest) -> Response:
    rec = _get_record_or_404(dataset_id)
    df = _apply_chart_filter(_load_df_from_record(rec), body.filter_col, body.filter_val)
    fmt = body.format.lower()
    slug = (body.title or body.chart_type).lower().replace(" ", "_")[:40]

    try:
        if fmt == "png":
            data = render_chart_image_bytes(
                df=df,
                chart_type=body.chart_type,
                x_col=body.x_col,
                y_col=body.y_col,
                color_col=body.color_col,
                aggregation=body.aggregation,
                top_n=body.top_n,
                title=body.title,
                fmt="png",
            )
            return Response(
                content=data,
                media_type="image/png",
                headers={"Content-Disposition": f'attachment; filename="{slug}.png"'},
            )
        if fmt == "svg":
            data = render_chart_image_bytes(
                df=df,
                chart_type=body.chart_type,
                x_col=body.x_col,
                y_col=body.y_col,
                color_col=body.color_col,
                aggregation=body.aggregation,
                top_n=body.top_n,
                title=body.title,
                fmt="svg",
            )
            return Response(
                content=data,
                media_type="image/svg+xml",
                headers={"Content-Disposition": f'attachment; filename="{slug}.svg"'},
            )
        if fmt == "csv":
            chart_df = extract_chart_dataframe(
                df, body.chart_type, body.x_col, body.y_col, body.color_col, body.aggregation, body.top_n
            )
            return Response(
                content=export_dataframe_csv(chart_df),
                media_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{slug}_data.csv"'},
            )
        if fmt == "pdf":
            pdf_bytes = generate_single_chart_pdf(
                df=df,
                dataset_name=rec["name"],
                chart_type=body.chart_type,
                x_col=body.x_col,
                y_col=body.y_col,
                color_col=body.color_col,
                aggregation=body.aggregation,
                top_n=body.top_n,
                title=body.title,
            )
            return Response(
                content=pdf_bytes,
                media_type="application/pdf",
                headers={"Content-Disposition": f'attachment; filename="{slug}.pdf"'},
            )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    raise HTTPException(status_code=400, detail=f"Unsupported export format '{fmt}'.")


@app.get("/api/datasets/{dataset_id}/ai/history")
def get_ai_history(dataset_id: str) -> dict[str, Any]:
    _get_record_or_404(dataset_id)
    return {"messages": db.get_conversation_messages(dataset_id)}


@app.delete("/api/datasets/{dataset_id}/ai/history")
def clear_ai_history(dataset_id: str) -> dict[str, Any]:
    _get_record_or_404(dataset_id)
    db.clear_conversation_messages(dataset_id)
    return {"cleared": True}


@app.post("/api/datasets/{dataset_id}/ai/chat")
def ai_chat(dataset_id: str, body: AIChatRequest) -> dict[str, Any]:
    rec = _get_record_or_404(dataset_id)
    df = _load_df_from_record(rec)
    settings = db.get_settings()
    model = settings.get("gemini_model", AVAILABLE_GEMINI_MODELS[0])
    redact = settings.get("redact_sensitive", "true").lower() == "true"
    api_key = _get_api_key(body.api_key_override)

    history = db.get_conversation_messages(dataset_id)
    db.add_conversation_message(dataset_id, "user", body.question)

    ai_res = ask_dataset_question(
        df=df,
        dataset_name=rec["name"],
        question=body.question,
        api_key=api_key,
        model=model,
        chat_history=history,
        redact_sensitive=redact,
        document_info=rec.get("document_info"),
        chart_context=body.chart_context,
    )

    meta = {
        "used_gemini": ai_res.used_gemini,
        "model_used": ai_res.model_used,
        "verified_facts": _sanitize_json_numbers(ai_res.verified_facts),
        "table_data": _sanitize_json_numbers(ai_res.table_data),
        "table_caption": ai_res.table_caption,
        "chart_payload": ai_res.chart_payload,
        "follow_up_questions": ai_res.follow_up_questions,
        "error_message": ai_res.error_message,
        "redacted_columns": ai_res.redacted_columns,
    }
    db.add_conversation_message(dataset_id, "assistant", ai_res.answer, meta=meta)

    return {"role": "assistant", "content": ai_res.answer, "meta": meta}


@app.post("/api/datasets/{dataset_id}/insights")
def ai_insights(dataset_id: str, body: InsightsRequest | None = None) -> dict[str, Any]:
    rec = _get_record_or_404(dataset_id)
    df = _load_df_from_record(rec)
    settings = db.get_settings()
    model = settings.get("gemini_model", AVAILABLE_GEMINI_MODELS[0])
    redact = settings.get("redact_sensitive", "true").lower() == "true"
    api_key = _get_api_key(body.api_key_override if body else None)

    statistical_findings = compute_automated_findings(df)
    ai_res = generate_executive_insights(
        df=df,
        dataset_name=rec["name"],
        api_key=api_key,
        model=model,
        redact_sensitive=redact,
        document_info=rec.get("document_info"),
    )

    return {
        "statistical_findings": statistical_findings,
        "ai_interpretation": {
            "answer": ai_res.answer,
            "used_gemini": ai_res.used_gemini,
            "model_used": ai_res.model_used,
            "error_message": ai_res.error_message,
            "redacted_columns": ai_res.redacted_columns,
            "follow_up_questions": ai_res.follow_up_questions,
        },
    }


@app.post("/api/datasets/{dataset_id}/reports/pdf")
def build_pdf_report(dataset_id: str, body: ReportRequest) -> Response:
    rec = _get_record_or_404(dataset_id)
    df = _load_df_from_record(rec)
    base = Path(rec["name"]).stem
    settings = db.get_settings()

    if body.report_type == "multi_chart":
        if not body.chart_configs:
            raise HTTPException(status_code=400, detail="Select at least one saved or configured chart for Multi-Chart PDF.")
        pdf_bytes = generate_multi_chart_pdf(df=df, dataset_name=rec["name"], chart_configs=body.chart_configs)
        file_name = f"{base}_charts_bundle.pdf"
    else:
        ai_text = None
        if body.include_ai_insights and body.report_type in {"complete", "executive"}:
            ai_res = generate_executive_insights(
                df=df,
                dataset_name=rec["name"],
                api_key=_get_api_key(body.api_key_override),
                model=settings.get("gemini_model", AVAILABLE_GEMINI_MODELS[0]),
                redact_sensitive=settings.get("redact_sensitive", "true").lower() == "true",
                document_info=rec.get("document_info"),
            )
            ai_text = ai_res.answer

        pdf_bytes = generate_pdf_report(
            df=df,
            dataset_name=rec["name"],
            ai_insights_text=ai_text,
            recommendations_text=body.custom_notes.strip() or None,
            include_charts=body.include_charts,
            report_type=body.report_type,
            extra_chart_configs=body.chart_configs or None,
        )
        file_name = f"{base}_{body.report_type}_report.pdf"

    if not body.inline:
        db.save_report_record(
            dataset_id=dataset_id,
            report_type=body.report_type,
            title=f"{body.report_type.replace('_', ' ').title()} Report — {rec['name']}",
            file_name=file_name,
        )

    disposition = "inline" if body.inline else "attachment"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'{disposition}; filename="{file_name}"'},
    )


@app.get("/api/datasets/{dataset_id}/export/{fmt}")
def export_dataset_file(
    dataset_id: str,
    fmt: str,
    search: str = "",
    columns: str = "",
) -> Response:
    rec = _get_record_or_404(dataset_id)
    base = Path(rec["name"]).stem
    use_raw = fmt == "csv_original"
    df = _load_df_from_record(rec, force_raw=use_raw)

    if columns.strip():
        chosen = [c for c in columns.split(",") if c in df.columns]
        if chosen:
            df = df[chosen]
    if search.strip():
        q = search.strip().lower()
        mask = df.astype(str).apply(lambda col: col.str.lower().str.contains(q, regex=False)).any(axis=1)
        df = df.loc[mask]

    if fmt in {"csv_original", "csv_cleaned", "csv_filtered", "csv"}:
        suffix = "original" if fmt == "csv_original" else ("filtered" if search or columns else "cleaned")
        return Response(
            content=export_dataframe_csv(df),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{base}_{suffix}.csv"'},
        )
    if fmt == "xlsx":
        return Response(
            content=export_dataframe_excel(df, sheet_name=base[:31]),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{base}.xlsx"'},
        )
    if fmt == "json":
        return Response(
            content=export_dataframe_json(df),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{base}.json"'},
        )

    raise HTTPException(status_code=400, detail=f"Unsupported dataset export format '{fmt}'.")


@app.get("/api/history")
def get_history() -> dict[str, Any]:
    return {
        "datasets": get_datasets()["datasets"],
        "visualizations": db.list_visualizations(),
        "reports": db.list_reports(),
    }


@app.get("/api/settings")
def read_settings() -> dict[str, Any]:
    s = db.get_settings()
    resolved_key = _get_api_key()
    return {
        "settings": {
            "theme": s.get("theme", "light"),
            "gemini_model": s.get("gemini_model", AVAILABLE_GEMINI_MODELS[0]),
            "redact_sensitive": s.get("redact_sensitive", "true").lower() == "true",
            "user_name": s.get("user_name", "Data Analyst"),
            "user_email": s.get("user_email", ""),
            "user_role": s.get("user_role", "Analytics Workspace"),
        },
        "gemini_key_masked": mask_api_key(resolved_key),
        "has_session_key": bool(_SESSION_KEYS.get("gemini_api_key")),
        "available_models": AVAILABLE_GEMINI_MODELS,
    }


@app.put("/api/settings")
def write_settings(body: SettingsUpdateRequest) -> dict[str, Any]:
    updates: dict[str, Any] = {}
    if body.theme in {"light", "dark"}:
        updates["theme"] = body.theme
    if body.gemini_model is not None and body.gemini_model.strip():
        updates["gemini_model"] = body.gemini_model.strip()
    if body.redact_sensitive is not None:
        updates["redact_sensitive"] = "true" if body.redact_sensitive else "false"
    if body.user_name is not None:
        updates["user_name"] = body.user_name.strip() or "Data Analyst"
    if body.user_email is not None:
        updates["user_email"] = body.user_email.strip()
    if body.user_role is not None:
        updates["user_role"] = body.user_role.strip() or "Analytics Workspace"
    if body.session_api_key is not None:
        _SESSION_KEYS["gemini_api_key"] = body.session_api_key.strip()

    if updates:
        db.update_settings(updates)
    return read_settings()


@app.post("/api/settings/test-gemini")
def test_gemini_endpoint(body: TestGeminiRequest) -> dict[str, Any]:
    settings = db.get_settings()
    model = (body.model or settings.get("gemini_model") or AVAILABLE_GEMINI_MODELS[0]).strip()
    api_key = _get_api_key(body.api_key)
    health = check_gemini_health(api_key=api_key, model=model)
    return health


# Serve built React frontend if available
if FRONTEND_DIST_DIR.exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str) -> Response:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found.")
        target = FRONTEND_DIST_DIR / full_path
        if full_path and target.is_file():
            return FileResponse(str(target))
        index_file = FRONTEND_DIST_DIR / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        raise HTTPException(status_code=404, detail="Frontend build not found.")

