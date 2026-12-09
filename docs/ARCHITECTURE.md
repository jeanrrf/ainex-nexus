# Arquitetura vigente — AINEX NEXUS

Este documento descreve o código executado no desktop atual. Os relatórios de missão registram histórico; não representam pontos de entrada nem diretórios ativos.

## Visão geral

AINEX NEXUS é um aplicativo desktop Windows com interface React/TypeScript empacotada por Tauri 2. O desktop inicia um backend Python local, que oferece HTTP e sinalização WebRTC. Pipecat mantém a conversa por voz. O STT padrão é o Whisper small offline (faster-whisper), sem necessidade de chave de API; NVIDIA Parakeet está disponível como fallback via variável `AINEX_STT_PROVIDER=nvidia`. LLM (Nemotron) e TTS (Magpie) usam NVIDIA. SQLite é o único armazenamento do Memory Core.

```mermaid
flowchart LR
  User[Usuário e microfone] --> UI[React: App e NeuralOrb]
  UI -->|HTTP: texto e memória| API[FastAPI em loopback]
  UI <-->|WebRTC e RTVI| PC[Pipecat / SmallWebRTC]
  API --> PC
  PC --> ASR[NVIDIA Parakeet]
  ASR --> LLM[NVIDIA Nemotron]
  LLM --> TTS[NVIDIA Magpie]
  TTS --> PC
  API --> MEM[Memory API]
  PC --> CTX[MemoryContextProcessor]
  CTX --> STORE[SQLiteMemoryStore]
  MEM --> STORE
  STORE --> DB[(SQLite WAL + FTS5)]
  GR[Capability Registry] --> AR[Agent Runtime]
  AR --> PE[Permissions Engine]
  AR --> AE[Approval Engine]
  AR --> AU[Audit Engine]
  AR --> STORE
  PC --> FR[Flight Recorder]
  FR --> MET[Métricas p50/p95/max]
```

O bloco Governance Core é uma fundação de execução autorizada. A conversa Pipecat ainda não encaminha pedidos do modelo ao `AgentRuntime`; texto do modelo não executa capacidades. A única capacidade registrada é `memory.search`. Não há ferramentas de shell ou acesso geral ao sistema de arquivos.

**Observabilidade de voz (Fase -1):** Flight Recorder circular de 10 turnos captura métricas por estágio (ASR, LLM, TTS, E2E) e expõe via `GET /flight-recorder`. Golden Audio Harness (`scripts/run_golden_audio.py`) executa 5 áudios fixtures em modo headless ou ao vivo (`--live` via WebRTC/RTVI) para baseline de latência e decisão local/híbrida.

O bloco Governance Core é uma fundação de execução autorizada. A conversa Pipecat ainda não encaminha pedidos do modelo ao `AgentRuntime`; texto do modelo não executa capacidades. A única capacidade registrada é `memory.search`. Não há ferramentas de shell ou acesso geral ao sistema de arquivos.

## Pontos de entrada e ciclo de vida

| Camada | Ponto de entrada | Responsabilidade |
|---|---|---|
| Desktop | `desktop/ainex-local/src-tauri/src/main.rs` → `lib.rs` | Inicializa a janela, expõe comandos Tauri e controla o processo backend. |
| Backend | `core/ainex-core/src/ainex_core/bot.py` | FastAPI, rotas HTTP, validação de origem/host, sinalização WebRTC e pipeline Pipecat. |
| Frontend | `desktop/ainex-local/src/main.tsx` → `App.tsx` | Interface React, seleção de orb, controles de voz, chat e memória. |
| Orb | `desktop/ainex-local/src/components/NeuralOrb.tsx` | Renderização Three.js/Fiber e movimento associado aos níveis de áudio e estados de sessão. |
| WebRTC | `desktop/ainex-local/src/lib/webrtc.ts` | Conexão SmallWebRTC/RTVI e eventos de sessão. |
| Memória | `memory_api.py`, `memory_store.py`, `memory_adapter.py` | API de memória, contrato de armazenamento e SQLite/FTS5. |
| Governança | `governance/`, `capabilities/`, `permissions/`, `approvals/`, `audit/`, `agent_runtime/` | Catálogo permitido, validação, autorização, aprovação de uso único, auditoria e despacho. |

