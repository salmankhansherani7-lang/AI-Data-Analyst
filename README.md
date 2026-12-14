# AI Data Analyst — Intelligent Data Analysis Platform

> **"Upload Your Data. Ask Anything. Discover Insights."**

AI Data Analyst is a production-ready, beginner-friendly data analytics platform built with **Python, Streamlit, Pandas, Plotly, ReportLab, and Google Gemini (`google-genai`)**. It empowers anyone—without knowing Python, SQL, or Excel formulas—to upload CSV or Excel datasets, explore automated statistical profiles, build interactive charts, ask questions in plain English, and export polished PDF executive reports.

---

## Features

- **Beginner-Friendly Getting Started Experience:** Interactive 7-step tutorial, visual AI workflow explanation, clickable example questions, live onboarding checklist, and a built-in `sample_sales.csv` demo dataset.
- **Robust File Upload & Validation:** Supports `.csv` (auto-encoding & delimiter detection), `.xlsx` (multi-sheet), and `.xls` with file signature checks, 50 MB size guardrails, duplicate/unusual column name normalization, and immutable raw dataset preservation.
- **Automatic Statistical Profiling:** Mean, median, mode, standard deviation, min/max, quartiles, skewness, missing value analysis, duplicate row detection, Pearson/Spearman correlations, and 1.5× IQR outlier detection.
- **Non-Destructive Data Cleaning:** Remove duplicates, trim whitespace, drop empty columns, parse dates, and impute missing values on a separate working copy with instant rollback and CSV export.
- **Interactive Plotly Visualizations:** Bar charts, line charts, pie/donut charts, scatter plots, histograms, box plots, and correlation heatmaps with column compatibility checks and standalone HTML downloads.
- **Google Gemini AI Assistant & Insights:** Grounded via **Verified Pandas Computations** (the LLM never invents math or executes arbitrary code), with automatic PII/sensitive column redaction and complete local Pandas fallback if Gemini is unavailable.
- **Executive PDF Reports:** One-click ReportLab PDF reports combining dataset overview tables, statistical summaries, missing value diagnostics, embedded visualizations, and AI recommendations.
- **Light & Dark SaaS Themes:** Clean, modern responsive dashboard styling across all 8 pages.

---

## Screenshots

> Add screenshots of your running deployment here after launch:
> - `Getting Started & Onboarding Checklist`
> - `Data Analysis & Profiling Dashboard`
> - `Interactive Plotly Visualizations`
> - `Conversational AI Assistant (Gemini + Verified Pandas)`
> - `Executive PDF Report Preview`

---

## Technology Stack

| Layer | Technology |
| :--- | :--- |
| **Language** | Python 3.12+ |
| **Web UI** | Streamlit (`st.navigation`, Light/Dark CSS theme) |
| **Data & Math** | Pandas, NumPy |
| **Spreadsheets** | OpenPyXL (`.xlsx`), xlrd (`.xls`) |
| **Visualizations** | Plotly (interactive), Matplotlib (PDF chart snapshots) |
| **AI Integration** | Google Gemini API (`google-genai`, default `gemini-3.8-flash`) |
| **PDF Reports** | ReportLab |
| **Testing** | Pytest |

---

## Project Structure

```text
AI-Data-Analyst/
├── app.py                              # Main Streamlit entrypoint & navigation
├── requirements.txt                    # Python dependencies
├── README.md                           # Project documentation
├── .gitignore                          # Excludes .env, secrets, venv, caches
├── .env.example                        # Safe environment variable template
├── .streamlit/
│   └── config.toml                     # Streamlit server & UI configuration
├── assets/
│   └── logo.png                        # Brand icon
├── sample_data/
│   └── sample_sales.csv                # Built-in retail sales demo dataset
├── modules/
│   ├── config.py                       # Constants, paths, env/secrets loading
│   ├── security.py                     # File signatures, PII detection, prompt safety
│   ├── file_handler.py                 # CSV/XLSX/XLS loader & metadata extractor
│   ├── data_cleaner.py                 # Non-destructive cleaning & CSV export
│   ├── data_analyzer.py                # Stats, outliers, correlations & safe query engine
│   ├── visualization.py                # Validated Plotly builder & PDF chart renderer
│   ├── ai_assistant.py                 # Google Gemini SDK + local Pandas fallback
│   ├── report_generator.py             # ReportLab PDF executive report generator
│   └── ui_theme.py                     # Light/Dark SaaS styling & session helpers
├── pages/
│   ├── 1_Getting_Started.py            # Welcome guide, tutorial, checklist & demo
│   ├── 2_Data_Analysis.py              # Metadata, stats, correlations, outliers, cleaning
│   ├── 3_AI_Assistant.py               # Conversational Q&A with verified evidence
│   ├── 4_Visualizations.py             # 7 interactive Plotly chart builders
│   ├── 5_AI_Insights.py                # Statistical findings vs AI recommendations
│   ├── 6_Reports.py                    # ReportLab PDF & CSV export center
│   ├── 7_Settings.py                   # Theme, Gemini model/key test, privacy controls
│   └── 8_About_Project.py              # Architecture & responsible AI overview
└── tests/
    ├── test_file_handler.py
    ├── test_data_analyzer.py
    ├── test_data_cleaner.py
    └── test_platform_integration.py
```

---

## Local Installation & Running

1. **Clone the repository**
   ```bash
   git clone https://github.com/salmankhansherani7-lang/AI-Data-Analyst.git
   cd AI-Data-Analyst
   ```

2. **Create and activate a virtual environment**
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**
   Copy `.env.example` to `.env` and add your own Google Gemini API key (never commit `.env`):
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-3.8-flash
   ```

5. **Run the application**
   ```bash
   streamlit run app.py
   ```

6. **Run automated tests**
   ```bash
   pytest -v
   ```

---

## Example Usage

1. Launch the app and read **Home / Getting Started** (or click **Try Sample Dataset**).
2. Inspect KPIs, missing values, duplicates, correlations, and outliers under **Data Analysis**.
3. Build interactive charts on **Visualizations**.
4. Ask questions in **AI Assistant** such as:
   - *"What are my total sales?"*
   - *"Which product has the highest profit?"*
   - *"Show monthly sales trends."*
   - *"Find missing values."*
5. Export an executive brief under **Reports → Build PDF Report**.

---

## Deployment on Streamlit Community Cloud

1. Push this repository (without `.env` or secrets) to GitHub (`main` branch).
2. Visit [https://share.streamlit.io/](https://share.streamlit.io/) and sign in with GitHub.
3. Click **Create app** → select repository `AI-Data-Analyst`, branch `main`, and main file `app.py`.
4. Open **Advanced settings → Secrets** and configure:
   ```toml
   GEMINI_API_KEY = "your_actual_gemini_api_key"
   GEMINI_MODEL = "gemini-3.8-flash"
   ```
5. Click **Deploy!**
