"""Unit tests for SQLiteMemoryStore — AINEX NEXUS Memory Core."""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from memory_adapter import MemoryCreateInput, MemoryUpdateInput
from memory_store import SQLiteMemoryStore


def _make_memory(
    category="personal",
    scope="user",
    content="test content",
    source="test",
    confidence=0.9,
    relevance=0.9,
    state="approved",
):
    return MemoryCreateInput(
        category=category,
        scope=scope,
        content=content,
        source=source,
        confidence=confidence,
        relevance=relevance,
        state=state,
    )


def _tmp_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    return path


def _run_test(name, fn):
    path = _tmp_db()
    store = None
    try:
        fn(path)
        print(f"  PASS: {name}")
    except Exception as exc:
        print(f"  FAIL: {name}: {exc}")
        raise
    finally:
        if store is not None:
            store.close()
        try:
            os.unlink(path)
        except PermissionError:
            pass


def test_create_and_get():
    def fn(path):
        store = SQLiteMemoryStore(db_path=path)
        record = store.create(_make_memory())
        assert record.id is not None
        fetched = store.get(record.id)
        assert fetched is not None
        assert fetched.content == "test content"
        assert fetched.category == "personal"
        assert fetched.state == "approved"
        store.close()

    _run_test("create_and_get", fn)


def test_persistence_after_reopen():
    def fn(path):
        store = SQLiteMemoryStore(db_path=path)
        record = store.create(_make_memory(content="persist me"))
        store.close()

        store2 = SQLiteMemoryStore(db_path=path)
        fetched = store2.get(record.id)
        assert fetched is not None
        assert fetched.content == "persist me"
        store2.close()

    _run_test("persistence_after_reopen", fn)


def test_list_and_filters():
    def fn(path):
        store = SQLiteMemoryStore(db_path=path)
        store.create(_make_memory(category="personal", content="alpha"))
        store.create(_make_memory(category="project", content="beta"))
        store.create(
            _make_memory(category="personal", state="candidate", content="gamma")
        )

        all_records = store.list()
        assert len(all_records) == 3

        personal = store.list(category="personal")
        assert len(personal) == 2

        candidates = store.list(state="candidate")
        assert len(candidates) == 1
        assert candidates[0].content == "gamma"

        project = store.list(category="project")
        assert len(project) == 1
        assert project[0].content == "beta"

        store.close()

    _run_test("list_and_filters", fn)


def test_update():
    def fn(path):
        store = SQLiteMemoryStore(db_path=path)
        record = store.create(_make_memory())
        updated = store.update(
            record.id, MemoryUpdateInput(content="updated content", state="deprecated")
        )
        assert updated is not None
        assert updated.content == "updated content"
        assert updated.state == "deprecated"

        assert store.update("nonexistent-id", MemoryUpdateInput(content="x")) is None
        store.close()

    _run_test("update", fn)


def test_delete():
    def fn(path):
        store = SQLiteMemoryStore(db_path=path)
        record = store.create(_make_memory())
        assert store.delete(record.id) is True
        assert store.get(record.id) is None
        assert store.delete(record.id) is False
        store.close()

    _run_test("delete", fn)


def test_search_textual():
    def fn(path):
        store = SQLiteMemoryStore(db_path=path)
        store.create(_make_memory(content="AINEX NEXUS projeto de assistente"))
        store.create(_make_memory(content="outro assunto completamente diferente"))

        results = store.search(query="AINEX")
        assert len(results) == 1
        assert results[0].record.content == "AINEX NEXUS projeto de assistente"

        results = store.search(query="assistente")
        assert len(results) == 1

        results = store.search(query="inexistente")
        assert len(results) == 0

        store.close()

    _run_test("search_textual", fn)


def test_search_by_category():
    def fn(path):
        store = SQLiteMemoryStore(db_path=path)
        store.create(_make_memory(category="personal", content="dado pessoal AINEX"))
        store.create(_make_memory(category="project", content="dado de projeto AINEX"))

        results = store.search(query="AINEX", category="personal")
        assert len(results) == 1
        assert results[0].record.category == "personal"

        store.close()

    _run_test("search_by_category", fn)


