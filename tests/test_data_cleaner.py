"""Unit tests for non-destructive data_cleaner module."""

from __future__ import annotations

import pandas as pd

from modules.data_cleaner import (
    apply_cleaning_operations,
    export_dataframe_csv,
    get_cleaning_recommendations,
)


def test_original_dataframe_never_mutated():
    original = pd.DataFrame(
        {
            "Name": [" Alice ", " Bob", " Alice ", None],
            "Score": [10.0, 20.0, 10.0, None],
            "EmptyCol": [None, None, None, None],
        }
    )
    snapshot = original.copy()

    recs = get_cleaning_recommendations(original)
    assert len(recs) >= 2

    cleaned, audit = apply_cleaning_operations(
        original,
        remove_duplicates=True,
        missing_strategy="fill_median_mode",
        trim_whitespace=True,
        drop_empty_columns=True,
    )

    # Original must remain completely unchanged
    pd.testing.assert_frame_equal(original, snapshot)

    assert "EmptyCol" not in cleaned.columns
    assert int(cleaned.isna().sum().sum()) == 0
    assert len(cleaned) == 3  # 1 exact duplicate after trimming (' Alice ' -> 'Alice') removed
    assert len(audit) >= 3


def test_drop_rows_and_csv_export():
    df = pd.DataFrame({"A": [1, None, 3], "B": ["x", "y", "z"]})
    cleaned, _ = apply_cleaning_operations(df, missing_strategy="drop_rows")
    assert len(cleaned) == 2

    csv_bytes = export_dataframe_csv(cleaned)
    assert csv_bytes.startswith(b"\xef\xbb\xbf")  # UTF-8 BOM for Excel
    assert b"1.0,x" in csv_bytes
