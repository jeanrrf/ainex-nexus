"""Orchestrates registry -> policy -> approval -> handler -> audit."""

from __future__ import annotations

import asyncio
import inspect
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any

from pydantic import BaseModel, ConfigDict

from ..approvals.engine import ApprovalEngine, ApprovalError
from ..audit.engine import AuditEngine
from ..capabilities.registry import CapabilityRegistry
from ..governance.models import ExecutionContext, RiskLevel
from ..permissions.engine import PermissionDeniedError, PermissionEngine

_EXECUTION_POOL = ThreadPoolExecutor(
    max_workers=4, thread_name_prefix="ainex-capability"
)


class ExecutionBlockedError(PermissionError):
    def __init__(
        self, message: str, *, execution_id: str, approval_id: str | None = None
    ) -> None:
        super().__init__(message)
        self.execution_id = execution_id
        self.approval_id = approval_id


class ExecutionTimeoutError(TimeoutError):
    def __init__(
        self, message: str, *, execution_id: str, cancellation_requested: bool = True
    ) -> None:
        super().__init__(message)
        self.execution_id = execution_id
        self.cancellation_requested = cancellation_requested
        self.cancellation_confirmed = False
        self.forced_termination = False
        self.outcome_known = False
        self.status = "timeout_requested"


class CancellationToken:
    """Cooperative cancellation signal for handlers that opt into it."""

    def __init__(self) -> None:
        self._event = asyncio.Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    async def wait(self) -> None:
        await self._event.wait()


class ExecutionResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    execution_id: str
    status: str
    value: Any = None
    approval_id: str | None = None