def test_search_filters_and_fts_special_characters():
    def fn(path):
        store = SQLiteMemoryStore(db_path=path)
        try:
            store.create(
                _make_memory(
                    category="personal",
                    scope="alice",
                    state="approved",
                    content='alpha OR beta with "quotes" and 50%_!',
                )
            )
            store.create(
                _make_memory(
                    category="project",
                    scope="alice",
                    state="approved",
                    content="alpha OR beta in project scope",
                )
            )
            store.create(
                _make_memory(
                    category="personal",
                    scope="alice",
                    state="candidate",
                    content="alpha OR beta awaiting approval",
                )
            )

            results = store.search(
                query="alpha OR beta",
                category="personal",
                state="approved",
                scope="alice",
            )
            assert len(results) == 1
            assert results[0].record.content.startswith("alpha OR beta")

            for query in (
                'alpha "quotes"',
                "alpha NOT missing",
                "NEAR(alpha beta)",
                "50%_!",
                "(",
                '"',
                "*",
                "!!!",
            ):
                store.search(
                    query=query,
                    category="personal",
                    state="approved",
                    scope="alice",
                )
        finally:
            store.close()

    _run_test("search_filters_and_fts_special_characters", fn)


def test_search_fallback_only_for_missing_fts_table():
    def fn(path):
        store = SQLiteMemoryStore(db_path=path)
        try:
            store.create(
                _make_memory(
                    category="personal",
                    scope="alice",
                    content="literal 100% match",
                )
            )
            with store._lock:
                conn = store._require_conn()
                conn.execute("DROP TABLE memories_fts")
                conn.commit()

            results = store.search(
                query="100%",
                category="personal",
                state="approved",
                scope="alice",
            )
            assert len(results) == 1
            assert results[0].score is None

            with store._lock:
                conn = store._require_conn()
                conn.execute("DROP TABLE memories")
                conn.commit()
            try:
                store.search(query="structural failure")
                raise AssertionError("structural SQLite errors must not be hidden")
            except sqlite3.OperationalError:
                pass
        finally:
            store.close()

    _run_test("search_fallback_only_for_missing_fts_table", fn)


def test_concurrent_operations_share_the_connection_safely():
    def fn(path):
        store = SQLiteMemoryStore(db_path=path)
        try:
            with ThreadPoolExecutor(max_workers=8) as executor:
                records = list(
                    executor.map(
                        lambda index: store.create(
                            _make_memory(content=f"parallel memory {index}")
                        ),
                        range(48),
                    )
                )

            assert len({record.id for record in records}) == 48
            assert len(store.list(limit=50)) == 48
            assert all(store.get(record.id) is not None for record in records)
        finally:
            store.close()

    _run_test("concurrent_operations_share_the_connection_safely", fn)


def test_backup_and_restore():
    def fn(path):
        store = SQLiteMemoryStore(db_path=path)
        record = store.create(_make_memory(content="para backup"))
        backup_path = _tmp_db()
        try:
            store.backup(backup_path)
            store.create(_make_memory(content="não deve permanecer após restore"))
            store.restore(backup_path)
            fetched = store.get(record.id)
            assert fetched is not None
            assert fetched.content == "para backup"
            assert len(store.list()) == 1
            assert store._require_conn().execute(
                "PRAGMA integrity_check"
            ).fetchone()[0] == "ok"
        finally:
            store.close()
            for suffix in ("", "-wal", "-shm"):
                try:
                    os.unlink(backup_path + suffix)
                except FileNotFoundError:
                    pass

    _run_test("backup_and_restore", fn)


