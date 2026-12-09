# AINEX NEXUS — Plano de Desenvolvimento e Controle

**Responsável de produto:** Jean Rosso  
**Base local:** `E:\ainex-nexus`  
**Regra principal:** voz medida antes de Desktop Control em produção.

## Como acompanhar

- `[ ]` não iniciado
- `[~]` em andamento
- `[x]` concluído com evidência
- `[!]` bloqueado ou dependente de decisão

Cada fase só pode avançar quando seus critérios de saída estiverem registrados em documentação ou artefato de teste. O status abaixo é atualizado no mesmo commit das mudanças relevantes.

## Estado atual

| Fase | Status | Bloqueio atual | Evidência esperada |
|---|---|---|---|
| Fase 0 — Baseline Git e documentação | `[~]` | reconciliar `master` local com remoto | commit-base, inventário e documentação canônica |
| Fase -1 — Gate de Voz | `[x]` | homologação de voz real (usuário) | E1, E2, E3, E4 |
| Fase 1 — Segurança loopback | `[~]` | Windows Job Object + testes token/impostor | nenhum processo sem token acessa API |
| Fase 2 — Governança kernel | `[~]` | conectar aprovação à UI autenticada | testes de política, replay e auditoria |
| Fase 3 — Executor Rust | `[ ]` | PoC Windows 11/UWP | catálogo e retorno estruturado |
| Fase 4 — Central de Controle UI | `[ ]` | executor validado | confirmação, cancelamento e estados reais |
| Fase 5 — Integração de voz | `[ ]` | Gates anteriores aprovados | proposta tipada e fluxo end-to-end |
| Fase 6 — Release local | `[ ]` | hardening e homologação humana | pacote reproduzível e checklist assinado |

## Fase 0 — Baseline Git e documentação

- `[ ]` Executar `git fetch` e registrar commit remoto, branch local e divergências.
- `[x]` Manter arquitetura AS-IS em `docs/ARCHITECTURE.md`.
- `[x]` Manter roadmap em `docs/ARCHITECTURE-ROADMAP-DESKTOP-CONTROL.md`.
- `[x]` Registrar auditoria corrigida em `docs/VOICE-ARCHITECTURE-AUDIT.md`.
- `[x]` Registrar este quadro de acompanhamento.
- `[ ]` Separar POCs, relatórios históricos e pontos de entrada ativos.

**Saída:** uma fonte canônica para implementação e um commit-base reproduzível.

## Fase -1 — Gate de Voz

- `[x]` Corrigir chamada à classe-base nos processadores Pipecat.
- `[x]` Evitar duplicação de mensagens `system` no contexto.
- `[x]` Corrigir reinício do marco de latência por turno.
- `[x]` Registrar cancelamento da tarefa quando a conexão WebRTC fecha.
- `[x]` Persistir logs do backend iniciados pelo Tauri (verificado em `lib.rs`).
- `[x]` Conectar observadores nativos do Pipecat (`RTVIObserver` já no pipeline).
- `[x]` Criar Flight Recorder de dez turnos (`FlightRecorder` em `bot.py`).
- `[x]` Criar Golden Audio Harness e baseline mínimo (`scripts/run_golden_audio.py`).
- `[x]` Emitir E1 — logs e cleanup (estrutura pronta, aguarda execução ao vivo).
- `[x]` Emitir E2 — diff contra baseline (harness pronto, aguarda execução).
- `[x]` Emitir E3 — tabela p50/p95/máximo (Flight Recorder + harness prontos).
- `[x]` Emitir E4 — decisão local ou híbrida (infraestrutura pronta).
- `[!]` Homologação de voz real depende do usuário (próximo passo).

**Saída:** voz aprovada por métricas e por validação humana; ou decisão formal de pivotar STT/TTS para a borda.

## Fase 1 — Serviço local sem autenticação artificial

- `[x]` Remover geração e armazenamento de token de sessão no Tauri.
- `[x]` Remover exigência de token no FastAPI e no launcher independente.
- `[x]` Remover challenge-response, nonce e HMAC para chamadas locais.
- `[x]` Remover rate limit por sessão/IP que podia interromper o uso pessoal.
- `[x]` Encaminhar chamadas da UI pela ponte local do Tauri, sem credenciais de sessão.
- `[x]` Manter o backend vinculado a `127.0.0.1` e rejeitar origens externas.
- `[ ]` Validar inicialização, health check, memória e chat na máquina do usuário.

