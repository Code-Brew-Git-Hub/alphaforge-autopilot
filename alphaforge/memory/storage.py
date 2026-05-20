from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

from pydantic import BaseModel


class JsonEncoder(json.JSONEncoder):
    def default(self, obj: Any) -> Any:
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, BaseModel):
            return obj.model_dump(mode="json")
        return super().default(obj)


class Storage:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.logs_dir = self.root / "logs"
        self.traces_dir = self.root / "decision_traces"
        self.black_box_dir = self.root / "black_box"
        self.reports_dir = self.root / "reports"
        self.checkpoints_dir = self.root / "state_checkpoints"
        for directory in [
            self.logs_dir,
            self.traces_dir,
            self.black_box_dir,
            self.reports_dir,
            self.checkpoints_dir,
        ]:
            directory.mkdir(parents=True, exist_ok=True)
        self.db_path = self.root / "alphaforge.db"
        self.init_db()

    def init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_status (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    payload TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS portfolio_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cycle_id TEXT,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cycle_id TEXT,
                    action TEXT,
                    symbol TEXT,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS opportunities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cycle_id TEXT,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS risk_reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cycle_id TEXT,
                    approved INTEGER,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cycle_id TEXT,
                    symbol TEXT,
                    status TEXT,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def _json(self, payload: Any) -> str:
        if isinstance(payload, BaseModel):
            payload = payload.model_dump(mode="json")
        return json.dumps(payload, ensure_ascii=False, cls=JsonEncoder)

    def append_jsonl(self, path: Path, payload: Any) -> None:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(self._json(payload) + "\n")

    def save_agent_status(self, payload: Any) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO agent_status (id, payload, updated_at) VALUES (1, ?, ?)",
                (self._json(payload), now),
            )
            conn.commit()

    def insert(self, table: str, payload: Any, cycle_id: Optional[str] = None, **fields: Any) -> None:
        now = datetime.now(timezone.utc).isoformat()
        payload_json = self._json(payload)
        with sqlite3.connect(self.db_path) as conn:
            if table == "portfolio_snapshots":
                conn.execute(
                    "INSERT INTO portfolio_snapshots (cycle_id, payload, created_at) VALUES (?, ?, ?)",
                    (cycle_id, payload_json, now),
                )
            elif table == "decisions":
                conn.execute(
                    "INSERT INTO decisions (cycle_id, action, symbol, payload, created_at) VALUES (?, ?, ?, ?, ?)",
                    (cycle_id, fields.get("action"), fields.get("symbol"), payload_json, now),
                )
            elif table == "opportunities":
                conn.execute(
                    "INSERT INTO opportunities (cycle_id, payload, created_at) VALUES (?, ?, ?)",
                    (cycle_id, payload_json, now),
                )
            elif table == "risk_reports":
                conn.execute(
                    "INSERT INTO risk_reports (cycle_id, approved, payload, created_at) VALUES (?, ?, ?, ?)",
                    (cycle_id, 1 if fields.get("approved") else 0, payload_json, now),
                )
            elif table == "orders":
                conn.execute(
                    "INSERT INTO orders (cycle_id, symbol, status, payload, created_at) VALUES (?, ?, ?, ?, ?)",
                    (cycle_id, fields.get("symbol"), fields.get("status"), payload_json, now),
                )
            else:
                raise ValueError(f"Unsupported table: {table}")
            conn.commit()

    def fetch_latest_payload(self, table: str) -> Optional[dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(f"SELECT payload FROM {table} ORDER BY id DESC LIMIT 1")
            row = cursor.fetchone()
        if not row:
            return None
        return json.loads(row[0])

    def fetch_recent_payloads(self, table: str, limit: int = 50) -> list[dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(f"SELECT payload FROM {table} ORDER BY id DESC LIMIT ?", (limit,))
            rows = cursor.fetchall()
        return [json.loads(row[0]) for row in rows]

    def latest_agent_status(self) -> Optional[dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT payload FROM agent_status WHERE id = 1")
            row = cursor.fetchone()
        if not row:
            return None
        return json.loads(row[0])


def build_storage(root: Path) -> Storage:
    return Storage(root)
