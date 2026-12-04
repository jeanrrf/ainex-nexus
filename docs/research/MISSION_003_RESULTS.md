# AINEX NEXUS — Missão 003: Docker Desktop

## Resultado executivo

Docker Desktop `4.101.0` foi baixado do domínio oficial da Docker, validado por assinatura Authenticode e instalado no modo per-user com backend WSL 2. O aplicativo iniciou, o Docker Engine `29.10.1` está operacional como Linux, Docker Compose `v5.8.1` responde e um container oficial `hello-world` foi executado com sucesso sem GPU. Não foi necessário elevar privilégios, habilitar recursos do Windows, reiniciar ou alterar BIOS. O Blueprint NVIDIA não foi iniciado.

## 1. Diagnóstico inicial

- Windows 11 Pro Insider Preview, 64 bits, `10.0.26320` (build `26320.10022` conforme WSL).
- CPU Intel Core i5-12450H, 8 cores / 12 processadores lógicos.
- RAM visível pelo Windows: `11,71 GB`; livres antes da instalação: `0,94 GB`.
- Virtualização: `HypervisorPresent=True`; `systeminfo` informa hipervisor detectado e VBS em execução. As propriedades de virtualização do processador via CIM apareceram como `False`, mas `systeminfo` explica que não exibe os requisitos quando um hipervisor já está ativo. Não foi feita alteração de BIOS.
- Serviço `LanmanServer`: Running / Auto.
- WSL antes da instalação: versão `2.7.10.0`, kernel `6.18.33.2-2`, versão padrão 2, sem distribuições Linux instaladas.
- `Win32_OptionalFeature` reportou `InstallState=1` para `Microsoft-Windows-Subsystem-Linux` e `VirtualMachinePlatform` (habilitados); `HypervisorPlatform` e `Microsoft-Hyper-V-All` estavam em `InstallState=2` (não habilitados, não necessários ao backend WSL 2 escolhido).
- O processo não era administrador. A consulta `Get-WindowsOptionalFeature` falhou sem elevação e o DISM somente leitura retornou erro 740; a consulta WMI confirmou os estados acima. Nenhum recurso foi habilitado ou alterado.
- Espaço livre no início: C: `378,02 GB`; D: `221,86 GB`.
- Docker não estava instalado: sem CLI, registro de desinstalação ou executável nos caminhos de instalação usuais.
- Compatibilidade: a documentação oficial pede Windows 11 Pro 23H2/build 22631 ou posterior, WSL 2.1.5+, SLAT, virtualização por hardware e 8 GB de RAM. Versão do Windows e WSL superam os mínimos; o hipervisor/VBS está ativo. A RAM total visível satisfaz o mínimo, mas a RAM livre observada é baixa.

## 2. Docker Desktop instalado

