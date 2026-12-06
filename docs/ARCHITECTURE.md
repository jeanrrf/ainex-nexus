# ARCHITECTURE.md — AINEX NEXUS

> Mapa de arquitetura atual da AINEX NEXUS após a Missão 010.
> Representa o código existente, não intenções antigas.

## 1. Visão geral

AINEX NEXUS é uma assistente pessoal autônoma, local-first, com conversação por voz, executando em Windows 11 (127.0.0.1:7860). A arquitetura combina:

- **Backend Python** (FastAPI + Pipecat 1.12.0) — pipeline de voz ASR → LLM → TTS via NVIDIA.
- **Frontend web** (HTML/JS/CSS empacotado com esbuild) — interface própria em `/ainex/`, Playground original em `/client/`.
- **Memory Core** (SQLite WAL + FTS5) — memória persistente local, injetada como contexto no LLM.
- **Transporte WebRTC** (SmallWebRTC + RTVI) — comunicação bidirecional áudio/eventos entre frontend e backend.

Nenhum modelo de IA roda localmente; ASR/LLM/TTS são chamados na nuvem NVIDIA via `NVIDIA_API_KEY` (restrita ao backend).

## 2. Mapa de componentes (Mermaid)

```mermaid
flowchart TD
    %% Usuário
    U[Usuário / Microfone]

    %% Interface
    FE[Frontend AINEX /ainex/]
    PG[Playground /client/]

    %% Transporte
    RTVI[RTVI / SmallWebRTC]
    WS[WebRTC data channel + áudio]

    %% Backend
    API[FastAPI app]
    HEALTH[GET /health]
    CHAT[POST /chat/text]
    MEM[API /memories]
    PIPE[Pipeline Pipecat]

    %% Pipeline de voz
    IN[transport.input]
    STT[NVIDIA Parakeet ASR]
    LLM[NVIDIA Nemotron LLM]
    TTS[NVIDIA Magpie TTS]
    OUT[transport.output]

    %% Memory Core
    MEMSTORE[SQLiteMemoryStore]
    MEMDB[(ainex_memory.db)]
    MEMCTX[build_memory_context]

    %% Frontend internos
    RT[rtvi-adapter.js]
    SS[session-state.js]
    ORB[neural-orb.js / Canvas 2D]
    LS[localStorage prefs]

    %% Fluxo
    U -->|fala| FE
    FE -->|WebRTC + RTVI| RTVI
    SS -->|estado validado| ORB
    RT -->|níveis de áudio| ORB
    RTVI -->|sinalização| API
    API --> PIPE
    PIPE --> IN
    IN --> STT
    STT -->|transcrição| LLM
    LLM -->|texto| TTS
    TTS -->|áudio| OUT
    OUT -->|áudio| RTVI
    RTVI -->|áudio/eventos| FE

    %% Memory
    PIPE -.->|LLMContextFrame| MEMCTX
    MEMCTX -->|consulta| MEMSTORE
    MEMSTORE <--> MEMDB
    FE <-->|CRUD + busca| MEM
    MEM --> MEMSTORE

    %% Persistência de preferência
    FE -.->|deviceId| LS
    LS -.->|le/grava| FE

    %% Estilo
    classDef backend fill:#e1f5fe,stroke:#01579b;
    classDef frontend fill:#fff3e0,stroke:#e65100;
    classDef nvidia fill:#f3e5f5,stroke:#4a148c;
    classDef mem fill:#e8f5e9,stroke:#1b5e20;
    classDef infra fill:#fce4ec,stroke:#880e4f;

    class API,HEALTH,CHAT,MEM,PIPE,IN,OUT backend;
    class FE,PG,RT,SS,ORB,LS frontend;
    class STT,LLM,TTS nvidia;
    class MEMSTORE,MEMDB,MEMCTX mem;
    class RTVI,WS infra;
```

## 3. Camadas e responsabilidades

