# AINEX NEXUS — Missão 004: resultados

**Status: BLOQUEADA antes da inicialização.** O perfil Cloud foi preparado e sua configuração validada, mas nenhum serviço foi iniciado. A memória visível ao Docker está abaixo de 1 GiB e não há imagem do Blueprint em cache; portanto, o build e a execução não foram tentados para evitar pressão de memória e risco à estabilidade do Windows. A interface não foi aberta e a voz não foi validada.

## 1. Diagnóstico

| Item | Resultado |
|---|---|
| Docker Desktop | Processo ativo; versão instalada `4.101.0` |
| Docker Engine | `29.10.1`, Linux `x86_64`; CLI comunicando com o Engine |
| Docker Compose | `v5.8.1` |
| WSL | `docker-desktop` em execução, versão 2 |
| RAM visível ao Windows | `11,71 GB` total; livre variou de `1,86 GB` a `2,11 GB` durante as verificações |
| Memória total reportada pelo Docker Engine | `938.622.976 bytes` (aprox. `0,87 GiB`) |
| Working set de `vmmemWSL` | Aproximadamente `0,98 GB` na amostra |
| Disco C: | `373,81 GB` livres |
| Disco D: | `220,87 GB` livres |
| Porta TCP 7860 | Disponível |
| `NVIDIA_API_KEY` | Presente nos escopos Process e Machine; valor nunca lido ou exibido |
| Checkout upstream | Tag `v2.3.1`, commit `1f5bd71`, limpo |

O perfil Cloud não inicia sidecars de modelos; somente o contêiner da aplicação é necessário. Mesmo assim, o Compose exige construir a imagem do Blueprint: o `docker-compose.yml` define `pull_policy: build`, e a imagem `nemotron-voice-agent` não existe localmente. O Dockerfile instala Node.js e dependências do cliente, além das dependências Python. O Engine tem menos de 1 GiB de memória total reportada para esse trabalho e o Windows tinha pouco mais de 2 GiB livres. Não encontrei no guia da tag um requisito mínimo de RAM para o perfil Cloud; dadas as medições e o build ainda necessário, considerei inseguro prosseguir.

## 2. Configuração complementar

Criado `D:\AINEX_NEXUS\poc\mission-004-nemotron-voice\docker-compose.local.yml`, sem alterar arquivos do checkout. A configuração:

- seleciona `multilingual-assistant` com `SERVICE_RECIPE=cloud`;
- passa `NVIDIA_API_KEY` do ambiente do processo ao contêiner, sem persistir seu valor;
- substitui o `env_file: .env` do Compose base por uma lista vazia, pois o `.env` não existe e não foi criado nem lido;
- limita a publicação a `127.0.0.1:7860:7860`;
- usa `PIPELINE_TLS=false` para o endereço HTTP local solicitado.

`docker compose ... --profile multilingual-assistant config --format json` foi validado em memória: serviço Cloud, bind loopback, TLS desativado e variável de chave presente na configuração efetiva. A chave não foi impressa. Nenhum `up`, build, pull de imagem ou serviço foi iniciado. O checkout upstream continua limpo.

## 3. Serviços e compatibilidade de idioma

As escolhas padrão documentadas para o perfil Cloud do exemplo multilíngue são:

| Papel | Serviço/modelo previsto | Estado nesta missão |
|---|---|---|
| ASR | Parakeet 1.1B RNNT Multilingual | Não iniciado nem testado |
| LLM | Nemotron 3.5 Lightning 30B A3B | Não iniciado nesta aplicação |
| TTS | Magpie TTS Multilingual | Não iniciado; catálogo de vozes não consultado |
| VAD | `SileroVADAnalyzer` no pipeline; Smart Turn participa da decisão de término | Presente na implementação, não exercitado |

A matriz oficial de ASR lista `pt-BR` para Parakeet 1.1B RNNT Multilingual; o guia de TTS da tag lista `pt-BR` para Magpie Multilingual. Isso confirma suporte declarado pelos modelos, não acesso funcional aos endpoints nesta execução. Nenhuma voz foi descoberta e nenhum identificador de voz foi presumido.

