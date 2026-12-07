"""SQLite-backed memory store for AINEX LOCAL Memory Core.

Implements the MemoryAdapter interface using Python's built-in sqlite3.
Schema migrations are versioned and idempotent.
"""

from __future__ import annotations

import builtins
import os
import sqlite3
import tempfile
import threading
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Self, TypeVar

from .memory_adapter import (
    MemoryAdapter,
    MemoryCreateInput,
    MemoryRecord,
    MemorySearchResult,
    MemoryUpdateInput,
)

_UTC = UTC
_T = TypeVar("_T")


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
        expires_at=_parse_iso(row["expires_at"]) if row["expires_at"] else None,
    )


class SQLiteMemoryStore(MemoryAdapter):
    """SQLite implementation of the MemoryAdapter.

    The database file is created at `db_path`. A single shared connection is
    serialized by a re-entrant lock for reads, writes, migrations, and backups.
    """

    MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"

    def __init__(self, db_path: str | Path = "data/ainex_memory.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: sqlite3.Connection | None = None
        self._lock = threading.RLock()
        self._connect()
        self.migrate()

    def _connect(self) -> None:
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.execute("PRAGMA synchronous=NORMAL")

    def _locked(self, fn: Callable[[], _T]) -> _T:
        """Execute `fn` under the store lock to serialize access to the shared connection."""
        with self._lock:
            return fn()

    def _require_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            raise RuntimeError("SQLiteMemoryStore is closed")
        return self._conn

    def migrate(self) -> None:
        """Run pending schema migrations in version order."""
        self._locked(self._migrate_unlocked)

    def _migrate_unlocked(self) -> None:
        conn = self._require_conn()
        conn.execute(
            """CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.commit()

        migration_files = sorted(self.MIGRATIONS_DIR.glob("*.sql"))
        for migration_file in migration_files:
            version = int(migration_file.stem.split("_")[0])
            if self._is_migration_applied(version):
                continue
            script = migration_file.read_text(encoding="utf-8")
            try:
                conn.executescript(
                    "BEGIN IMMEDIATE;\n"
                    f"{script}\n"
                    "INSERT OR IGNORE INTO schema_migrations (version) "
                    f"VALUES ({version});\n"
                    "COMMIT;"
                )
            except sqlite3.Error:
                if conn.in_transaction:
                    conn.rollback()
                raise

    def _is_migration_applied(self, version: int) -> bool:
        cur = self._require_conn().execute(
            "SELECT 1 FROM schema_migrations WHERE version = ?", (version,)
        )
        return cur.fetchone() is not None

    def create(self, memory: MemoryCreateInput) -> MemoryRecord:
        """Create a new memory record."""
        return self._locked(lambda: self._create_unlocked(memory))

    def _create_unlocked(self, memory: MemoryCreateInput) -> MemoryRecord:
        MemoryAdapter.validate_category(memory.category)
        MemoryAdapter.validate_state(memory.state)
        MemoryAdapter.validate_confidence(memory.confidence)
        MemoryAdapter.validate_relevance(memory.relevance)

        import uuid

        memory_id = str(uuid.uuid4())
        now = _now_iso()

        conn = self._require_conn()
        with conn:
            conn.execute(
                """
                INSERT INTO memories
                    (id, category, scope, content, source, confidence, relevance, state, created_at, updated_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                    memory.expires_at,
                ),
            )

        record = self._get_unlocked(memory_id)
        if record is None:
            raise RuntimeError(f"Memory {memory_id} not found after creation")
        return record

    def get(self, memory_id: str) -> MemoryRecord | None:
        """Retrieve a memory by its id."""
        return self._locked(lambda: self._get_unlocked(memory_id))

    def _get_unlocked(self, memory_id: str) -> MemoryRecord | None:
        cur = self._require_conn().execute(
            "SELECT * FROM memories WHERE id = ?", (memory_id,)
        )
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
    ) -> builtins.list[MemoryRecord]:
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
    ) -> builtins.list[MemoryRecord]:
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
        cur = self._require_conn().execute(sql, params)
        return [_row_to_record(row) for row in cur.fetchall()]

    def search(
        self,
        *,
        query: str,
        category: str | None = None,
        state: str | None = None,
        scope: str | None = None,
        limit: int = 20,
    ) -> builtins.list[MemorySearchResult]:
        """Full-text search over memory content using SQLite FTS5.

        Falls back to literal LIKE search only when FTS5 is unavailable or
        rejects the safely quoted query syntax.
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
    ) -> builtins.list[MemorySearchResult]:
        """Full-text search over memory content using SQLite FTS5.

        Falls back only when FTS5 is unavailable or rejects quoted query syntax.
        """
        if not query.strip():
            return []

        conditions: list[str] = []
        filter_params: list[str] = []

        if category is not None:
            MemoryAdapter.validate_category(category)
            conditions.append("m.category = ?")
            filter_params.append(category)

        if state is not None:
            MemoryAdapter.validate_state(state)
            conditions.append("m.state = ?")
            filter_params.append(state)

        if scope is not None:
            conditions.append("m.scope = ?")
            filter_params.append(scope)

        where_clause = ""
        if conditions:
            where_clause = "WHERE " + " AND ".join(conditions)

        conn = self._require_conn()
        escaped_query = query.replace('"', '""')
        fts_query = f'"{escaped_query}"'
        try:
            fts_sql = f"""
                SELECT m.*, bm25(memories_fts) AS score
                FROM memories_fts fts
                JOIN memories m ON m.rowid = fts.rowid
                WHERE memories_fts MATCH ?
                {where_clause.replace("WHERE ", "AND ", 1) if where_clause else ""}
                ORDER BY score
                LIMIT ?
            """
            cur = conn.execute(fts_sql, [fts_query, *filter_params, limit])
            rows = cur.fetchall()
            return [
                MemorySearchResult(record=_row_to_record(row), score=row["score"])
                for row in rows
            ]
        except sqlite3.OperationalError as exc:
            if not _fts_fallback_error(exc):
                raise

            escaped_like_query = (
                query.replace("!", "!!").replace("%", "!%").replace("_", "!_")
            )
            like_pattern = f"%{escaped_like_query}%"
            if where_clause:
                like_sql = f"""
                    SELECT * FROM memories m
                    {where_clause}
                    AND m.content LIKE ? ESCAPE '!'
                    ORDER BY m.updated_at DESC
                    LIMIT ?
                """
            else:
                like_sql = """
                    SELECT * FROM memories m
                    WHERE m.content LIKE ? ESCAPE '!'
                    ORDER BY m.updated_at DESC
                    LIMIT ?
                """
            cur = conn.execute(like_sql, [*filter_params, like_pattern, limit])
            rows = cur.fetchall()
            return [
                MemorySearchResult(record=_row_to_record(row), score=None)
                for row in rows
            ]

    def update(self, memory_id: str, patch: MemoryUpdateInput) -> MemoryRecord | None:
        """Update fields of an existing memory."""
        return self._locked(lambda: self._update_unlocked(memory_id, patch))

    def _update_unlocked(
        self, memory_id: str, patch: MemoryUpdateInput
    ) -> MemoryRecord | None:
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
        if patch.expires_at is not None:
            updates.append("expires_at = ?")
            params.append(patch.expires_at)

        if not updates:
            return self._get_unlocked(memory_id)

        updates.append("updated_at = ?")
        params.append(_now_iso())
        params.append(memory_id)

        conn = self._require_conn()
        with conn:
            conn.execute(
                f"UPDATE memories SET {', '.join(updates)} WHERE id = ?",
                params,
            )

        return self._get_unlocked(memory_id)

    def delete(self, memory_id: str) -> bool:
        """Delete a memory. Returns True if a row was removed."""
        return self._locked(lambda: self._delete_unlocked(memory_id))

    def _delete_unlocked(self, memory_id: str) -> bool:
        conn = self._require_conn()
        with conn:
            cur = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            return cur.rowcount > 0

    def backup(self, destination_path: str) -> None:
        """Backup the database to a file using SQLite online backup API."""
        self._locked(lambda: self._backup_unlocked(destination_path))

    def _backup_unlocked(self, destination_path: str) -> None:
        dest = Path(destination_path).resolve()
        if dest == self.db_path.resolve():
            raise ValueError("Backup destination cannot be the active database")
        dest.parent.mkdir(parents=True, exist_ok=True)
        conn = self._require_conn()
        file_descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{dest.name}.", suffix=".tmp", dir=dest.parent
        )
        os.close(file_descriptor)
        temporary_path = Path(temporary_name)
        try:
            dest_conn = sqlite3.connect(str(temporary_path))
            try:
                conn.backup(dest_conn)
                integrity = dest_conn.execute("PRAGMA integrity_check").fetchone()[0]
                if integrity != "ok":
                    raise sqlite3.DatabaseError(
                        f"Backup integrity check failed: {integrity}"
                    )
            finally:
                dest_conn.close()
            os.replace(temporary_path, dest)
        finally:
            for path in (
                temporary_path,
                Path(f"{temporary_path}-journal"),
                Path(f"{temporary_path}-wal"),
                Path(f"{temporary_path}-shm"),
            ):
                path.unlink(missing_ok=True)

    def restore(self, source_path: str) -> None:
        """Restore the database from a backup file."""
        self._locked(lambda: self._restore_unlocked(source_path))

    def _restore_unlocked(self, source_path: str) -> None:
        src = Path(source_path).resolve(strict=True)
        if src == self.db_path.resolve():
            raise ValueError("Restore source cannot be the active database")

        conn = self._require_conn()
        source_conn = sqlite3.connect(src.as_uri() + "?mode=ro", uri=True)
        try:
            integrity = source_conn.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                raise sqlite3.DatabaseError(
                    f"Restore source integrity check failed: {integrity}"
                )

            tables = {
                row[0]
                for row in source_conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            if "memories" not in tables:
                raise sqlite3.DatabaseError("Restore source has no memories table")
            columns = {
                row[1] for row in source_conn.execute("PRAGMA table_info(memories)")
            }
            required_columns = {
                "id",
                "category",
                "scope",
                "content",
                "source",
                "confidence",
                "relevance",
                "state",
                "created_at",
                "updated_at",
            }
            if not required_columns.issubset(columns):
                raise sqlite3.DatabaseError("Restore source has an incompatible schema")

            file_descriptor, rollback_name = tempfile.mkstemp(
                prefix=f".{self.db_path.name}.rollback.",
                suffix=".tmp",
                dir=self.db_path.parent,
            )
            os.close(file_descriptor)
            rollback_path = Path(rollback_name)
            try:
                rollback_conn = sqlite3.connect(str(rollback_path))
                try:
                    conn.backup(rollback_conn)
                finally:
                    rollback_conn.close()

                try:
                    source_conn.backup(conn)
                    self._migrate_unlocked()
                    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
                    if integrity != "ok":
                        raise sqlite3.DatabaseError(
                            f"Restored database integrity check failed: {integrity}"
                        )
                except Exception:
                    rollback_conn = sqlite3.connect(str(rollback_path))
                    try:
                        rollback_conn.backup(conn)
                        self._migrate_unlocked()
                    finally:
                        rollback_conn.close()
                    raise
            finally:
                for path in (
                    rollback_path,
                    Path(f"{rollback_path}-journal"),
                    Path(f"{rollback_path}-wal"),
                    Path(f"{rollback_path}-shm"),
                ):
                    path.unlink(missing_ok=True)
        finally:
            source_conn.close()

    def cleanup_expired(self) -> int:
        """Remove memories whose expires_at is in the past. Returns count removed."""
        return self._locked(self._cleanup_expired_unlocked)

    def _cleanup_expired_unlocked(self) -> int:
        now = _now_iso()
        conn = self._require_conn()
        with conn:
            cur = conn.execute(
                "DELETE FROM memories WHERE expires_at IS NOT NULL AND expires_at < ?",
                (now,),
            )
            return cur.rowcount

    def close(self) -> None:
        """Release any held resources."""
        self._locked(self._close_unlocked)

    def _close_unlocked(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def __enter__(self) -> Self:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


def _fts_fallback_error(error: sqlite3.OperationalError) -> bool:
    message = str(error).lower()
    return (
        "no such table: memories_fts" in message
        or "no such module: fts5" in message
        or message.startswith(("fts5: syntax error", "fts5: unterminated string"))
        or "fts5: phrase queries cannot contain" in message
    )