def test_failed_restore_preserves_the_open_database():
    def fn(path):
        store = SQLiteMemoryStore(db_path=path)
        invalid_backup = _tmp_db()
        try:
            record = store.create(_make_memory(content="estado anterior preservado"))
            Path(invalid_backup).write_bytes(b"not a SQLite database")
            try:
                store.restore(invalid_backup)
                raise AssertionError("invalid backup should not be restored")
            except sqlite3.DatabaseError:
                pass

            fetched = store.get(record.id)
            assert fetched is not None
            assert fetched.content == "estado anterior preservado"
            assert store._require_conn().execute(
                "PRAGMA integrity_check"
            ).fetchone()[0] == "ok"
        finally:
            store.close()
            for suffix in ("", "-wal", "-shm"):
                try:
                    os.unlink(invalid_backup + suffix)
                except FileNotFoundError:
                    pass

    _run_test("failed_restore_preserves_the_open_database", fn)


def test_restore_migration_failure_rolls_back_the_previous_database():
    def fn(path):
        store = SQLiteMemoryStore(db_path=path)
        incompatible_backup = _tmp_db()
        try:
            record = store.create(_make_memory(content="sobrevive à reversão"))
            invalid = sqlite3.connect(incompatible_backup)
            try:
                invalid.executescript(
                    """
                    CREATE TABLE memories (
                        id TEXT, category TEXT, scope TEXT, content TEXT,
                        source TEXT, confidence REAL, relevance REAL, state TEXT,
                        created_at TEXT, updated_at TEXT
                    );
                    CREATE TABLE schema_migrations (unexpected_column INTEGER);
                    """
                )
                invalid.commit()
                assert invalid.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            finally:
                invalid.close()

            try:
                store.restore(incompatible_backup)
                raise AssertionError("incompatible migration metadata must fail")
            except sqlite3.OperationalError:
                pass

            fetched = store.get(record.id)
            assert fetched is not None
            assert fetched.content == "sobrevive à reversão"
            assert store._require_conn().execute(
                "PRAGMA integrity_check"
            ).fetchone()[0] == "ok"
        finally:
            store.close()
            for suffix in ("", "-wal", "-shm"):
                try:
                    os.unlink(incompatible_backup + suffix)
                except FileNotFoundError:
                    pass

    _run_test("restore_migration_failure_rolls_back_the_previous_database", fn)


def test_backup_failure_keeps_the_live_connection_open():
    def fn(path):
        store = SQLiteMemoryStore(db_path=path)
        destination_directory = Path(_tmp_db())
        destination_directory.unlink()
        destination_directory.mkdir()
        try:
            record = store.create(_make_memory(content="backup falho sem dano"))
            try:
                store.backup(str(destination_directory))
                raise AssertionError("directory destination must fail")
            except (OSError, sqlite3.Error):
                pass

            fetched = store.get(record.id)
            assert fetched is not None
            assert fetched.content == "backup falho sem dano"
        finally:
            store.close()
            destination_directory.rmdir()

    _run_test("backup_failure_keeps_the_live_connection_open", fn)


def test_validation_rejects_invalid_state():
    def fn(path):
        store = SQLiteMemoryStore(db_path=path)
        try:
            store.create(
                _make_memory(state="invalid_state")  # type: ignore[arg-type]
            )
            raise AssertionError("should have raised")
        except ValueError:
            pass
        store.close()

    _run_test("validation_rejects_invalid_state", fn)


if __name__ == "__main__":
    print("Running memory_store tests...")
    test_create_and_get()
    test_persistence_after_reopen()
    test_list_and_filters()
    test_update()
    test_delete()
    test_search_textual()
    test_search_by_category()
    test_search_filters_and_fts_special_characters()
    test_search_fallback_only_for_missing_fts_table()
    test_concurrent_operations_share_the_connection_safely()
    test_backup_and_restore()
    test_failed_restore_preserves_the_open_database()
    test_restore_migration_failure_rolls_back_the_previous_database()
    test_backup_failure_keeps_the_live_connection_open()
    test_validation_rejects_invalid_state()
    print("All memory_store tests passed.")