class AgentRuntime:
    def __init__(
        self,
        registry: CapabilityRegistry,
        permissions: PermissionEngine,
        approvals: ApprovalEngine,
        audit: AuditEngine,
    ) -> None:
        self.registry = registry
        self.permissions = permissions
        self.approvals = approvals
        self.audit = audit

    async def execute(
        self,
        *,
        capability_id: str,
        resource: str,
        operation: str,
        parameters: dict[str, Any],
        context: ExecutionContext,
        approval_id: str | None = None,
        execution_id: str | None = None,
    ) -> ExecutionResult:
        attempt_id = execution_id or str(uuid.uuid4())
        handler_started = False
        try:
            definition = self.registry.validate_request(
                capability_id,
                resource=resource,
                operation=operation,
                parameters=parameters,
            )
            self.permissions.authorize(
                subject=context.requester,
                capability_id=capability_id,
                resource=resource,
                operation=operation,
                scope=context.scope,
                required_level=definition.risk,
            )
            effective_approval = approval_id
            requires_approval = definition.requires_approval or definition.risk in (
                RiskLevel.SENSITIVE,
                RiskLevel.DESTRUCTIVE,
            )
            if approval_id and not requires_approval:
                raise ApprovalError("Approval is not valid for this capability")
            if requires_approval:
                if not approval_id:
                    request = self.approvals.request(
                        execution_id=attempt_id,
                        requester=context.requester,
                        capability_id=capability_id,
                        resource=resource,
                        operation=operation,
                        scope=context.scope,
                        parameters=parameters,
                    )
                    self.audit.record(
                        execution_id=attempt_id,
                        capability_id=capability_id,
                        requester=context.requester,
                        resource=resource,
                        operation=operation,
                        policy_decision="approval_required",
                        approval_id=request.id,
                    )
                    raise ExecutionBlockedError(
                        "Explicit approval required",
                        execution_id=attempt_id,
                        approval_id=request.id,
                    )
                self.approvals.consume(
                    approval_id,
                    execution_id=attempt_id,
                    requester=context.requester,
                    capability_id=capability_id,
                    resource=resource,
                    operation=operation,
                    scope=context.scope,
                    parameters=parameters,
                )

            token = CancellationToken()
            handler_started = True
            task = asyncio.create_task(
                asyncio.to_thread(
                    _invoke_handler,
                    self.registry.handler(capability_id),
                    parameters,
                    token,
                )
            )
            try:
                value = await asyncio.wait_for(
                    asyncio.shield(asyncio.wrap_future(task)),
                    timeout=definition.timeout_seconds,
                )
            except TimeoutError as exc:
                token.cancel()
                self.audit.record(
                    execution_id=attempt_id,
                    capability_id=capability_id,
                    requester=context.requester,
                    resource=resource,
                    operation=operation,
                    policy_decision="allowed",
                    approval_id=effective_approval,
                    result="timeout_pending",
                    error="TimeoutError",
                )
                task.add_done_callback(
                    lambda finished: self._record_late_result(
                        finished,
                        attempt_id,
                        capability_id,
                        context.requester,
                        resource,
                        operation,
                        effective_approval,
                    )
                )
                raise ExecutionTimeoutError(
                    "Handler exceeded timeout; cooperative cancellation requested, completion is not confirmed",
                    execution_id=attempt_id,
                ) from exc
            except asyncio.CancelledError:
                token.cancel()
                self.audit.record(
                    execution_id=attempt_id,
                    capability_id=capability_id,
                    requester=context.requester,
                    resource=resource,
                    operation=operation,
                    policy_decision="allowed",
                    approval_id=effective_approval,
                    result="cancel_pending",
                    error="CancelledError",
                )
                task.add_done_callback(
                    lambda finished: self._record_late_result(
                        finished,
                        attempt_id,
                        capability_id,
                        context.requester,
                        resource,
                        operation,
                        effective_approval,
                    )
                )
                raise

            self.registry.validate_output(capability_id, value)
            self.audit.record(
                execution_id=attempt_id,
                capability_id=capability_id,
                requester=context.requester,
                resource=resource,
                operation=operation,
                policy_decision="allowed",
                approval_id=effective_approval,
                result="success",
            )
            return ExecutionResult(
                execution_id=attempt_id,
                status="completed",
                value=value,
                approval_id=effective_approval,
            )
        except (ExecutionBlockedError, ExecutionTimeoutError):
            raise
        except (PermissionDeniedError, ApprovalError, ValueError, LookupError) as exc:
            if handler_started:
                self.audit.record(
                    execution_id=attempt_id,
                    capability_id=capability_id,
                    requester=context.requester,
                    resource=resource,
                    operation=operation,
                    policy_decision="allowed",
                    approval_id=approval_id,
                    result="error",
                    error=type(exc).__name__,
                )
                raise
            self.audit.record(
                execution_id=attempt_id,
                capability_id=capability_id,
                requester=context.requester,
                resource=resource,
                operation=operation,
                policy_decision="denied",
                approval_id=approval_id,
                result="blocked",
                error=type(exc).__name__,
            )
            raise ExecutionBlockedError(
                str(exc), execution_id=attempt_id, approval_id=approval_id
            ) from exc
        except Exception as exc:
            self.audit.record(
                execution_id=attempt_id,
                capability_id=capability_id,
                requester=context.requester,
                resource=resource,
                operation=operation,
                policy_decision="allowed",
                approval_id=approval_id,
                result="error",
                error=type(exc).__name__,
            )
            raise

    def _record_late_result(
        self,
        worker: Future[Any],
        execution_id: str,
        capability_id: str,
        requester: str,
        resource: str,
        operation: str,
        approval_id: str | None,
    ) -> None:
        if worker.cancelled():
            result, error = "cancelled", "CancelledError"
        else:
            try:
                value = worker.result()
                self.registry.validate_output(capability_id, value)
            except Exception as exc:  # noqa: BLE001 - handler failures are audit boundaries
                result, error = "late_error", type(exc).__name__
            else:
                result, error = "late_success", None
        self.audit.record(
            execution_id=execution_id,
            capability_id=capability_id,
            requester=requester,
            resource=resource,
            operation=operation,
            policy_decision="allowed",
            approval_id=approval_id,
            result=result,
            error=error,
        )


def _invoke_handler(
    handler: Any, parameters: dict[str, Any], token: CancellationToken
) -> Any:
    try:
        accepts_token = len(inspect.signature(handler).parameters) >= 2
    except (TypeError, ValueError):
        accepts_token = False
    return handler(parameters, token) if accepts_token else handler(parameters)
