"""AINEX LOCAL voice backend — Pipecat + NVIDIA + FastAPI.

Exposes:
  - GET /health — service health and provider configuration status
  - POST /chat/text — text chat with LLM + optional TTS
  - /memories/* — Memory Core CRUD, backup, restore, search
  - WebRTC transport for voice (Pipecat pipeline)

NVIDIA_API_KEY is never exposed to the frontend and never logged.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import io
import ipaddress
import json
import logging
import os
import sys
import time
import uuid
import wave
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import riva.client
import riva.client.proto.riva_audio_pb2 as raudio
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import Counter, Gauge, Histogram, generate_latest
from starlette.responses import PlainTextResponse

try:
    import jiwer
except ImportError:  # pragma: no cover — jiwer opcional, instalado com extra voice
    jiwer = None  # type: ignore[assignment]

try:
    import numpy as np
    from faster_whisper import WhisperModel
except (
    ImportError
):  # pragma: no cover — faster-whisper opcional, instalado com extra voice
    WhisperModel = None  # type: ignore[assignment]
    np = None  # type: ignore[assignment]
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import (
    AudioRawFrame,
    InputAudioRawFrame,
    LLMContextFrame,
    LLMTextFrame,
    TranscriptionFrame,
    TTSStartedFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.frame_processor import FrameProcessor
from pipecat.processors.frameworks.rtvi import RTVIObserver, RTVIProcessor
from pipecat.runner.run import main
from pipecat.runner.utils import create_transport
from pipecat.services.nvidia.llm import NvidiaLLMService
from pipecat.services.nvidia.stt import NvidiaSTTService
from pipecat.services.nvidia.tts import NvidiaTTSService, NvidiaTTSSettings
from pipecat.transcriptions.language import Language
from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.connection import SmallWebRTCConnection
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport
from pipecat.turns.user_start.vad_user_turn_start_strategy import (
    VADUserTurnStartStrategy,
)
from pipecat.turns.user_stop.speech_timeout_user_turn_stop_strategy import (
    SpeechTimeoutUserTurnStopStrategy,
)
from pipecat.turns.user_turn_strategies import UserTurnStrategies
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

# AINEX LOCAL frontend is served by Tauri; no static mount needed here.
# The Tauri app serves the frontend directly.

# Memory Core integration
sys.path.insert(0, str(Path(__file__).resolve().parent))

from .memory_api import build_memory_context
from .memory_api import router as memory_router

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

# ── Challenge-response para auth mútua inter-processo (gap P2) ──────────

_challenge_nonces: dict[str, float] = {}
_CHALLENGE_TTL_SEC = 300  # 5 minutos

# Rotas que usam proxy do Tauri com token de sessão — isentas de challenge-response
_AUTH_CHALLENGE_EXEMPT_PATHS = (
    "/memories",
    "/chat/text",
    "/rtvi/signal",
    "/auth/challenge",
)


@app.get("/auth/challenge")
async def auth_challenge():
    """Gera um nonce para challenge-response de autenticação mútua."""
    nonce = uuid.uuid4().hex
    _challenge_nonces[nonce] = time.monotonic()
    # Limpar nonces expirados
    now = time.monotonic()
    expired = [k for k, v in _challenge_nonces.items() if now - v > _CHALLENGE_TTL_SEC]
    for k in expired:
        del _challenge_nonces[k]
    return {"nonce": nonce, "ttl_sec": _CHALLENGE_TTL_SEC}


def _is_exempt_path(path: str) -> bool:
    return any(path.startswith(p) for p in _AUTH_CHALLENGE_EXEMPT_PATHS)


def _verify_challenge_response(nonce: str, response: str, session_token: str) -> bool:
    """Verifica HMAC-SHA256(nonce, session_token) == response."""
    if nonce not in _challenge_nonces:
        return False
    expected = hmac.new(
        session_token.encode("utf-8"),
        nonce.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(response, expected)


@app.middleware("http")
async def mutual_auth_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Exige challenge-response para mutações em rotas não-proxied."""
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and not _is_exempt_path(
        request.url.path
    ):
        nonce = request.headers.get("X-Ainex-Challenge-Nonce", "")
        response = request.headers.get("X-Ainex-Challenge-Response", "")
        session_token = request.headers.get("X-Ainex-Session", "")

        if not nonce or not response or not session_token:
            return JSONResponse(
                status_code=401,
                content={"detail": "Challenge-response obrigatório para mutações."},
            )
        if not _verify_challenge_response(nonce, response, session_token):
            VOICE_ERRORS_TOTAL.labels(stage="auth").inc()
            return JSONResponse(
                status_code=401,
                content={"detail": "Challenge-response inválido ou expirado."},
            )
    return await call_next(request)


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
    ("NVIDIA_API_KEY", "NVIDIA_API_KEY"),
    ("AINEX_SESSION_TOKEN", "AINEX_SESSION_TOKEN"),
    ("Authorization", "Authorization"),
    ("Bearer ", "Bearer "),
    ("sk-", "sk-"),
]


