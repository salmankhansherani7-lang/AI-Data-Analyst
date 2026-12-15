# AI Data Analyst — Commercial AI Analytics Platform

> **"Upload Your Data. Ask Anything. Discover Insights."**

AI Data Analyst is a full-stack commercial-grade data analytics platform built with **React, TypeScript, Tailwind CSS, Plotly.js, FastAPI, Python, Pandas, NumPy, Scikit-learn, ReportLab, SQLite, and Google Gemini (`google-genai`)**.

---

## Core Capabilities

- **Modern SaaS Interface:** Fixed collapsible navy sidebar (`#172B4D`), clean white/light-blue surface cards (`#F6F8FC`), Light & Dark theme modes (Light default), dynamic KPI cards with mini SVG sparklines, and a docked right-side **Ask AI ✨** panel.
- **Universal File Upload & Management:** Multi-file drag & drop supporting **CSV, XLSX, XLS, JSON, TSV, Parquet, XML, PDF (text, tables, and scanned OCR fallback), DOCX, and TXT**, with search, sort, column filters, pagination, Excel multi-sheet switching, and non-destructive cleaning with confirmation modal.
- **Advanced Data Analysis Engine:** Descriptive statistics (Mean, Median, Mode, Std Dev, Variance, Min, Max, Quartiles, Skewness), Univariate Explorer, Bivariate comparisons, Multivariate PCA + K-Means clustering (`scikit-learn`), Correlation matrices, IQR & Z-Score outlier detection, and Data Quality auditing.
- **12-Type Interactive Visualization Studio:** Line, Bar, Horizontal Bar, Pie, Donut, Scatter, Histogram, Box Plot, Area, Heatmap, Correlation Matrix, and Distribution Plot — controlled manually or via AI prompts, with **PNG, SVG, Data CSV, and Individual Chart PDF** exports.
- **Verified AI Data Analyst (Google Gemini + Pandas Grounding):** Questions trigger verified Pandas calculations, tables, and interactive charts first before Gemini explains insights. Includes automatic model fallback, timeout/retry handling, PII redaction, and local Pandas fallback when Gemini is offline.
- **Interactive PDF Preview & Download System:** Live embedded PDF previewer with zoom controls (`Complete Analytics`, `Executive Summary`, `Statistical`, `Data Quality`, and `Multi-Chart PDF Bundles`), plus **Original CSV, Cleaned CSV, Filtered CSV, Excel (.xlsx), and JSON** exports.
- **Persistent SQLite History & Settings:** Saves uploaded dataset sessions, AI chat history, saved visualizations, generated reports, and user preferences in SQLite (`data/analytics_history.db`).

---

## Quick Start (Full-Stack App)

1. **Install Python dependencies**
   ```powershell
   uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt
   ```

2. **Build the React frontend** (already prebuilt in `frontend/dist` after setup)
   ```powershell
   cd frontend
   npm install
   npm run build
   cd ..
   ```

3. **Configure Gemini API securely in `.env`** (never commit `.env`)
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-2.5-flash
   ```

4. **Launch the Platform (Single Command)**
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
   ```
   Open **http://127.0.0.1:8000** in your browser.

5. **Run Automated Tests**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -v
   ```

---

## Online Cloud Deployment

This repository includes production deployment configurations (`Dockerfile`, `render.yaml`, `Procfile`, `runtime.txt`):

### Option A: Deploy to Render (Recommended — Free Tier & Auto-Blueprint)
1. Sign in at [https://dashboard.render.com/](https://dashboard.render.com/) with GitHub (`salmankhansherani7-lang`).
2. Click **New + → Blueprint** (or **New + → Web Service**) and select `salmankhansherani7-lang/AI-Data-Analyst` (`main` branch).
3. Render automatically reads `render.yaml` (`uvicorn backend.main:app --host 0.0.0.0 --port $PORT`, health check `/api/health`).
4. Set environment variable `GEMINI_API_KEY` in Render's **Environment** settings and deploy.

### Option B: Deploy via Docker (Railway / Fly.io / Hugging Face Spaces)
```bash
docker build -t ai-data-analyst .
docker run -p 8000:8000 -e GEMINI_API_KEY="your_key" ai-data-analyst
```

