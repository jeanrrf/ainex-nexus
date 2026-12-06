# Missão 011-R2 — Relatório de consolidação

**Projeto:** AINEX NEXUS  
**Branch de revisão:** `codex/mission-011-r2`  
**Base:** `bf4f0f5` — `Harden governance core execution integrity`  
**Estado:** alterações locais prontas para revisão; não integradas a `master`.

## 1. Estado arquitetural encontrado

O repositório continha uma aplicação desktop ativa em React/Tauri e um backend ativo em FastAPI/Pipecat. A pipeline atual preserva NVIDIA como provedora de ASR (Parakeet), LLM (Nemotron) e TTS (Magpie), SmallWebRTC/RTVI, controles de áudio e interface NeuralOrb. O Memory Core usa um único `SQLiteMemoryStore` com FTS5.

O Governance Core R1 já implementava os vínculos exatos de aprovação, transições SQLite condicionais, validação de entrada/saída, permissões e auditoria. O runtime ainda não é chamado pela conversa do modelo. `memory.search` é a única capacidade registrada; nenhum comando arbitrário de shell ou sistema de arquivos está exposto.

Não havia uma segunda interface executável versionada. Havia, porém, um app FastAPI de memória separado, scripts antigos de sidecar, uma capability Tauri duplicada, um link Git de upstream inválido e documentos com inventários de POCs que já não existiam.

## 2. Consolidação e hardening

- O Runtime agora audita o estado `running` antes do handler, identifica timeout como `timeout_requested`, informa que o cancelamento não foi confirmado e que não houve encerramento forçado.
- Os handlers usam um pool limitado a quatro workers. O Runtime acompanha o futuro da thread mesmo quando o loop asyncio termina e valida a saída tardia antes de registrá-la.
- A aprovação continua vinculada a execution ID, requester, capability, recurso, operação, escopo, digest dos parâmetros e ao próprio `approval_id`. Os testes verificam divergências em cada campo, expiração, replay e concorrência.
- A busca de memória continua usando o `SQLiteMemoryStore` real. Os testes cobrem resultado, ausência de resultados, saída inválida e persistência após reabrir o banco.
- Os testes da API passaram a usar banco temporário, evitando tocar o Memory Core persistente nas execuções futuras.
- A migração SQLite foi movida para dentro do pacote e declarada em `pyproject.toml` como dado instalável.
- Os módulos Python ativos foram formatados; o lint foi corrigido.

## 3. Limpeza feita

| Remoção ou consolidação | Evidência e motivo |
|---|---|
| `core/ainex-core/src/ainex_core/main.py` | Aplicação FastAPI somente de memória. Só era chamada pela documentação antiga e duplicava o backend integrado atual. |
| `core/ainex-core/requirements.txt` e `requirements-voice.txt` | Repetiam dependências já declaradas no `pyproject.toml`; este agora é a fonte única, com extras `voice` e `dev`. |
| `desktop/ainex-local/src-tauri/backend/ainex-backend.bat` e `.sh` | Não tinham referências de execução; o Rust inicia diretamente `python -m ainex_core.bot --server`. |
| `desktop/ainex-local/src-tauri/capabilities/backend.json` | Repetia `core:default` e não concedia permissões adicionais. A configuração mantém apenas `default.json`. |
| `tauri-plugin-shell` | Não era usado pelo Rust nem pelo frontend. Removido de `Cargo.toml` e `Cargo.lock`, junto das dependências transitivas que só ele exigia. |
| `clsx`, `tailwind-merge`, `@react-three/drei` | Sem imports nem uso nos arquivos de interface. Removidos de `package.json`, `package-lock.json` e da instalação local; 54 pacotes instalados redundantes foram podados. |
| `docs/PROBLEMS_FOUND.md`, `docs/RELATORIO_EXECUTIVO.md`, `docs/report-008.md` | Inventários e relatórios antigos descreviam POCs e caminhos extintos, além de repetir informações hoje mantidas em documentação vigente e no changelog. |
| Link Git `research/upstream/nemotron-voice-agent-v2.3.1` | Não tinha `.gitmodules`, checkout disponível ou referência de execução. O backend ativo usa as dependências publicadas e a integração NVIDIA atual. |
| Regras `.gitignore` de `infrastructure/installers/` e `desktop/dist/` | Caminhos residuais de estrutura antiga, sem uso no app vigente. |