def _sanitize_log_message(message: str) -> str:
    """Remove possíveis secrets de mensagens de log."""
    sanitized = message
    for pattern in _SECRET_PATTERNS:
        sanitized = sanitized.replace(pattern, "[REDACTED]")
    return sanitized


class _SanitizingLoggerAdapter(logging.LoggerAdapter):
    def process(self, msg, kwargs):
        return _sanitize_log_message(msg), kwargs


_base_logger = logging.getLogger("ainex.bot")
_base_logger.handlers = [_handler]
_base_logger.setLevel(logging.INFO)
_base_logger.propagate = False
logger = _SanitizingLoggerAdapter(_base_logger, {})

# ── Métricas Prometheus ─────────────────────────────────────────────────

VOICE_TURNS_TOTAL = Counter(
    "ainex_voice_turns_total",
    "Total de turnos de voz processados",
)
VOICE_ERRORS_TOTAL = Counter(
    "ainex_voice_errors_total",
    "Total de erros no pipeline de voz",
    ["stage"],
)
VOICE_ASR_LATENCY_MS = Histogram(
    "ainex_voice_asr_latency_ms",
    "Latência de ASR por turno (ms)",
    buckets=(50, 100, 200, 300, 500, 750, 1000, 1500, 2000),
)
VOICE_LLM_LATENCY_MS = Histogram(
    "ainex_voice_llm_latency_ms",
    "Latência de LLM por turno (ms)",
    buckets=(100, 250, 500, 750, 1000, 1500, 2000, 3000, 5000),
)
VOICE_TTS_LATENCY_MS = Histogram(
    "ainex_voice_tts_latency_ms",
    "Latência de TTS por turno (ms)",
    buckets=(50, 100, 200, 300, 500, 750, 1000, 1500, 2000),
)
VOICE_E2E_LATENCY_MS = Histogram(
    "ainex_voice_e2e_latency_ms",
    "Latência end-to-end por turno (ms)",
    buckets=(200, 500, 750, 1000, 1500, 2000, 3000, 5000),
)
VOICE_STT_WER = Gauge(
    "ainex_voice_stt_wer",
    "Word Error Rate do STT (último turno)",
)
VOICE_TTS_MOS = Gauge(
    "ainex_voice_tts_mos",
    "MOS estimado do TTS (último turno)",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(LOCAL_ALLOWED_ORIGINS),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


# ── Rate limiting adaptativo por sessão/IP ──────────────────────────────

_RATE_LIMIT_WINDOW_SEC = 60
_RATE_LIMIT_MAX_REQUESTS = 60  # requests por janela de 60s por session token

_rate_limit_state: dict[str, deque[float]] = defaultdict(deque)


def _check_rate_limit(identifier: str) -> bool:
    """Retorna True se a requisição deve ser permitida."""
    now = time.monotonic()
    window = _rate_limit_state[identifier]
    # Remover timestamps fora da janela
    while window and window[0] < now - _RATE_LIMIT_WINDOW_SEC:
        window.popleft()
    if len(window) >= _RATE_LIMIT_MAX_REQUESTS:
        return False
    window.append(now)
    return True


@app.middleware("http")
async def rate_limit_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Rate limiting adaptativo baseado no token de sessão ou IP do cliente."""
    client_host = request.client.host if request.client else "unknown"
    session_token = request.headers.get("x-ainex-session", client_host)
    identifier = session_token if session_token else client_host

    if not _check_rate_limit(identifier):
        return JSONResponse(
            status_code=429,
            content={"detail": "Muitas requisições. Tente novamente mais tarde."},
            headers={"Retry-After": str(_RATE_LIMIT_WINDOW_SEC)},
        )
    return await call_next(request)


@app.middleware("http")
async def require_session_token(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Require the launch-scoped token provisioned by the Tauri host."""
    # Modo desenvolvimento: AINEX_DEV=1 desabilita validação de token
    if os.getenv("AINEX_DEV") == "1":
        return await call_next(request)

    expected = os.getenv("AINEX_SESSION_TOKEN")
    if not expected:
        return JSONResponse(
            status_code=503,
            content={"detail": "A sessão segura do desktop não foi provisionada."},
        )
    supplied = request.headers.get("x-ainex-session", "")
    if not supplied or not hmac.compare_digest(supplied, expected):
        return JSONResponse(status_code=401, content={"detail": "Sessão inválida."})
    return await call_next(request)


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


class MemoryContextProcessor(FrameProcessor):
    """Injeta contexto de memória baseado na transcrição do usuário antes do LLM.

    Intercepta LLMContextFrame contendo a mensagem do usuário, chama
    build_memory_context com o texto real e insere uma mensagem do sistema
    com o contexto recuperado antes que o frame chegue ao LLM.
    """

    def __init__(self, limit: int = 5):
        super().__init__()
        self._limit = limit
        self._base_system: str | None = None

    def set_base_system(self, content: str):
        self._base_system = content

    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        if isinstance(frame, LLMContextFrame) and self._base_system is not None:
            # Extrair a última mensagem do usuário do contexto
            user_text = ""
            for msg in reversed(frame.context.get_messages()):
                if msg.get("role") == "user":
                    user_text = msg.get("content", "") or ""
                    break

            memory_context = await asyncio.to_thread(
                build_memory_context,
                user_message=user_text,
                limit=self._limit,
            )
            messages = [
                message
                for message in frame.context.get_messages()
                if message.get("role") != "system"
            ]
            messages.insert(0, {"role": "system", "content": self._base_system})
            if memory_context:
                messages.insert(1, {"role": "system", "content": memory_context})
            new_context = LLMContext(messages=messages)
            await self.push_frame(LLMContextFrame(context=new_context))
        else:
            await self.push_frame(frame, direction)


# ── Latência por etapa (instrumentação backend) ─────────────────────────


class _LatencyState:
    """Estado compartilhado de medição de latência entre estágios do pipeline."""

    def __init__(self):
        self.turn_id: str | None = None
        self.audio_input_time: float | None = None
        self.transcription_time: float | None = None
        self.llm_first_token_time: float | None = None
        self.tts_start_time: float | None = None
        self.first_audio_time: float | None = None

    def reset(self):
        self.turn_id = uuid.uuid4().hex[:8]
        self.audio_input_time = None
        self.transcription_time = None
        self.llm_first_token_time = None
        self.tts_start_time = None
        self.first_audio_time = None

    def start_turn(self, transcription_time: float):
        audio_input_time = self.audio_input_time
        previous_turn_id = self.turn_id
        self.reset()
        self.turn_id = (
            previous_turn_id if previous_turn_id is not None else self.turn_id
        )
        self.audio_input_time = audio_input_time
        self.transcription_time = transcription_time


# ── Flight Recorder — registro circular dos últimos 10 turnos de voz ──────


@dataclass
class TurnRecord:
    """Registro de um único turno de voz capturado pelo Flight Recorder."""

    turn_id: str
    started_at: float
    audio_input_ms: float | None = None
    asr_ms: float | None = None
    llm_first_token_ms: float | None = None
    tts_start_ms: float | None = None
    first_audio_ms: float | None = None
    llm_to_audio_ms: float | None = None
    e2e_backend_ms: float | None = None
    turn_total_ms: float | None = None
    wer: float | None = None
    mos_estimated: float | None = None
    status: str = "in_progress"  # in_progress | completed | error | timeout


class FlightRecorder:
    """Registro circular dos últimos N turnos de voz com métricas de latência.

    Mantém um buffer fixo (default 10) substituindo o mais antigo quando cheio.
    Cada entrada captura métricas por estágio (ASR, LLM, TTS, E2E) e o estado
    final do turno. Destinado a depuração, regressão de áudio e emissão de
    evidências do Gate de Voz (E1–E4).
    """

    def __init__(self, max_turns: int = 10):
        self.max_turns = max_turns
        self._turns: deque[TurnRecord] = deque(maxlen=max_turns)
        self._by_id: dict[str, TurnRecord] = {}

    def start_turn(self, turn_id: str, started_at: float | None = None) -> TurnRecord:
        record = TurnRecord(
            turn_id=turn_id,
            started_at=started_at if started_at is not None else time.monotonic(),
        )
        self._turns.append(record)
        self._by_id[turn_id] = record
        return record

    def update(self, turn_id: str, **kwargs: Any) -> None:
        record = self._by_id.get(turn_id)
        if record is None:
            return
        for key, value in kwargs.items():
            if hasattr(record, key):
                object.__setattr__(record, key, value)

    def finish_turn(
        self,
        turn_id: str,
        *,
        status: str = "completed",
        e2e_backend_ms: float | None = None,
        turn_total_ms: float | None = None,
    ) -> None:
        record = self._by_id.get(turn_id)
        if record is None:
            return
        object.__setattr__(record, "status", status)
        if e2e_backend_ms is not None:
            object.__setattr__(record, "e2e_backend_ms", e2e_backend_ms)
        if turn_total_ms is not None:
            object.__setattr__(record, "turn_total_ms", turn_total_ms)

    def get(self, turn_id: str) -> TurnRecord | None:
        return self._by_id.get(turn_id)

    def last(self, count: int | None = None) -> list[TurnRecord]:
        items = list(self._turns)
        if count is not None:
            items = items[-count:]
        return items

    def summary(self) -> dict[str, Any]:
        items = list(self._turns)
        if not items:
            return {"turns": 0, "records": []}
        completed = [r for r in items if r.status == "completed"]
        e2e_values = [
            r.e2e_backend_ms for r in completed if r.e2e_backend_ms is not None
        ]
        total_values = [
            r.turn_total_ms for r in completed if r.turn_total_ms is not None
        ]

        def pct(values: list[float], p: float) -> float:
            if not values:
                return 0.0
            ordered = sorted(values)
            k = (len(ordered) - 1) * p / 100
            f = int(k)
            c = min(f + 1, len(ordered) - 1)
            if f == c:
                return ordered[f]
            d = k - f
            return ordered[f] * (1 - d) + ordered[c] * d

        return {
            "turns": len(items),
            "completed": len(completed),
            "errors": len([r for r in items if r.status == "error"]),
            "timeouts": len([r for r in items if r.status == "timeout"]),
            "e2e_backend_ms": {
                "p50": round(pct(e2e_values, 50), 1),
                "p95": round(pct(e2e_values, 95), 1),
                "max": round(max(e2e_values), 1) if e2e_values else 0.0,
            }
            if e2e_values
            else None,
            "turn_total_ms": {
                "p50": round(pct(total_values, 50), 1),
                "p95": round(pct(total_values, 95), 1),
                "max": round(max(total_values), 1) if total_values else 0.0,
            }
            if total_values
            else None,
            "records": [
                {
                    "turn_id": r.turn_id,
                    "status": r.status,
                    "asr_ms": r.asr_ms,
                    "llm_first_token_ms": r.llm_first_token_ms,
                    "tts_start_ms": r.tts_start_ms,
                    "first_audio_ms": r.first_audio_ms,
                    "e2e_backend_ms": r.e2e_backend_ms,
                    "turn_total_ms": r.turn_total_ms,
                    "wer": r.wer,
                    "mos_estimated": r.mos_estimated,
                }
                for r in items
            ],
        }


# Instância singleton do Flight Recorder (10 turnos)
flight_recorder = FlightRecorder(max_turns=10)


def _estimate_mos(tts_latency_ms: float) -> float:
    """Estima MOS (Mean Opinion Score) baseado na latência de TTS.

    Heurística simples: latência baixa → MOS alto, latência alta → MOS baixo.
    Valores de referência: < 200ms ≈ 4.5, 200-500ms ≈ 4.0, > 1000ms ≈ 3.0.
    """
    if tts_latency_ms <= 200:
        return 4.5
    if tts_latency_ms <= 500:
        return 4.0
    if tts_latency_ms <= 1000:
        return 3.5
    return 3.0


class LatencyProcessor(FrameProcessor):
    """Mede latência por estágio (ASR → LLM → TTS) e envia via RTVI para o frontend.

    Cada instância fica posicionada em um ponto do pipeline e captura os frames
    relevantes para calcular o tempo gasto em cada estágio. Todas as instâncias
    compartilham o mesmo _LatencyState para correlação de tempos entre estágios.
    """

    def __init__(
        self,
        rtvi: RTVIProcessor,
        state: _LatencyState,
        stage: str,
        recorder: FlightRecorder | None = None,
    ):
        super().__init__()
        self._rtvi = rtvi
        self._state = state
        self._stage = stage  # "input" | "stt" | "llm" | "tts"
        self._recorder = recorder or flight_recorder

    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        now = time.monotonic()

        if self._stage == "input":
            if isinstance(frame, InputAudioRawFrame) and (
                self._state.audio_input_time is None
                or self._state.transcription_time is not None
                or self._state.first_audio_time is not None
            ):
                self._state.reset()
                self._state.audio_input_time = now
                self._recorder.start_turn(self._state.turn_id, started_at=now)
                self._recorder.update(
                    self._state.turn_id,
                    audio_input_ms=0.0,
                )

        elif self._stage == "stt":
            if isinstance(frame, TranscriptionFrame) and frame.finalized:
                if self._state.audio_input_time is not None:
                    asr_ms = (now - self._state.audio_input_time) * 1000
                    await self._send(
                        "asr-latency-ms",
                        asr_ms,
                    )
                    VOICE_ASR_LATENCY_MS.observe(asr_ms)
                    VOICE_TURNS_TOTAL.inc()
                    self._recorder.update(self._state.turn_id, asr_ms=asr_ms)
                # WER: comparar transcrição com referência (quando disponível via RTVI)
                if jiwer is not None and frame.text:
                    ref = getattr(frame, "_wer_reference", None)
                    if ref:
                        wer = jiwer.wer(ref, frame.text)
                        VOICE_STT_WER.set(wer)
                        await self._send("stt-wer", wer * 100)
                        self._recorder.update(self._state.turn_id, wer=wer)
                self._state.start_turn(now)

        elif self._stage == "llm":
            if (
                isinstance(frame, LLMTextFrame)
                and self._state.llm_first_token_time is None
            ):
                self._state.llm_first_token_time = now
                if self._state.transcription_time is not None:
                    llm_ms = (now - self._state.transcription_time) * 1000
                    await self._send("llm-latency-ms", llm_ms)
                    VOICE_LLM_LATENCY_MS.observe(llm_ms)
                    self._recorder.update(
                        self._state.turn_id, llm_first_token_ms=llm_ms
                    )

        elif self._stage == "tts":
            if (
                isinstance(frame, TTSStartedFrame)
                and self._state.tts_start_time is None
            ):
                self._state.tts_start_time = now
                self._recorder.update(
                    self._state.turn_id,
                    tts_start_ms=(now - self._state.audio_input_time) * 1000,
                )
            if (
                isinstance(frame, AudioRawFrame)
                and not isinstance(frame, InputAudioRawFrame)
                and self._state.first_audio_time is None
            ):
                self._state.first_audio_time = now
                tts_ms: float | None = None
                e2e_ms: float | None = None
                if self._state.tts_start_time is not None:
                    tts_ms = (now - self._state.tts_start_time) * 1000
                    await self._send(
                        "tts-latency-ms",
                        tts_ms,
                    )
                    VOICE_TTS_LATENCY_MS.observe(tts_ms)
                    self._recorder.update(
                        self._state.turn_id,
                        first_audio_ms=(now - self._state.audio_input_time) * 1000,
                    )
                if self._state.llm_first_token_time is not None:
                    llm_to_audio = (now - self._state.llm_first_token_time) * 1000
                    await self._send(
                        "llm-to-audio-ms",
                        llm_to_audio,
                    )
                    self._recorder.update(
                        self._state.turn_id, llm_to_audio_ms=llm_to_audio
                    )
                if self._state.transcription_time is not None:
                    e2e_ms = (now - self._state.transcription_time) * 1000
                    await self._send(
                        "e2e-backend-latency-ms",
                        e2e_ms,
                    )
                    VOICE_E2E_LATENCY_MS.observe(e2e_ms)
                    self._recorder.update(self._state.turn_id, e2e_backend_ms=e2e_ms)
                # MOS estimado (heurística simplificada baseada em latência TTS)
                if tts_ms is not None:
                    mos = _estimate_mos(tts_ms)
                    VOICE_TTS_MOS.set(mos)
                    await self._send("tts-mos-estimado", mos)
                    self._recorder.update(self._state.turn_id, mos_estimated=mos)
                turn_total_ms = (now - self._state.audio_input_time) * 1000
                self._recorder.finish_turn(
                    self._state.turn_id,
                    status="completed",
                    e2e_backend_ms=e2e_ms,
                    turn_total_ms=turn_total_ms,
                )

        await self.push_frame(frame, direction)

    async def _send(self, name: str, value_ms: float):
        if self._rtvi:
            await self._rtvi.send_server_message(
                {
                    "type": "latency-metric",
                    "name": name,
                    "value_ms": round(value_ms, 1),
                    "turn_id": self._state.turn_id,
                }
            )


# ── STT gratuito offline — OpenAI Whisper via faster-whisper ─────────────


class WhisperSTTProcessor(FrameProcessor):
    """Transcreve áudio do usuário em texto usando Whisper local (faster-whisper).

    Executa 100% offline, sem chave de API. Recebe InputAudioRawFrame (16 kHz,
    mono, PCM 16-bit), acumula o áudio de um turno e detecta o fim da fala por
    energia (RMS). Quando o silêncio persiste, transcreve o segmento acumulado
    e emite TranscriptionFrame para o restante do pipeline (LLM, TTS, latência).

    O modelo padrão é "small" (bom equilíbrio precisão/velocidade para PT-BR).
    Pode ser ajustado via variável AINEX_WHISPER_MODEL (tiny, base, small,
    medium, large-v3).
    """

    def __init__(
        self,
        model_name: str = "small",
        language: str = "pt",
        device: str = "cpu",
        compute_type: str = "int8",
    ):
        super().__init__()
        if WhisperModel is None:
            raise ImportError(
                "faster-whisper não está instalado. Adicione o extra 'voice'."
            )
        self._model_name = model_name
        self._language = language
        self._device = device
        self._compute_type = compute_type
        self._model: WhisperModel | None = None
        self._audio_chunks: list[bytes] = []
        self._sample_rate = 16000
        self._frame_ms = 20  # cada InputAudioRawFrame traz ~20 ms de áudio
        self._silence_frames_max = 25  # ~500 ms de silêncio encerra o turno
        self._min_audio_frames = 15  # ~300 ms mínimo para transcrever
        self._silence_frames = 0
        self._speech_started = False
        self._silence_threshold = 0.015  # RMS abaixo disso é considerado silêncio

    @property
    def model(self) -> WhisperModel:
        if self._model is None:
            self._model = WhisperModel(
                self._model_name,
                device=self._device,
                compute_type=self._compute_type,
            )
        return self._model

    def _pcm16_to_float32(self, data: bytes) -> np.ndarray:
        """Converte PCM 16-bit little-endian para float32 normalizado [-1, 1]."""
        if np is None:
            raise ImportError("numpy não está disponível.")
        arr = np.frombuffer(data, dtype=np.int16).astype(np.float32)
        return arr / 32768.0

    def _rms(self, audio_float: np.ndarray) -> float:
        if len(audio_float) == 0:
            return 0.0
        return float(np.sqrt(np.mean(audio_float * audio_float)))

    async def process_frame(self, frame, direction):
        await super().process_frame(frame, direction)
        if isinstance(frame, InputAudioRawFrame):
            self._audio_chunks.append(frame.audio)
            audio_float = self._pcm16_to_float32(frame.audio)
            rms = self._rms(audio_float)

            if rms > self._silence_threshold:
                self._speech_started = True
                self._silence_frames = 0
            elif self._speech_started:
                self._silence_frames += 1
                if (
                    self._silence_frames >= self._silence_frames_max
                    and len(self._audio_chunks) >= self._min_audio_frames
                ):
                    await self._flush_and_transcribe()
        elif isinstance(frame, TranscriptionFrame):
            # Passa adiante transcrições já finalizadas (não as regeneramos)
            await self.push_frame(frame, direction)
        else:
            await self.push_frame(frame, direction)

    async def _flush_and_transcribe(self) -> None:
        if not self._audio_chunks:
            return
        audio = b"".join(self._audio_chunks)
        self._audio_chunks = []
        self._silence_frames = 0
        self._speech_started = False
        await self._transcribe(audio)

    async def _transcribe(self, pcm16_audio: bytes) -> None:
        if not pcm16_audio:
            return
        try:
            audio_float = await asyncio.to_thread(self._pcm16_to_float32, pcm16_audio)
            if len(audio_float) < self._sample_rate * 0.3:  # menos de 0.3s
                return
            segments, _info = await asyncio.to_thread(
                self.model.transcribe,
                audio_float,
                language=self._language,
                vad_filter=True,
                word_timestamps=False,
            )
            text = " ".join(seg.text.strip() for seg in segments if seg.text.strip())
            if text:
                await self.push_frame(
                    TranscriptionFrame(text=text, finalized=True),
                )
        except Exception as exc:  # noqa: BLE001 — ASR não deve quebrar o pipeline
            logger.warning("Whisper STT falhou (%s)", type(exc).__name__)


@app.get("/metrics")
async def metrics():
    """Exposição de métricas Prometheus para coleta externa."""
    return PlainTextResponse(
        content=generate_latest().decode("utf-8"),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )


@app.get("/flight-recorder")
async def flight_recorder_endpoint():
    """Retorna o resumo do Flight Recorder (últimos 10 turnos de voz com métricas)."""
    return flight_recorder.summary()


@app.get("/flight-recorder/{turn_id}")
async def flight_recorder_turn(turn_id: str):
    """Retorna o registro de um turno específico do Flight Recorder."""
    record = flight_recorder.get(turn_id)
    if record is None:
        raise HTTPException(
            status_code=404, detail="Turno não encontrado no Flight Recorder"
        )
    return {
        "turn_id": record.turn_id,
        "status": record.status,
        "started_at": record.started_at,
        "audio_input_ms": record.audio_input_ms,
        "asr_ms": record.asr_ms,
        "llm_first_token_ms": record.llm_first_token_ms,
        "tts_start_ms": record.tts_start_ms,
        "first_audio_ms": record.first_audio_ms,
        "llm_to_audio_ms": record.llm_to_audio_ms,
        "e2e_backend_ms": record.e2e_backend_ms,
        "turn_total_ms": record.turn_total_ms,
        "wer": record.wer,
        "mos_estimated": record.mos_estimated,
    }


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "language": "pt-BR",
        "asr": (
            "NVIDIA Parakeet 1.1B RNNT Multilingual"
            if os.getenv("AINEX_STT_PROVIDER", "whisper").lower() == "nvidia"
            else f"Whisper {os.getenv('AINEX_WHISPER_MODEL', 'small')} (faster-whisper)"
        ),
        "llm": NEMOTRON_MODEL,
        "tts": "Magpie TTS Multilingual",
        "voice": MAGPIE_VOICE_ID,
        "transport": "WebRTC",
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


def _generate_tts_audio_sync(text: str, api_key: str) -> str | None:
    """Gera áudio TTS via NVIDIA Magpie e retorna base64 (WAV) ou None."""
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
            voice_name=MAGPIE_VOICE_ID,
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


async def _generate_tts_audio(text: str, api_key: str) -> str | None:
    return await asyncio.to_thread(_generate_tts_audio_sync, text, api_key)


class TextChatRequest(BaseModel):
    text: str = Field(..., max_length=4000)


@app.post("/chat/text")
async def chat_text(payload: TextChatRequest):
    """Endpoint de chat por texto: recebe uma mensagem, responde via LLM e (opcional) TTS."""
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=503, detail="O provedor NVIDIA não está configurado."
        )

    user_text = payload.text.strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="O texto não pode estar vazio.")

    # Contexto de memória baseado na mensagem do usuário
    memory_context = await asyncio.to_thread(
        build_memory_context, user_message=user_text, limit=5
    )
    system_content = (
        "Você é a AINEX NEXUS, uma assistente pessoal. "
        "Converse naturalmente em português brasileiro, com respostas claras e "
        "objetivas. Não afirme ter executado ações ou acessado dados que não "
        "recebeu."
    )
    if memory_context:
        system_content += "\n\n" + memory_context

    # Chamada ao LLM Nemotron via API OpenAI-compatible da NVIDIA NIM
    try:
        client = _get_llm_client()
        completion = await client.chat.completions.create(
            model=NEMOTRON_MODEL,
            messages=[
                {"role": "system", "content": system_content},
                {"role": "user", "content": user_text},
            ],
            temperature=0.6,
            max_tokens=256,
        )
        reply_text = completion.choices[0].message.content or ""
    except Exception as exc:
        logger.warning("Falha no provedor de linguagem (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=502, detail="Falha ao gerar resposta no provedor de linguagem."
        ) from exc

    # Geração de áudio TTS (não bloqueante para o texto)
    audio_base64 = await _generate_tts_audio(reply_text, api_key)

    return {
        "text": reply_text,
        "audio_base64": audio_base64,
        "language": "pt-BR",
    }


