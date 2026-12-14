"""Page 7: Settings — Theme preferences, Gemini model/API key testing, and security controls."""

from __future__ import annotations

import streamlit as st

from modules.ai_assistant import test_gemini_connection
from modules.config import (
    AVAILABLE_GEMINI_MODELS,
    MAX_FILE_SIZE_MB,
    get_configured_api_key,
    mask_api_key,
)
from modules.security import detect_sensitive_columns
from modules.ui_theme import get_active_dataframe, render_page_header

render_page_header(
    title="Settings & Gemini Configuration",
    description="Manage dashboard appearance, Google Gemini model selection, connection testing, and data privacy protections.",
    badge="Configuration & Security",
)

# 1. Appearance
with st.container(border=True):
    st.subheader("Appearance & Onboarding")
    c1, c2 = st.columns(2)
    with c1:
        selected_theme = st.radio(
            "Color Theme",
            options=["light", "dark"],
            format_func=lambda m: "Light Mode (Clean SaaS)" if m == "light" else "Dark Mode (Slate)",
            index=0 if st.session_state.get("theme_mode", "light") == "light" else 1,
            horizontal=True,
        )
        if selected_theme != st.session_state.get("theme_mode"):
            st.session_state["theme_mode"] = selected_theme
            st.rerun()
    with c2:
        onboarded = st.checkbox(
            "Skip Getting Started as default landing page",
            value=st.session_state.get("onboarding_completed", False),
        )
        st.session_state["onboarding_completed"] = onboarded

# 2. Google Gemini API Configuration
with st.container(border=True):
    st.subheader("Google Gemini API Configuration")
    session_key = st.session_state.get("session_api_key", "")
    resolved_key = get_configured_api_key(session_key)

    st.info(
        f"**Current API Key Status:** `{mask_api_key(resolved_key)}`  \n"
        "Keys are read securely from `.env`, Streamlit `st.secrets`, or the temporary session field below — never stored in code or displayed in logs."
    )

    col_m1, col_m2 = st.columns(2)
    with col_m1:
        current_model = st.session_state.get("gemini_model", "gemini-3.8-flash")
        model_options = AVAILABLE_GEMINI_MODELS + (
            [current_model] if current_model not in AVAILABLE_GEMINI_MODELS else []
        ) + ["Custom..."]
        chosen_opt = st.selectbox(
            "Gemini Model",
            options=model_options,
            index=model_options.index(current_model) if current_model in model_options else 0,
            help="Default is gemini-3.8-flash. Switch models if needed for your API tier.",
        )
        if chosen_opt == "Custom...":
            custom_model = st.text_input("Custom Gemini Model ID", value=current_model)
            st.session_state["gemini_model"] = custom_model.strip() or "gemini-3.8-flash"
        else:
            st.session_state["gemini_model"] = chosen_opt

    with col_m2:
        new_session_key = st.text_input(
            "Session-Only Gemini API Key (Optional Override)",
            value=session_key,
            type="password",
            placeholder="Paste key for this browser session only...",
            help="Stored only in memory for this session. Never written to disk or Git.",
        )
        if new_session_key != session_key:
            st.session_state["session_api_key"] = new_session_key.strip()

    btn_col1, btn_col2 = st.columns([1, 2])
    with btn_col1:
        if st.button("Test Gemini Connection", type="primary", width="stretch"):
            with st.spinner("Testing Google Gemini API connectivity..."):
                ok, msg = test_gemini_connection(
                    api_key=st.session_state.get("session_api_key", ""),
                    model=st.session_state.get("gemini_model", "gemini-3.8-flash"),
                )
            if ok:
                st.success(msg)
            else:
                st.error(msg)
    with btn_col2:
        if st.session_state.get("session_api_key"):
            if st.button("Clear Session Key"):
                st.session_state["session_api_key"] = ""
                st.rerun()

# 3. Privacy & Security Guardrails
with st.container(border=True):
    st.subheader("Privacy & Security Controls")
    redact = st.toggle(
        "Automatically redact detected PII / sensitive columns before sending sample rows to Gemini",
        value=st.session_state.get("redact_sensitive_ai", True),
    )
    st.session_state["redact_sensitive_ai"] = redact

    st.markdown(
        f"""
        - **Maximum Upload Size:** `{MAX_FILE_SIZE_MB} MB`
        - **Allowed File Formats:** `.csv`, `.xlsx`, `.xls` (validated via file signature checks)
        - **Code Execution Guard:** Arbitrary Python/SQL execution from AI or user prompts is strictly disabled.
        - **Original Dataset Integrity:** Raw uploaded files are preserved untouched; cleaning operates on an isolated copy.
        """
    )

    active_df = get_active_dataframe()
    if active_df is not None:
        hits = detect_sensitive_columns(active_df)
        if hits:
            st.warning("Potentially sensitive columns detected in the active dataset:")
            for h in hits:
                st.write(f"- `{h['column']}`: {h['reason']}")
        else:
            st.success("No obvious PII/sensitive columns detected in the active dataset.")
