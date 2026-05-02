from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path

from .models import ExtractionResult

LOGGER = logging.getLogger(__name__)


class SQLiteStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS extractions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company TEXT NOT NULL,
                    form_type TEXT NOT NULL,
                    filing_date TEXT NOT NULL,
                    source_url TEXT NOT NULL UNIQUE,
                    revenue TEXT,
                    summary TEXT NOT NULL,
                    risks_json TEXT NOT NULL,
                    extraction_mode TEXT NOT NULL,
                    model TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            connection.commit()
        LOGGER.info("SQLite database ready at %s", self.db_path)

    def save(self, result: ExtractionResult) -> None:
        payload = result.to_dict()
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(
                """
                INSERT INTO extractions (
                    company,
                    form_type,
                    filing_date,
                    source_url,
                    revenue,
                    summary,
                    risks_json,
                    extraction_mode,
                    model,
                    payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(source_url) DO UPDATE SET
                    company = excluded.company,
                    form_type = excluded.form_type,
                    filing_date = excluded.filing_date,
                    revenue = excluded.revenue,
                    summary = excluded.summary,
                    risks_json = excluded.risks_json,
                    extraction_mode = excluded.extraction_mode,
                    model = excluded.model,
                    payload_json = excluded.payload_json
                """,
                (
                    result.company,
                    result.form_type,
                    result.filing_date,
                    result.source_url,
                    result.revenue,
                    result.summary,
                    json.dumps(result.risks, ensure_ascii=True, indent=2),
                    result.extraction_mode,
                    result.model,
                    json.dumps(payload, ensure_ascii=True, indent=2),
                ),
            )
            connection.commit()
        LOGGER.info("Saved extraction result to SQLite for %s", result.source_url)

