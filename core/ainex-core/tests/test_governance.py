from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from ainex_core.agent_runtime import AgentRuntime, ExecutionBlockedError
from ainex_core.approvals import ApprovalEngine, ApprovalError
from ainex_core.audit import AuditEngine
from ainex_core.capabilities import CapabilityRegistry
from ainex_core.governance import (
    CapabilityDefinition,
    ExecutionContext,
    GovernanceStore,
    RiskLevel,
)
from ainex_core.permissions import PermissionEngine


def build_runtime(tmp_path):
    store = GovernanceStore(tmp_path / "governance.db")
    registry = CapabilityRegistry()
    registry.register(
        CapabilityDefinition(
            id="test.read",
            name="Test read",
            description="Safe test operation",
            category="test",
            input_schema={
                "type": "object",
                "required": ["value"],
                "properties": {"value": {"type": "string"}},
                "additionalProperties": False,
            },
            resources=("fixture",),
            operations=("read",),
            risk=RiskLevel.READ,
        ),
        lambda params: params["value"].upper(),
    )
    registry.register(
        CapabilityDefinition(
            id="test.delete",
            name="Test delete",
            description="Approval test operation",
            category="test",
            input_schema={
                "type": "object",
                "required": ["value"],
                "properties": {"value": {"type": "string"}},
                "additionalProperties": False,
            },
            resources=("fixture",),
            operations=("delete",),
            risk=RiskLevel.DESTRUCTIVE,
        ),
        lambda params: {"deleted": params["value"]},
    )
    registry.register(
        CapabilityDefinition(
            id="test.failure",
            name="Test failure",
            description="Failure audit test",
            category="test",
            input_schema={"type": "object"},
            resources=("fixture",),
            operations=("run",),
            risk=RiskLevel.READ,
        ),
        lambda params: (_ for _ in ()).throw(RuntimeError("handler failed")),
    )
    permissions = PermissionEngine(store)
    approvals = ApprovalEngine(store)
    audit = AuditEngine(store)
    return (
        store,
        registry,
        permissions,
        approvals,
        audit,
        AgentRuntime(registry, permissions, approvals, audit),
    )


def test_permission_grant_revoke_and_scope(tmp_path):
    store, _, permissions, _, _, _ = build_runtime(tmp_path)
    grant = permissions.grant(
        subject="owner",
        capability_id="test.read",
        resource="fixture",
        operation="read",
        scope="project-a",
        level=RiskLevel.READ,
    )
    assert (
        permissions.authorize(
            subject="owner",
            capability_id="test.read",
            resource="fixture",
            operation="read",
            scope="project-a",
            required_level=RiskLevel.READ,
        ).id
        == grant.id
    )
    with pytest.raises(PermissionError):
        permissions.authorize(
            subject="owner",
            capability_id="test.read",
            resource="fixture",
            operation="read",
            scope="project-b",
            required_level=RiskLevel.READ,
        )
    assert permissions.revoke(grant.id)
    with pytest.raises(PermissionError):
        permissions.authorize(
            subject="owner",
            capability_id="test.read",
            resource="fixture",
            operation="read",
            scope="project-a",
            required_level=RiskLevel.READ,
        )
    store.close()


def test_runtime_executes_only_authorized_capability(tmp_path):
    store, _, permissions, _, audit, runtime = build_runtime(tmp_path)
    permissions.grant(
        subject="owner",
        capability_id="test.read",
        resource="fixture",
        operation="read",
        scope="global",
        level=RiskLevel.READ,
    )
    result = asyncio.run(
        runtime.execute(
            capability_id="test.read",
            resource="fixture",
            operation="read",
            parameters={"value": "ok"},
            context=ExecutionContext(requester="owner"),
        )
    )
    assert result.status == "completed"
    assert result.value == "OK"
    assert audit.for_execution(result.execution_id)[-1].result == "success"
    with pytest.raises(ExecutionBlockedError):
        asyncio.run(
            runtime.execute(
                capability_id="test.read",
                resource="fixture",
                operation="read",
                parameters={"value": "bad", "extra": 1},
                context=ExecutionContext(requester="owner"),
            )
        )
    store.close()


def test_approval_is_exact_expiring_and_one_time(tmp_path):
    store, _, permissions, approvals, _, runtime = build_runtime(tmp_path)
    permissions.grant(
        subject="owner",
        capability_id="test.delete",
        resource="fixture",
        operation="delete",
        scope="global",
        level=RiskLevel.DESTRUCTIVE,
    )
    context = ExecutionContext(requester="owner")
    with pytest.raises(ExecutionBlockedError) as blocked:
        asyncio.run(
            runtime.execute(
                capability_id="test.delete",
                resource="fixture",
                operation="delete",
                parameters={"value": "x"},
                context=context,
            )
        )
    request = approvals.get(blocked.value.approval_id)
    approvals.decide(request.id, approved=True, decided_by="owner")
    result = asyncio.run(
        runtime.execute(
            capability_id="test.delete",
            resource="fixture",
            operation="delete",
            parameters={"value": "x"},
            context=context,
            approval_id=request.id,
            execution_id=request.execution_id,
        )
    )
    assert result.status == "completed"
    with pytest.raises(ExecutionBlockedError):
        asyncio.run(
            runtime.execute(
                capability_id="test.delete",
                resource="fixture",
                operation="delete",
                parameters={"value": "x"},
                context=context,
                approval_id=request.id,
                execution_id=request.execution_id,
            )
        )

    expired = approvals.request(
        execution_id="e-expired",
        requester="owner",
        capability_id="test.delete",
        resource="fixture",
        operation="delete",
        scope="global",
        parameters={"value": "y"},
        ttl_seconds=1,
    )
    store.execute(
        "UPDATE approval_requests SET expires_at = ? WHERE id = ?",
        ((datetime.now(UTC) - timedelta(seconds=1)).isoformat(), expired.id),
    )
    with pytest.raises(ApprovalError):
        approvals.decide(expired.id, approved=True, decided_by="owner")
    store.close()


def test_handler_failure_is_audited(tmp_path):
    store, _, permissions, _, audit, runtime = build_runtime(tmp_path)
    permissions.grant(
        subject="owner",
        capability_id="test.failure",
        resource="fixture",
        operation="run",
        scope="global",
        level=RiskLevel.READ,
    )
    with pytest.raises(RuntimeError):
        import asyncio

        asyncio.run(
            runtime.execute(
                capability_id="test.failure",
                resource="fixture",
                operation="run",
                parameters={},
                context=ExecutionContext(requester="owner"),
            )
        )
    events = audit.for_execution(
        audit.store.execute(
            "SELECT execution_id FROM audit_events ORDER BY timestamp DESC LIMIT 1"
        ).fetchone()[0]
    )
    assert events[-1].result == "error"
    assert events[-1].error == "RuntimeError"
    store.close()
