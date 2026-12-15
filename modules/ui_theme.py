"""Premium SaaS Streamlit UI system matching modern BI design (navy sidebar, white cards, zero dark widget bugs)."""

from __future__ import annotations

import html
import pickle
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from backend import database as db
from modules.config import DEFAULT_GEMINI_MODEL, UPLOADS_DIR, get_default_model
from modules.file_handler import load_dataset_from_bytes

KPI_ICON_PATHS = {
    "blue": ("#EEF3FD", "#3765E8"),
    "green": ("#E9F7F2", "#21A67A"),
    "purple": ("#F3EFFC", "#7955D9"),
    "teal": ("#EAF8F7", "#35B6B1"),
}

SVG_ICONS = {
    "database": '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/><path d="M3 12c0 1.66 4 3 9 3s9-1.34 9-3"/>',
    "trending-up": '<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/>',
    "bar-chart-2": '<line x1="18" x2="18" y1="20" y2="10"/><line x1="12" x2="12" y1="20" y2="4"/><line x1="6" x2="6" y1="20" y2="14"/>',
    "award": '<circle cx="12" cy="8" r="6"/><path d="M15.477 12.89 17 22l-5-3-5 3 1.523-9.11"/>',
    "layers": '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
    "tag": '<path d="M12 2H2v10l9.29 9.29c.94.94 2.48.94 3.42 0l6.58-6.58c.94-.94.94-2.48 0-3.42L12 2Z"/><path d="M7 7h.01"/>',
    "columns": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M12 3v18"/>',
    "alert-circle": '<circle cx="12" cy="12" r="10"/><line x1="12" x2="12" y1="8" y2="12"/><line x1="12" x2="12.01" y1="16" y2="16"/>',
}