Há um bloqueio separado no LLM: os metadados do catálogo para os modelos cloud disponíveis no exemplo (`nemotron-lightning` e `nemotron-bolt-4b`) listam `en, de, es, fr, it, ja`; o outro modelo listado não tem entrada cloud nessa configuração. O seletor de idioma do Blueprint calcula a interseção dos idiomas de ASR, TTS e LLM. Assim, `pt-BR` não está disponível no perfil stock e não se deve afirmar compatibilidade ponta a ponta. A Missão 002 registrou respostas simples em português nos endpoints LLM NVIDIA, mas isso não valida o perfil Pipecat/Blueprint nem substitui o suporte declarado pelo catálogo. Nenhuma lista de idiomas foi alterada silenciosamente.

## 4. Estado das APIs e testes

- O acesso ao endpoint LLM NVIDIA foi comprovado anteriormente na Missão 002; não foram feitas novas chamadas nesta missão.
- A variável de credencial está disponível no processo e a configuração Compose a encaminharia ao contêiner.
- A autenticação/execução de ASR e TTS não foi validada; o serviço não foi iniciado.
- Não houve síntese, gravação, transcrição ou reprodução de áudio.
- `docker ps` confirmou zero contêineres em execução. A única imagem local continua sendo `hello-world:latest`; nenhum artefato do Blueprint foi baixado.
- Nenhum teste de navegador ou microfone foi feito. A página não está aberta e não foi solicitada permissão de microfone.

## 5. Impedimentos e recomendação

1. **Memória:** o Windows tinha `2,11 GB` livres na última medição e o Docker Engine reportou somente `0,87 GiB` de memória total. Recomendo não iniciar o build/serviço até o usuário liberar memória fechando apenas aplicativos que escolher e uma nova medição mostrar margem adequada. Como referência operacional (não requisito oficial da NVIDIA), proponho ao menos `4 GB` livres no Windows e `4 GiB` visíveis ao Engine antes de tentar o build.
2. **Configuração WSL:** não inspecionei nem alterei `.wslconfig` ou limites globais. Se, após liberar memória, o Engine continuar abaixo da referência, proponho avaliar `memory=4GB` para WSL; qualquer edição/reinicialização deve aguardar autorização e nova avaliação de estabilidade.
3. **Português ponta a ponta:** mesmo após liberar memória, é necessária uma decisão explícita sobre um LLM/override que permita `pt` no catálogo. Uma configuração externa baseada em respostas LLM já observadas em português pode ser investigada, mas seria customizada e ainda exigiria validação humana; não foi aplicada.
4. **Endpoints de voz:** depois de resolver memória e a escolha do LLM, iniciar o perfil Cloud permitirá validar o prewarm/catálogo TTS. ASR/TTS ainda precisarão de uma verificação de acesso sem enviar áudio; a primeira fala e a validação de reconhecimento/reprodução ficam reservadas ao usuário.

## 6. Comandos e verificações desta missão

- `docker info` (versão, tipo de sistema, arquitetura, CPUs e memória reportada pelo Engine).
- `docker compose version`.
- `wsl.exe --list --verbose`.
- `Get-CimInstance Win32_OperatingSystem` e `Get-CimInstance Win32_LogicalDisk`.
- `Get-NetTCPConnection -LocalPort 7860 -State Listen`.
- Verificação booleana da presença de `NVIDIA_API_KEY` nos escopos Process e Machine; nenhum valor foi mostrado.
- `git describe --tags --exact-match`, `git rev-parse --short HEAD` e `git status --short --branch`.
- `docker compose --profile multilingual-assistant config --format json`, com inspeção em memória dos campos necessários e sem exibir a configuração completa.
- `docker ps` e `docker images`.
- Consulta à documentação oficial NVIDIA de suporte ASR e leitura dos guias e configurações da tag `v2.3.1`.

**Conclusão:** infraestrutura base operacional e overlay local validado, mas o **ambiente não está pronto para teste humano**. Serviços e interface não foram iniciados. **Voz não validada**; a primeira interação continuará sendo exclusivamente do usuário quando os impedimentos forem resolvidos.
