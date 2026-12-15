"""Repaired Google Gemini AI integration with model fallback, retries, chart/table intents, and Pandas fallback."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from modules.config import (
    AVAILABLE_GEMINI_MODELS,
    DEFAULT_GEMINI_MODEL,
    MAX_AI_SAMPLE_ROWS,
    get_configured_api_key,
)
from modules.data_analyzer import (
    compute_automated_findings,
    compute_correlation_matrix,
    compute_missing_analysis,
    compute_numeric_summary,
    compute_overview_metrics,
    compute_time_trend_summary,
    run_safe_analytical_query,
)
from modules.security import (
    contains_code_execution_attempt,
    detect_sensitive_columns,
    redact_secrets_from_text,
    redact_sensitive_columns,
    sanitize_user_prompt,
)
from modules.visualization import build_chart_payload

SYSTEM_PROMPT = """You are a Senior Data Analyst AI assisting a business user.
CRITICAL ACCURACY & SAFETY RULES:
1. Base every numerical figure strictly on the Verified Pandas Statistics, Verified Query Facts, and Document Excerpts provided in the prompt. NEVER invent or estimate numbers not present in the context.
2. If the requested metric or column is missing or unavailable in the provided context, explicitly state what is unavailable instead of guessing.
3. Never generate or ask the user to run arbitrary Python or SQL code.
4. Distinguish clearly between verified statistical facts from the data and your business interpretation or recommendation.
5. Keep responses crisp, structured with clear bullet points, exact supporting figures, and 2-3 suggested follow-up questions at the end.
"""


@dataclass
class AIResponse:
    """Structured response returned by AI Assistant or local Pandas fallback."""

    answer: str
    used_gemini: bool
    model_used: str
    verified_facts: dict[str, Any] = field(default_factory=dict)
    table_data: list[dict[str, Any]] = field(default_factory=list)
    table_caption: str = ""
    chart_payload: dict[str, Any] | None = None
    follow_up_questions: list[str] = field(default_factory=list)
    error_message: str | None = None
    redacted_columns: list[str] = field(default_factory=list)


def test_gemini_connection(
    api_key: str | None = None,
    model: str = DEFAULT_GEMINI_MODEL,
) -> tuple[bool, str]:
    """Verify Google Gemini API connectivity with timeout and safe secret masking."""
    resolved_key = get_configured_api_key(api_key)
    if not resolved_key:
        return False, "No Gemini API key is configured. Add GEMINI_API_KEY in .env or Settings."

    candidate_models = _model_fallback_sequence(model)
    last_error = ""
    for candidate in candidate_models:
        try:
            text = _invoke_gemini(
                api_key=resolved_key,
                model=candidate,
                prompt="Reply with exactly: CONNECTION_OK",
                system_instruction="Respond concisely.",
                max_tokens=20,
                temperature=0.0,
            )
            if text:
                if candidate != model:
                    return (
                        True,
                        f"Connected via fallback model '{candidate}' (configured '{model}' was unavailable for this key).",
                    )
                return True, f"Connected successfully to Google Gemini ({candidate})."
        except Exception as exc:
            last_error = _classify_gemini_error(exc, candidate)
            if _is_model_not_found(exc):
                continue
            return False, last_error

    return False, last_error or f"Could not connect to Gemini model '{model}'."


def check_gemini_health(api_key: str | None = None, model: str = DEFAULT_GEMINI_MODEL) -> dict[str, Any]:
    """Return structured health status for Settings diagnostics."""
    resolved_key = get_configured_api_key(api_key)
    if not resolved_key:
        return {
            "configured": False,
            "connected": False,
            "active_model": None,
            "message": "No Gemini API key configured.",
            "available_models": AVAILABLE_GEMINI_MODELS,
        }
    ok, msg = test_gemini_connection(api_key=resolved_key, model=model)
    return {
        "configured": True,
        "connected": ok,
        "active_model": model if ok else None,
        "message": msg,
        "available_models": AVAILABLE_GEMINI_MODELS,
    }


def build_dataset_ai_context(
    df: pd.DataFrame,
    dataset_name: str,
    redact_sensitive: bool = True,
    document_info: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Build bounded, privacy-conscious analytical context using precomputed Pandas statistics."""
    sensitive_hits = detect_sensitive_columns(df)
    sensitive_cols = [item["column"] for item in sensitive_hits]
    sample_source = redact_sensitive_columns(df, sensitive_cols) if (redact_sensitive and sensitive_cols) else df

    overview = compute_overview_metrics(df)
    numeric_summary = compute_numeric_summary(df)
    missing_df = compute_missing_analysis(df)
    _, strong_corrs = compute_correlation_matrix(df)
    trends = compute_time_trend_summary(df)
    findings = compute_automated_findings(df)

    sample_rows = sample_source.head(MAX_AI_SAMPLE_ROWS).astype(object).fillna("NULL").astype(str).to_dict(orient="records")

    context: dict[str, Any] = {
        "dataset_name": dataset_name,
        "overview": {
            "total_rows": overview["total_rows"],
            "total_columns": overview["total_columns"],
            "total_missing": overview["total_missing"],
            "missing_pct": overview["missing_pct"],
            "duplicate_rows": overview["duplicate_rows"],
            "numeric_columns": overview["column_types"]["numeric"],
            "categorical_columns": overview["column_types"]["categorical"],
            "datetime_columns": overview["column_types"]["datetime"],
        },
        "numeric_summary": numeric_summary.head(15).to_dict(orient="records") if not numeric_summary.empty else [],
        "missing_columns": missing_df[missing_df["Missing Values"] > 0].head(10).to_dict(orient="records"),
        "top_correlations": strong_corrs[:6],
        "time_trends": trends[:2],
        "statistical_findings": findings[:8],
        "sample_rows": sample_rows,
    }
    if document_info and document_info.get("is_document"):
        context["document_metadata"] = {
            "doc_type": document_info.get("doc_type"),
            "page_count": document_info.get("page_count"),
            "word_count": document_info.get("word_count"),
            "table_count": document_info.get("table_count"),
            "ocr_used": document_info.get("ocr_used"),
        }
    return context, sensitive_cols


