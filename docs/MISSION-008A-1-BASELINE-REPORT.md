# MISSION-008A-1 — Relatório de Baseline Definitivo

**Projeto:** AINEX NEXUS  
**Missão:** 008-A.1 — Diagnóstico e Baseline Definitivo  
**Status:** Concluído (diagnóstico estático; validação dinâmica bloqueada pelo sandbox)  
**Data:** 2026-12-04  
**Workspace:** `D:\AINEX_Nexus`  
**Branch:** `master` (commit local `a780edb`, 1 à frente de `origin/master` `bb99711`)

---

## 1. Ambiente

| Item | Valor |
|------|-------|
| Sistema operacional | Windows 11 |
| Workspace | `D:\AINEX_Nexus` |
| Branch Git | `master` |
| Commit local | `a780edb` (1 à frente de `origin/master` `bb99711`) |
| Remote | `origin` = `https://github.com/jeanrrf/ainex-nexus.git` |
| Python | Bloqueado pelo sandbox (shim WindowsApps e venv inacessíveis) |
| Node.js | Disponível (frontend em `poc/mission-007-ainex-ui`) |
| Banco de dados | SQLite WAL + FTS5 (`poc/mission-008-memory/data/ainex_memory.db`, 57 KB) |
| Arquivo `.env` | Não existe no workspace (apenas `.env.example` em `research/upstream/nemotron-voice-agent-v2.3.1`) |
| Porta do backend | `127.0.0.1:7860` (loopback apenas) |

**Bloqueador de validação dinâmica:** O sandbox impede a execução de Python (tanto o shim do WindowsApps quanto o venv em `poc/mission-002-nemotron-voice\.venv\Scripts\python.exe` retornam "Não é possível o acesso ao arquivo pelo sistema"). Isso impede `pip check`, `pytest`, `ruff`, `mypy`, build do frontend e inicialização do servidor para validação ao vivo.

---

## 2. Estrutura do Projeto

```
D:\AINEX_Nexus\
├── docs/                              # Documentação técnica
│   ├── ARCHITECTURE.md                # Mapa de arquitetura atual
│   ├── MODULE_INVENTORY.md            # Inventário e classificação de módulos
│   ├── PROBLEMS_FOUND.md              # Problemas encontrados na auditoria (Missão 008-A)
│   ├── security-tests-008.md          # Testes e segurança da Missão 008
│   ├── recording-policy-008.md        # Política de gravação de áudio
│   ├── report-008.md                  # Relatório da Missão 008 (Memory Core)
│   ├── RELATORIO_EXECUTIVO.md         # Relatório executivo
│   └── research/                      # Relatórios de missões anteriores (002-007)
├── poc/
│   ├── mission-005-pipecat-voice/     # Backend Python (FastAPI + Pipecat)
│   │   ├── bot.py                     # Orquestrador principal, pipeline de voz, /health, /chat/text
│   │   ├── memory_api.py              # Rotas FastAPI /memories, build_memory_context, backup/restore
│   │   ├── start.ps1                  # Script de inicialização do backend
│   │   ├── stop.ps1                   # Script de parada do backend
│   │   ├── requirements-lock.txt      # Snapshot de dependências Python
│   │   └── logs/                      # Logs de execução
│   ├── mission-007-ainex-ui/          # Frontend web (HTML/JS/CSS + esbuild)
│   │   ├── public/index.html          # Interface AINEX
│   │   ├── src/main.js                # Ponto de entrada JS
│   │   ├── src/rtvi-adapter.js        # Ponte UI ↔ RTVI/WebRTC
│   │   ├── src/session-state.js       # Máquina de estados da sessão
│   │   ├── src/style.css              # Estilos da UI
│   │   ├── scripts/build.mjs          # Build esbuild
│   │   ├── package.json               # Dependências npm
│   │   ├── dist/                      # Assets gerados (servidos via StaticFiles)
│   │   └── tests/                     # Testes frontend
│   ├── mission-008-memory/            # Memory Core (SQLite)
│   │   ├── memory_store.py            # SQLiteMemoryStore (CRUD, FTS5, backup/restore)
│   │   ├── memory_adapter.py          # Interface abstrata MemoryAdapter
│   │   ├── migrations/001_create_memories.sql  # Schema inicial
│   │   ├── data/ainex_memory.db       # Banco de memória (57 KB, WAL/SHM presentes)
│   │   ├── backups/test_backup.db     # Backup de teste (57 KB)
│   │   └── tests/test_memory_store.py # 8 testes unitários
├── requirements.txt                   # Dependências Python (raiz)
├── .gitignore                         # Regras de exclusão (correto)
├── AINEX_Nexus.code-workspace         # Configurações VS Code (modificado localmente)
├── backend_start.log                  # Log do servidor (1594 bytes)
├── CHANGELOG.md
├── DEVELOPMENT.md
├── OPERATIONS.md
├── README.md
└── TECHNICAL_DEBT.md
```