No desktop, `start_backend` procura a raiz do projeto, valida o Python antes de escolhê-lo (priorizando o `.venv` documentado na raiz) e inicia `python -m ainex_core.bot --server` com o pacote `src` no `PYTHONPATH`. O comando só confirma sucesso depois de obter um `/health` autenticado; falha de inicialização e conflito de porta são devolvidos à interface com diagnóstico. `health_check` diferencia backend offline de uma instância com token incompatível; nesses casos, o estado da chave NVIDIA é desconhecido, não “ausente”. `start_backend.py` é um ponto de entrada auxiliar de desenvolvimento, não gerencia a sessão Tauri. A antiga aplicação `ainex_core.main` de memória isolada foi removida.

## Fluxos

### Voz

1. O usuário inicia uma sessão pelo frontend e concede acesso ao microfone no sistema.
2. O frontend negocia WebRTC pelo endpoint `/rtvi/signal`.
3. Pipecat transcreve o áudio localmente via Whisper small (faster-whisper, offline) ou via NVIDIA Parakeet se `AINEX_STT_PROVIDER=nvidia`. A resposta é gerada pela NVIDIA Nemotron e a voz pela NVIDIA Magpie.
4. O Memory Core pesquisa contexto local aprovado antes da inferência.
5. RTVI e níveis de áudio alimentam a interface neural e o estado da sessão.

### Memória

`SQLiteMemoryStore` é a implementação única. Usa migrações versionadas, WAL e FTS5. A rota REST e `memory.search` usam o mesmo store e a mesma base local; não há outro banco ou adaptador de memória paralelo. Os dados em `core/ainex-core/data/` são dados locais do usuário e ficam fora do Git.

### Capacidades

O runtime valida capacidade habilitada, recurso, operação, schema de entrada, permissão e aprovação exata antes de chamar um handler allow-listed. Também valida a saída e registra eventos de auditoria. Aprovações vinculam execution ID, requester, capability, resource, operation, scope e digest dos parâmetros; consumo e decisão usam atualização SQLite condicional de uso único.

Handlers rodam em um pool limitado de quatro workers. Timeout solicita cancelamento cooperativo e registra `timeout_pending`; threads Python não podem ser encerradas com segurança. O futuro da thread permanece observado, inclusive se o loop asyncio fechar, e sua saída tardia é validada antes da auditoria. O processo não força encerramento de handlers nem declara cancelamento confirmado.

## Interfaces locais

| Método e rota | Finalidade |
|---|---|
| `GET /health` | Estado do backend e disponibilidade configurada do provedor. |
| `POST /chat/text` | Conversa textual via NVIDIA, com áudio TTS opcional. |
| `/rtvi/signal` | Oferta/renegociação de sessão SmallWebRTC. |
| `/memories` | CRUD, pesquisa, estatísticas e operações de backup/restauração do Memory Core. |
| `GET /flight-recorder` | Resumo do Flight Recorder (últimos 10 turnos com p50/p95/max de E2E e turn total). |
| `GET /flight-recorder/{turn_id}` | Registro detalhado de um turno específico. |
| `GET /metrics` | Métricas Prometheus (latência ASR/LLM/TTS/E2E, turns, errors, WER, MOS). |

O backend vincula-se a `127.0.0.1:7860`, aceita hosts locais conhecidos, restringe origens CORS e rejeita mutações de origem externa. Todas as rotas também exigem o token aleatório da sessão Tauri, que o host envia no proxy HTTP. Esse bearer token impede chamadas locais sem credencial, mas não é uma fronteira forte contra processo comprometido sob a mesma conta Windows; o risco residual está registrado em `TECHNICAL_DEBT.md` P2.

## Dependências de execução

- Python 3.13, FastAPI, Pydantic e Uvicorn.
- Extra Python `voice`: Pipecat com WebRTC/NVIDIA, Riva client e SDK OpenAI-compatible usado pelo NVIDIA NIM.
- Tauri 2, Rust, React 18, TypeScript, Vite, Tailwind e Three.js.
- SQLite incluído no Python, com FTS5 disponível na versão usada.
- NVIDIA API key fornecida pelo ambiente do backend; nunca pelo bundle do frontend.

O `pyproject.toml` é a fonte única das dependências Python. `Cargo.lock` e `package-lock.json` são mantidos para reproduzir as dependências do desktop.
