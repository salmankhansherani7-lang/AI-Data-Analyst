"""Page 2: Data Analysis — File metadata, descriptive stats, correlations, outliers, and cleaning."""

from __future__ import annotations

import streamlit as st

from modules.data_analyzer import (
    compute_categorical_summary,
    compute_correlation_matrix,
    compute_distribution_analysis,
    compute_duplicate_analysis,
    compute_missing_analysis,
    compute_numeric_summary,
    compute_overview_metrics,
    detect_outliers_iqr,
)
from modules.data_cleaner import (
    apply_cleaning_operations,
    export_dataframe_csv,
    get_cleaning_recommendations,
)
from modules.ui_theme import (
    render_kpi_row,
    render_page_header,
    require_dataset_or_prompt,
)

render_page_header(
    title="Data Analysis & Profiling",
    description="Inspect dataset structure, descriptive statistics, missing values, duplicates, correlations, outliers, and safe non-destructive cleaning.",
    badge="Phase 4 & 5 • Deterministic Pandas Engine",
)

df = require_dataset_or_prompt()
st.session_state["checklist"]["explored_data"] = True

# Display load warnings if any
for warn in st.session_state.get("dataset_warnings", []):
    st.warning(warn)

# Original vs Cleaned view toggle
if st.session_state.get("cleaning_log"):
    view_choice = st.radio(
        "Dataset View Mode (Original dataset is never silently altered):",
        options=["Original Dataset", "Cleaned Working Copy"],
        index=1 if st.session_state.get("use_cleaned_df") else 0,
        horizontal=True,
    )
    should_use_cleaned = view_choice == "Cleaned Working Copy"
    if should_use_cleaned != st.session_state.get("use_cleaned_df"):
        st.session_state["use_cleaned_df"] = should_use_cleaned
        st.rerun()

df = require_dataset_or_prompt()
overview = compute_overview_metrics(df)

render_kpi_row(
    [
        ("Total Rows", f"{overview['total_rows']:,}", st.session_state.get("dataset_name", "")),
        ("Total Columns", f"{overview['total_columns']:,}", f"{overview['numeric_count']} numeric / {overview['categorical_count']} cat"),
        ("Missing Values", f"{overview['total_missing']:,}", f"{overview['missing_pct']}% of all cells"),
        ("Duplicate Rows", f"{overview['duplicate_rows']:,}", "Exact row matches"),
    ]
)

st.markdown("")

tab_preview, tab_numeric, tab_cat, tab_quality, tab_corr, tab_clean = st.tabs(
    [
        "Preview & Schema",
        "Numeric Statistics",
        "Categorical & Distributions",
        "Missing & Duplicates",
        "Correlations & Outliers",
        "Data Cleaning (Safe Copy)",
    ]
)

with tab_preview:
    st.subheader("Dataset Preview")
    col_a, col_b = st.columns([2, 1])
    with col_a:
        selected_cols = st.multiselect(
            "Filter displayed columns",
            options=list(df.columns),
            default=list(df.columns),
        )
    with col_b:
        row_limit = st.slider("Preview rows", min_value=5, max_value=min(500, max(len(df), 5)), value=min(50, len(df)))

    display_df = df[selected_cols] if selected_cols else df
    st.dataframe(display_df.head(row_limit), width="stretch")

    st.subheader("Column Schema & Metadata")
    schema = st.session_state.get("dataset_metadata", {}).get("schema", [])
    if schema:
        st.dataframe(schema, width="stretch")

with tab_numeric:
    st.subheader("Numeric Descriptive Statistics")
    num_summary = compute_numeric_summary(df)
    if num_summary.empty:
        st.info("This dataset contains no numeric columns.")
    else:
        st.dataframe(num_summary, width="stretch")

with tab_cat:
    st.subheader("Categorical, Date & Boolean Summary")
    cat_summary = compute_categorical_summary(df)
    if cat_summary.empty:
        st.info("No categorical, boolean, or datetime columns found.")
    else:
        st.dataframe(cat_summary, width="stretch")

    st.subheader("Distribution Shape Analysis")
    dist_df = compute_distribution_analysis(df)
    if dist_df.empty:
        st.info("Need numeric columns with at least 3 non-null values to analyze distribution shape.")
    else:
        st.dataframe(dist_df, width="stretch")

