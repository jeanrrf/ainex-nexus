# RUNBOOK — Execução do AINEX NEXUS

**Data:** 2026-12-07  
**Objetivo:** Rodar o backend (FastAPI) e o frontend (React + Tauri) localmente sem erros, usando exclusivamente o **terminal integrado do VS Code**.  
**Regra obrigatória:** Nunca usar sandbox. Todo comando executa no terminal integrado do VS Code (`Ctrl + `` ` ou `Terminal > Novo Terminal`).

---

## 1. Pré-requisitos instalados (já presentes na máquina)

| Ferramenta | Versão | Como verificar |
|---|---|---|
| Python | 3.13.14 | `python --version` |
| Ambiente virtual backend | `core/ainex-core/.venv` | `core/ainex-core/.venv\Scripts\python.exe --version` |
| Node.js / npm | (Vite 6.4.6) | `node --version && npm --version` |
| Rust + Cargo | 1.100.1 (GNU) | `rustc --version && cargo --version` |
| MinGW (WinLibs POSIX UCRT) | 16.2.0 | `%LOCALAPPDATA%\Microsoft\WinGet\Packages\BrechtSanders.WinLibs.POSIX.UCRT_*\mingw64\bin` |
| Variável de ambiente | `NVIDIA_API_KEY` | Obrigatória para o LLM/TTS funcionar |

---

## 2. Como rodar o APP COMPLETO (automatizado)

A forma mais simples é usar o script de automação `scripts/run_app.py`, que sobe backend, frontend e Tauri em um único comando, gerencia variáveis de ambiente e encerra tudo limpo com Ctrl+C.

### Execução automatizada (recomendado) — totalmente autônoma

No terminal integrado do VS Code:

```powershell
# 1. Copie o exemplo de variáveis de ambiente (na primeira vez apenas)
copy .env.example .env

# 2. Edite .env e cole sua NVIDIA_API_KEY uma única vez
#    O arquivo fica salvo e é lido automaticamente nas próximas vezes

# 3. Rode o app completo (o script faz TUDO sozinho)
python scripts/run_app.py
```

O script `scripts/run_app.py` é **completamente autônomo**. Ele:

1. **Carrega `.env`** — lê `NVIDIA_API_KEY`, `AINEX_DEV`, etc. uma única vez e repassa para todos os processos
2. **Detecta o venv Python** — se não existir, cria automaticamente em `core/ainex-core/.venv`
3. **Instala dependências Python** — roda `pip install -e ".[voice,dev]"` se o pacote `ainex_core` não estiver instalado
4. **Verifica `node_modules`** — roda `npm install` se estiver faltando
5. **Verifica Rust/Cargo** — aborta com mensagem clara se não encontrar
6. **Adiciona MinGW ao PATH** — necessário para build Tauri com toolchain GNU no Windows
7. **Verifica portas 5173 e 7860** — avisa se já estiverem em uso
8. **Inicia Vite dev server** — frontend na porta 5173 com hot reload
9. **Inicia Tauri** — janela GUI + backend Python na porta 7860, com `NVIDIA_API_KEY` repassada
10. **Encerramento limpo** — Ctrl+C mata todos os processos (Vite, Tauri, Python)

> **Nota:** O arquivo `.env` está no `.gitignore` e **nunca será commitado**. Sua chave NVIDIA fica segura localmente.

> **Dica:** Depois de configurar o `.env` uma vez, basta rodar `python scripts/run_app.py` sempre que quiser iniciar o app. Não precisa mais configurar variáveis manualmente.

### Alternativa: script npm

A partir do diretório do frontend:

```powershell
cd desktop/ainex-local
npm run app
```

---

## 3. Como rodar o BACKEND isolado (sem erros)

O backend é o FastAPI + Pipecat em `core/ainex-core/src/ainex_core/bot.py`, vinculado em `127.0.0.1:7860`.

### Passo a passo (terminal integrado do VS Code)

Abra um terminal integrado e execute:

```powershell
# 1. Vá para o diretório do backend
cd E:\ainex-nexus\core\ainex-core

# 2. Ative as variáveis de ambiente obrigatórias
$env:AINEX_DEV = "1"
$env:PYTHONPATH = "src"
# NVIDIA_API_KEY deve já estar definida no sistema; se não estiver, defina:
# $env:NVIDIA_API_KEY = "sua-chave-aqui"

# 3. Rode o backend com uvicorn (modo servidor sidecar do Tauri)
.venv\Scripts\python.exe -m uvicorn ainex_core.bot:app --host 127.0.0.1 --port 7860
```

### Como verificar que o backend está OK

No **mesmo ou outro terminal integrado**:

```powershell
curl -s http://127.0.0.1:7860/health
```

