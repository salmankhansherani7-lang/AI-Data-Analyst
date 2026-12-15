"""Interactive 12-type Plotly visualization engine with date granularity, sorting, readability, and PNG/SVG export."""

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
from scipy.stats import gaussian_kde

from modules.file_handler import classify_column_types

SAAS_PALETTE = [
    "#3765E8",  # Primary Blue
    "#7955D9",  # Purple
    "#35B6B1",  # Teal
    "#21A67A",  # Green
    "#F59E0B",  # Amber
    "#EC4899",  # Pink
    "#6366F1",  # Indigo
    "#0EA5E9",  # Sky
]

CHART_TYPES = [
    "Line Chart",
    "Bar Chart",
    "Horizontal Bar Chart",
    "Pie Chart",
    "Donut Chart",
    "Scatter Plot",
    "Histogram",
    "Box Plot",
    "Area Chart",
    "Heatmap",
    "Correlation Matrix",
    "Distribution Plot",
]

DATE_GRANULARITIES = ("auto", "daily", "weekly", "monthly", "quarterly", "yearly")
SORT_OPTIONS = ("auto", "value_desc", "value_asc", "label_asc", "label_desc")
MAX_PLOT_POINTS = 10_000


def validate_chart_selection(
    df: pd.DataFrame,
    chart_type: str,
    x_col: str | None = None,
    y_col: str | None = None,
    color_col: str | None = None,
) -> tuple[bool, str]:
    """Validate column compatibility before building a chart."""
    if df is None or df.empty:
        return False, "No dataset rows are available to visualize."

    col_types = classify_column_types(df)
    numeric_set = set(col_types["numeric"])

    if chart_type in {"Correlation Matrix", "Correlation Heatmap"}:
        if len(col_types["numeric"]) < 2:
            return False, "Correlation Matrix requires at least 2 numeric columns."
        return True, "Valid."

    if chart_type in {"Histogram", "Distribution Plot"}:
        if not x_col or x_col not in df.columns:
            return False, f"Please select a valid numeric column for {chart_type}."
        if x_col not in numeric_set:
            return False, f"{chart_type} requires a numeric column. '{x_col}' is not numeric."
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

    if chart_type == "Heatmap":
        if not x_col or not y_col or x_col not in df.columns or y_col not in df.columns:
            return False, "Heatmap requires both X and Y columns."
        return True, "Valid."

    if chart_type in {"Pie Chart", "Donut Chart"}:
        if not x_col or x_col not in df.columns:
            return False, f"{chart_type} requires a category column."
        if y_col and y_col != "(Row Count)" and y_col not in numeric_set:
            return False, f"{chart_type} values column '{y_col}' must be numeric."
        return True, "Valid."

    if chart_type in {"Bar Chart", "Horizontal Bar Chart", "Line Chart", "Area Chart"}:
        if not x_col or x_col not in df.columns:
            return False, f"{chart_type} requires a valid X-axis column."
        if y_col and y_col != "(Row Count)" and y_col not in numeric_set:
            return False, f"{chart_type} Y-axis '{y_col}' must be numeric (or choose Row Count)."
        return True, "Valid."

    return False, f"Unsupported chart type '{chart_type}'."


def is_datetime_column(df: pd.DataFrame, col: str | None) -> bool:
    """Return True if col is classified or parseable as datetime."""
    if not col or col not in df.columns:
        return False
    return col in classify_column_types(df)["datetime"]


def _resolve_date_granularity(parsed_dates: pd.Series, requested: str) -> str:
    req = (requested or "auto").lower()
    if req in {"daily", "weekly", "monthly", "quarterly", "yearly"}:
        return req
    valid = parsed_dates.dropna()
    if valid.empty:
        return "daily"
    n_unique = int(valid.dt.floor("D").nunique())
    span_days = int((valid.max() - valid.min()).days)
    if n_unique <= 28 or span_days <= 28:
        return "daily"
    if span_days <= 160:
        return "weekly"
    if span_days <= 1095:
        return "monthly"
    return "quarterly"