---

## 3. Estado Git

| Item | Valor |
|------|-------|
| Branch atual | `master` |
| Commit local (HEAD) | `a780edb` — `feat: add workspace settings for chat agent and checkpoints` |
| Commit remoto (origin/master) | `bb99711` — `feat: centralizar todo o projeto AINEX NEXUS em um único commit` |
| Diferença | Local está 1 commit à frente do remoto |
| Arquivos modificados (não commitados) | `AINEX_Nexus.code-workspace` |
| Itens ignorados | `.mypy_cache/`, `backend_start.log`, `infrastructure/`, `poc/mission-002-nemotron-voice/`, logs, `node_modules`, `.coverage`, `htmlcov`, `__pycache__`, `.pytest_cache` |
| Ações Git executadas | Apenas leitura (`git status`, `git log`, `git remote -v`, `git ls-remote`). Nenhum `fetch`, `merge`, `reset`, `checkout` ou `push` foi executado (proibido sem autorização). |

---

## 4. Estado Remoto

| Item | Valor |
|------|-------|
| Remote configurado | `origin` = `https://github.com/jeanrrf/ainex-nexus.git` (fetch e push) |
| `origin/master` | `bb99711` |
| Commit local exclusivo | `a780edb` (não enviado ao remoto) |
| Upstream adicional | Nenhum configurado além do origin |
| Sincronização | Local está à frente do remoto; nenhuma operação de sincronização foi realizada |

---

## 5. Inventário de Dados e Segredos

### 5.1 Bancos de dados SQLite

| Caminho | Tamanho | WAL | SHM | Observação |
|---------|---------|-----|-----|------------|
| `poc/mission-008-memory/data/ainex_memory.db` | 57.344 bytes | Sim (0 bytes) | Sim (32.768 bytes) | Banco principal do Memory Core |
| `poc/mission-008-memory/backups/test_backup.db` | 57.344 bytes | Não | Não | Backup de teste |

### 5.2 Segredos e credenciais

| Item | Status |
|------|--------|
| `.env` na raiz | Não existe |
| `NVIDIA_API_KEY` | Não verificada (não impressa, não armazenada no repositório) |
| `.env.example` | Existe apenas em `research/upstream/nemotron-voice-agent-v2.3.1` |
| Credenciais em logs | Não expostas (logs sanitizados) |
| Credenciais no frontend | Não expostas (teste confirma ausência de `NVIDIA_API_KEY` em `app.js`) |

### 5.3 Logs

| Caminho | Tamanho | Observação |
|---------|---------|------------|
| `backend_start.log` (raiz) | 1.594 bytes | Log de inicialização do servidor |
| `poc/mission-005-pipecat-voice/logs/` | Múltiplos arquivos | Logs de execução do backend |

### 5.4 Arquivos grandes / executáveis

Nenhum executável grande ou instalador foi identificado fora de `node_modules/` e `.venv/` (ambos ignorados pelo `.gitignore`).

