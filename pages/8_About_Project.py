"""Page 8: About Project — Architecture, technology stack, and responsible AI principles."""

from __future__ import annotations

import streamlit as st

from modules.ui_theme import render_page_header

render_page_header(
    title="About AI Data Analyst",
    description="Upload Your Data. Ask Anything. Discover Insights — accessible, accurate data intelligence built with Python, Streamlit, Pandas, Plotly, ReportLab, and Google Gemini.",
    badge="Project Architecture & Stack",
)

c1, c2 = st.columns(2)
with c1:
    with st.container(border=True):
        st.subheader("Platform Mission")
        st.markdown(
            """
            **AI Data Analyst** makes spreadsheet analytics accessible to everyone without requiring Python, SQL, Excel formulas, or statistical training.

            **Core Design Principles:**
            1. **Verified Math First:** All sums, averages, distributions, correlations, and outliers are computed deterministically by **Pandas** and **NumPy** — never guessed by an LLM.
            2. **Non-Destructive Exploration:** Your original uploaded dataset is preserved cleanly while optional data cleaning runs on a separate working copy.
            3. **Zero Arbitrary Code Execution:** No `eval()`, `exec()`, or LLM-generated shell/SQL execution is permitted anywhere.
            4. **Offline Resilience:** Full statistics, charts, cleaning, local Q&A fallback, and PDF export work even when Gemini is unconfigured or offline.
            """
        )

with c2:
    with st.container(border=True):
        st.subheader("Technology Stack")
        st.markdown(
            """
            - **Language:** Python 3.12+
            - **Web Framework:** Streamlit (Multipage App + `st.navigation`)
            - **Data Processing:** Pandas & NumPy
            - **Spreadsheet Engines:** OpenPyXL (`.xlsx`) & xlrd (`.xls`)
            - **Interactive Charts:** Plotly Express & Graph Objects
            - **AI Integration:** Google Gemini API via official `google-genai` SDK
            - **PDF Generation:** ReportLab + Matplotlib static chart rendering
            - **Testing:** Pytest automated unit & integration suite
            """
        )

with st.container(border=True):
    st.subheader("Modular Architecture Overview")
    st.code(
        """AI-Data-Analyst/
├── app.py                   # Entrypoint, SaaS theme & sidebar navigation
├── pages/                   # 8 multipage Streamlit views
├── modules/
│   ├── config.py            # Environment, secrets & constants
│   ├── security.py          # File validation, sanitization & PII redaction
│   ├── file_handler.py      # CSV/XLSX/XLS parsing & metadata
│   ├── data_cleaner.py      # Non-destructive cleaning pipeline & CSV export
│   ├── data_analyzer.py     # Descriptive stats, outliers, correlations, safe query engine
│   ├── visualization.py     # Validated Plotly charts & PDF chart renderer
│   ├── ai_assistant.py      # Google Gemini SDK + local Pandas fallback
│   ├── report_generator.py  # Styled ReportLab PDF executive report builder
│   └── ui_theme.py          # Light/Dark SaaS theme & shared UI helpers
├── sample_data/             # Built-in retail sales demo dataset
└── tests/                   # Automated pytest test suite""",
        language="text",
    )