# ── Sinalização WebRTC para o frontend (RTVI/Pipecat) ───────────────────

_webrtc_connections: dict[str, SmallWebRTCConnection] = {}
_webrtc_tasks: set[asyncio.Task[None]] = set()
_webrtc_tasks_by_pc: dict[str, asyncio.Task[None]] = {}


def _voice_task_done(task: asyncio.Task[None]) -> None:
    """Keep pipeline failures observable instead of silently losing the voice turn."""
    _webrtc_tasks.discard(task)
    if task.cancelled():
        return
    error = task.exception()
    if error is not None:
        logger.error(
            "Voice pipeline stopped unexpectedly",
            exc_info=(type(error), error, error.__traceback__),
        )


class SignalRequest(BaseModel):
    sdp: str
    type: str  # "offer" | "answer"
    pc_id: str | None = None


class SignalResponse(BaseModel):
    sdp: str
    type: str
    pc_id: str


@app.post("/rtvi/signal", response_model=SignalResponse)
async def rtv_signal(payload: SignalRequest):
    """Troca SDP offer/answer para estabelecer WebRTC com o pipeline Pipecat."""
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=503, detail="O provedor NVIDIA não está configurado."
        )

    conn = _webrtc_connections.get(payload.pc_id) if payload.pc_id else None
    if conn is not None:
        await conn.renegotiate(sdp=payload.sdp, type=payload.type)
        answer = conn.get_answer()
        if not answer:
            raise HTTPException(status_code=500, detail="Falha ao renegociar WebRTC.")
        return SignalResponse(
            sdp=answer["sdp"], type=answer["type"], pc_id=answer["pc_id"]
        )

    conn = SmallWebRTCConnection()
    await conn.initialize(sdp=payload.sdp, type=payload.type)
    answer = conn.get_answer()
    if not answer:
        raise HTTPException(status_code=500, detail="Falha ao gerar answer WebRTC.")

    pc_id = answer["pc_id"]
    _webrtc_connections[pc_id] = conn

    transport = SmallWebRTCTransport(
        webrtc_connection=conn,
        params=TransportParams(
            audio_in_enabled=True,
            audio_in_sample_rate=16000,
            audio_out_enabled=True,
            audio_out_sample_rate=24000,
        ),
    )

    @conn.event_handler("closed")
    async def on_closed(_connection):
        _webrtc_connections.pop(pc_id, None)
        task = _webrtc_tasks_by_pc.pop(pc_id, None)
        if task is not None and not task.done():
            task.cancel()

    task = asyncio.create_task(_run_voice_pipeline(transport, api_key))
    _webrtc_tasks.add(task)
    _webrtc_tasks_by_pc[pc_id] = task

    def _voice_task_finished(done: asyncio.Future[None]) -> None:
        _webrtc_tasks.discard(done)
        if _webrtc_tasks_by_pc.get(pc_id) is done:
            _webrtc_tasks_by_pc.pop(pc_id, None)
        if not done.cancelled():
            error = done.exception()
            if error is not None:
                done.get_loop().call_exception_handler(
                    {
                        "message": "Voice pipeline task failed",
                        "exception": error,
                        "task": done,
                    }
                )

    task.add_done_callback(_voice_task_finished)

    return SignalResponse(sdp=answer["sdp"], type=answer["type"], pc_id=pc_id)


