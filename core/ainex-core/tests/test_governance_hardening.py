from __future__ import annotations

import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from ainex_core.agent_runtime import (
    AgentRuntime,
    ExecutionBlockedError,
    ExecutionTimeoutError,
)
from ainex_core.approvals import ApprovalEngine, ApprovalError
from ainex_core.audit import AuditEngine
from ainex_core.capabilities import CapabilityRegistry, InvalidParametersError
from ainex_core.capabilities.builtins import register_safe_capabilities
from ainex_core.governance import (
    CapabilityDefinition,
    ExecutionContext,
    GovernanceStore,
    RiskLevel,
)
from ainex_core.memory_store import MemoryCreateInput, SQLiteMemoryStore
from ainex_core.permissions import PermissionEngine


def test_approval_exact_binding_and_redaction(tmp_path):
    store = GovernanceStore(tmp_path / "governance.db")
    approvals = ApprovalEngine(store)
    request = approvals.request(
        execution_id="exec-1",
        requester="owner",
        capability_id="cap.read",
        resource="db",
        operation="read",
        scope="global",
        parameters={"query": "x", "api_key": "secret"},
    )
    assert request.parameters["api_key"] == "[REDACTED]"
    approvals.decide(request.id, approved=True, decided_by="owner")
    common = {
        "execution_id": "exec-1",
        "requester": "owner",
        "capability_id": "cap.read",
        "resource": "db",
        "operation": "read",
        "scope": "global",
        "parameters": {"query": "x", "api_key": "secret"},
    }
    assert approvals.consume(request.id, **common).status == "consumed"
    with pytest.raises(ApprovalError):
        approvals.consume(request.id, **common)

    changed = approvals.request(
        execution_id="exec-2",
        requester="owner",
        capability_id="cap.read",
        resource="db",
        operation="read",
        scope="global",
        parameters={"query": "x"},
    )
    approvals.decide(changed.id, approved=True, decided_by="owner")
    altered = {
        **common,
        "execution_id": "exec-2",
        "parameters": {"query": "changed", "api_key": "secret"},
    }
    with pytest.raises(ApprovalError):
        approvals.consume(changed.id, **altered)
    store.close()


@pytest.mark.parametrize(
    "field,value",
    [
        ("execution_id", "other"),
        ("requester", "other"),
        ("capability_id", "cap.write"),
        ("resource", "other-db"),
        ("operation", "write"),
        ("scope", "other-scope"),
    ],
)
def test_approval_rejects_context_mismatch(tmp_path, field, value):
    store = GovernanceStore(tmp_path / f"{field}.db")
    approvals = ApprovalEngine(store)
    request = approvals.request(
        execution_id="exec-1",
        requester="owner",
        capability_id="cap.read",
        resource="db",
        operation="read",
        scope="global",
        parameters={"x": 1},
    )
    approvals.decide(request.id, approved=True, decided_by="owner")
    operation = {
        "execution_id": "exec-1",
        "requester": "owner",
        "capability_id": "cap.read",
        "resource": "db",
        "operation": "read",
        "scope": "global",
        "parameters": {"x": 1},
    }
    operation[field] = value
    with pytest.raises(ApprovalError):
        approvals.consume(request.id, **operation)
    store.close()


def test_approval_consumption_is_atomic(tmp_path):
    store = GovernanceStore(tmp_path / "governance.db")
    approvals = ApprovalEngine(store)
    request = approvals.request(
        execution_id="exec-1",
        requester="owner",
        capability_id="cap.read",
        resource="db",
        operation="read",
        scope="global",
        parameters={"x": 1},
    )
    approvals.decide(request.id, approved=True, decided_by="owner")
    operation = {
        "execution_id": "exec-1",
        "requester": "owner",
        "capability_id": "cap.read",
        "resource": "db",
        "operation": "read",
        "scope": "global",
        "parameters": {"x": 1},
    }
    barrier = threading.Barrier(2)

    def consume():
        barrier.wait()
        try:
            approvals.consume(request.id, **operation)
            return "ok"
        except ApprovalError:
            return "rejected"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: consume(), range(2)))
    assert sorted(results) == ["ok", "rejected"]
    store.close()


def test_approval_decision_is_atomic(tmp_path):
    store = GovernanceStore(tmp_path / "decision.db")
    approvals = ApprovalEngine(store)
    request = approvals.request(
        execution_id="exec-1",
        requester="owner",
        capability_id="cap.read",
        resource="db",
        operation="read",
        scope="global",
        parameters={"x": 1},
    )
    barrier = threading.Barrier(2)

    def decide(value: bool):
        barrier.wait()
        try:
            return (
                "decided",
                approvals.decide(request.id, approved=value, decided_by="owner").status,
            )
        except ApprovalError:
            return ("error", "already-decided")

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(decide, (True, False)))
    assert sorted(item[0] for item in results) == ["decided", "error"]
    store.close()