Resposta esperada:
```json
{"status":"ok","language":"pt-BR","asr":"Parakeet 1.1B RNNT Multilingual","llm":"nvidia/nemotron-3.5-super-vl-120b-a12b","tts":"Magpie TTS Multilingual","voice":"Magpie-Multilingual.PT-BR.Isabela","transport":"WebRTC","provider_configured":true}
```

### Como testar o chat de texto

```powershell
$body = @{text="ola"} | ConvertTo-Json
$client = New-Object System.Net.Http.HttpClient
$content = New-Object System.Net.Http.StringContent($body, [System.Text.Encoding]::UTF8, "application/json")
$task = $client.PostAsync("http://127.0.0.1:7860/chat/text", $content)
$task.Wait()
$resp = $task.Result
$resp.Content.ReadAsStringAsync().Wait()
Write-Host $resp.Content.ReadAsStringAsync().Result
```

Resposta esperada: JSON com `"text"` contendo a resposta da AINEX NEXUS em português.

### Erro comum: 500 / 503 no `/chat/text`

**Causa:** `NVIDIA_API_KEY` não definida no ambiente do backend.  
**Solução:** Sempre exporte `NVIDIA_API_KEY` antes de iniciar o backend. Nunca inicie o backend sem essa variável.

---

## 3. Como rodar o FRONTEND (sem erros)

O frontend é React 18 + TypeScript + Vite, em `desktop/ainex-local`. Pode ser rodado de duas formas:

### Opção A: Apenas o Vite (frontend isolado, porta 5173)

```powershell
cd E:\ainex-nexus\desktop\ainex-local
npm run dev
```

O Vite servirá em `http://localhost:5173/`. Isso é útil para desenvolvimento rápido sem o Tauri.

### Opção B: App completo com Tauri (recomendado)

O Tauri inicia o backend automaticamente e abre a janela GUI. **Requer que o Vite esteja rodando na porta 5173** (o Tauri em modo dev consome `http://localhost:5173` como `devUrl`).

#### Passo a passo (dois terminais integrados separados)

**Terminal 1 — Vite dev server:**

```powershell
cd E:\ainex-nexus\desktop\ainex-local
npm run dev
```

**Terminal 2 — Tauri (app completo):**

```powershell
$env:PATH = "C:\Users\Jean\AppData\Local\Microsoft\WinGet\Packages\BrechtSanders.WinLibs.POSIX.UCRT_Microsoft.Winget.Source_8wekyb3d8bbwe\mingw64\bin;" + $env:PATH
cargo run --locked --manifest-path "E:\ainex-nexus\desktop\ainex-local\src-tauri\Cargo.toml"
```

O Tauri:
1. Compila o Rust (dev profile)
2. Inicia o backend Python automaticamente (com token de sessão)
3. Faz health check na porta 7860
4. Abre a janela GUI do AINEX NEXUS conectada ao Vite na 5173

### Como verificar que o Tauri está OK

- A janela GUI "AINEX NEXUS" deve abrir
- No terminal do Tauri, não deve haver erro de "porta 7860 já em uso" nem de "sessão inválida"
- `http://127.0.0.1:7860/health` responde 200 (com token via Tauri)

---

## 4. Regras Obrigatórias para Agentes (sempre seguir)

1. **Sempre usar terminal integrado do VS Code** (`Terminal > Novo Terminal` ou `Ctrl + `` `). Nunca usar sandbox para executar comandos do projeto.
2. **NVIDIA_API_KEY** deve estar definida antes de iniciar o backend. Nunca commitar essa chave.
3. **AINEX_DEV=1** para desenvolvimento local (bypassa validação de token de sessão).
4. **Porta 7860** = backend; **Porta 5173** = frontend Vite.
5. Se houver processo órfão na porta 7860, encerrar com `Stop-Process -Id <PID> -Force` antes de reiniciar.
6. Todo comando de build/run executa no terminal integrado, jamais em ambiente isolado/sandbox.

---

## 5. Como encerrar tudo

```powershell
Stop-Process -Id <pid_tauri>,<pid_python>,<pid_node> -Force
```

Exemplo (ajuste os PIDs conforme `Get-Process`):
```powershell
Stop-Process -Id 6776,2056,8764 -Force
```

---

## 6. Comandos de validação (qualidade)

Executar no terminal integrado:

| Comando | Diretório | O que valida |
|---|---|---|
| `pytest tests/test_api.py -q` | `core/ainex-core` | Endpoints, CORS, segurança de origem |
| `tsc --noEmit` | `desktop/ainex-local` | Tipagem TypeScript do frontend |
| `cargo build --locked --manifest-path "desktop\ainex-local\src-tauri\Cargo.toml"` | `desktop/ainex-local` | Build Rust/Tauri |
| `npm run build` | `desktop/ainex-local` | Build de produção do frontend |

---

**Mantido por:** Copilot Local — Engineering Agent, AINEX NEXUS  
**Última atualização:** 2026-12-07
