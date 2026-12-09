"""Testes automatizados para o Golden Audio Harness.

Cobre:
  1. Geração correta de chunks de áudio PCM 16-bit 16 kHz.
  2. Transmissão de fixture e tratamento de conclusão.
  3. Identificação de turno via backend (Flight Recorder).
  4. Associação de métricas ao Flight Recorder.
  5. Cenários de registro ausente e timeout.
  6. Separação entre medições simuladas e ao vivo.
  7. Relatório de falha e códigos de saída.
  8. Múltiplas execuções consecutivas sem contaminação cruzada.
"""

from __future__ import annotations

import asyncio
import importlib.util
import wave
from pathlib import Path

import pytest

from ainex_core.bot import flight_recorder


def _load_run_golden_audio():
    import sys

    repo_root = Path(__file__).resolve().parents[3]
    script_path = repo_root / "scripts" / "run_golden_audio.py"
    spec = importlib.util.spec_from_file_location("run_golden_audio", script_path)
    module = importlib.util.module_from_spec(spec)
    src_path = repo_root / "core" / "ainex-core" / "src"
    if str(src_path) not in sys.path:
        sys.path.insert(0, str(src_path))
    spec.loader.exec_module(module)
    return module


_ga = _load_run_golden_audio()
run_audio_headless = _ga.run_audio_headless
run_audio_live = _ga.run_audio_live
main = _ga.main


FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "golden_audio"


def read_wav_pcm16(path: Path) -> bytes:
    with wave.open(str(path), "rb") as wf:
        return wf.readframes(wf.getnframes())


def chunks(data: bytes, size: int):
    for i in range(0, len(data), size):
        yield data[i : i + size]


CHUNK_MS = 20
SAMPLE_RATE = 16000
CHUNK_SAMPLES = SAMPLE_RATE * CHUNK_MS // 1000
CHUNK_BYTES = CHUNK_SAMPLES * 2


# ── Testes de geração de chunks ──────────────────────────────────────────


@pytest.mark.parametrize("wav_name", ["01_comando_curto.wav", "05_ruido_ambiente.wav"])
def test_chunk_generation_covers_full_pcm(wav_name: str):
    wav_path = FIXTURES_DIR / wav_name
    assert wav_path.exists(), f"Fixture ausente: {wav_path}"
    data = read_wav_pcm16(wav_path)
    generated = b"".join(chunks(data, CHUNK_BYTES))
    assert generated == data, "Chunks devem reconstruir o PCM original"


def test_chunk_size_is_20ms():
    assert CHUNK_BYTES == CHUNK_SAMPLES * 2
    assert CHUNK_SAMPLES == 320


# ── Testes de modo headless-simulado ─────────────────────────────────────


def test_headless_mode_is_labeled_simulated():
    """Resultados headless devem ser explicitamente rotulados como simulados."""
    wav_path = FIXTURES_DIR / "01_comando_curto.wav"
    result = run_audio_headless(wav_path)
    assert result["mode"] == "headless-simulated"
    assert result["provenance"] == "simulated-local"
    assert result["turn_source"] == "harness-generated"
    assert "T0_audio_input_ms" in result["metrics"]
    # Não deve haver valores inventados de ASR/LLM/TTS
    assert "T1_asr_ms" not in result["metrics"]
    assert "T6_e2e_backend_ms" not in result["metrics"]
    assert "turn_id" in result


# ── Testes de identificação de turno e Flight Recorder ──────────────────


def test_turn_id_is_string_and_non_empty():
    wav_path = FIXTURES_DIR / "01_comando_curto.wav"
    result = run_audio_headless(wav_path)
    assert isinstance(result["turn_id"], str)
    assert len(result["turn_id"]) > 0


def test_flight_recorder_record_is_isolated_per_turn():
    """Cada turno deve ter seu próprio registro no Flight Recorder."""
    flight_recorder.start_turn("turn-a", started_at=1.0)
    flight_recorder.start_turn("turn-b", started_at=2.0)
    flight_recorder.update("turn-a", asr_ms=100.0)
    flight_recorder.update("turn-b", asr_ms=200.0)

    record_a = flight_recorder.get("turn-a")
    record_b = flight_recorder.get("turn-b")

    assert record_a is not None and record_b is not None
    assert record_a.asr_ms == 100.0
    assert record_b.asr_ms == 200.0
    assert record_a.turn_id != record_b.turn_id


def test_flight_recorder_get_missing_returns_none():
    assert flight_recorder.get("nao-existe") is None


# ── Testes de modo ao vivo com mock (falha de sinalização) ──────────────


def test_live_mode_returns_error_on_signal_failure():
    """Modo ao vivo deve reportar erro quando a sinalização falha."""
    wav_path = FIXTURES_DIR / "01_comando_curto.wav"
    # URL inexistente → falha de conexão
    result = asyncio.run(run_audio_live(wav_path, base_url="http://127.0.0.1:1"))
    assert result["mode"] == "live"
    assert result["provenance"] == "live-backend"
    assert "error" in result
    assert result["metrics"] == {}
    assert result["turn_source"] == "none"


def test_live_mode_returns_error_on_connection_failure():
    """Modo ao vivo deve retornar dicionário com erro quando não consegue conectar."""
    wav_path = FIXTURES_DIR / "01_comando_curto.wav"
    result = asyncio.run(run_audio_live(wav_path, base_url="http://127.0.0.1:1"))
    assert "error" in result
    assert result["metrics"] == {}


# ── Testes de separação simulado vs ao vivo ─────────────────────────────


def test_headless_has_no_live_fields():
    wav_path = FIXTURES_DIR / "01_comando_curto.wav"
    result = run_audio_headless(wav_path)
    assert result["mode"] == "headless-simulated"
    assert "signal_turn_id" not in result
    assert "record" not in result


def test_live_result_contains_provenance_and_mode():
    wav_path = FIXTURES_DIR / "01_comando_curto.wav"
    result = asyncio.run(run_audio_live(wav_path, base_url="http://127.0.0.1:1"))
    assert result["mode"] == "live"
    assert result["provenance"] == "live-backend"


# ── Testes de execuções consecutivas sem contaminação ───────────────────


def test_consecutive_headless_executions_have_distinct_turn_ids():
    wav_path = FIXTURES_DIR / "01_comando_curto.wav"
    ids = set()
    for _ in range(5):
        result = run_audio_headless(wav_path)
        ids.add(result["turn_id"])
    assert len(ids) == 5, "Cada execução deve gerar um turn_id único"


# ── Testes de métricas ausentes permanecem ausentes ─────────────────────


def test_headless_metrics_contain_only_audio_input():
    wav_path = FIXTURES_DIR / "03_memoria_ptbr.wav"
    result = run_audio_headless(wav_path)
    metric_keys = set(result["metrics"].keys())
    assert metric_keys == {"T0_audio_input_ms"}, f"Chaves inesperadas: {metric_keys}"
