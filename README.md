# AINEX NEXUS

Assistente pessoal para Windows com interface desktop Tauri/React, conversa por voz via Pipecat e NVIDIA, e memória local em SQLite.

## Aplicação

- **Desktop:** Tauri 2, React 18, TypeScript, Vite, Tailwind e Three.js em `desktop/ainex-local/`.
- **Backend:** FastAPI e Pipecat em `core/ainex-core/`.
- **Voz:** SmallWebRTC/RTVI, Whisper small offline (ASR padrão, faster-whisper), NVIDIA Parakeet como fallback (ASR), Nemotron (LLM) e Magpie (TTS).
- **Memória:** SQLite WAL + FTS5 local.
- **Governança:** permissões, aprovações de uso único, auditoria e registry allow-listed. O runtime ainda não é invocado pela conversa do modelo.

Veja [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) para os fluxos e limites atuais.
O mapa completo do workspace e a auditoria da integração Tauri↔Python estão em [docs/AUDITORIA-WORKSPACE-2026-12-06.md](docs/AUDITORIA-WORKSPACE-2026-12-06.md).

## Requisitos

- Windows 11, Python 3.13, Node.js/npm e Rust para compilar o desktop.
- `NVIDIA_API_KEY` no ambiente que inicia o backend para usar NVIDIA.

## Instalação

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e "core/ainex-core[voice,dev]"
cd desktop/ainex-local
npm install
```

## Executar

O modo recomendado inicia o backend pelo próprio desktop:

```powershell
cd desktop/ainex-local
npm run tauri dev
```

O backend é local e não exige tokens de sessão ou códigos de liberação. O desktop gerencia seu ciclo de vida; para depuração isolada, `start_backend.py` também pode ser iniciado diretamente. O serviço permanece vinculado a `127.0.0.1`.

## Qualidade

Na raiz do repositório:

```powershell
node scripts/quality.mjs
```

Esse comando executa Ruff, pytest, compileall e o build React. O build nativo pode ser verificado no diretório `desktop/ainex-local/src-tauri` com `cargo check --locked`.

## Dados locais

O banco do Memory Core em `core/ainex-core/data/` é persistente e ignorado pelo Git. Não o apague ao limpar artefatos de build. A chave NVIDIA não deve ser armazenada no frontend, em logs ou no repositório.
