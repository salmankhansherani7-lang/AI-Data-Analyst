"""Page 10: Help & Documentation — Beginner guide, supported formats, and verified AI architecture."""

from __future__ import annotations

import streamlit as st

from modules.config import MAX_FILE_SIZE_MB
from modules.ui_theme import render_top_bar

render_top_bar("Help & Documentation", "Learn how AI Data Analyst works, supported formats, and privacy guarantees.")

c1, c2, c3 = st.columns(3)
with c1:
    with st.container(border=True):
        st.markdown("#### 1. Upload Your Files")
        st.caption(
            f"Drag and drop CSV, XLSX, XLS, JSON, TSV, Parquet, XML, PDF (text, tables, and scanned OCR), DOCX, or TXT files up to {MAX_FILE_SIZE_MB} MB."
        )
with c2:
    with st.container(border=True):
        st.markdown("#### 2. Analyze & Visualize")
        st.caption(
            "Inspect descriptive statistics, univariate/bivariate/multivariate clustering, outliers, and 12 interactive Plotly chart types."
        )
with c3:
    with st.container(border=True):
        st.markdown("#### 3. Ask AI & Export PDF")
        st.caption(
            "Ask plain-English questions grounded in Pandas math, then preview and download PDF reports or PNG/SVG/CSV/XLSX/JSON exports."
        )

c_left, c_right = st.columns(2)
with c_left:
    with st.container(border=True):
        st.subheader("Verified AI Architecture")
        st.markdown(
            """
            1. You ask a question in plain English.
            2. Python & Pandas compute exact totals, averages, tables, trends, correlations, or charts.
            3. Google Gemini explains those **verified figures** without inventing math or running arbitrary code.
            4. If Gemini is offline or unconfigured, a Pandas fallback automatically answers supported calculations.
            """
        )

with c_right:
    with st.container(border=True):
        st.subheader("Supported File Formats")
        st.markdown(
            """
            - **Structured Datasets:** CSV, XLSX, XLS, JSON / JSONL, TSV, Parquet, XML
            - **Documents:** PDF (readable text + extracted tables + OCR for scanned PDFs), DOCX, TXT
            - **Export Formats:** Complete/Executive/Statistical/Quality PDF, Multi-Chart PDF, Chart PNG, Chart SVG, Chart CSV, Original/Cleaned CSV, Excel XLSX, JSON
            """
        )

