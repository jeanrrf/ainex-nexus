# MISSÃO 010 — AINEX LOCAL / Neural Orb Interface

> Este relatório preserva o histórico da implementação. Os caminhos `poc/` abaixo eram os da missão na época; a interface vigente está em `desktop/ainex-local/src/components/NeuralOrb.tsx`.

## 1. Objetivo e resultado

Refatorar a tela principal da interface existente para uma experiência desktop
centrada em uma esfera neural animada, preservando a aplicação da Missão 007,
seu transporte e os recursos funcionais.

**Resultado:** a nova tela está integrada ao frontend existente e pronta para
avaliação humana. A tela em espera, o menu, as configurações de áudio, os
eventos e a conversa por texto foram inspecionados no navegador local. A sessão
de voz e a qualidade ASR/LLM/TTS não foram homologadas nesta missão.

## 2. Baseline e preservação

- Repositório: `jeanrrf/ainex-nexus`; branch `master`.
- HEAD inicial: `0fe72ff` (`refactor: update panel visibility logic and remove metrics panel`).
- O working tree estava limpo antes da missão.
- A base da Missão 008-B e o último commit local foram preservados.
- Nenhum arquivo do backend Pipecat, do Memory Core ou do upstream NVIDIA foi
  alterado. Nenhum arquivo foi removido.
- Nenhuma dependência foi adicionada ou atualizada; branch e remote não foram
  modificados; não houve commit, push ou início de sessão de voz.

## 3. Implementação

- A tela inicial agora usa fundo azul-marinho, marca AINEX LOCAL, esfera Canvas
  2D responsiva, estado discreto e controle explícito para iniciar o microfone.
- O menu gaveta começa fechado. Assistente, Configurações e Auditoria abrem a
  tela correspondente; Memória local e Conversa por texto dão acesso aos módulos
  existentes. Os módulos sem implementação são identificados e não executam
  ações.
- Os controles de microfone, alto-falante e mute foram mantidos e movidos para
  Configurações. A solicitação de permissão de microfone continua condicionada
  ao acionamento explícito do botão de voz.
- O motor gráfico é isolado de RTVI e recebe somente estado e níveis de áudio.
  A esfera foi refatorada para um estilo mais realista e futurista: paleta
  neon (ciano, azul elétrico e violeta), nós LED brilhantes com brilho
  pontual, conexões neurais dinâmicas entre nós próximos, quatro órbitas
  elétricas ao redor da esfera, partícula de poeira flutuante, aura difusa
  de glow e anel de reflexo no chão. Usa 110 nós, 90 partículas de fundo,
  `devicePixelRatio` limitado a 1,5, `ResizeObserver`, pausa em aba oculta,
  `prefers-reduced-motion` e encerramento no descarte da página.
- O frontend continua usando `PipecatClient`, `SmallWebRTCTransport` e a rota
  local `/start`; backend, pipeline Pipecat e provedores NVIDIA não foram
  substituídos.

### Mapeamento de estado da esfera

| Estado visual | Estados/callbacks existentes |
|---|---|
| IDLE | Sessão `idle`, `connecting`, `connected` ou `closed`; conectado aparece como “Pronta para ouvir”, sem afirmar que há fala sendo captada. |
| LISTENING | `user-started-speaking` / `vad-user-started-speaking` e `onLocalAudioLevel`. |
| PROCESSING | `user-stopped-speaking`, `bot-llm-started` / `bot-llm-stopped`, mapeados à sessão `thinking`. |
| SPEAKING | `bot-started-speaking` / `bot-tts-started`; `onRemoteAudioLevel` fornece reatividade de saída quando disponível. |
| ERROR | `onError`, `onDeviceError` ou estado de erro do transporte; visual de falha, sem indicar atividade funcional. |

Nenhum evento RTVI novo foi criado ou presumido.

## 4. Arquivos

**Criado**

- `poc/mission-007-ainex-ui/src/neural-orb.js`
- `poc/mission-007-ainex-ui/tests/neural-orb.test.js`
- `docs/MISSION-010-NEURAL-ORB-REPORT.md`

