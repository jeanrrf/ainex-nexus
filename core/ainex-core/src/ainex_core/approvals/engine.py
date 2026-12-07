"""Explicit approvals bound to one exact operation and consumed atomically."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from ..governance.models import ApprovalRequest
from ..governance.store import GovernanceStore


class ApprovalError(PermissionError):
    pass


_SENSITIVE_KEYS = {
    "token",
    "secret",
    "password",
    "api_key",
    "apikey",
    "credential",
    "authorization",
}


class ApprovalEngine:
    def __init__(self, store: GovernanceStore, default_ttl_seconds: int = 300) -> None:
        self.store = store
        self.default_ttl_seconds = default_ttl_seconds

    @staticmethod
    def digest(parameters: dict[str, Any]) -> str:
        return hashlib.sha256(GovernanceStore.encode(parameters).encode()).hexdigest()

    def request(
        self,
        *,
        execution_id: str,
        requester: str,
        capability_id: str,
        resource: str,
        operation: str,
        scope: str,
        parameters: dict[str, Any],
        ttl_seconds: int | None = None,
    ) -> ApprovalRequest:
        now = datetime.now(UTC)
        request = ApprovalRequest(
            id=str(uuid.uuid4()),
            execution_id=execution_id,
            requester=requester,
            capability_id=capability_id,
            resource=resource,
            operation=operation,
            scope=scope,
            parameters=_redact(parameters),
            parameter_digest=self.digest(parameters),
            status="pending",
            expires_at=now + timedelta(seconds=ttl_seconds or self.default_ttl_seconds),
            created_at=now,
        )
        self.store.execute(
            "INSERT INTO approval_requests VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                request.id,
                request.execution_id,
                request.requester,
                request.capability_id,
                request.resource,
                request.operation,
                request.scope,
                GovernanceStore.encode(request.parameters),
                request.parameter_digest,
                request.status,
                request.expires_at.isoformat(),
                request.created_at.isoformat(),
                None,
                None,
            ),
        )
        return request

    def decide(
        self, approval_id: str, *, approved: bool, decided_by: str
    ) -> ApprovalRequest:
        request = self.get(approval_id)
        if request.requester == decided_by:
            raise ApprovalError("O solicitante não pode aprovar a própria execução")
        now = datetime.now(UTC).isoformat()
        status = "approved" if approved else "rejected"
        cursor = self.store.execute(
            "UPDATE approval_requests SET status = ?, decided_at = ?, decided_by = ? "
            "WHERE id = ? AND status = 'pending' AND expires_at > ?",
            (status, now, decided_by, approval_id, now),
        )
        if cursor.rowcount != 1:
            row = self.store.execute(
                "SELECT status, expires_at FROM approval_requests WHERE id = ?",
                (approval_id,),
            ).fetchone()
            if row is None:
                raise ApprovalError("Approval request not found")
            if row["status"] == "pending" and datetime.fromisoformat(
                row["expires_at"]
            ) <= datetime.now(UTC):
                self.store.execute(
                    "UPDATE approval_requests SET status = 'expired' WHERE id = ? AND status = 'pending'",
                    (approval_id,),
                )
                raise ApprovalError("Approval request expired")
            raise ApprovalError(f"Approval is already {row['status']}")
        return self.get(approval_id)

    def get(self, approval_id: str) -> ApprovalRequest:
        row = self.store.execute(
            "SELECT * FROM approval_requests WHERE id = ?", (approval_id,)
        ).fetchone()
        if row is None:
            raise ApprovalError("Approval request not found")
        return _row_to_request(row)

    def consume(
        self,
        approval_id: str,
        *,
        execution_id: str,
        requester: str,
        capability_id: str,
        resource: str,
        operation: str,
        scope: str,
        parameters: dict[str, Any],
    ) -> ApprovalRequest:
        parameter_digest = self.digest(parameters)
        now = datetime.now(UTC).isoformat()
        cursor = self.store.execute(
            "UPDATE approval_requests SET status = 'consumed' WHERE id = ? AND status = 'approved' "
            "AND execution_id = ? AND requester = ? AND capability_id = ? AND resource = ? "
            "AND operation = ? AND scope = ? AND parameter_digest = ? AND expires_at > ?",
            (
                approval_id,
                execution_id,
                requester,
                capability_id,
                resource,
                operation,
                scope,
                parameter_digest,
                now,
            ),
        )
        if cursor.rowcount != 1:
            row = self.store.execute(
                "SELECT status FROM approval_requests WHERE id = ?", (approval_id,)
            ).fetchone()
            if row is None:
                raise ApprovalError("Approval request not found")
            raise ApprovalError(
                "Approval is unavailable or does not match this exact operation"
            )
        return self.get(approval_id)


def _redact(value: Any, key: str | None = None) -> Any:
    if key and key.casefold() in _SENSITIVE_KEYS:
        return "[REDACTED]"
    if isinstance(value, dict):
        return {str(k): _redact(v, str(k)) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


def _row_to_request(row: Any) -> ApprovalRequest:
    return ApprovalRequest(
        id=row["id"],
        execution_id=row["execution_id"],
        requester=row["requester"],
        capability_id=row["capability_id"],
        resource=row["resource"],
        operation=row["operation"],
        scope=row["scope"],
        parameters=json.loads(row["parameters_json"]),
        parameter_digest=row["parameter_digest"],
        status=row["status"],
        expires_at=datetime.fromisoformat(row["expires_at"]),
        created_at=datetime.fromisoformat(row["created_at"]),
        decided_at=datetime.fromisoformat(row["decided_at"])
        if row["decided_at"]
        else None,
        decided_by=row["decided_by"],
    )
