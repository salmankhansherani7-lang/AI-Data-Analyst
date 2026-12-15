"""Tests for Visualization Studio UI controls, date granularity, sorting, markers, and topbar CSS."""

from __future__ import annotations

import pickle
import tempfile
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from backend import database as db
import modules.ui_theme as ui_mod
from modules.visualization import (
    DATE_GRANULARITIES,
    SORT_OPTIONS,
    build_plotly_chart,
    extract_chart_dataframe,
    render_chart_image_bytes,
)


def _sample_time_df() -> pd.DataFrame:
    dates = pd.date_range("2026-01-01", periods=120, freq="D")
    return pd.DataFrame(
        {
            "Order Date": dates.strftime("%Y-%m-%d"),
            "Category": ["Electronics" if i % 2 == 0 else "Furniture" for i in range(120)],
            "Quantity": [(i % 9) + 1 for i in range(120)],
            "Sales": [100.0 + (i * 5) for i in range(120)],
        }
    )


def test_date_aggregation_granularities_and_chronological_order():
    df = _sample_time_df()
    # Shuffle rows to ensure chronological sorting is enforced regardless of input order
    shuffled = df.sample(frac=1.0, random_state=7).reset_index(drop=True)

    expected_counts = {
        "daily": 120,
        "weekly": int(pd.to_datetime(df["Order Date"]).dt.to_period("W").nunique()),
        "monthly": 4,   # Jan, Feb, Mar, Apr 2026
        "quarterly": 2, # 2026 Q1, 2026 Q2
        "yearly": 1,    # 2026
    }

    for gran, exp_len in expected_counts.items():
        chart_df = extract_chart_dataframe(
            shuffled, "Line Chart", x_col="Order Date", y_col="Quantity",
            aggregation="sum", date_granularity=gran,
        )
        assert len(chart_df) == exp_len, f"{gran} expected {exp_len} buckets, got {len(chart_df)}"
        fig, err = build_plotly_chart(
            shuffled, "Line Chart", x_col="Order Date", y_col="Quantity",
            aggregation="sum", date_granularity=gran, show_markers=(gran != "daily"), height=430,
        )
        assert err is None and fig is not None
        assert fig.layout.height == 430
        if gran == "quarterly":
            assert list(chart_df["Order Date"]) == ["2026 Q1", "2026 Q2"]

        # Verify PNG & SVG exports honor date_granularity & show_markers cleanly
        png = render_chart_image_bytes(
            shuffled, "Line Chart", x_col="Order Date", y_col="Quantity",
            date_granularity=gran, show_markers=False, fmt="png",
        )
        svg = render_chart_image_bytes(
            shuffled, "Line Chart", x_col="Order Date", y_col="Quantity",
            date_granularity=gran, show_markers=True, fmt="svg",
        )
        assert png.startswith(b"\x89PNG")
        assert b"<svg" in svg[:256]

    assert "monthly" in DATE_GRANULARITIES
    assert "value_desc" in SORT_OPTIONS


def test_sorting_and_markers_controls():
    df = pd.DataFrame(
        {
            "City": ["Karachi", "Lahore", "Islamabad"],
            "Sales": [500.0, 1200.0, 300.0],
        }
    )
    asc_df = extract_chart_dataframe(df, "Bar Chart", x_col="City", y_col="Sales", sort_by="value_asc")
    assert list(asc_df["City"]) == ["Islamabad", "Karachi", "Lahore"]

    alpha_df = extract_chart_dataframe(df, "Bar Chart", x_col="City", y_col="Sales", sort_by="label_desc")
    assert list(alpha_df["City"]) == ["Lahore", "Karachi", "Islamabad"]

    fig_no_markers, err = build_plotly_chart(
        df, "Line Chart", x_col="City", y_col="Sales", show_markers=False, sort_by="label_asc"
    )
    assert err is None
    assert fig_no_markers.data[0].mode == "lines"

    fig_with_markers, err2 = build_plotly_chart(
        df, "Line Chart", x_col="City", y_col="Sales", show_markers=True, sort_by="label_asc"
    )
    assert err2 is None
    assert "markers" in fig_with_markers.data[0].mode


def test_visualization_studio_ui_controls_and_topbar_css(monkeypatch):
    # Verify topbar clearance CSS prevents stHeader clipping
    theme_src = Path("modules/ui_theme.py").read_text(encoding="utf-8")
    assert "padding-top: 4.25rem !important;" in theme_src
    assert "header[data-testid=\"stHeader\"]" in theme_src

    df = _sample_time_df()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_db = Path(tmp) / "viz_test.db"
        tmp_uploads = Path(tmp) / "uploads"
        tmp_uploads.mkdir(parents=True, exist_ok=True)
        for fn_name in dir(db):
            fn = getattr(db, fn_name)
            if callable(fn) and getattr(fn, "__defaults__", None) and fn.__defaults__[-1] == db.DB_PATH:
                monkeypatch.setattr(fn, "__defaults__", fn.__defaults__[:-1] + (tmp_db,))
        monkeypatch.setattr(db, "UPLOADS_DIR", tmp_uploads)
        monkeypatch.setattr(ui_mod, "UPLOADS_DIR", tmp_uploads)

        ds_id = db.save_dataset_record(
            name="orders_test.csv", file_format="CSV", file_size_bytes=512,
            row_count=len(df), col_count=len(df.columns), is_document=False,
            raw_parquet_bytes=pickle.dumps(df), metadata={"file_format": "CSV", "schema": []},
            document_info={"is_document": False}, warnings=[], db_path=tmp_db,
        )

        root_dir = Path(__file__).resolve().parent.parent
        at = AppTest.from_file(str(root_dir / "app.py"), default_timeout=25)
        at.session_state["active_dataset_id"] = ds_id
        at.run()
        at.switch_page(str(root_dir / "pages/4_Visualizations.py")).run()
        assert not at.exception, f"Visualization page raised exception: {at.exception}"

        # Verify Date Granularity, Sort Order, Aggregation, and Chart Type controls all update cleanly
        gran_boxes = [sb for sb in at.selectbox if sb.label == "Date Granularity"]
        assert gran_boxes, "Date Granularity selectbox should appear for date X-axis"
        gran_boxes[0].select("monthly").run()
        assert not at.exception

        sort_boxes = [sb for sb in at.selectbox if sb.label == "Sort Order"]
        assert sort_boxes
        sort_boxes[0].select("value_desc").run()
        assert not at.exception

        agg_boxes = [sb for sb in at.selectbox if sb.label == "Aggregation"]
        assert agg_boxes
        agg_boxes[0].select("mean").run()
        assert not at.exception

        type_boxes = [sb for sb in at.selectbox if "Chart Type" in sb.label]
        assert type_boxes
        type_boxes[0].select("Area Chart").run()
        assert not at.exception

