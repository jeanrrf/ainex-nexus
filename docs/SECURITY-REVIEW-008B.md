# MISSÃO 008-B — Revisão de segurança

## Escopo e método

Revisão estática das alterações de baseline, rotas locais, validação de
caminhos, CORS/Host/Origin, artefatos rastreados e padrões de segredos. Não
houve tentativa de rotação de credenciais, push ou reescrita do histórico.

### Varredura de segredos

Métodos usados durante a execução:

- `git grep` sobre arquivos rastreados na árvore de trabalho;
- `git log -G` para padrões de credenciais nas diferenças do histórico local;
- busca por padrões conhecidos de chaves privadas, GitHub, NVIDIA, AWS, OpenAI,
  Google, JWT e atribuições usuais de segredo;
- inspeção de logs presentes e campos de registros SQLite usando Node, sem
  reproduzir valores no relatório.

**Resultado resumido:** nenhum candidato a segredo foi identificado pelos
padrões aplicados. Isso não equivale a prova de ausência de credenciais.

**Limitações:** não foi usado scanner dedicado, análise de entropia ou
classificador de segredo; `git log -G` é busca textual, e blobs de bancos
SQLite em versões históricas não foram examinados. Os testes não alteraram o
histórico.

## Rotas locais e controle de origem

Implementado/revisado em `poc/mission-005-pipecat-voice/bot.py` e
`start.ps1`:

- bind do runner em `127.0.0.1`;
- `TrustedHostMiddleware` permite somente `127.0.0.1` e `localhost`;
- middleware exige endereço cliente loopback e rejeita mutações com Origin de
  outra origem;
- runner recebe allowlist de origins de `http://127.0.0.1:7860` e
  `http://localhost:7860`.

As proteções mitigam exposição acidental à rede, rebinding de Host e mutações
cross-origin do navegador. **Não há autenticação**: outro processo local pode
chamar as rotas; requisições sem Origin também não são prova de confiança. CORS
não é mecanismo de autenticação e não impede por si só que uma página envie
requisições cujo resultado não possa ler.

Rotas de backup/restore são mutações e dependem do middleware local, além da
validação do caminho. Recomenda-se manter o serviço restrito a loopback e não
tratar os controles atuais como isolamento contra software local não confiável.

## Validação de caminho

`memory_api.py::_validate_path_param`:

1. rejeita valor vazio, NUL e destino que seja symlink;
2. resolve caminho relativo a partir da raiz do projeto e canonicaliza o
   caminho, tratando erros de resolução como HTTP 400;
3. exige que o caminho resolvido seja descendente direto de `_BACKUP_DIR`,
   usando `Path.relative_to` em vez de `startswith`;
4. aceita somente um filho direto com sufixo `.db`, sem permitir diretórios,
   filhos aninhados ou o caminho do banco ativo;
5. para restore, exige arquivo existente; para backup, rejeita destino
   existente que não seja arquivo.

Assim, traversal com `..`, caminhos absolutos externos, separadores alternativos
interpretados pelo `Path` do Windows, caminho codificado já decodificado pela
rota, symlink no destino e operações em diretório não autorizado são rejeitados
pela canonicalização/pertencimento, além de cobertos por testes adicionados.
Um caminho absoluto dentro do diretório autorizado continua permitido.

**Limitação residual:** permanece possível uma corrida TOCTOU se um processo
local com permissão de escrita modificar o diretório/arquivo depois da
validação e antes da abertura pelo store. Não foram executados os testes Python
de traversal nesta sessão.

## Higiene Git e dados operacionais

- `.gitignore` passou a ignorar DBs SQLite e sidecars (`-wal`, `-shm` e padrões
  relacionados); finais de linha normalizados.
- 26 logs do Pipecat e quatro arquivos SQLite foram removidos do índice, sem
  apagar as cópias locais.
- `git ls-files` retornou zero artefatos SQLite/logs nos padrões verificados.
- Verificação física confirmou os 30 caminhos removidos do índice ainda
  presentes no disco, além do banco principal, WAL, SHM, backup histórico,
  backup pré-missão e workspace. Havia 28 logs físicos no diretório: 26
  removidos do índice e dois logs adicionais não rastreados nesta operação.
- Os três bancos inspecionados passaram `PRAGMA integrity_check` como `ok`.
- Não houve alteração de histórico; versões anteriores continuam nos commits.

## Resultado e próximos controles

**Classificação: PARTIAL.** Proteções e higiene foram implementadas e
inspecionadas; testes unitários de caminho/rotas não executaram porque o
interpretador Python da virtualenv não pôde iniciar no sandbox. Não se deve
registrar como PASS o comportamento em runtime até executar esses testes fora
do bloqueio.

Prioridades antes de ampliar a superfície local:

1. executar testes Python de caminho e rotas em ambiente Windows autorizado;
2. considerar autenticação local ou token de sessão se o threat model incluir
   outros processos locais;
3. avaliar mitigação contra TOCTOU caso usuários/processos diferentes possam
   escrever no diretório de backups;
4. repetir varredura com scanner de segredos apropriado, abrangendo arquivos e
   histórico conforme a política do projeto.
