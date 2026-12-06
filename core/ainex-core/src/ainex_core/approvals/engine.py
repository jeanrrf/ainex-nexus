"""Approval requests are bound to exact parameters and cannot be reused."""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from ..governance.models import ApprovalRequest
from ..governance.store import GovernanceStore


class ApprovalError(PermissionError):
    pass


class ApprovalEngine:
    def __init__(self, store: GovernanceStore, default_ttl_seconds: int = 300) -> None:
        self.store = store
        self.default_ttl_seconds = default_ttl_seconds

    @staticmethod
    def digest(parameters: dict[str, Any]) -> str:
        return hashlib.sha256(GovernanceStore.encode(parameters).encode()).hexdigest()

    def request(self, *, execution_id: str, requester: str, capability_id: str, resource: str, operation: str, scope: str, parameters: dict[str, Any], ttl_seconds: int | None = None) -> ApprovalRequest:
        now = datetime.now(UTC)
        request = ApprovalRequest(id=str(uuid.uuid4()), execution_id=execution_id, requester=requester, capability_id=capability_id, resource=resource, operation=operation, scope=scope, parameters=parameters, parameter_digest=self.digest(parameters), status="pending", expires_at=now + timedelta(seconds=ttl_seconds or self.default_ttl_seconds), created_at=now)
        self.store.execute("INSERT INTO approval_requests VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (request.id, request.execution_id, request.requester, request.capability_id, request.resource, request.operation, request.scope, GovernanceStore.encode(request.parameters), request.parameter_digest, request.status, request.expires_at.isoformat(), request.created_at.isoformat(), None, None))
        return request

    def decide(self, approval_id: str, *, approved: bool, decided_by: str) -> ApprovalRequest:
        row = self.store.execute("SELECT * FROM approval_requests WHERE id = ?", (approval_id,)).fetchone()
        if row is None:
            raise ApprovalError("Approval request not found")
        if row["status"] != "pending":
            raise ApprovalError(f"Approval is already {row['status']}")
        if datetime.fromisoformat(row["expires_at"]) <= datetime.now(UTC):
            self.store.execute("UPDATE approval_requests SET status = 'expired' WHERE id = ?", (approval_id,))
            raise ApprovalError("Approval request expired")
        status = "approved" if approved else "rejected"
        decided_at = datetime.now(UTC)
        self.store.execute("UPDATE approval_requests SET status = ?, decided_at = ?, decided_by = ? WHERE id = ? AND status = 'pending'", (status, decided_at.isoformat(), decided_by, approval_id))
        return self.get(approval_id)

    def get(self, approval_id: str) -> ApprovalRequest:
        row = self.store.execute("SELECT * FROM approval_requests WHERE id = ?", (approval_id,)).fetchone()
        if row is None:
            raise ApprovalError("Approval request not found")
        return _row_to_request(row)

    def consume(self, approval_id: str, *, execution_id: str, parameters: dict[str, Any]) -> ApprovalRequest:
        request = self.get(approval_id)
        if request.status != "approved":
            raise ApprovalError(f"Approval is {request.status}")
        if request.execution_id != execution_id or request.parameter_digest != self.digest(parameters):
            raise ApprovalError("Approval does not match this exact operation")
        if request.expires_at <= datetime.now(UTC):
            self.store.execute("UPDATE approval_requests SET status = 'expired' WHERE id = ?", (approval_id,))
            raise ApprovalError("Approval request expired")
        self.store.execute("UPDATE approval_requests SET status = 'consumed' WHERE id = ? AND status = 'approved'", (approval_id,))
        return self.get(approval_id)


def _row_to_request(row: Any) -> ApprovalRequest:
    return ApprovalRequest(id=row["id"], execution_id=row["execution_id"], requester=row["requester"], capability_id=row["capability_id"], resource=row["resource"], operation=row["operation"], scope=row["scope"], parameters=__import__("json").loads(row["parameters_json"]), parameter_digest=row["parameter_digest"], status=row["status"], expires_at=datetime.fromisoformat(row["expires_at"]), created_at=datetime.fromisoformat(row["created_at"]), decided_at=datetime.fromisoformat(row["decided_at"]) if row["decided_at"] else None, decided_by=row["decided_by"])
