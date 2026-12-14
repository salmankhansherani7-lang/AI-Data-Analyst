"""Unit tests for file_handler and security file validation."""

from __future__ import annotations

import io
import pandas as pd

from modules.config import MAX_FILE_SIZE_BYTES
from modules.file_handler import load_dataset_from_bytes, load_sample_dataset
from modules.security import sanitize_column_names, validate_uploaded_file


def test_valid_csv_utf8_and_cp1252():
    csv_utf8 = "Product,Sales,Profit\nAlpha,100,40\nBeta,250,90\n".encode("utf-8")
    res = load_dataset_from_bytes(csv_utf8, "sales.csv")
    assert res.success
    assert res.df is not None
    assert len(res.df) == 2
    assert res.metadata["numeric_columns"] == ["Sales", "Profit"]

    # Semicolon + CP1252 accented character
    csv_cp1252 = "City;Revenue\nSão Paulo;1200\nMünchen;950\n".encode("cp1252")
    res2 = load_dataset_from_bytes(csv_cp1252, "cities.csv")
    assert res2.success
    assert res2.df is not None
    assert list(res2.df.columns) == ["City", "Revenue"]
    assert len(res2.df) == 2


def test_valid_excel_xlsx_and_multisheet():
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        pd.DataFrame({"Item": ["A", "B"], "Cost": [10, 20]}).to_excel(writer, sheet_name="Sheet1", index=False)
        pd.DataFrame({"Dept": ["HR"], "Budget": [5000]}).to_excel(writer, sheet_name="Summary", index=False)

    res = load_dataset_from_bytes(buf.getvalue(), "workbook.xlsx")
    assert res.success
    assert res.sheet_names == ["Sheet1", "Summary"]
    assert res.selected_sheet == "Sheet1"

    res_sheet2 = load_dataset_from_bytes(buf.getvalue(), "workbook.xlsx", sheet_name="Summary")
    assert res_sheet2.success
    assert res_sheet2.selected_sheet == "Summary"
    assert list(res_sheet2.df.columns) == ["Dept", "Budget"]


def test_empty_and_header_only_files():
    empty_res = load_dataset_from_bytes(b"", "empty.csv")
    assert not empty_res.success
    assert "empty" in (empty_res.error or "").lower()

    whitespace_res = load_dataset_from_bytes(b"   \n  \n", "blank.csv")
    assert not whitespace_res.success

    header_only = load_dataset_from_bytes(b"ColA,ColB,ColC\n", "headers_only.csv")
    assert not header_only.success
    assert "0 data rows" in (header_only.error or "").lower()


def test_invalid_formats_and_spoofed_signatures():
    ok, msg = validate_uploaded_file("script.exe", b"MZ\x90\x00")
    assert not ok
    assert "unsupported" in msg.lower()

    # Spoofed .xlsx that is actually plain text
    spoof_xlsx = load_dataset_from_bytes(b"not a zip workbook", "fake.xlsx")
    assert not spoof_xlsx.success
    assert "signature" in (spoof_xlsx.error or "").lower()

    # Spoofed .xls
    spoof_xls = load_dataset_from_bytes(b"plain text", "fake.xls")
    assert not spoof_xls.success
    assert "signature" in (spoof_xls.error or "").lower()

    # Binary bytes in .csv
    bin_csv = load_dataset_from_bytes(b"\x00\x01\x02\x03\x00\x00", "binary.csv")
    assert not bin_csv.success


def test_oversized_file_guard():
    ok, msg = validate_uploaded_file("huge.csv", b"a,b\n1,2\n", max_size_bytes=5)
    assert not ok
    assert "exceeds" in msg.lower()
    assert MAX_FILE_SIZE_BYTES > 0


def test_unusual_and_duplicate_column_names():
    cols, rename_map = sanitize_column_names(["Sales", "Sales", "  ", "Unnamed: 3", "Line\nBreak"])
    assert cols == ["Sales", "Sales_2", "column_3", "column_4", "Line Break"]
    assert len(rename_map) >= 4

    csv_weird = b"A,A,,Unnamed: 3,Profit ($)\n1,2,3,4,5\n6,7,8,9,10\n"
    res = load_dataset_from_bytes(csv_weird, "weird_cols.csv")
    assert res.success
    assert res.df is not None
    assert len(set(res.df.columns)) == 5


def test_large_dataset_warning():
    df_large = pd.DataFrame({"x": range(105_000), "y": range(105_000)})
    csv_bytes = df_large.to_csv(index=False).encode("utf-8")
    res = load_dataset_from_bytes(csv_bytes, "large.csv")
    assert res.success
    assert any("large dataset" in w.lower() for w in res.warnings)


def test_sample_dataset_loads_cleanly():
    res = load_sample_dataset()
    assert res.success
    assert res.df is not None
    assert len(res.df) > 100
    assert "Sales" in res.df.columns
    assert "Profit" in res.df.columns
