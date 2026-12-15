"""Page 3: Advanced Data Analysis — Descriptive stats, Univariate, Bivariate, Multivariate PCA/KMeans, Outliers & Quality."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from modules.data_analyzer import (
    compute_bivariate_analysis,
    compute_categorical_summary,
    compute_correlation_matrix,
    compute_data_quality_audit,
    compute_distribution_analysis,
    compute_duplicate_analysis,
    compute_missing_analysis,
    compute_multivariate_analysis,
    compute_numeric_summary,
    compute_univariate_analysis,
    detect_outliers_iqr,
)
from modules.security import detect_sensitive_columns
from modules.ui_theme import render_top_bar, require_uploaded_dataset

render_top_bar("Data Analysis", "Statistical profiling, univariate/bivariate/multivariate modeling, correlations, and data quality.")
rec, df = require_uploaded_dataset()

t_desc, t_uni, t_bi, t_multi, t_qual = st.tabs(
    [
        "Descriptive & Correlations",
        "Univariate Analysis",
        "Bivariate Comparison",
        "Multivariate (PCA & Clustering)",
        "Outliers & Quality Audit",
    ]
)

with t_desc:
    with st.container(border=True):
        st.subheader("Numeric Descriptive Statistics")
        num_df = compute_numeric_summary(df)
        if num_df.empty:
            st.info("No numeric columns detected in this dataset.")
        else:
            st.dataframe(num_df, width="stretch")

    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.subheader("Categorical & Date Frequencies")
            cat_df = compute_categorical_summary(df)
            if cat_df.empty:
                st.info("No categorical/date columns found.")
            else:
                st.dataframe(cat_df, width="stretch")

            st.subheader("Distribution Shape")
            dist_df = compute_distribution_analysis(df)
            if not dist_df.empty:
                st.dataframe(dist_df, width="stretch")

    with c2:
        with st.container(border=True):
            st.subheader("Correlation Matrix")
            method = st.radio("Method", ["pearson", "spearman"], horizontal=True)
            corr, pairs = compute_correlation_matrix(df, method=method)
            if corr.empty:
                st.info("Correlation analysis requires at least 2 varying numeric columns.")
            else:
                st.dataframe(corr, width="stretch")
                if pairs:
                    st.markdown("**Notable Pairwise Correlations (|r| >= 0.4):**")
                    for p in pairs[:6]:
                        st.write(f"- **{p['column_a']}** vs **{p['column_b']}**: `r = {p['correlation']}` ({p['strength']} {p['direction']})")

with t_uni:
    with st.container(border=True):
        chosen_col = st.selectbox("Select variable for Univariate Analysis", options=list(df.columns))
        uni = compute_univariate_analysis(df, chosen_col)
        stats = uni.get("stats", {})
        if stats:
            s_cols = st.columns(min(5, len(stats)))
            for idx, (k, v) in enumerate(stats.items()):
                s_cols[idx % len(s_cols)].metric(k, str(v))
        items = uni.get("bins") or uni.get("frequencies") or []
        if items:
            chart_df = pd.DataFrame(items)
            x_key = "bin" if "bin" in chart_df.columns else "value"
            fig = px.bar(chart_df, x=x_key, y="count", color_discrete_sequence=["#3765E8"], title=f"Distribution of {chosen_col}")
            fig.update_layout(template="plotly_white", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, width="stretch")

with t_bi:
    with st.container(border=True):
        b1, b2 = st.columns(2)
        col_x = b1.selectbox("X Variable", options=list(df.columns), index=0)
        col_y = b2.selectbox("Y Variable", options=list(df.columns), index=min(1, len(df.columns) - 1))
        bi = compute_bivariate_analysis(df, col_x, col_y)
        summary = bi.get("summary", {})
        if summary:
            cols = st.columns(len(summary))
            for c, (k, v) in zip(cols, summary.items()):
                c.metric(k, str(v))
        if bi.get("rows"):
            st.dataframe(pd.DataFrame(bi["rows"]), width="stretch")

with t_multi:
    with st.container(border=True):
        st.subheader("Multivariate PCA & K-Means Segmentation (Scikit-learn)")
        multi = compute_multivariate_analysis(df)
        if not multi.get("available"):
            st.info(multi.get("reason", "Multivariate modeling unavailable."))
        else:
            st.write(
                f"Analyzed **{multi['rows_analyzed']:,}** complete rows across `{', '.join(multi['features_used'])}`. "
                f"PCA variance explained: **{' | '.join(f'PC{i+1}: {v}%' for i, v in enumerate(multi['pca_variance_pct']))}**."
            )
            st.dataframe(pd.DataFrame(multi["cluster_profiles"]), width="stretch")

with t_qual:
    quality = compute_data_quality_audit(df)
    q1, q2, q3, q4 = st.columns(4)
    q1.metric("Completeness", f"{quality['completeness_pct']}%")
    q2.metric("Missing Cells", f"{quality['missing_cells']:,}")
    q3.metric("Duplicate Rows", f"{quality['duplicate_rows']:,}")
    q4.metric("Type Mismatches", f"{len(quality['type_mismatches'])}")

    with st.container(border=True):
        st.subheader("Outlier Detection (1.5 × IQR & Z-Score > 3σ)")
        out_df = detect_outliers_iqr(df)
        if out_df.empty:
            st.success("No outliers detected.")
        else:
            st.dataframe(out_df, width="stretch")

    c_m, c_d = st.columns(2)
    with c_m:
        with st.container(border=True):
            st.subheader("Missing Value Breakdown")
            st.dataframe(compute_missing_analysis(df), width="stretch")
    with c_d:
        with st.container(border=True):
            st.subheader("Duplicate Rows & Type Alerts")
            dup = compute_duplicate_analysis(df)
            if dup["duplicate_count"] > 0:
                st.dataframe(dup["sample_duplicates"], width="stretch")
            else:
                st.success("Zero exact duplicate rows.")
            if quality["type_mismatches"]:
                st.warning(f"Numeric values stored as text in: {', '.join(quality['type_mismatches'])}")
            if quality["whitespace_issues"]:
                st.info(f"Extra leading/trailing whitespace in: {', '.join(quality['whitespace_issues'])}")
            sens = detect_sensitive_columns(df)
            if sens:
                st.warning("Sensitive/PII columns detected: " + ", ".join(s["column"] for s in sens))

