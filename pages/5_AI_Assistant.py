"""Page 5: Full-Page AI Assistant — Split dataset context & conversational Gemini + Pandas Analyst."""

from __future__ import annotations

import streamlit as st

from modules.file_handler import classify_column_types
from modules.ui_ai_chat import render_ai_chat_panel
from modules.ui_theme import render_top_bar, require_uploaded_dataset

render_top_bar("AI Assistant", "Ask questions in plain English. All numerical computations are verified via Pandas.")
rec, df = require_uploaded_dataset()

col_types = classify_column_types(df)
num_cols = col_types["numeric"]
cat_cols = col_types["categorical"]

left_ctx, right_chat = st.columns([1.05, 1.55], gap="medium")

with left_ctx:
    with st.container(border=True):
        st.markdown(f"**Active Context:** `{rec['name']}`")
        st.caption(f"{len(df):,} rows × {len(df.columns)} columns ({rec['file_format']})")
        st.write("**Columns:** " + ", ".join(f"`{c}`" for c in list(df.columns)[:16]))

    with st.container(border=True):
        st.subheader("Quick Analytical Shortcuts")
        shortcuts = [
            "What is this dataset about? Summarize my data.",
            f"Calculate average and max {num_cols[0]}" if num_cols else "Show the top 10 records",
            f"Which {cat_cols[0]} performs best by {num_cols[0]}?" if (cat_cols and num_cols) else "Show the top 5 records",
            "Identify missing values and duplicate records",
            "Find unusual values and calculate correlations",
            f"Generate a bar chart of {num_cols[0] if num_cols else 'records'} by {cat_cols[0]}" if cat_cols else "Generate a histogram",
            "Give me five important insights and recommended actions",
        ]
        for idx, q in enumerate(shortcuts):
            if st.button(q, key=f"full_ai_shortcut_{idx}", width="stretch"):
                st.session_state["pending_ai_question"] = q
                st.rerun()

with right_chat:
    render_ai_chat_panel(rec, df, key_prefix="full_ai", compact=False)

