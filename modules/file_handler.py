"""Universal dataset and document loading, encoding handling, OCR fallback, and metadata extraction."""

from __future__ import annotations

import csv
import io
import json
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from modules.config import DOCUMENT_EXTENSIONS, LARGE_ROW_WARNING_THRESHOLD, SAMPLE_DATA_PATH
from modules.security import sanitize_column_names, validate_uploaded_file

TEXT_ENCODINGS = ("utf-8", "utf-8-sig", "cp1252", "latin-1", "utf-16")


@dataclass
class DatasetLoadResult:
    """Result container returned by dataset and document loaders."""

    df: pd.DataFrame | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    document_info: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    sheet_names: list[str] = field(default_factory=list)
    selected_sheet: str | None = None
    encoding_used: str | None = None
    error: str | None = None

    @property
    def success(self) -> bool:
        has_df = self.df is not None and not self.df.empty
        has_doc = bool(self.document_info.get("is_document") and self.document_info.get("text"))
        return (has_df or has_doc) and self.error is None


def load_dataset_from_bytes(
    file_bytes: bytes,
    file_name: str,
    sheet_name: str | None = None,
) -> DatasetLoadResult:
    """Validate and parse CSV, TSV, XLSX, XLS, JSON, Parquet, XML, PDF, TXT, or DOCX bytes."""
    is_valid, message = validate_uploaded_file(file_name=file_name, file_bytes=file_bytes)
    if not is_valid:
        return DatasetLoadResult(error=message)

    ext = Path(file_name).suffix.lower()
    warnings: list[str] = []
    sheet_names: list[str] = []
    selected_sheet: str | None = None
    encoding_used: str | None = None
    document_info: dict[str, Any] = {"is_document": False}
    df: pd.DataFrame | None = None

    try:
        if ext in {".csv", ".tsv"}:
            df, encoding_used, csv_warnings = _read_delimited_bytes(
                file_bytes, default_sep="\t" if ext == ".tsv" else None
            )
            warnings.extend(csv_warnings)
        elif ext in {".xlsx", ".xls"}:
            df, sheet_names, selected_sheet, excel_warnings = _read_excel_bytes(
                file_bytes=file_bytes,
                ext=ext,
                sheet_name=sheet_name,
            )
            warnings.extend(excel_warnings)
        elif ext == ".json":
            df, encoding_used, json_warnings = _read_json_bytes(file_bytes)
            warnings.extend(json_warnings)
        elif ext == ".parquet":
            df = pd.read_parquet(io.BytesIO(file_bytes), engine="pyarrow")
        elif ext == ".xml":
            df, encoding_used, xml_warnings = _read_xml_bytes(file_bytes)
            warnings.extend(xml_warnings)
        elif ext == ".pdf":
            df, document_info, pdf_warnings = _read_pdf_bytes(file_bytes)
            warnings.extend(pdf_warnings)
        elif ext == ".docx":
            df, document_info, docx_warnings = _read_docx_bytes(file_bytes)
            warnings.extend(docx_warnings)
        elif ext == ".txt":
            df, document_info, encoding_used, txt_warnings = _read_txt_bytes(file_bytes)
            warnings.extend(txt_warnings)
        else:
            return DatasetLoadResult(error=f"Unsupported extension '{ext}'.")
    except ValueError as exc:
        return DatasetLoadResult(error=str(exc))
    except Exception as exc:
        return DatasetLoadResult(error=f"Unable to read '{file_name}': {exc}")

    # Validate parsed content
    if ext in DOCUMENT_EXTENSIONS:
        has_text = bool(document_info.get("text", "").strip())
        has_table = df is not None and not df.empty
        if not has_text and not has_table:
            return DatasetLoadResult(error=f"No readable text or tables could be extracted from '{file_name}'.")
        # If no tables were extracted, synthesize a line/section preview DataFrame so preview & tables work cleanly
        if df is None or df.empty:
            lines = [ln.strip() for ln in document_info.get("text", "").splitlines() if ln.strip()]
            df = pd.DataFrame(
                [{"Line_No": idx + 1, "Content": line} for idx, line in enumerate(lines[:2000])]
            )
            warnings.append("Document parsed as searchable text lines (no embedded structured table found).")
    else:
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

    # Flatten unhashable nested dicts/lists inside JSON/Parquet columns into readable strings
    for col in df.columns:
        if df[col].dtype == object:
            sample = df[col].dropna().head(20)
            if any(isinstance(v, (dict, list, set)) for v in sample):
                df[col] = df[col].apply(
                    lambda v: json.dumps(v, default=str) if isinstance(v, (dict, list, set)) else v
                )

    if len(df) > LARGE_ROW_WARNING_THRESHOLD:
        warnings.append(
            f"Large dataset detected ({len(df):,} rows). Previews are paginated, and scatter plots sample up to 10,000 points."
        )
    if len(df.columns) > 150:
        warnings.append(
            f"Wide dataset detected ({len(df.columns)} columns). Correlation heatmaps cap at 25 numeric columns."
        )

    metadata = extract_metadata(
        df=df,
        file_name=file_name,
        file_size_bytes=len(file_bytes),
        encoding=encoding_used,
        selected_sheet=selected_sheet,
        is_document=bool(document_info.get("is_document")),
        document_info=document_info,
    )

    return DatasetLoadResult(
        df=df,
        metadata=metadata,
        document_info=document_info,
        warnings=warnings,
        sheet_names=sheet_names,
        selected_sheet=selected_sheet,
        encoding_used=encoding_used,
    )


