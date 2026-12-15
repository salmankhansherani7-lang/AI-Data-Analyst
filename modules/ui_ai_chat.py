"""Reusable Streamlit Ask AI chat panel shared by Overview dock and Full-Page AI Assistant."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from backend import database as db
from modules.ai_assistant import ask_dataset_question
from modules.file_handler import classify_column_types


def render_ai_chat_panel(
    rec: dict,
    df: pd.DataFrame,
    key_prefix: str = "ai_panel",
    compact: bool = False,
) -> None:
    """Render conversational Gemini + Verified Pandas assistant with inline charts and tables."""
    ds_id = rec["id"]
    ds_name = rec["name"]
    col_types = classify_column_types(df)
    num_cols = col_types["numeric"]
    cat_cols = col_types["categorical"]

    with st.container(border=True):
        hdr_c1, hdr_c2 = st.columns([3, 1])
        with hdr_c1:
            st.markdown(f"**✨ Ask AI** · `{ds_name}`")
        with hdr_c2:
            if st.button("Clear", key=f"{key_prefix}_clear", width="stretch"):
                db.clear_conversation_messages(ds_id)
                st.rerun()

        history = db.get_conversation_messages(ds_id)

        if not history:
            st.caption("Ask plain-English questions. Calculations are verified via Pandas before Gemini explains them.")
            starters = [
                "Summarize my dataset",
                f"Calculate average and max {num_cols[0]}" if num_cols else "Show top 10 records",
                f"Which {cat_cols[0]} performs best?" if (cat_cols and num_cols) else "Identify missing values and duplicates",
                f"Generate a bar chart of {num_cols[0]}" if num_cols else "Give me five important insights",
            ]
            for s_idx, s_q in enumerate(starters):
                if st.button(s_q, key=f"{key_prefix}_starter_{s_idx}", width="stretch"):
                    st.session_state["pending_ai_question"] = s_q

        # Display chat history inside scrollable container
        chat_box = st.container(height=420 if compact else 480, border=False)
        with chat_box:
            for m_idx, msg in enumerate(history):
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"])
                    meta = msg.get("meta") or {}
                    if msg["role"] == "assistant":
                        if meta.get("error_message"):
                            st.warning(meta["error_message"])
                        if meta.get("table_data"):
                            if meta.get("table_caption"):
                                st.caption(meta["table_caption"])
                            st.dataframe(pd.DataFrame(meta["table_data"]), width="stretch")
                        if meta.get("chart_payload") and meta["chart_payload"].get("figure"):
                            fig = go.Figure(meta["chart_payload"]["figure"])
                            st.plotly_chart(fig, width="stretch", key=f"{key_prefix}_chart_{m_idx}")
                        if meta.get("model_used"):
                            st.caption(f"Engine: `{meta['model_used']}`")

        # Input box
        with st.form(f"{key_prefix}_form", clear_on_submit=True):
            q_col, btn_col = st.columns([4.2, 1])
            with q_col:
                typed_q = st.text_input(
                    "Ask a question",
                    placeholder="Ask anything about your data...",
                    label_visibility="collapsed",
                )
            with btn_col:
                submitted = st.form_submit_button("Send", type="primary", width="stretch")

        pending_q = st.session_state.pop("pending_ai_question", None)
        chart_ctx = st.session_state.pop("pending_chart_explain", None)
        active_q = pending_q or (typed_q.strip() if submitted and typed_q.strip() else None)

        if active_q:
            db.add_conversation_message(ds_id, "user", active_q)
            with st.spinner("Computing Pandas statistics & querying Gemini..."):
                res = ask_dataset_question(
                    df=df,
                    dataset_name=ds_name,
                    question=active_q,
                    api_key=st.session_state.get("session_api_key", ""),
                    model=st.session_state.get("gemini_model", "gemini-2.5-flash"),
                    chat_history=history,
                    redact_sensitive=st.session_state.get("redact_sensitive_ai", True),
                    document_info=rec.get("document_info"),
                    chart_context=chart_ctx,
                )
            db.add_conversation_message(
                ds_id,
                "assistant",
                res.answer,
                meta={
                    "used_gemini": res.used_gemini,
                    "model_used": res.model_used,
                    "verified_facts": res.verified_facts,
                    "table_data": res.table_data,
                    "table_caption": res.table_caption,
                    "chart_payload": res.chart_payload,
                    "follow_up_questions": res.follow_up_questions,
                    "error_message": res.error_message,
                },
            )
            st.rerun()

