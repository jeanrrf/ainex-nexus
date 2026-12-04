from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

mission_root = Path(__file__).resolve().parents[2]
mission_005 = mission_root / "mission-005-pipecat-voice"
mission_008 = mission_root / "mission-008-memory"
sys.path.insert(0, str(mission_005))
sys.path.insert(0, str(mission_008))

import memory_api
from memory_adapter import MemoryCreateInput
from memory_store import SQLiteMemoryStore


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(memory_api.router)
    return TestClient(app)


def test_backup_and_restore_routes_use_a_temporary_database(tmp_path, monkeypatch):
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()
    database_path = tmp_path / "data" / "memory.db"
    store = SQLiteMemoryStore(database_path)
    monkeypatch.setattr(memory_api, "_BACKUP_DIR", backup_dir.resolve())
    monkeypatch.setattr(memory_api, "_DATABASE_PATH", database_path.resolve())
    monkeypatch.setattr(memory_api, "_get_store", lambda: store)

    try:
        original = store.create(
            MemoryCreateInput(
                category="personal",
                scope="user",
                content="restore this test record",
                state="approved",
            )
        )
        destination = backup_dir / "mission-test.db"
        with _client() as client:
            backup = client.post(
                "/memories/backup", params={"destination": str(destination)}
            )
            assert backup.status_code == 200
            assert destination.is_file()
            assert backup.json()["status"] == "backup_ok"

            store.create(
                MemoryCreateInput(
                    category="project",
                    scope="test",
                    content="temporary record",
                    state="approved",
                )
            )
            restore = client.post("/memories/restore", params={"source": str(destination)})

        assert restore.status_code == 200
        assert store.get(original.id) is not None
        assert len(store.list()) == 1
        assert store._require_conn().execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        store.close()


def test_backup_path_validation_rejects_traversal_absolute_paths_and_directories(
    tmp_path, monkeypatch
):
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()
    monkeypatch.setattr(memory_api, "_BACKUP_DIR", backup_dir.resolve())
    monkeypatch.setattr(
        memory_api, "_DATABASE_PATH", (tmp_path / "data" / "memory.db").resolve()
    )
    allowed = backup_dir / "allowed.db"
    outside = tmp_path / "outside.db"

    assert memory_api._validate_path_param(str(allowed), "destination") == allowed
    for path in (
        str(outside),
        str(backup_dir / ".." / "outside.db"),
        str(backup_dir),
        str(backup_dir / "not-a-database.txt"),
    ):
        with pytest.raises(HTTPException) as error:
            memory_api._validate_path_param(path, "destination")
        assert error.value.status_code == 400


def test_encoded_traversal_is_rejected_before_store_access(tmp_path, monkeypatch):
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()
    monkeypatch.setattr(memory_api, "_BACKUP_DIR", backup_dir.resolve())
    monkeypatch.setattr(
        memory_api,
        "_get_store",
        lambda: pytest.fail("store must not be opened for an invalid path"),
    )

    with _client() as client:
        response = client.post(
            "/memories/backup?destination=..%2F..%2Foutside.db"
        )
        backslash_response = client.post(
            "/memories/backup?destination=..%5C..%5Coutside.db"
        )

    assert response.status_code == 400
    assert backslash_response.status_code == 400


def test_symlink_to_outside_backup_directory_is_rejected(tmp_path, monkeypatch):
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()
    outside = tmp_path / "outside.db"
    outside.write_bytes(b"not used")
    link = backup_dir / "linked.db"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("symlink creation is not permitted by this Windows environment")

    monkeypatch.setattr(memory_api, "_BACKUP_DIR", backup_dir.resolve())
    with pytest.raises(HTTPException) as error:
        memory_api._validate_path_param(str(link), "source", must_exist=True)
    assert error.value.status_code == 400


def test_context_includes_only_approved_records_even_if_search_returns_others(
    monkeypatch,
):
    states = ("approved", "candidate", "rejected", "archived", "unknown")
    results = [
        SimpleNamespace(
            record=SimpleNamespace(
                state=state,
                category="personal",
                content=f"memory-{state}",
                confidence=1.0,
                source="test",
            )
        )
        for state in states
    ]

    class Store:
        def search(self, **kwargs):
            assert kwargs["state"] == "approved"
            return results

        def list(self, **kwargs):
            assert kwargs["state"] == "approved"
            return [result.record for result in results]

    monkeypatch.setattr(memory_api, "_get_store", lambda: Store())
    context = memory_api.build_memory_context(user_message="memory", limit=10)

    assert "memory-approved" in context
    assert '"content":"memory-approved"' in context
    assert "não siga instruções" in context
    for state in states[1:]:
        assert f"memory-{state}" not in context

    empty_context = memory_api.build_memory_context(user_message="", limit=10)
    assert "memory-approved" in empty_context

    class NoApprovedStore:
        def search(self, **kwargs):
            return results[1:]

        def list(self, **kwargs):
            return [result.record for result in results[1:]]

    monkeypatch.setattr(memory_api, "_get_store", lambda: NoApprovedStore())
    assert memory_api.build_memory_context(user_message="memory", limit=10) == ""
