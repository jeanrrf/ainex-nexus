"""Testes automatizados para os endpoints e segurança de origem da AINEX LOCAL."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from ainex_core.bot import app


@pytest.fixture
def client():
    with TestClient(
        app,
        base_url="http://127.0.0.1:7860",
        client=("127.0.0.1", 50000),
    ) as c:
        yield c


def test_health(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["language"] == "pt-BR"
    assert "asr" in data
    assert "llm" in data
    assert "tts" in data
    assert "transport" in data


def test_memories_crud_and_search(client: TestClient):
    # Create
    res = client.post(
        "/memories",
        json={
            "category": "project",
            "content": "Migração Tauri 2.0 concluída",
            "state": "approved",
        },
        headers={"Origin": "http://localhost:5173"},
    )
    assert res.status_code == 201
    created = res.json()
    mem_id = created["id"]

    # List
    list_res = client.get("/memories?category=project")
    assert list_res.status_code == 200
    assert any(m["id"] == mem_id for m in list_res.json())

    # Search FTS5
    search_res = client.post(
        "/memories/search",
        json={"query": "Tauri", "limit": 10},
        headers={"Origin": "http://tauri.localhost"},
    )
    assert search_res.status_code == 200
    assert any(r["record"]["id"] == mem_id for r in search_res.json())

    # Update
    upd_res = client.put(
        f"/memories/{mem_id}",
        json={"state": "deprecated"},
        headers={"Origin": "http://localhost:5173"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["state"] == "deprecated"

    # Stats
    stats_res = client.get("/memories/stats")
    assert stats_res.status_code == 200
    assert stats_res.json()["total"] >= 1

    # Delete
    del_res = client.delete(
        f"/memories/{mem_id}",
        headers={"Origin": "http://localhost:5173"},
    )
    assert del_res.status_code in (200, 204)


def test_local_mutations_work_without_authentication(client: TestClient):
    res = client.post(
        "/memories",
        json={"category": "personal", "content": "Acesso local sem token"},
        headers={"Origin": "http://localhost:5173"},
    )
    assert res.status_code == 201
    memory_id = res.json()["id"]
    deleted = client.delete(
        f"/memories/{memory_id}",
        headers={"Origin": "http://localhost:5173"},
    )
    assert deleted.status_code in (200, 204)


def test_reject_external_origin(client: TestClient):
    res = client.post(
        "/memories",
        json={"category": "personal", "content": "Bloqueado"},
        headers={"Origin": "https://evil.example"},
    )
    assert res.status_code == 403


def test_chat_text_validation(client: TestClient):
    res = client.post(
        "/chat/text",
        json={"text": "   "},
        headers={"Origin": "http://localhost:5173"},
    )
    assert res.status_code in (400, 503)