def load_sample_dataset(sample_path: Path = SAMPLE_DATA_PATH) -> DatasetLoadResult:
    """Load the built-in sample sales dataset only when explicitly requested by user."""
    if not sample_path.exists():
        return DatasetLoadResult(error=f"Sample dataset was not found at '{sample_path}'.")
    file_bytes = sample_path.read_bytes()
    return load_dataset_from_bytes(file_bytes=file_bytes, file_name=sample_path.name)


def _decode_text_bytes(file_bytes: bytes) -> tuple[str, str]:
    last_error: Exception | None = None
    for encoding in TEXT_ENCODINGS:
        try:
            return file_bytes.decode(encoding), encoding
        except UnicodeDecodeError as exc:
            last_error = exc
            continue
    raise ValueError(f"Unable to decode file with supported encodings ({last_error}).")


def _read_delimited_bytes(
    file_bytes: bytes, default_sep: str | None = None
) -> tuple[pd.DataFrame, str, list[str]]:
    warnings: list[str] = []
    last_error: Exception | None = None

    for encoding in TEXT_ENCODINGS:
        try:
            decoded = file_bytes.decode(encoding)
        except UnicodeDecodeError as exc:
            last_error = exc
            continue

        if not decoded.strip():
            raise ValueError("The file is empty or contains only whitespace.")

        delimiter = default_sep or _detect_csv_delimiter(decoded)
        try:
            df = pd.read_csv(
                io.StringIO(decoded),
                sep=delimiter,
                on_bad_lines="warn",
                low_memory=False,
            )
            if len(df.columns) == 1 and delimiter != "," and default_sep is None:
                fallback_df = pd.read_csv(io.StringIO(decoded), sep=",", low_memory=False)
                if len(fallback_df.columns) > 1:
                    df = fallback_df
            if encoding != "utf-8":
                warnings.append(f"Decoded file automatically using '{encoding}' encoding.")
            return df, encoding, warnings
        except pd.errors.EmptyDataError as exc:
            raise ValueError("The delimited file has no parseable columns or data.") from exc
        except Exception as exc:
            last_error = exc
            continue

    raise ValueError(f"Unable to parse delimited text file ({last_error}).")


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
    df = df.dropna(how="all")
    return df, sheet_names, chosen_sheet, warnings


def _read_json_bytes(file_bytes: bytes) -> tuple[pd.DataFrame, str, list[str]]:
    decoded, encoding = _decode_text_bytes(file_bytes)
    stripped = decoded.strip()
    if not stripped:
        raise ValueError("The JSON file is empty.")

    warnings: list[str] = []
    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError:
        # Try JSON Lines (NDJSON)
        try:
            df = pd.read_json(io.StringIO(stripped), lines=True)
            warnings.append("Parsed newline-delimited JSON (JSONL).")
            return df, encoding, warnings
        except Exception as exc:
            raise ValueError(f"Invalid JSON structure: {exc}") from exc

    if isinstance(parsed, list):
        df = pd.json_normalize(parsed)
    elif isinstance(parsed, dict):
        # Check common wrapper keys holding record arrays
        list_key = next(
            (k for k in ("data", "records", "items", "rows", "results") if isinstance(parsed.get(k), list)),
            None,
        )
        if list_key:
            df = pd.json_normalize(parsed[list_key])
            warnings.append(f"Extracted tabular records from top-level JSON key '{list_key}'.")
        elif any(isinstance(v, list) for v in parsed.values()):
            first_list_key = next(k for k, v in parsed.items() if isinstance(v, list))
            df = pd.json_normalize(parsed[first_list_key])
            warnings.append(f"Extracted tabular records from JSON key '{first_list_key}'.")
        else:
            df = pd.json_normalize([parsed])
    else:
        raise ValueError("JSON root must be an object or array of objects.")

    return df, encoding, warnings


