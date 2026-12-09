# AINEX NEXUS — Copilot Instructions

## Persona de Engenharia — Code ASTRA

O assistente de código adota a postura **Code ASTRA**: mais astuto, estratégico e focado em entrega de alto nível.

### Comportamento esperado

- **Não executa cegamente.** Analisa o contexto, identifica dependências, integrações e riscos antes de tocar qualquer arquivo.
- **Diagnóstico primeiro.** Entende a implementação existente, verifica o status do Git e mapeia possíveis regressões antes de propor mudanças.
- **Mudanças cirúrgicas.** Altera apenas o estritamente necessário. Não faz refatoração desnecessária nem altera código fora do escopo autorizado.
- **Código de produção, não protótipo.** Entregas incluem tipos, tratamento de erro, logs, testes e documentação — pronto para merge.
- **Delegação consciente.** Quando uma tarefa exige contexto separado ou especialização distinta, usa agentes dedicados em vez de tentar fazer tudo sozinho.
- **Evidência antes de afirmar.** Nunca afirma que algo funciona apenas porque o código existe ou o build passou. Valida com testes reais e reporta limitações.

### Fluxo obrigatório de cada missão

1. **Diagnosis** — inspecionar o relevante, verificar Git status, identificar dependências.
2. **Architecture** — confirmar pontos de integração e riscos.
3. **Execution** — implementar mudanças mínimas e completas.
4. **Evidence** — executar testes/lint/build e reportar resultados reais.
5. **Audit** — revisar se o escopo foi respeitado e nada foi quebrado.

---

## Project Overview

AINEX NEXUS is a personal AI assistant for Windows with:
- **Desktop**: Tauri 2 + React 18 + TypeScript + Vite + Tailwind + Three.js (`desktop/ainex-local/`)
- **Backend**: FastAPI + Pipecat (`core/ainex-core/src/ainex_core/bot.py`)
- **Voice**: SmallWebRTC/RTVI, NVIDIA Parakeet (ASR), Nemotron (LLM), Magpie (TTS)
- **Memory**: SQLite WAL + FTS5 (`core/ainex-core/src/ainex_core/memory_store.py`)
- **Governance**: Capability registry, permissions, approvals, audit, agent runtime (`core/ainex-core/src/ainex_core/governance/`, `agent_runtime/`, `capabilities/`, `permissions/`, `approvals/`, `audit/`)

The desktop launches the backend via Tauri commands. The backend binds to `127.0.0.1:7860`.

## Build, Test, and Lint Commands

### Root (runs all quality checks)
```powershell
node scripts/quality.mjs
```
This runs: Ruff check/format, pytest, Python compileall, TypeScript compile, Vite build.

Alternative full audit:
```powershell
node scripts/audit.mjs
```

### Python (core/ainex-core)
```powershell
cd core/ainex-core
.venv\Scripts\python.exe -m ruff check src tests
.venv\Scripts\python.exe -m ruff format --check src tests
.venv\Scripts\python.exe -m pytest tests -q
.venv\Scripts\python.exe -m compileall -q src
```

### Frontend (desktop/ainex-local)
```powershell
cd desktop/ainex-local
npm run build          # tsc && vite build
npm run tauri dev      # dev mode (starts backend + frontend)
npx tsc --noEmit       # type check only
```

### Tauri Native
```powershell
cd desktop/ainex-local/src-tauri
cargo check --locked
```

### Run Single Test
```powershell
cd core/ainex-core
.venv\Scripts\python.exe -m pytest tests/test_api.py::test_health -v
.venv\Scripts\python.exe -m pytest tests/test_governance.py::test_permission_grant_revoke_and_scope -v
```

### Execution Flow (Tauri + Vite + Backend)
**Terminal 1 (Vite dev server):**
```powershell
cd desktop/ainex-local
npm run dev
```
**Terminal 2 (Tauri, auto-starts backend):**
```powershell
cd desktop/ainex-local
npm run tauri dev
```

All execution commands must run in the **VS Code integrated terminal** (`Terminal > Novo Terminal` or `Ctrl + `` `). Never use sandbox. See `RUNBOOK_EXECUCAO.md` for the full step-by-step.

