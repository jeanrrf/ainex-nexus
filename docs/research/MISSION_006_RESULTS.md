# AINEX NEXUS — Missão 006: consolidação, auditoria e feedback

**Resultado: prontidão local confirmada; revalidação integrada desta execução não realizada.** O usuário relatou que, em testes reais anteriores, o evento `botReady` identificou Pipecat `1.12.0`, o Playground usou SmallWebRTC, a permissão de microfone foi concedida e a conexão chegou ao estado `ready`. A transcrição `pt-BR` funcionou parcialmente, houve respostas em português e síntese falada considerada satisfatória; algumas frases tiveram falhas de reconhecimento. Foi relatada a apresentação: “Eu sou a AINEX NEXUS, uma assistente pessoal em uma prova de conceito.” Esse histórico é declarado pelo usuário, não foi independentemente observado nesta missão e não identifica com certeza todos os serviços/configurações usados. A instância atual foi preservada e verificada; não houve conexão WebRTC, solicitação de microfone, fala, transcrição ou síntese nesta execução.

## Auditoria — fato versus configuração/inferência

O workspace raiz `D:\AINEX_Nexus` não contém metadados Git. Portanto, não há commit próprio da POC a atribuir. A POC customizada está em `poc\mission-005-pipecat-voice`; ela reutiliza a venv de `poc\mission-002-nemotron-voice\.venv`. O checkout upstream separado `research\upstream\nemotron-voice-agent-v2.3.1` estava na tag `v2.3.1`, commit `1f5bd71050d79d94890675800b20533178f28abe`, sem alterações locais. Esse commit identifica o checkout NVIDIA, não o código da POC.

### Níveis de evidência

- **A — execução observada:** PID/listener, respostas HTTP, comando de inicialização e estado desconectado da UI.
- **B — configuração instalada/em código:** serviços, modelos, idiomas, parâmetros de turno e sample rates lidos de `bot.py` e da versão Pipecat instalada. Isso não prova que uma sessão de voz executou cada componente.
- **C — relato/contexto anterior ou agregado:** histórico declarado pelo usuário e contagens de termos nos logs. Preservar a atribuição; não usar como prova independente nem como evidência de uma sessão atual.

### Histórico de voz declarado pelo usuário

O contexto fornecido para esta missão registra, como relato do usuário, que o evento `botReady` mostrou Pipecat `1.12.0`, o Playground estava em SmallWebRTC, a permissão de microfone foi concedida, a conexão chegou a `ready`, houve transcrição parcial em `pt-BR`, respostas em português e síntese falada satisfatória. O usuário relatou falhas de reconhecimento em algumas frases e a resposta de apresentação: “Eu sou a AINEX NEXUS, uma assistente pessoal em uma prova de conceito.” Não há artefatos associados nesta auditoria que confirmem horário, evento, transcrição ou todos os componentes empregados; não atribuir esse histórico a Parakeet, Magpie, Nemotron ou à configuração atual sem evidência. A transcrição parcial e falhas em algumas frases são limitações relatadas. Esse histórico não é invalidado pela ausência de uma nova sessão nesta execução.