def ask_dataset_question(
    df: pd.DataFrame,
    dataset_name: str,
    question: str,
    api_key: str | None = None,
    model: str = DEFAULT_GEMINI_MODEL,
    chat_history: list[dict[str, str]] | None = None,
    redact_sensitive: bool = True,
    document_info: dict[str, Any] | None = None,
    chart_context: dict[str, Any] | None = None,
) -> AIResponse:
    """Answer natural language questions using Pandas computations + Gemini explanation + optional charts/tables."""
    clean_q = sanitize_user_prompt(question)
    if not clean_q:
        return AIResponse(
            answer="Please enter a question about your dataset.",
            used_gemini=False,
            model_used="local",
            error_message="Empty question.",
        )

    if contains_code_execution_attempt(clean_q):
        return AIResponse(
            answer="For security reasons, code execution or database modification commands are not permitted. Please ask an analytical question in plain English.",
            used_gemini=False,
            model_used="security-guard",
            error_message="Blocked unsafe query pattern.",
        )

    verified_facts = run_safe_analytical_query(df, clean_q, document_info=document_info)
    dataset_context, redacted_cols = build_dataset_ai_context(
        df=df,
        dataset_name=dataset_name,
        redact_sensitive=redact_sensitive,
        document_info=document_info,
    )
    follow_ups = _suggest_follow_up_questions(df, document_info)

    # Generate interactive chart payload if the user asked for a visualization
    chart_payload: dict[str, Any] | None = None
    suggested_chart = verified_facts.get("suggested_chart")
    if suggested_chart:
        payload, _ = build_chart_payload(
            df=df,
            chart_type=suggested_chart["chart_type"],
            x_col=suggested_chart.get("x_col"),
            y_col=suggested_chart.get("y_col"),
            aggregation=suggested_chart.get("aggregation", "sum"),
        )
        chart_payload = payload

    table_data = verified_facts.get("table_data", [])
    table_caption = verified_facts.get("table_caption", "")

    resolved_key = get_configured_api_key(api_key)
    if not resolved_key:
        fallback_text = _build_local_qa_fallback(clean_q, dataset_name, verified_facts, dataset_context)
        return AIResponse(
            answer=fallback_text,
            used_gemini=False,
            model_used="local-pandas-fallback",
            verified_facts=verified_facts,
            table_data=table_data,
            table_caption=table_caption,
            chart_payload=chart_payload,
            follow_up_questions=follow_ups,
            error_message="Gemini API key not configured — showing verified local Pandas analysis.",
            redacted_columns=redacted_cols,
        )

    history_snippet = ""
    if chat_history:
        recent = chat_history[-4:]
        history_snippet = "\n".join(
            f"{msg.get('role', 'user').upper()}: {sanitize_user_prompt(msg.get('content', ''), 400)}"
            for msg in recent
        )

    chart_explain_block = (
        f"\nACTIVE VISUALIZATION CONTEXT:\n{json.dumps(chart_context, default=str)}\n"
        if chart_context
        else ""
    )

    prompt = (
        f"DATASET CONTEXT (Verified via Pandas):\n{json.dumps(dataset_context, default=str)}\n\n"
        f"VERIFIED QUERY COMPUTATIONS FOR THIS QUESTION:\n{json.dumps(verified_facts, default=str)}\n"
        f"{chart_explain_block}\n"
        f"RECENT CONVERSATION:\n{history_snippet or 'None'}\n\n"
        f"USER QUESTION: {clean_q}\n\n"
        "Respond clearly for a business reader. Cite exact verified figures from the context above."
    )

    last_exc: Exception | None = None
    for candidate_model in _model_fallback_sequence(model):
        try:
            answer_text = _invoke_gemini(
                api_key=resolved_key,
                model=candidate_model,
                prompt=prompt,
                system_instruction=SYSTEM_PROMPT,
                max_tokens=1500,
                temperature=0.2,
            )
            if answer_text:
                return AIResponse(
                    answer=answer_text,
                    used_gemini=True,
                    model_used=candidate_model,
                    verified_facts=verified_facts,
                    table_data=table_data,
                    table_caption=table_caption,
                    chart_payload=chart_payload,
                    follow_up_questions=follow_ups,
                    redacted_columns=redacted_cols,
                )
        except Exception as exc:
            last_exc = exc
            if _is_model_not_found(exc):
                continue
            break

    err_msg = _classify_gemini_error(last_exc or RuntimeError("Unknown error"), model)
    fallback_text = _build_local_qa_fallback(clean_q, dataset_name, verified_facts, dataset_context)
    return AIResponse(
        answer=fallback_text,
        used_gemini=False,
        model_used="local-pandas-fallback",
        verified_facts=verified_facts,
        table_data=table_data,
        table_caption=table_caption,
        chart_payload=chart_payload,
        follow_up_questions=follow_ups,
        error_message=err_msg,
        redacted_columns=redacted_cols,
    )


