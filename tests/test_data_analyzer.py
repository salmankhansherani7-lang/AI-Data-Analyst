"""Unit tests for data_analyzer module."""

from __future__ import annotations

import pandas as pd

from modules.data_analyzer import (
    compute_automated_findings,
    compute_categorical_summary,
    compute_correlation_matrix,
    compute_distribution_analysis,
    compute_duplicate_analysis,
    compute_missing_analysis,
    compute_numeric_summary,
    compute_overview_metrics,
    detect_outliers_iqr,
    run_safe_analytical_query,
)


def test_numeric_and_categorical_summaries():
    df = pd.DataFrame(
        {
            "Product": ["Alpha", "Beta", "Alpha", "Gamma", "Alpha"],
            "Sales": [100.0, 200.0, 100.0, 400.0, None],
            "Active": [True, False, True, True, False],
        }
    )
    overview = compute_overview_metrics(df)
    assert overview["total_rows"] == 5
    assert overview["total_columns"] == 3
    assert overview["total_missing"] == 1
    assert overview["numeric_count"] == 1  # Boolean excluded from numeric

    num_df = compute_numeric_summary(df)
    assert len(num_df) == 1
    row = num_df.iloc[0]
    assert row["Sum"] == 800.0
    assert row["Mean"] == 200.0
    assert row["Median"] == 150.0
    assert row["Min"] == 100.0
    assert row["Max"] == 400.0

    cat_df = compute_categorical_summary(df)
    assert not cat_df.empty
    prod_row = cat_df[cat_df["Column"] == "Product"].iloc[0]
    assert prod_row["Top Value"] == "Alpha"
    assert prod_row["Top Frequency"] == 3


def test_text_only_dataset_handling():
    df = pd.DataFrame(
        {
            "Name": ["Alice", "Bob", "Alice", None],
            "Department": ["Sales", "Engineering", "Sales", "HR"],
        }
    )
    assert compute_numeric_summary(df).empty
    corr, pairs = compute_correlation_matrix(df)
    assert corr.empty and pairs == []
    assert detect_outliers_iqr(df).empty
    assert compute_distribution_analysis(df).empty

    findings = compute_automated_findings(df)
    assert any(f["category"] == "Data Quality" for f in findings)


def test_correlations_and_iqr_outliers():
    df = pd.DataFrame(
        {
            "X": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
            "Y": [2, 4, 6, 8, 10, 12, 14, 16, 18, 200],  # 200 is an outlier
        }
    )
    corr, pairs = compute_correlation_matrix(df)
    assert not corr.empty
    assert len(pairs) == 1
    assert pairs[0]["correlation"] > 0.5

    outliers = detect_outliers_iqr(df)
    y_row = outliers[outliers["Column"] == "Y"].iloc[0]
    assert y_row["Outlier Count"] >= 1
    assert y_row["Max Outlier"] == 200.0


def test_missing_duplicates_and_safe_analytical_query():
    df = pd.DataFrame(
        {
            "Order_Date": ["2025-01-10", "2025-01-15", "2025-02-12", "2025-02-12"],
            "Product": ["Widget", "Gadget", "Widget", "Widget"],
            "Profit": [50.0, 120.0, 80.0, 80.0],
        }
    )
    missing = compute_missing_analysis(df)
    assert int(missing["Missing Values"].sum()) == 0

    dup_info = compute_duplicate_analysis(df)
    assert dup_info["duplicate_count"] == 1

    facts = run_safe_analytical_query(df, "Which product has the highest profit and monthly trend?")
    assert facts["numeric_aggregates"]["Profit"]["sum"] == 330.0
    assert "Profit by Product" in facts["grouped_breakdowns"]
    assert len(facts["trends"]) == 1
