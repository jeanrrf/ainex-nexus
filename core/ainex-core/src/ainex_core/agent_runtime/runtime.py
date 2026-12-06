"""Orchestrates registry -> policy -> approval -> handler -> audit."""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict

from ..approvals.engine import ApprovalEngine, ApprovalError
from ..audit.engine import AuditEngine
from ..capabilities.registry import CapabilityRegistry
from ..governance.models import ExecutionContext, RiskLevel
from ..permissions.engine import PermissionDeniedError, PermissionEngine


class ExecutionBlockedError(PermissionError):
    def __init__(self, message: str, *, execution_id: str, approval_id: str | None = None) -> None:
        super().__init__(message)
        self.execution_id = execution_id
        self.approval_id = approval_id


class ExecutionResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    execution_id: str
    status: str
    value: Any = None
    approval_id: str | None = None


class AgentRuntime:
    def __init__(self, registry: CapabilityRegistry, permissions: PermissionEngine, approvals: ApprovalEngine, audit: AuditEngine) -> None:
        self.registry = registry
        self.permissions = permissions
        self.approvals = approvals
        self.audit = audit

    async def execute(self, *, capability_id: str, resource: str, operation: str, parameters: dict[str, Any], context: ExecutionContext, approval_id: str | None = None, execution_id: str | None = None) -> ExecutionResult:
        execution_id = execution_id or str(uuid.uuid4())
        if approval_id:
            approved_request = self.approvals.get(approval_id)
            if approved_request.requester != context.requester:
                raise ExecutionBlockedError("Approval belongs to another requester", execution_id=execution_id, approval_id=approval_id)
            execution_id = approved_request.execution_id
        try:
            definition = self.registry.get(capability_id)
            if not definition.enabled:
                raise ExecutionBlockedError("Capability is disabled", execution_id=execution_id)
            self.registry.validate_parameters(capability_id, parameters)
            self.permissions.authorize(subject=context.requester, capability_id=capability_id, resource=resource, operation=operation, scope=context.scope, required_level=definition.risk)
            effective_approval = approval_id
            if definition.requires_approval or definition.risk in (RiskLevel.SENSITIVE, RiskLevel.DESTRUCTIVE):
                if not approval_id:
                    request = self.approvals.request(execution_id=execution_id, requester=context.requester, capability_id=capability_id, resource=resource, operation=operation, scope=context.scope, parameters=parameters)
                    self.audit.record(execution_id=execution_id, capability_id=capability_id, requester=context.requester, resource=resource, operation=operation, policy_decision="approval_required", approval_id=request.id)
                    raise ExecutionBlockedError("Explicit approval required", execution_id=execution_id, approval_id=request.id)
                self.approvals.consume(approval_id, execution_id=execution_id, parameters=parameters)
            handler = self.registry.handler(capability_id)
            value = await asyncio.wait_for(asyncio.to_thread(handler, parameters), timeout=definition.timeout_seconds)
            self.audit.record(execution_id=execution_id, capability_id=capability_id, requester=context.requester, resource=resource, operation=operation, policy_decision="allowed", approval_id=effective_approval, result="success")
            return ExecutionResult(execution_id=execution_id, status="completed", value=value, approval_id=effective_approval)
        except ExecutionBlockedError:
            raise
        except (PermissionDeniedError, ApprovalError, ValueError, LookupError) as exc:
            self.audit.record(execution_id=execution_id, capability_id=capability_id, requester=context.requester, resource=resource, operation=operation, policy_decision="denied", approval_id=approval_id, result="blocked", error=type(exc).__name__)
            raise ExecutionBlockedError(str(exc), execution_id=execution_id, approval_id=approval_id) from exc
        except Exception as exc:
            self.audit.record(execution_id=execution_id, capability_id=capability_id, requester=context.requester, resource=resource, operation=operation, policy_decision="allowed", approval_id=approval_id, result="error", error=type(exc).__name__)
            raise
