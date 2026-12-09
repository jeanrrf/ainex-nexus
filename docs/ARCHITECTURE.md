# Arquitetura vigente — AINEX NEXUS

Este documento descreve o código executado no desktop atual. Os relatórios de missão registram histórico; não representam pontos de entrada nem diretórios ativos.

## Visão geral

AINEX NEXUS é um aplicativo desktop Windows com interface React/TypeScript empacotada por Tauri 2. O desktop inicia um backend Python local (FastAPI em 127.0.0.1:7860) que oferece HTTP para conversa por texto e gestão de capacidades agenticas. A captura de microfone e transcrição usa a Web Speech API nativa do navegador (pt-BR) como caminho principal, com o Google Live API como único fallback. O LLM (Nemotron) e o TTS (Magpie) usam NVIDIA NIM. SQLite é o único armazenamento do Memory Core e do Governance Core.

O fluxo de conversa agora suporta **capacidades agenticas**: o LLM pode decidir chamar ferramentas registradas (function calling) através do AgentRuntime, que valida registro → permissão → aprovação → execução → auditoria antes de executar qualquer ação.

```mermaid
flowchart LR
  User[Usuário e microfone/texto] --> UI[React: App + NeuralOrb]
  UI -->|Web Speech API pt-BR| STT[(Transcrição no navegador)]
  UI -->|HTTP: texto + TTS toggle| API[FastAPI em loopback 127.0.0.1:7860]
  API --> LLM[LLM Nemotron + Function Calling]
  LLM -->|tool_call| AR[Agent Runtime]
  AR -->|validação| PE[Permission Engine]
  AR -->|aprovação| AE[Approval Engine]
  AR -->|execução| CAP[Capabilities Handlers]
  AR -->|auditoria| AU[Audit Engine]
  CAP --> MEM[Memory Core SQLite WAL + FTS5]
  CAP --> FS[Sistema de arquivos local]
  LLM -->|resposta final| TTS[Magpie TTS opcional]
  TTS --> UI
  UI -->|áudio| User
```

## Camadas

| Camada | Ponto de entrada | Responsabilidade |
|--------|-----------------|------------------|
| Desktop | `desktop/ainex-local/src-tauri/src/main.rs` → `lib.rs` | Inicializa janela, expõe comandos Tauri, controla processo backend. |
| Backend | `core/ainex-core/src/ainex_core/bot.py` | FastAPI, rotas HTTP, function calling, governança, validação de origem/host. |
| Frontend | `desktop/ainex-local/src/main.tsx` → `App.tsx` | Interface React, chat, orb, memória, aprovações, capacidades, permissões. |
| Orb | `desktop/ainex-local/src/components/NeuralOrb.tsx` | Renderização Three.js/Fiber associada aos estados de sessão e níveis de áudio. |
| Fala | `desktop/ainex-local/src/lib/speech.ts` | Web Speech API (pt-BR) principal, Google Live API como fallback. |
| API Cliente | `desktop/ainex-local/src/lib/api.ts` | Cliente tipado para chat, memórias, aprovações, capacidades, permissões, health. |
| Memória | `memory_api.py`, `memory_store.py`, `memory_adapter.py` | API de memória, contrato de armazenamento, SQLite/FTS5. |
| Governança | `governance/`, `capabilities/`, `permissions/`, `approvals/`, `audit/`, `agent_runtime/` | Catálogo de capabilities, validação, autorização, aprovação de uso único, auditoria, despacho. |

## Fluxos

### Conversa com ações agenticas

1. O usuário envia uma mensagem por voz (Web Speech API) ou texto.
2. O backend recebe `POST /chat/text` com `text`, `tts`, `voice`.
3. O system prompt instrui o LLM Nemotron sobre as ferramentas (capabilities) disponíveis.
4. O LLM analisa a mensagem e pode:
   - Responder diretamente (sem tool), ou
   - Chamar uma tool via function calling.
5. Se houver tool call, o AgentRuntime executa o pipeline de governança:
   - **Registry**: valida se a capability existe, está habilitada, e se recurso/operação são válidos.
   - **Permission Engine**: verifica se o sujeito tem permissão para `recurso:operação:escopo` com nível de risco adequado.
   - **Approval Engine**: se a capability requer aprovação (risco REVERSIBLE/SENSITIVE/DESTRUCTIVE), cria uma solicitação pendente e retorna `ExecutionBlockedError` com `approval_id`. O frontend exibe UI para o usuário aprovar ou rejeitar.
   - **Execução**: o handler da capability é executado em thread pool (4 workers).
   - **Output Validation**: o resultado é validado contra o schema de saída da capability.
   - **Audit**: todas as decisões e resultados são registrados no `AuditEngine`.
6. O resultado da tool é enviado de volta ao LLM para gerar a resposta final.
7. Se `tts=true`, o áudio é gerado pelo Magpie com a voz selecionada na UI.
8. A resposta é retornada ao frontend com `text`, `audio_base64`, `llm_ms`, `tts_ms`, `total_ms`, `tools_called`.

### Memória

`SQLiteMemoryStore` é a implementação única. Usa migrações versionadas, WAL e FTS5. A rota REST e `memory.search` usam o mesmo store e a mesma base local; não há outro banco ou adaptador de memória paralelo. Os dados em `core/ainex-core/data/` são dados locais do usuário e ficam fora do Git.

### Capacidades registradas

| Capability | Risco | Requer aprovação | Recurso | Operações |
|------------|-------|------------------|---------|-----------|
| memory.search | READ | Não | memory | search |
| memory.read | READ | Não | memory | read |
| memory.create | REVERSIBLE | Sim | memory | create |
| memory.update | REVERSIBLE | Sim | memory | update |
| memory.delete | DESTRUCTIVE | Sim | memory | delete |
| system.info | READ | Não | system | info |
| file.read | SENSITIVE | Sim | file | read |
| file.write | DESTRUCTIVE | Sim | file | write |

## Interfaces locais

| Método e rota | Finalidade |
|---------------|------------|
| `GET /health` | Estado do backend e disponibilidade configurada do provedor. |
| `POST /chat/text` | Conversa textual com LLM Nemotron, suporte a function calling e TTS opcional. |
| `GET /approvals/pending` | Lista solicitações de aprovação pendentes. |
| `POST /approvals/{id}/decide` | Aprova ou rejeita uma solicitação de aprovação. |
| `GET /capabilities` | Lista capabilities registradas no AgentRuntime. |
| `GET /permissions` | Lista permissões ativas no Governance Store. |
| `POST /permissions/grant` | Concede uma permissão para um sujeito executar uma capability. |
| `POST /permissions/revoke` | Revoga uma permissão pelo seu ID. |
| `/memories/*` | CRUD, pesquisa, estatísticas e operações de backup/restauração do Memory Core. |

O backend vincula-se a `127.0.0.1:7860`, aceita hosts locais conhecidos, restringe origens CORS e rejeita mutações de origem externa. Todas as rotas também exigem o token aleatório da sessão Tauri, que o host envia no proxy HTTP.

## Dependências de execução

- Python 3.13, FastAPI, Pydantic e Uvicorn.
- Extra Python `voice`: Riva client e SDK OpenAI-compatible usado pelo NVIDIA NIM.
- Tauri 2, Rust, React 18, TypeScript, Vite, Tailwind e Three.js.
- SQLite incluído no Python, com FTS5 disponível na versão usada.
- NVIDIA API key fornecida pelo ambiente do backend; nunca pelo bundle do frontend.

O `pyproject.toml` é a fonte única das dependências Python. `Cargo.lock` e `package-lock.json` são mantidos para reproduzir as dependências do desktop.
