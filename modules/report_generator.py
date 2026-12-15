"""Professional ReportLab PDF report generator: complete reports, presets, and single/multi-chart PDFs."""

from __future__ import annotations

import io
from datetime import datetime
from typing import Any

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from modules.data_analyzer import (
    compute_automated_findings,
    compute_missing_analysis,
    compute_numeric_summary,
    compute_overview_metrics,
)
from modules.visualization import generate_summary_chart_images, render_chart_image_bytes


def generate_single_chart_pdf(
    df: pd.DataFrame,
    dataset_name: str,
    chart_type: str,
    x_col: str | None = None,
    y_col: str | None = None,
    color_col: str | None = None,
    aggregation: str = "sum",
    top_n: int = 12,
    title: str | None = None,
    date_granularity: str = "auto",
    sort_by: str = "auto",
    show_markers: bool | None = None,
) -> bytes:
    """Export an individual visualization chart as a polished single-page PDF."""
    return generate_multi_chart_pdf(
        df=df,
        dataset_name=dataset_name,
        chart_configs=[
            {
                "chart_type": chart_type,
                "x_col": x_col,
                "y_col": y_col,
                "color_col": color_col,
                "aggregation": aggregation,
                "top_n": top_n,
                "title": title or chart_type,
                "date_granularity": date_granularity,
                "sort_by": sort_by,
                "show_markers": show_markers,
            }
        ],
    )


