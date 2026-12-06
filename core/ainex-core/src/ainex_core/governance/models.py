"""Stable, serializable contracts shared by governance modules."""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RiskLevel(StrEnum):
    READ = "read"
    REVERSIBLE = "reversible"
    SENSITIVE = "sensitive"
    DESTRUCTIVE = "destructive"


class CapabilityDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z][a-z0-9_.-]{2,127}$")
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=1000)
    category: str = Field(min_length=1, max_length=80)
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    resources: tuple[str, ...] = ()
    operations: tuple[str, ...] = ()
    risk: RiskLevel = RiskLevel.READ
    requires_approval: bool = False
    timeout_seconds: float = Field(default=30.0, gt=0, le=300)
    enabled: bool = True

    def model_post_init(self, __context: Any, /) -> None:
        object.__setattr__(self, "input_schema", deepcopy(self.input_schema))
        object.__setattr__(self, "output_schema", deepcopy(self.output_schema))


class ExecutionContext(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    requester: str = Field(min_length=1, max_length=120)
    scope: str = Field(default="global", min_length=1, max_length=200)
    session_id: str | None = Field(default=None, max_length=200)
    metadata: dict[str, str] = Field(default_factory=dict)

    def model_post_init(self, __context: Any, /) -> None:
        object.__setattr__(self, "metadata", dict(self.metadata))


class PermissionGrant(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    subject: str
    capability_id: str
    resource: str
    operation: str
    scope: str
    level: RiskLevel
    enabled: bool = True
    expires_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    revoked_at: datetime | None = None


class ApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    execution_id: str
    requester: str
    capability_id: str
    resource: str
    operation: str
    scope: str
    parameters: dict[str, Any]
    parameter_digest: str
    status: str
    expires_at: datetime
    created_at: datetime
    decided_at: datetime | None = None
    decided_by: str | None = None


class AuditEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    execution_id: str
    capability_id: str
    requester: str
    resource: str | None = None
    operation: str | None = None
    policy_decision: str
    approval_id: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    result: str | None = None
    error: str | None = None
