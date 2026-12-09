"""Golden Audio Harness — executa áudios fixos e exporta métricas de latência.

Modos de operação:
  1. headless-simulado: injeta chunks de 20 ms e registra apenas o tempo real
     de entrada de áudio. Estágios de rede (ASR/LLM/TTS) não são inventados;
     ficam ausentes quando não há backend ao vivo. Resultados são explicitamente
     rotulados como simulados.
  2. live: conecta ao backend FastAPI via WebRTC/RTVI, transmite o WAV fixture
     como áudio real através de uma MediaStreamTrack aiortc, e lê métricas
     reais do Flight Recorder associadas ao turn_id do backend.

Grava JSON com p50/p95/max por estágio. Fixtures em
core/ainex-core/tests/fixtures/golden_audio/ (5 arquivos .wav).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
import time
import uuid
import wave
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "ainex-core" / "src"))

import aiohttp  # noqa: E402
from av import AudioFrame  # noqa: E402
from aiortc import MediaStreamTrack, RTCPeerConnection, RTCSessionDescription  # noqa: E402

CHUNK_MS = 20
SAMPLE_RATE = 16000
CHUNK_SAMPLES = SAMPLE_RATE * CHUNK_MS // 1000  # 320 samples
CHUNK_BYTES = CHUNK_SAMPLES * 2  # 640 bytes (PCM 16-bit mono)

LIVE_BASE_URL = "http://127.0.0.1:7860"
LIVE_TIMEOUT = 30.0
POLL_INTERVAL = 0.2
ICE_GATHER_WAIT = 0.8


def read_wav_pcm16(path: Path) -> bytes:
    """Lê um arquivo WAV e retorna os frames PCM 16-bit brut."""
    with wave.open(str(path), "rb") as wf:
        return wf.readframes(wf.getnframes())


def chunks(data: bytes, size: int):
    """Gera chunks de tamanho fixo a partir dos dados."""
    for i in range(0, len(data), size):
        yield data[i : i + size]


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


def summarize_metrics(metrics: dict[str, list[float]]) -> dict[str, dict[str, float]]:
    """Calcula p50/p95/max/min/mean/count para cada lista de métricas."""
    out: dict[str, dict[str, float]] = {}
    for key, values in metrics.items():
        if key == "T8_turn_id":
            continue
        if not values:
            continue
        out[key] = {
            "p50": round(pct(values, 50), 1),
            "p95": round(pct(values, 95), 1),
            "max": round(max(values), 1),
            "min": round(min(values), 1),
            "mean": round(statistics.mean(values), 1),
            "count": len(values),
        }
    return out


class GoldenAudioTrack(MediaStreamTrack):
    """Envia chunks PCM 16-bit 16 kHz mono como áudio real via WebRTC.

    Após esgotar os dados do WAV, envia silêncio para que o VAD do backend
    possa detectar o fim da fala e finalizar o turno naturalmente.
    """

    kind = "audio"

    def __init__(self, pcm_data: bytes):
        super().__init__()
        self._chunks = list(chunks(pcm_data, CHUNK_BYTES))
        self._index = 0
        self._start: float | None = None
        self._silence = b"\x00" * CHUNK_BYTES

    async def recv(self) -> AudioFrame:
        if self._start is None:
            self._start = time.monotonic()

        # Controla o ritmo: um chunk a cada 20 ms
        if self._index < len(self._chunks):
            expected = self._start + self._index * (CHUNK_MS / 1000)
            now = time.monotonic()
            if now < expected:
                await asyncio.sleep(expected - now)
            chunk = self._chunks[self._index]
            self._index += 1
        else:
            # Silence após o WAV para permitir que o VAD encerre o turno
            await asyncio.sleep(CHUNK_MS / 1000)
            chunk = self._silence

        frame = AudioFrame(format="s16", layout="mono", samples=CHUNK_SAMPLES)
        frame.sample_rate = SAMPLE_RATE
        frame.planes[0].update(chunk)
        return frame


async def wait_for_connection(pc: RTCPeerConnection, timeout: float = 10.0) -> bool:
    """Aguardar o estado connected do WebRTC."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = pc.connectionState
        if state == "connected":
            return True
        if state in ("failed", "closed", "disconnected"):
            return False
        await asyncio.sleep(0.1)
    return False


def run_audio_headless(wav_path: Path) -> dict[str, Any]:
    """Executa um único áudio em modo simulado (sem backend ao vivo).

    Mede apenas o tempo real de envio dos chunks. Não inventa valores de
    ASR/LLM/TTS — estes ficam ausentes. Resultado explicitamente rotulado.
    """
    data = read_wav_pcm16(wav_path)
    turn_id = uuid.uuid4().hex[:8]

    t0 = time.monotonic()
    for _ in chunks(data, CHUNK_BYTES):
        time.sleep(CHUNK_MS / 1000)
    t1 = time.monotonic()

    audio_input_ms = (t1 - t0) * 1000

    return {
        "file": wav_path.name,
        "turn_id": turn_id,
        "mode": "headless-simulated",
        "provenance": "simulated-local",
        "metrics": summarize_metrics({"T0_audio_input_ms": [audio_input_ms]}),
        "turn_source": "harness-generated",
    }


