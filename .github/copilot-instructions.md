# AINEX NEXUS — Copilot Instructions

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
- Session token (`AINEX_SESSION_TOKEN`) required on all requests (provisioned by Tauri)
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
- Session token generated at launch, passed via `AINEX_SESSION_TOKEN` env var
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
| `DEVELOPMENT.md` | Setup and development workflow |
| `OPERATIONS.md` | Run/stop/diagnose procedures |
| `core/ainex-core/pyproject.toml` | Python dependencies and config |
| `desktop/ainex-local/package.json` | Frontend dependencies and scripts |
| `desktop/ainex-local/src-tauri/tauri.conf.json` | Tauri config (CSP, capabilities) |
| `scripts/quality.mjs` | Quality gate script |

## Environment Variables
- `NVIDIA_API_KEY` — Required in backend process env for NVIDIA services (never in frontend, logs, or repo)
- `AINEX_SESSION_TOKEN` — Auto-generated by Tauri, passed to backend at launch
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

## MCP Servers
Consider configuring Playwright MCP for end-to-end testing of the Tauri/React frontend if needed.