| Item | Evidência verificada | Limite |
|---|---|---|
| Entry point/comando | `bot.py`; processo PID 19724 com `--host 127.0.0.1 --port 7860 --transport webrtc`; `start.ps1` confirmou que a instância já estava ativa. | A POC customizada não tem commit próprio. |
| Processo/bind | `Get-NetTCPConnection` identificou PID 19724 escutando em `127.0.0.1:7860`; command line corresponde ao `bot.py` e ao Python da venv. | Snapshot de execução; não prova persistência após reinicialização do Windows. |
| Health/UI | `GET /health` retornou `status=ok` e componentes configurados. `GET /client/` retornou HTTP 200, `text/html`, 527 bytes. A sessão coordenadora observou a UI Playground carregada, desconectada, identificando SmallWebRTC e o controle Connect; não conectou nem solicitou microfone. | HTTP/UI prontos não validam a conversa de voz. A permissão de microfone não foi solicitada/testada nesta missão. |
| Transporte | Código escolhe `create_transport(... "webrtc" ...)`; Pipecat 1.12.0 mapeia essa opção a `SmallWebRTCTransport`. O health reporta `WebRTC`. | Sem sessão criada nem fluxo de mídia exercitado. |
| ASR | Configurado em `bot.py`: NVIDIA Parakeet 1.1B RNNT Multilingual, `pt-BR`, punctuation/interim results; serviço de speech em `grpc.nvcf.nvidia.com:443`; Function ID `71203149-d3b7-4460-8231-1be2543a1fca`. | O modelo e o idioma não foram exercitados com áudio nesta sessão. |
| LLM | Configurado como `nvidia/nemotron-3.5-bolt-e4b`, temperature `0.6`, max tokens `256`; serviço Pipecat usa por padrão `https://integrate.api.nvidia.com/v1`. | Código/configuração não comprova resposta dentro da pipeline; o teste independente da Missão 002 é evidência separada, não deste fluxo. |
| TTS | NVIDIA Magpie TTS Multilingual, `pt-BR`, `Magpie-Multilingual.PT-BR.Isabela`; endpoint `grpc.nvcf.nvidia.com:443`; Function ID `877104f7-e885-42b9-8de8-f6e4c6303969`. | Nenhuma síntese/reprodução nesta sessão. |
| VAD/turnos | `SileroVADAnalyzer` do Pipecat com `sample_rate=16000`, `start_secs=0.2`, `stop_secs=0.35`; interrupções habilitadas; timeout de fim de fala `0.7s`, aguardando transcrição. | Configuração identificada em código, não comportamento observado com voz humana. |
| Taxas de áudio | Entrada `16000 Hz`; saída `24000 Hz` em transporte e pipeline. | Conversão e qualidade sob mídia real não medidas. |
| Credenciais | Código e scripts usam a variável `NVIDIA_API_KEY`; somente o nome é documentado. | Nenhum valor de credencial foi lido, copiado ou incluído. |

O processo foi reportado como ocioso e o listener permaneceu loopback-only. A verificação independente da sessão coordenadora reportou working set ocioso de aproximadamente `74.3 MB` e `1.18 GB` de RAM livre no momento daquela medição; não é uma medição de pico ou de sessão de voz.

## Ambiente e reprodução

