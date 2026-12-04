"""Unit tests for SQLiteMemoryStore — AINEX NEXUS Memory Core."""

from __future__ import annotations

import os
import sys
import tempfile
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


def test_backup_and_restore():
    def fn(path):
        store = SQLiteMemoryStore(db_path=path)
        record = store.create(_make_memory(content="para backup"))
        backup_path = _tmp_db()
        store.backup(backup_path)
        store.close()

        store2 = SQLiteMemoryStore(db_path=path)
        store2.restore(backup_path)
        fetched = store2.get(record.id)
        assert fetched is not None
        assert fetched.content == "para backup"
        store2.close()
        os.unlink(backup_path)

    _run_test("backup_and_restore", fn)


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
    test_backup_and_restore()
    test_validation_rejects_invalid_state()
    print("All memory_store tests passed.")