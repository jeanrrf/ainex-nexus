#!/usr/bin/env python
"""Coleta métricas do Flight Recorder e Prometheus do backend AINEX.

Requer backend rodando em 127.0.0.1:7860.
Uso: python scripts/voice_metrics.py
"""
from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime

import httpx

BASE_URL = "http://127.0.0.1:7860"


async def collect_metrics() -> None:
    print(f"📊 Coletando métricas de {BASE_URL}...\n")

    async with httpx.AsyncClient(timeout=10.0) as client:
        # 1. Health check
        try:
            health = await client.get(f"{BASE_URL}/health")
            health.raise_for_status()
            hdata = health.json()
            print("🏥 Health Check:")
            print(f"   Status: {hdata.get('status')}")
            print(f"   ASR: {hdata.get('asr')}")
            print(f"   LLM: {hdata.get('llm')}")
            print(f"   TTS: {hdata.get('tts')}")
            print(f"   Provider configurado: {hdata.get('provider_configured')}")
        except Exception as e:
            print(f"❌ Health check falhou: {e}")
            return

        # 2. Flight Recorder summary
        try:
            fr = await client.get(f"{BASE_URL}/flight-recorder")
            fr.raise_for_status()
            fr_data = fr.json()
            print(f"\n✈️  Flight Recorder ({fr_data.get('turns', 0)} turnos):")
            if fr_data.get("e2e_backend_ms"):
                e2e = fr_data["e2e_backend_ms"]
                print(f"   E2E Backend: p50={e2e['p50']}ms, p95={e2e['p95']}ms, max={e2e['max']}ms")
            if fr_data.get("turn_total_ms"):
                tt = fr_data["turn_total_ms"]
                print(f"   Turn Total:  p50={tt['p50']}ms, p95={tt['p95']}ms, max={tt['max']}ms")
            print(f"   Completados: {fr_data.get('completed', 0)} | Erros: {fr_data.get('errors', 0)} | Timeouts: {fr_data.get('timeouts', 0)}")

            # Mostra últimos 3 turnos
            for record in fr_data.get("records", [])[-3:]:
                status_icon = "✅" if record["status"] == "completed" else "❌" if record["status"] == "error" else "⏱️"
                print(f"   {status_icon} {record['turn_id']}: {record['status']} | "
                      f"ASR={record.get('asr_ms')}ms LLM={record.get('llm_first_token_ms')}ms "
                      f"TTS={record.get('tts_start_ms')}ms E2E={record.get('e2e_backend_ms')}ms")
        except Exception as e:
            print(f"❌ Flight Recorder falhou: {e}")

        # 3. Prometheus metrics
        try:
            metrics = await client.get(f"{BASE_URL}/metrics")
            metrics.raise_for_status()
            lines = metrics.text.strip().split("\n")
            metric_lines = [l for l in lines if not l.startswith("#") and l.strip()]
            print(f"\n📈 Prometheus Metrics: {len(metric_lines)} séries")
            # Mostra apenas métricas de voz principais
            voice_metrics = [l for l in metric_lines if "voice" in l.lower()]
            for vm in voice_metrics[:10]:
                print(f"   {vm}")
            if len(voice_metrics) > 10:
                print(f"   ... e mais {len(voice_metrics) - 10} métricas de voz")
        except Exception as e:
            print(f"❌ Prometheus metrics falhou: {e}")

    print(f"\n⏰ Coleta concluída em {datetime.now().strftime('%H:%M:%S')}")


if __name__ == "__main__":
    try:
        asyncio.run(collect_metrics())
    except KeyboardInterrupt:
        print("\n⏹️  Interrompido pelo usuário")
    except Exception as e:
        print(f"\n💥 Erro: {e}")
        sys.exit(1)