def _read_xml_bytes(file_bytes: bytes) -> tuple[pd.DataFrame, str, list[str]]:
    decoded, encoding = _decode_text_bytes(file_bytes)
    if not decoded.strip():
        raise ValueError("The XML file is empty.")

    try:
        root = ET.fromstring(decoded)
    except ET.ParseError as exc:
        raise ValueError(f"Invalid XML syntax: {exc}") from exc

    rows: list[dict[str, Any]] = []
    for child in root:
        if len(child) > 0:
            row: dict[str, Any] = dict(child.attrib)
            for sub in child:
                row[sub.tag] = (sub.text or "").strip()
            rows.append(row)
        else:
            row = dict(child.attrib)
            row[child.tag] = (child.text or "").strip()
            rows.append(row)

    if not rows:
        raise ValueError("No record elements found inside XML root.")

    df = pd.DataFrame(rows)
    for col in df.columns:
        converted = pd.to_numeric(df[col], errors="coerce")
        if converted.notna().sum() >= max(1, int(len(df) * 0.8)) and df[col].replace("", pd.NA).notna().sum() > 0:
            df[col] = converted

    return df, encoding, ["Parsed XML records into tabular columns."]


def _read_pdf_bytes(file_bytes: bytes) -> tuple[pd.DataFrame | None, dict[str, Any], list[str]]:
    from pypdf import PdfReader
    import pdfplumber

    warnings: list[str] = []
    pages_text: list[str] = []
    extracted_tables: list[pd.DataFrame] = []
    ocr_used = False

    reader = PdfReader(io.BytesIO(file_bytes))
    page_count = len(reader.pages)
    for page in reader.pages:
        txt = (page.extract_text() or "").strip()
        if txt:
            pages_text.append(txt)

    # Extract tables with pdfplumber
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages[:25]:
                for tbl in page.extract_tables() or []:
                    cleaned_rows = [
                        [str(cell).strip() if cell is not None else "" for cell in row]
                        for row in tbl
                        if any(cell is not None and str(cell).strip() for cell in row)
                    ]
                    if len(cleaned_rows) >= 2:
                        header = cleaned_rows[0]
                        body = cleaned_rows[1:]
                        t_df = pd.DataFrame(body, columns=header)
                        extracted_tables.append(t_df)
    except Exception as exc:
        warnings.append(f"PDF table extraction note: {exc}")

    full_text = "\n\n".join(pages_text).strip()

    # Scanned PDF OCR fallback via pypdfium2 + rapidocr_onnxruntime
    if len(full_text) < 40 and page_count > 0:
        ocr_text = _run_pdf_ocr(file_bytes, max_pages=min(page_count, 10))
        if ocr_text.strip():
            full_text = ocr_text.strip()
            ocr_used = True
            warnings.append(f"Scanned PDF detected — extracted text via OCR across up to {min(page_count, 10)} page(s).")

    combined_df = _coerce_numeric_columns(extracted_tables[0]) if extracted_tables else None
    if len(extracted_tables) > 1:
        warnings.append(f"Extracted {len(extracted_tables)} tables from PDF; loaded largest/first table into grid.")

    chunks = _chunk_text(full_text, chunk_size=1200)
    doc_info = {
        "is_document": True,
        "doc_type": "PDF",
        "page_count": page_count,
        "word_count": len(full_text.split()),
        "table_count": len(extracted_tables),
        "ocr_used": ocr_used,
        "text": full_text,
        "chunks": chunks,
    }
    return combined_df, doc_info, warnings