- Versão: `4.101.0` (arquivo `4.101.0.247714`).
- Versão publicada: 30/11/2026, conforme [release notes oficiais](https://docs.docker.com/desktop/release-notes/).
- Instalação per-user em `C:\Users\Jean\AppData\Local\Programs\DockerDesktop`, registrada em HKCU. Sem instalação all-users e sem serviço privilegiado.
- Backend selecionado pelo instalador: `wsl-2`.
- Instalador oficial: `https://desktop.docker.com/win/main/amd64/247714/Docker%20Desktop%20Installer.exe`, referenciado na documentação Docker.
- Arquivo salvo em `D:\AINEX_NEXUS\infrastructure\installers\DockerDesktopInstaller-4.101.0.exe` (603.889.584 bytes).
- Assinatura Authenticode: `Valid`; signatário `Docker Inc`; thumbprint `B6BD29272B07AD4D0F1322A739499D67CA3BAC3F`.
- SHA-256 local do instalador: `A0B3689ECAB384BD17DB0D34C1AE4C9FF84E3923A309473D42E1D4C7B930A492`.

## 3. Versões e comunicação CLI/Engine

- Docker CLI: `29.10.1`, build `c48360f`.
- Docker Engine: `29.10.1`.
- Docker Compose: `v5.8.1`.
- Contexto: `desktop-linux`.
- `docker info`: `OSType=linux`, `Arch=x86_64`, 12 CPUs; comunicação CLI/Engine confirmada.
- O CLI instalado foi invocado por caminho completo, pois o comando `docker` não apareceu no PATH da sessão PowerShell que já estava aberta antes da instalação. Nenhum PATH global foi editado.

## 4. WSL 2

Após iniciar o Desktop, `wsl --list --verbose` mostrou a distribuição `docker-desktop` em estado Running, versão 2. O Engine Linux iniciou através do backend WSL 2; não foi instalada uma distribuição Linux adicional para o usuário.

## 5. Container de teste

- Imagem: `library/hello-world:latest`, imagem pública oficial do Docker Hub.
- Comando final: `docker run --rm hello-world`, usando um `DOCKER_CONFIG` vazio temporário e `DOCKER_HOST=npipe:////./pipe/docker_engine`, definidos somente no processo do teste.
- Resultado: exit code `0`; saída “Hello from Docker! This message shows that your installation appears to be working correctly.”; imagem `amd64`; digest `sha256:1e4c05b897a751332ce85c7e9449da2d93514ea2dea6dbb0e2753c9e949b2bfa`.
- Executado sem `--gpus` e sem GPU local. O container foi removido pelo `--rm`; nenhum volume foi criado ou limpo. A imagem permanece no cache local (`36,94 kB`); `docker system df` reportou 0 containers, 0 volumes e 0 build cache.

A primeira tentativa, sem o `DOCKER_CONFIG` isolado, falhou porque `docker-credential-desktop` não estava no PATH herdado pela sessão. O helper não foi encontrado nem executado. Não foi lido, exibido ou copiado conteúdo de credenciais. A tentativa seguinte usou uma configuração vazia em `D:\AINEX_NEXUS\infrastructure\docker-test-config-mission003` e a named pipe local, e passou; nenhum arquivo de configuração Docker do usuário foi inspecionado ou alterado.

## 6. Consumo de recursos

Medições observadas durante inicialização/teste, sem aplicação de limites:

| Medida | Resultado |
|---|---:|
| RAM livre do host antes da instalação | `0,94 GB` |
| RAM livre após inicialização do Desktop | `1,04 GB` |
| RAM livre após o container e amostra final | `1,00 GB` e depois `0,89 GB` |
| Working set de `vmmemWSL` | cerca de `896–1.005 MB` |
| Memória total reportada pelo Engine | `938.618.880 bytes` (aprox. `0,87 GiB`) |
| CPU média do host em 10 s após o teste | `10,6%` (inclui todos os processos) |
| CPU dos processos Docker na mesma amostra | aprox. `0,16%` dos 12 cores |
| Espaço livre final | C: `373,76 GB`; D: `220,87 GB` |

A RAM livre abaixo de 1 GB é a principal limitação para a próxima etapa: o container mínimo passou, mas isso não garante folga suficiente para a interface e demais serviços do Blueprint. Não foi criado nem alterado `.wslconfig`, e nenhum limite foi definido. Recomenda-se medir novamente antes de iniciar o Blueprint; se for necessário ajustar memória do WSL, propor e aprovar o valor antes de aplicá-lo.

## 7. Alterações realizadas

- Baixado e mantido no workspace o instalador oficial assinado.
- Instalado Docker Desktop per-user em `%LOCALAPPDATA%` com backend WSL 2.
- Docker criou/iniciou sua distribuição `docker-desktop` no WSL 2.
- Criado o diretório vazio de configuração isolada para o teste em `D:\AINEX_NEXUS\infrastructure\docker-test-config-mission003`.
- Baixada a imagem mínima `hello-world`; container removido automaticamente após execução.
- Nenhuma alteração no checkout NVIDIA, na venv Pipecat, em recursos opcionais do Windows, BIOS, variáveis globais, políticas de segurança ou portas expostas. Não houve reinício, elevação, login Docker, commit ou publicação. Nenhum serviço do Blueprint foi iniciado.

## 8. Pendências e conclusão

Não há autorização administrativa ou reinicialização pendente para a instalação testada. Docker Desktop, Engine, Compose, WSL 2 e o container Linux de teste estão operacionais. A RAM livre baixa deve ser considerada antes de executar o Blueprint em uma missão futura. O Docker CLI foi validado por caminho completo; o PATH da sessão já aberta não foi atualizado manualmente. A execução do Nemotron Voice Agent permanece expressamente fora do escopo desta missão.
