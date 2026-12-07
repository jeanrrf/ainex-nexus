# Operações locais

## Iniciar

O modo recomendado executa o desktop e gerencia o backend junto com a janela:

```powershell
cd desktop/ainex-local
npm run tauri dev
```

`start_backend.py` só deve ser usado para depuração isolada com `AINEX_SESSION_TOKEN` definido; essa sessão não se conecta ao Tauri. O fluxo operacional integrado é iniciado pela interface desktop.

O serviço gerenciado pelo Tauri escuta em `127.0.0.1:7860`. Health check autenticado: comando `health_check` da interface.

## Encerrar

Feche a janela Tauri para o host encerrar o processo backend que iniciou. Se iniciou o backend pelo terminal, pressione `Ctrl+C` nesse terminal. Não encerre um processo de terceiros que já esteja usando a porta.

## Memória e backup

O SQLite local fica em `core/ainex-core/data/`; o caminho pode ser definido pela configuração do Memory Core. Os arquivos de banco são ignorados pelo Git e devem ser tratados como dados persistentes do usuário. Use os endpoints de backup/restore da API de memória para cópias consistentes; não substitua o banco ativo enquanto o serviço estiver aberto.

## Diagnóstico

| Sintoma | Verificação |
|---|---|
| Backend offline | Leia o detalhe em Configurações. O Tauri valida o interpretador Python, aguarda o `/health` por até 20 segundos e informa o caminho de `backend.log` se o processo encerrar ou exceder o tempo. |
| “Sem sessão” / porta 7860 ocupada | Outra instância respondeu, mas não aceita o token desta janela. Feche a instância AINEX anterior antes de tentar novamente; não encerre processos desconhecidos. |
| NVIDIA não verificada | O estado da chave só é conhecido após um health check autenticado. `Ausente` significa que o backend atual respondeu e confirmou que não recebeu `NVIDIA_API_KEY`; em estado offline/sem sessão, a chave é “Não verificada”. |
| NVIDIA indisponível | Confirme que `NVIDIA_API_KEY` está definida no ambiente que inicia o Tauri. A chave é herdada pelo backend e nunca deve ser colada em logs, terminal compartilhado ou frontend. |
| Microfone/voz indisponível | Revise a permissão de microfone do Windows e do desktop; confira a negociação WebRTC e a conexão de rede com NVIDIA. |
| Interface não atualizada | Execute `npm install` e `npm run build` em `desktop/ainex-local`. |
| Testes ou lint falham | Execute `node scripts/quality.mjs` na raiz. |

## Limites de segurança

A API aceita conexões de loopback e restringe origens do navegador, mas ainda não autentica chamadas entre processos locais. O runtime de capacidades usa cancelamento cooperativo; uma thread que ignora o sinal pode continuar após o timeout. Veja `TECHNICAL_DEBT.md` antes de expor capacidades sensíveis.
