"""Shared SaaS UI theme system, session state initialization, and reusable dashboard components."""

from __future__ import annotations

import html
from typing import Any

import streamlit as st

from modules.config import LOGO_PATH, get_default_model
from modules.file_handler import load_dataset_from_bytes, load_sample_dataset


def init_session_state() -> None:
    """Initialize all persistent session keys safely."""
    defaults: dict[str, Any] = {
        "theme_mode": "light",
        "onboarding_completed": _read_onboarding_query_flag(),
        "raw_df": None,
        "working_df": None,
        "dataset_name": None,
        "dataset_metadata": {},
        "dataset_warnings": [],
        "dataset_source": None,
        "cleaning_log": [],
        "use_cleaned_df": False,
        "excel_sheet_names": [],
        "selected_excel_sheet": None,
        "uploaded_file_bytes": None,
        "chat_history": [],
        "ai_insights_cache": None,
        "ai_insights_dataset": None,
        "ai_consent_acknowledged": False,
        "gemini_model": get_default_model(),
        "session_api_key": "",
        "redact_sensitive_ai": True,
        "checklist": {
            "read_intro": False,
            "loaded_sample": False,
            "explored_data": False,
            "generated_chart": False,
            "asked_ai": False,
            "downloaded_report": False,
        },
        "pending_ai_question": "",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _read_onboarding_query_flag() -> bool:
    try:
        return st.query_params.get("onboarded", "0") == "1"
    except Exception:
        return False


def mark_onboarding_completed() -> None:
    """Persist onboarding preference in session and URL query params without forcing re-runs."""
    st.session_state["onboarding_completed"] = True
    st.session_state["checklist"]["read_intro"] = True
    try:
        st.query_params["onboarded"] = "1"
    except Exception:
        pass


def get_active_dataframe():
    """Return the active working DataFrame (cleaned copy if toggled, else original immutable copy)."""
    if st.session_state.get("use_cleaned_df") and st.session_state.get("working_df") is not None:
        return st.session_state["working_df"]
    return st.session_state.get("raw_df")


def set_loaded_dataset(result, source_label: str = "upload", file_bytes: bytes | None = None) -> None:
    """Store a newly loaded DatasetLoadResult cleanly in session state."""
    st.session_state["raw_df"] = result.df.copy()
    st.session_state["working_df"] = result.df.copy()
    st.session_state["use_cleaned_df"] = False
    st.session_state["cleaning_log"] = []
    st.session_state["dataset_name"] = result.metadata.get("file_name", "Dataset")
    st.session_state["dataset_metadata"] = result.metadata
    st.session_state["dataset_warnings"] = result.warnings
    st.session_state["dataset_source"] = source_label
    st.session_state["excel_sheet_names"] = result.sheet_names
    st.session_state["selected_excel_sheet"] = result.selected_sheet
    st.session_state["uploaded_file_bytes"] = file_bytes
    st.session_state["chat_history"] = []
    st.session_state["ai_insights_cache"] = None
    st.session_state["ai_insights_dataset"] = None
    if source_label == "sample":
        st.session_state["checklist"]["loaded_sample"] = True


def apply_saas_theme() -> None:
    """Inject modern SaaS CSS tokens for Light and Dark themes across all pages."""
    mode = st.session_state.get("theme_mode", "light")
    if mode == "dark":
        palette = {
            "bg": "#0B1120",
            "surface": "#111827",
            "surface_alt": "#1E293B",
            "border": "#2A364B",
            "text": "#F1F5F9",
            "muted": "#94A3B8",
            "accent": "#3B82F6",
            "accent_soft": "rgba(59, 130, 246, 0.16)",
            "success": "#10B981",
            "sidebar_bg": "#0F172A",
        }
    else:
        palette = {
            "bg": "#F8FAFC",
            "surface": "#FFFFFF",
            "surface_alt": "#F1F5F9",
            "border": "#E2E8F0",
            "text": "#0F172A",
            "muted": "#475569",
            "accent": "#2563EB",
            "accent_soft": "rgba(37, 99, 235, 0.08)",
            "success": "#059669",
            "sidebar_bg": "#FFFFFF",
        }

    css = f"""
    <style>
        :root {{
            --ai-bg: {palette['bg']};
            --ai-surface: {palette['surface']};
            --ai-surface-alt: {palette['surface_alt']};
            --ai-border: {palette['border']};
            --ai-text: {palette['text']};
            --ai-muted: {palette['muted']};
            --ai-accent: {palette['accent']};
            --ai-accent-soft: {palette['accent_soft']};
            --ai-success: {palette['success']};
            --ai-sidebar: {palette['sidebar_bg']};
        }}

        .stApp {{
            background-color: var(--ai-bg);
            color: var(--ai-text);
            font-family: "Inter", "Segoe UI", -apple-system, BlinkMacSystemFont, sans-serif;
        }}

        section[data-testid="stSidebar"] {{
            background-color: var(--ai-sidebar);
            border-right: 1px solid var(--ai-border);
        }}

        section[data-testid="stSidebar"] * {{
            color: var(--ai-text);
        }}

        .block-container {{
            padding-top: 1.75rem;
            padding-bottom: 2.5rem;
            max-width: 1320px;
        }}

        h1, h2, h3, h4 {{
            color: var(--ai-text) !important;
            letter-spacing: -0.02em;
        }}

        p, li, label, span {{
            color: var(--ai-text);
        }}

        .saas-hero {{
            background: linear-gradient(135deg, var(--ai-surface) 0%, var(--ai-accent-soft) 100%);
            border: 1px solid var(--ai-border);
            border-radius: 16px;
            padding: 1.75rem 2rem;
            margin-bottom: 1.5rem;
            box-shadow: 0 4px 20px rgba(15, 23, 42, 0.05);
        }}

        .saas-badge {{
            display: inline-block;
            background: var(--ai-accent-soft);
            color: var(--ai-accent);
            border: 1px solid var(--ai-accent);
            border-radius: 999px;
            padding: 0.22rem 0.75rem;
            font-size: 0.78rem;
            font-weight: 600;
            margin-bottom: 0.65rem;
        }}

        .saas-card {{
            background: var(--ai-surface);
            border: 1px solid var(--ai-border);
            border-radius: 14px;
            padding: 1.25rem 1.35rem;
            margin-bottom: 1rem;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
        }}

        .kpi-card {{
            background: var(--ai-surface);
            border: 1px solid var(--ai-border);
            border-radius: 12px;
            padding: 1rem 1.15rem;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        }}

        .kpi-label {{
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: var(--ai-muted);
            margin-bottom: 0.25rem;
        }}

        .kpi-value {{
            font-size: 1.55rem;
            font-weight: 700;
            color: var(--ai-text);
            line-height: 1.2;
        }}

        .kpi-sub {{
            font-size: 0.8rem;
            color: var(--ai-muted);
            margin-top: 0.2rem;
        }}

        .workflow-box {{
            background: var(--ai-surface);
            border: 1px solid var(--ai-border);
            border-left: 4px solid var(--ai-accent);
            border-radius: 10px;
            padding: 0.75rem 1rem;
            margin: 0.35rem 0;
            font-weight: 500;
        }}

        .stButton > button {{
            border-radius: 10px;
            font-weight: 600;
            transition: all 0.15s ease;
        }}

        div[data-testid="stDataFrame"] {{
            border: 1px solid var(--ai-border);
            border-radius: 12px;
            overflow: hidden;
        }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)


def render_kpi_row(items: list[tuple[str, str, str]]) -> None:
    """Render a clean responsive row of SaaS metric cards."""
    cols = st.columns(len(items))
    for col, (label, value, sub) in zip(cols, items):
        with col:
            st.markdown(
                f"""
                <div class="kpi-card">
                    <div class="kpi-label">{html.escape(label)}</div>
                    <div class="kpi-value">{html.escape(value)}</div>
                    <div class="kpi-sub">{html.escape(sub)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_page_header(title: str, description: str, badge: str = "AI Data Analyst") -> None:
    """Render a consistent SaaS page banner."""
    st.markdown(
        f"""
        <div class="saas-hero">
            <div class="saas-badge">{html.escape(badge)}</div>
            <h1 style="margin: 0 0 0.4rem 0; font-size: 1.95rem;">{html.escape(title)}</h1>
            <p style="margin: 0; font-size: 1rem; color: var(--ai-muted);">{html.escape(description)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_controls() -> None:
    """Render shared sidebar brand header, dataset quick-uploader, and active dataset status."""
    with st.sidebar:
        if LOGO_PATH.exists():
            col_logo, col_title = st.columns([1, 3.2])
            with col_logo:
                st.image(str(LOGO_PATH), width=44)
            with col_title:
                st.markdown("**AI Data Analyst**")
                st.caption("Upload. Ask. Discover.")
        else:
            st.markdown("### AI Data Analyst")
            st.caption("Upload Your Data. Ask Anything.")

        st.divider()

        # Quick Theme Switch
        current_mode = st.session_state.get("theme_mode", "light")
        is_dark = st.toggle(
            "Dark Theme",
            value=(current_mode == "dark"),
            key="sidebar_theme_toggle",
            help="Switch between light and dark dashboard themes.",
        )
        new_mode = "dark" if is_dark else "light"
        if new_mode != current_mode:
            st.session_state["theme_mode"] = new_mode
            st.rerun()

        # Dataset Upload & Sample Loader
        st.markdown("#### Dataset Workspace")
        uploaded = st.file_uploader(
            "Upload CSV or Excel",
            type=["csv", "xlsx", "xls"],
            key="sidebar_file_uploader",
            help="Supported formats: CSV, XLSX, XLS (up to 50 MB).",
        )
        if uploaded is not None:
            file_bytes = uploaded.getvalue()
            current_bytes = st.session_state.get("uploaded_file_bytes")
            if st.session_state.get("dataset_name") != uploaded.name or current_bytes != file_bytes:
                with st.spinner("Validating and loading dataset..."):
                    result = load_dataset_from_bytes(file_bytes=file_bytes, file_name=uploaded.name)
                if result.success:
                    set_loaded_dataset(result, source_label="upload", file_bytes=file_bytes)
                    st.success(f"Loaded '{uploaded.name}'")
                    st.rerun()
                else:
                    st.error(result.error or "Failed to load uploaded file.")

        if st.button("Try Sample Sales Data", width="stretch", help="Load built-in retail sales sample CSV"):
            result = load_sample_dataset()
            if result.success:
                set_loaded_dataset(result, source_label="sample")
                st.success("Loaded sample_sales.csv")
                st.rerun()
            else:
                st.error(result.error or "Sample dataset unavailable.")

        # Excel sheet switcher if multi-sheet workbook is loaded
        sheets = st.session_state.get("excel_sheet_names", [])
        if len(sheets) > 1 and st.session_state.get("uploaded_file_bytes"):
            current_sheet = st.session_state.get("selected_excel_sheet", sheets[0])
            chosen = st.selectbox(
                "Excel Sheet",
                options=sheets,
                index=sheets.index(current_sheet) if current_sheet in sheets else 0,
            )
            if chosen != current_sheet:
                res = load_dataset_from_bytes(
                    file_bytes=st.session_state["uploaded_file_bytes"],
                    file_name=st.session_state["dataset_name"],
                    sheet_name=chosen,
                )
                if res.success:
                    set_loaded_dataset(
                        res,
                        source_label="upload",
                        file_bytes=st.session_state["uploaded_file_bytes"],
                    )
                    st.rerun()

        # Active dataset summary card
        active_df = get_active_dataframe()
        if active_df is not None:
            view_badge = "Cleaned Copy" if st.session_state.get("use_cleaned_df") else "Original Data"
            st.info(
                f"**Active:** `{st.session_state['dataset_name']}`\n\n"
                f"{len(active_df):,} rows × {len(active_df.columns)} cols ({view_badge})"
            )
        else:
            st.caption("No dataset loaded yet. Upload a file or click **Try Sample Sales Data**.")


def require_dataset_or_prompt() -> Any:
    """Return active DataFrame or show a friendly onboarding prompt with instant Sample button."""
    df = get_active_dataframe()
    if df is not None:
        return df

    st.warning("No dataset is currently loaded. Upload a CSV/Excel file from the sidebar or try our sample dataset.")
    col1, col2 = st.columns([1, 1])
    with col1:
        if st.button("Try Sample Dataset Now", type="primary", width="stretch"):
            res = load_sample_dataset()
            if res.success:
                set_loaded_dataset(res, source_label="sample")
                st.rerun()
            else:
                st.error(res.error or "Unable to load sample dataset.")
    with col2:
        if st.button("Go to Getting Started", width="stretch"):
            st.switch_page("pages/1_Getting_Started.py")
    st.stop()
