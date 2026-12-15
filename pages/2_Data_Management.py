"""Page 2: Universal File Upload & Data Management — Multi-file upload, explorer, confirmation-guarded cleaning, exports."""

from __future__ import annotations

import json
import pickle
from pathlib import Path

import streamlit as st

from backend import database as db
from modules.config import UPLOADS_DIR
from modules.data_cleaner import (
    apply_cleaning_operations,
    export_dataframe_csv,
    export_dataframe_excel,
    export_dataframe_json,
    get_cleaning_recommendations,
)
from modules.file_handler import load_dataset_from_bytes
from modules.ui_theme import (
    get_active_dataset_bundle,
    get_raw_dataframe,
    process_and_store_uploads,
    render_top_bar,
)

rec, df = render_top_bar("Data Management", "Upload datasets or documents, search/sort/filter records, clean safely, and export.")

# 1. Universal Multi-File Upload
with st.container(border=True):
    st.subheader("Upload Files")
    st.caption("Structured: CSV, XLSX, XLS, JSON, TSV, Parquet, XML  |  Documents: PDF (text + tables + scanned OCR), DOCX, TXT  (Up to 50 MB each)")
    uploaded = st.file_uploader(
        "Drag and drop or browse files",
        type=["csv", "xlsx", "xls", "json", "tsv", "parquet", "xml", "pdf", "docx", "txt"],
        accept_multiple_files=True,
        key="dm_uploader",
    )
    if uploaded:
        with st.spinner("Validating and parsing files..."):
            added, errs = process_and_store_uploads(uploaded)
        for err in errs:
            st.error(err)
        if added:
            st.success(f"Uploaded {len(added)} file(s) successfully: {', '.join(a['name'] for a in added)}")
            st.rerun()

datasets = db.list_datasets()
if datasets:
    with st.container(border=True):
        st.subheader(f"Uploaded Files ({len(datasets)})")
        for ds in datasets:
            c1, c2, c3, c4, c5 = st.columns([2.5, 1, 1.3, 1, 0.8])
            c1.markdown(f"**{ds['name']}**")
            c2.caption(f"{ds['file_format']} · {ds['file_size_bytes']/1024:.1f} KB")
            c3.caption(f"{ds['row_count']:,} × {ds['col_count']}")
            is_active = rec and ds["id"] == rec["id"]
            if c4.button("Active" if is_active else "Select", key=f"sel_{ds['id']}", type="primary" if is_active else "secondary", width="stretch"):
                st.session_state["active_dataset_id"] = ds["id"]
                st.rerun()
            if c5.button("Delete", key=f"del_{ds['id']}", width="stretch"):
                db.delete_dataset_record(ds["id"])
                if st.session_state.get("active_dataset_id") == ds["id"]:
                    st.session_state["active_dataset_id"] = None
                st.rerun()

if rec is None or df is None:
    st.stop()

# Excel Multi-Sheet Switcher
sheets = rec.get("metadata", {}).get("sheet_names", [])
if len(sheets) > 1:
    ext = Path(rec["name"]).suffix.lower()
    orig_path = UPLOADS_DIR / rec["id"] / f"original{ext}"
    if orig_path.exists():
        current_sheet = rec.get("metadata", {}).get("selected_sheet", sheets[0])
        chosen_sheet = st.selectbox("Excel Worksheet", options=sheets, index=sheets.index(current_sheet) if current_sheet in sheets else 0)
        if chosen_sheet != current_sheet:
            res = load_dataset_from_bytes(orig_path.read_bytes(), rec["name"], sheet_name=chosen_sheet)
            if res.success and res.df is not None:
                Path(rec["raw_path"]).write_bytes(pickle.dumps(res.df))
                meta = res.metadata
                meta["sheet_names"] = res.sheet_names
                with db._get_conn() as conn:
                    conn.execute(
                        "UPDATE datasets SET row_count = ?, col_count = ?, use_cleaned = 0, metadata_json = ?, warnings_json = ?, updated_at = ? WHERE id = ?",
                        (len(res.df), len(res.df.columns), json.dumps(meta, default=str), json.dumps(res.warnings), db._utc_now(), rec["id"]),
                    )
                st.rerun()

