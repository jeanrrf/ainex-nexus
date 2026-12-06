"""Explicitly registered safe capabilities. No shell or arbitrary filesystem access."""

from __future__ import annotations

from ..governance.models import CapabilityDefinition, RiskLevel
from .registry import CapabilityRegistry


def register_safe_capabilities(registry: CapabilityRegistry) -> None:
    registry.register(
        CapabilityDefinition(
            id="memory.search",
            name="Pesquisar memória",
            description="Pesquisa texto no Memory Core autorizado.",
            category="memory",
            input_schema={"type": "object", "required": ["query"], "properties": {"query": {"type": "string"}}},
            output_schema={"type": "array"},
            resources=("memory",),
            operations=("search",),
            risk=RiskLevel.READ,
        ),
        lambda params: {"status": "delegated", "query": params["query"]},
    )

