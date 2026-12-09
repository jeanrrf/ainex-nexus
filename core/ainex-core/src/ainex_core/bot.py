"""AINEX LOCAL backend — FastAPI (fluxo leve de conversação por texto).

Exposes:
  - GET /health — service health and provider configuration status
  - POST /chat/text — text chat with LLM + optional TTS, with per-stage latency
  - /memories/* — Memory Core CRUD, backup, restore, search

NVIDIA_API_KEY is never exposed to the frontend and never logged.
"""

from __future__ import annotations

import asyncio
import base64
import io
import ipaddress
import json
import logging
import os
import sys
import time
import uuid
import wave
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from pydantic import BaseModel, Field

# AINEX LOCAL frontend is served by Tauri; no static mount needed here.
# The Tauri app serves the frontend directly.

# Memory Core integration
sys.path.insert(0, str(Path(__file__).resolve().parent))

from .memory_api import build_memory_context
from .memory_api import router as memory_router

# ── Governance Core (capabilities, permissions, approvals, audit, runtime) ──
from .governance.store import GovernanceStore
from .governance.models import ExecutionContext, RiskLevel
from .capabilities.registry import CapabilityRegistry
from .capabilities.builtins import register_safe_capabilities
from .permissions.engine import PermissionEngine
from .approvals.engine import ApprovalEngine
from .audit.engine import AuditEngine
from .agent_runtime.runtime import AgentRuntime

# Instâncias globais do Governance Core (inicializadas sob demanda)
_governance_store = None
_capability_registry = None
_permission_engine = None
_approval_engine = None
_audit_engine = None
_agent_runtime = None


def _get_governance():
    """Retorna instâncias do Governance Core, inicializando sob demanda."""
    global _governance_store, _capability_registry, _permission_engine
    global _approval_engine, _audit_engine, _agent_runtime

    if _agent_runtime is not None:
        return (
            _governance_store,
            _capability_registry,
            _permission_engine,
            _approval_engine,
            _audit_engine,
            _agent_runtime,
        )

    _governance_store = GovernanceStore(db_path="data/ainex_governance.db")
    _capability_registry = CapabilityRegistry()
    _permission_engine = PermissionEngine(_governance_store)
    _approval_engine = ApprovalEngine(_governance_store)
    _audit_engine = AuditEngine(_governance_store)
    _agent_runtime = AgentRuntime(
        registry=_capability_registry,
        permissions=_permission_engine,
        approvals=_approval_engine,
        audit=_audit_engine,
    )

    # Registra capacidades seguras built-in (apenas memory.search por ora)
    register_safe_capabilities(_capability_registry)

    # Concede permissão de leitura de memória para o solicitante local
    _permission_engine.grant(
        subject="ainex.local",
        capability_id="memory.search",
        resource="memory",
        operation="search",
        scope="*",
        level=RiskLevel.READ,
    )

    return (
        _governance_store,
        _capability_registry,
        _permission_engine,
        _approval_engine,
        _audit_engine,
        _agent_runtime,
    )


app = FastAPI()
app.include_router(memory_router)

logger = logging.getLogger("ainex.bot")

LOCAL_ALLOWED_ORIGINS = (
    "http://127.0.0.1:7860",
    "http://localhost:7860",
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://tauri.localhost",
    "https://tauri.localhost",
    "tauri://localhost",
)

# ── Logging estruturado (JSON) + sanitização de secrets ─────────────────


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


_handler = logging.StreamHandler(sys.stdout)
_handler.setFormatter(_JsonFormatter())

_SECRET_PATTERNS = [
    "NVIDIA_API_KEY",
    "Authorization",
    "Bearer ",
    "sk-",
]


def _sanitize_log_message(message: str) -> str:
    """Remove possíveis secrets de mensagens de log."""
    if not isinstance(message, str):
        message = str(message)
    sanitized = message
    for pattern in _SECRET_PATTERNS:
        sanitized = sanitized.replace(pattern, "[REDACTED]")
    return sanitized


class _SanitizingLoggerAdapter(logging.LoggerAdapter):
    def process(self, msg, kwargs):
        if not isinstance(msg, str):
            msg = str(msg)
        return _sanitize_log_message(msg), kwargs