def test_registry_enforces_resource_operation_nested_schema_and_output(tmp_path):
    registry = CapabilityRegistry()
    registry.register(
        CapabilityDefinition(
            id="test.contract",
            name="Contract",
            description="Contract",
            category="test",
            resources=("db",),
            operations=("read",),
            input_schema={
                "type": "object",
                "required": ["items"],
                "additionalProperties": False,
                "properties": {
                    "items": {
                        "type": "array",
                        "minItems": 1,
                        "items": {
                            "type": "object",
                            "required": ["kind"],
                            "properties": {
                                "kind": {"type": "string", "enum": ["a", "b"]}
                            },
                        },
                    }
                },
            },
            output_schema={
                "type": "object",
                "required": ["ok"],
                "properties": {"ok": {"type": "boolean"}},
                "additionalProperties": False,
            },
        ),
        lambda params: {"ok": True},
    )
    registry.validate_request(
        "test.contract",
        resource="db",
        operation="read",
        parameters={"items": [{"kind": "a"}]},
    )
    with pytest.raises(InvalidParametersError):
        registry.validate_request(
            "test.contract",
            resource="filesystem",
            operation="read",
            parameters={"items": [{"kind": "a"}]},
        )
    with pytest.raises(InvalidParametersError):
        registry.validate_request(
            "test.contract",
            resource="db",
            operation="write",
            parameters={"items": [{"kind": "a"}]},
        )
    with pytest.raises(InvalidParametersError):
        registry.validate_request(
            "test.contract",
            resource="db",
            operation="read",
            parameters={"items": [{"kind": "z"}]},
        )
    with pytest.raises(InvalidParametersError):
        registry.validate_output("test.contract", {"ok": "yes"})


def test_runtime_rejects_invalid_output_before_reporting_success(tmp_path):
    store = GovernanceStore(tmp_path / "output.db")
    registry = CapabilityRegistry()
    registry.register(
        CapabilityDefinition(
            id="test.output",
            name="Output",
            description="Output",
            category="test",
            resources=("fixture",),
            operations=("run",),
            output_schema={
                "type": "object",
                "required": ["ok"],
                "properties": {"ok": {"type": "boolean"}},
            },
        ),
        lambda params: {"ok": "invalid"},
    )
    permissions = PermissionEngine(store)
    permissions.grant(
        subject="owner",
        capability_id="test.output",
        resource="fixture",
        operation="run",
        scope="global",
        level=RiskLevel.READ,
    )
    audit = AuditEngine(store)
    runtime = AgentRuntime(registry, permissions, ApprovalEngine(store), audit)
    with pytest.raises(ExecutionBlockedError):
        asyncio.run(
            runtime.execute(
                capability_id="test.output",
                resource="fixture",
                operation="run",
                parameters={},
                context=ExecutionContext(requester="owner"),
            )
        )
    execution_id = audit.store.execute(
        "SELECT execution_id FROM audit_events ORDER BY timestamp DESC LIMIT 1"
    ).fetchone()[0]
    assert audit.for_execution(execution_id)[-1].result == "blocked"
    store.close()


def test_timeout_reports_pending_and_cooperative_handler_stops(tmp_path):
    store = GovernanceStore(tmp_path / "governance.db")
    registry = CapabilityRegistry()
    stopped = threading.Event()

    def slow(_params, token):
        while not token.cancelled:
            time.sleep(0.005)
        stopped.set()
        return {"ok": "invalid"}

    registry.register(
        CapabilityDefinition(
            id="test.slow",
            name="Slow",
            description="Slow",
            category="test",
            resources=("fixture",),
            operations=("run",),
            timeout_seconds=0.03,
            output_schema={"type": "object", "properties": {"ok": {"type": "boolean"}}},
        ),
        slow,
    )
    permissions = PermissionEngine(store)
    permissions.grant(
        subject="owner",
        capability_id="test.slow",
        resource="fixture",
        operation="run",
        scope="global",
        level=RiskLevel.READ,
    )
    audit = AuditEngine(store)
    late_recorded = threading.Event()
    original_record = audit.record

    def record(**event):
        original_record(**event)
        if event.get("result") == "late_error":
            late_recorded.set()

    audit.record = record
    runtime = AgentRuntime(registry, permissions, ApprovalEngine(store), audit)
    with pytest.raises(ExecutionTimeoutError) as timeout:
        asyncio.run(
            runtime.execute(
                capability_id="test.slow",
                resource="fixture",
                operation="run",
                parameters={},
                context=ExecutionContext(requester="owner"),
            )
        )
    assert timeout.value.status == "timeout_requested"
    assert timeout.value.cancellation_requested
    assert not timeout.value.cancellation_confirmed
    assert not timeout.value.forced_termination
    assert not timeout.value.outcome_known
    assert stopped.wait(1)
    assert late_recorded.wait(1)
    execution_id = audit.store.execute(
        "SELECT execution_id FROM audit_events LIMIT 1"
    ).fetchone()[0]
    results = [event.result for event in audit.for_execution(execution_id)]
    assert "running" in results
    assert "timeout_pending" in results
    assert "late_error" in results
    store.close()


def test_memory_search_uses_real_memory_store(monkeypatch, tmp_path):
    from ainex_core.capabilities import builtins

    memory = SQLiteMemoryStore(tmp_path / "memory.db")
    memory.create(
        MemoryCreateInput(
            category="project", content="AINEX governance hardening", state="approved"
        )
    )
    monkeypatch.setattr(builtins, "_get_store", lambda: memory)
    registry = CapabilityRegistry()
    register_safe_capabilities(registry)
    result = registry.handler("memory.search")({"query": "governance"})
    registry.validate_output("memory.search", result)
    assert result["results"]
    assert "delegated" not in result
    memory.close()

    reopened = SQLiteMemoryStore(tmp_path / "memory.db")
    assert reopened.search(query="not-present") == []
    assert reopened.search(query="governance")[0].record.content == (
        "AINEX governance hardening"
    )
    reopened.close()