| Camada | Componente | Responsabilidade |
|---|---|---|
| Interface | `index.html`, `main.js`, `style.css`, `rtvi-adapter.js`, `session-state.js`, `neural-orb.js` | UI AINEX LOCAL, esfera Canvas 2D independente, estados de sessão, ponte RTVI, seleção de dispositivos, chat por texto, eventos e memória |
| Transporte | SmallWebRTC + RTVI | Sinalização WebRTC, canais de áudio e eventos RTVI (transcrição, TTS, latência) |
| Backend | `bot.py` (FastAPI) | `/health`, `/chat/text`, montagem estática `/ainex/` e `/client/`, pipeline Pipecat |
| Pipeline de voz | `bot.py` (Pipecat) | VAD (Silero) → ASR (Parakeet) → LLM (Nemotron) → TTS (Magpie) → saída áudio |
| Memory Core | `memory_store.py`, `memory_api.py`, `memory_adapter.py` | Persistência SQLite WAL+FTS5, API REST `/memories`, injeção de contexto no LLM |
| Instrumentação | `LatencyProcessor`, `_LatencyState` | Métricas de latência por estágio (ASR, LLM, TTS, end-to-end) |
| Persistência prefs | `localStorage` | Apenas deviceId de microfone e saída de áudio (nunca áudio nem credenciais) |

## 4. Fluxo de conversa por voz

1. Usuário clica "Iniciar conversa" no frontend.
2. Navegador solicita permissão de microfone.
3. Frontend estabelece WebRTC + sinalização RTVI com o backend.
4. Áudio do microfone entra via `transport.input()`.
5. Silero VAD detecta início/fim de fala.
6. Parakeet transcreve (ASR), emite `TranscriptionFrame`.
7. `MemoryContextProcessor` injeta contexto de memória no system prompt.
8. Nemotron gera resposta (LLM).
9. Magpie sintetiza áudio (TTS).
10. Áudio sai via `transport.output()` → reproduzido no navegador.
11. `LatencyProcessor` em cada estágio envia métricas via RTVI para o frontend.

## 5. Interface Neural Orb (Missão 010)

`neural-orb.js` controla apenas o Canvas e recebe `setState`, `setInputLevel` e
`setOutputLevel`; não acessa RTVI nem a sessão de voz. `main.js` traduz os
estados de sessão existentes e encaminha os níveis emitidos pelos callbacks
registrados no `rtvi-adapter.js`.

| Estado visual | Fonte existente | Comportamento |
|---|---|---|
| IDLE | `idle`, `connecting`, `connected`, `closed` da sessão | Movimento e brilho discretos; `connected` aparece como “Pronta para ouvir”, sem afirmar captação de voz antes do VAD. |
| LISTENING | `user-started-speaking` / `vad-user-started-speaking` → `listening`; `onLocalAudioLevel` | Movimento ampliado, reatividade ao nível de áudio local. |
| PROCESSING | `user-stopped-speaking`, `bot-llm-started` / `bot-llm-stopped` → `thinking` | Brilho e atividade intensificados. |
| SPEAKING | `bot-started-speaking` / `bot-tts-started` → `speaking`; `onRemoteAudioLevel` | Pulsação reativa ao nível remoto quando disponível. |
| ERROR | `onError`, `onDeviceError` e estado de erro do transporte | Paleta de falha; a tela não indica atividade de voz funcional. |

O mapa reutiliza apenas callbacks e transições já presentes na sessão RTVI.
Não adiciona nem presume novos eventos. A seleção de microfone e a sessão
continuam explícitas: abrir a interface não pede permissão nem envia áudio.

Canvas limitado a 92 pontos de rede, 72 partículas de fundo e `devicePixelRatio`
máximo de 1,5. `ResizeObserver`, `visibilitychange`, `prefers-reduced-motion` e
`pagehide` controlam redimensionamento, pausa e encerramento do ciclo gráfico.

## 6. Endpoints

| Método | Caminho | Descrição |
|---|---|---|
| GET | `/health` | Health check (status, modelos, transporte) |
| POST | `/chat/text` | Chat por texto: LLM + TTS opcional (requer `NVIDIA_API_KEY`) |
| GET | `/memories` | Listar memórias (filtros: categoria, estado, escopo) |
| POST | `/memories` | Criar memória |
| GET | `/memories/stats` | Estatísticas do Memory Core |
| POST | `/memories/search` | Busca full-text (FTS5) |
| GET | `/memories/{id}` | Obter memória por ID |
| PUT | `/memories/{id}` | Atualizar memória |
| DELETE | `/memories/{id}` | Excluir memória |
| POST | `/memories/backup` | Backup do banco SQLite |
| POST | `/memories/restore` | Restaura backup |
| GET/WS | `/client/` | Playground original (Pipecat prebuilt UI) |
| GET | `/ainex/*` | Interface AINEX (estática, servida via StaticFiles) |

