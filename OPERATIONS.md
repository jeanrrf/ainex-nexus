# Operações locais

## Iniciar

O modo recomendado executa o desktop e gerencia o backend junto com a janela:

```powershell
cd desktop/ainex-local
npm run tauri dev
```

Para iniciar o backend sem a interface, na raiz do projeto:

```powershell
.venv\Scripts\python.exe start_backend.py
```

O serviço escuta apenas em `127.0.0.1:7860`. Health check: `http://127.0.0.1:7860/health`.

## Encerrar

Feche a janela Tauri para o host encerrar o processo backend que iniciou. Se iniciou o backend pelo terminal, pressione `Ctrl+C` nesse terminal. Não encerre um processo de terceiros que já esteja usando a porta.

## Memória e backup

O SQLite local fica em `core/ainex-core/data/`; o caminho pode ser definido pela configuração do Memory Core. Os arquivos de banco são ignorados pelo Git e devem ser tratados como dados persistentes do usuário. Use os endpoints de backup/restore da API de memória para cópias consistentes; não substitua o banco ativo enquanto o serviço estiver aberto.

## Diagnóstico

| Sintoma | Verificação |
|---|---|
| Backend offline | Confira `/health`, a porta 7860 e a saída do processo que iniciou o backend. |
| NVIDIA indisponível | Confirme que `NVIDIA_API_KEY` está definida no processo backend. Não cole a chave em logs ou no frontend. |
| Microfone/voz indisponível | Revise a permissão de microfone do Windows e do desktop; confira a negociação WebRTC e a conexão de rede com NVIDIA. |
| Interface não atualizada | Execute `npm install` e `npm run build` em `desktop/ainex-local`. |
| Testes ou lint falham | Execute `node scripts/quality.mjs` na raiz. |

## Limites de segurança

A API aceita conexões de loopback e restringe origens do navegador, mas ainda não autentica chamadas entre processos locais. O runtime de capacidades usa cancelamento cooperativo; uma thread que ignora o sinal pode continuar após o timeout. Veja `TECHNICAL_DEBT.md` antes de expor capacidades sensíveis.