def generate_multi_chart_pdf(
    df: pd.DataFrame,
    dataset_name: str,
    chart_configs: list[dict[str, Any]],
) -> bytes:
    """Bundle one or multiple selected interactive charts into a clean ReportLab PDF."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.6 * inch,
        leftMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title=f"AI Data Analyst Charts - {dataset_name}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ChartPdfTitle",
        parent=styles["Title"],
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#17243A"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "ChartPdfSub",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#8290A5"),
        spaceAfter=14,
    )
    h2_style = ParagraphStyle(
        "ChartHeading",
        parent=styles["Heading2"],
        fontSize=12.5,
        textColor=colors.HexColor("#3765E8"),
        spaceBefore=8,
        spaceAfter=6,
    )

    story: list[Any] = [
        Paragraph("AI Data Analyst — Visualization Export", title_style),
        Paragraph(
            f"<b>Dataset:</b> {_escape_html(dataset_name)} &nbsp;|&nbsp; "
            f"<b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} &nbsp;|&nbsp; "
            f"<b>Charts:</b> {len(chart_configs)}",
            sub_style,
        ),
    ]

    for idx, cfg in enumerate(chart_configs, start=1):
        png_bytes = render_chart_image_bytes(
            df=df,
            chart_type=cfg.get("chart_type", "Bar Chart"),
            x_col=cfg.get("x_col"),
            y_col=cfg.get("y_col"),
            color_col=cfg.get("color_col"),
            aggregation=cfg.get("aggregation", "sum"),
            top_n=int(cfg.get("top_n", 12)),
            title=cfg.get("title"),
            fmt="png",
            date_granularity=cfg.get("date_granularity", "auto"),
            sort_by=cfg.get("sort_by", "auto"),
            show_markers=cfg.get("show_markers"),
        )
        chart_title = cfg.get("title") or cfg.get("chart_type", f"Chart {idx}")
        story.append(Paragraph(f"{idx}. {_escape_html(chart_title)}", h2_style))
        story.append(Image(io.BytesIO(png_bytes), width=7.0 * inch, height=3.75 * inch))
        story.append(Spacer(1, 12))

    doc.build(story)
    return buffer.getvalue()


def generate_pdf_report(
    df: pd.DataFrame,
    dataset_name: str,
    ai_insights_text: str | None = None,
    recommendations_text: str | None = None,
    include_charts: bool = True,
    report_type: str = "complete",
    extra_chart_configs: list[dict[str, Any]] | None = None,
) -> bytes:
    """Create a styled multi-section PDF analytics report using ReportLab."""
    buffer = io.BytesIO()
    report_titles = {
        "complete": "AI Data Analyst — Complete Analytics Report",
        "executive": "AI Data Analyst — Executive Summary Report",
        "statistical": "AI Data Analyst — Statistical Analysis Report",
        "quality": "AI Data Analyst — Data Quality Audit Report",
    }
    doc_title = report_titles.get(report_type, report_titles["complete"])

    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.6 * inch,
        leftMargin=0.6 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.6 * inch,
        title=f"{doc_title} - {dataset_name}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontSize=19,
        leading=23,
        textColor=colors.HexColor("#17243A"),
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#8290A5"),
        spaceAfter=14,
    )
    h2_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#3765E8"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "ReportBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#17243A"),
        spaceAfter=5,
    )

    story: list[Any] = []
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    overview = compute_overview_metrics(df)

    story.append(Paragraph(doc_title, title_style))
    story.append(
        Paragraph(
            f"<b>Dataset:</b> {_escape_html(dataset_name)} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>Generated:</b> {generated_at}",
            subtitle_style,
        )
    )

    # 1. Overview KPIs
    story.append(Paragraph("1. Dataset Overview & KPIs", h2_style))
    overview_rows = [
        ["Metric", "Value", "Metric", "Value"],
        ["Total Records", f"{overview['total_rows']:,}", "Total Columns", f"{overview['total_columns']:,}"],
        [
            "Missing Cells",
            f"{overview['total_missing']:,} ({overview['missing_pct']}%)",
            "Duplicate Rows",
            f"{overview['duplicate_rows']:,}",
        ],
        [
            "Numeric Columns",
            f"{overview['numeric_count']}",
            "Categorical / Date / Bool",
            f"{overview['categorical_count']} / {overview['datetime_count']} / {overview['boolean_count']}",
        ],
    ]
    story.append(_styled_table(overview_rows, col_widths=[1.55 * inch, 2.0 * inch, 1.75 * inch, 1.9 * inch]))
    story.append(Spacer(1, 10))

    # 2. Statistical Summary
    if report_type in {"complete", "statistical"}:
        story.append(Paragraph("2. Statistical Summary (Numeric Columns)", h2_style))
        num_summary = compute_numeric_summary(df)
        if num_summary.empty:
            story.append(Paragraph("No numeric columns were detected in this dataset.", body_style))
        else:
            display_cols = ["Column", "Count", "Mean", "Median", "Std Dev", "Min", "Max"]
            trimmed = num_summary[display_cols].head(15)
            table_data = [display_cols]
            for _, row in trimmed.iterrows():
                table_data.append(
                    [
                        str(row["Column"])[:22],
                        f"{int(row['Count']):,}",
                        _fmt_num(row["Mean"]),
                        _fmt_num(row["Median"]),
                        _fmt_num(row["Std Dev"]),
                        _fmt_num(row["Min"]),
                        _fmt_num(row["Max"]),
                    ]
                )
            story.append(
                _styled_table(
                    table_data,
                    col_widths=[1.8 * inch, 0.75 * inch, 0.9 * inch, 0.9 * inch, 0.95 * inch, 0.95 * inch, 0.95 * inch],
                )
            )
        story.append(Spacer(1, 10))

    # 3. Data Quality & Missing Value Analysis
    if report_type in {"complete", "quality", "statistical"}:
        story.append(Paragraph("3. Data Quality & Missing Value Analysis", h2_style))
        missing_df = compute_missing_analysis(df)
        missing_nonzero = missing_df[missing_df["Missing Values"] > 0]
        if missing_nonzero.empty:
            story.append(Paragraph("All columns are complete with 0 missing values.", body_style))
        else:
            m_rows = [["Column", "Data Type", "Present", "Missing", "Missing (%)"]]
            for _, row in missing_nonzero.head(14).iterrows():
                m_rows.append(
                    [
                        str(row["Column"])[:28],
                        str(row["Dtype"]),
                        f"{int(row['Present Values']):,}",
                        f"{int(row['Missing Values']):,}",
                        f"{row['Missing (%)']}%",
                    ]
                )
            story.append(
                _styled_table(m_rows, col_widths=[2.3 * inch, 1.2 * inch, 1.15 * inch, 1.15 * inch, 1.4 * inch])
            )
        story.append(Spacer(1, 10))

    # 4. Statistical Findings
    story.append(Paragraph("4. Verified Statistical Findings (Pandas)", h2_style))
    findings = compute_automated_findings(df)
    if not findings:
        story.append(Paragraph("No automated anomalies or highlights were triggered.", body_style))
    else:
        for f in findings[:8]:
            story.append(
                Paragraph(
                    f"• <b>[{_escape_html(f['category'])}] {_escape_html(f['title'])}:</b> "
                    f"{_escape_html(f['evidence'])}",
                    body_style,
                )
            )
    story.append(Spacer(1, 8))

    # 5. Embedded Visualizations
    if include_charts and report_type in {"complete", "executive", "statistical"}:
        chart_images: list[tuple[str, bytes]] = []
        if extra_chart_configs:
            for cfg in extra_chart_configs[:4]:
                try:
                    png = render_chart_image_bytes(
                        df=df,
                        chart_type=cfg.get("chart_type", "Bar Chart"),
                        x_col=cfg.get("x_col"),
                        y_col=cfg.get("y_col"),
                        color_col=cfg.get("color_col"),
                        aggregation=cfg.get("aggregation", "sum"),
                        top_n=int(cfg.get("top_n", 12)),
                        title=cfg.get("title"),
                        fmt="png",
                    )
                    chart_images.append((cfg.get("title") or cfg.get("chart_type", "Chart"), png))
                except Exception:
                    pass
        if not chart_images:
            chart_images = generate_summary_chart_images(df)

        if chart_images:
            story.append(Paragraph("5. Key Visualizations", h2_style))
            for chart_title, png_bytes in chart_images:
                story.append(Paragraph(f"<b>{_escape_html(chart_title)}</b>", body_style))
                story.append(Image(io.BytesIO(png_bytes), width=6.8 * inch, height=3.4 * inch))
                story.append(Spacer(1, 8))

    # 6. AI Insights & Recommendations
    if report_type in {"complete", "executive"}:
        story.append(Paragraph("6. AI-Generated Insights & Recommendations", h2_style))
        if ai_insights_text and ai_insights_text.strip():
            for para in _markdown_to_paragraphs(ai_insights_text):
                story.append(Paragraph(para, body_style))
        else:
            story.append(
                Paragraph(
                    "AI narrative commentary was not generated prior to export; verified Pandas findings are summarized above.",
                    body_style,
                )
            )

    if recommendations_text and recommendations_text.strip():
        story.append(Spacer(1, 6))
        story.append(Paragraph("7. Analyst Notes & Recommendations", h2_style))
        for para in _markdown_to_paragraphs(recommendations_text):
            story.append(Paragraph(para, body_style))

    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "<i>Note: Statistical summaries are computed deterministically with Pandas/NumPy. AI-generated interpretations and recommendations should be reviewed against business context.</i>",
            subtitle_style,
        )
    )

    doc.build(story)
    return buffer.getvalue()


def _styled_table(data: list[list[str]], col_widths: list[float]) -> Table:
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#3765E8")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("TOPPADDING", (0, 0), (-1, 0), 6),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 8.5),
                ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor("#17243A")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F6F8FC")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E8EDF4")),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 1), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 4),
            ]
        )
    )
    return tbl


def _fmt_num(val: Any) -> str:
    if pd.isna(val):
        return "N/A"
    try:
        return f"{float(val):,.2f}"
    except Exception:
        return str(val)


def _escape_html(text: str) -> str:
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _markdown_to_paragraphs(md_text: str) -> list[str]:
    paragraphs: list[str] = []
    for raw_line in md_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        cleaned = _escape_html(line).lstrip("#").strip()
        while "**" in cleaned:
            cleaned = cleaned.replace("**", "<b>", 1)
            if "**" in cleaned:
                cleaned = cleaned.replace("**", "</b>", 1)
            else:
                cleaned = cleaned.replace("<b>", "", 1)
        cleaned = cleaned.replace("`", "")
        if cleaned.startswith("- ") or cleaned.startswith("* "):
            cleaned = "• " + cleaned[2:]
        paragraphs.append(cleaned)
    return paragraphs
