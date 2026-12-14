"""Deterministic statistical analysis, outlier detection, and safe analytical query engine."""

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


def compute_numeric_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate detailed descriptive statistics for numeric columns (excluding booleans)."""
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
                "Std Dev": round(float(valid.std(ddof=1)), 4) if len(valid) > 1 else 0.0,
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
    # Drop constant columns to prevent NaN correlations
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
                "Distribution Shape": shape,
                "IQR": round(q3 - q1, 4),
                "Range": round(float(valid.max() - valid.min()), 4),
            }
        )
    return pd.DataFrame(rows)


def detect_outliers_iqr(df: pd.DataFrame) -> pd.DataFrame:
    """Detect outliers across numeric columns using the 1.5 * IQR rule."""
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
        rows.append(
            {
                "Column": col,
                "Q1": round(q1, 3),
                "Q3": round(q3, 3),
                "IQR": round(iqr, 3),
                "Lower Fence": round(lower, 3),
                "Upper Fence": round(upper, 3),
                "Outlier Count": int(len(outliers)),
                "Outlier (%)": round((len(outliers) / len(valid)) * 100, 2),
                "Min Outlier": round(float(outliers.min()), 3) if not outliers.empty else None,
                "Max Outlier": round(float(outliers.max()), 3) if not outliers.empty else None,
            }
        )
    return pd.DataFrame(rows)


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

    # 1. Data quality findings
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
                "evidence": f"All {overview['total_rows']:,} rows x {overview['total_columns']} columns are populated.",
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

    # 2. Numeric concentration & outlier findings
    outliers_df = detect_outliers_iqr(df)
    if not outliers_df.empty:
        flagged = outliers_df[outliers_df["Outlier Count"] > 0].sort_values(
            by="Outlier Count", ascending=False
        )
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

    # 3. Correlation findings
    _, strong_pairs = compute_correlation_matrix(df)
    for pair in strong_pairs[:3]:
        findings.append(
            {
                "category": "Correlation",
                "severity": "Info",
                "title": f"{pair['strength']} {pair['direction'].lower()} correlation: {pair['column_a']} vs {pair['column_b']}",
                "evidence": f"Pearson correlation r = {pair['correlation']} (statistical association, not necessarily causation).",
            }
        )

    # 4. Time trends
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

    # 5. Top categorical segment leaders
    col_types = overview["column_types"]
    if col_types["categorical"] and col_types["numeric"]:
        cat_col = _pick_primary_dimension(df, col_types["categorical"])
        num_col = col_types["numeric"][0]
        if cat_col:
            grouped = (
                df.groupby(cat_col, dropna=True)[num_col]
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


def run_safe_analytical_query(df: pd.DataFrame, question: str) -> dict[str, Any]:
    """Compute exact, verified Pandas results relevant to a natural language question.

    Never uses eval(), exec(), or dynamic code execution.
    """
    q_lower = question.lower()
    col_types = classify_column_types(df)
    matched_numeric = _match_columns_in_question(q_lower, col_types["numeric"])
    matched_categorical = _match_columns_in_question(q_lower, col_types["categorical"])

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
    }

    for col in target_numeric:
        valid = pd.to_numeric(df[col], errors="coerce").dropna()
        if valid.empty:
            continue
        facts["numeric_aggregates"][col] = {
            "sum": round(float(valid.sum()), 2),
            "mean": round(float(valid.mean()), 2),
            "median": round(float(valid.median()), 2),
            "min": round(float(valid.min()), 2),
            "max": round(float(valid.max()), 2),
            "count": int(valid.count()),
        }

    # Compute exact group-by breakdowns for top/highest/lowest/compare/by questions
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

    # Missing value details when relevant or always top affected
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

    if any(w in q_lower for w in ("trend", "month", "date", "time", "over time", "year", "growth", "pattern", "insight")):
        facts["trends"] = compute_time_trend_summary(df)[:2]

    if any(w in q_lower for w in ("correlat", "relation", "impact", "affect", "driver", "insight", "pattern")):
        _, pairs = compute_correlation_matrix(df)
        facts["correlations"] = pairs[:5]

    return facts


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
    """Choose a human-meaningful low/medium-cardinality categorical column."""
    candidates = []
    for col in categorical_cols:
        nunique = int(df[col].nunique(dropna=True))
        if 2 <= nunique <= 30:
            candidates.append((nunique, col))
    if not candidates:
        return categorical_cols[0] if categorical_cols else None
    candidates.sort(key=lambda item: item[0])
    return candidates[0][1]