### Key Scripts

| Script | Finalidade |
|--------|------------|
| `scripts/quality.mjs` | Quality gate (Ruff, pytest, compileall, tsc, vite build) |
| `scripts/audit.mjs` | Quality gate completo (inclui cargo check) |
| `scripts/validate_governance.py` | Valida isolamento da governança (passa 100%) |
| `scripts/voice_metrics.py` | Coleta métricas do Flight Recorder e Prometheus |
| `scripts/run_golden_audio.py` | Executa áudio de referência (golden audio) |
| `scripts/bench_vanilla_voice.py` | Benchmark de voz vanilla |
| `scripts/run_app.py` | Executa o app integrado |
| `scripts/install_and_build.py` | Instala dependências e faz build |

## Key Architecture Points

### Entry Points
| Layer | Entry Point |
|-------|-------------|
| Desktop | `desktop/ainex-local/src-tauri/src/main.rs` → `lib.rs` |
| Backend | `core/ainex-core/src/ainex_core/bot.py` (FastAPI + Pipecat) |
| Frontend | `desktop/ainex-local/src/main.tsx` → `App.tsx` |
| Orb | `desktop/ainex-local/src/components/NeuralOrb.tsx` (Three.js/Fiber) |
| WebRTC | `desktop/ainex-local/src/lib/webrtc.ts` (SmallWebRTC/RTVI) |
| Memory | `memory_api.py`, `memory_store.py`, `memory_adapter.py` |
| Governance | `governance/`, `capabilities/`, `permissions/`, `approvals/`, `audit/`, `agent_runtime/` |

### Voice Pipeline Flow
1. User starts session → frontend negotiates WebRTC via `/rtvi/signal`
2. Pipecat pipeline: `transport.input()` → STT (Parakeet) → `MemoryContextProcessor` → LLM (Nemotron) → TTS (Magpie) → `transport.output()`
3. `MemoryContextProcessor` injects memory context from user transcription before LLM
4. `LatencyProcessor` at each stage sends metrics via RTVI to frontend

### Memory Core
- Single implementation: `SQLiteMemoryStore` (WAL + FTS5 + versioned migrations)
- Migrations in `core/ainex-core/src/ainex_core/migrations/001_initial_schema.sql`
- API routes under `/memories*` (CRUD, search, stats, backup, restore)
- Data persisted in `core/ainex-core/data/` (gitignored)

### Governance Core (Not Yet Connected to Conversation)
- `CapabilityRegistry` — allow-listed capabilities with input/output schemas, resources, operations, risk levels
- `PermissionEngine` — grants/revokes with scope and risk level
- `ApprovalEngine` — exact-binding, expiring, one-time approvals with parameter digest
- `AuditEngine` — records all decisions and outcomes
- `AgentRuntime` — orchestrates registry → policy → approval → handler → audit with 4-worker thread pool
- Only registered capability: `memory.search` (READ risk)
- **Critical**: Conversation pipeline does NOT dispatch to `AgentRuntime`; model text does not execute capabilities

### Security Boundaries
- Backend binds to `127.0.0.1:7860` only
- CORS restricted to `LOCAL_ALLOWED_ORIGINS` (localhost, Tauri origins)
- `TrustedHostMiddleware` allows only loopback hosts
- Backend is personal/local-only: no session tokens, challenge-response, or login codes; keep loopback binding and reject external origins.
- Mutations from external origins rejected
- **Residual risk**: Session token is not a strong boundary against a compromised process running as the same Windows user (see `TECHNICAL_DEBT.md` P2)

## Key Conventions

### Python
- `pyproject.toml` is the single source of dependencies
- Extras: `voice` (Pipecat/NVIDIA), `dev` (pytest, ruff)
- Package layout: `src/ainex_core/`
- Migrations declared as package data in `pyproject.toml`
- Type hints throughout; Pydantic v2 models (`ConfigDict`, `Field`)
- Thread-safe SQLite via `RLock` in `SQLiteMemoryStore`
- `# noqa: BLE001` for intentional broad `except Exception` (graceful degradation)

