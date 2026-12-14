"""Page 3: AI Assistant — Conversational Gemini analytics grounded in Pandas computations."""

from __future__ import annotations

import streamlit as st

from modules.ai_assistant import ask_dataset_question
from modules.config import get_configured_api_key, mask_api_key
from modules.security import detect_sensitive_columns
from modules.ui_theme import render_page_header, require_dataset_or_prompt

render_page_header(
    title="Conversational AI Data Assistant",
    description="Ask questions about your dataset in plain English. Calculations are verified by Pandas before Gemini interprets the results.",
    badge="Phase 7 • Google Gemini + Verified Pandas",
)

df = require_dataset_or_prompt()
dataset_name = st.session_state.get("dataset_name", "Dataset")
model_name = st.session_state.get("gemini_model", "gemini-3.8-flash")
session_key = st.session_state.get("session_api_key", "")
resolved_key = get_configured_api_key(session_key)

# Privacy notice and sensitive column inspection
sensitive_cols = detect_sensitive_columns(df)
with st.expander("Privacy & AI Data Handling Notice", expanded=not st.session_state.get("ai_consent_acknowledged", False)):
    st.markdown(
        f"""
        - **External AI Provider:** When Gemini is connected (`{model_name}`), only computed dataset summaries, schema metadata, and up to 12 sample rows are shared with Google Gemini.
        - **No Arbitrary Code Execution:** Gemini never executes Python or SQL on your dataset.
        - **API Key Status:** `{mask_api_key(resolved_key)}`
        """
    )
    if sensitive_cols:
        col_list = ", ".join(f"`{item['column']}`" for item in sensitive_cols)
        if st.session_state.get("redact_sensitive_ai", True):
            st.info(f"Privacy Protection Active: Potentially sensitive columns ({col_list}) are automatically masked as `[REDACTED]` before sending sample rows to Gemini.")
        else:
            st.warning(f"Potentially sensitive columns detected ({col_list}). Enable auto-redaction in Settings if needed.")

    consent = st.checkbox(
        "I understand that summarized dataset context may be sent to Google Gemini when configured.",
        value=st.session_state.get("ai_consent_acknowledged", True),
        key="ai_consent_checkbox",
    )
    st.session_state["ai_consent_acknowledged"] = consent

if not resolved_key:
    st.warning(
        "Gemini API key is not configured yet. You can still ask questions using our **Verified Local Pandas Fallback**, or add your key in **Settings** or `.env`."
    )

# Quick clickable starter prompts
st.markdown("**Suggested Questions:**")
starter_questions = [
    "What are my total sales?",
    "Which product has the highest profit?",
    "Show monthly sales trends.",
    "Find missing values.",
    "What are the most important insights?",
]
btn_cols = st.columns(len(starter_questions))
triggered_question = None
for col, q in zip(btn_cols, starter_questions):
    with col:
        if st.button(q, key=f"ai_chip_{q}", width="stretch"):
            triggered_question = q

# Handle pending question passed from Getting Started page
if st.session_state.get("pending_ai_question"):
    triggered_question = st.session_state.pop("pending_ai_question")

# Render chat history
for idx, msg in enumerate(st.session_state.get("chat_history", [])):
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant" and msg.get("meta"):
            meta = msg["meta"]
            st.caption(f"Engine: `{meta.get('model_used', 'unknown')}`")
            if meta.get("error_message"):
                st.warning(meta["error_message"])
            if meta.get("verified_facts"):
                with st.expander("View Verified Pandas Computations"):
                    st.json(meta["verified_facts"])
            follow_ups = meta.get("follow_up_questions", [])
            if follow_ups and idx == len(st.session_state["chat_history"]) - 1:
                st.caption("Suggested follow-up questions:")
                f_cols = st.columns(len(follow_ups))
                for f_col, fq in zip(f_cols, follow_ups):
                    with f_col:
                        if st.button(fq, key=f"followup_{idx}_{fq}", width="stretch"):
                            triggered_question = fq

user_input = st.chat_input("Ask a question about your dataset (e.g., Which region leads in sales?)")
active_question = triggered_question or user_input

if active_question:
    st.session_state["checklist"]["asked_ai"] = True
    st.session_state["chat_history"].append({"role": "user", "content": active_question})

    with st.spinner("Computing Pandas statistics and generating AI response..."):
        ai_res = ask_dataset_question(
            df=df,
            dataset_name=dataset_name,
            question=active_question,
            api_key=session_key,
            model=model_name,
            chat_history=st.session_state["chat_history"][:-1],
            redact_sensitive=st.session_state.get("redact_sensitive_ai", True),
        )

    st.session_state["chat_history"].append(
        {
            "role": "assistant",
            "content": ai_res.answer,
            "meta": {
                "used_gemini": ai_res.used_gemini,
                "model_used": ai_res.model_used,
                "error_message": ai_res.error_message,
                "verified_facts": ai_res.verified_facts,
                "follow_up_questions": ai_res.follow_up_questions,
            },
        }
    )
    st.rerun()

if st.session_state.get("chat_history"):
    if st.button("Clear Conversation", type="secondary"):
        st.session_state["chat_history"] = []
        st.rerun()
