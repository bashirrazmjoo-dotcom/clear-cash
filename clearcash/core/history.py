"""SQLite storage: scan history, cleaning history and settings."""

from __future__ import annotations

import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from .. import config
from .models import CleanResult, ScanResult

SCHEMA = """
CREATE TABLE IF NOT EXISTS scans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    duration REAL NOT NULL,
    apps INTEGER NOT NULL,
    folders INTEGER NOT NULL,
    files INTEGER NOT NULL,
    bytes INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS cleanings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    freed INTEGER NOT NULL,
    deleted INTEGER NOT NULL,
    skipped_in_use INTEGER NOT NULL,
    skipped_invalid INTEGER NOT NULL,
    details TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

DEFAULT_SETTINGS = {
    "check_updates_on_start": "1",
    "extra_min_age_minutes": "0",
    "language": "",
}


class HistoryDB:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = str(path or config.db_path())
        with self._conn() as conn:
            conn.executescript(SCHEMA)

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    # ------------------------------------------------------------------ scans
    def add_scan(self, result: ScanResult) -> int:
        with closing(self._conn()) as conn, conn:
            cur = conn.execute(
                "INSERT INTO scans (ts, duration, apps, folders, files, bytes) VALUES (?,?,?,?,?,?)",
                (
                    result.finished_at, result.finished_at - result.started_at, len(result.apps),
                    len(result.targets), result.total_files, result.total_size,
                ),
            )
            return int(cur.lastrowid)

    def list_scans(self, limit: int = 200) -> list[dict]:
        with closing(self._conn()) as conn:
            rows = conn.execute("SELECT * FROM scans ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def last_scan(self) -> dict | None:
        rows = self.list_scans(1)
        return rows[0] if rows else None

    # -------------------------------------------------------------- cleanings
    def add_cleaning(self, result: CleanResult) -> int:
        with closing(self._conn()) as conn, conn:
            cur = conn.execute(
                "INSERT INTO cleanings (ts, freed, deleted, skipped_in_use, skipped_invalid, details) "
                "VALUES (?,?,?,?,?,?)",
                (
                    time.time(), result.freed_bytes, result.deleted_files, result.skipped_in_use,
                    result.skipped_invalid, json.dumps(result.per_target),
                ),
            )
            return int(cur.lastrowid)

    def list_cleanings(self, limit: int = 200) -> list[dict]:
        with closing(self._conn()) as conn:
            rows = conn.execute("SELECT * FROM cleanings ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def total_freed(self) -> int:
        with closing(self._conn()) as conn:
            row = conn.execute("SELECT COALESCE(SUM(freed), 0) AS s FROM cleanings").fetchone()
        return int(row["s"])

    def clear_history(self) -> None:
        with closing(self._conn()) as conn, conn:
            conn.execute("DELETE FROM scans")
            conn.execute("DELETE FROM cleanings")

    # --------------------------------------------------------------- settings
    def get_setting(self, key: str) -> str:
        with closing(self._conn()) as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        if row is not None:
            return str(row["value"])
        return DEFAULT_SETTINGS.get(key, "")

    def set_setting(self, key: str, value: str) -> None:
        with closing(self._conn()) as conn, conn:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, str(value)),
            )

    def get_bool(self, key: str) -> bool:
        return self.get_setting(key) == "1"

    def get_int(self, key: str) -> int:
        try:
            return int(self.get_setting(key))
        except ValueError:
            return 0
