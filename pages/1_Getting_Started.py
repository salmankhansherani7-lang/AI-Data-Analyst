"""Page 1: Home / Getting Started — Beginner-friendly onboarding, workflow guide, and demo."""

from __future__ import annotations

import streamlit as st

from modules.config import MAX_FILE_SIZE_MB, SAMPLE_DATA_PATH
from modules.file_handler import load_sample_dataset
from modules.ui_theme import (
    mark_onboarding_completed,
    render_kpi_row,
    render_page_header,
    set_loaded_dataset,
)

# Mark intro visited
st.session_state["checklist"]["read_intro"] = True

# A. Welcome Section
render_page_header(
    title="Welcome to AI Data Analyst",
    description=(
        "Your intelligent data analysis assistant. Upload your data, explore information, "
        "discover patterns, and get AI-powered insights without writing code."
    ),
    badge="Upload Your Data. Ask Anything. Discover Insights.",
)

cta_col1, cta_col2, cta_col3 = st.columns([1.2, 1.2, 1.6])
with cta_col1:
    if st.button("Start Analyzing", type="primary", width="stretch"):
        mark_onboarding_completed()
        if st.session_state.get("raw_df") is None:
            res = load_sample_dataset()
            if res.success:
                set_loaded_dataset(res, source_label="sample")
        st.switch_page("pages/2_Data_Analysis.py")

with cta_col2:
    if st.button("Try Sample Dataset", width="stretch"):
        res = load_sample_dataset()
        if res.success:
            set_loaded_dataset(res, source_label="sample")
            st.success("Loaded sample_sales.csv! Explore the preview below or jump to Data Analysis.")
        else:
            st.error(res.error or "Could not load sample dataset.")

with cta_col3:
    if st.session_state.get("onboarding_completed"):
        st.success("Onboarding completed — this guide stays in your sidebar anytime.")
    else:
        if st.button("Skip Tutorial for Future Visits", width="stretch"):
            mark_onboarding_completed()
            st.rerun()

st.markdown("")

# I. Getting Started Checklist (interactive progress tracker)
with st.container(border=True):
    st.subheader("Getting Started Checklist")
    checklist = st.session_state.get("checklist", {})
    steps_meta = [
        ("read_intro", "1. Read the introduction"),
        ("loaded_sample", "2. Load a sample or custom dataset"),
        ("explored_data", "3. Explore the dataset on Data Analysis"),
        ("generated_chart", "4. Generate an interactive chart"),
        ("asked_ai", "5. Ask AI a natural-language question"),
        ("downloaded_report", "6. Download a PDF report"),
    ]
    completed_count = sum(1 for key, _ in steps_meta if checklist.get(key))
    st.progress(completed_count / len(steps_meta), text=f"Progress: {completed_count} of {len(steps_meta)} steps completed")

    chk_cols = st.columns(3)
    for idx, (key, label) in enumerate(steps_meta):
        with chk_cols[idx % 3]:
            checked = st.checkbox(label, value=bool(checklist.get(key)), key=f"chk_{key}")
            st.session_state["checklist"][key] = checked

st.markdown("")

# B. What Is AI Data Analyst?
with st.container(border=True):
    st.subheader("What Is AI Data Analyst?")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            """
            - **What Data Analysis Means:** Turning raw spreadsheets (rows and columns of sales, expenses, customer orders, or survey answers) into clear summaries, patterns, and charts that support better decisions.
            - **What This Application Does:** Automatically inspects your CSV or Excel file, checks for missing data or duplicates, computes exact statistics, builds interactive Plotly charts, and produces downloadable PDF reports.
            - **How Artificial Intelligence Helps:** Instead of writing Python code, SQL queries, or complex Excel formulas, you can ask plain-English questions and receive clear business explanations powered by Google Gemini.
            """
        )
    with c2:
        st.markdown(
            """
            - **Why Use This Software:** Saves hours of manual spreadsheet work, minimizes formula mistakes, catches hidden data quality issues, and turns numbers into plain-language takeaways in seconds.
            - **Who Can Benefit:**
              - **Small Business Owners** tracking sales, profit margins, and top products
              - **Students & Researchers** exploring survey or lab datasets
              - **Marketing, Finance & Operations Teams** spotting trends and outliers quickly
              - **Beginners** who want real analytics without learning programming
            """
        )

