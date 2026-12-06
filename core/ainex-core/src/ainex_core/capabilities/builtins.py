"""Explicitly registered safe capabilities. No shell or arbitrary filesystem access."""

from __future__ import annotations

from typing import Any

from ..governance.models import CapabilityDefinition, RiskLevel
from ..memory_api import _get_store
from .registry import CapabilityRegistry


def register_safe_capabilities(registry: CapabilityRegistry) -> None:
    registry.register(
        CapabilityDefinition(
            id="memory.search",
            name="Pesquisar memória",
            description="Pesquisa texto no Memory Core autorizado.",
            category="memory",
            input_schema={
                "type": "object",
                "required": ["query"],
                "additionalProperties": False,
                "properties": {
                    "query": {"type": "string", "minLength": 1, "maxLength": 500}
                },
            },
            output_schema={
                "type": "object",
                "required": ["results"],
                "additionalProperties": False,
                "properties": {
                    "results": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["record", "score"],
                            "additionalProperties": False,
                            "properties": {
                                "record": {"type": "object"},
                                "score": {"type": ["number", "null"]},
                            },
                        },
                    }
                },
            },
            resources=("memory",),
            operations=("search",),
            risk=RiskLevel.READ,
        ),
        _search_memory,
    )


def _search_memory(params: dict[str, Any]) -> dict[str, Any]:
    results = _get_store().search(query=params["query"], state="approved", limit=20)
    return {
        "results": [
            {
                "record": {
                    "id": item.record.id,
                    "category": item.record.category,
                    "scope": item.record.scope,
                    "content": item.record.content,
                    "source": item.record.source,
                    "confidence": item.record.confidence,
                    "relevance": item.record.relevance,
                    "state": item.record.state,
                    "created_at": item.record.created_at.isoformat(),
                    "updated_at": item.record.updated_at.isoformat(),
                },
                "score": item.score,
            }
            for item in results
        ]
    }
