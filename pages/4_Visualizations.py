"""Page 4: Interactive Visualization Studio — All 12 Plotly chart types, date granularity, sorting, markers, AI builder, PNG/SVG/PDF/CSV exports."""

from __future__ import annotations

import streamlit as st

from backend import database as db
from modules.ai_assistant import ask_dataset_question
from modules.data_cleaner import export_dataframe_csv
from modules.file_handler import classify_column_types
from modules.report_generator import generate_single_chart_pdf
from modules.ui_theme import render_top_bar, require_uploaded_dataset
from modules.visualization import (
    CHART_TYPES,
    DATE_GRANULARITIES,
    SORT_OPTIONS,
    build_plotly_chart,
    extract_chart_dataframe,
    is_datetime_column,
    render_chart_image_bytes,
    validate_chart_selection,
)

render_top_bar(
    "Visualization Studio",
    "Create 12 interactive chart types via manual controls or AI prompts and export PNG, SVG, PDF, or CSV.",
)
rec, df = require_uploaded_dataset()
col_types = classify_column_types(df)
numeric_cols = col_types["numeric"]
cat_cols = col_types["categorical"]
dt_cols = col_types["datetime"]
all_cols = list(df.columns)

# AI Natural Language Chart Request Bar
with st.container(border=True):
    with st.form("viz_ai_form"):
        a1, a2 = st.columns([4.2, 1], vertical_alignment="center")
        ai_prompt = a1.text_input(
            "AI Chart Prompt",
            placeholder="Ask AI to build a chart (e.g., 'Generate a donut chart of sales by region' or 'Show monthly trend line')...",
            label_visibility="collapsed",
        )
        if a2.form_submit_button("Generate with AI", type="primary", width="stretch") and ai_prompt.strip():
            res = ask_dataset_question(
                df=df,
                dataset_name=rec["name"],
                question=ai_prompt.strip(),
                api_key=st.session_state.get("session_api_key", ""),
                model=st.session_state.get("gemini_model", "gemini-2.5-flash"),
            )
            if res.chart_payload:
                cfg = res.chart_payload["config"]
                st.session_state["viz_chart_type"] = cfg.get("chart_type", "Bar Chart")
                if cfg.get("x_col"):
                    st.session_state["viz_x_col"] = cfg["x_col"]
                if cfg.get("y_col"):
                    st.session_state["viz_y_col"] = cfg["y_col"]
                st.rerun()
            else:
                st.info("Could not infer chart fields automatically — please specify a chart type and column name.")

# Balanced two-column studio layout (Chart Left, Controls Right)
left_canvas, right_ctrl = st.columns([2.0, 1.1], gap="medium")

