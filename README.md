# AINEX NEXUS

Assistente pessoal autônoma de IA com conversação por voz, arquitetura local-first e inferência híbrida.

## O que é

AINEX NEXUS é uma assistente pessoal desktop para Windows 11, construída do zero com core independente de provedores de IA, memória persistente, identidade própria e capacidade de executar ferramentas. A NVIDIA é a provedora prioritária de inferência remota (ASR Parakeet, LLM Nemotron, TTS Magpie via gRPC/Riva). O runtime de voz é o Pipecat, com transporte SmallWebRTC e eventos RTVI.

## Arquitetura

- **Interface desktop:** Tauri 2.0 (React 18 + TypeScript + Vite 5 + Tailwind + Three.js) em `desktop/ainex-local/`
- **Backend Python:** FastAPI + Pipecat 1.12.0 em `core/ainex-core/`
- **Camada de sessão:** Máquina de estados (IDLE → CONNECTING → CONNECTED → LISTENING → THINKING → SPEAKING → ERROR → CLOSED)
- **Transporte WebRTC:** SmallWebRTC com RTVI
- **Pipeline de voz:** input → ASR → LLM → TTS → output, com processadores de latência e memória
- **Armazenamento:** SQLite (WAL + FTS5) para Memory Core
- **Instrumentação:** Métricas de latência enviadas via RTVI

Consulte `docs/ARCHITECTURE.md` para o mapa completo com diagrama Mermaid.

## Tecnologias

| Camada | Tecnologia | Versão |
|---|---|---|
| Desktop | Tauri | 2.0 |
| Desktop | React | 18 |
| Desktop | TypeScript | — |
| Desktop | Vite | 5 |
| Desktop | Tailwind CSS | — |
| Desktop | Three.js | — |
| Backend | Python | 3.13.14 |
| Backend | FastAPI | — |
| Runtime de voz | Pipecat | 1.12.0 |
| ASR | NVIDIA Parakeet | — |
| LLM | NVIDIA Nemotron-3.5-BOLT-E4B | — |
| TTS | NVIDIA Magpie (Riva gRPC) | — |
| VAD | Silero | — |
| Transporte | SmallWebRTC | 1.11.2 |
| Banco | SQLite | WAL + FTS5 |

## Requisitos

- Windows 11
- Python 3.13
- Node.js + npm (para build do frontend Tauri)
- NVIDIA_API_KEY (credencial do usuário, não armazenada no repositório)

## Instalação

### Backend (Python)

```powershell
# Criar ambiente virtual
python -m venv .venv
.venv\Scripts\Activate.ps1

# Instalar dependências
pip install -r core/ainex-core/requirements.txt
```

### Frontend (Node.js)

```powershell
cd desktop/ainex-local
npm install
npm run build
```

## Inicialização

```powershell
# Backend (PowerShell)
cd core/ainex-core
python -m ainex_core.main

# Frontend (Tauri)
cd desktop/ainex-local
npm run tauri dev
```

## Encerramento

```powershell
# Encerrar o backend Python (Ctrl+C no terminal)
# Encerrar o app Tauri (fechar a janela)
```

## Testes

```powershell
# Backend (Python)
.venv\Scripts\python.exe -m pytest core/ainex-core/tests\

# Frontend (Node.js)
cd desktop/ainex-local
npm test
```

## Endereços locais

| Serviço | URL |
|---|---|
| Health check | http://127.0.0.1:7860/health |
| Memória API | http://127.0.0.1:7860/memories |
| Chat texto | http://127.0.0.1:7860/chat/text |

## Diagnóstico de problemas

- **Backend não inicia:** Verifique se a porta 7860 está livre e se `NVIDIA_API_KEY` está definida.
- **Voz não funciona:** A validação de voz ao vivo requer `NVIDIA_API_KEY` válida. Sem ela, o backend inicia mas a pipeline de voz não responde.
- **Frontend Tauri não builda:** Execute `npm install` e `npm run build` em `desktop/ainex-local/`.

## Documentação

| Documento | Local | Conteúdo |
|---|---|---|
| Arquitetura | docs/ARCHITECTURE.md | Mapa Mermaid, camadas, fluxos, endpoints |
| Missão 010 | docs/MISSION-010-NEURAL-ORB-REPORT.md | Implementação visual, estados, validação e limitações |
| Inventário de módulos | docs/MODULE_INVENTORY.md | Classificação ESSENCIAL/ÚTIL/REDUNDANTE/… |
| Problemas encontrados | docs/PROBLEMS_FOUND.md | Problemas, gravidade, correções |
| Desenvolvimento | DEVELOPMENT.md | Ambiente, lint, type-check, testes, build |
| Operações | OPERATIONS.md | Início, fim, health check, logs, recuperação |
| CHANGELOG | CHANGELOG.md | Missões concluídas e alterações |
| Débitos técnicos | TECHNICAL_DEBT.md | Problemas conhecidos e pendências |

## Preservação

- O upstream NVIDIA em `research/upstream/nemotron-voice-agent-v2.3.1` não é modificado.
- Nenhum projeto existente é alterado sem justificativa técnica.
