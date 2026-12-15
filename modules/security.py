"""Security, file validation, column sanitization, and AI privacy helpers."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

import pandas as pd

from modules.config import MAX_FILE_SIZE_BYTES, MAX_FILE_SIZE_MB, SUPPORTED_EXTENSIONS

SENSITIVE_COLUMN_KEYWORDS = (
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "ssn",
    "social_security",
    "credit_card",
    "card_number",
    "cvv",
    "iban",
    "bank_account",
    "routing_number",
    "passport",
    "national_id",
    "license_no",
    "email",
    "e-mail",
    "phone",
    "mobile",
    "telephone",
    "home_address",
    "street_address",
    "ip_address",
    "dob",
    "birth_date",
    "salary",
)

EMAIL_REGEX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_REGEX = re.compile(r"(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}")
CARD_REGEX = re.compile(r"\b(?:\d[ -]*?){13,16}\b")

CODE_INJECTION_PATTERNS = (
    re.compile(r"\b(__import__|eval|exec|subprocess|os\.system|open\s*\()\b", re.IGNORECASE),
    re.compile(r"\b(DROP\s+TABLE|DELETE\s+FROM|ALTER\s+TABLE|TRUNCATE\s+TABLE)\b", re.IGNORECASE),
)


def validate_uploaded_file(
    file_name: str,
    file_bytes: bytes,
    max_size_bytes: int = MAX_FILE_SIZE_BYTES,
) -> tuple[bool, str]:
    """Validate uploaded filename, extension, size, and binary file signatures."""
    if not file_name or not file_name.strip():
        return False, "No file name was provided."

    ext = Path(file_name.strip()).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        supported_text = ", ".join(ext_item.upper().lstrip(".") for ext_item in SUPPORTED_EXTENSIONS)
        return False, f"Unsupported file format '{ext or 'unknown'}'. Supported formats: {supported_text}."

    if file_bytes is None or len(file_bytes) == 0:
        return False, "The uploaded file is empty (0 bytes)."

    if len(file_bytes) > max_size_bytes:
        size_mb = len(file_bytes) / (1024 * 1024)
        return (
            False,
            f"File size ({size_mb:.2f} MB) exceeds the maximum allowed limit of {MAX_FILE_SIZE_MB} MB.",
        )

    if ext in {".xlsx", ".docx"}:
        if not (file_bytes.startswith(b"PK\x03\x04") or file_bytes.startswith(b"PK\x05\x06")):
            return False, f"Invalid {ext} file signature. Please upload a valid Office Open XML file."
    elif ext == ".xls":
        if not file_bytes.startswith(b"\xd0\xcf\x11\xe0"):
            return (
                False,
                "Invalid .xls file signature. Ensure the file is a valid binary Excel 97-2003 workbook or save it as .xlsx/.csv.",
            )
    elif ext == ".pdf":
        if b"%PDF-" not in file_bytes[:1024]:
            return False, "Invalid .pdf file signature. Please upload a valid PDF document."
    elif ext == ".parquet":
        if not (file_bytes.startswith(b"PAR1") or file_bytes.endswith(b"PAR1")):
            return False, "Invalid .parquet file signature. Please upload a valid Apache Parquet file."
    elif ext in {".csv", ".tsv", ".json", ".txt", ".xml"}:
        is_utf16 = file_bytes.startswith(b"\xff\xfe") or file_bytes.startswith(b"\xfe\xff")
        if not is_utf16 and b"\x00" in file_bytes[:4096]:
            return False, f"The uploaded {ext} file appears to contain binary data rather than text."

    return True, "Valid file."


def sanitize_column_names(columns: Iterable[object]) -> tuple[list[str], dict[str, str]]:
    """Normalize unusual, blank, control-char, or duplicate column names cleanly."""
    seen: dict[str, int] = {}
    sanitized: list[str] = []
    rename_map: dict[str, str] = {}

    for idx, raw_col in enumerate(columns, start=1):
        raw_str = "" if raw_col is None else str(raw_col)
        cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", raw_str).strip()
        if not cleaned or cleaned.lower().startswith("unnamed:"):
            cleaned = f"column_{idx}"

        base = cleaned
        if base in seen:
            seen[base] += 1
            unique_name = f"{base}_{seen[base]}"
            while unique_name in seen:
                seen[base] += 1
                unique_name = f"{base}_{seen[base]}"
            seen[unique_name] = 1
        else:
            unique_name = base
            seen[unique_name] = 1

        sanitized.append(unique_name)
        if unique_name != raw_str:
            rename_map[raw_str] = unique_name

    return sanitized, rename_map


def detect_sensitive_columns(df: pd.DataFrame) -> list[dict[str, str]]:
    """Detect columns that likely contain PII or sensitive fields."""
    findings: list[dict[str, str]] = []
    if df is None or df.empty:
        return findings

    for col in df.columns:
        col_str = str(col)
        normalized = re.sub(r"[^a-z0-9]+", "_", col_str.lower()).strip("_")

        matched_kw = next((kw for kw in SENSITIVE_COLUMN_KEYWORDS if kw in normalized), None)
        if matched_kw:
            findings.append(
                {
                    "column": col_str,
                    "reason": f"Column name matches sensitive keyword '{matched_kw}'",
                }
            )
            continue

        if pd.api.types.is_object_dtype(df[col]) or pd.api.types.is_string_dtype(df[col]):
            sample_vals = df[col].dropna().astype(str).head(25).tolist()
            if any(EMAIL_REGEX.search(v) for v in sample_vals):
                findings.append({"column": col_str, "reason": "Contains email address patterns"})
            elif any(CARD_REGEX.search(v) for v in sample_vals):
                findings.append({"column": col_str, "reason": "Contains payment card number patterns"})
            elif any(PHONE_REGEX.search(v) for v in sample_vals):
                findings.append({"column": col_str, "reason": "Contains phone number patterns"})

    return findings


def redact_sensitive_columns(df: pd.DataFrame, sensitive_columns: Iterable[str]) -> pd.DataFrame:
    """Return a copy of df with sensitive columns redacted for external AI prompts."""
    safe_df = df.copy()
    sensitive_set = {str(col) for col in sensitive_columns}
    for col in safe_df.columns:
        if str(col) in sensitive_set:
            safe_df[col] = "[REDACTED]"
    return safe_df


def sanitize_user_prompt(text: str, max_length: int = 1600) -> str:
    """Clean control characters and bound length for user questions."""
    if not text:
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", str(text))
    return cleaned.strip()[:max_length]


def contains_code_execution_attempt(query: str) -> bool:
    """Detect obvious attempts to inject arbitrary Python or destructive SQL commands."""
    if not query:
        return False
    return any(pattern.search(query) for pattern in CODE_INJECTION_PATTERNS)


def redact_secrets_from_text(text: str) -> str:
    """Mask common API key formats from logs or UI error messages."""
    if not text:
        return ""
    masked = re.sub(r"AIza[0-9A-Za-z\-_]{20,}", "[REDACTED_API_KEY]", text)
    masked = re.sub(r"AQ\.[0-9A-Za-z\-_]{20,}", "[REDACTED_API_KEY]", masked)
    masked = re.sub(r"sk-[0-9A-Za-z\-_]{16,}", "[REDACTED_API_KEY]", masked)
    return masked
