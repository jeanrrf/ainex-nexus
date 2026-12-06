from __future__ import annotations

import uuid
from datetime import UTC, datetime

from ..governance.models import AuditEvent
from ..governance.store import GovernanceStore


class AuditEngine:
    def __init__(self, store: GovernanceStore) -> None:
        self.store = store

    def record(
        self,
        *,
        execution_id: str,
        capability_id: str,
        requester: str,
        policy_decision: str,
        resource: str | None = None,
        operation: str | None = None,
        approval_id: str | None = None,
        result: str | None = None,
        error: str | None = None,
    ) -> AuditEvent:
        event = AuditEvent(
            id=str(uuid.uuid4()),
            execution_id=execution_id,
            capability_id=capability_id,
            requester=requester,
            resource=resource,
            operation=operation,
            policy_decision=policy_decision,
            approval_id=approval_id,
            timestamp=datetime.now(UTC),
            result=result,
            error=error,
        )
        self.store.execute(
            "INSERT INTO audit_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                event.id,
                event.execution_id,
                event.capability_id,
                event.requester,
                event.resource,
                event.operation,
                event.policy_decision,
                event.approval_id,
                event.timestamp.isoformat(),
                event.result,
                event.error,
            ),
        )
        return event

    def for_execution(self, execution_id: str) -> tuple[AuditEvent, ...]:
        rows = self.store.execute(
            "SELECT * FROM audit_events WHERE execution_id = ? ORDER BY timestamp",
            (execution_id,),
        ).fetchall()
        return tuple(
            AuditEvent(
                id=row["id"],
                execution_id=row["execution_id"],
                capability_id=row["capability_id"],
                requester=row["requester"],
                resource=row["resource"],
                operation=row["operation"],
                policy_decision=row["policy_decision"],
                approval_id=row["approval_id"],
                timestamp=datetime.fromisoformat(row["timestamp"]),
                result=row["result"],
                error=row["error"],
            )
            for row in rows
        )
