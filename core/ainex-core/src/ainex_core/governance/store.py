"""Small SQLite store used by permissions, approvals, and audit modules."""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any


class GovernanceStore:
    """Thread-safe persistence with no network or shell capabilities."""

    def __init__(self, db_path: str | Path = "data/ainex_governance.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._migrate()

    def _migrate(self) -> None:
        with self._lock, self._conn:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS permission_grants (
                    id TEXT PRIMARY KEY, subject TEXT NOT NULL, capability_id TEXT NOT NULL,
                    resource TEXT NOT NULL, operation TEXT NOT NULL, scope TEXT NOT NULL,
                    level TEXT NOT NULL, enabled INTEGER NOT NULL, expires_at TEXT,
                    created_at TEXT NOT NULL, revoked_at TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_permission_lookup
                    ON permission_grants(subject, capability_id, resource, operation, scope);
                CREATE TABLE IF NOT EXISTS approval_requests (
                    id TEXT PRIMARY KEY, execution_id TEXT NOT NULL UNIQUE, requester TEXT NOT NULL,
                    capability_id TEXT NOT NULL, resource TEXT NOT NULL, operation TEXT NOT NULL,
                    scope TEXT NOT NULL, parameters_json TEXT NOT NULL, parameter_digest TEXT NOT NULL,
                    status TEXT NOT NULL, expires_at TEXT NOT NULL, created_at TEXT NOT NULL,
                    decided_at TEXT, decided_by TEXT
                );
                CREATE TABLE IF NOT EXISTS audit_events (
                    id TEXT PRIMARY KEY, execution_id TEXT NOT NULL, capability_id TEXT NOT NULL,
                    requester TEXT NOT NULL, resource TEXT, operation TEXT, policy_decision TEXT NOT NULL,
                    approval_id TEXT, timestamp TEXT NOT NULL, result TEXT, error TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_audit_execution ON audit_events(execution_id);
                """
            )

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Cursor:
        with self._lock:
            cursor = self._conn.execute(sql, params)
            self._conn.commit()
            return cursor

    def executemany(self, sql: str, rows: list[tuple[Any, ...]]) -> None:
        with self._lock, self._conn:
            self._conn.executemany(sql, rows)

    @staticmethod
    def encode(value: Any) -> str:
        return json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )

    def close(self) -> None:
        with self._lock:
            self._conn.close()