_base_logger = logging.getLogger("ainex.bot")
_base_logger.handlers = [_handler]
_base_logger.setLevel(logging.INFO)
_base_logger.propagate = False
logger = _SanitizingLoggerAdapter(_base_logger, {})

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(LOCAL_ALLOWED_ORIGINS),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


# The local app accepts only loopback hosts and known local/Tauri origins.
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["127.0.0.1", "localhost"],
)


# ── CSP headers ─────────────────────────────────────────────────────────

_CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data:; "
    "connect-src 'self' ws://127.0.0.1:7860 wss://127.0.0.1:7860; "
    "frame-ancestors 'none'; "
    "base-uri 'self';"
)


@app.middleware("http")
async def csp_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Adiciona cabeçalhos CSP estritos a todas as respostas."""
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = _CSP_POLICY
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.middleware("http")
async def reject_cross_origin_mutations(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    client_host = request.client.host if request.client else None
    try:
        client_address = ipaddress.ip_address(client_host or "")
        is_loopback = client_address.is_loopback or bool(
            client_address.ipv4_mapped and client_address.ipv4_mapped.is_loopback
        )
    except ValueError:
        is_loopback = False
    if not is_loopback:
        return JSONResponse(
            status_code=403,
            content={"detail": "O serviço aceita apenas conexões locais."},
        )

    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        origin = request.headers.get("origin")
        if origin and origin not in LOCAL_ALLOWED_ORIGINS:
            try:
                origin_url = urlsplit(origin)
                request_url = request.url
                origin_port = origin_url.port or (
                    443 if origin_url.scheme == "https" else 80
                )
                request_port = request_url.port or (
                    443 if request_url.scheme == "https" else 80
                )
                same_origin = (
                    origin_url.scheme == request_url.scheme
                    and (origin_url.hostname or "").casefold()
                    == (request_url.hostname or "").casefold()
                    and origin_port == request_port
                    and origin_url.username is None
                    and origin_url.password is None
                    and origin_url.path in {"", "/"}
                    and not origin_url.query
                    and not origin_url.fragment
                )
            except ValueError:
                same_origin = False
            if not same_origin:
                return JSONResponse(
                    status_code=403,
                    content={
                        "detail": "Mutação entre origens diferentes não permitida."
                    },
                )
    return await call_next(request)


NVIDIA_SPEECH_SERVER = "grpc.nvcf.nvidia.com:443"
PARAKEET_FUNCTION_ID = "71203149-d3b7-4460-8231-1be2543a1fca"
MAGPIE_FUNCTION_ID = "877104f7-e885-42b9-8de8-f6e4c6303969"
MAGPIE_VOICE_ID = "Magpie-Multilingual.PT-BR.Isabela"
NEMOTRON_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "language": "pt-BR",
        "asr": "Web Speech API (pt-BR) — navegador",
        "llm": NEMOTRON_MODEL,
        "tts": "Magpie TTS Multilingual",
        "voice": MAGPIE_VOICE_ID,
        "transport": "HTTP (Tauri invoke)",
        "provider_configured": bool(os.getenv("NVIDIA_API_KEY")),
    }


# ── Chat por texto (incrementa o assistente de voz) ──────────────────────
_llm_client = None


def _get_llm_client():
    global _llm_client
    if _llm_client is None:
        from openai import AsyncOpenAI

        _llm_client = AsyncOpenAI(
            api_key=os.getenv("NVIDIA_API_KEY"),
            base_url="https://integrate.api.nvidia.com/v1",
        )
    return _llm_client


def _generate_tts_audio_sync(text: str, api_key: str, voice_name: str = MAGPIE_VOICE_ID) -> str | None:
    """Gera áudio TTS via NVIDIA Magpie e retorna base64 (WAV) ou None."""
    import riva.client
    import riva.client.proto.riva_audio_pb2 as raudio

    try:
        auth = riva.client.Auth(
            None,
            True,
            NVIDIA_SPEECH_SERVER,
            [
                ["function-id", MAGPIE_FUNCTION_ID],
                ["authorization", f"Bearer {api_key}"],
            ],
        )
        tts_service = riva.client.SpeechSynthesisService(auth)

        response = tts_service.synthesize(
            text=text,
            voice_name=voice_name,
            language_code="pt-BR",
            encoding=raudio.AudioEncoding.LINEAR_PCM,
            sample_rate_hz=24000,
        )

        audio_chunks: list[bytes] = []
        if response.audio:
            audio_chunks.append(response.audio)

        if not audio_chunks:
            return None

        raw_audio = b"".join(audio_chunks)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)  # 16-bit PCM
            wf.setframerate(24000)
            wf.writeframes(raw_audio)
        buf.seek(0)
        return base64.b64encode(buf.read()).decode("ascii")
    except Exception as exc:  # noqa: BLE001 — TTS opcional não deve bloquear a resposta textual
        logger.warning("TTS NVIDIA indisponível (%s)", type(exc).__name__)
        return None


async def _generate_tts_audio(text: str, api_key: str, voice_name: str = MAGPIE_VOICE_ID) -> str | None:
    return await asyncio.to_thread(_generate_tts_audio_sync, text, api_key, voice_name)


class TextChatRequest(BaseModel):
    text: str = Field(..., max_length=4000)
    tts: bool = Field(default=True, description="Se true, gera áudio TTS da resposta.")
    voice: str = Field(default=MAGPIE_VOICE_ID, description="ID da voz TTS a ser usada.")


# Schemas de ferramentas (function calling) expostos ao LLM.
# Cada entrada descreve uma capacidade registrada que o modelo pode chamar.
TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "memory.search",
            "description": "Pesquisa texto no Memory Core autorizado (memórias pessoais, projetos, episódios, operações).",
            "parameters": {
                "type": "object",
                "required": ["query"],
                "additionalProperties": False,
                "properties": {
                    "query": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 500,
                        "description": "Termo ou frase para buscar na memória.",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "memory.read",
            "description": "Lê uma memória específica pelo seu ID.",
            "parameters": {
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
        },
    },
    {
        "type": "function",
        "function": {
            "name": "memory.create",
            "description": "Cria uma nova memória no Memory Core. Requer aprovação do usuário.",
            "parameters": {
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
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "memory.update",
            "description": "Atualiza campos de uma memória existente pelo seu ID. Requer aprovação do usuário.",
            "parameters": {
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
                    "state": {
                        "type": "string",
                        "enum": ["candidate", "approved", "deprecated", "excluded"],
                        "description": "Novo estado da memória.",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "memory.delete",
            "description": "Exclui (marca como obsoleta) uma memória pelo seu ID. Requer aprovação do usuário.",
            "parameters": {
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
        },
    },
    {
        "type": "function",
        "function": {
            "name": "system.info",
            "description": "Retorna informações básicas do sistema e do backend AINEX.",
            "parameters": {
                "type": "object",
                "additionalProperties": False,
                "properties": {},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "file.read",
            "description": "Lê o conteúdo de um arquivo de texto dentro do diretório de dados do AINEX. Requer aprovação do usuário.",
            "parameters": {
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
        },
    },
    {
        "type": "function",
        "function": {
            "name": "file.write",
            "description": "Escreve conteúdo em um arquivo de texto dentro do diretório de dados do AINEX. Requer aprovação do usuário.",
            "parameters": {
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
        },
    },
]


def _build_system_prompt(memory_context: str | None) -> str:
    system_content = (
        "Você é a AINEX NEXUS, uma assistente pessoal. "
        "Converse naturalmente em português brasileiro, com respostas claras e "
        "objetivas. Não afirme ter executado ações ou acessado dados que não "
        "recebeu.\n\n"
        "Você tem acesso às seguintes ferramentas (chame-as quando o usuário solicitar):\n"
        "- memory.search: pesquisa texto no Memory Core autorizado. "
        "Use quando o usuário perguntar sobre algo armazenado na memória "
        "(ex: 'o que eu disse antes?', 'lembre de', 'minhas anotações', 'conversa anterior').\n"
        "- memory.read: lê uma memória específica pelo ID.\n"
        "- memory.create: cria uma nova memória (requer aprovação do usuário).\n"
        "- memory.update: atualiza uma memória existente (requer aprovação do usuário).\n"
        "- memory.delete: exclui uma memória pelo ID (requer aprovação do usuário).\n"
        "- system.info: retorna informações básicas do sistema e do backend.\n"
        "- file.read: lê o conteúdo de um arquivo no diretório de dados (requer aprovação do usuário).\n"
        "- file.write: escreve conteúdo em um arquivo no diretório de dados (requer aprovação do usuário).\n\n"
        "EXEMPLOS DE USO DAS FERRAMENTAS:\n"
        "Usuário: 'O que eu anotei sobre o projeto AINEX antes?'\n"
        "Você: chama memory.search(query='projeto AINEX')\n\n"
        "Usuário: 'Leia a memória com ID abc-123'\n"
        "Você: chama memory.read(memory_id='abc-123')\n\n"
        "Usuário: 'Salve que eu prefiro reuniões pela manhã'\n"
        "Você: chama memory.create(content='prefere reuniões pela manhã', category='personal')\n"
        "       (informe ao usuário que a ação precisa ser aprovada antes de ser executada)\n\n"
        "Usuário: 'Quais informações do sistema?'\n"
        "Você: chama system.info()\n\n"
        "Usuário: 'Leia o arquivo notas.txt'\n"
        "Você: chama file.read(path='notas.txt')\n"
        "       (informe ao usuário que a ação precisa ser aprovada antes de ser executada)\n\n"
        "Sempre que uma ferramenta exigir aprovação, informe ao usuário que a ação precisa ser aprovada antes de ser executada.\n"
        "Não chame ferramentas se o usuário apenas quiser conversar sem solicitar uma ação específica."
    )
    if memory_context:
        system_content += "\n\nContexto de memória já recuperado:\n" + memory_context
    return system_content


# Mapeia capability_id para (resource, operation) usados pelo AgentRuntime.
_TOOL_RESOURCE_OPERATION = {
    "memory.search": ("memory", "search"),
    "memory.read": ("memory", "read"),
    "memory.create": ("memory", "create"),
    "memory.update": ("memory", "update"),
    "memory.delete": ("memory", "delete"),
    "system.info": ("system", "info"),
    "file.read": ("file", "read"),
    "file.write": ("file", "write"),
}


async def _execute_tool_call(
    tool_name: str,
    tool_arguments: dict[str, Any],
    requester: str = "ainex.local",
) -> dict[str, Any]:
    """Executa uma chamada de ferramenta via AgentRuntime."""
    (
        _governance_store,
        _capability_registry,
        _permission_engine,
        _approval_engine,
        _audit_engine,
        agent_runtime,
    ) = _get_governance()

    resource, operation = _TOOL_RESOURCE_OPERATION.get(tool_name, ("memory", "search"))
    context = ExecutionContext(requester=requester, scope="*")
    result = await agent_runtime.execute(
        capability_id=tool_name,
        resource=resource,
        operation=operation,
        parameters=tool_arguments,
        context=context,
    )
    return result.value or {}


@app.post("/chat/text")
async def chat_text(payload: TextChatRequest):
    """Endpoint de chat por texto: recebe uma mensagem, responde via LLM com suporte
    a actions agenticas (function calling) e (opcional) TTS.

    Retorna tempos por estágio (llm_ms, tts_ms, total_ms) para medição de latência.
    O TTS é opcional e não bloqueia o retorno do texto.
    """
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=503, detail="O provedor NVIDIA não está configurado."
        )

    user_text = payload.text.strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="O texto não pode estar vazio.")

    t0_total = time.monotonic()

    # Contexto de memória baseado na mensagem do usuário (para o system prompt)
    memory_context = await asyncio.to_thread(
        build_memory_context, user_message=user_text, limit=5
    )
    system_content = _build_system_prompt(memory_context)

    # Chamada ao LLM Nemotron com suporte a function calling
    t0_llm = time.monotonic()
    try:
        client = _get_llm_client()
        completion = await client.chat.completions.create(
            model=NEMOTRON_MODEL,
            messages=[
                {"role": "system", "content": system_content},
                {"role": "user", "content": user_text},
            ],
            temperature=0.6,
            max_tokens=128,
            tools=TOOLS_SCHEMA,
            tool_choice="auto",
        )
        message = completion.choices[0].message
    except Exception as exc:
        logger.warning("Falha no provedor de linguagem (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=502, detail="Falha ao gerar resposta no provedor de linguagem."
        ) from exc
    llm_ms = (time.monotonic() - t0_llm) * 1000

    # Se o LLM solicitou chamada de ferramenta, executa via AgentRuntime
    tool_calls = getattr(message, "tool_calls", None) or []
    tool_results = []
    if tool_calls:
        for tc in tool_calls:
            fn = tc.function
            name = fn.name
            try:
                args = json.loads(fn.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            try:
                value = await _execute_tool_call(name, args)
                tool_results.append({"name": name, "result": value})
            except Exception as exc:  # noqa: BLE001 — falha de tool não bloqueia o chat
                logger.warning("Falha na execução da ferramenta %s (%s)", name, type(exc).__name__)
                tool_results.append({"name": name, "error": str(exc)})

        # Se houve tool calls, envia os resultados de volta ao LLM para resposta final
        if tool_results:
            t0_llm2 = time.monotonic()
            try:
                follow_up_messages = [
                    {"role": "system", "content": system_content},
                    {"role": "user", "content": user_text},
                    message,
                    {
                        "role": "tool",
                        "content": json.dumps(tool_results, ensure_ascii=False),
                    },
                ]
                completion2 = await client.chat.completions.create(
                    model=NEMOTRON_MODEL,
                    messages=follow_up_messages,
                    temperature=0.6,
                    max_tokens=128,
                )
                reply_text = completion2.choices[0].message.content or ""
                llm_ms2 = (time.monotonic() - t0_llm2) * 1000
                llm_ms += llm_ms2  # soma o tempo da segunda chamada
            except Exception as exc:
                logger.warning("Falha na segunda chamada ao LLM (%s)", type(exc).__name__)
                reply_text = message.content or ""
    else:
        reply_text = message.content or ""

    # Geração de áudio TTS (opcional, não bloqueante para o texto)
    tts_ms: float | None = None
    audio_base64: str | None = None
    if payload.tts:
        t0_tts = time.monotonic()
        audio_base64 = await _generate_tts_audio(reply_text, api_key, payload.voice)
        tts_ms = (time.monotonic() - t0_tts) * 1000

    total_ms = (time.monotonic() - t0_total) * 1000

    return {
        "text": reply_text,
        "audio_base64": audio_base64,
        "language": "pt-BR",
        "llm_ms": round(llm_ms, 1),
        "tts_ms": round(tts_ms, 1) if tts_ms is not None else None,
        "total_ms": round(total_ms, 1),
        "tools_called": [t["name"] for t in tool_results] if tool_results else None,
    }


# ── Endpoints de aprovação de capacidades agenticas ──────────────────────
class ApprovalDecideRequest(BaseModel):
    approved: bool = Field(..., description="Se true, aprova; se false, rejeita.")
    decided_by: str = Field(..., min_length=1, max_length=120, description="Quem está decidindo.")


@app.get("/approvals/pending")
async def list_pending_approvals():
    """Lista solicitações de aprovação pendentes."""
    store = _get_governance()[0]
    rows = store.execute(
        "SELECT * FROM approval_requests WHERE status = 'pending' AND expires_at > ? "
        "ORDER BY created_at DESC",
        (datetime.now(UTC).isoformat(),),
    ).fetchall()
    return [
        {
            "id": row["id"],
            "execution_id": row["execution_id"],
            "requester": row["requester"],
            "capability_id": row["capability_id"],
            "resource": row["resource"],
            "operation": row["operation"],
            "scope": row["scope"],
            "parameters": json.loads(row["parameters_json"]),
            "created_at": row["created_at"],
            "expires_at": row["expires_at"],
        }
        for row in rows
    ]


@app.post("/approvals/{approval_id}/decide")
async def decide_approval(approval_id: str, payload: ApprovalDecideRequest):
    """Aprova ou rejeita uma solicitação de aprovação pendente."""
    _, _, _, approval_engine, _, _ = _get_governance()
    try:
        request = approval_engine.decide(
            approval_id,
            approved=payload.approved,
            decided_by=payload.decided_by,
        )
        return {
            "id": request.id,
            "status": request.status,
            "decided_at": request.decided_at.isoformat() if request.decided_at else None,
            "decided_by": request.decided_by,
        }
    except ApprovalError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ── Endpoints de gestão de capacidades e permissões ──────────────────────
class GrantPermissionRequest(BaseModel):
    subject: str = Field(..., min_length=1, max_length=120, description="Sujeito da permissão.")
    capability_id: str = Field(..., min_length=1, description="ID da capacidade.")
    resource: str = Field(..., min_length=1, description="Recurso.")
    operation: str = Field(..., min_length=1, description="Operação.")
    scope: str = Field(default="*", max_length=200, description="Escopo.")
    level: str = Field(default="read", description="Nível de risco: read, reversible, sensitive, destructive.")
    expires_at: str | None = Field(default=None, description="Expiração ISO 8601 (opcional).")


class RevokePermissionRequest(BaseModel):
    grant_id: str = Field(..., min_length=1, description="ID da concessão a ser revogada.")


@app.get("/capabilities")
async def list_capabilities():
    """Lista todas as capabilities registradas no AgentRuntime."""
    _, registry, _, _, _, _ = _get_governance()
    caps = registry.list()
    return [
        {
            "id": c.id,
            "name": c.name,
            "description": c.description,
            "category": c.category,
            "resources": c.resources,
            "operations": c.operations,
            "risk": c.risk,
            "requires_approval": c.requires_approval,
            "timeout_seconds": c.timeout_seconds,
            "enabled": c.enabled,
        }
        for c in caps
    ]


@app.get("/permissions")
async def list_permissions():
    """Lista todas as permissões ativas no Governance Store."""
    store, _, _, _, _, _ = _get_governance()
    rows = store.execute(
        "SELECT * FROM permission_grants WHERE enabled = 1 ORDER BY created_at DESC"
    ).fetchall()
    return [
        {
            "id": row["id"],
            "subject": row["subject"],
            "capability_id": row["capability_id"],
            "resource": row["resource"],
            "operation": row["operation"],
            "scope": row["scope"],
            "level": row["level"],
            "enabled": bool(row["enabled"]),
            "expires_at": row["expires_at"],
            "created_at": row["created_at"],
            "revoked_at": row["revoked_at"],
        }
        for row in rows
    ]


@app.post("/permissions/grant")
async def grant_permission(payload: GrantPermissionRequest):
    """Concede uma permissão para um sujeito executar uma capability."""
    _, _, permission_engine, _, _, _ = _get_governance()
    try:
        from ..governance.models import RiskLevel

        level = RiskLevel(payload.level.lower())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Nível de risco inválido: {payload.level}")
    try:
        grant = permission_engine.grant(
            subject=payload.subject,
            capability_id=payload.capability_id,
            resource=payload.resource,
            operation=payload.operation,
            scope=payload.scope,
            level=level,
            expires_at=None,
        )
        return {
            "id": grant.id,
            "subject": grant.subject,
            "capability_id": grant.capability_id,
            "resource": grant.resource,
            "operation": grant.operation,
            "scope": grant.scope,
            "level": grant.level.value,
            "enabled": grant.enabled,
            "created_at": grant.created_at.isoformat(),
        }
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/permissions/revoke")
async def revoke_permission(payload: RevokePermissionRequest):
    """Revoga uma permissão pelo seu ID."""
    _, _, permission_engine, _, _, _ = _get_governance()
    try:
        revoked = permission_engine.revoke(payload.grant_id)
        if not revoked:
            raise HTTPException(status_code=404, detail="Permissão não encontrada ou já revogada.")
        return {"revoked": True, "grant_id": payload.grant_id}
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _run_server() -> None:
    """Inicia o FastAPI como servidor local (modo sidecar do Tauri)."""
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=7860, log_level="info")


if __name__ == "__main__":
    if not os.getenv("NVIDIA_API_KEY"):
        raise SystemExit("NVIDIA_API_KEY is unavailable; its value is not displayed.")
    _run_server()