def generate_executive_insights(
    df: pd.DataFrame,
    dataset_name: str,
    api_key: str | None = None,
    model: str = DEFAULT_GEMINI_MODEL,
    redact_sensitive: bool = True,
    document_info: dict[str, Any] | None = None,
) -> AIResponse:
    """Generate comprehensive AI insights & business recommendations grounded in Pandas findings."""
    dataset_context, redacted_cols = build_dataset_ai_context(
        df=df,
        dataset_name=dataset_name,
        redact_sensitive=redact_sensitive,
        document_info=document_info,
    )
    resolved_key = get_configured_api_key(api_key)
    follow_ups = _suggest_follow_up_questions(df, document_info)

    if not resolved_key:
        return AIResponse(
            answer=_build_local_insights_fallback(dataset_name, dataset_context),
            used_gemini=False,
            model_used="local-pandas-fallback",
            follow_up_questions=follow_ups,
            error_message="Gemini API key not configured — showing deterministic statistical summary.",
            redacted_columns=redacted_cols,
        )

    prompt = (
        f"DATASET CONTEXT (Verified via Pandas):\n{json.dumps(dataset_context, default=str)}\n\n"
        "Generate an executive data analysis brief with these exact sections:\n"
        "1. Key Discoveries & Observations (with exact supporting numbers)\n"
        "2. Potential Risks & Data Quality Warnings\n"
        "3. Business Opportunities\n"
        "4. Recommended Actions & Suggested Next Steps\n"
        "Keep every number strictly grounded in the context above."
    )

    last_exc: Exception | None = None
    for candidate_model in _model_fallback_sequence(model):
        try:
            text = _invoke_gemini(
                api_key=resolved_key,
                model=candidate_model,
                prompt=prompt,
                system_instruction=SYSTEM_PROMPT,
                max_tokens=1600,
                temperature=0.25,
            )
            if text:
                return AIResponse(
                    answer=text,
                    used_gemini=True,
                    model_used=candidate_model,
                    follow_up_questions=follow_ups,
                    redacted_columns=redacted_cols,
                )
        except Exception as exc:
            last_exc = exc
            if _is_model_not_found(exc):
                continue
            break

    return AIResponse(
        answer=_build_local_insights_fallback(dataset_name, dataset_context),
        used_gemini=False,
        model_used="local-pandas-fallback",
        follow_up_questions=follow_ups,
        error_message=_classify_gemini_error(last_exc or RuntimeError("Unknown error"), model),
        redacted_columns=redacted_cols,
    )


