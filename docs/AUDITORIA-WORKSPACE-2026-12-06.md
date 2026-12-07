# Auditoria e mapa do workspace — 2026-12-06

## Conclusão executiva

A interface da imagem foi carregada pelo Tauri, mas isso não comprova que o processo Python iniciou ou que a sessão autenticada entre os dois componentes foi estabelecida. O problema não exige trocar Tauri, React, FastAPI, Pipecat ou NVIDIA: a integração existente é coerente e deve ser preservada.

O acoplamento falhava por uma cadeia concreta no código:

1. `resolve_python()` escolhia o primeiro `python.exe` que **existisse**, priorizando `core/ainex-core/.venv`, embora a instalação documentada crie o ambiente em `.venv/` na raiz.
2. O processo Python era considerado iniciado imediatamente após `spawn()`, sem aguardar o servidor ficar pronto.
3. `App.tsx` ignorava qualquer erro de `start_backend` e convertia qualquer falha de saúde em “offline” e `provider_configured: false`.
4. Uma resposta HTTP “Sessão inválida” na porta 7860 indica que havia um servidor protegido por sessão respondendo, mas não aceita o token usado pelo cliente que fez a consulta. Isso não prova que a chave NVIDIA esteja ausente.

Os dois ambientes virtuais presentes têm `pyvenv.cfg` apontando para um runtime Python sob `WindowsApps`. A tentativa de executar os interpretadores pelo shell desta sessão falhou com “não é possível acessar o arquivo”. Assim, havia evidência de que o candidato prioritário pode não iniciar neste ambiente; a imagem, isoladamente, não identifica qual processo ocupava a porta nem comprova o estado da chave no processo Tauri.

## Decisão técnica

**Manter a arquitetura e substituir somente o controle frágil de inicialização/diagnóstico.** A alteração prioriza o `.venv` documentado na raiz, valida que o interpretador realmente inicializa, aguarda o health autenticado, detecta conflito de porta, propaga erros à interface e deixa de afirmar que a chave está ausente quando o backend não foi autenticado.

Não foi removida autenticação, não foi encerrado processo externo e nenhum dado SQLite foi alterado. O token aleatório continua limitado à vida da sessão Tauri. O backend só é declarado pronto após responder à própria sessão.

## Fluxo real entre as partes

1. `src-tauri/src/main.rs` entra em `app_lib::run()`.
2. `src-tauri/src/lib.rs` gerencia janela, token de sessão, processo Python, health check e proxy HTTP.
3. O comando Tauri inicia `ainex_core.bot --server`, define `PYTHONPATH`, `AINEX_SESSION_TOKEN` e herda a chave NVIDIA presente no ambiente do processo Tauri.
4. `bot.py` inicia FastAPI em `127.0.0.1:7860`; middleware valida host, origem e token.
5. `App.tsx` consulta `health_check`; APIs de chat/memória usam `backend_request`, que injeta o token sem expô-lo ao JavaScript.
6. A voz negocia WebRTC/RTVI; Pipecat encaminha ASR Parakeet → LLM Nemotron → TTS Magpie. Memória SQLite injeta contexto no chat/voz.

## Mapa completo dos caminhos versionados

O inventário abaixo contém os **106 caminhos versionados** em `master` no início da auditoria. `research/upstream/nemotron-voice-agent-v2.3.1` é um gitlink para o commit `1f5bd71050d79d94890675800b20533178f28abe`; o checkout upstream não está inicializado no workspace e o ponteiro foi preservado.

