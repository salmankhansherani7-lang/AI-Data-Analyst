"""Page 1: Overview Dashboard — Empty upload workspace (zero random data) or dynamic BI dashboard + Ask AI dock."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from modules.data_analyzer import (
    compute_automated_findings,
    compute_data_quality_audit,
    compute_dynamic_kpis,
    compute_overview_metrics,
)
from modules.ui_ai_chat import render_ai_chat_panel
from modules.ui_theme import (
    process_and_store_uploads,
    render_kpi_cards,
    render_top_bar,
)
from modules.visualization import build_plotly_chart

rec, df = render_top_bar("Overview", "Upload your data, explore dynamic KPIs, charts, and verified AI insights.")

# Clean Empty State when NO dataset has been uploaded yet (ZERO preloaded fake data!)
if rec is None or df is None:
    with st.container(border=True):
        st.markdown("### Upload Your Data. Ask Anything. Discover Insights.")
        st.caption(
            "No random or fake demonstration values are preloaded. Upload your own structured datasets or documents below to compute real KPIs, charts, and Gemini AI insights."
        )
        uploaded = st.file_uploader(
            "Drag and drop files here (CSV, XLSX, XLS, JSON, TSV, Parquet, XML, PDF w/ OCR, DOCX, TXT)",
            type=["csv", "xlsx", "xls", "json", "tsv", "parquet", "xml", "pdf", "docx", "txt"],
            accept_multiple_files=True,
            key="overview_empty_uploader",
        )
        if uploaded:
            with st.spinner("Validating and parsing uploaded files..."):
                added, errs = process_and_store_uploads(uploaded)
            for err in errs:
                st.error(err)
            if added:
                st.success(f"Loaded {', '.join(item['name'] for item in added)} successfully.")
                st.rerun()

    st.markdown("")
    c1, c2, c3 = st.columns(3)
    with c1:
        with st.container(border=True):
            st.markdown("#### ✨ Power up with AI")
            st.caption("Ask plain-English questions. Every figure is computed by Pandas before Gemini explains it.")
    with c2:
        with st.container(border=True):
            st.markdown("#### 📊 Visualize your data")
            st.caption("Build 12 interactive Plotly chart types and download any chart as PNG, SVG, CSV, or PDF.")
    with c3:
        with st.container(border=True):
            st.markdown("#### 📄 Quality & PDF Reports")
            st.caption("Audit missing values, duplicates, and outliers, then preview and download multi-page PDF reports.")
    st.stop()

# Active Dataset Dashboard + Dockable Right-Side Ask AI Panel (Screenshot 4, 5, 6)
show_ai = st.toggle("Show Ask AI Assistant Panel", value=st.session_state.get("show_ai_drawer", True), key="ov_ai_toggle")
st.session_state["show_ai_drawer"] = show_ai

if show_ai:
    main_col, ai_col = st.columns([2.25, 1.05], gap="medium")
else:
    main_col = st.container()
    ai_col = None

with main_col:
    # Dataset Information Strip
    with st.container(border=True):
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Active File", rec["name"][:24])
        m2.metric("Format & Size", f"{rec['file_format']} · {rec['file_size_bytes']/1024:.1f} KB")
        m3.metric("Records × Columns", f"{len(df):,} × {len(df.columns)}")
        m4.metric("Mode", "Cleaned Copy" if rec.get("use_cleaned") else "Original Data")

    # Dynamic KPI Cards with mini SVG sparklines
    kpis = compute_dynamic_kpis(df)
    render_kpi_cards(kpis)
    st.markdown("")

    ov = compute_overview_metrics(df)
    col_types = ov["column_types"]
    num_cols = col_types["numeric"]
    cat_cols = col_types["categorical"]
    dt_cols = col_types["datetime"]
    theme = st.session_state.get("theme_mode", "light")

    # Dynamic Overview Charts Row 1
    c_left, c_right = st.columns(2)
    with c_left:
        with st.container(border=True):
            if dt_cols and num_cols:
                fig, _ = build_plotly_chart(df, "Area Chart", x_col=dt_cols[0], y_col=num_cols[0], title=f"{num_cols[0]} Trend", theme_mode=theme)
            elif cat_cols and num_cols:
                fig, _ = build_plotly_chart(df, "Line Chart", x_col=cat_cols[0], y_col=num_cols[0], title=f"{num_cols[0]} across {cat_cols[0]}", theme_mode=theme)
            elif num_cols:
                fig, _ = build_plotly_chart(df, "Distribution Plot", x_col=num_cols[0], title=f"Distribution of {num_cols[0]}", theme_mode=theme)
            else:
                fig = None
            if fig:
                fig.update_layout(height=300)
                st.plotly_chart(fig, width="stretch")
            else:
                st.caption("Upload numeric/date columns to view trend charts.")

    with c_right:
        with st.container(border=True):
            if cat_cols:
                cat_pick = next((c for c in cat_cols if 2 <= df[c].nunique(dropna=True) <= 25), cat_cols[0])
                y_pick = num_cols[0] if num_cols else "(Row Count)"
                fig_bar, _ = build_plotly_chart(df, "Bar Chart", x_col=cat_pick, y_col=y_pick, top_n=10, title=f"Top {cat_pick}", theme_mode=theme)
                if fig_bar:
                    fig_bar.update_layout(height=300)
                    st.plotly_chart(fig_bar, width="stretch")
            elif num_cols:
                fig_hist, _ = build_plotly_chart(df, "Histogram", x_col=num_cols[0], title=f"Histogram of {num_cols[0]}", theme_mode=theme)
                if fig_hist:
                    fig_hist.update_layout(height=300)
                    st.plotly_chart(fig_hist, width="stretch")

    # Dynamic Overview Charts Row 2
    c2_left, c2_right = st.columns(2)
    with c2_left:
        with st.container(border=True):
            if cat_cols:
                cat_pick = next((c for c in cat_cols if 2 <= df[c].nunique(dropna=True) <= 20), cat_cols[0])
                y_pick = num_cols[0] if num_cols else "(Row Count)"
                fig_donut, _ = build_plotly_chart(df, "Donut Chart", x_col=cat_pick, y_col=y_pick, top_n=7, title=f"Share by {cat_pick}", theme_mode=theme)
                if fig_donut:
                    fig_donut.update_layout(height=300)
                    st.plotly_chart(fig_donut, width="stretch")
            elif len(num_cols) >= 2:
                fig_sc, _ = build_plotly_chart(df, "Scatter Plot", x_col=num_cols[0], y_col=num_cols[1], theme_mode=theme)
                if fig_sc:
                    fig_sc.update_layout(height=300)
                    st.plotly_chart(fig_sc, width="stretch")

    with c2_right:
        with st.container(border=True):
            if len(num_cols) >= 2:
                fig_corr, _ = build_plotly_chart(df, "Correlation Matrix", title="Correlation Matrix", theme_mode=theme)
                if fig_corr:
                    fig_corr.update_layout(height=300)
                    st.plotly_chart(fig_corr, width="stretch")
            else:
                quality = compute_data_quality_audit(df)
                st.markdown("**Data Quality Summary**")
                st.progress(min(100, int(quality["completeness_pct"])) / 100, text=f"{quality['completeness_pct']}% Complete")
                st.write(f"- Missing Cells: `{quality['missing_cells']:,}`")
                st.write(f"- Duplicate Rows: `{quality['duplicate_rows']:,}`")

    # Findings + Preview Row
    f_col, p_col = st.columns([1, 1.35])
    with f_col:
        with st.container(border=True):
            st.markdown("**Verified Statistical Findings**")
            findings = compute_automated_findings(df)
            for f in findings[:4]:
                if f["severity"] == "Warning":
                    st.warning(f"**{f['title']}** — {f['evidence']}")
                else:
                    st.info(f"**{f['title']}** — {f['evidence']}")

    with p_col:
        with st.container(border=True):
            st.markdown("**Recent Data Preview**")
            st.dataframe(df.head(8), width="stretch")

if ai_col is not None:
    with ai_col:
        render_ai_chat_panel(rec, df, key_prefix="overview_ai", compact=True)

