# AINEX NEXUS — Missão 005: resultados

## Resultado

**Ambiente executando; voz ainda não validada.** A aplicação Pipecat está iniciada como processo separado do Copilot, escutando somente em `127.0.0.1:7860`. A interface foi aberta no Chrome e está desconectada, aguardando a primeira ação do usuário. Nenhum áudio, fala, mensagem ou conexão de voz foi iniciado pelo Copilot.

## Arquitetura e componentes

Foi escolhida a aplicação nativa mínima com Pipecat 1.12.0, em vez do perfil Cloud do Blueprint. Ela reutiliza o ambiente virtual existente em `D:\AINEX_NEXUS\poc\mission-002-nemotron-voice\.venv`, sem instalar dependências nesta missão, sem executar modelos locais e sem modificar o checkout NVIDIA.

| Componente | Configuração |
|---|---|
| ASR | NVIDIA Parakeet 1.1B RNNT Multilingual; idioma configurado como `pt-BR`; função `71203149-d3b7-4460-8231-1be2543a1fca` |
| LLM | `nvidia/nemotron-3.5-bolt-e4b`; instrução de sistema para respostas em português brasileiro |
| TTS | NVIDIA Magpie TTS Multilingual; `pt-BR`; voz `Magpie-Multilingual.PT-BR.Isabela`; função `877104f7-e885-42b9-8de8-f6e4c6303969` |
| VAD | Silero VAD local, com detecção de turnos e interrupções habilitadas na configuração |
| Transporte/UI | Pipecat Runner, WebRTC / SmallWebRTC, interface pré-construída |

As consultas anteriores aos catálogos NVIDIA identificaram `pt-BR` no Parakeet e no Magpie, e as vozes Magpie `Diego`, `Isabela` e `Louise`. O endpoint Nemotron foi testado anteriormente de forma independente e respondeu em português. Esses dados não comprovam o funcionamento integrado do pipeline.

## Evidências de execução

- O processo da aplicação iniciou com PID `16272`; o PowerShell de inicialização encerrou normalmente, deixando o servidor em execução independente.
- `GET http://127.0.0.1:7860/health` retornou `status: ok` e identificou idioma/modelos configurados.
- `GET http://127.0.0.1:7860/client/` retornou HTTP 200 e HTML da interface Pipecat.
- A porta 7860 está vinculada somente a `127.0.0.1`.
- A interface aberta no Chrome exibe o botão **Connect** e o estado **Not connected to agent**. Não foi acionado; os controles de dispositivo permanecem desabilitados até a conexão.
- O processo não recebeu áudio nem fez chamadas de transcrição ou síntese. A disponibilidade da variável de ambiente foi verificada pelo script sem revelar ou persistir seu valor.
- Nenhum container Docker ou perfil do Blueprint foi iniciado nesta missão.

## Recursos observados

- Windows reportou 11,71 GB de RAM visível e 0,81 GB livres imediatamente antes de iniciar o servidor.
- Na verificação seguinte, reportou 1,82 GB livres; o processo Python da aplicação tinha working set de aproximadamente 10,9 MB enquanto ocioso.
- O Docker Desktop/WSL estava ativo, mas não foi usado pela arquitetura selecionada.
- Não foram alterados limites do WSL, configurações globais ou aplicações do usuário.

Essas medições representam o servidor ocioso, não o pico durante uma conversa. O ASR, LLM e TTS são serviços remotos; o VAD é local. O consumo durante uso real ainda não foi medido.

## Limitações e estado de validação

- **ASR:** modelo e idioma configurados; não houve áudio nem transcrição de teste.
- **LLM:** resposta em português comprovada apenas no teste independente anterior; a integração com este pipeline não foi exercitada.
- **TTS:** catálogo, idioma e voz configurados; não houve síntese nem reprodução de áudio.
- **VAD/interrupção:** configurados, sem teste com fala humana.
- **NVIDIA API:** variável disponível ao processo e consultas de catálogo previamente realizadas; a conversa real ainda é necessária para comprovar o fluxo ASR → LLM → TTS.
- O botão atual da UI é **Connect**; a solicitação de acesso ao microfone e os controles de áudio só devem aparecer após o usuário iniciar a conexão.

Portanto, **voz validada: não**. A primeira conversa deve ser feita pelo usuário, diretamente na interface.

## Iniciar e encerrar

No PowerShell:

```powershell
& 'D:\AINEX_NEXUS\poc\mission-005-pipecat-voice\start.ps1'
```

O script verifica a chave sem exibi-la, inicia o processo separado e verifica `/health`. Os logs persistem em `D:\AINEX_NEXUS\poc\mission-005-pipecat-voice\logs\`.

Para encerrar somente a aplicação desta POC:

```powershell
& 'D:\AINEX_NEXUS\poc\mission-005-pipecat-voice\stop.ps1'
```

## Primeiro teste humano

1. Na página já aberta em `http://127.0.0.1:7860/client/`, clique em **Connect** quando estiver pronto.
2. Autorize o microfone no navegador se solicitado.
3. Fale naturalmente em português brasileiro e confirme se houve reconhecimento e resposta falada.

O Copilot não conectou a sessão, pediu acesso ao microfone, enviou texto/áudio ou iniciou fala.
