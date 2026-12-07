"""Memory adapter interface for AINEX LOCAL Memory Core.

This adapter defines the contract for memory persistence.
The SQLite implementation lives in memory_store.py.
Future adapters (e.g. PostgreSQL + pgvector) can implement this same interface.
"""

from __future__ import annotations

import builtins
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class MemoryRecord:
    """Immutable memory record returned by the memory store."""

    id: str
    category: str
    scope: str
    content: str
    source: str
    confidence: float
    relevance: float
    state: str
    created_at: datetime
    updated_at: datetime
    expires_at: datetime | None = None


@dataclass(frozen=True)
class MemorySearchResult:
    """A memory record with an optional relevance score from search."""

    record: MemoryRecord
    score: float | None = None


@dataclass(frozen=True)
class MemoryCreateInput:
    """Input for creating a new memory."""

    category: str
    scope: str = "global"
    content: str = ""
    source: str = "user"
    confidence: float = 1.0
    relevance: float = 1.0
    state: str = "candidate"
    expires_at: str | None = None


@dataclass(frozen=True)
class MemoryUpdateInput:
    """Input for updating an existing memory."""

    category: str | None = None
    scope: str | None = None
    content: str | None = None
    source: str | None = None
    confidence: float | None = None
    relevance: float | None = None
    state: str | None = None
    expires_at: str | None = None


class MemoryAdapter:
    """Abstract interface for memory persistence.

    Concrete implementations must provide:
      - create, get, list, update, delete, search
      - backup, restore
      - migrate (run schema migrations)
      - close (release resources)
    """

    VALID_CATEGORIES = frozenset({"personal", "project", "episodic", "operational"})
    VALID_STATES = frozenset({"candidate", "approved", "deprecated", "excluded"})

    def migrate(self) -> None:
        """Run pending schema migrations."""
        raise NotImplementedError

    def create(self, memory: MemoryCreateInput) -> MemoryRecord:
        """Create a new memory record."""
        raise NotImplementedError

    def get(self, memory_id: str) -> MemoryRecord | None:
        """Retrieve a memory by its id."""
        raise NotImplementedError

    def list(
        self,
        *,
        category: str | None = None,
        state: str | None = None,
        scope: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> builtins.list[MemoryRecord]:
        """List memories with optional filters."""
        raise NotImplementedError

    def search(
        self,
        *,
        query: str,
        category: str | None = None,
        state: str | None = None,
        scope: str | None = None,
        limit: int = 20,
    ) -> builtins.list[MemorySearchResult]:
        """Full-text search over memory content."""
        raise NotImplementedError

    def update(self, memory_id: str, patch: MemoryUpdateInput) -> MemoryRecord | None:
        """Update fields of an existing memory."""
        raise NotImplementedError

    def delete(self, memory_id: str) -> bool:
        """Delete (exclude) a memory. Returns True if a row was removed."""
        raise NotImplementedError

    def backup(self, destination_path: str) -> None:
        """Backup the database to a file."""
        raise NotImplementedError

    def restore(self, source_path: str) -> None:
        """Restore the database from a backup file."""
        raise NotImplementedError

    def close(self) -> None:
        """Release any held resources."""
        raise NotImplementedError

    @staticmethod
    def validate_category(category: str) -> None:
        if category not in MemoryAdapter.VALID_CATEGORIES:
            raise ValueError(
                f"Invalid category: {category!r}. Valid: {sorted(MemoryAdapter.VALID_CATEGORIES)}"
            )

    @staticmethod
    def validate_state(state: str) -> None:
        if state not in MemoryAdapter.VALID_STATES:
            raise ValueError(
                f"Invalid state: {state!r}. Valid: {sorted(MemoryAdapter.VALID_STATES)}"
            )

    @staticmethod
    def validate_confidence(confidence: float) -> None:
        if not 0.0 <= confidence <= 1.0:
            raise ValueError(
                f"Confidence must be between 0.0 and 1.0, got {confidence}"
            )

    @staticmethod
    def validate_relevance(relevance: float) -> None:
        if not 0.0 <= relevance <= 1.0:
            raise ValueError(f"Relevance must be between 0.0 and 1.0, got {relevance}")
