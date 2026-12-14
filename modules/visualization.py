"""Interactive Plotly visualization engine with column validation and PDF chart rendering."""

from __future__ import annotations

import io
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from modules.file_handler import classify_column_types

SAAS_PALETTE = [
    "#2563EB",
    "#0EA5E9",
    "#10B981",
    "#8B5CF6",
    "#F59E0B",
    "#EC4899",
    "#14B8A6",
    "#6366F1",
]

CHART_TYPES = [
    "Bar Chart",
    "Line Chart",
    "Pie Chart",
    "Scatter Plot",
    "Histogram",
    "Box Plot",
    "Correlation Heatmap",
]

MAX_PLOT_POINTS = 10_000


def validate_chart_selection(
    df: pd.DataFrame,
    chart_type: str,
    x_col: str | None = None,
    y_col: str | None = None,
    color_col: str | None = None,
) -> tuple[bool, str]:
    """Validate column compatibility before building a Plotly chart."""
    if df.empty:
        return False, "No dataset rows are available to visualize."

    col_types = classify_column_types(df)
    numeric_set = set(col_types["numeric"])

    if chart_type == "Correlation Heatmap":
        if len(col_types["numeric"]) < 2:
            return False, "Correlation Heatmap requires at least 2 numeric columns."
        return True, "Valid."

    if chart_type == "Histogram":
        if not x_col or x_col not in df.columns:
            return False, "Please select a valid column for Histogram."
        if x_col not in numeric_set:
            return False, f"Histogram requires a numeric column. '{x_col}' is not numeric."
        return True, "Valid."

    if chart_type == "Box Plot":
        if not y_col or y_col not in df.columns:
            return False, "Please select a numeric value column (Y-axis) for Box Plot."
        if y_col not in numeric_set:
            return False, f"Box Plot value column '{y_col}' must be numeric."
        return True, "Valid."

    if chart_type == "Scatter Plot":
        if not x_col or not y_col or x_col not in df.columns or y_col not in df.columns:
            return False, "Scatter Plot requires both X and Y columns."
        if x_col not in numeric_set or y_col not in numeric_set:
            return False, "Scatter Plot requires both X and Y columns to be numeric."
        return True, "Valid."

    if chart_type == "Pie Chart":
        if not x_col or x_col not in df.columns:
            return False, "Pie Chart requires a category column."
        if y_col and y_col != "(Row Count)" and y_col not in numeric_set:
            return False, f"Pie Chart values column '{y_col}' must be numeric."
        return True, "Valid."

    if chart_type in {"Bar Chart", "Line Chart"}:
        if not x_col or x_col not in df.columns:
            return False, f"{chart_type} requires a valid X-axis column."
        if y_col and y_col != "(Row Count)" and y_col not in numeric_set:
            return False, f"{chart_type} Y-axis '{y_col}' must be numeric (or choose Row Count)."
        return True, "Valid."

    return False, f"Unsupported chart type '{chart_type}'."


def build_plotly_chart(
    df: pd.DataFrame,
    chart_type: str,
    x_col: str | None = None,
    y_col: str | None = None,
    color_col: str | None = None,
    aggregation: str = "sum",
    top_n: int = 15,
    title: str | None = None,
    theme_mode: str = "light",
) -> tuple[go.Figure | None, str | None]:
    """Generate a themed interactive Plotly chart after validation."""
    ok, msg = validate_chart_selection(df, chart_type, x_col, y_col, color_col)
    if not ok:
        return None, msg

    color_arg = color_col if color_col and color_col != "None" and color_col in df.columns else None
    is_dark = theme_mode == "dark"
    template = "plotly_dark" if is_dark else "plotly_white"
    paper_bg = "rgba(0,0,0,0)"
    plot_bg = "rgba(15, 23, 42, 0.35)" if is_dark else "rgba(248, 250, 252, 0.65)"
    font_color = "#E2E8F0" if is_dark else "#0F172A"

    plot_df = df if len(df) <= MAX_PLOT_POINTS else df.sample(MAX_PLOT_POINTS, random_state=42)

    try:
        if chart_type == "Bar Chart":
            fig = _build_bar_chart(df, x_col, y_col, color_arg, aggregation, top_n, title)
        elif chart_type == "Line Chart":
            fig = _build_line_chart(df, x_col, y_col, color_arg, aggregation, title)
        elif chart_type == "Pie Chart":
            fig = _build_pie_chart(df, x_col, y_col, aggregation, top_n, title)
        elif chart_type == "Scatter Plot":
            fig = px.scatter(
                plot_df,
                x=x_col,
                y=y_col,
                color=color_arg,
                color_discrete_sequence=SAAS_PALETTE,
                title=title or f"{y_col} vs {x_col}",
                opacity=0.82,
            )
        elif chart_type == "Histogram":
            fig = px.histogram(
                plot_df,
                x=x_col,
                color=color_arg,
                nbins=30,
                color_discrete_sequence=SAAS_PALETTE,
                title=title or f"Distribution of {x_col}",
                marginal="box",
            )
        elif chart_type == "Box Plot":
            fig = px.box(
                plot_df,
                x=x_col if x_col and x_col != "None" and x_col in df.columns else None,
                y=y_col,
                color=color_arg,
                color_discrete_sequence=SAAS_PALETTE,
                title=title or (f"{y_col} Spread by {x_col}" if x_col and x_col != "None" else f"Spread & Outliers of {y_col}"),
            )
        elif chart_type == "Correlation Heatmap":
            col_types = classify_column_types(df)
            num_cols = col_types["numeric"][:18]
            corr = df[num_cols].apply(pd.to_numeric, errors="coerce").corr().round(2)
            fig = px.imshow(
                corr,
                text_auto=True,
                aspect="auto",
                color_continuous_scale="RdBu_r",
                zmin=-1,
                zmax=1,
                title=title or "Numeric Feature Correlation Heatmap",
            )
        else:
            return None, f"Unsupported chart type '{chart_type}'."

        fig.update_layout(
            template=template,
            paper_bgcolor=paper_bg,
            plot_bgcolor=plot_bg,
            font=dict(family="Inter, Segoe UI, sans-serif", color=font_color, size=13),
            title=dict(font=dict(size=17, color=font_color), x=0.01),
            margin=dict(l=40, r=24, t=56, b=44),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            hovermode="closest",
        )
        return fig, None
    except Exception as exc:
        return None, f"Could not generate {chart_type}: {exc}"


