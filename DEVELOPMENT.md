# Desenvolvimento da AINEX NEXUS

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
| `scripts/` | Rotina reproduzível de qualidade. |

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

## Inicializar

```powershell
cd desktop/ainex-local
npm run tauri dev
```

O host Tauri inicia e encerra o backend Python. `start_backend.py` é apenas para depuração isolada e exige `AINEX_SESSION_TOKEN`; a sessão standalone não é compartilhada com o desktop. Para validar o backend, prefira os testes em `core/ainex-core/tests/`.

## Verificações

Na raiz, `node scripts/quality.mjs` executa Ruff lint/formato, pytest, compileall e build React. Para compilar a camada nativa Tauri:

```powershell
cd desktop/ainex-local/src-tauri
cargo check --locked
```

Não há teste humano automatizado de microfone ou de conversa ao vivo; esse comportamento requer validação do proprietário com as credenciais e dispositivos locais.
