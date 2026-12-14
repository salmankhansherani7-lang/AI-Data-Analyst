"""Page 6: Reports — Generate and download ReportLab PDF executive reports and CSV datasets."""

from __future__ import annotations

import streamlit as st

from modules.ai_assistant import generate_executive_insights
from modules.data_cleaner import export_dataframe_csv
from modules.report_generator import generate_pdf_report
from modules.ui_theme import render_page_header, require_dataset_or_prompt

render_page_header(
    title="Executive Reports & Exports",
    description="Download a polished multi-page PDF analytics report with statistics, charts, and AI recommendations, or export datasets as CSV.",
    badge="Phase 9 • ReportLab PDF & CSV Export",
)

df = require_dataset_or_prompt()
dataset_name = st.session_state.get("dataset_name", "Dataset")
base_name = dataset_name.rsplit(".", 1)[0]

with st.container(border=True):
    st.subheader("Configure PDF Executive Report")
    c1, c2 = st.columns(2)
    with c1:
        include_charts = st.checkbox("Include embedded summary charts", value=True)
        auto_ai = st.checkbox(
            "Ensure AI insights are included (runs AI/local brief if not cached yet)",
            value=True,
        )
    with c2:
        custom_notes = st.text_area(
            "Optional Analyst Notes / Recommendations",
            placeholder="Add any custom notes or action items to include in the PDF...",
            height=90,
        )

    if st.button("Build PDF Report", type="primary"):
        cached = st.session_state.get("ai_insights_cache")
        if auto_ai and (cached is None or st.session_state.get("ai_insights_dataset") != dataset_name):
            with st.spinner("Generating insights section for PDF..."):
                cached = generate_executive_insights(
                    df=df,
                    dataset_name=dataset_name,
                    api_key=st.session_state.get("session_api_key", ""),
                    model=st.session_state.get("gemini_model", "gemini-3.8-flash"),
                    redact_sensitive=st.session_state.get("redact_sensitive_ai", True),
                )
                st.session_state["ai_insights_cache"] = cached
                st.session_state["ai_insights_dataset"] = dataset_name

        ai_text = cached.answer if cached is not None else None
        with st.spinner("Rendering ReportLab PDF document..."):
            pdf_bytes = generate_pdf_report(
                df=df,
                dataset_name=dataset_name,
                ai_insights_text=ai_text,
                recommendations_text=custom_notes.strip() or None,
                include_charts=include_charts,
            )
        st.session_state["generated_pdf_bytes"] = pdf_bytes
        st.session_state["generated_pdf_name"] = f"{base_name}_analytics_report.pdf"
        st.session_state["checklist"]["downloaded_report"] = True
        st.success("PDF report built successfully! Click below to download.")

    if st.session_state.get("generated_pdf_bytes"):
        st.download_button(
            label="Download PDF Report",
            data=st.session_state["generated_pdf_bytes"],
            file_name=st.session_state.get("generated_pdf_name", "analytics_report.pdf"),
            mime="application/pdf",
            type="primary",
            width="stretch",
        )

st.markdown("")

with st.container(border=True):
    st.subheader("Dataset CSV Downloads")
    dl1, dl2 = st.columns(2)
    with dl1:
        raw_df = st.session_state.get("raw_df")
        if raw_df is not None:
            st.download_button(
                "Download Original Dataset (CSV)",
                data=export_dataframe_csv(raw_df),
                file_name=f"{base_name}_original.csv",
                mime="text/csv",
                width="stretch",
            )
    with dl2:
        working_df = st.session_state.get("working_df")
        if working_df is not None:
            st.download_button(
                "Download Cleaned / Working Dataset (CSV)",
                data=export_dataframe_csv(working_df),
                file_name=f"{base_name}_cleaned.csv",
                mime="text/csv",
                width="stretch",
            )
