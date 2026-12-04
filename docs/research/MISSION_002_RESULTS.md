# AINEX NEXUS — Missão 002: resultados

## Resumo executivo

O repositório oficial NVIDIA Nemotron Voice Agent foi clonado na tag `v2.3.1`, commit `1f5bd71050d79d94890675800b20533178f28abe`. O checkout original permanece limpo e em detached HEAD na tag. Docker Desktop, Docker Engine e Docker Compose não foram encontrados; por isso, o perfil Cloud do Blueprint e a interface oficial não foram executados. Seguindo a alternativa da missão, foi criada uma venv isolada e instalado `pipecat-ai[nvidia,silero,runner,webrtc,websocket]==1.12.0`; os quatro imports pedidos passaram.

Houve comunicação remota comprovada com o endpoint NVIDIA de chat: nas perguntas simples, ambos os modelos responderam HTTP 200 em português brasileiro via streaming; nas chamadas separadas, ambos emitiram chamadas estruturadas de ferramenta. Não houve execução do teste de voz: ASR, TTS, reprodução, vozes, latência de áudio e interrupção continuam sem evidência empírica nesta máquina.

## 1. Repositório e versão

- URL: https://github.com/NVIDIA-AI-Blueprints/nemotron-voice-agent
- Tag: `v2.3.1`
- Commit: `1f5bd71050d79d94890675800b20533178f28abe`
- Checkout: `D:\AINEX_NEXUS\research\upstream\nemotron-voice-agent-v2.3.1`
- Verificação: `git describe --tags --exact-match` retornou `v2.3.1`; `git status --short --branch` indicou `HEAD (no branch)` sem alterações.

Foram inspecionados `README.md`, `LICENSE`, `THIRD_PARTY_NOTICES.txt`, `pyproject.toml`, `services.yaml`, `examples_registry.yaml`, `docker-compose.yml`, `docs/how-to/configure-asr.md`, `docs/how-to/configure-tts.md` e `docs/how-to/configure-llm.md`. A licença informa Apache-2.0 para código-fonte e CC-BY-4.0 para documentação/skills/assets; o aviso de terceiros reúne licenças de bibliotecas e contêineres.

## 2. Ambiente verificado

| Item | Resultado observado |
|---|---|
| Windows | Windows 11 Pro Insider Preview, 64 bits, versão `10.0.26320`, build `26320` |
| Python | `3.13.14`, executável resolvido em `C:\Users\Jean\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe` |
| RAM visível pelo Windows | `11,71 GB` total; `1,93 GB` disponíveis na medição anterior à instalação |
| Disco D: | `222,76 GB` livres antes e `221,86 GB` após instalar a venv |
| Docker Desktop | Não encontrado no caminho padrão nem no PATH |
| Docker Engine | Não verificável/indisponível: CLI `docker` ausente |
| Docker Compose | Não disponível: CLI `docker` ausente |
| WSL | `wsl.exe` disponível; versão padrão reportada como 2; nenhuma distribuição Linux instalada |
| Porta 7860 | Nenhum listener TCP local na verificação |
| `NVIDIA_API_KEY` | Presente nos escopos Process e Machine; ausente no escopo User. Foi verificada somente a presença, nunca o conteúdo. |

Não foram instalados Docker, componentes de WSL ou ferramentas globais. Nenhum arquivo `.env` foi lido.

## 3. Estratégia e configuração

A metadata do Blueprint exige Python `>=3.12,<3.14`; Python `3.13.14` está dentro da faixa. O `pyproject.toml` fixa `pipecat-ai[nvidia,silero,runner,webrtc,websocket,openai]==1.12.0` e lista outras dependências para executar o Blueprint completo. Como o Docker não estava disponível, foi seguida a instrução alternativa da missão — instalar apenas o conjunto Pipecat explicitamente solicitado, sem instalar o restante do aplicativo Blueprint.