```text
.
├── .github/
│   ├── copilot-instructions.md
│   └── extensions/
│       └── ainex-task-planner/
│           ├── .source-write.lock
│           ├── extension.json
│           └── extension.mjs
├── .gitignore
├── AINEX_Nexus.code-workspace
├── CHANGELOG.md
├── DEVELOPMENT.md
├── OPERATIONS.md
├── PLANO_MESTRE_AINEX_NEXUS.md
├── README.md
├── TECHNICAL_DEBT.md
├── start_backend.py
├── core/
│   └── ainex-core/
│       ├── pyproject.toml
│       ├── src/
│       │   └── ainex_core/
│       │       ├── __init__.py
│       │       ├── bot.py
│       │       ├── voice_benchmark.py
│       │       ├── memory_adapter.py
│       │       ├── memory_api.py
│       │       ├── memory_store.py
│       │       ├── agent_runtime/
│       │       │   ├── __init__.py
│       │       │   └── runtime.py
│       │       ├── approvals/
│       │       │   ├── __init__.py
│       │       │   └── engine.py
│       │       ├── audit/
│       │       │   ├── __init__.py
│       │       │   └── engine.py
│       │       ├── capabilities/
│       │       │   ├── __init__.py
│       │       │   ├── builtins.py
│       │       │   └── registry.py
│       │       ├── governance/
│       │       │   ├── __init__.py
│       │       │   ├── models.py
│       │       │   └── store.py
│       │       ├── migrations/
│       │       │   ├── 001_initial_schema.sql
│       │       │   └── 002_ttl_retention.sql
│       │       └── permissions/
│       │           ├── __init__.py
│       │           └── engine.py
│       └── tests/
│           ├── test_api.py
│           ├── test_governance.py
│           ├── test_governance_hardening.py
│           └── fixtures/
│               └── golden_audio/
│                   ├── 01_comando_curto.wav
│                   ├── 02_pergunta_longa.wav
│                   ├── 03_memoria_ptbr.wav
│                   ├── 04_barge_in.wav
│                   └── 05_ruido_ambiente.wav
├── desktop/
│   └── ainex-local/
│       ├── index.html
│       ├── package.json
│       ├── package-lock.json
│       ├── postcss.config.js
│       ├── tailwind.config.js
│       ├── tsconfig.json
│       ├── tsconfig.node.json
│       ├── vite.config.ts
│       ├── public/
│       │   └── orbs/
│       │       ├── aqua-thumb.webp
│       │       ├── aqua.webp
│       │       ├── flow-thumb.webp
│       │       ├── flow.webp
│       │       ├── halo-thumb.webp
│       │       ├── halo.webp
│       │       ├── wave-thumb.webp
│       │       └── wave.webp
│       ├── src/
│       │   ├── App.tsx
│       │   ├── global.d.ts
│       │   ├── index.css
│       │   ├── main.tsx
│       │   ├── components/
│       │   │   ├── DrawerMenu.tsx
│       │   │   └── NeuralOrb.tsx
│       │   └── lib/
│       │       ├── api.ts
│       │       └── webrtc.ts
│       └── src-tauri/
│           ├── .gitignore
│           ├── Cargo.toml
│           ├── Cargo.lock
│           ├── build.rs
│           ├── tauri.conf.json
│           ├── capabilities/
│           │   └── default.json
│           ├── icons/
│           │   ├── 32x32.png
│           │   ├── 128x128.png
│           │   ├── 128x128@2x.png
│           │   ├── Square30x30Logo.png
│           │   ├── Square44x44Logo.png
│           │   ├── Square71x71Logo.png
│           │   ├── Square89x89Logo.png
│           │   ├── Square107x107Logo.png
│           │   ├── Square142x142Logo.png
│           │   ├── Square150x150Logo.png
│           │   ├── Square284x284Logo.png
│           │   ├── Square310x310Logo.png
│           │   ├── StoreLogo.png
│           │   ├── icon.png
│           │   ├── icon.icns
│           │   └── icon.ico
│           └── src/
│               ├── main.rs
│               └── lib.rs
├── docs/
│   ├── ARCHITECTURE.md
│   ├── DEVELOPMENT-PLAN.md
│   ├── MISSION-010-NEURAL-ORB-REPORT.md
│   ├── MISSION-011-CAPABILITY-GOVERNANCE-REPORT.md
│   ├── MISSION-011-R1-HARDENING-REPORT.md
│   ├── MISSION-011-R2-CONSOLIDATION-REPORT.md
│   ├── MODULE_INVENTORY.md
│   └── research/
│       ├── VOICE_KNOWLEDGE_BASE.md
│       ├── voice-feedback.jsonl
│       └── voice-feedback.schema.json
├── research/
│   └── upstream/
│       └── nemotron-voice-agent-v2.3.1 (gitlink)
└── scripts/
    ├── bench_vanilla_voice.py
    ├── quality.mjs
    └── run_golden_audio.py
```

## Responsabilidade de cada área

| Área | Componentes | Papel e estado |
|---|---|---|
| Raiz e `.github/` | README, desenvolvimento/operações, dívida técnica, changelog/plano; instruções Copilot e extensão do planner | Documentação e ferramentas do workspace. Não são serviços de runtime, exceto a extensão do planner. |
| `core/ainex-core/src/ainex_core/` | `bot.py` | Aplicação FastAPI, middleware local, chat texto, sinalização WebRTC e pipeline Pipecat/NVIDIA. |
| `memory_*` e `migrations/` | adapter, API, store, SQL 001/002 | Contratos e persistência SQLite WAL/FTS5; dados locais ficam em `core/ainex-core/data/`. |
| `agent_runtime/`, `capabilities/`, `permissions/`, `approvals/`, `audit/`, `governance/` | runtime, registro, motores de política/aprovação/auditoria e modelos/store | Base de execução governada. O runtime ainda não é chamado pelo planejador conversacional; não afirmar que o modelo executou ferramentas. |
| `core/ainex-core/tests/` | API, governança, hardening, cinco WAVs | Testes de API, persistência e autorização; fixtures para experimentação de áudio. |
| `desktop/ainex-local/src/` | App, menu, orb, API, WebRTC, CSS e entrada React | Interface, estado, áudio, chat/memória, comunicação com comandos Tauri e transporte de voz. |
| `desktop/ainex-local/src-tauri/` | `main.rs`, `lib.rs`, config, capabilities, ícones | Host Windows, permissões, janela, comandos nativos e supervisão do backend. `lib.rs` é o elo Tauri↔Python. |
| `public/orbs/` | oito imagens WebP | Quatro referências e miniaturas selecionáveis da orb. |
| `docs/` | arquitetura, inventário, plano e relatórios 010/011 | Documentação de arquitetura e histórico de missões; não executa código. |
| `docs/research/` | base de conhecimento e feedback/schema JSONL | Evidência/referência para o trabalho de voz. |
| `scripts/` | quality, golden-audio, benchmark | Qualidade geral e harnesses; os dois scripts de áudio atuais usam métricas placeholder para alguns estágios, não equivalem a benchmark NVIDIA ao vivo. |
| `start_backend.py` | inicializador auxiliar de desenvolvimento | Exige token próprio e falha rápido sem ele; não controla nem compartilha a sessão criada pelo Tauri. O fluxo integrado inicia pelo desktop. |
| `research/upstream/` | gitlink | Referência fixada a uma revisão upstream, sem checkout local; mantida separada do código principal. |

