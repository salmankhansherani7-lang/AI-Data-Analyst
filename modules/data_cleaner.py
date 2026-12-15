"""Non-destructive data cleaning utilities and CSV / Excel / JSON export helpers."""

from __future__ import annotations

import io
from typing import Any

import pandas as pd


def get_cleaning_recommendations(df: pd.DataFrame) -> list[dict[str, str]]:
    """Suggest safe data quality actions based on dataset diagnostics."""
    recommendations: list[dict[str, str]] = []
    if df.empty:
        return recommendations

    dup_count = int(df.duplicated().sum())
    if dup_count > 0:
        recommendations.append(
            {
                "issue": "Duplicate Rows",
                "detail": f"Found {dup_count:,} exact duplicate row(s).",
                "action": "Enable 'Remove Duplicate Rows' in the cleaning copy.",
            }
        )

    missing_cols = df.columns[df.isna().any()].tolist()
    if missing_cols:
        total_missing = int(df.isna().sum().sum())
        recommendations.append(
            {
                "issue": "Missing Values",
                "detail": f"{total_missing:,} missing cell(s) across {len(missing_cols)} column(s).",
                "action": "Choose a missing-value imputation or row-removal strategy.",
            }
        )

    empty_cols = [str(col) for col in df.columns if df[col].isna().all()]
    if empty_cols:
        recommendations.append(
            {
                "issue": "Completely Empty Columns",
                "detail": f"Columns with 100% missing values: {', '.join(empty_cols)}.",
                "action": "Enable 'Drop Completely Empty Columns'.",
            }
        )

    return recommendations


def apply_cleaning_operations(
    df: pd.DataFrame,
    remove_duplicates: bool = False,
    missing_strategy: str = "none",
    custom_fill_value: str = "Unknown",
    trim_whitespace: bool = False,
    drop_empty_columns: bool = False,
    parse_dates: bool = False,
) -> tuple[pd.DataFrame, list[str]]:
    """Create a cleaned copy of df without modifying the original DataFrame."""
    cleaned = df.copy()
    audit_log: list[str] = []

    if drop_empty_columns:
        empty_cols = [col for col in cleaned.columns if cleaned[col].isna().all()]
        if empty_cols:
            cleaned = cleaned.drop(columns=empty_cols)
            audit_log.append(f"Dropped {len(empty_cols)} completely empty column(s).")

    if trim_whitespace:
        trimmed_cols = 0
        for col in cleaned.columns:
            if pd.api.types.is_object_dtype(cleaned[col]) or pd.api.types.is_string_dtype(cleaned[col]):
                cleaned[col] = cleaned[col].apply(lambda v: v.strip() if isinstance(v, str) else v)
                trimmed_cols += 1
        if trimmed_cols:
            audit_log.append(f"Trimmed leading/trailing whitespace in {trimmed_cols} text column(s).")

    if remove_duplicates:
        before = len(cleaned)
        cleaned = cleaned.drop_duplicates().reset_index(drop=True)
        removed = before - len(cleaned)
        audit_log.append(f"Removed {removed:,} duplicate row(s).")

    if missing_strategy == "drop_rows":
        before = len(cleaned)
        cleaned = cleaned.dropna().reset_index(drop=True)
        removed = before - len(cleaned)
        audit_log.append(f"Dropped {removed:,} row(s) containing missing values.")
    elif missing_strategy in {"fill_mean_mode", "fill_median_mode"}:
        use_median = missing_strategy == "fill_median_mode"
        filled_cols = 0
        for col in cleaned.columns:
            if not cleaned[col].isna().any():
                continue
            if pd.api.types.is_numeric_dtype(cleaned[col]) and not pd.api.types.is_bool_dtype(cleaned[col]):
                fill_val = cleaned[col].median() if use_median else cleaned[col].mean()
                if pd.notna(fill_val):
                    cleaned[col] = cleaned[col].fillna(round(float(fill_val), 4))
                    filled_cols += 1
            else:
                mode_vals = cleaned[col].mode(dropna=True)
                fill_val = mode_vals.iloc[0] if not mode_vals.empty else "Unknown"
                cleaned[col] = cleaned[col].fillna(fill_val)
                filled_cols += 1
        label = "median/mode" if use_median else "mean/mode"
        audit_log.append(f"Imputed missing values using {label} across {filled_cols} column(s).")
    elif missing_strategy == "fill_zero_unknown":
        filled_cols = 0
        for col in cleaned.columns:
            if not cleaned[col].isna().any():
                continue
            if pd.api.types.is_numeric_dtype(cleaned[col]) and not pd.api.types.is_bool_dtype(cleaned[col]):
                cleaned[col] = cleaned[col].fillna(0)
            else:
                cleaned[col] = cleaned[col].fillna("Unknown")
            filled_cols += 1
        audit_log.append(f"Filled missing values with 0 / 'Unknown' across {filled_cols} column(s).")
    elif missing_strategy == "fill_custom":
        filled_cols = 0
        for col in cleaned.columns:
            if not cleaned[col].isna().any():
                continue
            if pd.api.types.is_numeric_dtype(cleaned[col]) and not pd.api.types.is_bool_dtype(cleaned[col]):
                try:
                    numeric_fill: Any = float(custom_fill_value)
                except ValueError:
                    numeric_fill = 0.0
                cleaned[col] = cleaned[col].fillna(numeric_fill)
            else:
                cleaned[col] = cleaned[col].fillna(custom_fill_value or "Unknown")
            filled_cols += 1
        audit_log.append(f"Filled missing values with custom value across {filled_cols} column(s).")

    if parse_dates:
        converted = 0
        for col in cleaned.columns:
            if pd.api.types.is_object_dtype(cleaned[col]) or pd.api.types.is_string_dtype(cleaned[col]):
                non_null = cleaned[col].dropna().astype(str)
                if non_null.empty:
                    continue
                if non_null.head(30).str.contains(r"[-/:T]", regex=True).mean() >= 0.7:
                    parsed = pd.to_datetime(cleaned[col], errors="coerce", format="mixed")
                    if parsed.notna().mean() >= 0.8:
                        cleaned[col] = parsed
                        converted += 1
        if converted:
            audit_log.append(f"Parsed {converted} date/time column(s) into datetime dtype.")

    if not audit_log:
        audit_log.append("No cleaning modifications were applied; working copy matches original data.")

    return cleaned, audit_log


def export_dataframe_csv(df: pd.DataFrame) -> bytes:
    """Serialize DataFrame to UTF-8 with BOM CSV bytes for smooth Excel opening."""
    return df.to_csv(index=False).encode("utf-8-sig")


def export_dataframe_excel(df: pd.DataFrame, sheet_name: str = "Data") -> bytes:
    """Serialize DataFrame to Excel .xlsx bytes via OpenPyXL."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet_name[:31] or "Data")
    return buf.getvalue()


def export_dataframe_json(df: pd.DataFrame) -> bytes:
    """Serialize DataFrame to cleanly formatted JSON records bytes."""
    return df.to_json(orient="records", date_format="iso", indent=2).encode("utf-8")
