"""SQLite persistence layer for datasets, analysis sessions, AI conversations, charts, reports, and settings."""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from modules.config import DB_PATH, DEFAULT_GEMINI_MODEL, UPLOADS_DIR, ensure_runtime_dirs


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


@contextmanager
def _get_conn(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    ensure_runtime_dirs()
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path = DB_PATH) -> None:
    """Initialize SQLite schema for application history and preferences."""
    with _get_conn(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS datasets (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                file_format TEXT NOT NULL,
                file_size_bytes INTEGER NOT NULL,
                row_count INTEGER NOT NULL,
                col_count INTEGER NOT NULL,
                is_document INTEGER NOT NULL DEFAULT 0,
                raw_path TEXT NOT NULL,
                cleaned_path TEXT,
                use_cleaned INTEGER NOT NULL DEFAULT 0,
                metadata_json TEXT NOT NULL,
                document_json TEXT NOT NULL,
                warnings_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dataset_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                meta_json TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS visualizations (
                id TEXT PRIMARY KEY,
                dataset_id TEXT NOT NULL,
                title TEXT NOT NULL,
                chart_type TEXT NOT NULL,
                config_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS reports (
                id TEXT PRIMARY KEY,
                dataset_id TEXT NOT NULL,
                report_type TEXT NOT NULL,
                title TEXT NOT NULL,
                file_name TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        defaults = {
            "theme": "light",
            "gemini_model": DEFAULT_GEMINI_MODEL,
            "redact_sensitive": "true",
            "user_name": "Data Analyst",
            "user_email": "",
            "user_role": "Analytics Workspace",
        }
        for k, v in defaults.items():
            conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))


def save_dataset_record(
    name: str,
    file_format: str,
    file_size_bytes: int,
    row_count: int,
    col_count: int,
    is_document: bool,
    raw_parquet_bytes: bytes,
    metadata: dict[str, Any],
    document_info: dict[str, Any],
    warnings: list[str],
    db_path: Path = DB_PATH,
) -> str:
    """Persist an uploaded dataset snapshot and metadata cleanly."""
    init_db(db_path)
    dataset_id = uuid.uuid4().hex[:12]
    storage_dir = UPLOADS_DIR / dataset_id
    storage_dir.mkdir(parents=True, exist_ok=True)
    raw_path = storage_dir / "raw.pkl"
    raw_path.write_bytes(raw_parquet_bytes)

    now = _utc_now()
    with _get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO datasets (
                id, name, file_format, file_size_bytes, row_count, col_count,
                is_document, raw_path, cleaned_path, use_cleaned,
                metadata_json, document_json, warnings_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, 0, ?, ?, ?, ?, ?)
            """,
            (
                dataset_id,
                name,
                file_format,
                file_size_bytes,
                row_count,
                col_count,
                1 if is_document else 0,
                str(raw_path),
                json.dumps(metadata, default=str),
                json.dumps(document_info, default=str),
                json.dumps(warnings),
                now,
                now,
            ),
        )
    return dataset_id


def update_cleaned_dataset(
    dataset_id: str,
    cleaned_pickle_bytes: bytes,
    use_cleaned: bool,
    db_path: Path = DB_PATH,
) -> None:
    init_db(db_path)
    storage_dir = UPLOADS_DIR / dataset_id
    storage_dir.mkdir(parents=True, exist_ok=True)
    cleaned_path = storage_dir / "cleaned.pkl"
    cleaned_path.write_bytes(cleaned_pickle_bytes)
    with _get_conn(db_path) as conn:
        conn.execute(
            "UPDATE datasets SET cleaned_path = ?, use_cleaned = ?, updated_at = ? WHERE id = ?",
            (str(cleaned_path), 1 if use_cleaned else 0, _utc_now(), dataset_id),
        )


def set_dataset_cleaned_mode(dataset_id: str, use_cleaned: bool, db_path: Path = DB_PATH) -> None:
    init_db(db_path)
    with _get_conn(db_path) as conn:
        conn.execute(
            "UPDATE datasets SET use_cleaned = ?, updated_at = ? WHERE id = ?",
            (1 if use_cleaned else 0, _utc_now(), dataset_id),
        )


def get_dataset_record(dataset_id: str, db_path: Path = DB_PATH) -> dict[str, Any] | None:
    init_db(db_path)
    with _get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
        return _row_to_dataset(row) if row else None


def list_datasets(db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    init_db(db_path)
    with _get_conn(db_path) as conn:
        rows = conn.execute("SELECT * FROM datasets ORDER BY updated_at DESC, created_at DESC").fetchall()
        return [_row_to_dataset(r) for r in rows]


def delete_dataset_record(dataset_id: str, db_path: Path = DB_PATH) -> bool:
    init_db(db_path)
    rec = get_dataset_record(dataset_id, db_path)
    if not rec:
        return False
    with _get_conn(db_path) as conn:
        conn.execute("DELETE FROM conversations WHERE dataset_id = ?", (dataset_id,))
        conn.execute("DELETE FROM visualizations WHERE dataset_id = ?", (dataset_id,))
        conn.execute("DELETE FROM reports WHERE dataset_id = ?", (dataset_id,))
        conn.execute("DELETE FROM datasets WHERE id = ?", (dataset_id,))
    storage_dir = UPLOADS_DIR / dataset_id
    if storage_dir.exists():
        for p in storage_dir.glob("*"):
            p.unlink(missing_ok=True)
        storage_dir.rmdir()
    return True


def add_conversation_message(
    dataset_id: str,
    role: str,
    content: str,
    meta: dict[str, Any] | None = None,
    db_path: Path = DB_PATH,
) -> None:
    init_db(db_path)
    with _get_conn(db_path) as conn:
        conn.execute(
            "INSERT INTO conversations (dataset_id, role, content, meta_json, created_at) VALUES (?, ?, ?, ?, ?)",
            (dataset_id, role, content, json.dumps(meta or {}, default=str), _utc_now()),
        )


def get_conversation_messages(dataset_id: str, db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    init_db(db_path)
    with _get_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT id, dataset_id, role, content, meta_json, created_at FROM conversations WHERE dataset_id = ? ORDER BY id ASC",
            (dataset_id,),
        ).fetchall()
        return [
            {
                "id": r["id"],
                "dataset_id": r["dataset_id"],
                "role": r["role"],
                "content": r["content"],
                "meta": json.loads(r["meta_json"] or "{}"),
                "created_at": r["created_at"],
            }
            for r in rows
        ]


def clear_conversation_messages(dataset_id: str, db_path: Path = DB_PATH) -> None:
    init_db(db_path)
    with _get_conn(db_path) as conn:
        conn.execute("DELETE FROM conversations WHERE dataset_id = ?", (dataset_id,))


def save_visualization_record(
    dataset_id: str,
    title: str,
    chart_type: str,
    config: dict[str, Any],
    db_path: Path = DB_PATH,
) -> str:
    init_db(db_path)
    viz_id = uuid.uuid4().hex[:10]
    with _get_conn(db_path) as conn:
        conn.execute(
            "INSERT INTO visualizations (id, dataset_id, title, chart_type, config_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (viz_id, dataset_id, title, chart_type, json.dumps(config, default=str), _utc_now()),
        )
    return viz_id


def list_visualizations(dataset_id: str | None = None, db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    init_db(db_path)
    with _get_conn(db_path) as conn:
        if dataset_id:
            rows = conn.execute(
                "SELECT * FROM visualizations WHERE dataset_id = ? ORDER BY created_at DESC", (dataset_id,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM visualizations ORDER BY created_at DESC LIMIT 50").fetchall()
        return [
            {
                "id": r["id"],
                "dataset_id": r["dataset_id"],
                "title": r["title"],
                "chart_type": r["chart_type"],
                "config": json.loads(r["config_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]


def save_report_record(
    dataset_id: str,
    report_type: str,
    title: str,
    file_name: str,
    db_path: Path = DB_PATH,
) -> str:
    init_db(db_path)
    rep_id = uuid.uuid4().hex[:10]
    with _get_conn(db_path) as conn:
        conn.execute(
            "INSERT INTO reports (id, dataset_id, report_type, title, file_name, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (rep_id, dataset_id, report_type, title, file_name, _utc_now()),
        )
    return rep_id


def list_reports(db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    init_db(db_path)
    with _get_conn(db_path) as conn:
        rows = conn.execute("SELECT * FROM reports ORDER BY created_at DESC LIMIT 50").fetchall()
        return [dict(r) for r in rows]


def get_settings(db_path: Path = DB_PATH) -> dict[str, str]:
    init_db(db_path)
    with _get_conn(db_path) as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        return {r["key"]: r["value"] for r in rows}


def update_settings(updates: dict[str, Any], db_path: Path = DB_PATH) -> dict[str, str]:
    init_db(db_path)
    with _get_conn(db_path) as conn:
        for k, v in updates.items():
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (str(k), str(v)),
            )
    return get_settings(db_path)


def _row_to_dataset(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "file_format": row["file_format"],
        "file_size_bytes": row["file_size_bytes"],
        "row_count": row["row_count"],
        "col_count": row["col_count"],
        "is_document": bool(row["is_document"]),
        "raw_path": row["raw_path"],
        "cleaned_path": row["cleaned_path"],
        "use_cleaned": bool(row["use_cleaned"]),
        "metadata": json.loads(row["metadata_json"] or "{}"),
        "document_info": json.loads(row["document_json"] or "{}"),
        "warnings": json.loads(row["warnings_json"] or "[]"),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }

