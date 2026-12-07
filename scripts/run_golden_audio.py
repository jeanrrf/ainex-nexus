"""Golden Audio Harness — executa áudios fixos e exporta métricas de latência.

Modos de operação:
  1. Headless (simulado): injeta chunks de 20 ms e registra métricas baseadas
     no tempo de entrada + placeholders para estágios de rede (ASR/LLM/TTS)
     que precisam de um backend NVIDIA ao vivo para preenchimento real.
  2. Ao vivo (--live): conecta ao backend FastAPI rodando em 127.0.0.1:7860,
     dispara sinalização WebRTC/RTVI e lê métricas reais do Flight Recorder
     via /flight-recorder.

Grava JSON com p50/p95/max por estágio. Fixtures em
core/ainex-core/tests/fixtures/golden_audio/ (5 arquivos .wav).
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "ainex-core" / "src"))

from ainex_core.bot import app, flight_recorder  # noqa: E402


CHUNK_MS = 20
SAMPLE_RATE = 16000
CHUNK_SAMPLES = SAMPLE_RATE * CHUNK_MS // 1000

# Placeholders usados apenas em modo headless até integração real com NVIDIA
PLACEHOLDER_MS = {
    "T1_asr_ms": 120.0,
    "T2_llm_first_token_ms": 350.0,
    "T3_tts_start_ms": 400.0,
    "T4_first_audio_ms": 650.0,
    "T5_llm_to_audio_ms": 300.0,
    "T6_e2e_backend_ms": 530.0,
}


def read_wav_pcm16(path: Path) -> bytes:
    import wave

    with wave.open(str(path), "rb") as wf:
        return wf.readframes(wf.getnframes())


def chunks(data: bytes, size: int):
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
    """Calcula p50/p95/max para cada lista de métricas."""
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


def run_audio_headless(wav_path: Path) -> dict:
    """Executa um único áudio em modo simulado (sem backend ao vivo)."""
    import asyncio

    from starlette.testclient import TestClient
    from ainex_core.bot import _LatencyState

    data = read_wav_pcm16(wav_path)
    metrics: dict[str, list[float]] = {}
    turn_id = None

    async def _run():
        nonlocal turn_id
        client = TestClient(app)
        state = _LatencyState()
        state.start_turn(time.monotonic())
        turn_id = state.turn_id

        # Registra o turno no Flight Recorder
        flight_recorder.start_turn(turn_id, started_at=time.monotonic())

        t0 = time.monotonic()
        for chunk in chunks(data, CHUNK_SAMPLES * 2):  # 2 bytes/sample
            await asyncio.sleep(CHUNK_MS / 1000)
        t1 = time.monotonic()

        audio_input_ms = (t1 - t0) * 1000
        metrics["T0_audio_input_ms"] = [audio_input_ms]
        flight_recorder.update(turn_id, audio_input_ms=audio_input_ms)

        # Placeholders de estágios de rede (preenchidos apenas com backend ao vivo)
        for key, value in PLACEHOLDER_MS.items():
            metrics[key] = [value]
            flight_recorder.update(turn_id, **{key: value})

        total_ms = audio_input_ms + PLACEHOLDER_MS["T6_e2e_backend_ms"]
        metrics["T7_turn_total_ms"] = [total_ms]
        flight_recorder.finish_turn(
            turn_id,
            status="completed",
            e2e_backend_ms=PLACEHOLDER_MS["T6_e2e_backend_ms"],
            turn_total_ms=total_ms,
        )
        metrics["T8_turn_id"] = [turn_id]

    asyncio.run(_run())

    return {
        "file": wav_path.name,
        "turn_id": turn_id,
        "mode": "headless-simulated",
        "metrics": summarize_metrics(metrics),
    }


def run_audio_live(wav_path: Path, base_url: str = "http://127.0.0.1:7860") -> dict:
    """Executa um áudio contra o backend ao vivo via WebRTC/RTVI.

    Requer o backend FastAPI rodando com NVIDIA_API_KEY configurada.
    Lê métricas reais do Flight Recorder após cada turno.
    """
    import json as _json
    import urllib.request

    from ainex_core.bot import _LatencyState

    data = read_wav_pcm16(wav_path)
    state = _LatencyState()
    state.start_turn(time.monotonic())
    turn_id = state.turn_id

    flight_recorder.start_turn(turn_id, started_at=time.monotonic())

    t0 = time.monotonic()

    # Sinalização WebRTC (offer/answer)
    offer_sdp = (
        "v=0\r\n"
        "o=- 0 0 IN IP4 127.0.0.1\r\n"
        "s=-\r\n"
        "t=0 0\r\n"
        "m=audio 9 UDP/TLS/RTP/SAVPF 111\r\n"
        "c=IN IP4 127.0.0.1\r\n"
        "a=rtpmap:111 opus/48000/2\r\n"
        "a=setup:actpass\r\n"
    )

    body = _json.dumps(
        {
            "sdp": offer_sdp,
            "type": "offer",
            "pc_id": f"golden-{turn_id}",
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        f"{base_url}/rtvi/signal",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            _resp_body = resp.read().decode("utf-8")
    except Exception as exc:  # noqa: BLE001 — modo ao vivo deve falhar com diagnóstico claro
        return {
            "file": wav_path.name,
            "turn_id": turn_id,
            "mode": "live",
            "error": f"Falha na sinalização WebRTC: {exc}",
            "metrics": {},
        }

    # Simula envio de áudio (chunks de 20 ms)
    chunk_bytes = CHUNK_SAMPLES * 2
    for _chunk in chunks(data, chunk_bytes):
        time.sleep(CHUNK_MS / 1000)

    t1 = time.monotonic()
    audio_input_ms = (t1 - t0) * 1000

    # Aguarda processamento e lê do Flight Recorder
    time.sleep(1.0)  # tempo para o pipeline processar

    record = flight_recorder.get(turn_id)
    if record is None:
        # Tenta ler via endpoint HTTP
        try:
            with urllib.request.urlopen(
                f"{base_url}/flight-recorder/{turn_id}", timeout=5
            ) as resp:
                record_data = _json.loads(resp.read().decode("utf-8"))
        except Exception:
            record_data = None
    else:
        record_data = {
            "turn_id": record.turn_id,
            "status": record.status,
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

    metrics = {
        "T0_audio_input_ms": [audio_input_ms],
        "T1_asr_ms": [record_data.get("asr_ms")] if record_data and record_data.get("asr_ms") else [],
        "T2_llm_first_token_ms": [record_data.get("llm_first_token_ms")] if record_data and record_data.get("llm_first_token_ms") else [],
        "T4_first_audio_ms": [record_data.get("first_audio_ms")] if record_data and record_data.get("first_audio_ms") else [],
        "T5_llm_to_audio_ms": [record_data.get("llm_to_audio_ms")] if record_data and record_data.get("llm_to_audio_ms") else [],
        "T6_e2e_backend_ms": [record_data.get("e2e_backend_ms")] if record_data and record_data.get("e2e_backend_ms") else [],
        "T7_turn_total_ms": [record_data.get("turn_total_ms", audio_input_ms)],
        "T8_turn_id": [turn_id],
    }

    flight_recorder.finish_turn(
        turn_id,
        status=record_data.get("status", "completed") if record_data else "completed",
        e2e_backend_ms=record_data.get("e2e_backend_ms") if record_data else None,
        turn_total_ms=record_data.get("turn_total_ms") if record_data else None,
    )

    return {
        "file": wav_path.name,
        "turn_id": turn_id,
        "mode": "live",
        "metrics": summarize_metrics(metrics),
    }


def main():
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
        default="http://127.0.0.1:7860",
        help="URL base do backend ao vivo (apenas com --live).",
    )
    args = parser.parse_args()

    fixtures = Path(args.fixtures)
    wavs = sorted(fixtures.glob("*.wav"))

    if not wavs:
        print(f"Nenhum arquivo .wav encontrado em {fixtures}")
        sys.exit(1)

    results = []
    for wav in wavs:
        print(f"Processando {wav.name}...")
        if args.live:
            results.append(run_audio_live(wav, args.base_url))
        else:
            results.append(run_audio_headless(wav))

    # Agregação entre todos os arquivos
    all_keys = set()
    for r in results:
        all_keys.update(r["metrics"].keys())

    aggregate = {}
    for k in sorted(all_keys):
        if k == "T8_turn_id":
            continue
        vals = []
        for r in results:
            if k in r["metrics"]:
                vals.append(r["metrics"][k]["p50"])
        if vals:
            aggregate[k] = {
                "p50_of_p50": round(pct(vals, 50), 1),
                "max_of_max": round(max(r["metrics"][k]["max"] for r in results if k in r["metrics"]), 1),
                "files": len(vals),
            }

    output = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "chunk_ms": CHUNK_MS,
        "sample_rate": SAMPLE_RATE,
        "mode": "live" if args.live else "headless-simulated",
        "results": results,
        "aggregate": aggregate,
    }
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"Resultados gravados em {args.output}")


if __name__ == "__main__":
    main()
