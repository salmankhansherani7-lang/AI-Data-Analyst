"""Deterministic statistical analysis, multivariate profiling, data quality audit, and safe query engine."""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

from modules.file_handler import classify_column_types


def compute_overview_metrics(df: pd.DataFrame) -> dict[str, Any]:
    """Compute top-level dataset KPIs."""
    col_types = classify_column_types(df)
    total_rows = int(len(df))
    total_cols = int(len(df.columns))
    total_missing = int(df.isna().sum().sum())
    total_cells = max(total_rows * total_cols, 1)
    duplicate_rows = int(df.duplicated().sum())

    return {
        "total_rows": total_rows,
        "total_columns": total_cols,
        "total_missing": total_missing,
        "missing_pct": round((total_missing / total_cells) * 100, 2),
        "duplicate_rows": duplicate_rows,
        "numeric_count": len(col_types["numeric"]),
        "categorical_count": len(col_types["categorical"]),
        "datetime_count": len(col_types["datetime"]),
        "boolean_count": len(col_types["boolean"]),
        "column_types": col_types,
    }


def compute_dynamic_kpis(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Build 4-6 dynamic KPI cards computed strictly from the actual uploaded dataset."""
    overview = compute_overview_metrics(df)
    col_types = overview["column_types"]
    num_cols = col_types["numeric"]
    cat_cols = col_types["categorical"]
    date_cols = col_types["datetime"]

    kpis: list[dict[str, Any]] = [
        {
            "id": "records",
            "label": "Total Records",
            "value": f"{overview['total_rows']:,}",
            "subtitle": f"{overview['total_columns']} columns • {overview['duplicate_rows']:,} duplicates",
            "color": "blue",
            "icon": "database",
            "sparkline": [],
        }
    ]

    if num_cols:
        # Prioritize meaningful business/metric column names over generic IDs
        metric_col = _pick_primary_metric(df, num_cols)
        valid = pd.to_numeric(df[metric_col], errors="coerce").dropna()
        if not valid.empty:
            spark = _compute_sparkline(df, metric_col, date_cols[0] if date_cols else None)
            kpis.append(
                {
                    "id": "primary_sum",
                    "label": f"Total {metric_col}",
                    "value": _compact_number(float(valid.sum())),
                    "subtitle": f"Sum across {len(valid):,} values",
                    "color": "green",
                    "icon": "trending-up",
                    "sparkline": spark,
                }
            )
            kpis.append(
                {
                    "id": "primary_avg",
                    "label": f"Average {metric_col}",
                    "value": _compact_number(float(valid.mean())),
                    "subtitle": f"Median {_compact_number(float(valid.median()))}",
                    "color": "purple",
                    "icon": "bar-chart-2",
                    "sparkline": spark,
                }
            )
            kpis.append(
                {
                    "id": "primary_range",
                    "label": f"Peak {metric_col}",
                    "value": _compact_number(float(valid.max())),
                    "subtitle": f"Min {_compact_number(float(valid.min()))}",
                    "color": "teal",
                    "icon": "award",
                    "sparkline": [],
                }
            )

        # Add secondary metric KPI if available
        other_nums = [c for c in num_cols if c != metric_col]
        if other_nums:
            sec_col = other_nums[0]
            sec_valid = pd.to_numeric(df[sec_col], errors="coerce").dropna()
            if not sec_valid.empty:
                kpis.append(
                    {
                        "id": "secondary_sum",
                        "label": f"Total {sec_col}",
                        "value": _compact_number(float(sec_valid.sum())),
                        "subtitle": f"Avg {_compact_number(float(sec_valid.mean()))}",
                        "color": "blue",
                        "icon": "layers",
                        "sparkline": _compute_sparkline(df, sec_col, date_cols[0] if date_cols else None),
                    }
                )
    elif cat_cols:
        # Non-numeric / text dataset KPIs
        primary_cat = _pick_primary_dimension(df, cat_cols) or cat_cols[0]
        nunique = int(df[primary_cat].nunique(dropna=True))
        top_vals = df[primary_cat].dropna().astype(str).value_counts()
        top_label = str(top_vals.index[0])[:24] if not top_vals.empty else "N/A"
        kpis.append(
            {
                "id": "unique_cats",
                "label": f"Unique {primary_cat}",
                "value": f"{nunique:,}",
                "subtitle": f"Top: {top_label}",
                "color": "purple",
                "icon": "tag",
                "sparkline": [],
            }
        )
        kpis.append(
            {
                "id": "categorical_cols",
                "label": "Text / Category Columns",
                "value": f"{len(cat_cols)}",
                "subtitle": f"{overview['datetime_count']} date columns",
                "color": "teal",
                "icon": "columns",
                "sparkline": [],
            }
        )

    kpis.append(
        {
            "id": "missing",
            "label": "Missing Values",
            "value": f"{overview['total_missing']:,}",
            "subtitle": f"{overview['missing_pct']}% missing rate",
            "color": "teal" if overview["missing_pct"] == 0 else "purple",
            "icon": "alert-circle",
            "sparkline": [],
        }
    )
    return kpis[:6]


def compute_numeric_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate detailed descriptive statistics including variance and quartiles."""
    col_types = classify_column_types(df)
    numeric_cols = col_types["numeric"]
    if not numeric_cols:
        return pd.DataFrame()

    rows: list[dict[str, Any]] = []
    total_len = max(len(df), 1)
    for col in numeric_cols:
        series = pd.to_numeric(df[col], errors="coerce")
        valid = series.dropna()
        missing_count = int(series.isna().sum())
        if valid.empty:
            rows.append(
                {
                    "Column": col,
                    "Count": 0,
                    "Missing": missing_count,
                    "Missing (%)": round((missing_count / total_len) * 100, 2),
                    "Sum": np.nan,
                    "Mean": np.nan,
                    "Median": np.nan,
                    "Mode": np.nan,
                    "Std Dev": np.nan,
                    "Variance": np.nan,
                    "Min": np.nan,
                    "25%": np.nan,
                    "75%": np.nan,
                    "Max": np.nan,
                    "Skewness": np.nan,
                }
            )
            continue

        mode_series = valid.mode()
        mode_val = round(float(mode_series.iloc[0]), 4) if not mode_series.empty else np.nan
        skew_val = round(float(valid.skew()), 3) if len(valid) >= 3 else 0.0
        std_val = round(float(valid.std(ddof=1)), 4) if len(valid) > 1 else 0.0
        var_val = round(float(valid.var(ddof=1)), 4) if len(valid) > 1 else 0.0

        rows.append(
            {
                "Column": col,
                "Count": int(valid.count()),
                "Missing": missing_count,
                "Missing (%)": round((missing_count / total_len) * 100, 2),
                "Sum": round(float(valid.sum()), 2),
                "Mean": round(float(valid.mean()), 4),
                "Median": round(float(valid.median()), 4),
                "Mode": mode_val,
                "Std Dev": std_val,
                "Variance": var_val,
                "Min": round(float(valid.min()), 4),
                "25%": round(float(valid.quantile(0.25)), 4),
                "75%": round(float(valid.quantile(0.75)), 4),
                "Max": round(float(valid.max()), 4),
                "Skewness": skew_val,
            }
        )

    return pd.DataFrame(rows)


def compute_categorical_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate frequency and cardinality metrics for categorical/boolean/datetime columns."""
    col_types = classify_column_types(df)
    target_cols = col_types["categorical"] + col_types["boolean"] + col_types["datetime"]
    if not target_cols:
        return pd.DataFrame()

    rows: list[dict[str, Any]] = []
    total_len = max(len(df), 1)
    for col in target_cols:
        series = df[col]
        valid = series.dropna()
        missing_count = int(series.isna().sum())
        if valid.empty:
            rows.append(
                {
                    "Column": col,
                    "Count": 0,
                    "Unique Values": 0,
                    "Top Value": "N/A",
                    "Top Frequency": 0,
                    "Top Share (%)": 0.0,
                    "Missing": missing_count,
                    "Missing (%)": round((missing_count / total_len) * 100, 2),
                }
            )
            continue

        value_counts = valid.astype(str).value_counts()
        top_val = str(value_counts.index[0])
        top_freq = int(value_counts.iloc[0])
        rows.append(
            {
                "Column": col,
                "Count": int(len(valid)),
                "Unique Values": int(valid.nunique()),
                "Top Value": top_val[:60],
                "Top Frequency": top_freq,
                "Top Share (%)": round((top_freq / len(valid)) * 100, 2),
                "Missing": missing_count,
                "Missing (%)": round((missing_count / total_len) * 100, 2),
            }
        )

    return pd.DataFrame(rows)


def compute_missing_analysis(df: pd.DataFrame) -> pd.DataFrame:
    """Return per-column missing value statistics sorted by missing count descending."""
    total_len = max(len(df), 1)
    rows = []
    for col in df.columns:
        missing_count = int(df[col].isna().sum())
        rows.append(
            {
                "Column": str(col),
                "Dtype": str(df[col].dtype),
                "Present Values": int(df[col].notna().sum()),
                "Missing Values": missing_count,
                "Missing (%)": round((missing_count / total_len) * 100, 2),
            }
        )
    result = pd.DataFrame(rows)
    if not result.empty:
        result = result.sort_values(by=["Missing Values", "Column"], ascending=[False, True]).reset_index(drop=True)
    return result


def compute_duplicate_analysis(df: pd.DataFrame) -> dict[str, Any]:
    """Analyze exact duplicate rows."""
    dup_mask = df.duplicated(keep=False)
    exact_dup_count = int(df.duplicated(keep="first").sum())
    dup_pct = round((exact_dup_count / max(len(df), 1)) * 100, 2)
    sample_dups = df.loc[dup_mask].head(25).copy()
    return {
        "duplicate_count": exact_dup_count,
        "duplicate_pct": dup_pct,
        "involved_rows": int(dup_mask.sum()),
        "sample_duplicates": sample_dups,
    }


def compute_correlation_matrix(
    df: pd.DataFrame,
    method: str = "pearson",
    max_cols: int = 25,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Compute numeric correlation matrix and highlight strongest pairwise correlations."""
    col_types = classify_column_types(df)
    numeric_cols = col_types["numeric"][:max_cols]
    if len(numeric_cols) < 2:
        return pd.DataFrame(), []

    numeric_df = df[numeric_cols].apply(pd.to_numeric, errors="coerce")
    varying_cols = [c for c in numeric_df.columns if numeric_df[c].nunique(dropna=True) > 1]
    if len(varying_cols) < 2:
        return pd.DataFrame(), []

    corr = numeric_df[varying_cols].corr(method=method).round(3)

    strong_pairs: list[dict[str, Any]] = []
    cols = list(corr.columns)
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            val = corr.iloc[i, j]
            if pd.notna(val) and abs(float(val)) >= 0.4:
                r_val = float(val)
                strength = "Strong" if abs(r_val) >= 0.7 else "Moderate"
                direction = "Positive" if r_val > 0 else "Negative"
                strong_pairs.append(
                    {
                        "column_a": str(cols[i]),
                        "column_b": str(cols[j]),
                        "correlation": round(r_val, 3),
                        "strength": strength,
                        "direction": direction,
                    }
                )

    strong_pairs.sort(key=lambda item: abs(item["correlation"]), reverse=True)
    return corr, strong_pairs


def compute_distribution_analysis(df: pd.DataFrame) -> pd.DataFrame:
    """Analyze shape and spread of numeric columns."""
    col_types = classify_column_types(df)
    rows: list[dict[str, Any]] = []
    for col in col_types["numeric"]:
        valid = pd.to_numeric(df[col], errors="coerce").dropna()
        if len(valid) < 3:
            continue
        skew = float(valid.skew())
        kurt = float(valid.kurt()) if len(valid) >= 4 else 0.0
        if abs(skew) < 0.5:
            shape = "Approximately Symmetric"
        elif skew >= 0.5:
            shape = "Right-Skewed (High Tail)"
        else:
            shape = "Left-Skewed (Low Tail)"
        q1 = float(valid.quantile(0.25))
        q3 = float(valid.quantile(0.75))
        rows.append(
            {
                "Column": col,
                "Skewness": round(skew, 3),
                "Kurtosis": round(kurt, 3),
                "Distribution Shape": shape,
                "IQR": round(q3 - q1, 4),
                "Range": round(float(valid.max() - valid.min()), 4),
            }
        )
    return pd.DataFrame(rows)


def detect_outliers_iqr(df: pd.DataFrame) -> pd.DataFrame:
    """Detect outliers across numeric columns using the 1.5 * IQR and Z-score rules."""
    col_types = classify_column_types(df)
    rows: list[dict[str, Any]] = []
    for col in col_types["numeric"]:
        valid = pd.to_numeric(df[col], errors="coerce").dropna()
        if len(valid) < 4:
            continue
        q1 = float(valid.quantile(0.25))
        q3 = float(valid.quantile(0.75))
        iqr = q3 - q1
        if iqr == 0:
            continue
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        outliers = valid[(valid < lower) | (valid > upper)]
        std = float(valid.std(ddof=1))
        z_outliers = int(((valid - float(valid.mean())).abs() > 3 * std).sum()) if std > 0 else 0
        rows.append(
            {
                "Column": col,
                "Q1": round(q1, 3),
                "Q3": round(q3, 3),
                "IQR": round(iqr, 3),
                "Lower Fence": round(lower, 3),
                "Upper Fence": round(upper, 3),
                "Outlier Count": int(len(outliers)),
                "Z-Score Outliers (>3σ)": z_outliers,
                "Outlier (%)": round((len(outliers) / len(valid)) * 100, 2),
                "Min Outlier": round(float(outliers.min()), 3) if not outliers.empty else None,
                "Max Outlier": round(float(outliers.max()), 3) if not outliers.empty else None,
            }
        )
    return pd.DataFrame(rows)


def compute_univariate_analysis(df: pd.DataFrame, column: str) -> dict[str, Any]:
    """Compute univariate breakdown (stats + histogram/frequency bins) for a single column."""
    if column not in df.columns:
        return {"error": f"Column '{column}' not found."}

    col_types = classify_column_types(df)
    series = df[column]
    is_numeric = column in col_types["numeric"]
    if is_numeric:
        valid = pd.to_numeric(series, errors="coerce").dropna()
        if valid.empty:
            return {"column": column, "kind": "numeric", "stats": {}, "bins": []}
        counts, edges = np.histogram(valid, bins=min(15, max(5, int(np.sqrt(len(valid))))))
        bins = [
            {"bin": f"{edges[i]:.2f}–{edges[i+1]:.2f}", "count": int(counts[i])}
            for i in range(len(counts))
        ]
        return {
            "column": column,
            "kind": "numeric",
            "stats": {
                "Count": int(len(valid)),
                "Missing": int(series.isna().sum()),
                "Sum": round(float(valid.sum()), 2),
                "Mean": round(float(valid.mean()), 4),
                "Median": round(float(valid.median()), 4),
                "Std Dev": round(float(valid.std(ddof=1)), 4) if len(valid) > 1 else 0.0,
                "Variance": round(float(valid.var(ddof=1)), 4) if len(valid) > 1 else 0.0,
                "Min": round(float(valid.min()), 4),
                "Max": round(float(valid.max()), 4),
                "Skewness": round(float(valid.skew()), 3) if len(valid) >= 3 else 0.0,
            },
            "bins": bins,
        }

    valid = series.dropna().astype(str)
    vc = valid.value_counts().head(15)
    total = max(len(valid), 1)
    freq_rows = [
        {"value": str(k), "count": int(v), "share_pct": round((int(v) / total) * 100, 2)}
        for k, v in vc.items()
    ]
    return {
        "column": column,
        "kind": "categorical",
        "stats": {
            "Count": int(len(valid)),
            "Missing": int(series.isna().sum()),
            "Unique Values": int(valid.nunique()),
            "Top Value": freq_rows[0]["value"] if freq_rows else "N/A",
            "Top Share (%)": freq_rows[0]["share_pct"] if freq_rows else 0.0,
        },
        "frequencies": freq_rows,
    }


def compute_bivariate_analysis(df: pd.DataFrame, col_x: str, col_y: str) -> dict[str, Any]:
    """Compute bivariate statistics between any two selected columns."""
    if col_x not in df.columns or col_y not in df.columns:
        return {"error": "Selected columns must exist in dataset."}

    col_types = classify_column_types(df)
    num_set = set(col_types["numeric"])

    if col_x in num_set and col_y in num_set:
        pair = df[[col_x, col_y]].apply(pd.to_numeric, errors="coerce").dropna()
        if len(pair) < 2:
            return {"mode": "numeric_numeric", "summary": {}, "rows": []}
        pearson_r = float(pair[col_x].corr(pair[col_y], method="pearson"))
        spearman_r = float(pair[col_x].corr(pair[col_y], method="spearman"))
        return {
            "mode": "numeric_numeric",
            "summary": {
                "Valid Pairs": int(len(pair)),
                "Pearson r": round(pearson_r, 4) if pd.notna(pearson_r) else 0.0,
                "Spearman rho": round(spearman_r, 4) if pd.notna(spearman_r) else 0.0,
                f"{col_x} Mean": round(float(pair[col_x].mean()), 3),
                f"{col_y} Mean": round(float(pair[col_y].mean()), 3),
            },
            "rows": [],
        }

    # Categorical vs Numeric grouped summary
    if col_x not in num_set and col_y in num_set:
        cat_col, num_col = col_x, col_y
    elif col_y not in num_set and col_x in num_set:
        cat_col, num_col = col_y, col_x
    else:
        # Categorical vs Categorical cross-tab top combinations
        ct = pd.crosstab(df[col_x].astype(str), df[col_y].astype(str))
        top_pairs = (
            df.groupby([col_x, col_y], dropna=True).size().reset_index(name="Count").sort_values("Count", ascending=False).head(20)
        )
        return {
            "mode": "categorical_categorical",
            "summary": {"Distinct X": int(ct.shape[0]), "Distinct Y": int(ct.shape[1])},
            "rows": top_pairs.to_dict(orient="records"),
        }

    grouped = (
        df.assign(**{num_col: pd.to_numeric(df[num_col], errors="coerce")})
        .groupby(cat_col, dropna=True)[num_col]
        .agg(["count", "sum", "mean", "median", "std", "min", "max"])
        .sort_values("sum", ascending=False)
        .head(20)
        .round(3)
        .reset_index()
    )
    return {
        "mode": "categorical_numeric",
        "summary": {"Category Column": cat_col, "Numeric Column": num_col, "Groups Shown": int(len(grouped))},
        "rows": grouped.fillna(0).to_dict(orient="records"),
    }


def compute_multivariate_analysis(df: pd.DataFrame, columns: list[str] | None = None) -> dict[str, Any]:
    """Run PCA variance explanation and KMeans clustering via scikit-learn on numeric features."""
    from sklearn.cluster import KMeans
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler

    col_types = classify_column_types(df)
    candidate_cols = [c for c in (columns or col_types["numeric"]) if c in col_types["numeric"]][:10]
    if len(candidate_cols) < 2:
        return {"available": False, "reason": "Multivariate PCA/Clustering requires at least 2 numeric columns."}

    clean_num = df[candidate_cols].apply(pd.to_numeric, errors="coerce").dropna()
    varying = [c for c in candidate_cols if clean_num[c].nunique() > 1]
    if len(varying) < 2 or len(clean_num) < 6:
        return {"available": False, "reason": "Need at least 6 complete non-constant rows across 2+ numeric columns."}

    X = clean_num[varying].to_numpy(dtype=float)
    scaled = StandardScaler().fit_transform(X)

    n_comp = min(3, len(varying))
    pca = PCA(n_components=n_comp)
    pca.fit(scaled)
    variance_ratios = [round(float(v) * 100, 2) for v in pca.explained_variance_ratio_]

    k = min(4, max(2, len(clean_num) // 10))
    kmeans = KMeans(n_clusters=k, n_init=10, random_state=42)
    labels = kmeans.fit_predict(scaled)
    clustered = clean_num[varying].copy()
    clustered["_cluster"] = labels
    cluster_profiles = []
    for cid, grp in clustered.groupby("_cluster"):
        profile = {"Cluster": f"Cluster {int(cid) + 1}", "Size": int(len(grp)), "Share (%)": round(len(grp) / len(clustered) * 100, 1)}
        for col in varying[:4]:
            profile[f"Avg {col}"] = round(float(grp[col].mean()), 2)
        cluster_profiles.append(profile)

    return {
        "available": True,
        "features_used": varying,
        "rows_analyzed": int(len(clean_num)),
        "pca_variance_pct": variance_ratios,
        "cluster_count": int(k),
        "cluster_profiles": cluster_profiles,
    }


def compute_data_quality_audit(df: pd.DataFrame) -> dict[str, Any]:
    """Comprehensive data quality audit: missing, duplicates, outliers, type mismatches, whitespace, empty cols."""
    missing_df = compute_missing_analysis(df)
    dup_info = compute_duplicate_analysis(df)
    outlier_df = detect_outliers_iqr(df)
    empty_cols = [str(c) for c in df.columns if df[c].isna().all()]

    # Detect numeric-stored-as-string & inconsistent whitespace
    type_mismatches: list[str] = []
    whitespace_issues: list[str] = []
    infinite_cols: list[str] = []

    for col in df.columns:
        s = df[col]
        if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
            if np.isinf(s.dropna()).any():
                infinite_cols.append(str(col))
        elif pd.api.types.is_object_dtype(s) or pd.api.types.is_string_dtype(s):
            non_null = s.dropna().astype(str)
            if non_null.empty:
                continue
            if (non_null != non_null.str.strip()).any():
                whitespace_issues.append(str(col))
            cleaned_num = non_null.str.replace(r"[$,%\s]", "", regex=True)
            parsed = pd.to_numeric(cleaned_num, errors="coerce")
            if parsed.notna().mean() >= 0.85:
                type_mismatches.append(str(col))

    total_cells = max(len(df) * len(df.columns), 1)
    missing_cells = int(df.isna().sum().sum())
    completeness_pct = round(100.0 - (missing_cells / total_cells * 100), 2)

    return {
        "completeness_pct": completeness_pct,
        "missing_cells": missing_cells,
        "duplicate_rows": dup_info["duplicate_count"],
        "empty_columns": empty_cols,
        "type_mismatches": type_mismatches,
        "whitespace_issues": whitespace_issues,
        "infinite_columns": infinite_cols,
        "outlier_columns": outlier_df[outlier_df["Outlier Count"] > 0].to_dict(orient="records") if not outlier_df.empty else [],
        "missing_breakdown": missing_df.to_dict(orient="records"),
    }


def compute_time_trend_summary(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Compute verified period-over-period trends if a datetime column and numeric columns exist."""
    col_types = classify_column_types(df)
    if not col_types["datetime"] or not col_types["numeric"]:
        return []

    date_col = col_types["datetime"][0]
    parsed_dates = pd.to_datetime(df[date_col], errors="coerce", format="mixed")
    valid_mask = parsed_dates.notna()
    if valid_mask.sum() < 3:
        return []

    temp = df.loc[valid_mask].copy()
    temp["_period"] = parsed_dates.loc[valid_mask].dt.to_period("M").astype(str)

    trends: list[dict[str, Any]] = []
    for num_col in col_types["numeric"][:4]:
        temp[num_col] = pd.to_numeric(temp[num_col], errors="coerce")
        grouped = temp.groupby("_period")[num_col].sum().sort_index()
        if len(grouped) < 2:
            continue
        first_val = float(grouped.iloc[0])
        last_val = float(grouped.iloc[-1])
        peak_period = str(grouped.idxmax())
        peak_val = float(grouped.max())
        low_period = str(grouped.idxmin())
        low_val = float(grouped.min())
        pct_change = ((last_val - first_val) / abs(first_val) * 100) if first_val != 0 else None

        trends.append(
            {
                "date_column": date_col,
                "metric_column": num_col,
                "periods_count": int(len(grouped)),
                "first_period": str(grouped.index[0]),
                "first_value": round(first_val, 2),
                "last_period": str(grouped.index[-1]),
                "last_value": round(last_val, 2),
                "pct_change": round(pct_change, 2) if pct_change is not None else None,
                "peak_period": peak_period,
                "peak_value": round(peak_val, 2),
                "low_period": low_period,
                "low_value": round(low_val, 2),
                "monthly_series": {str(k): round(float(v), 2) for k, v in grouped.items()},
            }
        )
    return trends


def compute_automated_findings(df: pd.DataFrame) -> list[dict[str, str]]:
    """Produce deterministic, verified statistical findings (separated from AI narrative)."""
    findings: list[dict[str, str]] = []
    overview = compute_overview_metrics(df)

    if overview["total_missing"] > 0:
        missing_df = compute_missing_analysis(df)
        top_missing = missing_df[missing_df["Missing Values"] > 0].head(3)
        cols_desc = ", ".join(
            f"{row['Column']} ({int(row['Missing Values'])} missing, {row['Missing (%)']}%)"
            for _, row in top_missing.iterrows()
        )
        findings.append(
            {
                "category": "Data Quality",
                "severity": "Warning",
                "title": f"Missing values detected ({overview['total_missing']:,} total cells)",
                "evidence": f"Most affected columns: {cols_desc}.",
            }
        )
    else:
        findings.append(
            {
                "category": "Data Quality",
                "severity": "Good",
                "title": "Complete dataset with zero missing values",
                "evidence": f"All {overview['total_rows']:,} rows × {overview['total_columns']} columns are populated.",
            }
        )

    if overview["duplicate_rows"] > 0:
        findings.append(
            {
                "category": "Data Quality",
                "severity": "Warning",
                "title": f"{overview['duplicate_rows']:,} duplicate row(s) detected",
                "evidence": "Duplicate records can inflate sums and counts unless intentionally repeated.",
            }
        )

    outliers_df = detect_outliers_iqr(df)
    if not outliers_df.empty:
        flagged = outliers_df[outliers_df["Outlier Count"] > 0].sort_values(by="Outlier Count", ascending=False)
        for _, row in flagged.head(3).iterrows():
            findings.append(
                {
                    "category": "Outliers",
                    "severity": "Info",
                    "title": f"Unusual values detected in '{row['Column']}'",
                    "evidence": (
                        f"{int(row['Outlier Count'])} outlier(s) ({row['Outlier (%)']}%) outside IQR fences "
                        f"[{row['Lower Fence']}, {row['Upper Fence']}]; max outlier = {row['Max Outlier']}."
                    ),
                }
            )

    _, strong_pairs = compute_correlation_matrix(df)
    for pair in strong_pairs[:3]:
        findings.append(
            {
                "category": "Correlation",
                "severity": "Info",
                "title": f"{pair['strength']} {pair['direction'].lower()} correlation: {pair['column_a']} vs {pair['column_b']}",
                "evidence": f"Pearson correlation r = {pair['correlation']} (statistical association, not causation).",
            }
        )

    trends = compute_time_trend_summary(df)
    for trend in trends[:2]:
        change_txt = (
            f" ({trend['pct_change']:+.1f}% from {trend['first_period']} to {trend['last_period']})"
            if trend["pct_change"] is not None
            else ""
        )
        findings.append(
            {
                "category": "Trend",
                "severity": "Info",
                "title": f"Time-series pattern for '{trend['metric_column']}' across {trend['periods_count']} periods",
                "evidence": (
                    f"Peak in {trend['peak_period']} ({trend['peak_value']:,.2f}); "
                    f"lowest in {trend['low_period']} ({trend['low_value']:,.2f}){change_txt}."
                ),
            }
        )

    col_types = overview["column_types"]
    if col_types["categorical"] and col_types["numeric"]:
        cat_col = _pick_primary_dimension(df, col_types["categorical"])
        num_col = _pick_primary_metric(df, col_types["numeric"])
        if cat_col:
            grouped = (
                df.assign(**{num_col: pd.to_numeric(df[num_col], errors="coerce")})
                .groupby(cat_col, dropna=True)[num_col]
                .sum()
                .sort_values(ascending=False)
            )
            if not grouped.empty:
                top_name = str(grouped.index[0])
                top_val = float(grouped.iloc[0])
                total_val = float(grouped.sum())
                share = (top_val / total_val * 100) if total_val else 0.0
                findings.append(
                    {
                        "category": "Segment Leader",
                        "severity": "Good",
                        "title": f"Top '{cat_col}' by total '{num_col}': {top_name}",
                        "evidence": f"{top_name} accounts for {top_val:,.2f} ({share:.1f}% of total {num_col}).",
                    }
                )

    return findings


def run_safe_analytical_query(
    df: pd.DataFrame,
    question: str,
    document_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute exact, verified Pandas results, optional preview table rows, and optional chart spec."""
    q_lower = question.lower()
    col_types = classify_column_types(df)
    matched_numeric = _match_columns_in_question(q_lower, col_types["numeric"])
    matched_categorical = _match_columns_in_question(q_lower, col_types["categorical"])
    matched_datetime = _match_columns_in_question(q_lower, col_types["datetime"])

    target_numeric = matched_numeric if matched_numeric else col_types["numeric"][:4]
    target_categorical = matched_categorical if matched_categorical else col_types["categorical"][:2]

    facts: dict[str, Any] = {
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "matched_numeric_columns": matched_numeric,
        "matched_categorical_columns": matched_categorical,
        "numeric_aggregates": {},
        "grouped_breakdowns": {},
        "missing_values": {},
        "duplicate_rows": int(df.duplicated().sum()),
        "trends": [],
        "correlations": [],
        "outliers": [],
        "table_data": [],
        "table_caption": "",
        "suggested_chart": None,
        "document_excerpts": [],
    }

    for col in target_numeric:
        valid = pd.to_numeric(df[col], errors="coerce").dropna()
        if valid.empty:
            continue
        facts["numeric_aggregates"][col] = {
            "sum": round(float(valid.sum()), 2),
            "mean": round(float(valid.mean()), 2),
            "median": round(float(valid.median()), 2),
            "std": round(float(valid.std(ddof=1)), 2) if len(valid) > 1 else 0.0,
            "min": round(float(valid.min()), 2),
            "max": round(float(valid.max()), 2),
            "count": int(valid.count()),
        }

    # Group-by breakdowns
    if target_categorical and target_numeric:
        for cat_col in target_categorical[:2]:
            if df[cat_col].nunique(dropna=True) > 100:
                continue
            for num_col in target_numeric[:2]:
                grouped = (
                    df.assign(**{num_col: pd.to_numeric(df[num_col], errors="coerce")})
                    .groupby(cat_col, dropna=True)[num_col]
                    .agg(["sum", "mean", "count"])
                    .sort_values(by="sum", ascending=False)
                )
                top_rows = [
                    {
                        "category": str(idx),
                        "sum": round(float(row["sum"]), 2),
                        "mean": round(float(row["mean"]), 2),
                        "count": int(row["count"]),
                    }
                    for idx, row in grouped.head(8).iterrows()
                ]
                bottom_rows = [
                    {
                        "category": str(idx),
                        "sum": round(float(row["sum"]), 2),
                        "mean": round(float(row["mean"]), 2),
                        "count": int(row["count"]),
                    }
                    for idx, row in grouped.tail(3).iterrows()
                ]
                facts["grouped_breakdowns"][f"{num_col} by {cat_col}"] = {
                    "top": top_rows,
                    "bottom": bottom_rows,
                }

    # Handle "top N records" / "show first rows" requests
    top_match = re.search(r"\b(?:top|first|show)\s+(\d{1,2})\s+(?:rows|records|entries|items)\b", q_lower)
    if top_match or any(w in q_lower for w in ("top 5 records", "top 10 records", "top five records", "sample records")):
        limit = int(top_match.group(1)) if top_match else (5 if "five" in q_lower or "5" in q_lower else 10)
        limit = min(max(limit, 1), 25)
        if target_numeric and any(w in q_lower for w in ("highest", "top", "best", "largest")):
            sort_col = target_numeric[0]
            top_df = df.assign(_sort=pd.to_numeric(df[sort_col], errors="coerce")).sort_values("_sort", ascending=False).drop(columns=["_sort"]).head(limit)
            facts["table_caption"] = f"Top {limit} records sorted by {sort_col}"
        else:
            top_df = df.head(limit)
            facts["table_caption"] = f"First {limit} records"
        facts["table_data"] = top_df.astype(object).fillna("NULL").astype(str).to_dict(orient="records")

    # Missing values
    missing_df = compute_missing_analysis(df)
    missing_nonzero = missing_df[missing_df["Missing Values"] > 0]
    facts["missing_values"] = {
        "total_missing_cells": int(df.isna().sum().sum()),
        "columns_with_missing": [
            {
                "column": str(row["Column"]),
                "missing_count": int(row["Missing Values"]),
                "missing_pct": float(row["Missing (%)"]),
            }
            for _, row in missing_nonzero.head(10).iterrows()
        ],
    }

    if any(w in q_lower for w in ("trend", "month", "date", "time", "over time", "year", "growth", "pattern", "insight", "summar")):
        facts["trends"] = compute_time_trend_summary(df)[:2]

    if any(w in q_lower for w in ("correlat", "relation", "impact", "affect", "driver", "insight", "pattern", "compare")):
        _, pairs = compute_correlation_matrix(df)
        facts["correlations"] = pairs[:5]

    if any(w in q_lower for w in ("outlier", "unusual", "anomal", "extreme", "spike")):
        out_df = detect_outliers_iqr(df)
        if not out_df.empty:
            facts["outliers"] = out_df[out_df["Outlier Count"] > 0].to_dict(orient="records")

    # Chart generation intent ("generate a bar chart", "plot", "visualize", "show chart")
    chart_intent = any(w in q_lower for w in ("chart", "plot", "graph", "visualiz", "histogram", "scatter", "pie", "donut", "heatmap", "trend"))
    if chart_intent:
        facts["suggested_chart"] = _infer_chart_spec_from_question(
            q_lower, df, col_types, matched_numeric, matched_categorical, matched_datetime
        )

    # Search relevant document excerpts if PDF/DOCX/TXT
    if document_info and document_info.get("is_document") and document_info.get("chunks"):
        facts["document_excerpts"] = _rank_document_chunks(question, document_info["chunks"])

    return facts


def _infer_chart_spec_from_question(
    q_lower: str,
    df: pd.DataFrame,
    col_types: dict[str, list[str]],
    matched_num: list[str],
    matched_cat: list[str],
    matched_dt: list[str],
) -> dict[str, Any] | None:
    num_cols = matched_num or col_types["numeric"]
    cat_cols = matched_cat or col_types["categorical"]
    dt_cols = matched_dt or col_types["datetime"]

    if "heatmap" in q_lower or "correlat" in q_lower:
        if len(col_types["numeric"]) >= 2:
            return {"chart_type": "Correlation Matrix", "x_col": None, "y_col": None, "aggregation": "sum"}
    if "pie" in q_lower and cat_cols:
        return {"chart_type": "Pie Chart", "x_col": cat_cols[0], "y_col": num_cols[0] if num_cols else "(Row Count)", "aggregation": "sum"}
    if "donut" in q_lower and cat_cols:
        return {"chart_type": "Donut Chart", "x_col": cat_cols[0], "y_col": num_cols[0] if num_cols else "(Row Count)", "aggregation": "sum"}
    if "scatter" in q_lower and len(num_cols) >= 2:
        return {"chart_type": "Scatter Plot", "x_col": num_cols[0], "y_col": num_cols[1], "aggregation": "sum"}
    if "histogram" in q_lower or "distribut" in q_lower:
        if num_cols:
            return {"chart_type": "Histogram", "x_col": num_cols[0], "y_col": None, "aggregation": "sum"}
    if "box" in q_lower and num_cols:
        return {"chart_type": "Box Plot", "x_col": cat_cols[0] if cat_cols else "None", "y_col": num_cols[0], "aggregation": "sum"}
    if ("line" in q_lower or "trend" in q_lower or "over time" in q_lower) and (dt_cols or cat_cols):
        return {
            "chart_type": "Line Chart",
            "x_col": dt_cols[0] if dt_cols else cat_cols[0],
            "y_col": num_cols[0] if num_cols else "(Row Count)",
            "aggregation": "sum",
        }
    if "horizontal" in q_lower and cat_cols:
        return {"chart_type": "Horizontal Bar Chart", "x_col": cat_cols[0], "y_col": num_cols[0] if num_cols else "(Row Count)", "aggregation": "sum"}
    if cat_cols:
        return {"chart_type": "Bar Chart", "x_col": cat_cols[0], "y_col": num_cols[0] if num_cols else "(Row Count)", "aggregation": "sum"}
    if num_cols:
        return {"chart_type": "Histogram", "x_col": num_cols[0], "y_col": None, "aggregation": "sum"}
    return None


def _rank_document_chunks(question: str, chunks: list[str], top_k: int = 4) -> list[str]:
    q_tokens = set(re.findall(r"[a-z0-9]{3,}", question.lower()))
    if not q_tokens:
        return chunks[:top_k]
    scored = []
    for idx, ch in enumerate(chunks):
        c_tokens = set(re.findall(r"[a-z0-9]{3,}", ch.lower()))
        overlap = len(q_tokens.intersection(c_tokens))
        scored.append((overlap, -idx, ch))
    scored.sort(reverse=True)
    return [item[2] for item in scored[:top_k]]


def _match_columns_in_question(q_lower: str, columns: list[str]) -> list[str]:
    matched: list[str] = []
    q_tokens = set(re.findall(r"[a-z0-9]+", q_lower))
    for col in columns:
        col_lower = col.lower()
        col_tokens = set(re.findall(r"[a-z0-9]+", col_lower))
        if col_lower in q_lower or (col_tokens and col_tokens.intersection(q_tokens)):
            matched.append(col)
    return matched


def _pick_primary_dimension(df: pd.DataFrame, categorical_cols: list[str]) -> str | None:
    candidates = []
    for col in categorical_cols:
        nunique = int(df[col].nunique(dropna=True))
        if 2 <= nunique <= 30:
            candidates.append((nunique, col))
    if not candidates:
        return categorical_cols[0] if categorical_cols else None
    candidates.sort(key=lambda item: item[0])
    return candidates[0][1]


def _pick_primary_metric(df: pd.DataFrame, numeric_cols: list[str]) -> str:
    priority_terms = ("revenue", "sales", "amount", "profit", "total", "price", "income", "value", "score")
    for term in priority_terms:
        for col in numeric_cols:
            if term in col.lower():
                return col
    non_id = [c for c in numeric_cols if not c.lower().endswith("_id") and c.lower() != "id"]
    return non_id[0] if non_id else numeric_cols[0]


def _compact_number(val: float) -> str:
    abs_val = abs(val)
    if abs_val >= 1_000_000_000:
        return f"{val / 1_000_000_000:,.2f}B"
    if abs_val >= 1_000_000:
        return f"{val / 1_000_000:,.2f}M"
    if abs_val >= 1_000:
        return f"{val:,.2f}"
    return f"{val:,.2f}"


def _compute_sparkline(df: pd.DataFrame, metric_col: str, date_col: str | None) -> list[float]:
    try:
        if date_col and date_col in df.columns:
            temp = df[[date_col, metric_col]].copy()
            temp[date_col] = pd.to_datetime(temp[date_col], errors="coerce", format="mixed")
            temp[metric_col] = pd.to_numeric(temp[metric_col], errors="coerce")
            temp = temp.dropna().sort_values(date_col)
            if len(temp) >= 4:
                chunks = np.array_split(temp[metric_col].to_numpy(), min(10, len(temp)))
                return [round(float(np.mean(c)), 2) for c in chunks if len(c) > 0]
        vals = pd.to_numeric(df[metric_col], errors="coerce").dropna()
        if len(vals) >= 4:
            chunks = np.array_split(vals.to_numpy()[:500], min(10, len(vals)))
            return [round(float(np.mean(c)), 2) for c in chunks if len(c) > 0]
    except Exception:
        pass
    return []