- Python: `3.13.14`; pip: `26.1.2`.
- Pacotes principais observados: `pipecat-ai==1.12.0`, `pipecat-ai-prebuilt==1.5.0`, `nvidia-riva-client==2.28.0`, `aiortc==1.17.2`, `onnxruntime==1.24.4`, `fastapi==0.165.0`, `uvicorn==0.55.0`, `websockets==15.0.1`.
- O snapshot integral instalado está em `poc\mission-005-pipecat-voice\requirements-lock.txt`. Foi capturado de uma venv compartilhada existente; não foi instalado/atualizado pacote algum. É pin de versões, não lock com hashes.
- `pip check` retornou `No broken requirements found`.
- Variáveis do procedimento: `NVIDIA_API_KEY` (valor nunca registrado). Logs são gravados em `poc\mission-005-pipecat-voice\logs\`.

Para recriar em ambiente isolado, use Python 3.13, crie `.\.venv` em uma cópia de trabalho de `poc\mission-005-pipecat-voice` e execute `.\.venv\Scripts\python.exe -m pip install -r .\requirements-lock.txt`. O procedimento normal continua sendo `.\start.ps1`; ele prefere essa venv local e não reinstala dependências. Para encerrar, `.\stop.ps1` seleciona somente PIDs que escutam na porta 7860 e cuja linha de comando corresponde ao `bot.py` desta POC. Se a porta pertencer a outro processo, o script falha explicitamente sem pará-lo.

**Não foi feito teste de reinicialização ou recuperação.** A instância preexistente permaneceu ativa; o start script foi invocado somente para seu caminho de detecção/idempotência e saiu sem iniciar processo. O stop script não foi invocado.

## Execução e logs

- Listener observado: `127.0.0.1:7860`, PID `19724`, iniciado em `2026-12-03 00:19:20 -03:00`.
- `GET /health`: `status=ok`, idioma e componentes reportados conforme tabela.
- `GET /client/`: HTTP 200. A observação independente do browser reportou UI desconectada/Connect; nenhuma interação foi feita.
- Permissão do microfone: não solicitada nem testada nesta missão.
- `start.ps1`: `AINEX voice POC is already running ...`; sem processo duplicado ou substituição.
- Metadados dos logs: stdout `43` linhas; stderr `244` linhas, incluindo seis registros warning-level e nenhum registro estruturado error-level. Uma contagem agregada independente encontrou menções a `NvidiaSTTService` (12), `NvidiaTTSService` (43), `NvidiaLLMService` (25), `SmallWebRTC` (77) e termos de Parakeet, Magpie, Nemotron e Silero; `OpenAI` ocorreu seis vezes. Isso é apenas evidência C: nomes em logs não demonstram endpoint/modelo efetivo nem sessão de mídia. Conteúdo bruto não foi copiado; a origem/relevância dos warnings não foi atribuída.

## Ciclo de feedback

Os registros persistentes estão em `voice-feedback.jsonl`, com formato definido em `voice-feedback.schema.json`. A Missão 006 separa o relato histórico do usuário (classificação parcial), a prontidão operacional atual verificada e a revalidação integrada atual não realizada (bloqueada/pendente do usuário). Cada registro contém objetivo, configuração sanitizada, esperado, observado, classificação, evidências, causa, correção, resultado pós-correção e próxima ação. O arquivo `VOICE_KNOWLEDGE_BASE.md` mantém soluções aprovadas, problemas conhecidos e lições aprendidas.

Este mecanismo é operacional e auditável; não é treinamento, fine-tuning ou reinforcement learning. Não registrar tokens, áudio bruto ou dados pessoais.

## Proposta de arquitetura para UI própria (não implementada)

Manter a UI futura desacoplada do motor de voz:

1. **UI web própria:** componentes de conversa e controles de conexão, estados explícitos (`idle`, `connecting`, `connected`, `listening`, `thinking`, `speaking`, `error`, `closed`), permissões de dispositivo e feedback acessível. Não importar serviços ASR/LLM/TTS diretamente no frontend.
2. **API de sessão/controle:** criar, consultar e encerrar sessões; validar origem, autenticação e autorização; nunca retornar a chave NVIDIA. Mapear ciclo de vida e erros do backend em eventos estáveis para a UI.
3. **Adaptador Pipecat por sessão:** manter `Pipeline` e transporte atrás de uma interface própria. Começar com `SmallWebRTCTransport` e mensagens/eventos RTVI; avaliar contrato de sinalização e eventos antes de acoplar componentes de UI ao protocolo interno.
4. **Histórico e feedback separados:** persistir metadados de sessão e transcrições somente com política/consentimento explícitos; por padrão não armazenar áudio bruto. O ledger operacional atual fica separado do histórico do usuário e não altera modelos.
5. **Serviços externos:** ASR/TTS gRPC NVIDIA e LLM HTTP NVIDIA permanecem atrás de adaptadores para facilitar substituição e medição de falhas/latência; VAD local permanece no pipeline enquanto sua qualidade/custo forem adequados.

**Dependências e riscos a validar antes de implementar:** compatibilidade da versão Pipecat e eventos RTVI; negociação ICE/STUN/TURN/WebRTC e requisitos de rede; autorização e CORS; ciclo de vida de sessão e limpeza de recursos; concorrência e conversões `16 kHz`/`24 kHz`; idioma suportado de ponta a ponta; privacidade de envio de áudio/transcrição para NVIDIA; retenção/redação de logs; e gestão segura de credenciais. A exposição permanece em loopback até desenho de autenticação e rede.

**Custos:** ASR/TTS variam com áudio/minutos, LLM com tokens, e TURN/armazenamento/observabilidade podem adicionar custo operacional. Nenhum preço, SLA, limite ou gasto real foi confirmado; consultar contrato/tabela vigente antes de estimar ou ligar uso contínuo. Evitar manter sessões ociosas e instrumentar consumo por sessão, sem registrar conteúdo sensível.

Nenhum layout, frontend, endpoint novo, serviço remoto ou gravação foi implementado nesta missão. A revalidação com a configuração atual permanece pendente e sob controle do usuário.
