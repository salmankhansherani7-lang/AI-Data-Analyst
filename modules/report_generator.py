"""Professional ReportLab PDF report generator."""

from __future__ import annotations

import io
from datetime import datetime
from typing import Any

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from modules.data_analyzer import (
    compute_automated_findings,
    compute_missing_analysis,
    compute_numeric_summary,
    compute_overview_metrics,
)
from modules.visualization import generate_summary_chart_images


def generate_pdf_report(
    df: pd.DataFrame,
    dataset_name: str,
    ai_insights_text: str | None = None,
    recommendations_text: str | None = None,
    include_charts: bool = True,
) -> bytes:
    """Create a styled multi-section PDF analytics report using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.6 * inch,
        leftMargin=0.6 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.6 * inch,
        title=f"AI Data Analyst Report - {dataset_name}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#475569"),
        spaceAfter=14,
    )
    h2_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#1D4ED8"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "ReportBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=5,
    )

    story: list[Any] = []
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    overview = compute_overview_metrics(df)

    # Header Banner
    story.append(Paragraph("AI Data Analyst — Executive Analytics Report", title_style))
    story.append(
        Paragraph(
            f"<b>Dataset:</b> {_escape_html(dataset_name)} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>Generated:</b> {generated_at}",
            subtitle_style,
        )
    )

    # 1. Dataset Overview Table
    story.append(Paragraph("1. Dataset Overview", h2_style))
    overview_rows = [
        ["Metric", "Value", "Metric", "Value"],
        ["Total Rows", f"{overview['total_rows']:,}", "Total Columns", f"{overview['total_columns']:,}"],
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

    # 3. Missing Value Analysis
    story.append(Paragraph("3. Missing Value Analysis", h2_style))
    missing_df = compute_missing_analysis(df)
    missing_nonzero = missing_df[missing_df["Missing Values"] > 0]
    if missing_nonzero.empty:
        story.append(Paragraph("All columns are complete with 0 missing values.", body_style))
    else:
        m_rows = [["Column", "Data Type", "Present", "Missing", "Missing (%)"]]
        for _, row in missing_nonzero.head(12).iterrows():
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

    # 4. Important Statistical Findings
    story.append(Paragraph("4. Important Statistical Findings (Verified via Pandas)", h2_style))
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

    # 5. Visualizations
    if include_charts:
        chart_images = generate_summary_chart_images(df)
        if chart_images:
            story.append(Paragraph("5. Key Visualizations", h2_style))
            for chart_title, png_bytes in chart_images:
                story.append(Paragraph(f"<b>{_escape_html(chart_title)}</b>", body_style))
                img = Image(io.BytesIO(png_bytes), width=6.8 * inch, height=3.0 * inch)
                story.append(img)
                story.append(Spacer(1, 8))

    # 6. AI-Generated Insights & Recommendations
    story.append(Paragraph("6. AI-Generated Insights & Recommendations", h2_style))
    if ai_insights_text and ai_insights_text.strip():
        for para in _markdown_to_paragraphs(ai_insights_text):
            story.append(Paragraph(para, body_style))
    else:
        story.append(
            Paragraph(
                "AI narrative insights were not generated prior to export. Run 'Generate AI Insights' on the AI Insights page to include Gemini commentary.",
                body_style,
            )
        )

    if recommendations_text and recommendations_text.strip():
        story.append(Spacer(1, 6))
        story.append(Paragraph("7. Recommendations", h2_style))
        for para in _markdown_to_paragraphs(recommendations_text):
            story.append(Paragraph(para, body_style))

    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "<i>Note: Statistical summaries are computed deterministically with Pandas/NumPy. AI-generated interpretations and business recommendations should be verified by domain stakeholders before making critical decisions.</i>",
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
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("TOPPADDING", (0, 0), (-1, 0), 6),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 8.5),
                ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor("#0F172A")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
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
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _markdown_to_paragraphs(md_text: str) -> list[str]:
    paragraphs: list[str] = []
    for raw_line in md_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        cleaned = _escape_html(line)
        cleaned = cleaned.lstrip("#").strip()
        # Basic bold conversion **text** -> <b>text</b>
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