- Venv: `D:\AINEX_NEXUS\poc\mission-002-nemotron-voice\.venv`
- Pipecat instalado: `1.12.0`
- Dependências verificadas: `nvidia-riva-client==2.28.0`, `aiortc==1.17.2`, `onnxruntime==1.24.4`, `uvicorn==0.55.0`, `fastapi==0.165.0`, `websockets==15.0.1`.
- Classes importadas com sucesso: `NvidiaSTTService`, `NvidiaTTSService`, `NvidiaLLMService`, `SileroVADAnalyzer`.
- Dependências adicionais declaradas pelo Blueprint para o aplicativo completo (não instaladas neste fallback): `python-dotenv>=1.2.2`, `loguru>=0.7.3`, `pyyaml>=6.0.3`, `opentelemetry-exporter-otlp-proto-http>=1.40.0`, `opentelemetry-exporter-otlp-proto-grpc>=1.40.0`, `langchain-nvidia-ai-endpoints>=1.2.1` e `imageio-ffmpeg>=0.5.1`; o extra `openai` também aparece no requisito Pipecat do Blueprint, mas não fazia parte do comando alternativo solicitado.
- A importação não inicializou modelos nem baixou pesos. Nenhum modelo foi executado na GPU local.

A documentação descreve o perfil Cloud `multilingual-assistant` como CPU-only, usando endpoints NVIDIA Cloud/NVCF. O Compose publica por padrão `${PIPELINE_APP_PORT:-7860}:7860`, que não limita o bind a loopback. Para uma futura execução local, o valor `PIPELINE_APP_PORT=127.0.0.1:7860` deve ser aplicado e conferido com a configuração efetiva do Compose antes de iniciar. Isso não foi executado nesta missão.

## 4. Teste de português por voz

**Não executado.** Sem Docker não foi possível iniciar o perfil Cloud do Blueprint ou sua interface oficial. Consequentemente, não há resultados medidos para reconhecimento de fala, idioma detectado, TTS Magpie, reprodução, tempo até o primeiro áudio ou interrupção; nenhuma voz foi consultada no endpoint. Não atribuir esses resultados com base apenas na documentação.

A documentação consultada indica:

- O catálogo do `multilingual-assistant` oferece Parakeet RNNT Multilingual e Magpie Multilingual para Cloud; a documentação lista `pt-BR` entre os idiomas do Magpie.
- O guia recomenda definir explicitamente o idioma de sessão para ASR multilíngue. O idioma padrão do exemplo é `de-DE`.
- A seleção de idioma na interface resulta da interseção dos serviços ASR/TTS/LLM. Os idiomas declarados para Nemotron Lightning e Bolt E4B no catálogo não incluem português. Portanto, a disponibilidade do fluxo completo `pt-BR` na interface padrão não está comprovada e pode exigir alteração de configuração do aplicativo; os arquivos upstream foram preservados sem alterações.
- A documentação informa que a lista de vozes varia conforme o endpoint e pode ser descoberta em runtime. Nenhuma ID de voz é afirmada como descoberta nesta execução.

## 5. Comparação dos endpoints LLM NVIDIA

Foram feitas quatro chamadas no total ao endpoint compatível com chat completions `https://integrate.api.nvidia.com/v1/chat/completions`: uma solicitação simples em streaming e uma solicitação de chamada de ferramenta para cada modelo. A chave foi usada somente em memória pelo processo e não foi impressa nem registrada.

| Modelo | Pergunta simples em streaming | Chamada estruturada de ferramenta |
|---|---|---|
| `nvidia/nemotron-3-ultra-550b-a55b` | HTTP 200; streaming recebido; primeiro conteúdo em `3,054 s`; total `3,090 s`; resposta: “A capital do Brasil é Brasília.” | HTTP 200; `1,359 s`; emitiu `add_numbers` com argumentos `{"a": 19, "b": 23}` |
| `nvidia/nemotron-3.5-bolt-e4b` | HTTP 200; streaming recebido; primeiro conteúdo em `0,595 s`; total `0,686 s`; resposta: “Brasília é a capital do Brasil.” | HTTP 200; `0,759 s`; emitiu `add_numbers` com argumentos `{"a": 19, "b": 23}` |

