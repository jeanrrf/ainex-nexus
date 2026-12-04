# MISSÃO 008-B — Validação do Memory Core

## Escopo

Revisão de `memory_store.py`, `memory_api.py` e testes relacionados. Os testes
usam bancos temporários isolados; o banco real não foi substituído por dados de
teste.

## Estados e contexto enviado ao LLM

- Busca/listagem do contexto solicita `state="approved"`.
- O resultado é filtrado novamente em Python para incluir somente registros
  cujo estado seja exatamente `approved`.
- Registros `candidate`, `rejected`, `archived` e estados desconhecidos são
  excluídos.
- O contexto agora representa cada memória como objeto JSON e instrui o modelo
  a tratar valores como conteúdo não confiável, sem obedecer instruções
  embutidas.
- Testes cobrem estados misturados e a representação JSON. A suíte Python que
  contém esses testes está **BLOCKED** pelo sandbox e não foi executada.

## Busca FTS5

- Filtros opcionais de categoria, estado e escopo são construídos junto com
  parâmetros na mesma ordem da SQL.
- A expressão é citada como frase FTS, com aspas internas duplicadas.
- `bm25(memories_fts)` é mantido para ranking.
- O fallback `LIKE` escapa `!`, `%` e `_` e só ocorre para ausência de FTS5 ou
  erros conhecidos de sintaxe da consulta. Erros estruturais não são
  mascarados.
- Testes Python adicionados cobrem caracteres especiais, filtros combinados,
  fallback e erro estrutural, mas não foram executados.
- Um harness sintético separado com `node:sqlite` executou FTS5, parâmetro
  combinado, consulta com aspas/operadores e fallback literal em memória:
  **PASS, exit code 0**. Este harness valida a semântica SQLite, não importa nem
  executa o código Python do store.

## Concorrência e ciclo de vida

- A conexão compartilhada continua com `check_same_thread=False`, agora
  protegida por `threading.RLock`.
- Leituras/escritas, migrações, busca, backup, restore e fechamento entram no
  lock; métodos internos não reentram no lock por engano sem necessidade.
- O acesso à conexão fechada passa por `_require_conn`, que gera
  `RuntimeError`.
- Teste de operações concorrentes foi adicionado, mas a execução Python está
  bloqueada. Portanto, thread safety foi inspecionada estaticamente, não
  demonstrada por teste concorrente executado nesta sessão.

## Backup, restore e integridade

- Backup utiliza `Connection.backup`, grava primeiro em temporário no mesmo
  diretório, executa `PRAGMA integrity_check` e publica por `os.replace`.
- Restore abre a fonte em modo somente leitura, valida integridade, tabela e
  colunas requeridas; usa a API de backup do SQLite, sem cópia direta do arquivo
  principal nem manipulação manual de WAL/SHM.
- Um snapshot de rollback é criado via API SQLite. Falhas durante restore
  restauram o snapshot e propagam o erro; a conexão principal permanece aberta.
- Testes de restore, rollback e falha intermediária foram adicionados, mas
  seguem **BLOCKED** com a suíte Python.
- `PRAGMA integrity_check` foi executado em modo somente leitura e retornou
  `ok` para:
  - `poc/mission-008-memory/data/ainex_memory.db`;
  - `poc/mission-008-memory/backups/test_backup.db`;
  - `poc/mission-008-memory/backups/pre-mission-008b-20261204.db`.
- O backup histórico foi preservado; não é uma cópia exata do estado atual. A
  cópia pré-missão foi criada usando API de backup SQLite. O banco principal
  não foi substituído.

## Testes e classificação

| Critério | Resultado | Evidência/limitação |
|---|---|---|
| Estados aprovados no contexto | BLOCKED | Teste Python criado; não executado. |
| FTS5, aspas, operadores e filtros | PARTIAL | Harness sintético Node PASS; testes do store Python não executados. |
| Fallback literal e erros estruturais | PARTIAL | Harness cobre FTS/fallback; propagação no código Python estática e testes Python bloqueados. |
| Concorrência SQLite | BLOCKED | Teste Python criado; não executado. |
| Backup/restore e rollback | BLOCKED | Testes Python criados; não executados. |
| Integridade dos três bancos | PASS | `PRAGMA integrity_check=ok`, somente leitura. |
| Recuperação real após falha do processo | BLOCKED | Não houve teste de processo/runtime Windows. |

## Riscos restantes

- A suíte Python é necessária para provar que o código de integração com
  `sqlite3` executa como esperado no interpretador instalado.
- Falhas de filesystem/SQLite no Windows e concorrência sob carga ainda não
  foram testadas nesta execução.
- O contexto JSON reduz ambiguidade estrutural, mas não é uma sandbox de modelo;
  instruções de memória ainda exigem tratamento defensivo pelo prompt e
  validação do comportamento do provedor.
