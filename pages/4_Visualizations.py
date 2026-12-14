"""Page 4: Visualizations — Interactive Plotly chart builder with compatibility checks and exports."""

from __future__ import annotations

import streamlit as st

from modules.file_handler import classify_column_types
from modules.ui_theme import render_page_header, require_dataset_or_prompt
from modules.visualization import (
    CHART_TYPES,
    build_plotly_chart,
    figure_to_html_bytes,
    validate_chart_selection,
)

render_page_header(
    title="Interactive Data Visualizations",
    description="Create interactive bar, line, pie, scatter, histogram, box plot, and correlation heatmap charts with automatic column validation.",
    badge="Phase 6 • Interactive Plotly Charts",
)

df = require_dataset_or_prompt()
col_types = classify_column_types(df)
all_cols = list(df.columns)
numeric_cols = col_types["numeric"]
x_candidates = col_types["categorical"] + col_types["datetime"] + numeric_cols

with st.container(border=True):
    c1, c2, c3 = st.columns(3)
    with c1:
        chart_type = st.selectbox("Chart Type", options=CHART_TYPES)
    with c2:
        if chart_type == "Correlation Heatmap":
            x_col = None
            st.info("Uses all numeric columns automatically.")
        elif chart_type in {"Scatter Plot", "Histogram"}:
            x_col = st.selectbox("X-Axis Column (Numeric)", options=numeric_cols or all_cols)
        elif chart_type == "Box Plot":
            x_col = st.selectbox("Group By Category (Optional)", options=["None"] + col_types["categorical"] + col_types["boolean"])
        else:
            x_col = st.selectbox("X-Axis / Category Column", options=x_candidates or all_cols)

    with c3:
        if chart_type in {"Correlation Heatmap", "Histogram"}:
            y_col = None
            color_col = st.selectbox(
                "Color Grouping (Optional)",
                options=["None"] + col_types["categorical"] + col_types["boolean"],
            ) if chart_type == "Histogram" else "None"
        elif chart_type == "Scatter Plot":
            default_y = 1 if len(numeric_cols) > 1 else 0
            y_col = st.selectbox("Y-Axis Column (Numeric)", options=numeric_cols or all_cols, index=min(default_y, max(len(numeric_cols or all_cols) - 1, 0)))
            color_col = st.selectbox("Color Grouping (Optional)", options=["None"] + col_types["categorical"] + col_types["boolean"])
        elif chart_type == "Box Plot":
            y_col = st.selectbox("Value Column (Numeric)", options=numeric_cols or all_cols)
            color_col = st.selectbox("Color Grouping (Optional)", options=["None"] + col_types["categorical"] + col_types["boolean"])
        else:
            y_options = ["(Row Count)"] + numeric_cols
            default_idx = 1 if numeric_cols else 0
            y_col = st.selectbox("Y-Axis / Metric Column", options=y_options, index=default_idx)
            color_col = st.selectbox(
                "Color Series (Optional)",
                options=["None"] + col_types["categorical"] + col_types["boolean"],
            ) if chart_type in {"Bar Chart", "Line Chart"} else "None"

    opt1, opt2, opt3 = st.columns([1, 1, 1.5])
    with opt1:
        agg_method = st.selectbox(
            "Aggregation",
            options=["sum", "mean", "median", "max", "min"],
            disabled=(chart_type not in {"Bar Chart", "Line Chart", "Pie Chart"} or y_col == "(Row Count)"),
        )
    with opt2:
        top_n = st.slider(
            "Max Categories Shown",
            min_value=5,
            max_value=30,
            value=12,
            disabled=(chart_type not in {"Bar Chart", "Pie Chart"}),
        )
    with opt3:
        custom_title = st.text_input("Custom Chart Title (Optional)", placeholder="Leave blank for automatic title")

is_valid, validation_msg = validate_chart_selection(df, chart_type, x_col=x_col, y_col=y_col, color_col=color_col)
if not is_valid:
    st.warning(validation_msg)
else:
    with st.spinner("Rendering interactive Plotly visualization..."):
        fig, err = build_plotly_chart(
            df=df,
            chart_type=chart_type,
            x_col=x_col,
            y_col=y_col,
            color_col=color_col,
            aggregation=agg_method,
            top_n=top_n,
            title=custom_title.strip() or None,
            theme_mode=st.session_state.get("theme_mode", "light"),
        )
    if err or fig is None:
        st.error(err or "Unable to render chart.")
    else:
        st.session_state["checklist"]["generated_chart"] = True
        st.plotly_chart(fig, width="stretch")

        dl1, dl2 = st.columns([1, 2])
        with dl1:
            st.download_button(
                "Download Interactive Chart (HTML)",
                data=figure_to_html_bytes(fig),
                file_name=f"{chart_type.lower().replace(' ', '_')}.html",
                mime="text/html",
                width="stretch",
            )
        with dl2:
            st.caption("Tip: You can also hover over the top-right corner of the chart to zoom, pan, or download a PNG snapshot directly.")