---

## 6. Segurança

### 6.1 Controles de acesso

- Backend restrito a `127.0.0.1` (localhost apenas). Não exposto em interfaces de rede externas.
- `NVIDIA_API_KEY` restrita ao ambiente do processo backend; nunca exposta ao frontend, nem registrada em logs, nem armazenada em banco.
- Sem Redis, Qdrant ou serviços externos introduzidos.

### 6.2 Riscos identificados (auditoria)

| ID | Risco | Severidade | Status | Detalhes |
|----|-------|------------|--------|----------|
| 5.1 | `.gitignore` corrompido | Baixa | **NÃO CONFIRMADO** | `.gitignore` está correto e bem formatado (contradiz a auditoria) |
| 5.2 | Imports `NvidiaTTSService`/`NvidiaTTSSettings` | Alta | **PARCIALMENTE CONFIRMADO** | Imports existem em `bot.py` (linhas 30-33) e foram verificados estaticamente; não foi possível verificar em tempo de execução (Python bloqueado) |
| 5.3 | `build_memory_context` inclui `candidate` | Média | **CONFIRMADO** | `memory_api.py` linha ~330: `if r.state not in ("approved", "candidate"): continue` — viola regra de que `candidate` não deve entrar no contexto automaticamente |
| 5.4 | Conexão SQLite compartilhada (`check_same_thread=False`) | Média | **CONFIRMADO** | `memory_store.py` linha ~67: conexão única compartilhada entre threads sem lock |
| 5.5 | Restore não trata WAL/SHM explicitamente | Baixa | **CONFIRMADO** | `memory_store.py` `restore()` fecha conexão, copia arquivo via `shutil.copy2`, reconecta — não trata arquivos WAL/SHM |
| 5.6 | Backup/restore aceitam caminhos arbitrários | Alta | **CONFIRMADO** | `memory_api.py` endpoints `/backup` e `/restore` aceitam `destination`/`source` como query params sem validação de caminho — risco de path traversal / acesso arbitrário ao filesystem |

### 6.3 Dados não sensíveis

- Nenhum áudio bruto persistido.
- Nenhuma transcrição identificável armazenada.
- Memory Core armazena apenas metadados textuais de memória (categoria, conteúdo, confiança, origem, estado).
- `voice-feedback.jsonl` tem `credential_values_recorded: false` em todas as entradas.

---

## 7. Dependências

### 7.1 Python (`requirements.txt` na raiz)

```
fastapi
uvicorn
pipecat-ai[websocket,transport-webrtc]>=1.12.0
pydantic>=2.0.0
python-dotenv
requests
aiofiles
```

Observações:
- Sem hashes de integridade.
- Sem versões fixas para a maioria das dependências (apenas `pipecat-ai>=1.12.0` e `pydantic>=2.0.0` têm piso de versão).
- Snapshot baseado em `poc/mission-005-pipecat-voice/requirements-lock.txt`.

### 7.2 Frontend (`poc/mission-007-ainex-ui/package.json`)

| Dependência | Versão | Tipo |
|-------------|--------|------|
| `@pipecat-ai/client-js` | 1.16.0 | production |
| `@pipecat-ai/small-webrtc-transport` | 1.11.2 | production |
| `esbuild` | 0.28.2 | dev |

---

## 8. Testes

### 8.1 Testes existentes

| Arquivo | Quantidade | Tipo | Dependências |
|---------|------------|------|--------------|
| `poc/mission-008-memory/tests/test_memory_store.py` | 8 | Unitários (SQLiteMemoryStore) | Tempfile, não dependem de `NVIDIA_API_KEY` |
| `poc/mission-007-ainex-ui/tests/test_frontend_routes.py` | 2 | Integração (TestClient FastAPI) | Precisam do `dist/` do mission-007 |

### 8.2 Status de execução

