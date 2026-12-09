"""Explicitly registered safe capabilities. No shell or arbitrary filesystem access."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ..governance.models import CapabilityDefinition, RiskLevel
from ..memory_adapter import MemoryCreateInput, MemoryUpdateInput
from ..memory_api import _get_store
from .registry import CapabilityRegistry


_ALLOWED_FILE_DIR = Path(__file__).resolve().parents[3] / "data"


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

    registry.register(
        CapabilityDefinition(
            id="memory.read",
            name="Ler memória",
            description="Lê uma memória específica pelo seu ID.",
            category="memory",
            input_schema={
                "type": "object",
                "required": ["memory_id"],
                "additionalProperties": False,
                "properties": {
                    "memory_id": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 128,
                        "description": "ID da memória a ser lida.",
                    }
                },
            },
            output_schema={
                "type": "object",
                "required": ["record"],
                "additionalProperties": False,
                "properties": {
                    "record": {"type": "object"},
                },
            },
            resources=("memory",),
            operations=("read",),
            risk=RiskLevel.READ,
        ),
        _read_memory,
    )

    registry.register(
        CapabilityDefinition(
            id="memory.create",
            name="Criar memória",
            description="Cria uma nova memória no Memory Core.",
            category="memory",
            input_schema={
                "type": "object",
                "required": ["content"],
                "additionalProperties": False,
                "properties": {
                    "content": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 4000,
                        "description": "Conteúdo da memória.",
                    },
                    "category": {
                        "type": "string",
                        "enum": ["personal", "project", "episodic", "operational"],
                        "description": "Categoria da memória.",
                        "default": "personal",
                    },
                    "scope": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 200,
                        "description": "Escopo da memória.",
                        "default": "global",
                    },
                    "source": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 200,
                        "description": "Origem da informação.",
                        "default": "user",
                    },
                    "confidence": {
                        "type": "number",
                        "minimum": 0.0,
                        "maximum": 1.0,
                        "description": "Nível de confiança (0.0 a 1.0).",
                        "default": 1.0,
                    },
                    "relevance": {
                        "type": "number",
                        "minimum": 0.0,
                        "maximum": 1.0,
                        "description": "Nível de relevância (0.0 a 1.0).",
                        "default": 1.0,
                    },
                    "state": {
                        "type": "string",
                        "enum": ["candidate", "approved", "deprecated", "excluded"],
                        "description": "Estado inicial da memória.",
                        "default": "candidate",
                    },
                },
            },
            output_schema={
                "type": "object",
                "required": ["id", "category", "scope", "content", "state"],
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string"},
                    "category": {"type": "string"},
                    "scope": {"type": "string"},
                    "content": {"type": "string"},
                    "source": {"type": "string"},
                    "confidence": {"type": "number"},
                    "relevance": {"type": "number"},
                    "state": {"type": "string"},
                    "created_at": {"type": "string"},
                    "updated_at": {"type": "string"},
                },
            },
            resources=("memory",),
            operations=("create",),
            risk=RiskLevel.REVERSIBLE,
            requires_approval=True,
        ),
        _create_memory,
    )

    registry.register(
        CapabilityDefinition(
            id="memory.update",
            name="Atualizar memória",
            description="Atualiza campos de uma memória existente pelo seu ID.",
            category="memory",
            input_schema={
                "type": "object",
                "required": ["memory_id"],
                "additionalProperties": False,
                "properties": {
                    "memory_id": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 128,
                        "description": "ID da memória a ser atualizada.",
                    },
                    "content": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 4000,
                        "description": "Novo conteúdo da memória.",
                    },
                    "category": {
                        "type": "string",
                        "enum": ["personal", "project", "episodic", "operational"],
                        "description": "Nova categoria da memória.",
                    },
                    "scope": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 200,
                        "description": "Novo escopo da memória.",
                    },
                    "source": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 200,
                        "description": "Nova origem da informação.",
                    },
                    "confidence": {
                        "type": "number",
                        "minimum": 0.0,
                        "maximum": 1.0,
                        "description": "Novo nível de confiança (0.0 a 1.0).",
                    },
                    "relevance": {
                        "type": "number",
                        "minimum": 0.0,
                        "maximum": 1.0,
                        "description": "Novo nível de relevância (0.0 a 1.0).",
                    },
                    "state": {
                        "type": "string",
                        "enum": ["candidate", "approved", "deprecated", "excluded"],
                        "description": "Novo estado da memória.",
                    },
                },
            },
            output_schema={
                "type": "object",
                "required": ["id", "category", "scope", "content", "state"],
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string"},
                    "category": {"type": "string"},
                    "scope": {"type": "string"},
                    "content": {"type": "string"},
                    "source": {"type": "string"},
                    "confidence": {"type": "number"},
                    "relevance": {"type": "number"},
                    "state": {"type": "string"},
                    "created_at": {"type": "string"},
                    "updated_at": {"type": "string"},
                },
            },
            resources=("memory",),
            operations=("update",),
            risk=RiskLevel.REVERSIBLE,
            requires_approval=True,
        ),
        _update_memory,
    )

    registry.register(
        CapabilityDefinition(
            id="memory.delete",
            name="Excluir memória",
            description="Exclui (marca como obsoleta) uma memória pelo seu ID.",
            category="memory",
            input_schema={
                "type": "object",
                "required": ["memory_id"],
                "additionalProperties": False,
                "properties": {
                    "memory_id": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 128,
                        "description": "ID da memória a ser excluída.",
                    }
                },
            },
            output_schema={
                "type": "object",
                "required": ["id", "deleted"],
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string"},
                    "deleted": {"type": "boolean"},
                },
            },
            resources=("memory",),
            operations=("delete",),
            risk=RiskLevel.DESTRUCTIVE,
            requires_approval=True,
        ),
        _delete_memory,
    )

    registry.register(
        CapabilityDefinition(
            id="system.info",
            name="Informações do sistema",
            description="Retorna informações básicas do sistema e do backend AINEX.",
            category="system",
            input_schema={
                "type": "object",
                "additionalProperties": False,
                "properties": {},
            },
            output_schema={
                "type": "object",
                "required": ["backend", "version", "language", "capabilities"],
                "additionalProperties": False,
                "properties": {
                    "backend": {"type": "string"},
                    "version": {"type": "string"},
                    "language": {"type": "string"},
                    "capabilities": {"type": "array", "items": {"type": "string"}},
                },
            },
            resources=("system",),
            operations=("info",),
            risk=RiskLevel.READ,
        ),
        _system_info,
    )

    registry.register(
        CapabilityDefinition(
            id="file.read",
            name="Ler arquivo",
            description="Lê o conteúdo de um arquivo de texto dentro do diretório de dados do AINEX.",
            category="filesystem",
            input_schema={
                "type": "object",
                "required": ["path"],
                "additionalProperties": False,
                "properties": {
                    "path": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 500,
                        "description": "Caminho relativo do arquivo dentro do diretório de dados.",
                    }
                },
            },
            output_schema={
                "type": "object",
                "required": ["path", "content"],
                "additionalProperties": False,
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                    "size": {"type": "integer"},
                },
            },
            resources=("file",),
            operations=("read",),
            risk=RiskLevel.SENSITIVE,
            requires_approval=True,
        ),
        _read_file,
    )

    registry.register(
        CapabilityDefinition(
            id="file.write",
            name="Escrever arquivo",
            description="Escreve conteúdo em um arquivo de texto dentro do diretório de dados do AINEX.",
            category="filesystem",
            input_schema={
                "type": "object",
                "required": ["path", "content"],
                "additionalProperties": False,
                "properties": {
                    "path": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 500,
                        "description": "Caminho relativo do arquivo dentro do diretório de dados.",
                    },
                    "content": {
                        "type": "string",
                        "maxLength": 10000,
                        "description": "Conteúdo a ser escrito no arquivo.",
                    },
                },
            },
            output_schema={
                "type": "object",
                "required": ["path", "written"],
                "additionalProperties": False,
                "properties": {
                    "path": {"type": "string"},
                    "written": {"type": "boolean"},
                    "size": {"type": "integer"},
                },
            },
            resources=("file",),
            operations=("write",),
            risk=RiskLevel.DESTRUCTIVE,
            requires_approval=True,
        ),
        _write_file,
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


def _read_memory(params: dict[str, Any]) -> dict[str, Any]:
    record = _get_store().get(params["memory_id"])
    if record is None:
        raise ValueError(f"Memória não encontrada: {params['memory_id']}")
    return {
        "record": {
            "id": record.id,
            "category": record.category,
            "scope": record.scope,
            "content": record.content,
            "source": record.source,
            "confidence": record.confidence,
            "relevance": record.relevance,
            "state": record.state,
            "created_at": record.created_at.isoformat(),
            "updated_at": record.updated_at.isoformat(),
        }
    }


def _create_memory(params: dict[str, Any]) -> dict[str, Any]:
    memory_input = MemoryCreateInput(
        category=params.get("category", "personal"),
        scope=params.get("scope", "global"),
        content=params["content"],
        source=params.get("source", "user"),
        confidence=params.get("confidence", 1.0),
        relevance=params.get("relevance", 1.0),
        state=params.get("state", "candidate"),
    )
    record = _get_store().create(memory_input)
    return {
        "id": record.id,
        "category": record.category,
        "scope": record.scope,
        "content": record.content,
        "source": record.source,
        "confidence": record.confidence,
        "relevance": record.relevance,
        "state": record.state,
        "created_at": record.created_at.isoformat(),
        "updated_at": record.updated_at.isoformat(),
    }


def _update_memory(params: dict[str, Any]) -> dict[str, Any]:
    memory_id = params.pop("memory_id")
    patch = MemoryUpdateInput(**params)
    record = _get_store().update(memory_id, patch)
    if record is None:
        raise ValueError(f"Memória não encontrada: {memory_id}")
    return {
        "id": record.id,
        "category": record.category,
        "scope": record.scope,
        "content": record.content,
        "source": record.source,
        "confidence": record.confidence,
        "relevance": record.relevance,
        "state": record.state,
        "created_at": record.created_at.isoformat(),
        "updated_at": record.updated_at.isoformat(),
    }


def _delete_memory(params: dict[str, Any]) -> dict[str, Any]:
    deleted = _get_store().delete(params["memory_id"])
    return {"id": params["memory_id"], "deleted": deleted}


def _system_info(params: dict[str, Any]) -> dict[str, Any]:
    from .registry import CapabilityRegistry

    # This is called via AgentRuntime, so we return static info
    return {
        "backend": "AINEX LOCAL FastAPI",
        "version": "0.1.0",
        "language": "pt-BR",
        "capabilities": [
            "memory.search",
            "memory.read",
            "memory.create",
            "memory.update",
            "memory.delete",
            "system.info",
            "file.read",
            "file.write",
        ],
    }


def _resolve_data_path(path: str) -> Path:
    """Resolve um caminho relativo dentro do diretório de dados, impedindo path traversal."""
    candidate = Path(path)
    if candidate.is_absolute() or "\0" in path or ".." in path:
        raise ValueError("Caminho de arquivo inválido ou não autorizado.")
    resolved = (_ALLOWED_FILE_DIR / candidate).resolve()
    try:
        resolved.relative_to(_ALLOWED_FILE_DIR)
    except ValueError:
        raise ValueError("Caminho de arquivo fora do diretório permitido.")
    return resolved


def _read_file(params: dict[str, Any]) -> dict[str, Any]:
    file_path = _resolve_data_path(params["path"])
    if not file_path.is_file():
        raise ValueError(f"Arquivo não encontrado: {params['path']}")
    content = file_path.read_text(encoding="utf-8")
    return {
        "path": params["path"],
        "content": content,
        "size": len(content.encode("utf-8")),
    }


def _write_file(params: dict[str, Any]) -> dict[str, Any]:
    file_path = _resolve_data_path(params["path"])
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(params["content"], encoding="utf-8")
    return {
        "path": params["path"],
        "written": True,
        "size": len(params["content"].encode("utf-8")),
    }
