"""Benchmark A/B para provedores de STT (Parakeet vs Whisper baseline).

Fornece estrutura para medir latência e acurácia (WER) de diferentes
provedores de reconhecimento de fala, permitindo decidir qual usar em
produção com base em dados reais.

Uso:
    python -m ainex_core.voice_benchmark --audio-dir ./fixtures/golden_audio/
"""

from __future__ import annotations

import argparse
import csv
import json
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

try:
    import jiwer
except ImportError:  # pragma: no cover
    jiwer = None  # type: ignore[assignment]


@dataclass
class STTResult:
    provider: str
    model: str
    audio_file: str
    transcription: str
    reference: str | None
    latency_ms: float
    wer: float | None
    timestamp: str


@dataclass
class BenchmarkReport:
    provider: str
    model: str
    total_files: int
    avg_latency_ms: float
    p95_latency_ms: float
    avg_wer: float | None
    results: list[STTResult]


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    sorted_v = sorted(values)
    k = (len(sorted_v) - 1) * (p / 100)
    f = int(k)
    c = f + 1
    if c >= len(sorted_v):
        return sorted_v[f]
    d = k - f
    return sorted_v[f] + (sorted_v[c] - sorted_v[f]) * d


def run_benchmark(
    provider_name: str,
    model_name: str,
    stt_fn: Callable[[str], str],
    audio_dir: Path,
    reference_dir: Path | None = None,
) -> BenchmarkReport:
    """Executa benchmark de um provedor STT contra um conjunto de áudios.

    Args:
        provider_name: Nome do provedor (ex: "parakeet", "whisper").
        model_name: Nome do modelo (ex: "parakeet-1.1b-rnnt-multilingual-asr").
        stt_fn: Função que recebe caminho do áudio e retorna transcrição.
        audio_dir: Diretório com arquivos de áudio (.wav).
        reference_dir: Diretório opcional com transcrições de referência (.txt
            com mesmo nome base do áudio) para cálculo de WER.
    """
    results: list[STTResult] = []
    audio_files = sorted(audio_dir.glob("*.wav"))

    if not audio_files:
        raise ValueError(f"Nenhum arquivo .wav encontrado em {audio_dir}")

    for audio_file in audio_files:
        reference = None
        if reference_dir:
            ref_file = reference_dir / f"{audio_file.stem}.txt"
            if ref_file.exists():
                reference = ref_file.read_text(encoding="utf-8").strip()

        start = time.monotonic()
        try:
            transcription = stt_fn(str(audio_file))
        except Exception as exc:  # noqa: BLE001 — benchmark não deve falhar inteiro
            transcription = f"[ERRO: {type(exc).__name__}]"
        latency_ms = (time.monotonic() - start) * 1000

        wer = None
        if reference is not None and jiwer is not None and transcription:
            wer = jiwer.wer(reference, transcription)

        results.append(
            STTResult(
                provider=provider_name,
                model=model_name,
                audio_file=audio_file.name,
                transcription=transcription,
                reference=reference,
                latency_ms=round(latency_ms, 1),
                wer=round(wer, 4) if wer is not None else None,
                timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            )
        )

    latencies = [r.latency_ms for r in results]
    wers = [r.wer for r in results if r.wer is not None]

    return BenchmarkReport(
        provider=provider_name,
        model=model_name,
        total_files=len(results),
        avg_latency_ms=round(sum(latencies) / len(latencies), 1),
        p95_latency_ms=round(_percentile(latencies, 95), 1),
        avg_wer=round(sum(wers) / len(wers), 4) if wers else None,
        results=results,
    )


def compare_reports(report_a: BenchmarkReport, report_b: BenchmarkReport) -> dict:
    """Compara dois relatórios de benchmark e retorna diferenças relativas."""
    lat_diff = (
        (report_b.avg_latency_ms - report_a.avg_latency_ms)
        / report_a.avg_latency_ms
        * 100
        if report_a.avg_latency_ms
        else 0
    )
    wer_diff = None
    if report_a.avg_wer is not None and report_b.avg_wer is not None:
        wer_diff = report_b.avg_wer - report_a.avg_wer
    p95_diff = (
        (report_b.p95_latency_ms - report_a.p95_latency_ms)
        / report_a.p95_latency_ms
        * 100
        if report_a.p95_latency_ms
        else 0
    )

    return {
        "provider_a": report_a.provider,
        "provider_b": report_b.provider,
        "avg_latency_delta_pct": round(lat_diff, 2),
        "p95_latency_delta_pct": round(p95_diff, 2),
        "wer_delta": round(wer_diff, 4) if wer_diff is not None else None,
        "recommendation": _recommend(report_a, report_b, lat_diff, wer_diff),
    }


def _recommend(
    a: BenchmarkReport,
    b: BenchmarkReport,
    lat_diff: float,
    wer_diff: float | None,
) -> str:
    if wer_diff is not None and wer_diff > 0.05:
        return f"Recomendar {a.provider}: WER significativamente menor ({a.avg_wer} vs {b.avg_wer})"
    if lat_diff < -10:
        return f"Recomendar {a.provider}: latência >10% menor ({a.avg_latency_ms}ms vs {b.avg_latency_ms}ms)"
    if lat_diff > 10:
        return f"Recomendar {b.provider}: latência >10% menor ({b.avg_latency_ms}ms vs {a.avg_latency_ms}ms)"
    return "Resultados equivalentes; escolher por critério de custo/operacional"


def save_report(report: BenchmarkReport, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(asdict(report), f, ensure_ascii=False, indent=2)


def save_csv(report: BenchmarkReport, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "provider",
                "model",
                "audio_file",
                "transcription",
                "reference",
                "latency_ms",
                "wer",
                "timestamp",
            ],
        )
        writer.writeheader()
        for r in report.results:
            writer.writerow(asdict(r))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Benchmark A/B de provedores STT para AINEX NEXUS"
    )
    parser.add_argument(
        "--audio-dir",
        required=True,
        type=Path,
        help="Diretório com arquivos .wav de entrada",
    )
    parser.add_argument(
        "--reference-dir",
        type=Path,
        help="Diretório com transcrições de referência .txt (para WER)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("./benchmark_report.json"),
        help="Caminho do relatório JSON de saída",
    )
    parser.add_argument(
        "--csv",
        type=Path,
        help="Caminho opcional para exportar CSV detalhado",
    )
    args = parser.parse_args()

    # Exemplo: placeholder — o provedor real deve ser injetado via stt_fn
    print("Use esta biblioteca importando run_benchmark() com uma stt_fn concreta.")
    print(f"Áudios encontrados: {len(list(args.audio_dir.glob('*.wav')))}")


if __name__ == "__main__":
    main()