async def _run_voice_pipeline(transport, api_key: str) -> None:

    # ── STT: Whisper offline (padrão, gratuito) ou NVIDIA Parakeet (fallback)
    stt_provider = os.getenv("AINEX_STT_PROVIDER", "whisper").lower()
    if stt_provider == "nvidia" and api_key:
        stt = NvidiaSTTService(
            api_key=api_key,
            server=NVIDIA_SPEECH_SERVER,
            use_ssl=True,
            model_function_map={
                "function_id": PARAKEET_FUNCTION_ID,
                "model_name": "parakeet-1.1b-rnnt-multilingual-asr",
            },
            settings=NvidiaSTTService.Settings(
                language=Language.PT_BR,
                automatic_punctuation=True,
                interim_results=True,
            ),
        )
    else:
        stt = WhisperSTTProcessor(
            model_name=os.getenv("AINEX_WHISPER_MODEL", "small"),
            language="pt",
            device=os.getenv("AINEX_WHISPER_DEVICE", "cpu"),
            compute_type=os.getenv("AINEX_WHISPER_COMPUTE_TYPE", "int8"),
        )
    llm = NvidiaLLMService(
        api_key=api_key,
        settings=NvidiaLLMService.Settings(
            model=NEMOTRON_MODEL,
            temperature=0.6,
            max_tokens=256,
        ),
    )
    tts = NvidiaTTSService(
        api_key=api_key,
        server=NVIDIA_SPEECH_SERVER,
        use_ssl=True,
        model_function_map={
            "function_id": MAGPIE_FUNCTION_ID,
            "model_name": "magpie-tts-multilingual",
        },
        settings=NvidiaTTSSettings(
            voice=MAGPIE_VOICE_ID,
            language=Language.PT_BR,
        ),
    )

    system_content = (
        "Você é a AINEX NEXUS, uma assistente pessoal de voz. Fale em português "
        "brasileiro natural, como numa conversa profissional e próxima. Responda "
        "direto ao ponto, em frases curtas que soem bem faladas; comece pela "
        "resposta e só detalhe quando isso ajudar. Acompanhe o contexto e o tom "
        "do usuário, respeite pausas e interrupções e faça no máximo uma pergunta "
        "de cada vez quando faltar informação. Evite listas, títulos, repetir a "
        "pergunta ou narrar seu raciocínio em voz alta. Não invente fatos, ações "
        "ou acesso a dados."
    )

    # Processor que injeta contexto de memória baseado na transcrição do usuário
    memory_processor = MemoryContextProcessor(limit=5)
    memory_processor.set_base_system(system_content)

    context = LLMContext(
        messages=[
            {
                "role": "system",
                "content": system_content,
            }
        ]
    )
    context_aggregators = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(
            vad_analyzer=SileroVADAnalyzer(
                sample_rate=16000,
                params=VADParams(start_secs=0.24, stop_secs=0.18),
            ),
            user_turn_strategies=UserTurnStrategies(
                start=[VADUserTurnStartStrategy(enable_interruptions=True)],
                stop=[
                    SpeechTimeoutUserTurnStopStrategy(
                        user_speech_timeout=0.55,
                        wait_for_transcript=True,
                    )
                ],
            ),
            user_turn_stop_timeout=2.0,
        ),
    )
    rtvi = RTVIProcessor()
    # Estado compartilhado de latência por estágio
    latency_state = _LatencyState()

    # Processadores de latência posicionados em cada estágio do pipeline
    latency_input = LatencyProcessor(rtvi, latency_state, "input", flight_recorder)
    latency_stt = LatencyProcessor(rtvi, latency_state, "stt", flight_recorder)
    latency_llm = LatencyProcessor(rtvi, latency_state, "llm", flight_recorder)
    latency_tts = LatencyProcessor(rtvi, latency_state, "tts", flight_recorder)

    pipeline = Pipeline(
        [
            transport.input(),
            latency_input,  # captura InputAudioRawFrame (início da fala do usuário)
            rtvi,
            stt,
            latency_stt,  # captura TranscriptionFrame finalizada (fim do ASR)
            context_aggregators.user(),
            memory_processor,
            llm,
            latency_llm,  # captura LLMTextFrame (primeiro token do LLM)
            tts,
            latency_tts,  # captura TTSStartedFrame + AudioRawFrame (fim do TTS)
            transport.output(),
            context_aggregators.assistant(),
        ]
    )
    task = PipelineTask(
        pipeline,
        params=PipelineParams(
            audio_in_sample_rate=16000,
            audio_out_sample_rate=24000,
            enable_metrics=True,
            enable_usage_metrics=True,
        ),
        rtvi_processor=rtvi,
        observers=[RTVIObserver(rtvi)],
    )
    await PipelineRunner(handle_sigint=False).run(task)


async def bot(runner_args):
    api_key = os.getenv("NVIDIA_API_KEY")
    if not api_key:
        raise RuntimeError("NVIDIA_API_KEY is unavailable to the Pipecat process.")

    transport = await create_transport(
        runner_args,
        {
            "webrtc": lambda: TransportParams(
                audio_in_enabled=True,
                audio_in_sample_rate=16000,
                audio_out_enabled=True,
                audio_out_sample_rate=24000,
            )
        },
    )
    await _run_voice_pipeline(transport, api_key)


def _run_server() -> None:
    """Inicia o FastAPI como servidor local (modo sidecar do Tauri)."""
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=7860, log_level="info")


if __name__ == "__main__":
    if not os.getenv("NVIDIA_API_KEY"):
        raise SystemExit("NVIDIA_API_KEY is unavailable; its value is not displayed.")

    if "--server" in sys.argv:
        os.environ["PIPECAT_ALLOWED_ORIGINS"] = ",".join(LOCAL_ALLOWED_ORIGINS)
        _run_server()
    else:
        os.environ["PIPECAT_ALLOWED_ORIGINS"] = ",".join(LOCAL_ALLOWED_ORIGINS)
        main()