with tab_quality:
    col_m, col_d = st.columns(2)
    with col_m:
        st.subheader("Missing Value Analysis")
        missing_df = compute_missing_analysis(df)
        st.dataframe(missing_df, width="stretch")
    with col_d:
        st.subheader("Duplicate Row Analysis")
        dup_info = compute_duplicate_analysis(df)
        st.metric("Exact Duplicate Rows", f"{dup_info['duplicate_count']:,}", f"{dup_info['duplicate_pct']}% of dataset")
        if dup_info["duplicate_count"] > 0:
            st.caption("Sample duplicate records:")
            st.dataframe(dup_info["sample_duplicates"], width="stretch")
        else:
            st.success("No duplicate rows found in this dataset.")

with tab_corr:
    st.subheader("Correlation Analysis")
    corr_method = st.radio("Correlation Method", ["pearson", "spearman"], horizontal=True)
    corr_matrix, strong_pairs = compute_correlation_matrix(df, method=corr_method)
    if corr_matrix.empty:
        st.info("Correlation analysis requires at least 2 varying numeric columns.")
    else:
        st.dataframe(corr_matrix, width="stretch")
        if strong_pairs:
            st.markdown("**Notable Correlations (|r| >= 0.4):**")
            for pair in strong_pairs:
                st.write(
                    f"- **{pair['column_a']}** vs **{pair['column_b']}**: "
                    f"`r = {pair['correlation']}` ({pair['strength']} {pair['direction']})"
                )
        else:
            st.caption("No moderate or strong pairwise correlations (|r| >= 0.4) detected.")

    st.subheader("Outlier Detection (1.5 × IQR Rule)")
    outlier_df = detect_outliers_iqr(df)
    if outlier_df.empty:
        st.info("No numeric columns with sufficient variation for IQR outlier analysis.")
    else:
        st.dataframe(outlier_df, width="stretch")

with tab_clean:
    st.subheader("Non-Destructive Data Cleaning")
    st.caption("Creates a separate cleaned working copy so your original uploaded dataset stays untouched.")

    raw_df = st.session_state["raw_df"]
    recs = get_cleaning_recommendations(raw_df)
    if recs:
        for r in recs:
            st.info(f"**{r['issue']}:** {r['detail']} — *{r['action']}*")
    else:
        st.success("Your original dataset already looks very clean!")

    with st.form("cleaning_form"):
        c1, c2 = st.columns(2)
        with c1:
            remove_dups = st.checkbox("Remove duplicate rows", value=True)
            trim_ws = st.checkbox("Trim extra whitespace in text columns", value=True)
            drop_empty = st.checkbox("Drop completely empty columns", value=True)
            parse_dt = st.checkbox("Standardize date strings into datetime", value=False)
        with c2:
            strategy = st.selectbox(
                "Missing value strategy",
                options=["none", "fill_median_mode", "fill_mean_mode", "fill_zero_unknown", "drop_rows", "fill_custom"],
                format_func=lambda x: {
                    "none": "Keep missing values unchanged",
                    "fill_median_mode": "Fill numeric with Median & text with Mode",
                    "fill_mean_mode": "Fill numeric with Mean & text with Mode",
                    "fill_zero_unknown": "Fill numeric with 0 & text with 'Unknown'",
                    "drop_rows": "Drop rows containing missing values",
                    "fill_custom": "Fill with custom value",
                }[x],
            )
            custom_val = st.text_input("Custom fill value (if selected)", value="Unknown")

        submitted = st.form_submit_button("Apply to Cleaned Working Copy", type="primary")
        if submitted:
            cleaned, log = apply_cleaning_operations(
                raw_df,
                remove_duplicates=remove_dups,
                missing_strategy=strategy,
                custom_fill_value=custom_val,
                trim_whitespace=trim_ws,
                drop_empty_columns=drop_empty,
                parse_dates=parse_dt,
            )
            st.session_state["working_df"] = cleaned
            st.session_state["cleaning_log"] = log
            st.session_state["use_cleaned_df"] = True
            st.rerun()

    if st.session_state.get("cleaning_log"):
        st.markdown("**Cleaning Audit Log:**")
        for entry in st.session_state["cleaning_log"]:
            st.write(f"- {entry}")

    dl_col1, dl_col2 = st.columns(2)
    with dl_col1:
        active_export_df = (
            st.session_state["working_df"]
            if st.session_state.get("use_cleaned_df")
            else st.session_state["raw_df"]
        )
        if active_export_df is not None:
            st.download_button(
                "Download Working Dataset (CSV)",
                data=export_dataframe_csv(active_export_df),
                file_name=f"cleaned_{st.session_state.get('dataset_name', 'dataset').rsplit('.', 1)[0]}.csv",
                mime="text/csv",
                width="stretch",
            )
    with dl_col2:
        if st.session_state.get("use_cleaned_df"):
            if st.button("Revert to Original Dataset", width="stretch"):
                st.session_state["use_cleaned_df"] = False
                st.rerun()