def _prepare_date_bucketed_frame(
    df: pd.DataFrame,
    x_col: str,
    date_granularity: str = "auto",
) -> tuple[pd.DataFrame, str, str, list[str] | None]:
    """Bucket datetime x_col chronologically according to Daily/Weekly/Monthly/Quarterly/Yearly.

    Returns (bucketed_df, resolved_granularity, x_tickformat, ordered_category_labels_if_categorical).
    """
    temp = df.copy()
    parsed = pd.to_datetime(temp[x_col], errors="coerce", format="mixed")
    temp = temp.loc[parsed.notna()].copy()
    parsed = parsed.loc[temp.index]
    if temp.empty:
        return temp, "daily", "%Y-%m-%d", None

    gran = _resolve_date_granularity(parsed, date_granularity)

    if gran == "daily":
        temp[x_col] = parsed.dt.floor("D")
        return temp, gran, "%b %d, %Y", None

    if gran == "weekly":
        temp[x_col] = parsed.dt.to_period("W").apply(lambda p: p.start_time)
        return temp, gran, "%b %d, %Y", None

    if gran == "monthly":
        temp[x_col] = parsed.dt.to_period("M").dt.to_timestamp()
        return temp, gran, "%b %Y", None

    if gran == "quarterly":
        periods = parsed.dt.to_period("Q")
        temp["_period_sort"] = periods.dt.to_timestamp()
        temp[x_col] = periods.apply(lambda p: f"{p.year} Q{p.quarter}")
        ordered = (
            temp[[x_col, "_period_sort"]]
            .drop_duplicates()
            .sort_values("_period_sort")[x_col]
            .tolist()
        )
        temp = temp.drop(columns=["_period_sort"])
        return temp, gran, "", ordered

    # yearly
    periods = parsed.dt.to_period("Y")
    temp["_period_sort"] = periods.dt.to_timestamp()
    temp[x_col] = periods.apply(lambda p: str(p.year))
    ordered = (
        temp[[x_col, "_period_sort"]]
        .drop_duplicates()
        .sort_values("_period_sort")[x_col]
        .tolist()
    )
    temp = temp.drop(columns=["_period_sort"])
    return temp, gran, "", ordered