## 7. Configurações fixas

- **Host/porta:** `127.0.0.1:7860` (loopback apenas)
- **ASR:** Parakeet 1.1B RNNT Multilingual (pt-BR)
- **LLM:** `nvidia/nemotron-3.5-bolt-e4b` (NVIDIA NIM, OpenAI-compatible)
- **TTS:** Magpie TTS Multilingual, voz `Magpie-Multilingual.PT-BR.Isabela` (24 kHz)
- **VAD:** Silero VAD local (start_secs=0.2, stop_secs=0.35, interrupções habilitadas)
- **Memória:** SQLite WAL + FTS5, 4 categorias, 4 estados, limite 5 registros por contexto LLM
- **Credenciais:** `NVIDIA_API_KEY` via variável de ambiente, nunca exposta ao frontend nem logada

## 8. Decisões arquiteturais

- **Local-first:** processamento e persistência ocorrem na máquina do usuário; apenas inferência de IA sai para a NVIDIA.
- **Pipecat mantido:** não substituído por outro framework de voz.
- **Memory Core separado:** módulo independente com adaptador intercambiável, integrado via `MemoryContextProcessor`.
- **Sem Docker para runtime:** Docker/WSL2 foram validados na Missão 003 mas não são usados pelo runtime atual.
- **Nenhum TypeScript migrado:** frontend permanece em JavaScript vanilla + esbuild.

## 9. Limites atuais

- Não há autenticação/autorização (contexto local único).
- Não há persistência de áudio ou transcrições.
- Não há Memory Core com embeddings (apenas FTS5 textual).
- Validação de voz ao vivo requer `NVIDIA_API_KEY` configurada pelo usuário.

## 10. Missão 011 — Capability & Governance Core

O código efetivamente ativo em `core/ainex-core/src/ainex_core/` agora inclui uma camada de governança independente do pipeline de voz:

| Módulo | Responsabilidade |
|---|---|
| `governance` | Contratos imutáveis e `GovernanceStore` SQLite compartilhado |
| `capabilities` | Registry allow-list, schemas de entrada e handlers explícitos |
| `permissions` | Autorização persistente por sujeito, capacidade, recurso, operação e escopo |
| `approvals` | Aprovação explícita, expiração, digest de parâmetros e consumo único |
| `audit` | Eventos de política e execução, com erro sanitizado |
| `agent_runtime` | Registry → permissão → aprovação → handler com timeout → auditoria |

Os níveis de risco são `read`, `reversible`, `sensitive` e `destructive`. Operações sensíveis ou destrutivas exigem aprovação explícita; silêncio nunca aprova. O runtime executa somente handlers registrados pelo código e não fornece PowerShell, terminal, shell ou acesso genérico ao sistema de arquivos.

O contrato principal para a futura Central de Controle React é `AgentRuntime.execute()` junto com `CapabilityRegistry.list()`, `PermissionEngine` e `ApprovalEngine`. Nenhuma capacidade fictícia foi adicionada à interface.

O pipeline Pipecat/NVIDIA e o Memory Core não foram modificados. A documentação histórica desta seção ainda contém referências à interface vanilla/esbuild e ao limite “não há autenticação/autorização”; essas linhas descrevem missões antigas e devem ser consolidadas em uma revisão documental posterior. A governança implementada nesta missão é autorização interna de capacidades, não autenticação de identidade externa.

### Hardening R1

As aprovações são consumidas por uma atualização SQLite condicional que compara a operação completa e verifica `rowcount`; o Runtime nunca troca o `execution_id` informado. O Registry valida allow-lists de recurso/operação, schemas recursivos e saída dos handlers. `memory.search` usa o `SQLiteMemoryStore` existente. Timeouts de threads são cooperativos e auditados como `timeout_pending` até que o resultado final seja conhecido.