O Vite foi atualizado de 5 para 6.4.6 (sem troca de major do plugin React) para corrigir o alerta de segurança do servidor de desenvolvimento. A auditoria npm passou a retornar zero vulnerabilidades.

## 4. Recursos preservados

- `bot.py`, Pipecat, SmallWebRTC/RTVI, NVIDIA, rotas de voz e comunicação HTTP.
- React, Tauri, componentes e seleção dos orbs, ícones, CSP e permissões `default`.
- `SQLiteMemoryStore`, esquema/migração, API e caminho do banco local.
- `Cargo.lock` e `package-lock.json`, atualizados apenas para refletir a remoção e a atualização justificadas.
- Relatórios de governança R1, missão da NeuralOrb, changelog e registros históricos de feedback de voz; estes foram rotulados como históricos onde citavam rotas e diretórios antigos.
- A base SQLite local não foi removida nem incluída no Git. No primeiro teste de baseline, o fixture antigo criou, alterou e apagou seu registro sintético no banco padrão. O fixture foi então isolado em `tmp_path`; os testes completos seguintes usaram bancos temporários. Nenhum registro existente foi selecionado para exclusão ou alteração.

## 5. Validação

| Verificação | Resultado |
|---|---|
| `node scripts/quality.mjs` — Ruff lint | Passou. |
| Ruff format check | 22 arquivos Python já formatados. |
| `pytest tests -q` | 21 passaram. |
| `compileall -q src` | Passou. |
| TypeScript (`tsc`) | Passou. |
| Build React/Vite | Passou com Vite 6.4.6; bundle JavaScript principal de aproximadamente 1.017 kB, acima do aviso de 500 kB do Vite. |
| `uv pip check` | 78 pacotes verificados, sem incompatibilidades. |
| `npm audit` | 0 vulnerabilidades após atualização do Vite. |
| `npm ls --depth=0` | Dependências diretas instaladas e coerentes com o pacote. |
| `cargo metadata --locked --no-deps` | Passou; manifestos e lockfile são válidos. |
| `cargo check --locked` | Não concluído: o único alvo Rust instalado é `x86_64-pc-windows-gnu`, e o ambiente não tem `windres`. O script de recursos do Tauri interrompe a compilação antes de compilar o código Rust do app. |
| `git diff --check` com tratamento do CRLF do repositório | Sem erros. |

Não há script de teste frontend separado no `package.json`. Não foi feita validação humana de microfone, voz, interface ou sessão ao vivo.

## 6. Limitações e riscos remanescentes

1. O cancelamento dos handlers é cooperativo; uma thread não cooperativa pode continuar após o timeout. Não usar capacidades sensíveis/destrutivas até existir executor isolado com encerramento efetivo.
2. A API local ainda não autentica processos que acessam loopback. Host e origem são restringidos, mas isso não impede outro processo local de chamar rotas.
3. O pipeline conversacional ainda não aciona o Agent Runtime; texto gerado não significa ação executada.
4. O bundle Three.js continua acima do limite recomendado pelo Vite.
5. O build Tauri precisa ser repetido em host com `windres`/toolchain Windows apropriado.

## 7. Estrutura vigente

```text
core/ainex-core/
  pyproject.toml
  src/ainex_core/
    bot.py
    memory_api.py
    memory_adapter.py
    memory_store.py
    migrations/001_initial_schema.sql
    agent_runtime/ approvals/ audit/ capabilities/ governance/ permissions/
  tests/
desktop/ainex-local/
  src/ (React, NeuralOrb, API, WebRTC)
  src-tauri/ (Tauri, Rust, capabilities/default.json, icons)
  public/orbs/
docs/ (arquitetura, inventário, relatórios de missão vigentes e pesquisa histórica)
scripts/quality.mjs
start_backend.py
```

## 8. Próxima missão recomendada

Revisar e integrar esta branch. Depois, tratar a autenticação entre Desktop e API local e definir o executor isolado antes de conectar o planejador de conversa ou adicionar capacidades sensíveis.
