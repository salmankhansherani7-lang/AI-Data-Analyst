"""Safe dataset loading, encoding handling, validation, and metadata extraction."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from modules.config import LARGE_ROW_WARNING_THRESHOLD, SAMPLE_DATA_PATH
from modules.security import sanitize_column_names, validate_uploaded_file

CSV_ENCODINGS = ("utf-8", "utf-8-sig", "cp1252", "latin-1", "utf-16")


@dataclass
class DatasetLoadResult:
    """Result container returned by dataset loaders."""

    df: pd.DataFrame | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    sheet_names: list[str] = field(default_factory=list)
    selected_sheet: str | None = None
    encoding_used: str | None = None
    error: str | None = None

    @property
    def success(self) -> bool:
        return self.df is not None and self.error is None


def load_dataset_from_bytes(
    file_bytes: bytes,
    file_name: str,
    sheet_name: str | None = None,
) -> DatasetLoadResult:
    """Validate and parse CSV, XLSX, or XLS bytes into an immutable-ready DataFrame."""
    is_valid, message = validate_uploaded_file(file_name=file_name, file_bytes=file_bytes)
    if not is_valid:
        return DatasetLoadResult(error=message)

    ext = Path(file_name).suffix.lower()
    warnings: list[str] = []

    try:
        if ext == ".csv":
            df, encoding_used, csv_warnings = _read_csv_bytes(file_bytes)
            warnings.extend(csv_warnings)
            sheet_names: list[str] = []
            selected_sheet = None
        elif ext in (".xlsx", ".xls"):
            df, sheet_names, selected_sheet, excel_warnings = _read_excel_bytes(
                file_bytes=file_bytes,
                ext=ext,
                sheet_name=sheet_name,
            )
            warnings.extend(excel_warnings)
            encoding_used = None
        else:
            return DatasetLoadResult(error=f"Unsupported extension '{ext}'.")
    except ValueError as exc:
        return DatasetLoadResult(error=str(exc))
    except Exception as exc:
        return DatasetLoadResult(error=f"Unable to read '{file_name}': {exc}")

    if df is None or (df.empty and len(df.columns) == 0):
        return DatasetLoadResult(error="The uploaded dataset contains no columns or data.")

    if len(df) == 0:
        return DatasetLoadResult(error="The uploaded dataset has column headers but 0 data rows.")

    sanitized_cols, rename_map = sanitize_column_names(df.columns)
    if rename_map:
        df = df.copy()
        df.columns = sanitized_cols
        warnings.append(
            f"Normalized {len(rename_map)} unusual or duplicate column name(s) for safe analysis."
        )

    if len(df) > LARGE_ROW_WARNING_THRESHOLD:
        warnings.append(
            f"Large dataset detected ({len(df):,} rows). Previews are capped, and complex charts may sample rows."
        )
    if len(df.columns) > 150:
        warnings.append(
            f"Wide dataset detected ({len(df.columns)} columns). Correlation heatmaps may restrict displayed columns."
        )

    metadata = extract_metadata(
        df=df,
        file_name=file_name,
        file_size_bytes=len(file_bytes),
        encoding=encoding_used,
        selected_sheet=selected_sheet,
    )

    return DatasetLoadResult(
        df=df,
        metadata=metadata,
        warnings=warnings,
        sheet_names=sheet_names,
        selected_sheet=selected_sheet,
        encoding_used=encoding_used,
    )


def load_sample_dataset(sample_path: Path = SAMPLE_DATA_PATH) -> DatasetLoadResult:
    """Load the built-in sample sales dataset."""
    if not sample_path.exists():
        return DatasetLoadResult(error=f"Sample dataset was not found at '{sample_path}'.")
    file_bytes = sample_path.read_bytes()
    return load_dataset_from_bytes(file_bytes=file_bytes, file_name=sample_path.name)


def _read_csv_bytes(file_bytes: bytes) -> tuple[pd.DataFrame, str, list[str]]:
    warnings: list[str] = []
    last_error: Exception | None = None

    for encoding in CSV_ENCODINGS:
        try:
            decoded = file_bytes.decode(encoding)
        except UnicodeDecodeError as exc:
            last_error = exc
            continue

        if not decoded.strip():
            raise ValueError("The CSV file is empty or contains only whitespace.")

        delimiter = _detect_csv_delimiter(decoded)
        try:
            df = pd.read_csv(
                io.StringIO(decoded),
                sep=delimiter,
                on_bad_lines="warn",
                low_memory=False,
            )
            if len(df.columns) == 1 and delimiter != ",":
                fallback_df = pd.read_csv(io.StringIO(decoded), sep=",", low_memory=False)
                if len(fallback_df.columns) > 1:
                    df = fallback_df
            if encoding != "utf-8":
                warnings.append(f"Decoded CSV automatically using '{encoding}' encoding.")
            return df, encoding, warnings
        except pd.errors.EmptyDataError as exc:
            raise ValueError("The CSV file has no parseable columns or data.") from exc
        except Exception as exc:
            last_error = exc
            continue

    raise ValueError(f"Unable to decode CSV file with supported encodings ({last_error}).")


def _detect_csv_delimiter(text: str) -> str:
    sample = "\n".join(text.splitlines()[:15])
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        return dialect.delimiter
    except csv.Error:
        return ","


def _read_excel_bytes(
    file_bytes: bytes,
    ext: str,
    sheet_name: str | None = None,
) -> tuple[pd.DataFrame, list[str], str, list[str]]:
    warnings: list[str] = []
    engine = "openpyxl" if ext == ".xlsx" else "xlrd"

    try:
        excel_file = pd.ExcelFile(io.BytesIO(file_bytes), engine=engine)
    except ImportError as exc:
        raise ValueError(f"Excel support engine '{engine}' is not installed: {exc}") from exc
    except Exception as exc:
        raise ValueError(f"Could not open Excel workbook ({ext}): {exc}") from exc

    sheet_names = [str(s) for s in excel_file.sheet_names]
    if not sheet_names:
        raise ValueError("The Excel workbook contains no worksheets.")

    chosen_sheet = sheet_name if sheet_name in sheet_names else sheet_names[0]
    if len(sheet_names) > 1:
        warnings.append(
            f"Workbook has {len(sheet_names)} sheets. Currently inspecting '{chosen_sheet}'."
        )

    df = pd.read_excel(excel_file, sheet_name=chosen_sheet)
    # Drop completely empty unnamed artifact columns from Excel formatting if needed
    df = df.dropna(how="all")
    return df, sheet_names, chosen_sheet, warnings


def extract_metadata(
    df: pd.DataFrame,
    file_name: str,
    file_size_bytes: int = 0,
    encoding: str | None = None,
    selected_sheet: str | None = None,
) -> dict[str, Any]:
    """Compute structured dataset metadata without mutating df."""
    total_rows = int(len(df))
    total_columns = int(len(df.columns))
    total_cells = max(total_rows * total_columns, 1)
    total_missing = int(df.isna().sum().sum())
    missing_pct = round((total_missing / total_cells) * 100, 2)
    duplicate_rows = int(df.duplicated().sum())
    memory_mb = round(float(df.memory_usage(deep=True).sum()) / (1024 * 1024), 3)

    col_types = classify_column_types(df)

    schema: list[dict[str, Any]] = []
    for col in df.columns:
        col_str = str(col)
        series = df[col]
        missing_count = int(series.isna().sum())
        schema.append(
            {
                "Column": col_str,
                "Pandas Type": str(series.dtype),
                "Detected Role": _column_role(col_str, col_types),
                "Non-Null": int(series.notna().sum()),
                "Missing": missing_count,
                "Missing (%)": round((missing_count / max(total_rows, 1)) * 100, 2),
                "Unique Values": int(series.nunique(dropna=True)),
            }
        )

    return {
        "file_name": file_name,
        "file_size_kb": round(file_size_bytes / 1024, 2) if file_size_bytes else 0.0,
        "encoding": encoding,
        "selected_sheet": selected_sheet,
        "total_rows": total_rows,
        "total_columns": total_columns,
        "total_missing": total_missing,
        "missing_pct": missing_pct,
        "duplicate_rows": duplicate_rows,
        "memory_mb": memory_mb,
        "numeric_columns": col_types["numeric"],
        "categorical_columns": col_types["categorical"],
        "datetime_columns": col_types["datetime"],
        "boolean_columns": col_types["boolean"],
        "schema": schema,
    }


def classify_column_types(df: pd.DataFrame) -> dict[str, list[str]]:
    """Classify DataFrame columns into numeric, categorical, datetime, and boolean."""
    numeric: list[str] = []
    categorical: list[str] = []
    datetime_cols: list[str] = []
    boolean_cols: list[str] = []

    for col in df.columns:
        col_str = str(col)
        series = df[col]
        if pd.api.types.is_bool_dtype(series):
            boolean_cols.append(col_str)
        elif pd.api.types.is_datetime64_any_dtype(series):
            datetime_cols.append(col_str)
        elif pd.api.types.is_numeric_dtype(series):
            numeric.append(col_str)
        else:
            if _looks_like_datetime(series):
                datetime_cols.append(col_str)
            else:
                categorical.append(col_str)

    return {
        "numeric": numeric,
        "categorical": categorical,
        "datetime": datetime_cols,
        "boolean": boolean_cols,
    }


def _looks_like_datetime(series: pd.Series) -> bool:
    """Safely check if an object/string series represents parseable dates without mutating it."""
    non_null = series.dropna()
    if non_null.empty:
        return False
    sample = non_null.astype(str).head(30)
    # Require date/time separators so pure words or plain integers aren't misparsed
    has_date_syntax = sample.str.contains(r"[-/:T]", regex=True).mean() >= 0.7
    if not has_date_syntax:
        return False
    parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
    return float(parsed.notna().mean()) >= 0.8


def _column_role(col_name: str, col_types: dict[str, list[str]]) -> str:
    for role, cols in (
        ("Numeric", col_types["numeric"]),
        ("Datetime", col_types["datetime"]),
        ("Boolean", col_types["boolean"]),
        ("Categorical / Text", col_types["categorical"]),
    ):
        if col_name in cols:
            return role
    return "Other"