def _aggregate_frame(
    df: pd.DataFrame,
    group_cols: list[str],
    y_col: str | None,
    aggregation: str,
) -> tuple[pd.DataFrame, str]:
    agg_map = {"sum": "sum", "mean": "mean", "median": "median", "max": "max", "min": "min"}
    if not y_col or y_col == "(Row Count)":
        grouped = df.groupby(group_cols, dropna=False).size().reset_index(name="Count")
        return grouped, "Count"

    func = agg_map.get(aggregation, "sum")
    temp = df.copy()
    temp[y_col] = pd.to_numeric(temp[y_col], errors="coerce")
    grouped = temp.groupby(group_cols, dropna=False)[y_col].agg(func).reset_index()
    return grouped, y_col


def _build_bar_chart(
    df: pd.DataFrame,
    x_col: str,
    y_col: str | None,
    color_col: str | None,
    aggregation: str,
    top_n: int,
    title: str | None,
) -> go.Figure:
    group_cols = [x_col] + ([color_col] if color_col and color_col != x_col else [])
    grouped, value_col = _aggregate_frame(df, group_cols, y_col, aggregation)

    # Limit high-cardinality categories cleanly
    if not color_col:
        grouped = grouped.sort_values(by=value_col, ascending=False).head(top_n)
    else:
        top_cats = (
            grouped.groupby(x_col)[value_col].sum().sort_values(ascending=False).head(top_n).index
        )
        grouped = grouped[grouped[x_col].isin(top_cats)]

    agg_label = "Count" if value_col == "Count" else aggregation.title()
    chart_title = title or f"{agg_label} of {value_col} by {x_col}"
    return px.bar(
        grouped,
        x=x_col,
        y=value_col,
        color=color_col,
        barmode="group",
        color_discrete_sequence=SAAS_PALETTE,
        title=chart_title,
    )


def _build_line_chart(
    df: pd.DataFrame,
    x_col: str,
    y_col: str | None,
    color_col: str | None,
    aggregation: str,
    title: str | None,
) -> go.Figure:
    temp = df.copy()
    col_types = classify_column_types(df)
    if x_col in col_types["datetime"]:
        temp[x_col] = pd.to_datetime(temp[x_col], errors="coerce", format="mixed")
        temp = temp.dropna(subset=[x_col])

    group_cols = [x_col] + ([color_col] if color_col and color_col != x_col else [])
    grouped, value_col = _aggregate_frame(temp, group_cols, y_col, aggregation)
    grouped = grouped.sort_values(by=x_col)

    agg_label = "Count" if value_col == "Count" else aggregation.title()
    chart_title = title or f"{agg_label} of {value_col} over {x_col}"
    return px.line(
        grouped,
        x=x_col,
        y=value_col,
        color=color_col,
        markers=True,
        color_discrete_sequence=SAAS_PALETTE,
        title=chart_title,
    )


def _build_pie_chart(
    df: pd.DataFrame,
    x_col: str,
    y_col: str | None,
    aggregation: str,
    top_n: int,
    title: str | None,
) -> go.Figure:
    grouped, value_col = _aggregate_frame(df, [x_col], y_col, aggregation)
    grouped = grouped[grouped[value_col] > 0].sort_values(by=value_col, ascending=False)
    if len(grouped) > top_n:
        top_part = grouped.head(top_n - 1)
        other_sum = float(grouped.iloc[top_n - 1 :][value_col].sum())
        other_row = pd.DataFrame([{x_col: "Other", value_col: other_sum}])
        grouped = pd.concat([top_part, other_row], ignore_index=True)

    chart_title = title or f"{value_col} Share by {x_col}"
    fig = px.pie(
        grouped,
        names=x_col,
        values=value_col,
        hole=0.42,
        color_discrete_sequence=SAAS_PALETTE,
        title=chart_title,
    )
    fig.update_traces(textposition="inside", textinfo="percent+label")
    return fig


