# CHANGELOG.md

Registro das missões e alterações efetivamente concluídas na AINEX NEXUS.

## Missão 001 — Preparação do ambiente de desenvolvimento

- Diagnóstico do ambiente (Windows, Python, Node.js, npm, Git, VS Code, PowerShell, espaço em D:)
- Criação da estrutura de diretórios em D:\AINEX_Nexus
- Criação de `poc-01-voice/README.md`

## Missão 002 — Integração inicial com NVIDIA e Pipecat

- Configuração de ambiente virtual Python
- Dependências para POC de voz

## Missão 003 — Instalação e validação do Docker Desktop e WSL2

- Docker Desktop e WSL2 instalados e validados

## Missão 004 — Preparação da configuração de execução

- Scripts de inicialização e encerramento do backend

## Missão 005 — Implementação da POC de voz com Pipecat, NVIDIA e SmallWebRTC

- Backend Pipecat (bot.py) com pipeline de voz
- Memory API (memory_api.py)
- ASR Parakeet, LLM Nemotron, TTS Magpie, Silero VAD
- SmallWebRTC + RTVI
- Scripts start.ps1 / stop.ps1

## Missão 006 — Auditoria, documentação, feedback operacional e análise arquitetural

- Documentação de missões anteriores
- Análise arquitetural inicial

## Missão 007 — Criação da interface web própria

- Frontend HTML/CSS/JS com aura neural esférica azul
- Abas, chat por texto, painel de memória, métricas
- RTVI adapter, máquina de estados da sessão

## Missão 007-R1 — Correções de paridade funcional e integração

- Correções de microfone
- Correção de duplicação de texto
- Navegação de abas

## Missão 007-R2 — Estabilização, melhorias visuais, persistência de dispositivos e instrumentação de latência

- Persistência de dispositivos via localStorage
- Botão principal fixo
- Instrumentação de latência (LatencyProcessor)
- Atualização de voice-feedback.jsonl
- Atualização de VOICE_KNOWLEDGE_BASE.md

## Missão 008 — Memory Core

- SQLiteMemoryStore com CRUD, FTS5, migrações versionadas
- MemoryAdapter (interface abstrata)
- Migração 001_create_memories.sql
- 9 testes unitários

## Missão 008-A — Technical Excellence Audit (em andamento)

- docs/ARCHITECTURE.md — mapa de arquitetura com Mermaid
- docs/MODULE_INVENTORY.md — inventário e classificação de módulos
- docs/PROBLEMS_FOUND.md — problemas encontrados e correções
- Correção: @validator → @field_validator (Pydantic V2) em memory_api.py (4 ocorrências)
- Correção: import ausente NvidiaTTSService/NvidiaTTSSettings em bot.py (bug F821 real)
- Correção: implicit Optional `req: MemoryUpdateRequest = None` → `req: MemoryUpdateRequest | None = None` em memory_api.py
- Correções ruff: F401/I001/RUF100/SIM102/UP017/UP037/F541 em bot.py, memory_api.py, memory_store.py, memory_adapter.py
- # noqa: BLE001 em 4 blocos except Exception intencionais (graceful degradation)
- # noqa: PYI034 em memory_store.py:370 (falso positivo, já retorna self)
- Ruff check e format: 100% limpos
- Mypy: 1 de 8 erros corrigido (P4), 7 pendentes (documentados em TECHNICAL_DEBT.md)
- Testes de baseline: 13/13 passando (sem warnings de Pydantic deprecated)
- Coverage: 86% no Memory Core
- Build do frontend: aprovado
- DEVELOPMENT.md ✓
- OPERATIONS.md ✓
- TECHNICAL_DEBT.md ✓
- Validação ao vivo do pipeline de voz: backend iniciado com NVIDIA_API_KEY definida; health check OK (ASR Parakeet, LLM Nemotron, TTS Magpie, WebRTC); /ainex/ e /client/ acessíveis; rotas de memória funcionando. P3 resolvido.

## Missão 010 — AINEX LOCAL / Neural Orb Interface

- Nova tela principal imersiva com esfera neural em Canvas 2D e menu gaveta inicialmente fechado.
- Esfera refatorada com estilo realista e futurista: paleta neon (ciano, azul elétrico e violeta), nós LED brilhantes com brilho pontual, conexões neurais dinâmicas entre nós próximos, quatro órbitas elétricas ao redor da esfera, partículas de poeira flutuantes, aura difusa de glow e anel de reflexo no chão.
- Estados visuais derivados da máquina de estados existente e dos callbacks RTVI; níveis locais/remotos reagem aos eventos de áudio já expostos.
- Preservados SmallWebRTC, Pipecat, controles de dispositivos, interrupção, conversa por texto, eventos e memória.
- Módulos sem implementação identificados explicitamente no menu, sem ações simuladas.

## Missão 011-R2 — Consolidação arquitetural

- Removidos o entrypoint de memória isolada, wrappers backend não usados, capability Tauri duplicada, dependência shell sem uso, requisitos Python duplicados e relatórios obsoletos da fase POC.
- Movida a migração SQLite para dentro do pacote Python e declarada como dado instalável.
- Centralizadas dependências e extras de voz/desenvolvimento no `pyproject.toml`.
- Formatados os módulos Python ativos; adicionados estados auditáveis para início, timeout e encerramento tardio; expandida a validação de persistência da memória.
- Atualizada a documentação operacional e arquitetural para descrever o desktop Tauri/React, Pipecat/NVIDIA e Governance Core atuais.
- Dados locais do Memory Core e registros de feedback de voz foram preservados.
