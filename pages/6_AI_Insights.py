"""Page 6: AI Insights — Separates Verified Pandas Statistical Findings from Gemini Business Interpretations."""

from __future__ import annotations

import streamlit as st

from modules.ai_assistant import generate_executive_insights
from modules.data_analyzer import compute_automated_findings
from modules.ui_theme import render_top_bar, require_uploaded_dataset

render_top_bar("AI Insights", "Clear separation between deterministic Pandas findings and AI business interpretations.")
rec, df = require_uploaded_dataset()
ds_id = rec["id"]

# Section A: Verified Statistical Findings
with st.container(border=True):
    h1, h2 = st.columns([3, 1])
    with h1:
        st.caption("SECTION A · DETERMINISTIC PANDAS MATH")
        st.subheader("Verified Statistical Findings")
    with h2:
        refresh = st.button("Refresh Insights", type="primary", width="stretch")

    findings = compute_automated_findings(df)
    if not findings:
        st.info("No notable statistical anomalies or trends detected.")
    else:
        f_cols = st.columns(2)
        for idx, f in enumerate(findings):
            with f_cols[idx % 2]:
                msg = f"**[{f['category']}] {f['title']}**\n\n{f['evidence']}"
                if f["severity"] == "Warning":
                    st.warning(msg)
                elif f["severity"] == "Good":
                    st.success(msg)
                else:
                    st.info(msg)

st.markdown("")

# Section B: AI Business Interpretations
with st.container(border=True):
    st.caption("SECTION B · AI BUSINESS INTERPRETATION")
    st.subheader("AI Insights, Risks & Business Recommendations")

    cache = st.session_state.get("ai_insights_cache", {})
    if refresh or ds_id not in cache:
        with st.spinner("Generating executive interpretation with Google Gemini..."):
            ai_res = generate_executive_insights(
                df=df,
                dataset_name=rec["name"],
                api_key=st.session_state.get("session_api_key", ""),
                model=st.session_state.get("gemini_model", "gemini-2.5-flash"),
                redact_sensitive=st.session_state.get("redact_sensitive_ai", True),
                document_info=rec.get("document_info"),
            )
            cache[ds_id] = ai_res
            st.session_state["ai_insights_cache"] = cache

    cached = cache.get(ds_id)
    if cached:
        if cached.error_message:
            st.warning(cached.error_message)
        st.markdown(cached.answer)
        st.caption(f"Engine: `{cached.model_used}`")

