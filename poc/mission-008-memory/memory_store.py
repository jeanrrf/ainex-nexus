"""SQLite-backed memory store for AINEX NEXUS Memory Core.

Implements the MemoryAdapter interface using Python's built-in sqlite3.
Schema migrations are versioned and idempotent.
"""

from __future__ import annotations

import shutil
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import List

from memory_adapter import (
    MemoryAdapter,
    MemoryCreateInput,
    MemoryRecord,
    MemorySearchResult,
    MemoryUpdateInput,
)

_UTC = UTC


def _now_iso() -> str:
    return datetime.now(_UTC).isoformat()


def _parse_iso(value: str | None) -> datetime:
    if not value:
        return datetime.now(_UTC)
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return datetime.now(_UTC)


def _row_to_record(row: sqlite3.Row) -> MemoryRecord:
    return MemoryRecord(
        id=row["id"],
        category=row["category"],
        scope=row["scope"],
        content=row["content"],
        source=row["source"],
        confidence=row["confidence"],
        relevance=row["relevance"],
        state=row["state"],
        created_at=_parse_iso(row["created_at"]),
        updated_at=_parse_iso(row["updated_at"]),
    )


class SQLiteMemoryStore(MemoryAdapter):
    """SQLite implementation of the MemoryAdapter.

    The database file is created at `db_path`. All writes run inside
    transactions; reads use a separate connection when possible.
    """

    MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"

    def __init__(self, db_path: str | Path = "data/ainex_memory.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: sqlite3.Connection | None = None
        self._lock = threading.Lock()
        self._connect()
        self.migrate()

    def _connect(self) -> None:
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.execute("PRAGMA synchronous=NORMAL")

    def _locked(self, fn):
        """Execute `fn` under the store lock to serialize access to the shared connection."""
        with self._lock:
            return fn()

    def _executescript(self, script: str) -> None:
        assert self._conn is not None
        self._conn.executescript(script)
        self._conn.commit()

    def migrate(self) -> None:
        """Run pending schema migrations in version order."""
        # Ensure the migrations tracking table exists before querying it.
        assert self._conn is not None
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        self._conn.commit()

        migration_files = sorted(self.MIGRATIONS_DIR.glob("*.sql"))
        for migration_file in migration_files:
            version = int(migration_file.stem.split("_")[0])
            applied = self._is_migration_applied(version)
            if applied:
                continue
            script = migration_file.read_text(encoding="utf-8")
            self._executescript(script)
            self._conn.execute(
                "INSERT OR IGNORE INTO schema_migrations (version) VALUES (?)",
                (version,),
            )
            self._conn.commit()

    def _is_migration_applied(self, version: int) -> bool:
        assert self._conn is not None
        cur = self._conn.execute(
            "SELECT 1 FROM schema_migrations WHERE version = ?", (version,)
        )
        return cur.fetchone() is not None

    def create(self, memory: MemoryCreateInput) -> MemoryRecord:
        """Create a new memory record."""
        return self._locked(self._create_unlocked(memory))

    def _create_unlocked(self, memory: MemoryCreateInput) -> MemoryRecord:
        MemoryAdapter.validate_category(memory.category)
        MemoryAdapter.validate_state(memory.state)
        MemoryAdapter.validate_confidence(memory.confidence)
        MemoryAdapter.validate_relevance(memory.relevance)

        import uuid

        memory_id = str(uuid.uuid4())
        now = _now_iso()

        assert self._conn is not None
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO memories
                    (id, category, scope, content, source, confidence, relevance, state, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    memory_id,
                    memory.category,
                    memory.scope,
                    memory.content,
                    memory.source,
                    memory.confidence,
                    memory.relevance,
                    memory.state,
                    now,
                    now,
                ),
            )

        record = self.get(memory_id)
        if record is None:
            raise RuntimeError(f"Memory {memory_id} not found after creation")
        return record

    def get(self, memory_id: str) -> MemoryRecord | None:
        """Retrieve a memory by its id."""
        return self._locked(self._get_unlocked(memory_id))

    def _get_unlocked(self, memory_id: str) -> MemoryRecord | None:
        assert self._conn is not None
        cur = self._conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,))
        row = cur.fetchone()
        return _row_to_record(row) if row else None

    def list(
        self,
        *,
        category: str | None = None,
        state: str | None = None,
        scope: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[MemoryRecord]:
        """List memories with optional filters."""
        return self._locked(
            lambda: self._list_unlocked(
                category=category, state=state, scope=scope, limit=limit, offset=offset
            )
        )

    def _list_unlocked(
        self,
        *,
        category: str | None = None,
        state: str | None = None,
        scope: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[MemoryRecord]:
        assert self._conn is not None
        conditions: list[str] = []
        params: list = []

        if category is not None:
            MemoryAdapter.validate_category(category)
            conditions.append("category = ?")
            params.append(category)

        if state is not None:
            MemoryAdapter.validate_state(state)
            conditions.append("state = ?")
            params.append(state)

        if scope is not None:
            conditions.append("scope = ?")
            params.append(scope)

        where_clause = ""
        if conditions:
            where_clause = "WHERE " + " AND ".join(conditions)

        sql = f"""
            SELECT * FROM memories
            {where_clause}
            ORDER BY updated_at DESC
            LIMIT ? OFFSET ?
        """
        params.extend([limit, offset])
        cur = self._conn.execute(sql, params)
        return [_row_to_record(row) for row in cur.fetchall()]

    def search(
        self,
        *,
        query: str,
        category: str | None = None,
        state: str | None = None,
        scope: str | None = None,
        limit: int = 20,
    ) -> List[MemorySearchResult]:
        """Full-text search over memory content using SQLite FTS5.

        Falls back to a LIKE-based search if FTS5 is unavailable.
        """
        return self._locked(
            lambda: self._search_unlocked(
                query=query, category=category, state=state, scope=scope, limit=limit
            )
        )

    def _search_unlocked(
        self,
        *,
        query: str,
        category: str | None = None,
        state: str | None = None,
        scope: str | None = None,
        limit: int = 20,
    ) -> List[MemorySearchResult]:
        """Full-text search over memory content using SQLite FTS5.

        Falls back to a LIKE-based search if FTS5 is unavailable.
        """
        assert self._conn is not None
        conditions: list[str] = []
        params: list = []

        if category is not None:
            MemoryAdapter.validate_category(category)
            conditions.append("m.category = ?")
            params.append(category)

        if state is not None:
            MemoryAdapter.validate_state(state)
            conditions.append("m.state = ?")
            params.append(state)

        if scope is not None:
            conditions.append("m.scope = ?")
            params.append(scope)

        where_clause = ""
        if conditions:
            where_clause = "WHERE " + " AND ".join(conditions)

        # Try FTS5 first
        try:
            fts_params = list(params)
            fts_sql = f"""
                SELECT m.*, bm25(memories_fts) AS score
                FROM memories_fts fts
                JOIN memories m ON m.rowid = fts.rowid
                WHERE memories_fts MATCH ?
                {where_clause}
                ORDER BY score
                LIMIT ?
            """
            fts_params.append(query)
            fts_params.append(limit)
            cur = self._conn.execute(fts_sql, fts_params)
            rows = cur.fetchall()
            return [
                MemorySearchResult(record=_row_to_record(row), score=row["score"])
                for row in rows
            ]
        except sqlite3.OperationalError:
            # FTS5 not available; fallback to LIKE
            like_pattern = f"%{query}%"
            if where_clause:
                like_sql = f"""
                    SELECT * FROM memories m
                    {where_clause}
                    AND m.content LIKE ?
                    ORDER BY m.updated_at DESC
                    LIMIT ?
                """
            else:
                like_sql = """
                    SELECT * FROM memories m
                    WHERE m.content LIKE ?
                    ORDER BY m.updated_at DESC
                    LIMIT ?
                """
            params.append(like_pattern)
            params.append(limit)
            cur = self._conn.execute(like_sql, params)
            rows = cur.fetchall()
            return [
                MemorySearchResult(record=_row_to_record(row), score=None)
                for row in rows
            ]

    def update(self, memory_id: str, patch: MemoryUpdateInput) -> MemoryRecord | None:
        """Update fields of an existing memory."""
        return self._locked(lambda: self._update_unlocked(memory_id, patch))

    def _update_unlocked(self, memory_id: str, patch: MemoryUpdateInput) -> MemoryRecord | None:
        if patch.category is not None:
            MemoryAdapter.validate_category(patch.category)
        if patch.state is not None:
            MemoryAdapter.validate_state(patch.state)
        if patch.confidence is not None:
            MemoryAdapter.validate_confidence(patch.confidence)
        if patch.relevance is not None:
            MemoryAdapter.validate_relevance(patch.relevance)

        updates: list[str] = []
        params: list = []

        if patch.category is not None:
            updates.append("category = ?")
            params.append(patch.category)
        if patch.scope is not None:
            updates.append("scope = ?")
            params.append(patch.scope)
        if patch.content is not None:
            updates.append("content = ?")
            params.append(patch.content)
        if patch.source is not None:
            updates.append("source = ?")
            params.append(patch.source)
        if patch.confidence is not None:
            updates.append("confidence = ?")
            params.append(patch.confidence)
        if patch.relevance is not None:
            updates.append("relevance = ?")
            params.append(patch.relevance)
        if patch.state is not None:
            updates.append("state = ?")
            params.append(patch.state)

        if not updates:
            return self._get_unlocked(memory_id)

        updates.append("updated_at = ?")
        params.append(_now_iso())
        params.append(memory_id)

        assert self._conn is not None
        with self._conn:
            self._conn.execute(
                f"UPDATE memories SET {', '.join(updates)} WHERE id = ?",
                params,
            )

        return self._get_unlocked(memory_id)

    def delete(self, memory_id: str) -> bool:
        """Delete a memory. Returns True if a row was removed."""
        return self._locked(lambda: self._delete_unlocked(memory_id))

    def _delete_unlocked(self, memory_id: str) -> bool:
        assert self._conn is not None
        with self._conn:
            cur = self._conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            return cur.rowcount > 0

    def backup(self, destination_path: str) -> None:
        """Backup the database to a file using SQLite online backup API."""
        return self._locked(lambda: self._backup_unlocked(destination_path))

    def _backup_unlocked(self, destination_path: str) -> None:
        dest = Path(destination_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        assert self._conn is not None
        dest_conn = sqlite3.connect(str(dest))
        try:
            self._conn.backup(dest_conn)
        finally:
            dest_conn.close()

    def restore(self, source_path: str) -> None:
        """Restore the database from a backup file."""
        return self._locked(lambda: self._restore_unlocked(source_path))

    def _restore_unlocked(self, source_path: str) -> None:
        src = Path(source_path)
        if not src.exists():
            raise FileNotFoundError(f"Backup file not found: {src}")
        assert self._conn is not None
        self._conn.close()
        shutil.copy2(src, self.db_path)
        # Copiar também arquivos WAL e SHM, se existirem, para preservar o estado transacional.
        for suffix in ("-wal", "-shm"):
            sidecar = src.with_suffix(src.suffix + suffix)
            if sidecar.exists():
                shutil.copy2(sidecar, self.db_path.with_suffix(self.db_path.suffix + suffix))
        self._connect()
        self.migrate()

    def close(self) -> None:
        """Release any held resources."""
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def __enter__(self) -> SQLiteMemoryStore:  # noqa: PYI034 — retorna self explicitamente, conforme esperado
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