def _sort_grouped_frame(
    grouped: pd.DataFrame,
    x_col: str,
    value_col: str,
    sort_by: str = "auto",
    is_date_x: bool = False,
    ordered_date_labels: list[str] | None = None,
) -> tuple[pd.DataFrame, list[str] | None]:
    """Apply consistent chronological, value, or alphabetical sorting."""
    mode = (sort_by or "auto").lower()

    if mode == "value_desc":
        sorted_df = grouped.sort_values(by=value_col, ascending=False)
        order = sorted_df[x_col].astype(str).drop_duplicates().tolist() if not is_date_x else None
        return sorted_df, order

    if mode == "value_asc":
        sorted_df = grouped.sort_values(by=value_col, ascending=True)
        order = sorted_df[x_col].astype(str).drop_duplicates().tolist() if not is_date_x else None
        return sorted_df, order

    if mode == "label_asc":
        sorted_df = grouped.sort_values(by=x_col, ascending=True)
        order = sorted_df[x_col].astype(str).drop_duplicates().tolist() if not is_date_x else None
        return sorted_df, order

    if mode == "label_desc":
        sorted_df = grouped.sort_values(by=x_col, ascending=False)
        order = sorted_df[x_col].astype(str).drop_duplicates().tolist() if not is_date_x else None
        return sorted_df, order

    # "auto"
    if is_date_x:
        if ordered_date_labels:
            cat_type = pd.CategoricalDtype(categories=ordered_date_labels, ordered=True)
            out = grouped.copy()
            out["_ord"] = out[x_col].astype(cat_type)
            out = out.sort_values("_ord").drop(columns=["_ord"])
            return out, ordered_date_labels
        return grouped.sort_values(by=x_col, ascending=True), None

    sorted_df = grouped.sort_values(by=value_col, ascending=False)
    order = sorted_df[x_col].astype(str).drop_duplicates().tolist()
    return sorted_df, order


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
    x_label: str | None = None,
    y_label: str | None = None,
    date_granularity: str = "auto",
    sort_by: str = "auto",
    show_markers: bool | None = None,
    height: int = 430,
) -> tuple[go.Figure | None, str | None]:
    """Generate a themed interactive Plotly chart after validation."""
    ok, msg = validate_chart_selection(df, chart_type, x_col, y_col, color_col)
    if not ok:
        return None, msg

    color_arg = color_col if color_col and color_col != "None" and color_col in df.columns else None
    is_dark = theme_mode == "dark"
    template = "plotly_dark" if is_dark else "plotly_white"
    paper_bg = "rgba(0,0,0,0)"
    plot_bg = "rgba(15, 23, 42, 0.25)" if is_dark else "#FFFFFF"
    grid_color = "rgba(148, 163, 184, 0.16)" if is_dark else "#E8EDF4"
    font_color = "#F1F5F9" if is_dark else "#17243A"
    plot_df = df if len(df) <= MAX_PLOT_POINTS else df.sample(MAX_PLOT_POINTS, random_state=42)

    is_time_series = False
    tick_fmt = ""

    try:
        if chart_type == "Bar Chart":
            fig, tick_fmt, is_time_series = _build_bar_chart(
                df, x_col, y_col, color_arg, aggregation, top_n, title,
                horizontal=False, date_granularity=date_granularity, sort_by=sort_by,
            )
        elif chart_type == "Horizontal Bar Chart":
            fig, tick_fmt, is_time_series = _build_bar_chart(
                df, x_col, y_col, color_arg, aggregation, top_n, title,
                horizontal=True, date_granularity=date_granularity, sort_by=sort_by,
            )
        elif chart_type == "Line Chart":
            fig, tick_fmt, is_time_series = _build_line_chart(
                df, x_col, y_col, color_arg, aggregation, title,
                area=False, date_granularity=date_granularity, sort_by=sort_by, show_markers=show_markers,
            )
        elif chart_type == "Area Chart":
            fig, tick_fmt, is_time_series = _build_line_chart(
                df, x_col, y_col, color_arg, aggregation, title,
                area=True, date_granularity=date_granularity, sort_by=sort_by, show_markers=show_markers,
            )
        elif chart_type in {"Pie Chart", "Donut Chart"}:
            fig = _build_pie_chart(
                df, x_col, y_col, aggregation, top_n, title,
                hole=0.55 if chart_type == "Donut Chart" else 0.0, sort_by=sort_by,
            )
        elif chart_type == "Scatter Plot":
            fig = px.scatter(
                plot_df,
                x=x_col,
                y=y_col,
                color=color_arg,
                color_discrete_sequence=SAAS_PALETTE,
                title=title or f"{y_col} vs {x_col}",
                opacity=0.82 if len(plot_df) < 1500 else 0.55,
            )
            marker_size = 8 if show_markers is not False else 5
            fig.update_traces(marker=dict(size=marker_size, line=dict(width=0.6, color="#FFFFFF")))
        elif chart_type == "Histogram":
            fig = px.histogram(
                plot_df,
                x=x_col,
                color=color_arg,
                nbins=28,
                color_discrete_sequence=SAAS_PALETTE,
                title=title or f"Histogram of {x_col}",
            )
        elif chart_type == "Distribution Plot":
            fig = _build_distribution_plot(plot_df, x_col, title)
        elif chart_type == "Box Plot":
            fig = px.box(
                plot_df,
                x=x_col if x_col and x_col != "None" and x_col in df.columns else None,
                y=y_col,
                color=color_arg,
                color_discrete_sequence=SAAS_PALETTE,
                title=title or (f"{y_col} by {x_col}" if x_col and x_col != "None" else f"Distribution & Outliers of {y_col}"),
            )
        elif chart_type == "Heatmap":
            fig = _build_2d_heatmap(df, x_col, y_col, title)
        elif chart_type in {"Correlation Matrix", "Correlation Heatmap"}:
            col_types = classify_column_types(df)
            num_cols = col_types["numeric"][:18]
            corr = df[num_cols].apply(pd.to_numeric, errors="coerce").corr().round(2)
            fig = px.imshow(
                corr,
                text_auto=True,
                aspect="auto",
                color_continuous_scale=[[0.0, "#7955D9"], [0.5, "#F6F8FC"], [1.0, "#3765E8"]],
                zmin=-1,
                zmax=1,
                title=title or "Correlation Matrix",
            )
        else:
            return None, f"Unsupported chart type '{chart_type}'."

        has_legend = bool(color_arg) or len(fig.data) > 1 or chart_type in {"Pie Chart", "Donut Chart"}
        fig.update_layout(
            template=template,
            autosize=True,
            height=height,
            paper_bgcolor=paper_bg,
            plot_bgcolor=plot_bg,
            font=dict(family="Inter, Segoe UI, sans-serif", color=font_color, size=12),
            title=dict(font=dict(size=16, color=font_color), x=0.01, y=0.96),
            margin=dict(l=54, r=24, t=64, b=54),
            showlegend=has_legend,
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            hovermode="x unified" if is_time_series else "closest",
            xaxis=dict(automargin=True, gridcolor=grid_color, zerolinecolor=grid_color),
            yaxis=dict(automargin=True, gridcolor=grid_color, zerolinecolor=grid_color),
        )
        if tick_fmt:
            fig.update_xaxes(tickformat=tick_fmt)
        if x_label:
            fig.update_xaxes(title_text=x_label)
        if y_label:
            fig.update_yaxes(title_text=y_label)
        return fig, None
    except Exception as exc:
        return None, f"Could not generate {chart_type}: {exc}"


