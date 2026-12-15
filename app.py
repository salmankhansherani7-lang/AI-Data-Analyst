"""AI Data Analyst — Streamlit Community Cloud Entrypoint & 10-Page SaaS Router."""

from __future__ import annotations

import streamlit as st

from modules.config import APP_TITLE, LOGO_PATH
from modules.ui_theme import (
    apply_saas_theme,
    init_session_state,
    render_sidebar_branding,
    render_sidebar_footer,
)

st.set_page_config(
    page_title=APP_TITLE,
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session_state()
apply_saas_theme()
render_sidebar_branding()

pages = [
    st.Page("pages/1_Overview.py", title="Overview", icon=":material/dashboard:", default=True),
    st.Page("pages/2_Data_Management.py", title="Data Management", icon=":material/database:"),
    st.Page("pages/3_Data_Analysis.py", title="Data Analysis", icon=":material/analytics:"),
    st.Page("pages/4_Visualizations.py", title="Visualizations", icon=":material/bar_chart:"),
    st.Page("pages/5_AI_Assistant.py", title="AI Assistant", icon=":material/chat:"),
    st.Page("pages/6_AI_Insights.py", title="AI Insights", icon=":material/auto_awesome:"),
    st.Page("pages/7_Reports_Exports.py", title="Reports & Exports", icon=":material/description:"),
    st.Page("pages/8_History.py", title="History", icon=":material/history:"),
    st.Page("pages/9_Settings.py", title="Settings", icon=":material/settings:"),
    st.Page("pages/10_Help_Docs.py", title="Help & Docs", icon=":material/help:"),
]

pg = st.navigation(pages)
render_sidebar_footer()
pg.run()
