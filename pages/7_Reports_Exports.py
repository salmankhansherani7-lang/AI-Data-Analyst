"""Page 7: Reports & Export Center — Interactive PDF Page Previewer (Screenshot 9) + PNG/SVG/PDF/CSV/XLSX/JSON."""

from __future__ import annotations

from pathlib import Path

import pypdfium2 as pdfium
import streamlit as st

from backend import database as db
from modules.ai_assistant import generate_executive_insights
from modules.data_cleaner import (
    export_dataframe_csv,
    export_dataframe_excel,
    export_dataframe_json,
)
from modules.file_handler import classify_column_types
from modules.report_generator import generate_multi_chart_pdf, generate_pdf_report
from modules.ui_theme import get_raw_dataframe, render_top_bar, require_uploaded_dataset
from modules.visualization import render_chart_image_bytes

render_top_bar("Reports & Exports", "Preview polished PDF reports and export charts (PNG, SVG, PDF) or datasets (CSV, XLSX, JSON).")
rec, df = require_uploaded_dataset()
ds_id = rec["id"]
base_name = Path(rec["name"]).stem

# Build available chart configs (overview auto + saved)
col_types = classify_column_types(df)
num_cols = col_types["numeric"]
cat_cols = col_types["categorical"]
dt_cols = col_types["datetime"]

auto_charts: list[dict] = []
if dt_cols and num_cols:
    auto_charts.append({"chart_type": "Area Chart", "x_col": dt_cols[0], "y_col": num_cols[0], "title": f"{num_cols[0]} Trend"})
if cat_cols:
    cat_pick = next((c for c in cat_cols if 2 <= df[c].nunique(dropna=True) <= 25), cat_cols[0])
    y_pick = num_cols[0] if num_cols else "(Row Count)"
    auto_charts.append({"chart_type": "Bar Chart", "x_col": cat_pick, "y_col": y_pick, "title": f"Top {cat_pick}"})
    auto_charts.append({"chart_type": "Donut Chart", "x_col": cat_pick, "y_col": y_pick, "title": f"Share by {cat_pick}"})
if num_cols:
    auto_charts.append({"chart_type": "Distribution Plot", "x_col": num_cols[0], "title": f"Distribution of {num_cols[0]}"})

saved_charts = db.list_visualizations(ds_id)
all_chart_options = auto_charts + [c["config"] for c in saved_charts]

# Top Toolbar styled after Screenshot 9
with st.container(border=True):
    tb1, tb2, tb3, tb4 = st.columns([1.8, 1.2, 1.2, 1.3])
    report_type = tb1.selectbox(
        "Report Type",
        options=["complete", "executive", "statistical", "quality", "multi_chart"],
        format_func=lambda x: {
            "complete": "Complete Analytics Report",
            "executive": "Executive Summary Report",
            "statistical": "Statistical Analysis Report",
            "quality": "Data Quality Report",
            "multi_chart": "Multi-Chart PDF Bundle",
        }[x],
        label_visibility="collapsed",
    )
    include_charts = tb2.checkbox("Include Charts", value=True)
    include_ai = tb3.checkbox("Include AI Insights", value=True)
    build_clicked = tb4.button("Build & Preview PDF", type="primary", width="stretch")

left_viewer, right_exports = st.columns([1.75, 1.15], gap="medium")