def _invoke_gemini(
    api_key: str,
    model: str,
    prompt: str,
    system_instruction: str,
    max_tokens: int = 1400,
    temperature: float = 0.2,
) -> str:
    """Invoke Gemini SDK with explicit timeout and short transient-error retries."""
    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=30000),
    )

    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                ),
            )
            return (response.text or "").strip()
        except Exception as exc:
            last_exc = exc
            lower = str(exc).lower()
            is_transient = any(tok in lower for tok in ("429", "503", "timeout", "temporarily"))
            if is_transient and attempt == 0:
                time.sleep(0.8)
                continue
            raise
    raise last_exc or RuntimeError("Gemini call failed.")


def _model_fallback_sequence(preferred_model: str) -> list[str]:
    ordered = [preferred_model] if preferred_model else []
    for m in AVAILABLE_GEMINI_MODELS:
        if m not in ordered:
            ordered.append(m)
    return ordered


def _is_model_not_found(exc: Exception) -> bool:
    lower = str(exc).lower()
    return any(tok in lower for tok in ("404", "not found", "is not supported for generatecontent"))


def _suggest_follow_up_questions(df: pd.DataFrame, document_info: dict[str, Any] | None = None) -> list[str]:
    if document_info and document_info.get("is_document") and document_info.get("table_count", 0) == 0:
        return [
            "Summarize the key points in this document.",
            "What metrics, dates, or entities appear in the document?",
            "List any risks or recommendations mentioned.",
            "Show the first 10 extracted lines.",
        ]

    overview = compute_overview_metrics(df)
    num_cols = overview["column_types"]["numeric"]
    cat_cols = overview["column_types"]["categorical"]
    date_cols = overview["column_types"]["datetime"]

    suggestions = []
    if num_cols:
        suggestions.append(f"Calculate average and total {num_cols[0]}.")
    if cat_cols and num_cols:
        suggestions.append(f"Which {cat_cols[0]} performs best by {num_cols[0]}?")
    if date_cols and num_cols:
        suggestions.append(f"Show {num_cols[0]} trends over {date_cols[0]}.")
    suggestions.append("Identify missing values, duplicates, and unusual values.")
    return suggestions[:4]