def build_chart_payload(
    df: pd.DataFrame,
    chart_type: str,
    x_col: str | None = None,
    y_col: str | None = None,
    color_col: str | None = None,
    aggregation: str = "sum",
    top_n: int = 15,
    title: str | None = None,
    theme_mode: str = "light",
    x_label: str | None = None,
    y_label: str | None = None,
    date_granularity: str = "auto",
    sort_by: str = "auto",
    show_markers: bool | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Return JSON-serializable Plotly figure dict + underlying aggregated data rows for CSV export."""
    fig, err = build_plotly_chart(
        df=df,
        chart_type=chart_type,
        x_col=x_col,
        y_col=y_col,
        color_col=color_col,
        aggregation=aggregation,
        top_n=top_n,
        title=title,
        theme_mode=theme_mode,
        x_label=x_label,
        y_label=y_label,
        date_granularity=date_granularity,
        sort_by=sort_by,
        show_markers=show_markers,
    )
    if err or fig is None:
        return None, err

    chart_df = extract_chart_dataframe(
        df, chart_type, x_col, y_col, color_col, aggregation, top_n,
        date_granularity=date_granularity, sort_by=sort_by,
    )
    fig_dict = fig.to_plotly_json()
    return {
        "figure": _sanitize_json_numbers(fig_dict),
        "data_rows": chart_df.fillna("").to_dict(orient="records"),
        "config": {
            "chart_type": chart_type,
            "x_col": x_col,
            "y_col": y_col,
            "color_col": color_col,
            "aggregation": aggregation,
            "top_n": top_n,
            "date_granularity": date_granularity,
            "sort_by": sort_by,
            "show_markers": show_markers,
            "title": title or fig_dict.get("layout", {}).get("title", {}).get("text", chart_type),
        },
    }, None


def extract_chart_dataframe(
    df: pd.DataFrame,
    chart_type: str,
    x_col: str | None = None,
    y_col: str | None = None,
    color_col: str | None = None,
    aggregation: str = "sum",
    top_n: int = 15,
    date_granularity: str = "auto",
    sort_by: str = "auto",
) -> pd.DataFrame:
    """Return the exact tabular dataset backing a chart for CSV downloads."""
    color_arg = color_col if color_col and color_col != "None" and color_col in df.columns else None
    if chart_type in {"Correlation Matrix", "Correlation Heatmap"}:
        col_types = classify_column_types(df)
        num_cols = col_types["numeric"][:18]
        return df[num_cols].apply(pd.to_numeric, errors="coerce").corr().round(3).reset_index()

    if chart_type in {"Bar Chart", "Horizontal Bar Chart", "Line Chart", "Area Chart", "Pie Chart", "Donut Chart"} and x_col:
        is_date = is_datetime_column(df, x_col)
        work_df = df
        ordered_labels = None
        if is_date and chart_type not in {"Pie Chart", "Donut Chart"}:
            work_df, _, _, ordered_labels = _prepare_date_bucketed_frame(df, x_col, date_granularity)
        group_cols = [x_col] + ([color_arg] if color_arg and color_arg != x_col and chart_type not in {"Pie Chart", "Donut Chart"} else [])
        grouped, val_col = _aggregate_frame(work_df, group_cols, y_col, aggregation)
        sorted_df, _ = _sort_grouped_frame(grouped, x_col, val_col, sort_by=sort_by, is_date_x=is_date, ordered_date_labels=ordered_labels)
        if chart_type in {"Bar Chart", "Horizontal Bar Chart", "Pie Chart", "Donut Chart"} and not is_date:
            return sorted_df.head(top_n)
        return sorted_df

    if chart_type == "Heatmap" and x_col and y_col:
        return pd.crosstab(df[x_col].astype(str), df[y_col].astype(str)).reset_index()
    cols = [c for c in (x_col, y_col, color_arg) if c and c != "(Row Count)" and c in df.columns]
    return df[list(dict.fromkeys(cols))].head(500) if cols else df.head(500)


def render_chart_image_bytes(
    df: pd.DataFrame,
    chart_type: str,
    x_col: str | None = None,
    y_col: str | None = None,
    color_col: str | None = None,
    aggregation: str = "sum",
    top_n: int = 12,
    title: str | None = None,
    fmt: str = "png",
    date_granularity: str = "auto",
    sort_by: str = "auto",
    show_markers: bool | None = None,
) -> bytes:
    """Render any of the 12 chart types cleanly to PNG or SVG bytes via Matplotlib."""
    ok, msg = validate_chart_selection(df, chart_type, x_col, y_col, color_col)
    if not ok:
        raise ValueError(msg)

    fig, ax = plt.subplots(figsize=(8.0, 4.3), dpi=180)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")

    try:
        if chart_type in {"Bar Chart", "Horizontal Bar Chart"}:
            is_date = is_datetime_column(df, x_col)
            work_df, gran, _, ordered_labels = _prepare_date_bucketed_frame(df, x_col, date_granularity) if is_date else (df, "", "", None)
            grouped, val_col = _aggregate_frame(work_df, [x_col], y_col, aggregation)
            grouped, _ = _sort_grouped_frame(grouped, x_col, val_col, sort_by=sort_by, is_date_x=is_date, ordered_date_labels=ordered_labels)
            if not is_date:
                grouped = grouped.head(top_n)
            labels = [_format_date_label(v, gran) if is_date else str(v) for v in grouped[x_col]]
            vals = grouped[val_col].to_numpy(dtype=float)
            if chart_type == "Horizontal Bar Chart":
                ax.barh(labels[::-1], vals[::-1], color="#3765E8", height=0.62)
                ax.set_xlabel(val_col)
            else:
                ax.bar(labels, vals, color="#3765E8", width=0.58)
                ax.set_ylabel(val_col)
                plt.xticks(rotation=25, ha="right", fontsize=8)
            ax.set_title(title or f"{val_col} by {x_col}", fontsize=12, fontweight="bold", color="#17243A")

        elif chart_type in {"Line Chart", "Area Chart"}:
            is_date = is_datetime_column(df, x_col)
            work_df, gran, _, ordered_labels = _prepare_date_bucketed_frame(df, x_col, date_granularity) if is_date else (df, "", "", None)
            grouped, val_col = _aggregate_frame(work_df, [x_col], y_col, aggregation)
            grouped, _ = _sort_grouped_frame(grouped, x_col, val_col, sort_by=sort_by, is_date_x=is_date, ordered_date_labels=ordered_labels)
            x_vals = [_format_date_label(v, gran) if is_date else str(v) for v in grouped[x_col]]
            y_vals = grouped[val_col].to_numpy(dtype=float)
            use_markers = show_markers if show_markers is not None else (len(x_vals) <= 35)
            ax.plot(range(len(x_vals)), y_vals, marker="o" if use_markers else None, markersize=4.5, linewidth=2.4, color="#3765E8")
            if chart_type == "Area Chart":
                ax.fill_between(range(len(x_vals)), y_vals, alpha=0.18, color="#3765E8")
            step = max(1, len(x_vals) // 10)
            ax.set_xticks(range(0, len(x_vals), step))
            ax.set_xticklabels([x_vals[i] for i in range(0, len(x_vals), step)], rotation=25, ha="right", fontsize=8)
            ax.set_ylabel(val_col)
            ax.set_title(title or f"{val_col} over {x_col}", fontsize=12, fontweight="bold", color="#17243A")

        elif chart_type in {"Pie Chart", "Donut Chart"}:
            grouped, val_col = _aggregate_frame(df, [x_col], y_col, aggregation)
            grouped = grouped[grouped[val_col] > 0]
            grouped, _ = _sort_grouped_frame(grouped, x_col, val_col, sort_by="value_desc" if sort_by == "auto" else sort_by)
            grouped = grouped.head(8)
            wedge_props = {"width": 0.44, "edgecolor": "white"} if chart_type == "Donut Chart" else {"edgecolor": "white"}
            ax.pie(
                grouped[val_col],
                labels=grouped[x_col].astype(str),
                autopct="%1.1f%%",
                colors=SAAS_PALETTE[: len(grouped)],
                wedgeprops=wedge_props,
                textprops={"fontsize": 8.5, "color": "#17243A"},
            )
            ax.set_title(title or f"{val_col} Share by {x_col}", fontsize=12, fontweight="bold", color="#17243A")

        elif chart_type == "Scatter Plot":
            sample = df[[x_col, y_col]].apply(pd.to_numeric, errors="coerce").dropna().head(3000)
            ax.scatter(sample[x_col], sample[y_col], color="#3765E8", alpha=0.72, s=36, edgecolors="white", linewidths=0.5)
            ax.set_xlabel(x_col)
            ax.set_ylabel(y_col)
            ax.set_title(title or f"{y_col} vs {x_col}", fontsize=12, fontweight="bold", color="#17243A")

        elif chart_type in {"Histogram", "Distribution Plot"}:
            vals = pd.to_numeric(df[x_col], errors="coerce").dropna()
            ax.hist(vals, bins=25, density=(chart_type == "Distribution Plot"), color="#7955D9", alpha=0.78, edgecolor="white")
            if chart_type == "Distribution Plot" and len(vals) >= 5 and vals.nunique() > 1:
                xs = np.linspace(float(vals.min()), float(vals.max()), 200)
                kde = gaussian_kde(vals)
                ax.plot(xs, kde(xs), color="#3765E8", linewidth=2.2)
            ax.set_xlabel(x_col)
            ax.set_title(title or f"{chart_type}: {x_col}", fontsize=12, fontweight="bold", color="#17243A")

        elif chart_type == "Box Plot":
            if x_col and x_col != "None" and x_col in df.columns:
                top_groups = df[x_col].astype(str).value_counts().head(8).index.tolist()
                data = [pd.to_numeric(df[df[x_col].astype(str) == g][y_col], errors="coerce").dropna().to_numpy() for g in top_groups]
                ax.boxplot(data, tick_labels=top_groups, patch_artist=True)
                plt.xticks(rotation=20, ha="right", fontsize=8)
            else:
                vals = pd.to_numeric(df[y_col], errors="coerce").dropna().to_numpy()
                ax.boxplot(vals, patch_artist=True)
            ax.set_ylabel(y_col)
            ax.set_title(title or f"Box Plot of {y_col}", fontsize=12, fontweight="bold", color="#17243A")

        elif chart_type in {"Correlation Matrix", "Correlation Heatmap"}:
            col_types = classify_column_types(df)
            num_cols = col_types["numeric"][:10]
            corr = df[num_cols].apply(pd.to_numeric, errors="coerce").corr().round(2)
            im = ax.imshow(corr.values, cmap="coolwarm", vmin=-1, vmax=1, aspect="auto")
            fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
            ax.set_xticks(range(len(corr.columns)))
            ax.set_yticks(range(len(corr.index)))
            ax.set_xticklabels(corr.columns, rotation=30, ha="right", fontsize=8)
            ax.set_yticklabels(corr.index, fontsize=8)
            for i in range(len(corr.index)):
                for j in range(len(corr.columns)):
                    ax.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center", va="center", fontsize=7.5, color="#17243A")
            ax.set_title(title or "Correlation Matrix", fontsize=12, fontweight="bold", color="#17243A")

        elif chart_type == "Heatmap":
            top_x = df[x_col].astype(str).value_counts().head(10).index
            top_y = df[y_col].astype(str).value_counts().head(10).index
            sub = df[df[x_col].astype(str).isin(top_x) & df[y_col].astype(str).isin(top_y)]
            ct = pd.crosstab(sub[y_col].astype(str), sub[x_col].astype(str))
            im = ax.imshow(ct.values, cmap="Blues", aspect="auto")
            fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
            ax.set_xticks(range(len(ct.columns)))
            ax.set_yticks(range(len(ct.index)))
            ax.set_xticklabels(ct.columns, rotation=30, ha="right", fontsize=8)
            ax.set_yticklabels(ct.index, fontsize=8)
            ax.set_title(title or f"{y_col} vs {x_col} Heatmap", fontsize=12, fontweight="bold", color="#17243A")

        ax.grid(axis="y", linestyle="--", alpha=0.35, color="#CBD5E1")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        plt.tight_layout()

        buf = io.BytesIO()
        out_fmt = "svg" if fmt.lower() == "svg" else "png"
        fig.savefig(buf, format=out_fmt, bbox_inches="tight")
        return buf.getvalue()
    finally:
        plt.close(fig)


def generate_summary_chart_images(df: pd.DataFrame) -> list[tuple[str, bytes]]:
    """Render up to 2 crisp Matplotlib PNG charts for embedding inside PDF reports."""
    images: list[tuple[str, bytes]] = []
    col_types = classify_column_types(df)

    if col_types["datetime"] and col_types["numeric"]:
        try:
            png = render_chart_image_bytes(
                df,
                "Area Chart",
                x_col=col_types["datetime"][0],
                y_col=col_types["numeric"][0],
                title=f"Trend: {col_types['numeric'][0]} over {col_types['datetime'][0]}",
                date_granularity="monthly",
            )
            images.append((f"Trend of {col_types['numeric'][0]}", png))
        except Exception:
            pass

    if col_types["categorical"] and col_types["numeric"]:
        cat_col = next(
            (c for c in col_types["categorical"] if 2 <= df[c].nunique(dropna=True) <= 25),
            col_types["categorical"][0],
        )
        try:
            png = render_chart_image_bytes(
                df,
                "Bar Chart",
                x_col=cat_col,
                y_col=col_types["numeric"][0],
                top_n=8,
                title=f"Top {cat_col} by {col_types['numeric'][0]}",
            )
            images.append((f"Top {cat_col} by {col_types['numeric'][0]}", png))
        except Exception:
            pass

    if len(images) < 2 and col_types["numeric"]:
        try:
            png = render_chart_image_bytes(
                df,
                "Distribution Plot",
                x_col=col_types["numeric"][0],
                title=f"Distribution of {col_types['numeric'][0]}",
            )
            images.append((f"Distribution of {col_types['numeric'][0]}", png))
        except Exception:
            pass

    return images[:2]


def _format_date_label(val: Any, gran: str) -> str:
    if isinstance(val, pd.Timestamp):
        if gran == "monthly":
            return val.strftime("%b %Y")
        return val.strftime("%Y-%m-%d")
    return str(val)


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
    horizontal: bool = False,
    date_granularity: str = "auto",
    sort_by: str = "auto",
) -> tuple[go.Figure, str, bool]:
    is_date = is_datetime_column(df, x_col)
    work_df = df
    gran = ""
    tick_fmt = ""
    ordered_labels = None

    if is_date:
        work_df, gran, tick_fmt, ordered_labels = _prepare_date_bucketed_frame(df, x_col, date_granularity)

    group_cols = [x_col] + ([color_col] if color_col and color_col != x_col else [])
    grouped, value_col = _aggregate_frame(work_df, group_cols, y_col, aggregation)

    if not is_date:
        if not color_col:
            grouped, cat_order = _sort_grouped_frame(grouped, x_col, value_col, sort_by=sort_by, is_date_x=False)
            grouped = grouped.head(top_n)
            cat_order = grouped[x_col].astype(str).tolist()
        else:
            top_cats = grouped.groupby(x_col)[value_col].sum().sort_values(ascending=False).head(top_n).index
            grouped = grouped[grouped[x_col].isin(top_cats)]
            grouped, cat_order = _sort_grouped_frame(grouped, x_col, value_col, sort_by=sort_by, is_date_x=False)
    else:
        grouped, cat_order = _sort_grouped_frame(
            grouped, x_col, value_col, sort_by=sort_by, is_date_x=True, ordered_date_labels=ordered_labels
        )

    agg_label = "Count" if value_col == "Count" else aggregation.title()
    gran_suffix = f" ({gran.title()})" if gran else ""
    chart_title = title or f"{agg_label} of {value_col} by {x_col}{gran_suffix}"

    if horizontal:
        if sort_by == "auto" and not is_date:
            grouped = grouped.sort_values(by=value_col, ascending=True)
            cat_order = grouped[x_col].astype(str).drop_duplicates().tolist()
        fig = px.bar(
            grouped,
            x=value_col,
            y=x_col,
            color=color_col,
            orientation="h",
            barmode="group",
            color_discrete_sequence=SAAS_PALETTE,
            title=chart_title,
        )
        if cat_order:
            fig.update_yaxes(categoryorder="array", categoryarray=cat_order)
    else:
        fig = px.bar(
            grouped,
            x=x_col,
            y=value_col,
            color=color_col,
            barmode="group",
            color_discrete_sequence=SAAS_PALETTE,
            title=chart_title,
        )
        if cat_order:
            fig.update_xaxes(categoryorder="array", categoryarray=cat_order)

    fig.update_traces(marker_line_width=0)
    return fig, tick_fmt, is_date


def _build_line_chart(
    df: pd.DataFrame,
    x_col: str,
    y_col: str | None,
    color_col: str | None,
    aggregation: str,
    title: str | None,
    area: bool = False,
    date_granularity: str = "auto",
    sort_by: str = "auto",
    show_markers: bool | None = None,
) -> tuple[go.Figure, str, bool]:
    is_date = is_datetime_column(df, x_col)
    work_df = df
    gran = ""
    tick_fmt = ""
    ordered_labels = None

    if is_date:
        work_df, gran, tick_fmt, ordered_labels = _prepare_date_bucketed_frame(df, x_col, date_granularity)

    group_cols = [x_col] + ([color_col] if color_col and color_col != x_col else [])
    grouped, value_col = _aggregate_frame(work_df, group_cols, y_col, aggregation)
    grouped, cat_order = _sort_grouped_frame(
        grouped, x_col, value_col, sort_by=sort_by, is_date_x=is_date, ordered_date_labels=ordered_labels
    )

    n_points = grouped[x_col].nunique()
    use_markers = show_markers if show_markers is not None else (n_points <= 35)

    agg_label = "Count" if value_col == "Count" else aggregation.title()
    gran_suffix = f" ({gran.title()})" if gran else ""
    chart_title = title or f"{agg_label} of {value_col} over {x_col}{gran_suffix}"

    if area:
        fig = px.area(
            grouped,
            x=x_col,
            y=value_col,
            color=color_col,
            markers=use_markers,
            color_discrete_sequence=SAAS_PALETTE,
            title=chart_title,
        )
    else:
        fig = px.line(
            grouped,
            x=x_col,
            y=value_col,
            color=color_col,
            markers=use_markers,
            color_discrete_sequence=SAAS_PALETTE,
            title=chart_title,
        )

    fig.update_traces(line=dict(width=2.6), marker=dict(size=6))
    if cat_order:
        fig.update_xaxes(categoryorder="array", categoryarray=cat_order)
    return fig, tick_fmt, is_date


def _build_pie_chart(
    df: pd.DataFrame,
    x_col: str,
    y_col: str | None,
    aggregation: str,
    top_n: int,
    title: str | None,
    hole: float = 0.0,
    sort_by: str = "auto",
) -> go.Figure:
    grouped, value_col = _aggregate_frame(df, [x_col], y_col, aggregation)
    grouped = grouped[grouped[value_col] > 0]
    grouped, _ = _sort_grouped_frame(
        grouped, x_col, value_col, sort_by="value_desc" if sort_by == "auto" else sort_by
    )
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
        hole=hole,
        color_discrete_sequence=SAAS_PALETTE,
        title=chart_title,
    )
    fig.update_traces(textposition="inside", textinfo="percent+label")
    return fig


def _build_distribution_plot(df: pd.DataFrame, x_col: str, title: str | None) -> go.Figure:
    vals = pd.to_numeric(df[x_col], errors="coerce").dropna()
    fig = go.Figure()
    fig.add_trace(
        go.Histogram(
            x=vals,
            histnorm="probability density",
            name="Histogram",
            marker_color="#7955D9",
            opacity=0.65,
        )
    )
    if len(vals) >= 5 and vals.nunique() > 1:
        xs = np.linspace(float(vals.min()), float(vals.max()), 180)
        kde = gaussian_kde(vals)
        fig.add_trace(
            go.Scatter(
                x=xs,
                y=kde(xs),
                mode="lines",
                name="Density Curve",
                line=dict(color="#3765E8", width=3),
            )
        )
    fig.update_layout(title=title or f"Distribution & Density of {x_col}", barmode="overlay")
    return fig


def _build_2d_heatmap(df: pd.DataFrame, x_col: str, y_col: str, title: str | None) -> go.Figure:
    top_x = df[x_col].astype(str).value_counts().head(12).index
    top_y = df[y_col].astype(str).value_counts().head(12).index
    sub = df[df[x_col].astype(str).isin(top_x) & df[y_col].astype(str).isin(top_y)]
    ct = pd.crosstab(sub[y_col].astype(str), sub[x_col].astype(str))
    return px.imshow(
        ct,
        text_auto=True,
        aspect="auto",
        color_continuous_scale="Blues",
        title=title or f"Frequency Heatmap: {y_col} vs {x_col}",
    )


def _sanitize_json_numbers(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _sanitize_json_numbers(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json_numbers(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [_sanitize_json_numbers(v) for v in obj.tolist()]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        return None if (np.isnan(obj) or np.isinf(obj)) else float(obj)
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    return obj


def figure_to_html_bytes(fig: go.Figure) -> bytes:
    """Export an interactive Plotly chart as standalone HTML bytes."""
    return fig.to_html(include_plotlyjs="cdn", full_html=True).encode("utf-8")