| Validação | Status | Motivo |
|-----------|--------|--------|
| `pip check` | **NÃO VERIFICADO** | Python bloqueado pelo sandbox |
| `pytest` (memory_store) | **NÃO VERIFICADO** | Python bloqueado pelo sandbox |
| `pytest` (frontend routes) | **NÃO VERIFICADO** | Python bloqueado pelo sandbox |
| `ruff` | **NÃO VERIFICADO** | Python bloqueado pelo sandbox |
| `mypy` | **NÃO VERIFICADO** | Python bloqueado pelo sandbox |
| Build frontend (esbuild) | **NÃO VERIFICADO** | Não executado nesta sessão |
| Health check `/health` ao vivo | **NÃO VERIFICADO** | Servidor não iniciado (Python bloqueado) |

### 8.3 Evidências históricas (relatórios anteriores)

Conforme `docs/PROBLEMS_FOUND.md` e `docs/security-tests-008.md`, execuções anteriores relataram:
- 9/9 testes unitários `SQLiteMemoryStore` aprovados (sem warnings após correções P1/P4).
- Testes FastAPI/TestClient aprovados.
- Build frontend esbuild exit code 0.
- HTTP GET `/health` → 200.
- HTTP GET `/memories` → 200 (backend em execução).

Essas evidências são de execuções anteriores e não foram reproduzidas nesta sessão devido ao bloqueio do sandbox.

---

## 9. Problemas Confirmados

| ID | Problema | Severidade | Local | Evidência |
|----|----------|------------|-------|-----------|
| C-1 | `build_memory_context` inclui memórias `candidate` no contexto LLM | Média | `poc/mission-005-pipecat-voice\memory_api.py` (~linha 330) | `if r.state not in ("approved", "candidate"): continue` — viola regra 5.3 |
| C-2 | Conexão SQLite compartilhada sem lock (`check_same_thread=False`) | Média | `poc/mission-008-memory\memory_store.py` (linha ~67) | Conexão única compartilhada entre threads |
| C-3 | `restore()` não trata arquivos WAL/SHM | Baixa | `poc/mission-008-memory\memory_store.py` (`restore()`) | Fecha conexão, `shutil.copy2`, reconecta — sem tratamento de WAL/SHM |
| C-4 | Endpoints `/backup` e `/restore` aceitam caminhos arbitrários sem validação | Alta | `poc/mission-005-pipecat-voice\memory_api.py` | Query params `destination`/`source` sem validação de path traversal |
| C-5 | `requirements.txt` sem hashes e sem versões fixas para a maioria das dependências | Baixa | `D:\AINEX_Nexus\requirements.txt` | Sem integridade de build reproduzível |

---

## 10. Problemas Não Reproduzidos / Não Verificados

| ID | Problema | Status | Motivo |
|----|----------|--------|--------|
| NV-1 | Imports `NvidiaTTSService`/`NvidiaTTSSettings` existem na versão instalada do Pipecat | **NÃO VERIFICADO** | Python bloqueado pelo sandbox; não foi possível importar em tempo de execução |
| NV-2 | Todos os 8 testes de `test_memory_store.py` passam | **NÃO VERIFICADO** | Python bloqueado pelo sandbox |
| NV-3 | Testes de rotas frontend passam | **NÃO VERIFICADO** | Python bloqueado pelo sandbox |
| NV-4 | `ruff` check passa com 0 erros | **NÃO VERIFICADO** | Python bloqueado pelo sandbox |
| NV-5 | `mypy` type-check limpo | **NÃO VERIFICADO** | Python bloqueado pelo sandbox |
| NV-6 | Build frontend esbuild exit code 0 | **NÃO VERIFICADO** | Não executado nesta sessão |
| NV-7 | Servidor inicia e `/health` retorna 200 | **NÃO VERIFICADO** | Python bloqueado pelo sandbox; `NVIDIA_API_KEY` não verificada |

---

## 11. Riscos

