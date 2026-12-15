# AI Data Analyst — Intelligent Data Analytics Platform

> **"Upload Your Data. Ask Anything. Discover Insights."**

AI Data Analyst is a commercial-quality data analytics platform built with **Python, Streamlit, Pandas, NumPy, Scikit-learn, Plotly, ReportLab, SQLite, and Google Gemini (`google-genai`)**.

---

## Core Capabilities

- **Modern SaaS Interface (`#F6F8FC` Light Theme + `#172B4D` Navy Sidebar):** Clean white rounded cards, dynamic KPI cards with SVG sparklines, and a docked right-side **Ask AI ✨** assistant panel. Starts clean with zero preloaded random data.
- **Universal File Upload & Data Management:** Multi-file drag & drop supporting **CSV, XLSX, XLS, JSON/JSONL, TSV, Parquet, XML, PDF (text, tables, and scanned OCR), DOCX, and TXT**, with search, column filters, sort, pagination, Excel multi-sheet switching, and confirmation-guarded non-destructive cleaning.
- **Advanced Data Analysis Engine:** Descriptive statistics (Mean, Median, Mode, Std Dev, Variance, Quartiles, Skewness), Univariate Explorer, Bivariate comparisons, Multivariate PCA + K-Means clustering (`scikit-learn`), Correlation matrices, IQR & Z-Score outlier detection, and Data Quality auditing.
- **12-Type Interactive Visualization Studio:** Line, Bar, Horizontal Bar, Pie, Donut, Scatter, Histogram, Box Plot, Area, Heatmap, Correlation Matrix, and Distribution Plot — controlled manually or via AI prompts, with **PNG, SVG, Data CSV, and Individual Chart PDF** exports.
- **Verified AI Data Analyst (Google Gemini + Pandas):** Questions trigger deterministic Pandas calculations, tables, and interactive charts first before Gemini explains insights. Includes automatic model fallback, timeout/retry handling, PII redaction, and local Pandas fallback when Gemini is offline.
- **Interactive PDF Preview & Export System:** Live rendered PDF page previewer (`Complete Analytics`, `Executive Summary`, `Statistical`, `Data Quality`, and `Multi-Chart PDF Bundles`), plus **Original CSV, Cleaned CSV, Filtered CSV, Excel (.xlsx), and JSON** exports.
- **Persistent SQLite History & Settings:** Saves uploaded dataset sessions, AI chat history, saved visualizations, generated reports, and preferences in SQLite (`data/analytics_history.db`).

---

## Local Installation & Running

1. **Install dependencies**
   ```powershell
   uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt
   ```

2. **Configure Gemini API securely in `.env`** (never commit `.env`)
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-2.5-flash
   ```

3. **Run the Streamlit Application**
   ```powershell
   .\.venv\Scripts\streamlit.exe run app.py
   ```

4. **Run Automated Tests**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -v
   ```

---

## Deployment on Streamlit Community Cloud (`streamlit.io`)

1. Push this repository (without `.env` or secrets) to GitHub (`main` branch).
2. Open [https://share.streamlit.io/](https://share.streamlit.io/) and sign in with GitHub (`salmankhansherani7-lang`).
3. Click **Create app** → select repository `salmankhansherani7-lang/AI-Data-Analyst`, branch `main`, and main file path `app.py`.
4. Open **Advanced settings → Secrets** and add:
   ```toml
   GEMINI_API_KEY = "your_actual_gemini_api_key"
   GEMINI_MODEL = "gemini-2.5-flash"
   ```
5. Click **Deploy!**
