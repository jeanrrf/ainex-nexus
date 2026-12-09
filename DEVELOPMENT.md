# Desenvolvimento e Operações da AINEX NEXUS

## Stack

- Python 3.13, FastAPI, Pydantic, Uvicorn e Pipecat com WebRTC/NVIDIA.
- NVIDIA Parakeet, Nemotron e Magpie para ASR, LLM e TTS.
- Memory Core SQLite com WAL, FTS5 e migrações versionadas.
- Tauri 2/Rust, React 18/TypeScript, Vite, Tailwind e Three.js.

## Estrutura

| Diretório | Conteúdo |
|---|---|
| `core/ainex-core/` | Pacote Python, API, voz, memória, governança e testes. |
| `desktop/ainex-local/` | Interface React e host desktop Tauri. |
| `docs/` | Arquitetura atual e relatórios de missões relevantes. |
| `scripts/` | Rotina reproduzível de qualidade: `audit.mjs` (quality gate), `validate_governance.py` (isolamento da governança) e `voice_metrics.py` (métricas de voz). |

## Preparar o ambiente

Na raiz do repositório:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e "core/ainex-core[voice,dev]"
cd desktop/ainex-local
npm install
```

Defina `NVIDIA_API_KEY` no ambiente de execução para chamadas do provedor. A chave não deve ser gravada em arquivo versionado.

## Executar — Terminal Integrado do VS Code (OBRIGATÓRIO)

**Regra:** Todo comando de execução do backend, frontend e Tauri deve rodar no **terminal integrado do VS Code** (`Terminal > Novo Terminal` ou `Ctrl + `` `). Nunca usar sandbox.

O passo a passo detalhado está em `RUNBOOK_EXECUCAO.md`. Resumo:

### Backend (FastAPI + Pipecat, porta 7860)

```powershell
cd E:\ainex-nexus\core\ainex-core
$env:AINEX_DEV = "1"
$env:PYTHONPATH = "src"
python -m ainex_core.bot --server
```

Verifique: `curl -s http://127.0.0.1:7860/health` → deve retornar `"status":"ok"`.

### Frontend Vite (React, porta 5173)

```powershell
cd E:\ainex-nexus\desktop\ainex-local
npm run dev
```

### App completo com Tauri (janela GUI + backend automático)

**Terminal 1 (Vite):** `npm run dev` em `desktop/ainex-local`

**Terminal 2 (Tauri):**

```powershell
$env:PATH = "C:\Users\Jean\AppData\Local\Microsoft\WinGet\Packages\BrechtSanders.WinLibs.POSIX.UCRT_Microsoft.Winget.Source_8wekyb3d8bbwe\mingw64\bin;" + $env:PATH
cargo run --locked --manifest-path "E:\ainex-nexus\desktop\ainex-local\src-tauri\Cargo.toml"
```

O Tauri inicia o backend Python automaticamente, faz health check e abre a janela GUI.

## Verificações de qualidade

Na raiz, `node scripts/quality.mjs` executa Ruff lint/formato, pytest, compileall e build React. Para compilar a camada nativa Tauri:

```powershell
cd desktop/ainex-local/src-tauri
cargo check --locked
```

Scripts de automação adicionais:

| Script | Finalidade |
|---|---|
| `scripts/audit.mjs` | Quality gate completo (Ruff, pytest, compileall, tsc, vite build, cargo check). |
| `scripts/validate_governance.py` | Valida isolamento da governança (passa 100%). |
| `scripts/voice_metrics.py` | Coleta métricas do Flight Recorder e Prometheus. |

Não há teste humano automatizado de microfone ou de conversa ao vivo; esse comportamento requer validação do proprietário com as credenciais e dispositivos locais.

---

## Operações Locais (Produção/Dia a dia)

### Iniciar

O modo recomendado executa o desktop e gerencia o backend junto com a janela:

```powershell
cd desktop/ainex-local
npm run tauri dev
```

`start_backend.py` pode ser usado para depuração isolada sem tokens de sessão. O fluxo operacional integrado é iniciado pela interface desktop.

O serviço local escuta em `127.0.0.1:7860`. O health check não exige autenticação.

### Encerrar

Feche a janela Tauri para o host encerrar o processo backend que iniciou. Se iniciou o backend pelo terminal, pressione `Ctrl+C` nesse terminal. Não encerre um processo de terceiros que já esteja usando a porta.

### Memória e backup

O SQLite local fica em `core/ainex-core/data/`; o caminho pode ser definido pela configuração do Memory Core. Os arquivos de banco são ignorados pelo Git e devem ser tratados como dados persistentes do usuário. Use os endpoints de backup/restore da API de memória para cópias consistentes; não substitua o banco ativo enquanto o serviço estiver aberto.

### Diagnóstico

| Sintoma | Verificação |
|---|---|
| Backend offline | Leia o detalhe em Configurações. O Tauri valida o interpretador Python, aguarda o `/health` por até 20 segundos e informa o caminho de `backend.log` se o processo encerrar ou exceder o tempo. |
| "Sem sessão" / porta 7860 ocupada | Outra instância respondeu, mas não aceita o token desta janela. Feche a instância AINEX anterior antes de tentar novamente; não encerre processos desconhecidos. |
| NVIDIA não verificada | O estado da chave só é conhecido após um health check autenticado. `Ausente` significa que o backend atual respondeu e confirmou que não recebeu `NVIDIA_API_KEY`; em estado offline/sem sessão, a chave é "Não verificada". |
| NVIDIA indisponível | Confirme que `NVIDIA_API_KEY` está definida no ambiente que inicia o Tauri. A chave é herdada pelo backend e nunca deve ser colada em logs, terminal compartilhado ou frontend. |
| Microfone/voz indisponível | Revise a permissão de microfone do Windows e do desktop; confira a negociação WebRTC e a conexão de rede com NVIDIA. |
| Interface não atualizada | Execute `npm install` e `npm run build` em `desktop/ainex-local`. |
| Testes ou lint falham | Execute `node scripts/quality.mjs` na raiz. |

### Limites de segurança

A API aceita conexões de loopback e restringe origens do navegador, mas ainda não autentica chamadas entre processos locais. O runtime de capacidades usa cancelamento cooperativo; uma thread que ignora o sinal pode continuar após o timeout. Veja `TECHNICAL_DEBT.md` antes de expor capacidades sensíveis.