with right_exports:
    with st.container(border=True):
        st.subheader("Report Notes & Bundle")
        custom_notes = st.text_area(
            "Analyst Notes / Recommendations",
            placeholder="Optional executive notes to include in the PDF...",
            height=90,
        )
        selected_bundle = []
        if report_type == "multi_chart":
            labels = [c.get("title") or c.get("chart_type") for c in all_chart_options]
            chosen_indices = st.multiselect(
                "Charts in Multi-Chart PDF",
                options=list(range(len(all_chart_options))),
                default=list(range(min(2, len(all_chart_options)))),
                format_func=lambda i: labels[i],
            )
            selected_bundle = [all_chart_options[i] for i in chosen_indices]

    with st.container(border=True):
        st.subheader("Dataset Exports")
        raw_df = get_raw_dataframe(rec)
        d1, d2 = st.columns(2)
        if raw_df is not None:
            d1.download_button("Original CSV", data=export_dataframe_csv(raw_df), file_name=f"{base_name}_original.csv", mime="text/csv", width="stretch")
        d2.download_button("Working CSV", data=export_dataframe_csv(df), file_name=f"{base_name}_cleaned.csv", mime="text/csv", width="stretch")
        d3, d4 = st.columns(2)
        d3.download_button("Excel (.xlsx)", data=export_dataframe_excel(df, sheet_name=base_name), file_name=f"{base_name}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
        d4.download_button("JSON", data=export_dataframe_json(df), file_name=f"{base_name}.json", mime="application/json", width="stretch")

    with st.container(border=True):
        st.subheader("Individual Chart Exports")
        if not all_chart_options:
            st.caption("No charts available for this dataset.")
        else:
            for idx, cfg in enumerate(all_chart_options[:6]):
                title = cfg.get("title") or cfg.get("chart_type", f"Chart {idx+1}")
                st.markdown(f"**{title}**")
                c_p, c_s, c_pdf = st.columns(3)
                slug = title.lower().replace(" ", "_")[:32]
                try:
                    png_b = render_chart_image_bytes(df, cfg.get("chart_type", "Bar Chart"), cfg.get("x_col"), cfg.get("y_col"), cfg.get("color_col"), cfg.get("aggregation", "sum"), int(cfg.get("top_n", 12)), title, fmt="png")
                    svg_b = render_chart_image_bytes(df, cfg.get("chart_type", "Bar Chart"), cfg.get("x_col"), cfg.get("y_col"), cfg.get("color_col"), cfg.get("aggregation", "sum"), int(cfg.get("top_n", 12)), title, fmt="svg")
                    pdf_b = generate_multi_chart_pdf(df, rec["name"], [cfg])
                    c_p.download_button("PNG", data=png_b, file_name=f"{slug}.png", mime="image/png", key=f"rep_png_{idx}", width="stretch")
                    c_s.download_button("SVG", data=svg_b, file_name=f"{slug}.svg", mime="image/svg+xml", key=f"rep_svg_{idx}", width="stretch")
                    c_pdf.download_button("PDF", data=pdf_b, file_name=f"{slug}.pdf", mime="application/pdf", key=f"rep_pdf_{idx}", width="stretch")
                except Exception:
                    st.caption("Chart unavailable for current column mix.")

# Generate PDF when clicked or on initial load for active dataset
if build_clicked or st.session_state.get("pdf_preview_label") != f"{ds_id}:{report_type}":
    if report_type == "multi_chart" and not selected_bundle:
        selected_bundle = all_chart_options[:2]
    with st.spinner("Rendering ReportLab PDF document..."):
        if report_type == "multi_chart":
            pdf_bytes = generate_multi_chart_pdf(df, rec["name"], selected_bundle)
            file_name = f"{base_name}_charts_bundle.pdf"
        else:
            ai_text = None
            if include_ai and report_type in {"complete", "executive"}:
                cache = st.session_state.get("ai_insights_cache", {})
                if ds_id not in cache:
                    cache[ds_id] = generate_executive_insights(
                        df=df,
                        dataset_name=rec["name"],
                        api_key=st.session_state.get("session_api_key", ""),
                        model=st.session_state.get("gemini_model", "gemini-2.5-flash"),
                        redact_sensitive=st.session_state.get("redact_sensitive_ai", True),
                        document_info=rec.get("document_info"),
                    )
                    st.session_state["ai_insights_cache"] = cache
                ai_text = cache[ds_id].answer
            pdf_bytes = generate_pdf_report(
                df=df,
                dataset_name=rec["name"],
                ai_insights_text=ai_text,
                recommendations_text=custom_notes.strip() or None,
                include_charts=include_charts,
                report_type=report_type,
            )
            file_name = f"{base_name}_{report_type}_report.pdf"

        st.session_state["pdf_preview_bytes"] = pdf_bytes
        st.session_state["pdf_preview_name"] = file_name
        st.session_state["pdf_preview_label"] = f"{ds_id}:{report_type}"
        st.session_state["pdf_preview_page"] = 0
        if build_clicked:
            db.save_report_record(ds_id, report_type, f"{report_type.title()} Report — {rec['name']}", file_name)

with left_viewer:
    pdf_bytes = st.session_state.get("pdf_preview_bytes")
    pdf_name = st.session_state.get("pdf_preview_name", "report.pdf")
    with st.container(border=True):
        if pdf_bytes:
            doc = pdfium.PdfDocument(pdf_bytes)
            try:
                total_pages = len(doc)
                cur_page = min(st.session_state.get("pdf_preview_page", 0), max(total_pages - 1, 0))

                v1, v2, v3, v4 = st.columns([1.8, 0.8, 0.9, 0.8])
                v1.download_button(
                    "⬇ DOWNLOAD PDF REPORT",
                    data=pdf_bytes,
                    file_name=pdf_name,
                    mime="application/pdf",
                    type="primary",
                    width="stretch",
                )
                if v2.button("◀ Prev", disabled=(cur_page <= 0), width="stretch"):
                    st.session_state["pdf_preview_page"] = cur_page - 1
                    st.rerun()
                v3.markdown(f"<div style='text-align:center; padding-top:8px; font-weight:600;'>Page {cur_page+1} / {total_pages}</div>", unsafe_allow_html=True)
                if v4.button("Next ▶", disabled=(cur_page >= total_pages - 1), width="stretch"):
                    st.session_state["pdf_preview_page"] = cur_page + 1
                    st.rerun()

                page_img = doc[cur_page].render(scale=1.7).to_pil()
                st.image(page_img, width="stretch")
            finally:
                doc.close()
        else:
            st.info("Click **Build & Preview PDF** to render your report.")