def init_session_state() -> None:
    """Initialize SQLite DB and Streamlit session state cleanly with zero preloaded fake data."""
    db.init_db()
    settings = db.get_settings()
    datasets = db.list_datasets()

    defaults: dict[str, Any] = {
        "theme_mode": settings.get("theme", "light"),
        "gemini_model": settings.get("gemini_model", get_default_model() or DEFAULT_GEMINI_MODEL),
        "redact_sensitive_ai": settings.get("redact_sensitive", "true").lower() == "true",
        "user_name": settings.get("user_name", "Data Analyst"),
        "user_email": settings.get("user_email", ""),
        "user_role": settings.get("user_role", "Analytics Workspace"),
        "session_api_key": "",
        "active_dataset_id": datasets[0]["id"] if datasets else None,
        "global_search": "",
        "ai_insights_cache": {},
        "pending_ai_question": None,
        "pending_chart_explain": None,
        "show_ai_drawer": True,
        "cleaning_confirm_pending": None,
        "pdf_preview_bytes": None,
        "pdf_preview_label": "",
        "pdf_preview_page": 0,
        "pdf_preview_zoom": 100,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def get_active_dataset_bundle() -> tuple[dict[str, Any] | None, pd.DataFrame | None]:
    """Load the active dataset record and active DataFrame from SQLite/pickle."""
    ds_id = st.session_state.get("active_dataset_id")
    if not ds_id:
        datasets = db.list_datasets()
        if not datasets:
            return None, None
        ds_id = datasets[0]["id"]
        st.session_state["active_dataset_id"] = ds_id

    rec = db.get_dataset_record(ds_id)
    if not rec:
        return None, None

    use_cleaned = bool(rec.get("use_cleaned") and rec.get("cleaned_path"))
    target_path = Path(rec["cleaned_path"] if use_cleaned else rec["raw_path"])
    if not target_path.exists():
        return rec, None
    with target_path.open("rb") as f:
        df = pickle.load(f)
    return rec, df


def get_raw_dataframe(rec: dict[str, Any]) -> pd.DataFrame | None:
    p = Path(rec["raw_path"])
    if not p.exists():
        return None
    with p.open("rb") as f:
        return pickle.load(f)


def process_and_store_uploads(uploaded_files: list[Any]) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse uploaded Streamlit UploadedFile objects and store in SQLite without preloaded fake data."""
    added: list[dict[str, Any]] = []
    errors: list[str] = []

    for up in uploaded_files:
        file_bytes = up.getvalue()
        file_name = up.name
        res = load_dataset_from_bytes(file_bytes=file_bytes, file_name=file_name)
        if not res.success or res.df is None:
            errors.append(f"{file_name}: {res.error or 'Unable to parse file.'}")
            continue

        ds_id = db.save_dataset_record(
            name=file_name,
            file_format=res.metadata.get("file_format", "FILE"),
            file_size_bytes=len(file_bytes),
            row_count=len(res.df),
            col_count=len(res.df.columns),
            is_document=bool(res.document_info.get("is_document")),
            raw_parquet_bytes=pickle.dumps(res.df),
            metadata=res.metadata,
            document_info=res.document_info,
            warnings=res.warnings,
        )

        # Save original bytes for multi-sheet Excel switching
        if Path(file_name).suffix.lower() in {".xlsx", ".xls"} and len(res.sheet_names) > 1:
            orig_path = UPLOADS_DIR / ds_id / f"original{Path(file_name).suffix.lower()}"
            orig_path.write_bytes(file_bytes)
            rec = db.get_dataset_record(ds_id)
            if rec:
                meta = rec["metadata"]
                meta["sheet_names"] = res.sheet_names
                import json
                with db._get_conn() as conn:
                    conn.execute(
                        "UPDATE datasets SET metadata_json = ? WHERE id = ?",
                        (json.dumps(meta, default=str), ds_id),
                    )

        added.append({"id": ds_id, "name": file_name, "rows": len(res.df), "cols": len(res.df.columns)})

    if added:
        st.session_state["active_dataset_id"] = added[-1]["id"]
    return added, errors


def apply_saas_theme() -> None:
    """Apply clean Light/Dark SaaS theme CSS with navy sidebar and crisp white cards (zero dark widget bugs)."""
    mode = st.session_state.get("theme_mode", "light")
    is_dark = mode == "dark"

    bg = "#0B1120" if is_dark else "#F6F8FC"
    surface = "#111827" if is_dark else "#FFFFFF"
    surface_alt = "#1E293B" if is_dark else "#F6F8FC"
    border = "#2A364B" if is_dark else "#E8EDF4"
    text = "#F1F5F9" if is_dark else "#17243A"
    muted = "#94A3B8" if is_dark else "#8290A5"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        :root {{
            --bg: {bg};
            --surface: {surface};
            --surface-alt: {surface_alt};
            --border: {border};
            --text: {text};
            --muted: {muted};
            --navy: #172B4D;
            --blue: #3765E8;
            --purple: #7955D9;
            --teal: #35B6B1;
            --green: #21A67A;
        }}

        html, body, [class*="css"], .stApp {{
            font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif !important;
            background-color: var(--bg) !important;
            color: var(--text) !important;
        }}

        /* Fixed Navy Sidebar matching Reference Screenshots 5 & 6 */
        section[data-testid="stSidebar"] {{
            background-color: #172B4D !important;
            border-right: 1px solid rgba(255, 255, 255, 0.08) !important;
        }}
        section[data-testid="stSidebar"] * {{
            color: #E2E8F0 !important;
        }}
        section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"] {{
            border-radius: 10px !important;
            margin: 2px 8px !important;
            padding: 8px 12px !important;
            transition: background 0.15s ease !important;
        }}
        section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"]:hover {{
            background-color: rgba(255, 255, 255, 0.09) !important;
            color: #FFFFFF !important;
        }}
        section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"][aria-current="page"] {{
            background-color: #3765E8 !important;
            color: #FFFFFF !important;
            box-shadow: 0 4px 12px rgba(55, 101, 232, 0.45) !important;
        }}
        section[data-testid="stSidebar"] a[data-testid="stSidebarNavLink"][aria-current="page"] * {{
            color: #FFFFFF !important;
            font-weight: 600 !important;
        }}

        /* Ensure Streamlit's fixed top toolbar never overlaps app controls */
        header[data-testid="stHeader"] {{
            background-color: {"rgba(11, 17, 32, 0.88)" if is_dark else "rgba(246, 248, 252, 0.88)"} !important;
            backdrop-filter: blur(8px) !important;
            height: 3.25rem !important;
            z-index: 999 !important;
        }}

        /* Main container spacing: clear stHeader at top and Manage app badge at bottom */
        .block-container {{
            padding-top: 4.25rem !important;
            padding-left: 1.75rem !important;
            padding-right: 1.75rem !important;
            padding-bottom: 3.5rem !important;
            max-width: 1440px !important;
        }}

        /* Prevent button text clipping on narrower viewports */
        div[data-testid="stButton"] > button,
        div[data-testid="stDownloadButton"] > button,
        div[data-testid="stPopover"] > div > button {{
            white-space: nowrap !important;
            overflow: hidden !important;
            text-overflow: ellipsis !important;
            min-height: 2.4rem !important;
        }}

        @media (max-width: 900px) {{
            .block-container {{
                padding-top: 4rem !important;
                padding-left: 1rem !important;
                padding-right: 1rem !important;
            }}
        }}

        /* Override Streamlit cards/containers */
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: var(--surface) !important;
            border: 1px solid var(--border) !important;
            border-radius: 16px !important;
            box-shadow: 0 2px 12px rgba(23, 36, 58, 0.04) !important;
        }}

        /* Buttons: NEVER dark/black unreadable buttons! */
        div[data-testid="stButton"] > button[kind="primary"],
        button[data-testid="stBaseButton-primary"] {{
            background-color: #3765E8 !important;
            color: #FFFFFF !important;
            border: none !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
        }}
        div[data-testid="stButton"] > button[kind="primary"]:hover,
        button[data-testid="stBaseButton-primary"]:hover {{
            background-color: #2954D1 !important;
            color: #FFFFFF !important;
        }}
        div[data-testid="stButton"] > button[kind="secondary"],
        button[data-testid="stBaseButton-secondary"],
        div[data-testid="stDownloadButton"] > button {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
        }}
        div[data-testid="stButton"] > button[kind="secondary"]:hover,
        button[data-testid="stBaseButton-secondary"]:hover,
        div[data-testid="stDownloadButton"] > button:hover {{
            background-color: #EEF3FD !important;
            border-color: #3765E8 !important;
            color: #3765E8 !important;
        }}

        /* Inputs, Textareas, Selectboxes: crisp light styling */
        div[data-baseweb="input"] > div,
        div[data-baseweb="textarea"] > div,
        div[data-baseweb="select"] > div {{
            background-color: var(--surface-alt) !important;
            border: 1px solid var(--border) !important;
            border-radius: 10px !important;
            color: var(--text) !important;
        }}
        input, textarea {{
            color: var(--text) !important;
        }}

        /* File uploader clean white card */
        section[data-testid="stFileUploaderDropzone"] {{
            background-color: var(--surface-alt) !important;
            border: 2px dashed #CBD5E1 !important;
            border-radius: 14px !important;
            color: var(--text) !important;
        }}
        section[data-testid="stFileUploaderDropzone"] * {{
            color: var(--text) !important;
        }}

        /* Tabs clean pill look */
        button[data-baseweb="tab"] {{
            border-radius: 10px !important;
            font-weight: 600 !important;
            font-size: 0.85rem !important;
        }}

        /* Alert boxes readable pastel */
        div[data-testid="stAlert"] {{
            border-radius: 12px !important;
            border: 1px solid var(--border) !important;
        }}

        /* Custom SaaS Topbar & Cards */
        .saas-topbar {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 0.9rem 1.25rem;
            margin-bottom: 1.15rem;
            box-shadow: 0 2px 10px rgba(23, 36, 58, 0.04);
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 1rem;
        }}
        .kpi-card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 1rem 1.15rem;
            box-shadow: 0 2px 12px rgba(23, 36, 58, 0.04);
            height: 100%;
        }}
        .kpi-header {{
            display: flex;
            align-items: flex-start;
            justify-content: space-between;
            gap: 0.75rem;
        }}
        .kpi-label {{
            font-size: 0.78rem;
            font-weight: 600;
            color: var(--muted);
            margin-bottom: 0.2rem;
        }}
        .kpi-val {{
            font-size: 1.55rem;
            font-weight: 700;
            color: var(--text);
            line-height: 1.2;
        }}
        .kpi-icon {{
            width: 38px;
            height: 38px;
            border-radius: 11px;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }}
        .kpi-footer {{
            margin-top: 0.7rem;
            display: flex;
            align-items: flex-end;
            justify-content: space-between;
            gap: 0.5rem;
        }}
        .kpi-sub {{
            font-size: 0.75rem;
            color: var(--muted);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .chip {{
            display: inline-block;
            padding: 0.2rem 0.55rem;
            border-radius: 8px;
            font-size: 0.72rem;
            font-weight: 600;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_branding() -> None:
    """Render sidebar branding header and bottom user profile inside navy sidebar."""
    with st.sidebar:
        st.markdown(
            """
            <div style="display:flex; align-items:center; gap:10px; padding:6px 8px 12px 8px; border-bottom:1px solid rgba(255,255,255,0.1); margin-bottom:8px;">
                <div style="width:36px; height:36px; border-radius:10px; background:linear-gradient(135deg,#3765E8,#7955D9); display:flex; align-items:center; justify-content:center; flex-shrink:0;">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 6-6"/>
                    </svg>
                </div>
                <div>
                    <div style="font-size:0.95rem; font-weight:700; color:#FFFFFF; line-height:1.2;">AI Data Analyst</div>
                    <div style="font-size:0.72rem; color:#94A3B8;">Analytics Studio</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_sidebar_footer() -> None:
    """Render user profile pill at bottom of navy sidebar."""
    user_name = st.session_state.get("user_name", "Data Analyst")
    user_role = st.session_state.get("user_role", "Analytics Workspace")
    initials = html.escape((user_name or "DA")[:2].upper())
    with st.sidebar:
        st.markdown(
            f"""
            <div style="margin-top:16px; padding:10px; border-radius:12px; background:rgba(255,255,255,0.06); display:flex; align-items:center; gap:10px;">
                <div style="width:32px; height:32px; border-radius:999px; background:linear-gradient(135deg,#35B6B1,#3765E8); display:flex; align-items:center; justify-content:center; font-size:0.75rem; font-weight:700; color:white;">
                    {initials}
                </div>
                <div style="min-width:0;">
                    <div style="font-size:0.8rem; font-weight:600; color:#FFFFFF; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{html.escape(user_name)}</div>
                    <div style="font-size:0.7rem; color:#94A3B8; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{html.escape(user_role)}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_top_bar(page_title: str, subtitle: str = "") -> tuple[dict[str, Any] | None, pd.DataFrame | None]:
    """Render consistent SaaS top navigation bar with full clearance below Streamlit's header."""
    datasets = db.list_datasets()
    rec, df = get_active_dataset_bundle()

    with st.container(border=True):
        bar_col1, bar_col2, bar_col3, bar_col4 = st.columns(
            [2.3, 1.9, 1.05, 1.25],
            gap="small",
            vertical_alignment="center",
        )
        with bar_col1:
            st.markdown(
                f"""
                <div style="padding:2px 0; min-width:0;">
                    <h2 style="margin:0; font-size:1.3rem; font-weight:700; line-height:1.25;">{html.escape(page_title)}</h2>
                    <p style="margin:3px 0 0 0; font-size:0.8rem; color:var(--muted); line-height:1.35;">{html.escape(subtitle or 'Upload Your Data. Ask Anything. Discover Insights.')}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with bar_col2:
            if datasets:
                ds_ids = [d["id"] for d in datasets]
                ds_labels = {d["id"]: f"{d['name']} ({d['row_count']:,} rows)" for d in datasets}
                current_id = st.session_state.get("active_dataset_id")
                idx = ds_ids.index(current_id) if current_id in ds_ids else 0
                chosen = st.selectbox(
                    "Active Dataset",
                    options=ds_ids,
                    index=idx,
                    format_func=lambda i: ds_labels.get(i, i),
                    label_visibility="collapsed",
                    key="topbar_dataset_selector",
                )
                if chosen != current_id:
                    st.session_state["active_dataset_id"] = chosen
                    st.rerun()
            else:
                st.caption("No dataset uploaded yet")

        with bar_col3:
            warnings = rec.get("warnings", []) if rec else []
            with st.popover(f"Alerts ({len(warnings)})", width="stretch"):
                if warnings:
                    for w in warnings:
                        st.info(w)
                else:
                    st.caption("No alerts for the active dataset.")

        with bar_col4:
            if st.button("+ New Analysis", type="primary", width="stretch", key="topbar_new_analysis"):
                st.switch_page("pages/2_Data_Management.py")

    return rec, df


def render_kpi_cards(kpis: list[dict[str, Any]]) -> None:
    """Render 4-6 dynamic KPI cards with SVG icons and real mini SVG sparklines."""
    if not kpis:
        return
    cols = st.columns(min(4, len(kpis)))
    for col, item in zip(cols, kpis[:4]):
        bg_icon, fg_icon = KPI_ICON_PATHS.get(item.get("color", "blue"), KPI_ICON_PATHS["blue"])
        svg_body = SVG_ICONS.get(item.get("icon", "database"), SVG_ICONS["database"])
        spark_svg = _sparkline_svg(item.get("sparkline", []), fg_icon)
        with col:
            st.markdown(
                f"""
                <div class="kpi-card">
                    <div class="kpi-header">
                        <div style="min-width:0;">
                            <div class="kpi-label">{html.escape(str(item['label']))}</div>
                            <div class="kpi-val">{html.escape(str(item['value']))}</div>
                        </div>
                        <div class="kpi-icon" style="background:{bg_icon};">
                            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="{fg_icon}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">
                                {svg_body}
                            </svg>
                        </div>
                    </div>
                    <div class="kpi-footer">
                        <div class="kpi-sub">{html.escape(str(item.get('subtitle', '')))}</div>
                        {spark_svg}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def _sparkline_svg(values: list[float], color: str) -> str:
    if not values or len(values) < 2:
        return ""
    w, h = 76, 24
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0
    pts = [
        f"{(i / (len(values) - 1)) * w:.1f},{h - 3 - ((v - lo) / span) * (h - 6):.1f}"
        for i, v in enumerate(values)
    ]
    line = "M " + " L ".join(pts)
    area = f"{line} L {w},{h} L 0,{h} Z"
    return (
        f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" style="flex-shrink:0;">'
        f'<path d="{area}" fill="{color}" fill-opacity="0.14"/>'
        f'<path d="{line}" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        f"</svg>"
    )


def require_uploaded_dataset() -> tuple[dict[str, Any], pd.DataFrame]:
    """Ensure a dataset is active, or show a clean upload prompt (never auto-loading fake data)."""
    rec, df = get_active_dataset_bundle()
    if rec is not None and df is not None:
        return rec, df

    with st.container(border=True):
        st.info("No dataset or document is loaded yet. Upload your own file below or in **Data Management**.")
        uploaded = st.file_uploader(
            "Upload CSV, Excel, JSON, TSV, Parquet, XML, PDF, DOCX, or TXT",
            type=["csv", "xlsx", "xls", "json", "tsv", "parquet", "xml", "pdf", "docx", "txt"],
            accept_multiple_files=True,
            key="inline_require_uploader",
        )
        if uploaded:
            added, errs = process_and_store_uploads(uploaded)
            for err in errs:
                st.error(err)
            if added:
                st.success(f"Loaded {added[-1]['name']} cleanly.")
                st.rerun()
    st.stop()