def _build_local_qa_fallback(
    question: str,
    dataset_name: str,
    facts: dict[str, Any],
    context: dict[str, Any],
) -> str:
    lines = [
        f"**Verified Local Analysis for `{dataset_name}`** *(Gemini unavailable — computed directly with Pandas)*",
        "",
        f"Question: *{question}*",
        "",
    ]
    aggs = facts.get("numeric_aggregates", {})
    if aggs:
        lines.append("### Numeric Summary")
        for col, stats in aggs.items():
            lines.append(
                f"- **{col}**: Total = `{stats['sum']:,.2f}` | Average = `{stats['mean']:,.2f}` | "
                f"Median = `{stats['median']:,.2f}` | Range = `{stats['min']:,.2f}` to `{stats['max']:,.2f}`"
            )
        lines.append("")

    breakdowns = facts.get("grouped_breakdowns", {})
    if breakdowns:
        lines.append("### Category Breakdown")
        for label, group_data in list(breakdowns.items())[:2]:
            lines.append(f"**{label}**:")
            for item in group_data.get("top", [])[:5]:
                lines.append(
                    f"- `{item['category']}`: Total = `{item['sum']:,.2f}` (Avg = `{item['mean']:,.2f}`, Rows = `{item['count']}`)"
                )
        lines.append("")

    trends = facts.get("trends", [])
    if trends:
        lines.append("### Time Trends")
        for tr in trends:
            lines.append(
                f"- **{tr['metric_column']}** peaked in `{tr['peak_period']}` (`{tr['peak_value']:,.2f}`) "
                f"and hit a low in `{tr['low_period']}` (`{tr['low_value']:,.2f}`)."
            )
        lines.append("")

    excerpts = facts.get("document_excerpts", [])
    if excerpts:
        lines.append("### Matching Document Excerpts")
        for ex in excerpts[:2]:
            lines.append(f"> {ex[:350].replace(chr(10), ' ')}...")
        lines.append("")

    missing = facts.get("missing_values", {})
    lines.append("### Data Quality Snapshot")
    lines.append(
        f"- Total Missing Cells: `{missing.get('total_missing_cells', 0):,}` | "
        f"Duplicate Rows: `{facts.get('duplicate_rows', 0):,}`"
    )
    return "\n".join(lines)


def _build_local_insights_fallback(dataset_name: str, context: dict[str, Any]) -> str:
    ov = context["overview"]
    lines = [
        f"### Executive Summary (`{dataset_name}`)",
        (
            f"The dataset contains **{ov['total_rows']:,} rows** and **{ov['total_columns']} columns** "
            f"({len(ov['numeric_columns'])} numeric, {len(ov['categorical_columns'])} categorical, "
            f"{len(ov['datetime_columns'])} datetime). "
            f"Missing data stands at **{ov['missing_pct']}%** ({ov['total_missing']:,} cells) with "
            f"**{ov['duplicate_rows']:,} duplicate row(s)**."
        ),
        "",
        "### Key Statistical Findings",
    ]
    for finding in context.get("statistical_findings", [])[:6]:
        lines.append(f"- **{finding['title']}**: {finding['evidence']}")

    corrs = context.get("top_correlations", [])
    if corrs:
        lines.append("")
        lines.append("### Notable Correlations")
        for c in corrs[:4]:
            lines.append(
                f"- **{c['column_a']}** & **{c['column_b']}**: {c['strength']} {c['direction'].lower()} correlation (`r = {c['correlation']}`)."
            )

    lines.extend(
        [
            "",
            "### Recommended Next Steps",
            "- Review flagged missing values or duplicate rows on **Data Management** / **Data Analysis**.",
            "- Explore relationships between correlated features in **Visualizations**.",
            "- Configure a valid Google Gemini API key in **Settings** (or `.env`) to unlock full natural-language strategic commentary.",
        ]
    )
    return "\n".join(lines)


def _classify_gemini_error(exc: Exception, model: str) -> str:
    raw = redact_secrets_from_text(str(exc))
    lower = raw.lower()
    if any(tok in lower for tok in ("api_key_invalid", "invalid api key", "401", "403", "permission", "unauthorized")):
        return "Gemini authentication failed: invalid or unauthorized API key. Please verify GEMINI_API_KEY."
    if any(tok in lower for tok in ("429", "quota", "resource_exhausted", "rate limit")):
        return "Gemini API rate limit or quota exceeded. Showing verified local Pandas analysis until quota resets."
    if any(tok in lower for tok in ("404", "not found", "model")):
        return f"Gemini model '{model}' was not found or is unavailable for your key. Switch models in Settings (e.g., gemini-2.5-flash)."
    if any(tok in lower for tok in ("timeout", "connection", "network", "dns", "ssl")):
        return "Could not reach Google Gemini API due to a network/connection error. Local analysis remains active."
    return f"Gemini API request could not complete ({raw[:180]}). Local Pandas fallback was used."
