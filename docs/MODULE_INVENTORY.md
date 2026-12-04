# MODULE_INVENTORY.md — Inventário e classificação de módulos

Classificação: ESSENCIAL | ÚTIL | REDUNDANTE | NÃO UTILIZADO | INCOMPLETO | OBSOLETO | EXPERIMENTAL

## Backend Python (poc/mission-005-pipecat-voice/)

| Módulo | Responsabilidade | Classificação | Justificativa |
|---|---|---|---|
| `bot.py` | FastAPI app, pipeline Pipecat, `/health`, `/chat/text`, MemoryContextProcessor, LatencyProcessor | ESSENCIAL | Core do backend; pipeline de voz ativo. |
| `memory_api.py` | REST `/memories`, build_memory_context, integração com Memory Core | ESSENCIAL | Usado pelo bot.py e pela UI de memória. |
| `start.ps1` | Inicialização do backend, health check, logs | ESSENCIAL | Script operacional de início. |
| `stop.ps1` | Encerramento do backend por PID | ESSENCIAL | Script operacional de parada. |
| `requirements-lock.txt` | Snapshot de dependências Python | ESSENCIAL | Reprodução do ambiente. |

## Frontend (poc/mission-007-ainex-ui/)

| Módulo | Responsabilidade | Classificação | Justificativa |
|---|---|---|---|
| `public/index.html` | HTML da interface AINEX (abas, chat, memória, métricas) | ESSENCIAL | Ponto de entrada da UI. |
| `src/main.js` | Ponto de entrada JS, bundle esbuild | ESSENCIAL | Entry point do build. |
| `src/rtvi-adapter.js` | LatencyTracker, AinexVoiceSession, patch áudio binário | ESSENCIAL | Ponte UI ↔ RTVI/WebRTC. |
| `src/session-state.js` | Máquina de estados da sessão (IDLE→CONNECTED→…) | ESSENCIAL | Gestão de estados da conversa. |
| `src/style.css` | Estilos da UI (aura neural, abas, responsivo) | ESSENCIAL | Apresentação visual. |
| `scripts/build.mjs` | Build esbuild (index.html + main.js → dist/) | ESSENCIAL | Gera assets servidos pelo backend. |
| `package.json` | Dependências npm e scripts | ESSENCIAL | Define @pipecat-ai/client-js, small-webrtc-transport, esbuild. |
| `dist/` | Assets gerados (app.js, app.css, index.html) | ÚTIL | Artefato de build; servido pelo StaticFiles. |
| `tests/session-state.test.js` | Testes de máquina de estados | ESSENCIAL | Cobertura de regressão do frontend. |
| `tests/test_frontend_routes.py` | Testes FastAPI/TestClient de rotas estáticas | ESSENCIAL | Cobertura de regressão do backend. |
| `node_modules/` | Dependências npm instaladas | ESSENCIAL | Necessário para build/teste. |

## Memory Core (poc/mission-008-memory/)

| Módulo | Responsabilidade | Classificação | Justificativa |
|---|---|---|---|
| `memory_store.py` | SQLiteMemoryStore: CRUD, FTS5, migrações, backup/restore | ESSENCIAL | Camada de dados do Memory Core. |
| `memory_adapter.py` | Interface abstrata MemoryAdapter | ESSENCIAL | Contrato para futuras implementações. |
| `migrations/001_create_memories.sql` | Migração v1: tabelas, FTS5, triggers, CHECK constraints | ESSENCIAL | Schema do banco de memória. |
| `tests/test_memory_store.py` | 9 testes unitários | ESSENCIAL | Cobertura do Memory Core. |
| `README.md` | Documentação do Memory Core | ÚTIL | Documentação específica do módulo. |

## Documentação (docs/)

| Módulo | Responsabilidade | Classificação | Justificativa |
|---|---|---|---|
| `ARCHITECTURE.md` | Mapa de arquitetura atual | ESSENCIAL | Criado na Missão 008-A. |
| `MODULE_INVENTORY.md` | Inventário e classificação de módulos | ESSENCIAL | Criado na Missão 008-A. |
| `report-008.md` | Relatório da Missão 008 (Memory Core) | ÚTIL | Registro histórico. |
| `security-tests-008.md` | Testes e segurança da Missão 008 | ÚTIL | Registro histórico. |
| `recording-policy-008.md` | Política de gravação de áudio | ÚTIL | Política de privacidade. |
| `research/MISSION_002_*.md` a `MISSION_007_*.md` | Relatórios de missões anteriores | ÚTIL | Histórico operacional. |
| `research/VOICE_KNOWLEDGE_BASE.md` | Base de conhecimento de voz | ÚTIL | Conhecimento consolidado de voz. |

## Classificação sumária

- ESSENCIAL: 18 módulos
- ÚTIL: 8 módulos
- REDUNDANTE: 0
- NÃO UTILIZADO: 0
- INCOMPLETO: 0
- OBSOLETO: 0
- EXPERIMENTAL: 0

## Módulos preservados

Nenhum módulo foi removido. Todos os componentes ativos foram preservados. O Playground `/client/` permanece disponível como interface original da Pipecat.