**Modificados**

- `poc/mission-007-ainex-ui/public/index.html`
- `poc/mission-007-ainex-ui/src/main.js`
- `poc/mission-007-ainex-ui/src/session-state.js`
- `poc/mission-007-ainex-ui/src/style.css`
- `poc/mission-007-ainex-ui/tests/session-state.test.js`
- `poc/mission-007-ainex-ui/dist/index.html`
- `poc/mission-007-ainex-ui/dist/app.js`
- `poc/mission-007-ainex-ui/dist/app.css`
- `poc/mission-007-ainex-ui/README.md`
- `README.md`
- `docs/ARCHITECTURE.md`
- `CHANGELOG.md`

**Removidos:** nenhum.

## 5. Validação e evidências

- `npm.cmd run build --prefix poc\mission-007-ainex-ui` — concluído com exit
  code 0; bundle e arquivos `dist/` regenerados.
- `npm.cmd test --prefix poc\mission-007-ainex-ui` — **6 aprovados, 0 falhas**,
  incluindo os estados RTVI existentes, o novo mapeamento da esfera e o limite
  de densidade/encerramento dos observers do Canvas.
- `git -c core.whitespace=cr-at-eol diff --check` — sem erros.
- Navegador em `http://127.0.0.1:7860/ainex/` — tela inicial em `idle`, menu
  inicialmente fechado e botão de voz habilitado; configurações, seletores de
  microfone/alto-falante, auditoria/eventos e conversa por texto visíveis ao
  navegar; item de Segurança informa “ainda não implementado”. Nenhum botão de
  conexão foi acionado.
- `GET http://127.0.0.1:7860/health` — HTTP 200 no serviço que já estava em
  execução; isso não comprova conectividade com NVIDIA nem funcionamento do
  pipeline de voz.

### Suíte Python existente

O ambiente virtual da Missão 005 não contém `pytest`. Para executar os testes,
foi usada a virtualenv local da Missão 002, que reporta FastAPI 0.165.0 e
Pipecat 1.12.0, versões também observadas na virtualenv da Missão 005.

Comando:
`poc\mission-002-nemotron-voice\.venv\Scripts\python.exe -m pytest poc\mission-005-pipecat-voice\tests\ poc\mission-007-ainex-ui\tests\ poc\mission-008-memory\tests\ -q`

**Resultado observado: 15 aprovados e 13 falhas preexistentes fora do escopo
visual.** Doze falhas em testes de memória/API decorrem de `TypeError:
'MemoryRecord' object is not callable` em `SQLiteMemoryStore._locked` durante
`get()`. Uma falha em `test_non_loopback_client_is_rejected` decorre de
`AttributeError` ao acessar `IPv4Address.ipv4_mapped` em `bot.py:97`. A
reexecução isolada dos testes de rotas teve 7 aprovados e a mesma falha. Esses
componentes não foram alterados nesta missão.

## 6. Limitações e riscos

- Não foi iniciada sessão WebRTC, não houve solicitação de permissão do
  microfone e não foi enviado áudio.
- NVIDIA ASR, LLM e TTS não foram exercitados ao vivo; a resposta de `/health`
  não valida conectividade com o provedor.
- A revisão visual automatizada usou navegador em viewport de 1920 × 799; não
  substitui a validação humana do proprietário em Windows 11.
- Permanecem as falhas Python descritas acima, que requerem investigação em
  missão própria antes de atribuir confiança ao Memory Core ou ao bloqueio de
  clientes não loopback.

## 7. Rollback e próximo passo

As alterações de implementação são limitadas ao frontend e à documentação; não
há mudanças de banco, API ou backend. Para reverter, restaurar somente os
arquivos listados como criados/modificados a partir de uma cópia aprovada do
baseline, preservando qualquer alteração local posterior. Nenhuma operação
destrutiva de Git foi executada.

**Próximo passo:** o proprietário pode abrir `http://127.0.0.1:7860/ainex/` e
realizar o teste humano de permissão, sessão de voz, estados, interrupção e
qualidade de áudio. Esta entrega não representa homologação do usuário.