with right_ctrl:
    with st.container(border=True):
        st.subheader("Chart Controls")
        chart_type = st.selectbox("Chart Type (12 Types)", options=CHART_TYPES, key="viz_chart_type")

        if chart_type == "Correlation Matrix":
            x_col, y_col, color_col = None, None, "None"
            st.info("Correlates all numeric columns automatically.")
        elif chart_type in {"Scatter Plot", "Histogram", "Distribution Plot"}:
            x_opts = numeric_cols or all_cols
            x_col = st.selectbox("X-Axis (Numeric)", options=x_opts, key="viz_x_col")
            if chart_type == "Scatter Plot":
                y_col = st.selectbox("Y-Axis (Numeric)", options=x_opts, index=min(1, len(x_opts) - 1), key="viz_y_col")
                color_col = st.selectbox("Color Group", options=["None"] + cat_cols)
            else:
                y_col = None
                color_col = st.selectbox("Color Group", options=["None"] + cat_cols) if chart_type == "Histogram" else "None"
        elif chart_type == "Box Plot":
            x_col = st.selectbox("Category Group (Optional)", options=["None"] + cat_cols)
            y_col = st.selectbox("Numeric Value (Y-Axis)", options=numeric_cols or all_cols)
            color_col = st.selectbox("Color Group", options=["None"] + cat_cols)
        elif chart_type == "Heatmap":
            x_col = st.selectbox("X Category", options=all_cols)
            y_col = st.selectbox("Y Category", options=all_cols, index=min(1, len(all_cols) - 1))
            color_col = "None"
        else:
            x_opts = dt_cols + cat_cols + numeric_cols
            x_col = st.selectbox("X-Axis / Category", options=x_opts or all_cols, key="viz_x_col")
            y_opts = ["(Row Count)"] + numeric_cols
            y_col = st.selectbox("Y-Axis / Metric", options=y_opts, index=1 if numeric_cols else 0, key="viz_y_col")
            color_col = (
                st.selectbox("Color Series", options=["None"] + cat_cols)
                if chart_type in {"Bar Chart", "Horizontal Bar Chart", "Line Chart", "Area Chart"}
                else "None"
            )

        # Date Granularity (shown when X-axis is a date/datetime column)
        x_is_date = is_datetime_column(df, x_col) and chart_type in {
            "Line Chart",
            "Area Chart",
            "Bar Chart",
            "Horizontal Bar Chart",
        }
        date_granularity = "auto"
        if x_is_date:
            date_granularity = st.selectbox(
                "Date Granularity",
                options=list(DATE_GRANULARITIES),
                index=0,
                format_func=lambda g: {
                    "auto": "Auto (Smart Bucketing)",
                    "daily": "Daily",
                    "weekly": "Weekly",
                    "monthly": "Monthly",
                    "quarterly": "Quarterly",
                    "yearly": "Yearly",
                }[g],
                help="Group date axis cleanly by day, week, month, quarter, or year.",
            )

        # Aggregation & Sorting side by side for compact height
        c_agg, c_sort = st.columns(2)
        agg = c_agg.selectbox(
            "Aggregation",
            options=["sum", "mean", "median", "max", "min"],
            disabled=(
                chart_type not in {"Bar Chart", "Horizontal Bar Chart", "Line Chart", "Area Chart", "Pie Chart", "Donut Chart"}
                or y_col == "(Row Count)"
            ),
        )
        sort_by = c_sort.selectbox(
            "Sort Order",
            options=list(SORT_OPTIONS),
            format_func=lambda s: {
                "auto": "Auto (Smart)",
                "value_desc": "Value: High → Low",
                "value_asc": "Value: Low → High",
                "label_asc": "Label: A → Z",
                "label_desc": "Label: Z → A",
            }[s],
            disabled=(chart_type not in {"Bar Chart", "Horizontal Bar Chart", "Line Chart", "Area Chart", "Pie Chart", "Donut Chart"}),
        )

        # Max Categories / Data-point markers row
        top_n = 12
        if chart_type in {"Bar Chart", "Horizontal Bar Chart", "Pie Chart", "Donut Chart"} and not x_is_date:
            top_n = st.slider("Max Categories", min_value=5, max_value=30, value=12)

        show_markers: bool | None = None
        if chart_type in {"Line Chart", "Area Chart", "Scatter Plot"}:
            show_markers = st.checkbox(
                "Show Data Point Markers",
                value=True if chart_type == "Scatter Plot" else (not x_is_date),
                help="Toggle markers on line/area trends to keep dense series clean and readable.",
            )

        with st.expander("Filters & Custom Labels", expanded=False):
            filter_col = st.selectbox("Filter Column (Optional)", options=["None"] + cat_cols)
            filter_val = "All"
            if filter_col != "None":
                unique_vals = sorted(df[filter_col].dropna().astype(str).unique().tolist())[:50]
                filter_val = st.selectbox("Filter Value", options=["All"] + unique_vals)

            custom_title = st.text_input("Custom Title", placeholder="Auto-generated if empty")
            l1, l2 = st.columns(2)
            x_label = l1.text_input("X-Axis Label", placeholder="Optional")
            y_label = l2.text_input("Y-Axis Label", placeholder="Optional")

filtered_df = df
if filter_col != "None" and filter_val != "All":
    sub = df[df[filter_col].astype(str) == filter_val]
    if not sub.empty:
        filtered_df = sub

