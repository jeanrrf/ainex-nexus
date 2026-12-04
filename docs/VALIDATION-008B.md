# MISSÃO 008-B — Registro de validação

## Regras de classificação

- **PASS:** comando/teste executado e resultado observado conforme esperado.
- **PARTIAL:** evidência limitada a uma camada ou a teste sintético/estático.
- **FAIL:** teste executado e falhou.
- **BLOCKED:** execução não iniciou ou foi impedida pelo ambiente.
- **NOT APPLICABLE:** critério não se aplica à alteração.

Resultados históricos anteriores não são apresentados como testes desta
execução, exceto quando explicitamente identificados como evidência prévia.

## Comandos e resultados observados

| Verificação | Comando/método | Resultado | Exit code / limite |
|---|---|---|---|
| Baseline Git | `git status --short --branch`; `git rev-parse HEAD`; `git branch -vv`; `git remote -v`; `git show-ref --verify refs/remotes/origin/master`; `git rev-list --left-right --count HEAD...origin/master` | PASS | HEAD `50b553b`; `master`; `origin/master` `bb99711`; `2 0`; sem push. |
| Build frontend | `Set-Location poc/mission-007-ainex-ui; npm.cmd run build` | PASS | Exit 0. |
| Testes frontend | `Set-Location poc/mission-007-ainex-ui; npm.cmd test` | PASS | Exit 0; 4 testes aprovados, 0 falhas. Inclui regressão estática de sinks e busca concorrente. |
| Sintaxe `start.ps1` | `[System.Management.Automation.Language.Parser]::ParseFile(...)` | PASS | Exit 0; zero erros de parse. Não inicia o serviço. |
| SQL FTS/fallback sintético | Harness inline `node:sqlite` com DB em memória, FTS5, filtro combinado, aspas/operadores e `LIKE ESCAPE '!'` | PASS | Exit 0; não executa o código Python nem prova integração runtime. |
| Integridade SQLite | `PRAGMA integrity_check` em modo somente leitura nos três arquivos listados abaixo | PASS | Exit 0; todos retornaram `ok`. |
| Whitespace/diff | `git -c core.whitespace=cr-at-eol diff --check` e versão `--cached` | PASS | Exit 0. Configuração trata CRLF do repositório; o bundle gerado mantém LF e Git avisa sobre conversão futura. |
| Desrastreamento operacional | `git ls-files --` para DBs, sidecars e logs | PASS | Zero arquivos nos padrões; verificação separada confirmou cópias físicas. |
| Pytest / testes Python de memória, API e rotas | Invocação da virtualenv existente em `poc/mission-002-nemotron-voice/.venv/Scripts/python.exe` | BLOCKED | O sandbox impediu iniciar o processo. Não foi possível obter exit code do teste. |
| `pip check` / runtime imports | Interpretador da mesma virtualenv | BLOCKED | Processo bloqueado pelo sandbox antes da execução; não é evidência de falha do Python/Windows ou da virtualenv. |
| Serviço/health em runtime | Consulta local de porta/processo e `/health` | BLOCKED | A consulta de processos via CIM foi negada pelo sandbox; nenhum serviço foi iniciado por esta sessão. |
| ASR/LLM/TTS NVIDIA ao vivo | Sem chamada ao provedor | BLOCKED / não validado | Nenhuma credencial foi exibida ou usada; conectividade e qualidade de voz não foram afirmadas. |
| Lint/tipagem Python | Não executados | BLOCKED | Interpretador indisponível pelo bloqueio descrito; ferramentas Python não foram instaladas. |
| Browser E2E/XSS interativo | Não executado | PARTIAL | Build e teste Node estático passaram; não equivale a execução em navegador. |

## Integridade SQLite

`PRAGMA integrity_check` em conexão Node SQLite somente leitura:

- `poc/mission-008-memory/data/ainex_memory.db` — `ok`;
- `poc/mission-008-memory/backups/test_backup.db` — `ok`;
- `poc/mission-008-memory/backups/pre-mission-008b-20261204.db` — `ok`.

O backup histórico não corresponde exatamente ao estado atual; foi mantido sem
substituição. A cópia pré-missão foi produzida por API de backup SQLite.

## Dependências

- `requirements.txt` revisado; `nvidia-riva-client==2.28.0` e `openai==3.62.2`
  declarados diretamente e já presentes no lockfile existente.
- Nenhuma atualização indiscriminada ou instalação de dependências foi feita.
- `pip check` e confirmação de imports/compatibilidade em runtime estão
  **BLOCKED**. Pins declarados não bastam para concluir compatibilidade.
- `npm` build e testes rodaram com dependências já disponíveis; nenhuma
  instalação foi necessária.

## Delegação solicitada

Foram tentados quatro agentes em paralelo para segurança/repositório, memória,
backend/voz e frontend/qualidade. Todos falharam antes de iniciar a análise com
erro de runtime indicando modelo solicitado não suportado. Nenhum resultado ou
alteração foi atribuído a esses agentes; a execução foi feita diretamente.

## Limitações e próximos passos de validação

1. Liberar a execução do interpretador Python existente no sandbox e então
   executar as suítes focadas de memória e API, `pip check` e imports do bot.
2. Com ambiente autorizado e credencial disponível sem expô-la, validar o
   serviço e o pipeline NVIDIA ao vivo; distinguir cada etapa ASR/LLM/TTS.
3. Executar teste HTTP das rotas e teste de browser/E2E, sem tratar a inspeção
   estática como substituta.
4. Repetir inspeção de Git e integridade após as validações, preservando banco,
   backups e logs locais.

Nenhum resultado BLOCKED deve ser promovido a PASS sem execução bem-sucedida e
evidência observável.
