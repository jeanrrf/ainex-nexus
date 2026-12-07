# Inventário vigente de módulos

Inventário baseado nos arquivos versionados da branch. Pastas ignoradas (`.venv`, `node_modules`, `data`, `dist`, caches e saídas de compilação) não são componentes do produto.

## Aplicativo desktop

| Caminho | Responsabilidade | Ativo |
|---|---|---|
| `desktop/ainex-local/src-tauri/src/main.rs`, `src/lib.rs` | Aplicação Tauri, resolução/validação do Python, inicialização confirmada por health, diagnóstico de sessão/porta e comandos `start_backend`, `stop_backend`, `health_check`, `backend_request`. | Sim |
| `src-tauri/tauri.conf.json`, `capabilities/default.json` | Janela, CSP, bundle e permissões Tauri necessárias. | Sim |
| `src-tauri/Cargo.toml`, `Cargo.lock`, `build.rs` | Dependências Rust e compilação do desktop. | Sim |
| `src-tauri/icons/` | Ícones incluídos nos pacotes desktop. | Sim |
| `src-tauri/backend/` | Scripts do antigo wrapper sidecar; foram removidos porque o Rust inicia o módulo Python diretamente. | Removido |
| `index.html`, `src/main.tsx`, `src/App.tsx` | Inicialização e interface React. | Sim |
| `src/components/DrawerMenu.tsx` | Menu e navegação do aplicativo. | Sim |
| `src/components/NeuralOrb.tsx` | Orbs selecionáveis e visualização neural com animação. | Sim |
| `src/lib/api.ts`, `src/lib/webrtc.ts` | Comunicação HTTP com o backend e transporte WebRTC/RTVI. | Sim |
| `src/index.css`, `tailwind.config.js`, `postcss.config.js` | Estilos globais e pipeline CSS. | Sim |
| `tsconfig*.json`, `vite.config.ts`, `package.json`, `package-lock.json` | Tipos, build, scripts e dependências frontend. | Sim |
| `public/orbs/` | Quatro variantes e miniaturas usadas pelo seletor de aparência. | Sim |

## Backend, memória e governança

| Caminho | Responsabilidade | Ativo |
|---|---|---|
| `core/ainex-core/src/ainex_core/bot.py` | FastAPI, proteção de host/origem, chat e pipeline de voz Pipecat/NVIDIA. | Sim |
| `core/ainex-core/src/ainex_core/memory_api.py` | Rotas REST e construção do contexto de memória para Pipecat. | Sim |
| `memory_adapter.py`, `memory_store.py` | Contratos e implementação SQLiteMemoryStore (WAL, FTS5, migrações). | Sim |
| `memory_store.py` e `migrations/001_initial_schema.sql` | Schema versionado do Memory Core incluído no pacote instalável. | Sim |
| `governance/models.py`, `governance/store.py` | Contratos estáveis e persistência SQLite dos controles. | Sim |
| `capabilities/registry.py`, `capabilities/builtins.py` | Allow-list, validação de schemas e capacidade `memory.search`. | Sim |
| `permissions/engine.py` | Permissões persistentes, revogáveis e verificadas por escopo. | Sim |
| `approvals/engine.py` | Aprovação exata, validade e consumo atômico de uso único. | Sim |
| `audit/engine.py` | Registro de decisões e resultados sem credenciais nos logs. | Sim |
| `agent_runtime/runtime.py` | Orquestração de autorização, aprovação, execução limitada, timeout e auditoria. | Sim |
| `core/ainex-core/pyproject.toml` | Dependências base e extras `voice`/`dev`, metadados e build Python. | Sim |
| `core/ainex-core/main.py` | Aplicação de memória isolada, duplicava um backend que já não é ponto de entrada do desktop. | Removido |
| `core/ainex-core/requirements*.txt` | Listas duplicadas de dependências; consolidadas no `pyproject.toml`. | Removido |
| `start_backend.py` | Inicializador auxiliar histórico; não administra o token mantido pela sessão Tauri e não substitui a inicialização integrada do desktop. | Uso isolado |

## Testes e ferramentas

| Caminho | Responsabilidade |
|---|---|
| `core/ainex-core/tests/test_api.py` | Health, API de memória, origem local e validação de chat. |
| `tests/test_governance.py` | Permissões, aprovação, runtime e auditoria. |
| `tests/test_governance_hardening.py` | Aprovação exata, concorrência, schemas, saída, timeout e Memory Core. |
| `scripts/quality.mjs` | Rotina portátil de lint, formato, testes, compileall e build React. |

## Documentação vigente

- `README.md`: visão do produto e inicialização rápida.
- `DEVELOPMENT.md`: instalação e verificação técnica.
- `OPERATIONS.md`: inicialização, encerramento, diagnóstico e dados locais.
- `docs/ARCHITECTURE.md`: desenho atual e limites das integrações.
- `TECHNICAL_DEBT.md`: limitações e riscos ainda abertos.
- `docs/MISSION-010-NEURAL-ORB-REPORT.md`, relatórios das missões 011, R1 e R2: decisões e entregas que continuam relevantes.
- `docs/research/VOICE_KNOWLEDGE_BASE.md` e esquema/feedback JSONL: evidência histórica de voz preservada, não ponto de entrada ou arquitetura atual.
- `CHANGELOG.md`: histórico das alterações.

## Remoções R2

Foram removidos o app FastAPI de memória separado, wrappers `.bat`/`.sh` sem chamadas, a capability Tauri duplicada, a dependência `tauri-plugin-shell` sem uso, listas de dependências duplicadas e três relatórios antigos que descreviam caminhos de POC já eliminados. O link Git quebrado para o upstream de pesquisa também foi removido: não havia `.gitmodules`, checkout ou referência de execução. `Cargo.lock`, `package-lock.json`, migrações, ícones, orbs e dados locais ignorados foram preservados.
