"""Page 9: Settings — Profile, Light/Dark theme, Gemini model diagnostics, and privacy controls."""

from __future__ import annotations

import streamlit as st

from backend import database as db
from modules.ai_assistant import check_gemini_health
from modules.config import AVAILABLE_GEMINI_MODELS, get_configured_api_key, mask_api_key
from modules.ui_theme import render_top_bar

render_top_bar("Settings", "Manage your profile, theme, Google Gemini model health, and privacy protections.")

with st.container(border=True):
    st.subheader("User Profile & Appearance")
    c1, c2, c3 = st.columns(3)
    user_name = c1.text_input("Display Name", value=st.session_state.get("user_name", "Data Analyst"))
    user_email = c2.text_input("Email", value=st.session_state.get("user_email", ""), placeholder="name@company.com")
    theme_mode = c3.selectbox(
        "Theme Mode",
        options=["light", "dark"],
        format_func=lambda x: "Light Mode (Default)" if x == "light" else "Dark Mode",
        index=0 if st.session_state.get("theme_mode", "light") == "light" else 1,
    )

with st.container(border=True):
    st.subheader("Google Gemini AI Configuration & Health Check")
    session_key = st.session_state.get("session_api_key", "")
    resolved_key = get_configured_api_key(session_key)
    st.info(f"**Configured Key Status:** `{mask_api_key(resolved_key)}` (loaded securely from `.env`, `st.secrets`, or session override)")

    g1, g2 = st.columns(2)
    cur_model = st.session_state.get("gemini_model", AVAILABLE_GEMINI_MODELS[0])
    chosen_model = g1.selectbox(
        "Gemini Model",
        options=AVAILABLE_GEMINI_MODELS,
        index=AVAILABLE_GEMINI_MODELS.index(cur_model) if cur_model in AVAILABLE_GEMINI_MODELS else 0,
        help="Includes automatic fallback across supported Gemini models if one ID is unavailable.",
    )
    new_session_key = g2.text_input(
        "Session-Only Gemini API Key (Optional Override)",
        value=session_key,
        type="password",
        placeholder="Paste key for this browser session only...",
    )

    redact = st.checkbox(
        "Automatically redact detected PII columns (email, phone, card numbers, SSN) before sending sample rows to Gemini",
        value=st.session_state.get("redact_sensitive_ai", True),
    )

    b1, b2 = st.columns([1.2, 1])
    if b1.button("Test Gemini Connection & Model Health", width="stretch"):
        with st.spinner("Checking Gemini API health..."):
            health = check_gemini_health(api_key=new_session_key, model=chosen_model)
        if health["connected"]:
            st.success(health["message"])
        else:
            st.error(health["message"])

    if b2.button("Save Settings", type="primary", width="stretch"):
        st.session_state["user_name"] = user_name.strip() or "Data Analyst"
        st.session_state["user_email"] = user_email.strip()
        st.session_state["theme_mode"] = theme_mode
        st.session_state["gemini_model"] = chosen_model
        st.session_state["session_api_key"] = new_session_key.strip()
        st.session_state["redact_sensitive_ai"] = redact
        db.update_settings(
            {
                "user_name": st.session_state["user_name"],
                "user_email": st.session_state["user_email"],
                "theme": theme_mode,
                "gemini_model": chosen_model,
                "redact_sensitive": "true" if redact else "false",
            }
        )
        st.success("Settings saved.")
        st.rerun()