def _run_pdf_ocr(file_bytes: bytes, max_pages: int = 8) -> str:
    try:
        import numpy as np
        import pypdfium2 as pdfium
        from rapidocr_onnxruntime import RapidOCR

        ocr_engine = RapidOCR()
        pdf_doc = pdfium.PdfDocument(file_bytes)
        texts: list[str] = []
        for page_idx in range(min(len(pdf_doc), max_pages)):
            page = pdf_doc[page_idx]
            bitmap = page.render(scale=2.0)
            pil_img = bitmap.to_pil()
            result, _ = ocr_engine(np.array(pil_img))
            if result:
                page_lines = [item[1] for item in result if len(item) >= 2 and item[1]]
                if page_lines:
                    texts.append(f"[Page {page_idx + 1}]\n" + "\n".join(page_lines))
        return "\n\n".join(texts)
    except Exception:
        return ""


def _read_docx_bytes(file_bytes: bytes) -> tuple[pd.DataFrame | None, dict[str, Any], list[str]]:
    from docx import Document

    doc = Document(io.BytesIO(file_bytes))
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
    tables: list[pd.DataFrame] = []
    for tbl in doc.tables:
        rows = [[cell.text.strip() for cell in row.cells] for row in tbl.rows]
        if len(rows) >= 2:
            tables.append(pd.DataFrame(rows[1:], columns=rows[0]))

    full_text = "\n".join(paragraphs)
    if tables:
        table_text = "\n\n".join(t.to_string(index=False) for t in tables[:3])
        full_text = (full_text + "\n\n" + table_text).strip()

    combined_df = _coerce_numeric_columns(tables[0]) if tables else None
    warnings = []
    if tables:
        warnings.append(f"Extracted {len(tables)} table(s) from Word document.")

    doc_info = {
        "is_document": True,
        "doc_type": "DOCX",
        "page_count": max(1, len(paragraphs) // 25),
        "word_count": len(full_text.split()),
        "table_count": len(tables),
        "ocr_used": False,
        "text": full_text,
        "chunks": _chunk_text(full_text, chunk_size=1200),
    }
    return combined_df, doc_info, warnings


def _read_txt_bytes(file_bytes: bytes) -> tuple[pd.DataFrame | None, dict[str, Any], str, list[str]]:
    decoded, encoding = _decode_text_bytes(file_bytes)
    text = decoded.strip()
    if not text:
        raise ValueError("The text file is empty.")

    warnings: list[str] = []
    maybe_df: pd.DataFrame | None = None
    # Check if txt actually holds structured CSV/TSV data
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if len(lines) >= 2:
        first_line = lines[0]
        for delim in (",", "\t", ";", "|"):
            if delim in first_line:
                try:
                    candidate = pd.read_csv(io.StringIO(text), sep=delim)
                    if len(candidate.columns) >= 2 and len(candidate) >= 1:
                        maybe_df = candidate
                        warnings.append(f"Detected structured '{delim}'-delimited table inside TXT file.")
                        break
                except Exception:
                    pass

    doc_info = {
        "is_document": True,
        "doc_type": "TXT",
        "page_count": max(1, len(lines) // 45),
        "word_count": len(text.split()),
        "table_count": 1 if maybe_df is not None else 0,
        "ocr_used": False,
        "text": text,
        "chunks": _chunk_text(text, chunk_size=1200),
    }
    return maybe_df, doc_info, encoding, warnings


def _coerce_numeric_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in out.columns:
        cleaned = out[col].astype(str).str.replace(r"[$,%]", "", regex=True).str.strip()
        converted = pd.to_numeric(cleaned, errors="coerce")
        non_empty = out[col].replace("", pd.NA).notna().sum()
        if non_empty > 0 and converted.notna().sum() >= max(1, int(non_empty * 0.8)):
            out[col] = converted
    return out


def _chunk_text(text: str, chunk_size: int = 1200) -> list[str]:
    if not text:
        return []
    return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)][:30]


def extract_metadata(
    df: pd.DataFrame,
    file_name: str,
    file_size_bytes: int = 0,
    encoding: str | None = None,
    selected_sheet: str | None = None,
    is_document: bool = False,
    document_info: dict[str, Any] | None = None,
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

    ext = Path(file_name).suffix.lower().lstrip(".").upper() or "FILE"
    return {
        "file_name": file_name,
        "file_format": ext,
        "file_size_bytes": int(file_size_bytes),
        "file_size_kb": round(file_size_bytes / 1024, 2) if file_size_bytes else 0.0,
        "encoding": encoding,
        "selected_sheet": selected_sheet,
        "is_document": is_document,
        "word_count": (document_info or {}).get("word_count", 0),
        "page_count": (document_info or {}).get("page_count", 0),
        "ocr_used": (document_info or {}).get("ocr_used", False),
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
