# AINEX NEXUS — Pipecat voice POC

Standalone Windows-hosted Pipecat 1.12.0 app. ASR, LLM and TTS use NVIDIA Cloud; no model weights or GPU are used locally. It prefers a local `.venv` in this directory and otherwise reuses `D:\AINEX_NEXUS\poc\mission-002-nemotron-voice\.venv`; it does not modify the NVIDIA checkout.

## Components

- ASR: NVIDIA Parakeet 1.1B RNNT Multilingual, session language `pt-BR`.
- LLM: `nvidia/nemotron-3.5-bolt-e4b`, selected because the NVIDIA endpoint previously returned Portuguese responses with low latency.
- TTS: NVIDIA Magpie TTS Multilingual, `pt-BR`, voice `Magpie-Multilingual.PT-BR.Isabela`.
- VAD/turn detection: local Silero VAD; VAD turn-start interrupts are enabled.
- UI/transport: Pipecat Runner's prebuilt WebRTC UI at `/client/`, plus the AINEX NEXUS interface at `/ainex/` after the Mission 007 frontend is built and the backend is restarted. Both use the existing WebRTC runner and remain loopback-only.

The ASR and TTS catalogs were queried from NVIDIA without transmitting audio. Parakeet reported `pt-BR`; Magpie reported `pt-BR` and the voices `Magpie-Multilingual.PT-BR.Diego`, `Magpie-Multilingual.PT-BR.Isabela`, and `Magpie-Multilingual.PT-BR.Louise`. The user reported earlier real voice tests with partial Portuguese transcription and a satisfactory spoken response, but those tests are not tied to this configuration; this configured Parakeet/Magpie flow still needs a user-controlled revalidation.

The Blueprint's published LLM language list does not include Portuguese. The selected Bolt E4B endpoint did answer in Portuguese in the prior LLM-only test; this POC therefore tests that empirically without changing the Blueprint catalog. It is not a claim of officially listed end-to-end Portuguese support.

## Start

Open PowerShell in this directory and run:

```powershell
.\start.ps1
```

The script uses the existing `NVIDIA_API_KEY` environment variable without displaying or writing its value, starts a detached Python process, checks `/health`, and writes uniquely named logs under `logs\` for each process start. Existing logs are not overwritten. The app listens only on `127.0.0.1:7860`; open `http://127.0.0.1:7860/client/`.

The app accepts only the local `127.0.0.1` and `localhost` Host values, binds
to `127.0.0.1`, restricts CORS/WebSocket origins to those same local origins,
and rejects non-loopback clients and cross-origin state changes. This is a
local-browser CSRF/rebinding defense, not user authentication: other local
processes remain able to call the API. `/health` reports process liveness;
`provider_configured` only reports whether the environment variable exists and
does not prove NVIDIA connectivity.

The text chat endpoint returns effective HTTP error statuses (`503` when the
provider is not configured and `502` for provider failures). Memory access is
described in the [Memory Core README](../mission-008-memory/README.md).

The custom AINEX NEXUS interface is maintained in [`../mission-007-ainex-ui/`](../mission-007-ainex-ui/). Build it with the commands in that directory's README before starting Pipecat; the already-running process does not hot-reload the added `/ainex/` route. Keep `/client/` available as the original Playground. Do not restart an active voice session.

The verified package snapshot is in [`requirements-lock.txt`](requirements-lock.txt). It records the packages from the shared Mission 002 virtual environment on Python 3.13.14; it pins package versions but not wheel hashes. To recreate in an isolated copy of this directory, first ensure `python --version` reports Python 3.13, then run:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\requirements-lock.txt
```

The start script will prefer that local `.venv`. Do not install into or replace the currently running shared environment as part of routine startup.

Operational verification and the human voice-validation boundary are documented in [`MISSION_006_RESULTS.md`](../../docs/research/MISSION_006_RESULTS.md). Feedback records use [`voice-feedback.jsonl`](../../docs/research/voice-feedback.jsonl) and [`voice-feedback.schema.json`](../../docs/research/voice-feedback.schema.json); the consolidated operating knowledge is in [`VOICE_KNOWLEDGE_BASE.md`](../../docs/research/VOICE_KNOWLEDGE_BASE.md).

To start manually in the foreground instead:

```powershell
if (-not $env:NVIDIA_API_KEY) {
    $env:NVIDIA_API_KEY = [Environment]::GetEnvironmentVariable('NVIDIA_API_KEY', 'Machine')
}
if (Test-Path -LiteralPath '.\.venv\Scripts\python.exe') {
    $python = (Resolve-Path '.\.venv\Scripts\python.exe').Path
} else {
    $python = 'D:\AINEX_NEXUS\poc\mission-002-nemotron-voice\.venv\Scripts\python.exe'
}
& $python .\bot.py --host 127.0.0.1 --port 7860 --transport webrtc --allowed-origins http://127.0.0.1:7860 http://localhost:7860
```

Do not print the value of `NVIDIA_API_KEY`.

## Stop

```powershell
.\stop.ps1
```

This stops only Python processes running this POC. Logs are retained. The app process is independent of the Copilot session; stopping Copilot does not stop the server.

## Revalidate current voice configuration

1. Open `http://127.0.0.1:7860/client/` in Chrome or Edge.
2. Click the UI's connect/start control when ready.
3. Allow microphone access if the browser asks.
4. Speak naturally in Brazilian Portuguese and listen for the spoken reply.

The Copilot does not start the conversation, send text/audio, or request microphone access. The user reported earlier real tests with partial Portuguese transcription and a satisfactory spoken response; those results are not independently verified here or tied to a known configuration. “Environment running” means the UI and server are ready; revalidation of the current setup requires a user-controlled test. Microphone permission was not tested during Mission 006.
