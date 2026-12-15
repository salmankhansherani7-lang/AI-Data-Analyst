"""Comprehensive full-stack tests for universal file parsers, analytics, exports, SQLite history, and FastAPI."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pandas as pd
from docx import Document
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas

from backend import database as db
from backend.main import app
from modules.file_handler import load_dataset_from_bytes


def test_universal_file_parsers(tmp_path):
    # 1. JSON array
    json_bytes = json.dumps([{"Item": "A", "Revenue": 120}, {"Item": "B", "Revenue": 340}]).encode("utf-8")
    r_json = load_dataset_from_bytes(json_bytes, "data.json")
    assert r_json.success and len(r_json.df) == 2

    # 2. TSV
    tsv_bytes = b"Region\tProfit\nNorth\t50\nSouth\t90\n"
    r_tsv = load_dataset_from_bytes(tsv_bytes, "sales.tsv")
    assert r_tsv.success and list(r_tsv.df.columns) == ["Region", "Profit"]

    # 3. Parquet
    pq_buf = io.BytesIO()
    pd.DataFrame({"ID": [1, 2, 3], "Score": [88.5, 92.0, 79.0]}).to_parquet(pq_buf, index=False)
    r_pq = load_dataset_from_bytes(pq_buf.getvalue(), "metrics.parquet")
    assert r_pq.success and r_pq.metadata["total_rows"] == 3

    # 4. XML
    xml_bytes = b"<records><row><Product>X</Product><Qty>10</Qty></row><row><Product>Y</Product><Qty>25</Qty></row></records>"
    r_xml = load_dataset_from_bytes(xml_bytes, "items.xml")
    assert r_xml.success and len(r_xml.df) == 2

    # 5. TXT
    txt_bytes = b"Quarterly Revenue Summary\nNorth America grew 18%.\nEurope reached $420,000."
    r_txt = load_dataset_from_bytes(txt_bytes, "notes.txt")
    assert r_txt.success and r_txt.document_info["is_document"]

    # 6. DOCX with table
    doc = Document()
    doc.add_paragraph("Executive Summary: Sales performance review.")
    tbl = doc.add_table(rows=3, cols=2)
    tbl.rows[0].cells[0].text = "Category"
    tbl.rows[0].cells[1].text = "Sales"
    tbl.rows[1].cells[0].text = "Cloud"
    tbl.rows[1].cells[1].text = "500"
    tbl.rows[2].cells[0].text = "Services"
    tbl.rows[2].cells[1].text = "300"
    doc_buf = io.BytesIO()
    doc.save(doc_buf)
    r_docx = load_dataset_from_bytes(doc_buf.getvalue(), "report.docx")
    assert r_docx.success and r_docx.document_info["table_count"] == 1

    # 7. PDF document
    pdf_buf = io.BytesIO()
    c = canvas.Canvas(pdf_buf)
    c.drawString(72, 720, "AI Data Analyst PDF Integration Check: Revenue grew 24 percent in Q4.")
    c.save()
    r_pdf = load_dataset_from_bytes(pdf_buf.getvalue(), "brief.pdf")
    assert r_pdf.success and "Revenue grew 24 percent" in r_pdf.document_info["text"]


def test_end_to_end_fastapi_workflow(tmp_path, monkeypatch):
    # Isolate SQLite DB and uploads directory for clean test run
    test_db = tmp_path / "test_history.db"
    test_uploads = tmp_path / "uploads"
    test_uploads.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(db, "DB_PATH", test_db)
    monkeypatch.setattr(db, "UPLOADS_DIR", test_uploads)
    import backend.main as main_mod
    import modules.ai_assistant as ai_mod

    monkeypatch.setattr(main_mod, "UPLOADS_DIR", test_uploads)
    # Use clean wrapper calls with monkeypatched DB_PATH
    orig_save = db.save_dataset_record
    monkeypatch.setattr(db, "save_dataset_record", lambda **kw: orig_save(**kw, db_path=test_db))
    monkeypatch.setattr(db, "list_datasets", lambda: db._row_list_helper(test_db) if hasattr(db, "_row_list_helper") else [])

    # Simpler: directly override modules.config.DB_PATH and reload defaults via db default arg bypass
    monkeypatch.undo()
    # Patch default DB_PATH via module attribute + function defaults
    for fn_name in (
        "init_db",
        "save_dataset_record",
        "update_cleaned_dataset",
        "set_dataset_cleaned_mode",
        "get_dataset_record",
        "list_datasets",
        "delete_dataset_record",
        "add_conversation_message",
        "get_conversation_messages",
        "clear_conversation_messages",
        "save_visualization_record",
        "list_visualizations",
        "save_report_record",
        "list_reports",
        "get_settings",
        "update_settings",
    ):
        fn = getattr(db, fn_name)
        if fn.__defaults__:
            # replace trailing db_path default
            fn.__defaults__ = fn.__defaults__[:-1] + (test_db,)
    monkeypatch.setattr(db, "UPLOADS_DIR", test_uploads)
    monkeypatch.setattr(main_mod, "UPLOADS_DIR", test_uploads)
    monkeypatch.setattr(main_mod, "_get_api_key", lambda override=None: override or "")
    monkeypatch.setattr(ai_mod, "get_configured_api_key", lambda override=None: override or "")

    client = TestClient(app)

    # 1. Health & Empty State (zero preloaded random data)
    health = client.get("/api/health")
    assert health.status_code == 200
    assert len(health.json()["chart_types"]) == 12
    assert client.get("/api/datasets").json()["datasets"] == []

    # 2. Upload real CSV
    csv_data = (
        "Order_Date,Region,Category,Sales,Profit\n"
        "2025-01-10,North,Software,1000,400\n"
        "2025-02-12,South,Hardware,500,120\n"
        "2025-03-15,North,Software,1500,650\n"
        "2025-03-15,North,Software,1500,650\n"
        "2025-04-20,East,Services,800,\n"
    ).encode("utf-8")
    up = client.post("/api/datasets/upload", files=[("files", ("sales_test.csv", csv_data, "text/csv"))])
    assert up.status_code == 200
    ds_id = up.json()["uploaded"][0]["id"]

    # 3. Overview & KPI verification (actual math: sum of Sales = 5300)
    ov = client.get(f"/api/datasets/{ds_id}/overview").json()
    assert ov["dataset"]["row_count"] == 5
    assert any("5,300" in k["value"] for k in ov["kpis"])
    assert len(ov["charts"]) >= 3

    # 4. Data Analysis endpoints (descriptive, univariate, bivariate, multivariate)
    an = client.get(f"/api/datasets/{ds_id}/analysis").json()
    assert an["duplicate_analysis"]["duplicate_count"] == 1
    assert any(r["Column"] == "Sales" and r["Sum"] == 5300.0 for r in an["numeric_summary"])

    uni = client.post(f"/api/datasets/{ds_id}/univariate", json={"column": "Sales"}).json()
    assert uni["stats"]["Mean"] == 1060.0

    bi = client.post(f"/api/datasets/{ds_id}/bivariate", json={"col_x": "Region", "col_y": "Sales"}).json()
    assert bi["mode"] == "categorical_numeric"

    # 5. Visualization Studio build + PNG/SVG/CSV/PDF exports
    chart_cfg = {"chart_type": "Bar Chart", "x_col": "Region", "y_col": "Sales", "aggregation": "sum"}
    built = client.post(f"/api/datasets/{ds_id}/charts/build", json=chart_cfg)
    assert built.status_code == 200
    assert "figure" in built.json()

    for fmt, prefix in (("png", b"\x89PNG"), ("svg", b"<svg"), ("pdf", b"%PDF-"), ("csv", b"\xef\xbb\xbf")):
        exp = client.post(f"/api/datasets/{ds_id}/charts/export", json={**chart_cfg, "format": fmt})
        assert exp.status_code == 200, f"Chart export {fmt} failed: {exp.text}"
        assert prefix in exp.content[:256]

    # 6. AI Assistant chat (verified Pandas fallback + top records + bar chart intent)
    chat_avg = client.post(f"/api/datasets/{ds_id}/ai/chat", json={"question": "Calculate average sales"})
    assert chat_avg.status_code == 200
    assert "1,060.00" in chat_avg.json()["content"]

    chat_top = client.post(f"/api/datasets/{ds_id}/ai/chat", json={"question": "Show top 5 records"})
    assert chat_top.status_code == 200
    assert len(chat_top.json()["meta"]["table_data"]) == 5

    chat_chart = client.post(f"/api/datasets/{ds_id}/ai/chat", json={"question": "Generate a bar chart of sales"})
    assert chat_chart.status_code == 200
    assert chat_chart.json()["meta"]["chart_payload"] is not None

    # 7. AI Insights separation
    ins = client.post(f"/api/datasets/{ds_id}/insights").json()
    assert len(ins["statistical_findings"]) >= 1
    assert "answer" in ins["ai_interpretation"]

    # 8. Complete PDF report & Dataset exports (CSV, XLSX, JSON)
    rep = client.post(
        f"/api/datasets/{ds_id}/reports/pdf",
        json={"report_type": "complete", "include_charts": True, "include_ai_insights": True},
    )
    assert rep.status_code == 200
    assert rep.content.startswith(b"%PDF-")

    for fmt, sig in (("csv_original", b"Order_Date"), ("xlsx", b"PK\x03\x04"), ("json", b"[")):
        d_res = client.get(f"/api/datasets/{ds_id}/export/{fmt}")
        assert d_res.status_code == 200
        assert sig in d_res.content[:64]

    # 9. History recorded & Settings health check
    hist = client.get("/api/history").json()
    assert len(hist["datasets"]) == 1
    assert len(hist["reports"]) == 1

    health_res = client.post(
        "/api/settings/test-gemini",
        json={"api_key": "invalid_dummy_key_for_test", "model": "gemini-2.5-flash"},
    ).json()
    assert health_res["connected"] is False

