"""AI Data Analyst — Main Streamlit Entrypoint and Multipage Router."""

from __future__ import annotations

import streamlit as st

from modules.config import APP_TITLE, LOGO_PATH
from modules.ui_theme import apply_saas_theme, init_session_state, render_sidebar_controls

st.set_page_config(
    page_title=APP_TITLE,
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session_state()
apply_saas_theme()
render_sidebar_controls()

onboarded = st.session_state.get("onboarding_completed", False)

pages = [
    st.Page(
        "pages/1_Getting_Started.py",
        title="Home / Getting Started",
        icon=":material/home:",
        default=not onboarded,
    ),
    st.Page(
        "pages/2_Data_Analysis.py",
        title="Data Analysis",
        icon=":material/analytics:",
        default=onboarded,
    ),
    st.Page(
        "pages/3_AI_Assistant.py",
        title="AI Assistant",
        icon=":material/chat:",
    ),
    st.Page(
        "pages/4_Visualizations.py",
        title="Visualizations",
        icon=":material/bar_chart:",
    ),
    st.Page(
        "pages/5_AI_Insights.py",
        title="AI Insights",
        icon=":material/auto_awesome:",
    ),
    st.Page(
        "pages/6_Reports.py",
        title="Reports",
        icon=":material/description:",
    ),
    st.Page(
        "pages/7_Settings.py",
        title="Settings",
        icon=":material/settings:",
    ),
    st.Page(
        "pages/8_About_Project.py",
        title="About Project",
        icon=":material/info:",
    ),
]

pg = st.navigation(pages)
pg.run()
