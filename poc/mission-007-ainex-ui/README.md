# AINEX LOCAL — Neural Orb Interface

Interface desktop local da Missão 010 sobre a POC Pipecat existente. A tela
principal apresenta a esfera neural em Canvas 2D; o Playground continua
disponível em `/client/` e a interface AINEX permanece servida em `/ainex/`.

## Arquitetura e integração

- `public/index.html`, `src/main.js` e `src/style.css` formam a interface web estática e responsiva. A esfera é renderizada separadamente em `src/neural-orb.js`, sem acesso ao pipeline de áudio.
- `src/session-state.js` mapeia somente estados existentes: `listening` para entrada VAD, `thinking` para processamento do turno, `speaking` para fala da AINEX e `error` para falhas reais. Estados de sessão ociosa/conectada mantêm a esfera em `idle`.
- Os níveis `onLocalAudioLevel` e `onRemoteAudioLevel` já expostos pelo adapter controlam a reatividade de entrada e saída, respectivamente. `prefers-reduced-motion` desativa a animação contínua.
- O menu lateral reutiliza as telas atuais de configurações, eventos e memória. Aplicações, janelas, arquivos, navegador, sistema e segurança permanecem identificados como não implementados; não executam ações.
- `src/rtvi-adapter.js` isola a UI do cliente RTVI e do transporte SmallWebRTC. A criação da sessão usa o endpoint existente `/start`; o transporte oficial resolve o `sessionId` para `POST /sessions/{session_id}/api/offer`. Eventos RTVI alimentam estados, transcrições intermediárias/finais e texto da resposta falada.
- `poc/mission-005-pipecat-voice/bot.py` acrescenta somente a montagem estática `/ainex`, sem alterar a pipeline existente, seus serviços, o health check ou `/client/`.
- O navegador conversa apenas com a origem local. A chave NVIDIA não é enviada nem incluída no frontend. Se o usuário iniciar uma conversa, o backend mantém seu fluxo e serviços atuais, que podem gerar custos conforme o uso e o contrato vigente.

## Dependências

Node.js 18 ou superior e npm são usados para gerar o bundle. Versões fixadas em `package.json` e `package-lock.json`:

- [`@pipecat-ai/client-js` 1.16.0](https://www.npmjs.com/package/@pipecat-ai/client-js/v/1.16.0)
- [`@pipecat-ai/small-webrtc-transport` 1.11.2](https://www.npmjs.com/package/@pipecat-ai/small-webrtc-transport/v/1.11.2), peer `client-js ~1.16.0`
- [`esbuild` 0.28.2](https://www.npmjs.com/package/esbuild/v/0.28.2)

A combinação RTVI/SmallWebRTC foi conferida contra as versões dos pacotes publicados e a API disponível no ambiente local (Pipecat 1.12.0 e frontend prebuilt). O lock npm registra dependências transitivas. Nenhum pacote Python foi instalado ou atualizado.

## Compilar e executar

Em PowerShell, na pasta da UI:

```powershell
Set-Location D:\AINEX_Nexus\poc\mission-007-ainex-ui
npm ci
npm test
npm run build
```

O build gera `dist\`, servido pelo processo Pipecat. Para iniciar o backend pela rotina existente, use outro PowerShell:

```powershell
Set-Location D:\AINEX_Nexus\poc\mission-005-pipecat-voice
.\start.ps1
```

Quando iniciado com o código atualizado, acesse `http://127.0.0.1:7860/ainex/`. O Playground permanece em `http://127.0.0.1:7860/client/`. A parada operacional, quando desejada pelo usuário, continua sendo `.\stop.ps1`; os logs da POC ficam em `logs\` e cada inicialização grava nomes exclusivos, sem truncar logs existentes.

Na sessão coordenadora, os logs antigos foram preservados, o PID 19724 de `bot.py` foi verificado e parado com `stop.ps1`; em seguida, `start.ps1` carregou a nova rota. O listener observado passou a ser o PID 8940. `/health`, `/status`, `/client/`, `/ainex/`, `/ainex/app.js` e `/ainex/app.css` responderam HTTP 200. O navegador mostrou a tela em espera, com **Iniciar conversa** habilitado e **Encerrar** desabilitado. Nenhuma sessão de voz foi iniciada: não houve chamada aos endpoints `/start` ou `/api/offer`, solicitação de microfone ou envio de áudio. PIDs são voláteis.

## Segurança, riscos e limites

- A permissão do microfone é solicitada pelo navegador somente quando o usuário aciona **Iniciar conversa**. Abrir a página não solicita permissão e não envia áudio.
- Nenhum áudio ou transcrição é gravado pela UI. O teste integrado ASR → LLM → TTS depende de uma sessão iniciada pelo usuário e não foi feito nesta missão.
- O backend continua limitado a `127.0.0.1`; esta UI não adiciona autenticação, histórico, armazenamento, modelos, provedores ou endpoints de produto.
- Uma sessão de voz usa os serviços existentes no backend e pode ter custo variável de ASR/TTS/LLM. Preços e limites vigentes não foram consultados nem estimados.
- Alterações futuras no mount de `bot.py` exigem uma nova inicialização do backend; o módulo Python não é recarregado automaticamente.

## Validação e limites

O build esbuild e a suíte Node verificam o frontend; testes FastAPI existentes
cobrem `/ainex/`, assets estáticos, `/health` e `/client/`. Esses testes não
substituem sessão WebRTC, uso de microfone ou validação NVIDIA ao vivo.

Endereço local: `http://127.0.0.1:7860/ainex/`. A permissão do microfone só
é solicitada após ação explícita no botão de voz. O teste funcional de voz deve
ser realizado pelo proprietário; esta documentação não indica homologação.