async def run_audio_live(
    wav_path: Path, base_url: str = LIVE_BASE_URL
) -> dict[str, Any]:
    """Executa um áudio contra o backend ao vivo via WebRTC/RTVI.

    Transmite o WAV fixture como áudio real através de uma MediaStreamTrack
    aiortc. Obtém o turn_id real do backend através do Flight Recorder
    (detecção de novo turno criado após o envio). Lê métricas reais do
    endpoint /flight-recorder/{turn_id}.
    """
    import urllib.request

    data = read_wav_pcm16(wav_path)
    harness_turn_id = uuid.uuid4().hex[:8]
    pc_id = f"golden-{harness_turn_id}"

    pc = RTCPeerConnection()
    track = GoldenAudioTrack(data)
    pc.addTrack(track)

    offer = await pc.createOffer()
    await pc.setLocalDescription(offer)

    # Aguardar ICE gathering completar para ter o SDP completo
    await asyncio.sleep(ICE_GATHER_WAIT)

    local_sdp = pc.localDescription.sdp if pc.localDescription else ""

    # Sinalização WebRTC (offer/answer)
    body = json.dumps(
        {
            "sdp": local_sdp,
            "type": "offer",
            "pc_id": pc_id,
            "turn_id": harness_turn_id,
        }
    ).encode("utf-8")

    backend_turn_id: str | None = None
    signal_answer_sdp: str | None = None
    signal_answer_type: str | None = None

    try:
        req = urllib.request.Request(
            f"{base_url}/rtvi/signal",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            signal_resp = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001 — modo ao vivo deve falhar com diagnóstico claro
        pc.close()
        return {
            "file": wav_path.name,
            "turn_id": harness_turn_id,
            "mode": "live",
            "provenance": "live-backend",
            "error": f"Falha na sinalização WebRTC: {exc}",
            "metrics": {},
            "turn_source": "none",
        }

    signal_answer_sdp = signal_resp.get("sdp")
    signal_answer_type = signal_resp.get("type")
    # O turn_id ecoado pelo backend é apenas uma pista; a fonte da verdade é o Flight Recorder
    signal_turn_id = signal_resp.get("turn_id")

    if not signal_answer_sdp:
        pc.close()
        return {
            "file": wav_path.name,
            "turn_id": harness_turn_id,
            "mode": "live",
            "provenance": "live-backend",
            "error": "Resposta de sinalização sem SDP answer",
            "metrics": {},
            "turn_source": "none",
        }

    try:
        await pc.setRemoteDescription(
            RTCSessionDescription(sdp=signal_answer_sdp, type=signal_answer_type)
        )
    except Exception as exc:  # noqa: BLE001
        pc.close()
        return {
            "file": wav_path.name,
            "turn_id": harness_turn_id,
            "mode": "live",
            "provenance": "live-backend",
            "error": f"Falha ao aplicar answer WebRTC: {exc}",
            "metrics": {},
            "turn_source": "none",
        }

    # Aguardar a conexão WebRTC estabelecer
    connected = await wait_for_connection(pc, timeout=10.0)
    if not connected:
        pc.close()
        return {
            "file": wav_path.name,
            "turn_id": harness_turn_id,
            "mode": "live",
            "provenance": "live-backend",
            "error": "WebRTC não alcançou estado connected",
            "metrics": {},
            "turn_source": "none",
        }

    # O áudio já está sendo transmitido pela track. Agora detectar o turno
    # criado no Flight Recorder e ler suas métricas.
    # 1. Capturar turn_ids existentes antes de esperar (para evitar contaminação)
    existing_ids: set[str] = set()
    try:
        with urllib.request.urlopen(
            f"{base_url}/flight-recorder", timeout=5
        ) as resp:
            summary = json.loads(resp.read().decode("utf-8"))
            for r in summary.get("records", []):
                existing_ids.add(r.get("turn_id"))
    except Exception:
        pass

    # 2. Polling até aparecer um novo turno no Flight Recorder
    record_data: dict[str, Any] | None = None
    deadline = time.monotonic() + LIVE_TIMEOUT
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(
                f"{base_url}/flight-recorder/{harness_turn_id}", timeout=5
            ) as resp:
                record_data = json.loads(resp.read().decode("utf-8"))
                if record_data and record_data.get("status") in (
                    "completed",
                    "error",
                    "timeout",
                ):
                    backend_turn_id = record_data.get("turn_id") or harness_turn_id
                    break
        except Exception:
            # O turno pode ainda não existir com o harness_turn_id; tentar summary
            pass

        if backend_turn_id is None:
            try:
                with urllib.request.urlopen(
                    f"{base_url}/flight-recorder", timeout=5
                ) as resp:
                    summary = json.loads(resp.read().decode("utf-8"))
                    for r in summary.get("records", []):
                        tid = r.get("turn_id")
                        if tid and tid not in existing_ids:
                            backend_turn_id = tid
                            # Ler detalhes deste turno
                            try:
                                with urllib.request.urlopen(
                                    f"{base_url}/flight-recorder/{backend_turn_id}",
                                    timeout=5,
                                ) as r2:
                                    record_data = json.loads(
                                        r2.read().decode("utf-8")
                                    )
                            except Exception:
                                record_data = None
                            if record_data and record_data.get("status") in (
                                "completed",
                                "error",
                                "timeout",
                            ):
                                break
                            backend_turn_id = None
                            record_data = None
            except Exception:
                pass

        if backend_turn_id is not None and record_data:
            break

        await asyncio.sleep(POLL_INTERVAL)

    pc.close()

    if record_data is None:
        return {
            "file": wav_path.name,
            "turn_id": harness_turn_id,
            "mode": "live",
            "provenance": "live-backend",
            "error": "Nenhum registro de turno encontrado no Flight Recorder dentro do timeout",
            "metrics": {},
            "turn_source": "backend-flight-recorder",
            "signal_turn_id": signal_turn_id,
        }

    backend_turn_id = record_data.get("turn_id") or backend_turn_id or harness_turn_id

    # Métricas apenas com valores reais retornados pelo backend (não inventados)
    metrics: dict[str, list[float]] = {}
    field_map = {
        "T0_audio_input_ms": "audio_input_ms",
        "T1_asr_ms": "asr_ms",
        "T2_llm_first_token_ms": "llm_first_token_ms",
        "T3_tts_start_ms": "tts_start_ms",
        "T4_first_audio_ms": "first_audio_ms",
        "T5_llm_to_audio_ms": "llm_to_audio_ms",
        "T6_e2e_backend_ms": "e2e_backend_ms",
        "T7_turn_total_ms": "turn_total_ms",
    }
    for metric_key, record_field in field_map.items():
        value = record_data.get(record_field)
        if value is not None:
            metrics[metric_key] = [float(value)]

    metrics["T8_turn_id"] = [backend_turn_id]

    return {
        "file": wav_path.name,
        "turn_id": backend_turn_id,
        "mode": "live",
        "provenance": "live-backend",
        "metrics": summarize_metrics(metrics),
        "turn_source": "backend-flight-recorder",
        "signal_turn_id": signal_turn_id,
        "record": {
            key: record_data.get(key)
            for key in (
                "status",
                "asr_ms",
                "llm_first_token_ms",
                "tts_start_ms",
                "first_audio_ms",
                "llm_to_audio_ms",
                "e2e_backend_ms",
                "turn_total_ms",
                "wer",
                "mos_estimated",
            )
        },
    }


def aggregate_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    all_keys = set()
    for r in results:
        all_keys.update(r.get("metrics", {}).keys())

    aggregate: dict[str, Any] = {}
    for k in sorted(all_keys):
        if k == "T8_turn_id":
            continue
        vals = []
        for r in results:
            if k in r.get("metrics", {}):
                vals.append(r["metrics"][k]["p50"])
        if vals:
            aggregate[k] = {
                "p50_of_p50": round(pct(vals, 50), 1),
                "max_of_max": round(
                    max(r["metrics"][k]["max"] for r in results if k in r.get("metrics", {})),
                    1,
                ),
                "files": len(vals),
            }
    return aggregate


def main() -> int:
    parser = argparse.ArgumentParser(description="Golden Audio Harness")
    parser.add_argument(
        "--fixtures",
        default=str(
            Path(__file__).resolve().parents[1]
            / "core"
            / "ainex-core"
            / "tests"
            / "fixtures"
            / "golden_audio"
        ),
    )
    parser.add_argument(
        "--output",
        default=str(
            Path(__file__).resolve().parents[1] / "golden_audio_results.json"
        ),
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Conecta ao backend ao vivo em 127.0.0.1:7860 para métricas reais.",
    )
    parser.add_argument(
        "--base-url",
        default=LIVE_BASE_URL,
        help="URL base do backend ao vivo (apenas com --live).",
    )
    args = parser.parse_args()

    fixtures = Path(args.fixtures)
    wavs = sorted(fixtures.glob("*.wav"))

    if not wavs:
        print(f"Nenhum arquivo .wav encontrado em {fixtures}")
        return 1

    results: list[dict[str, Any]] = []
    for wav in wavs:
        print(f"Processando {wav.name}...")
        if args.live:
            result = asyncio.run(run_audio_live(wav, args.base_url))
        else:
            result = run_audio_headless(wav)
        results.append(result)
        status = result.get("error", "ok")
        print(f"  -> {wav.name}: {status}")

    output = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "chunk_ms": CHUNK_MS,
        "sample_rate": SAMPLE_RATE,
        "mode": "live" if args.live else "headless-simulated",
        "results": results,
        "aggregate": aggregate_results(results),
    }
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"Resultados gravados em {args.output}")

    # Exit code diferente de zero se alguma execução ao vivo falhou
    if args.live:
        failures = [r for r in results if r.get("error")]
        if failures:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