| Risco | Impacto | Probabilidade | Mitigação recomendada |
|-------|---------|---------------|----------------------|
| Path traversal em `/backup` e `/restore` | Alto | Média | Validar caminhos (apenas dentro de `data/` e `backups/`), rejeitar `..`, caminhos absolutos fora do workspace |
| Concorrência SQLite sem lock | Médio | Média | Adicionar `threading.Lock` ou usar conexão por thread; considerar `check_same_thread=True` com pool |
| `candidate` no contexto LLM | Médio | Alta | Alterar `build_memory_context` para filtrar apenas `state == "approved"` |
| Dependências sem versão fixa | Baixo | Baixa | Fixar versões em `requirements.txt` e adicionar hashes |
| Restore sem tratamento WAL/SHM | Baixo | Baixa | Copiar também `.db-wal` e `.db-shm` ou usar SQLite backup API para restore |

---

## 12. Pendências

| Item | Prioridade | Status |
|------|------------|--------|
| Corrigir `build_memory_context` para excluir `candidate` do contexto LLM | Alta | Pendente |
| Validar caminhos em endpoints `/backup` e `/restore` | Alta | Pendente |
| Adicionar lock de thread ao `SQLiteMemoryStore` | Média | Pendente |
| Tratar WAL/SHM no `restore()` | Baixa | Pendente |
| Fixar versões e adicionar hashes em `requirements.txt` | Baixa | Pendente |
| Executar validação dinâmica (`pip check`, `pytest`, `ruff`, `mypy`, build frontend) | Alta | Bloqueado (sandbox impede Python) |
| Verificar imports `NvidiaTTSService`/`NvidiaTTSSettings` em tempo de execução | Alta | Bloqueado (sandbox impede Python) |

---

## 13. Plano Recomendado

### Fase 1 — Correções de segurança (alta prioridade, sem dependência de Python)

1. **Corrigir `build_memory_context`** em `memory_api.py`: alterar filtro de `("approved", "candidate")` para apenas `("approved")`, conforme regra 5.3.
2. **Validar caminhos em `/backup` e `/restore`** em `memory_api.py`: rejeitar caminhos com `..`, caminhos absolutos fora do workspace, e restringir a diretórios permitidos (`data/`, `backups/`).
3. **Adicionar `threading.Lock`** ao `SQLiteMemoryStore` para proteger a conexão compartilhada (`check_same_thread=False`).

### Fase 2 — Correções de robustez (média prioridade)

4. **Tratar WAL/SHM no `restore()`**: copiar também arquivos auxiliares ou usar SQLite backup API bidirecional.
5. **Fixar versões e adicionar hashes** em `requirements.txt` para reprodução confiável.

### Fase 3 — Validação (bloqueada pelo sandbox)

6. **Solicitar liberação do sandbox** para execução de Python, então rodar:
   - `pip check`
   - `pytest` nos testes de `memory_store` e `frontend_routes`
   - `ruff check` e `ruff format --check`
   - `mypy` nos arquivos Python
   - `npm run build` no frontend
   - Iniciar o servidor e validar `/health` ao vivo

### Fase 4 — Entrega ao arquiteto

7. Apresentar este relatório de baseline para avaliação do Chief Architect antes de prosseguir para a próxima missão.

---

## Classificação dos Achados (resumo)

| Classificação | Quantidade | IDs |
|---------------|------------|-----|
| CONFIRMADO | 5 | C-1, C-2, C-3, C-4, C-5 |
| PARCIALMENTE CONFIRMADO | 1 | 5.2 (imports existem estaticamente, não verificados em runtime) |
| NÃO REPRODUZIDO | 0 | — |
| NÃO VERIFICADO | 7 | NV-1 a NV-7 |
| BLOQUEADO | 7 | NV-1 a NV-7 (mesmo conjunto, bloqueado por sandbox Python) |

---

**Próximo passo:** Aguardar avaliação do Chief Architect sobre este relatório de baseline antes de iniciar correções ou a próxima missão.