def figure_to_html_bytes(fig: go.Figure) -> bytes:
    """Export an interactive Plotly chart as standalone HTML bytes."""
    return fig.to_html(include_plotlyjs="cdn", full_html=True).encode("utf-8")


def generate_summary_chart_images(df: pd.DataFrame) -> list[tuple[str, bytes]]:
    """Render up to 2 crisp Matplotlib PNG charts for embedding inside PDF reports."""
    images: list[tuple[str, bytes]] = []
    col_types = classify_column_types(df)

    try:
        # Chart 1: Time trend or Top Categorical Bar Chart
        if col_types["datetime"] and col_types["numeric"]:
            date_col = col_types["datetime"][0]
            num_col = col_types["numeric"][0]
            temp = df[[date_col, num_col]].copy()
            temp[date_col] = pd.to_datetime(temp[date_col], errors="coerce", format="mixed")
            temp[num_col] = pd.to_numeric(temp[num_col], errors="coerce")
            temp = temp.dropna()
            if not temp.empty:
                temp["_period"] = temp[date_col].dt.to_period("M").astype(str)
                grouped = temp.groupby("_period")[num_col].sum().sort_index()
                if len(grouped) >= 2:
                    fig, ax = plt.subplots(figsize=(7.5, 3.3), dpi=160)
                    ax.plot(grouped.index, grouped.values, marker="o", linewidth=2.4, color="#2563EB")
                    ax.fill_between(range(len(grouped)), grouped.values, alpha=0.12, color="#2563EB")
                    ax.set_title(f"Monthly Trend: {num_col}", fontsize=11, fontweight="bold", color="#0F172A")
                    ax.set_ylabel(num_col, fontsize=9)
                    ax.grid(axis="y", linestyle="--", alpha=0.4)
                    plt.xticks(rotation=35, ha="right", fontsize=8)
                    plt.tight_layout()
                    buf = io.BytesIO()
                    fig.savefig(buf, format="png", bbox_inches="tight")
                    plt.close(fig)
                    images.append((f"Monthly Trend of {num_col}", buf.getvalue()))

        if col_types["categorical"] and col_types["numeric"]:
            cat_col = next(
                (c for c in col_types["categorical"] if 2 <= df[c].nunique(dropna=True) <= 25),
                col_types["categorical"][0],
            )
            num_col = col_types["numeric"][0]
            grouped = (
                df.assign(**{num_col: pd.to_numeric(df[num_col], errors="coerce")})
                .groupby(cat_col, dropna=True)[num_col]
                .sum()
                .sort_values(ascending=False)
                .head(8)
            )
            if not grouped.empty:
                fig, ax = plt.subplots(figsize=(7.5, 3.3), dpi=160)
                bars = ax.bar(grouped.index.astype(str), grouped.values, color="#0EA5E9", edgecolor="#0284C7")
                ax.set_title(f"Top {cat_col} by {num_col}", fontsize=11, fontweight="bold", color="#0F172A")
                ax.set_ylabel(num_col, fontsize=9)
                ax.grid(axis="y", linestyle="--", alpha=0.4)
                plt.xticks(rotation=25, ha="right", fontsize=8)
                for bar in bars:
                    height = bar.get_height()
                    ax.annotate(
                        f"{height:,.0f}",
                        xy=(bar.get_x() + bar.get_width() / 2, height),
                        xytext=(0, 3),
                        textcoords="offset points",
                        ha="center",
                        fontsize=7,
                    )
                plt.tight_layout()
                buf = io.BytesIO()
                fig.savefig(buf, format="png", bbox_inches="tight")
                plt.close(fig)
                images.append((f"Top {cat_col} by Total {num_col}", buf.getvalue()))

        # Chart 2 fallback: Histogram of primary numeric column if no categories exist
        if len(images) < 2 and col_types["numeric"]:
            num_col = col_types["numeric"][0]
            vals = pd.to_numeric(df[num_col], errors="coerce").dropna()
            if len(vals) >= 3:
                fig, ax = plt.subplots(figsize=(7.5, 3.2), dpi=160)
                ax.hist(vals, bins=20, color="#10B981", edgecolor="#059669", alpha=0.85)
                ax.set_title(f"Distribution of {num_col}", fontsize=11, fontweight="bold", color="#0F172A")
                ax.set_xlabel(num_col, fontsize=9)
                ax.set_ylabel("Frequency", fontsize=9)
                ax.grid(axis="y", linestyle="--", alpha=0.4)
                plt.tight_layout()
                buf = io.BytesIO()
                fig.savefig(buf, format="png", bbox_inches="tight")
                plt.close(fig)
                images.append((f"Distribution of {num_col}", buf.getvalue()))
    except Exception:
        plt.close("all")

    return images[:2]