# C. How to Use This Software – Step by Step
with st.container(border=True):
    st.subheader("How to Use This Software — Step by Step")
    selected_step = st.select_slider(
        "Click or drag through the 7 steps:",
        options=[
            "Step 1: Upload",
            "Step 2: Preview",
            "Step 3: Analyze",
            "Step 4: Visualize",
            "Step 5: Ask AI",
            "Step 6: Insights",
            "Step 7: Reports",
        ],
    )
    step_guides = {
        "Step 1: Upload": (
            "STEP 1: Upload Your Dataset",
            "Use the sidebar uploader on the left to upload a **CSV** or **Excel (.xlsx / .xls)** spreadsheet from your computer, or click **Try Sample Dataset** to experiment safely.",
        ),
        "Step 2: Preview": (
            "STEP 2: Preview Your Data",
            "Open **Data Analysis** to inspect rows, columns, detected data types (numbers, text, dates), and dataset structure without changing your original file.",
        ),
        "Step 3: Analyze": (
            "STEP 3: Analyze Your Data",
            "View instant totals, averages (mean), medians, minimums, maximums, missing value counts, duplicate rows, correlations, and unusual outliers.",
        ),
        "Step 4: Visualize": (
            "STEP 4: Generate Visualizations",
            "Go to **Visualizations** to build interactive **bar charts, line charts, pie charts, scatter plots, histograms, box plots, and heatmaps** using simple dropdowns.",
        ),
        "Step 5: Ask AI": (
            "STEP 5: Ask AI Questions",
            "Open **AI Assistant** and ask questions in everyday English — e.g., *'What are my total sales?'*, *'Which product has the highest profit?'*, *'Show monthly sales trends.'*, *'Find missing values.'*, or *'What are the most important insights?'*",
        ),
        "Step 6: Insights": (
            "STEP 6: Discover AI Insights",
            "Visit **AI Insights** to review verified statistical patterns alongside Gemini-interpreted trends, correlations, unusual values, and actionable recommendations.",
        ),
        "Step 7: Reports": (
            "STEP 7: Generate Reports",
            "Open **Reports** to download a polished **PDF executive report** with tables, charts, and insights, or export a cleaned **CSV** dataset.",
        ),
    }
    heading, body = step_guides[selected_step]
    st.info(f"**{heading}**\n\n{body}")

# D. How Does AI Work Inside This Software?
with st.container(border=True):
    st.subheader("How Does AI Work Inside This Software?")
    col_flow, col_explain = st.columns([1.05, 1.15])
    with col_flow:
        flow_steps = [
            "1. User Uploads Dataset",
            "2. Python Reads Dataset",
            "3. Pandas Processes Data",
            "4. Statistical Analysis",
            "5. AI Receives Relevant Analysis Context",
            "6. Gemini Interprets Results",
            "7. User Receives AI-Powered Insights",
        ]
        for idx, item in enumerate(flow_steps):
            st.markdown(f'<div class="workflow-box">{item}</div>', unsafe_allow_html=True)
            if idx < len(flow_steps) - 1:
                st.markdown("<div style='text-align:center; font-weight:700;'>↓</div>", unsafe_allow_html=True)
    with col_explain:
        st.markdown(
            """
            #### Traditional Statistical Analysis vs. AI Interpretation
            - **Traditional Data Analysis (Python & Pandas):** Calculates exact, deterministic math — sums, averages, correlations, missing counts, and group totals. Every number is 100% computed from your data.
            - **AI-Powered Interpretation (Google Gemini):** Receives those verified statistics and small anonymized context samples so it can explain *why* patterns matter in plain English and suggest follow-up questions.
            - **Important Transparency Note:** AI does **not** magically understand or verify every business detail automatically, and it is never allowed to run arbitrary code on your data or invent unverified numbers. Always verify recommendations against your domain knowledge.
            """
        )

