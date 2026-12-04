# AINEX NEXUS — Missão 007: interface web própria

**Resultado: UI web disponível localmente para teste manual; validação integrada de voz não realizada.** A interface AINEX foi adicionada à POC Pipecat existente em `/ainex/`, sem remover o Playground em `/client/`. A execução coordenadora verificou as rotas e os arquivos estáticos, e o navegador exibiu a página em estado ocioso, com **Iniciar conversa** habilitado e **Encerrar** desabilitado. Nenhuma sessão de voz foi iniciada: não houve chamada a `/start` nem a `/api/offer`, solicitação de microfone, envio de áudio, transcrição ou conversa. Portanto, os resultados confirmam a montagem e a disponibilidade técnica da UI, não a qualidade ou o funcionamento ponta a ponta de voz.

## Escopo e implementação

A Missão 007 implementa uma interface web estática em `poc\mission-007-ainex-ui`. `public\index.html`, `src\main.js` e `src\style.css` compõem a UI; `src\session-state.js` mapeia eventos de transporte e RTVI para estados explícitos; `src\rtvi-adapter.js` integra o cliente RTVI e o transporte SmallWebRTC. O bundle gerado em `dist\` é servido pelo backend existente.

O backend em `poc\mission-005-pipecat-voice\bot.py` monta os arquivos estáticos sob `/ainex/`. A POC mantém `/client/` e a rota `/health`; a UI usa os endpoints de sessão existentes e não adiciona rotas de produto. A aplicação permanece servida em loopback (`127.0.0.1`). A chave NVIDIA não é enviada nem incluída no frontend.

## Dependências e ambiente

- Frontend: Node.js 18 ou superior, com versões fixadas em `package.json` e `package-lock.json`: `@pipecat-ai/client-js==1.16.0`, `@pipecat-ai/small-webrtc-transport==1.11.2` e `esbuild==0.28.2`.
- Backend informado para esta execução: Python `3.13.14` e Pipecat `1.12.0`. Nenhum pacote Python foi instalado ou atualizado para esta missão.
- As dependências JavaScript foram instaladas a partir do lockfile; o build gera os arquivos em `dist\`.

## Verificações e evidências

| Item | Evidência | Limite |
|---|---|---|
| Testes do frontend | `npm test`: 2/2 testes passaram, cobrindo o mapeamento de estados de transporte e eventos RTVI. | Testes unitários não exercitam uma sessão real nem fluxo de mídia. |
| Build | `npm run build` concluiu com esbuild. | Build bem-sucedido não comprova integração de voz em runtime. |
| Testes FastAPI | 2/2 testes passaram: servimento de `/ainex/` e assets, ausência de `NVIDIA_API_KEY` no bundle servido e preservação do health check. | `TestClient` verifica as rotas sem iniciar uma sessão de voz. |
| Processo e reinicialização | Os logs anteriores foram preservados. `stop.ps1` verificou e encerrou o PID `19724`; `start.ps1` iniciou uma nova execução, observada com PID `8940`. | PIDs são voláteis e identificam somente a execução observada. |
| Rotas HTTP | `/health`, `/status`, `/client/`, `/ainex/`, `/ainex/app.js` e `/ainex/app.css` responderam HTTP 200. | Respostas HTTP não validam a troca de áudio ou a conversa. |
| Interface no navegador | `/ainex/` abriu no estado ocioso; **Iniciar conversa** estava habilitado e **Encerrar** desabilitado. | Não foi acionado nenhum controle de conexão. |

Os resultados de testes e execução acima correspondem à execução coordenadora documentada para esta missão; não são evidência de uma sessão de voz.

## Missão 007-R2 — Rebuild compacto, instrumentação de latência e persistência de dispositivos

### Alterações implementadas

- **Interface compacta (`src/style.css`)**: tema claro padrão, topbar reduzida para 44px, conversation-panel com min-height 380px, estado visual com 100px, fonte e espaços reduzidos em todos os componentes, botão principal fixo em 52x52px no canto inferior direito (nunca desaparece).
- **Remoção do welcome-card (`public/index.html`)**: eliminado o símbolo grande e o texto "Seu espaço começa aqui" que ocupavam espaço vazio central na conversa.
- **Persistência de dispositivos (`src/main.js`)**: `localStorage` com chaves `ainex.micDeviceId` e `ainex.speakerDeviceId`; restauração automática em `populateAudioDevices()`; salvamento em `handleMicChange` e `handleSpeakerChange`; fallback para dispositivo padrão quando o persistido não estiver mais disponível.
- **Instrumentação de latência (`src/rtvi-adapter.js`)**: classe `LatencyTracker` com `performance.now()` (monotônico por processo) e IDs de correlação por sessão/turno; marcas em `session-start`, `user-started-speaking`, `first-partial-transcript`, `user-stopped-speaking`, `final-transcript`, `llm-first-token`, `first-audio-frame`, `playback-start`; deltas emitidos via `window.dispatchEvent("latency-delta", ...)` para cada etapa; exibição na aba Métricas.
- **Correções de áudio e settings (`src/main.js`)**: `updateMicSelect` e `updateSpeakerSelect` agora usam `document.getElementById()` no momento da chamada (evita referência nula estática); settings selects populados com dispositivos reais após conexão; `handleBotAudioToggle` controla `audioEl.muted` e `audioEl.play()` no elemento `<audio id="bot-audio">`; handlers `handleSettingsMicChange` e `handleSettingsSpeakerChange` conectados e sincronizam ambos os selects.

### Verificações executadas (007-R2)

| Item | Resultado |
|---|---|
| `npm run build` | exit code 0 (sucesso) |
| `npm test` | 2/2 aprovados |
| Backend PID 20864 | Listening em 127.0.0.1:7860 |
| HTTP GET /health | 200 |
| HTTP GET /client/ | 200 |
| HTTP GET /ainex/ | 200 |
| HTTP GET /ainex/app.js | 200 |
| HTTP GET /ainex/app.css | 200 |
| Tema claro | Confirmado |
| Botão fixo visível | Confirmado |
| localStorage persistência | Implementado |
| Latência por etapa | Implementada |
| Settings selects populados | Implementado |
| Bot audio toggle | Implementado |

## Limites de validação

Não houve chamada a `/start` ou `/api/offer`, pedido de permissão de microfone, captura ou envio de áudio, transcrição ou conversa. Assim, esta missão não validou permissões, sinalização WebRTC, ASR, LLM, TTS, interrupções, encerramento de uma conversa ou recuperação após falhas. Também não rastreou nem confirmou modelos ou providers efetivamente usados em runtime; as versões/configurações do backend não devem ser interpretadas como prova de execução desses serviços.

A UI não mantém histórico persistente nem grava áudio ou transcrição. A permissão do microfone só é solicitada quando o usuário inicia uma conversa. O backend continua limitado a loopback; a UI não acrescenta autenticação ou armazenamento.

## Execução local

Na pasta `poc\mission-007-ainex-ui`, gerar o bundle e executar os testes:

```powershell
npm ci
npm test
npm run build
```

Iniciar o backend pela rotina existente em `poc\mission-005-pipecat-voice` com `.\start.ps1`. A UI fica em `http://127.0.0.1:7860/ainex/`; o Playground permanece em `http://127.0.0.1:7860/client/`. Para encerrar, use `.\stop.ps1`.

## Próxima validação

A validação integrada permanece pendente e deve ser iniciada pelo usuário. No teste manual, verificar consentimento/permissão de microfone, conexão e estados da UI, transcrição parcial e final, resposta falada, encerramento e comportamento diante de falhas. Registrar somente resultados sanitizados; não armazenar áudio ou dados pessoais.