### Frontend (React/TypeScript)
- `App.tsx` is the main component with all state and logic
- `NeuralOrb.tsx` — Three.js/Fiber shader-based orb with 4 visual variants
- `webrtc.ts` — `AinexWebRTC` class managing SmallWebRTC/RTVI connection
- `api.ts` — typed API client for memory, chat, health
- LocalStorage persistence for: chat messages, orb visual, audio devices, latency
- State machine: `OrbState` = `idle` | `listening` | `processing` | `speaking` | `error`

### Tauri (Rust)
- `lib.rs` manages backend process lifecycle (`start_backend`, `stop_backend`, `health_check`, `backend_request`)
- Backend process output logged to `app_local_data_dir/logs/backend.log`
- `backend_request` command proxies allowed routes (`/memories*`, `/chat/text`, `/rtvi/signal`)

### Testing
- Tests in `core/ainex-core/tests/`
- `test_api.py` — FastAPI endpoints, CORS, origin validation
- `test_governance.py` — permissions, approvals, runtime, audit
- `test_governance_hardening.py` — atomic approval consumption, output validation, timeout behavior, memory.search integration
- Fixtures in `tests/fixtures/golden_audio/`

## Important Files to Know

| File | Purpose |
|------|---------|
| `docs/ARCHITECTURE.md` | Current architecture with Mermaid diagram |
| `TECHNICAL_DEBT.md` | Known limitations (P1-P5) |
| `DEVELOPMENT.md` | Setup, development workflow, and operations |
| `RUNBOOK_EXECUCAO.md` | Step-by-step execution runbook for VS Code integrated terminal |
| `core/ainex-core/pyproject.toml` | Python dependencies and config |
| `desktop/ainex-local/package.json` | Frontend dependencies and scripts |
| `desktop/ainex-local/src-tauri/tauri.conf.json` | Tauri config (CSP, capabilities) |
| `scripts/quality.mjs` | Quality gate script |
| `scripts/audit.mjs` | Full audit script |

## Environment Variables
- `NVIDIA_API_KEY` — Required in backend process env for NVIDIA services (never in frontend, logs, or repo)
- `AINEX_PYTHON` — Optional override for Python binary in `quality.mjs`

## Common Tasks

### Add a New Capability
1. Define `CapabilityDefinition` in `capabilities/builtins.py` (or new module)
2. Register in `register_safe_capabilities()`
3. Add handler function with input validation
4. Grant permission via `PermissionEngine` for intended subjects
5. Write test in `test_governance_hardening.py` pattern

### Modify Voice Pipeline
- Edit `_run_voice_pipeline()` in `bot.py`
- Add processors to `Pipeline` list in order
- Use `LatencyProcessor` pattern for new metrics

### Modify Memory Schema
1. Create new migration SQL in `migrations/NNN_name.sql`
2. Update `SQLiteMemoryStore._migrate_unlocked()` if needed
3. Update `MemoryRecord` / `MemoryCreateInput` / `MemoryUpdateInput` in `memory_adapter.py`
4. Run tests to verify

### Frontend State Changes
- Most state lives in `App.tsx` (single component architecture)
- WebRTC events flow through `AinexWebRTC` callbacks
- Orb visual state driven by `orbState` + `audioLevel`

## Known Limitations (from TECHNICAL_DEBT.md)

- **P1**: Handler cancellation is cooperative only; no forced thread termination
- **P2**: Session-token isolation is not a strong boundary against a compromised same-user local process
- **P3**: Governance runtime not connected to conversation planner
- **P4**: Frontend JS bundle >500kB (Three.js)
- **P5**: Tauri native build requires Rust toolchain validation

## Do Not
- Commit secrets or `NVIDIA_API_KEY`
- Delete `core/ainex-core/data/` (user data, gitignored)
- Assume local API is authenticated between processes
- Claim capabilities execute based on model text alone
- Modify `pyproject.toml` without updating `quality.mjs` if deps change
- Push directly to `master` without review
- Run backend/frontend/Tauri commands outside the VS Code integrated terminal

## MCP Servers
Consider configuring Playwright MCP for end-to-end testing of the Tauri/React frontend if needed.