## Diretórios locais, dados e artefatos fora do inventário Git

Esses diretórios são locais/gerados, não dependências de produto versionadas. Contagens observadas durante a inspeção: `src-tauri/target` 7.278 arquivos, `node_modules` 9.714, `core/ainex-core/.venv` 14.396 e `core/ainex-core/data` 3 arquivos. A base SQLite e seus auxiliares WAL/SHM são dados do proprietário; não foram abertos, alterados ou removidos. O `.venv/` da raiz também existe e é o local prescrito nos guias.

Os dois `pyvenv.cfg` locais apontam para um Python sob `WindowsApps`; o primeiro candidato anterior do Tauri era o ambiente aninhado. O workspace não inclui os milhares de arquivos de dependências/build no mapa de código porque são reproduzíveis e não componentes autorais; os diretórios e quantidades ficam registrados acima.

## Evidência e alcance

- A imagem mostra a interface desktop renderizada, backend `offline` e uma afirmação de chave ausente.
- A consulta sem token a `127.0.0.1:7860/health` respondeu `Sessão inválida`: havia um servidor com a proteção de sessão ativo, mas sem autenticação válida para aquela consulta.
- A variável de ambiente da chave estava presente no processo desta inspeção; isso não comprova que o Tauri lançado fora desse processo herdou a variável.
- `git status` inicial: branch `master` alinhada a `origin/master`, sem arquivos não rastreados e com uma alteração preexistente em `src-tauri/src/lib.rs` que adicionava encaminhamento de `NVIDIA_API_KEY`. Essa alteração foi preservada e integrada.
- A inspeção não leu o conteúdo dos bancos locais nem varreu arquivos internos de `.git`, dependências e saídas de build. O mapa lista todos os caminhos rastreados e identifica os artefatos locais relevantes.

## Risco imediato de credencial

Durante uma verificação de ambiente, o valor de `NVIDIA_API_KEY` foi incluído acidentalmente na saída do comando de diagnóstico. O valor não está reproduzido aqui nem foi gravado em código. Trate essa chave como exposta: revogue-a no provedor, crie outra e atualize o ambiente que inicia o Tauri.

## Substituição aplicada e preservação

- **Substituído:** seleção de Python apenas por existência, inicialização sem confirmação e mapeamento de qualquer erro para “offline/chave ausente”.
- **Novo comportamento:** prioriza o ambiente virtual recomendado, testa o interpretador, espera até 20 segundos por health autenticado, distingue conflito de sessão/porta, devolve erro de inicialização e expõe o detalhe no painel. O status NVIDIA fica “Não verificada” quando a sessão/backend não responde.
- **Preservado:** Tauri, React, FastAPI, Pipecat, SmallWebRTC/RTVI, NVIDIA, SQLite, schemas, recursos de áudio, arquivos upstream, locks de dependências e dados locais. Não foi feita migração nem exclusão.

## Validação e limites do relatório

Durante esta auditoria foram criados `docs/AUDITORIA-WORKSPACE-2026-12-06.md` e `desktop/ainex-local/src-tauri/rustfmt.toml`; `start_backend.py` também passou a rejeitar uma sessão standalone sem token. A árvore acima registra os 106 caminhos que já estavam versionados no início, antes destes novos arquivos.

- `cargo fmt --check --manifest-path Cargo.toml`: passou com a configuração Rust de dois espaços existente no código.
- Diagnóstico estático do editor (`problems`) para `App.tsx`, `api.ts` e `lib.rs`: nenhum erro reportado.
- `cargo test --locked`: não chegou a compilar os testes. O build nativo parou em `tauri-winres` porque `windres` não está disponível na toolchain Windows GNU desta sessão.
- `npm run build`: bloqueado pelo PowerShell (`AuthorizationManager`), antes de executar o script npm.
- Testes Python: não executados; os dois executáveis dos venvs não puderam ser iniciados pelo shell (“não é possível acessar o arquivo”).
- `git diff --check` com `core.whitespace=cr-at-eol`: sem whitespace inválido.

A validação de inicialização real ainda requer abrir o aplicativo no Windows com um interpretador executável, chave no ambiente do Tauri e porta 7860 livre. Nenhum teste ao vivo de voz/NVIDIA foi alegado.
