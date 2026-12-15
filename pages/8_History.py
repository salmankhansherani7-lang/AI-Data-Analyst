"""Page 8: Session History — Persistent SQLite history of datasets, saved charts, and generated PDF reports."""

from __future__ import annotations

import streamlit as st

from backend import database as db
from modules.ui_theme import render_top_bar

render_top_bar("Session History", "Search and reopen previous dataset uploads, saved visualizations, and report exports.")

query = st.text_input("Search history", placeholder="Filter by dataset, chart title, or report name...").strip().lower()

datasets = db.list_datasets()
visualizations = db.list_visualizations()
reports = db.list_reports()

with st.container(border=True):
    st.subheader(f"Dataset Sessions ({len(datasets)})")
    filtered_ds = [d for d in datasets if not query or query in d["name"].lower()]
    if not filtered_ds:
        st.caption("No dataset sessions recorded yet.")
    else:
        for d in filtered_ds:
            c1, c2, c3 = st.columns([2.8, 1.5, 1])
            c1.markdown(f"**{d['name']}** (`{d['file_format']}`)")
            c2.caption(f"{d['row_count']:,} × {d['col_count']} · {d['updated_at']}")
            if c3.button("Reopen", key=f"hist_open_{d['id']}", type="primary", width="stretch"):
                st.session_state["active_dataset_id"] = d["id"]
                st.switch_page("pages/1_Overview.py")

c_left, c_right = st.columns(2)
with c_left:
    with st.container(border=True):
        st.subheader(f"Saved Visualizations ({len(visualizations)})")
        filtered_viz = [v for v in visualizations if not query or query in v["title"].lower()]
        if not filtered_viz:
            st.caption("Save charts in Visualization Studio to access them here.")
        else:
            for v in filtered_viz:
                v1, v2 = st.columns([3, 1])
                v1.markdown(f"**{v['title']}** (`{v['chart_type']}`)")
                v1.caption(v["created_at"])
                if v2.button("Open", key=f"hist_viz_{v['id']}", width="stretch"):
                    st.session_state["active_dataset_id"] = v["dataset_id"]
                    st.session_state["viz_chart_type"] = v["chart_type"]
                    st.switch_page("pages/4_Visualizations.py")

with c_right:
    with st.container(border=True):
        st.subheader(f"Generated Reports ({len(reports)})")
        filtered_rep = [r for r in reports if not query or query in r["title"].lower()]
        if not filtered_rep:
            st.caption("Generated PDF report records will appear here.")
        else:
            for r in filtered_rep:
                r1, r2 = st.columns([3, 1])
                r1.markdown(f"**{r['title']}**")
                r1.caption(f"{r['file_name']} · {r['created_at']}")
                if r2.button("View", key=f"hist_rep_{r['id']}", width="stretch"):
                    st.session_state["active_dataset_id"] = r["dataset_id"]
                    st.switch_page("pages/7_Reports_Exports.py")