As respostas observadas foram curtas, corretas para a pergunta e em português brasileiro. O teste de ferramenta solicitou explicitamente a função (`tool_choice` forçado); validou a emissão do formato estruturado e dos argumentos, mas não mediu seleção autônoma da ferramenta nem executou a função. São amostras pontuais, não um benchmark de qualidade ou latência sustentada. Não foram observados erros de endpoint ou limitações nas quatro chamadas.

## 6. Limitações e problemas encontrados

1. Docker Desktop/Engine/Compose indisponíveis e nenhuma distro WSL instalada; interface e serviços de voz do Blueprint não puderam ser iniciados.
2. A medição do Windows indicou apenas `1,93 GB` de RAM disponível antes da instalação; a venv foi instalada com sucesso, mas esse nível de memória reduz a margem para execução local simultânea de serviços.
3. O catálogo do Blueprint não declara `pt` entre os idiomas suportados pelos LLMs integrados ao exemplo multilíngue, apesar de ASR/TTS multilíngues. A experiência `pt-BR` na UI não foi validada.
4. A comparação usa chamadas pontuais diretas ao endpoint NVIDIA, não o pipeline completo Pipecat/Blueprint.
5. A interface Compose não está limitada a localhost por padrão; qualquer execução futura deve configurar e verificar o bind local antes de abrir o serviço.

## 7. Evidências e comandos executados

Diagnóstico: `Get-CimInstance Win32_OperatingSystem`, `Get-CimInstance Win32_ComputerSystem`, `Get-PSDrive D`, `Get-Command docker`, `Test-Path 'C:\Program Files\Docker\Docker\Docker Desktop.exe'`, `wsl.exe --status`, `wsl.exe --list --verbose`, `Get-NetTCPConnection -LocalPort 7860 -State Listen` e verificação booleana da presença de `NVIDIA_API_KEY` nos escopos Process/User/Machine (sem exibir valor).

Checkout: `git ls-remote --tags --refs https://github.com/NVIDIA-AI-Blueprints/nemotron-voice-agent.git refs/tags/v2.3.1`; `git clone --branch v2.3.1 --depth 1 --single-branch https://github.com/NVIDIA-AI-Blueprints/nemotron-voice-agent.git D:\AINEX_NEXUS\research\upstream\nemotron-voice-agent-v2.3.1`; `git -C <checkout> describe --tags --exact-match`; `git -C <checkout> rev-parse HEAD`; `git -C <checkout> status --short --branch`.

Ambiente e imports: `python -m venv D:\AINEX_NEXUS\poc\mission-002-nemotron-voice\.venv`; `.venv\Scripts\python.exe -m pip install --no-cache-dir "pipecat-ai[nvidia,silero,runner,webrtc,websocket]==1.12.0"`; `pip show pipecat-ai`; importação direta das quatro classes acima. Nenhum comando de execução Docker, download de pesos, commit ou publicação foi realizado.

Teste LLM: quatro requisições HTTP POST ao endpoint acima, duas por modelo, com streaming SSE na pergunta simples e `tool_choice` estruturado na segunda chamada. Os tempos e respostas foram registrados na tabela desta seção; a credencial não foi incluída nos argumentos, saída ou relatório.

## Conclusão

A comunicação com os serviços LLM remotos NVIDIA foi comprovada e os imports Pipecat passaram. A prova de conceito de voz do Blueprint ainda não foi executada por ausência de Docker; portanto, reconhecimento ASR, Magpie TTS, reprodução, idiomas/vozes efetivamente anunciados e interrupção seguem pendentes. Não houve alteração do código upstream, execução local de modelos, instalação do Docker, commit ou publicação remota. A missão encerra-se com esse impedimento documentado e aguarda avaliação do coordenador técnico.


