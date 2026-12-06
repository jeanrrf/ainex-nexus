"""Granular capability/resource/operation authorization."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from ..governance.models import PermissionGrant, RiskLevel
from ..governance.store import GovernanceStore


class PermissionDeniedError(PermissionError):
    pass


class PermissionEngine:
    def __init__(self, store: GovernanceStore) -> None:
        self.store = store

    def grant(
        self,
        *,
        subject: str,
        capability_id: str,
        resource: str,
        operation: str,
        scope: str,
        level: RiskLevel,
        expires_at: datetime | None = None,
    ) -> PermissionGrant:
        grant = PermissionGrant(
            id=str(uuid.uuid4()),
            subject=subject,
            capability_id=capability_id,
            resource=resource,
            operation=operation,
            scope=scope,
            level=level,
            expires_at=expires_at,
        )
        self.store.execute(
            "INSERT INTO permission_grants VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                grant.id,
                grant.subject,
                grant.capability_id,
                grant.resource,
                grant.operation,
                grant.scope,
                grant.level.value,
                1,
                grant.expires_at.isoformat() if grant.expires_at else None,
                grant.created_at.isoformat(),
                None,
            ),
        )
        return grant

    def revoke(self, grant_id: str) -> bool:
        cursor = self.store.execute(
            "UPDATE permission_grants SET enabled = 0, revoked_at = ? WHERE id = ? AND enabled = 1",
            (datetime.now(UTC).isoformat(), grant_id),
        )
        return cursor.rowcount == 1

    def authorize(
        self,
        *,
        subject: str,
        capability_id: str,
        resource: str,
        operation: str,
        scope: str,
        required_level: RiskLevel,
    ) -> PermissionGrant:
        rows = self.store.execute(
            "SELECT * FROM permission_grants WHERE subject = ? AND capability_id = ? AND resource = ? AND operation = ? AND enabled = 1",
            (subject, capability_id, resource, operation),
        ).fetchall()
        now = datetime.now(UTC)
        for row in rows:
            expiry = (
                datetime.fromisoformat(row["expires_at"]) if row["expires_at"] else None
            )
            if expiry and expiry <= now:
                continue
            if row["scope"] not in (scope, "*"):
                continue
            grant_level = RiskLevel(row["level"])
            if _level_rank(grant_level) < _level_rank(required_level):
                continue
            return PermissionGrant(
                id=row["id"],
                subject=row["subject"],
                capability_id=row["capability_id"],
                resource=row["resource"],
                operation=row["operation"],
                scope=row["scope"],
                level=grant_level,
                enabled=bool(row["enabled"]),
                expires_at=expiry,
                created_at=datetime.fromisoformat(row["created_at"]),
                revoked_at=datetime.fromisoformat(row["revoked_at"])
                if row["revoked_at"]
                else None,
            )
        raise PermissionDeniedError(
            f"No permission for {subject}:{capability_id}:{resource}:{operation}:{scope}"
        )


def _level_rank(level: RiskLevel) -> int:
    return {
        RiskLevel.READ: 1,
        RiskLevel.REVERSIBLE: 2,
        RiskLevel.SENSITIVE: 3,
        RiskLevel.DESTRUCTIVE: 4,
    }[level]