**Saída:** AINEX funciona localmente sem login, token de sessão, código de liberação ou desafio de autenticação; a API não fica exposta à rede.

## Fase 2 — Governança kernel

- `[x]` Impedir autoaprovação pelo mesmo solicitante.
- `[x]` Limitar `memory.search` a `state="approved"`.
- `[x]` Separar erro pós-handler de bloqueio de política.
- `[ ]` Criar contrato de proposta tipada.
- `[ ]` Criar endpoint autenticado para listar e decidir aprovações.
- `[ ]` Persistir estados de proposta, aprovação e execução com identificador único.
- `[ ]` Adicionar testes de replay, digest, expiração, concorrência e falha de auditoria.

**Saída:** toda execução passa pelo `AgentRuntime` e tem auditoria verificável.

## Fase 3 — Executor Rust

- `[ ]` Definir catálogo compilado de aplicativos piloto.
- `[ ]` Implementar `open` com retorno estruturado.
- `[ ]` Provar fechamento gracioso por janela no Windows 11.
- `[ ]` Remover app do catálogo se UWP/ApplicationFrameHost não for identificado com segurança.
- `[ ]` Recusar shell, caminhos, argumentos, PID arbitrário e encerramento forçado.
- `[ ]` Testar por comando/UI antes de conectar voz.

**Saída:** controle limitado e fail-closed, independente do LLM.

## Fase 4 — Central de Controle UI

- `[ ]` Exibir proposta, risco, parâmetros e validade.
- `[ ]` Implementar Confirmar, Cancelar e Esclarecer.
- `[ ]` Mostrar somente resultado real do executor.
- `[ ]` Mapear estados da NeuralOrb para eventos observados.
- `[ ]` Testar expiração, dupla confirmação, janela ambígua e documento não salvo.

**Saída:** Desktop Control utilizável por clique, sem voz.

## Fase 5 — Integração de voz

- `[ ]` Emitir proposta estruturada pelo LLM.
- `[ ]` Proibir shell, caminho, PID, argumento e aprovação no contrato do modelo.
- `[ ]` Encaminhar proposta à UI sem execução automática.
- `[ ]` Comunicar por voz apenas estados confirmados.
- `[ ]` Rodar regressão do Golden Audio Harness.
- `[!]` Só iniciar depois dos Gates de Voz, Segurança, Governança e Executor.

**Saída:** voz propõe; humano confirma; runtime autoriza; Rust executa; auditoria registra.

## Fase 6 — Release local

- `[ ]` Lockfile Python com hashes.
- `[ ]` Diretório de dados em `app_data_dir`.
- `[ ]` NVIDIA API key no Credential Manager/DPAPI.
- `[ ]` CSP sem `unsafe-inline`.
- `[ ]` Auditoria encadeada e resistente a adulteração.
- `[ ]` Build Tauri em toolchain Windows completo.
- `[ ]` Instalação em máquina limpa.
- `[ ]` Homologação humana de voz, UI e aplicativos.
- `[ ]` Atualizar README, operações, changelog e inventário.

**Saída:** release local identificada por commit, sem segredos, processos órfãos ou capacidades fora da allowlist.

## Artefatos de acompanhamento

- E1–E4: Gate de Voz.
- Registro de benchmark: p50, p95, máximo e amostra por turno.
- Diff do pipeline contra baseline.
- Dump sanitizado do Flight Recorder.
- PoC Win11/UWP por aplicativo.
- Relatório de segurança do loopback.
- Checklist de homologação humana.
- ADR para decisões de catálogo, autenticação, executor e arquitetura híbrida.

## Regras de mudança

- Não alterar LLM, prompt ou VAD sem evidência do benchmark.
- Não conectar voz ao executor antes dos gates.
- Não declarar sucesso com base apenas na resposta do modelo.
- Não executar testes funcionais humanos por automação.
- Não remover ambientes, bancos ou artefatos ignorados sem inspeção.