# E & G: Supported Formats & Important Tips
col_fmt, col_tips = st.columns(2)
with col_fmt:
    with st.container(border=True):
        st.subheader("Supported File Formats")
        st.markdown(
            f"""
            - **CSV (`.csv`)** — Comma, semicolon, tab, or pipe-separated text files (UTF-8, UTF-8-BOM, CP1252, Latin-1 supported).
            - **Excel (`.xlsx`)** — Modern Microsoft Excel workbooks (supports multiple sheets).
            - **Legacy Excel (`.xls`)** — Binary Excel 97–2003 workbooks (supported via `xlrd` when unencrypted).

            **Limits & Restrictions:**
            - Maximum upload size: **{MAX_FILE_SIZE_MB} MB** per file.
            - Files must contain column headers and at least 1 data row.
            - Password-protected or corrupted binary files are safely rejected.
            """
        )

with col_tips:
    with st.container(border=True):
        st.subheader("Important Tips for Best Results")
        st.markdown(
            """
            - **Use clean, structured tables:** Keep one header row at the top with tabular rows below.
            - **Include meaningful column names:** Names like `Order_Date`, `Product`, `Sales`, and `Profit` produce much clearer charts and AI answers than `Col1`, `Col2`.
            - **Avoid uploading sensitive personal information:** Do not upload passwords, banking numbers, government IDs, or private records; our privacy guard also auto-redacts detected PII columns before AI requests.
            - **Verify AI recommendations:** Treat AI suggestions as decision support, not absolute truth.
            - **Start with the sample dataset:** If this is your first time, test everything risk-free with our built-in sales sample!
            """
        )

# F. Clickable Example Questions
with st.container(border=True):
    st.subheader("Try Example Questions Right Away")
    st.caption("Click any question below to open the AI Assistant (loads the sample sales dataset automatically if none is loaded).")
    example_questions = [
        "What are my total sales?",
        "Which product has the highest profit?",
        "Show monthly sales trends.",
        "Find missing values.",
        "What are the most important insights?",
    ]
    q_cols = st.columns(len(example_questions))
    for col, q_text in zip(q_cols, example_questions):
        with col:
            if st.button(q_text, key=f"example_q_{q_text}", width="stretch"):
                if st.session_state.get("raw_df") is None:
                    res = load_sample_dataset()
                    if res.success:
                        set_loaded_dataset(res, source_label="sample")
                mark_onboarding_completed()
                st.session_state["pending_ai_question"] = q_text
                st.switch_page("pages/3_AI_Assistant.py")

# H. Interactive Demo Section
with st.container(border=True):
    st.subheader("Interactive Demo: Sample Retail Sales Dataset")
    demo_res = load_sample_dataset(SAMPLE_DATA_PATH)
    if demo_res.success and demo_res.df is not None:
        demo_df = demo_res.df
        meta = demo_res.metadata
        render_kpi_row(
            [
                ("Rows", f"{meta['total_rows']:,}", "Sample records"),
                ("Columns", f"{meta['total_columns']}", "Sales, Profit, Region & more"),
                ("Missing Cells", f"{meta['total_missing']}", "Intentional data quality check"),
                ("Duplicate Rows", f"{meta['duplicate_rows']}", "Ready for deduplication demo"),
            ]
        )
        st.markdown("")
        st.dataframe(demo_df.head(8), width="stretch")
        d_col1, d_col2 = st.columns([1, 1])
        with d_col1:
            if st.button("Load Demo & Explore Analysis", type="primary", width="stretch"):
                set_loaded_dataset(demo_res, source_label="sample")
                mark_onboarding_completed()
                st.switch_page("pages/2_Data_Analysis.py")
        with d_col2:
            if st.button("Load Demo & Build Charts", width="stretch"):
                set_loaded_dataset(demo_res, source_label="sample")
                mark_onboarding_completed()
                st.switch_page("pages/4_Visualizations.py")
    else:
        st.warning("Sample dataset preview unavailable.")