with left_canvas:
    ok, msg = validate_chart_selection(filtered_df, chart_type, x_col=x_col, y_col=y_col, color_col=color_col)
    if not ok:
        st.warning(msg)
    else:
        fig, err = build_plotly_chart(
            df=filtered_df,
            chart_type=chart_type,
            x_col=x_col,
            y_col=y_col,
            color_col=color_col,
            aggregation=agg,
            top_n=top_n,
            title=custom_title.strip() or None,
            theme_mode=st.session_state.get("theme_mode", "light"),
            x_label=x_label.strip() or None,
            y_label=y_label.strip() or None,
            date_granularity=date_granularity,
            sort_by=sort_by,
            show_markers=show_markers,
            height=430,
        )
        if err or fig is None:
            st.error(err or "Unable to build visualization.")
        else:
            with st.container(border=True):
                st.plotly_chart(fig, width="stretch")

            # Export Toolbar: PNG, SVG, Chart PDF, Data CSV, Save to History, Explain with AI
            with st.container(border=True):
                st.markdown("**Export & Actions**")
                slug = (custom_title.strip() or chart_type).lower().replace(" ", "_")
                e1, e2, e3, e4, e5, e6 = st.columns(6, gap="small")

                png_bytes = render_chart_image_bytes(
                    filtered_df, chart_type, x_col, y_col, color_col, agg, top_n,
                    custom_title.strip() or None, fmt="png",
                    date_granularity=date_granularity, sort_by=sort_by, show_markers=show_markers,
                )
                svg_bytes = render_chart_image_bytes(
                    filtered_df, chart_type, x_col, y_col, color_col, agg, top_n,
                    custom_title.strip() or None, fmt="svg",
                    date_granularity=date_granularity, sort_by=sort_by, show_markers=show_markers,
                )
                chart_pdf_bytes = generate_single_chart_pdf(
                    filtered_df, rec["name"], chart_type, x_col, y_col, color_col, agg, top_n,
                    custom_title.strip() or None,
                    date_granularity=date_granularity, sort_by=sort_by, show_markers=show_markers,
                )
                chart_csv_bytes = export_dataframe_csv(
                    extract_chart_dataframe(
                        filtered_df, chart_type, x_col, y_col, color_col, agg, top_n,
                        date_granularity=date_granularity, sort_by=sort_by,
                    )
                )

                e1.download_button("PNG", data=png_bytes, file_name=f"{slug}.png", mime="image/png", width="stretch")
                e2.download_button("SVG", data=svg_bytes, file_name=f"{slug}.svg", mime="image/svg+xml", width="stretch")
                e3.download_button("PDF", data=chart_pdf_bytes, file_name=f"{slug}.pdf", mime="application/pdf", width="stretch")
                e4.download_button("CSV", data=chart_csv_bytes, file_name=f"{slug}_data.csv", mime="text/csv", width="stretch")

                if e5.button("Save", type="primary", width="stretch"):
                    db.save_visualization_record(
                        dataset_id=rec["id"],
                        title=custom_title.strip() or f"{chart_type} ({x_col or 'All'})",
                        chart_type=chart_type,
                        config={
                            "chart_type": chart_type,
                            "x_col": x_col,
                            "y_col": y_col,
                            "color_col": color_col,
                            "aggregation": agg,
                            "top_n": top_n,
                            "date_granularity": date_granularity,
                            "sort_by": sort_by,
                            "show_markers": show_markers,
                            "title": custom_title.strip() or chart_type,
                        },
                    )
                    st.success("Saved to History & Multi-Chart PDF!")

                if e6.button("Ask AI", width="stretch"):
                    st.session_state["pending_ai_question"] = (
                        f"Explain this {chart_type} ({custom_title.strip() or chart_type}) and give recommendations."
                    )
                    st.session_state["pending_chart_explain"] = {
                        "chart_type": chart_type,
                        "x_col": x_col,
                        "y_col": y_col,
                        "aggregation": agg,
                        "date_granularity": date_granularity,
                        "sort_by": sort_by,
                    }
                    st.switch_page("pages/5_AI_Assistant.py")