# 2. Explorer: Search, Column Filter, Sort, Pagination & Export
with st.container(border=True):
    st.subheader("Data Explorer & Exports")
    f1, f2, f3, f4 = st.columns([2, 1.5, 1, 1])
    search_term = f1.text_input("Search records", placeholder="Type keyword to filter rows...", key="dm_search")
    sort_col = f2.selectbox("Sort by column", options=["(Original Order)"] + list(df.columns))
    sort_dir = f3.selectbox("Order", options=["Ascending", "Descending"])
    page_size = f4.selectbox("Rows / page", options=[15, 25, 50, 100], index=1)

    selected_cols = st.multiselect("Visible columns", options=list(df.columns), default=list(df.columns))
    view_df = df[selected_cols] if selected_cols else df

    if search_term.strip():
        q = search_term.strip().lower()
        mask = view_df.astype(str).apply(lambda col: col.str.lower().str.contains(q, regex=False)).any(axis=1)
        view_df = view_df.loc[mask]

    if sort_col != "(Original Order)" and sort_col in view_df.columns:
        view_df = view_df.sort_values(by=sort_col, ascending=(sort_dir == "Ascending"), na_position="last")

    total_rows = len(view_df)
    total_pages = max(1, (total_rows + page_size - 1) // page_size)
    page_num = st.number_input("Page", min_value=1, max_value=total_pages, value=1, step=1)
    start = (page_num - 1) * page_size
    st.caption(f"Showing {min(total_rows, start+1)}–{min(total_rows, start+page_size)} of {total_rows:,} matching records")
    st.dataframe(view_df.iloc[start : start + page_size], width="stretch")

    base_name = Path(rec["name"]).stem
    raw_df = get_raw_dataframe(rec)
    e1, e2, e3, e4 = st.columns(4)
    if raw_df is not None:
        e1.download_button("Original CSV", data=export_dataframe_csv(raw_df), file_name=f"{base_name}_original.csv", mime="text/csv", width="stretch")
    e2.download_button("Filtered / Working CSV", data=export_dataframe_csv(view_df), file_name=f"{base_name}_filtered.csv", mime="text/csv", width="stretch")
    e3.download_button("Excel (.xlsx)", data=export_dataframe_excel(view_df, sheet_name=base_name), file_name=f"{base_name}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    e4.download_button("JSON", data=export_dataframe_json(view_df), file_name=f"{base_name}.json", mime="application/json", width="stretch")

# 3. Schema + Confirmation-Guarded Data Cleaning
col_schema, col_clean = st.columns(2)
with col_schema:
    with st.container(border=True):
        st.subheader("Data Types & Schema")
        schema = rec.get("metadata", {}).get("schema", [])
        if schema:
            st.dataframe(schema, width="stretch")

with col_clean:
    with st.container(border=True):
        st.subheader("Safe Data Cleaning (Separate Copy)")
        if raw_df is not None:
            for r in get_cleaning_recommendations(raw_df):
                st.info(f"**{r['issue']}:** {r['detail']}")

            if rec.get("cleaned_path"):
                mode = st.radio(
                    "Active Dataset Mode:",
                    options=["Original Data", "Cleaned Working Copy"],
                    index=1 if rec.get("use_cleaned") else 0,
                    horizontal=True,
                )
                want_cleaned = mode == "Cleaned Working Copy"
                if want_cleaned != bool(rec.get("use_cleaned")):
                    db.set_dataset_cleaned_mode(rec["id"], want_cleaned)
                    st.rerun()

            with st.form("dm_clean_form"):
                rm_dup = st.checkbox("Remove duplicate rows", value=True)
                trim_ws = st.checkbox("Trim whitespace", value=True)
                drop_empty = st.checkbox("Drop completely empty columns", value=True)
                parse_dt = st.checkbox("Parse date strings into datetime", value=False)
                strat = st.selectbox(
                    "Missing value strategy",
                    options=["none", "fill_median_mode", "fill_mean_mode", "fill_zero_unknown", "drop_rows", "fill_custom"],
                )
                custom_val = st.text_input("Custom fill value", value="Unknown")
                if st.form_submit_button("Review & Apply Cleaning", type="primary"):
                    st.session_state["cleaning_confirm_pending"] = {
                        "remove_duplicates": rm_dup,
                        "trim_whitespace": trim_ws,
                        "drop_empty_columns": drop_empty,
                        "parse_dates": parse_dt,
                        "missing_strategy": strat,
                        "custom_fill_value": custom_val,
                    }

            pending = st.session_state.get("cleaning_confirm_pending")
            if pending:
                st.warning("Confirm creating a cleaned working copy? Your original uploaded file remains untouched.")
                c_yes, c_no = st.columns(2)
                if c_yes.button("Confirm & Apply", type="primary", width="stretch"):
                    cleaned, audit = apply_cleaning_operations(raw_df, **pending)
                    db.update_cleaned_dataset(rec["id"], pickle.dumps(cleaned), use_cleaned=True)
                    st.session_state["cleaning_confirm_pending"] = None
                    st.success(" ".join(audit))
                    st.rerun()
                if c_no.button("Cancel", width="stretch"):
                    st.session_state["cleaning_confirm_pending"] = None
                    st.rerun()

