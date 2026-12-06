# TECHNICAL_DEBT.md — Débitos técnicos e pendências

## P1 — Pydantic V1 `@validator` deprecated

**Status:** CORRIGIDO

**Descrição:** memory_api.py usava `@validator` (Pydantic V1) em 4 locais, gerando warnings `PydanticDeprecatedSince20`.

**Correção:** Substituído por `@field_validator` com `mode="before"` em memory_api.py.

**Evidência:** Testes executados sem warnings de Pydantic deprecated.

---

## P2 — Nenhum requirements.txt na raiz do workspace

**Status:** PENDENTE

**Descrição:** Não existe `requirements.txt` ou `pyproject.toml` na raiz. O único snapshot é `poc/mission-005-pipecat-voice/requirements-lock.txt`.

**Impacto:** Dificulta reprodução do ambiente em nível de workspace.

**Recomendação:** Criar `requirements.txt` na raiz apontando para o lock existente ou consolidando dependências diretas.

---

## P3 — Validação de voz ao vivo não executável sem NVIDIA_API_KEY

**Status:** RESOLVIDO

**Descrição:** O backend levanta `RuntimeError` se `NVIDIA_API_KEY` não estiver definida. A variável de ambiente está definida no sistema.

**Correção aplicada:** Backend iniciado com sucesso com a credencial configurada. Health check confirma todos os serviços operacionais (ASR Parakeet, LLM Nemotron, TTS Magpie, WebRTC).

**Resultado:** Pipeline de voz validado ao vivo. Não há mais bloqueio.

---

## P4 — Warnings de tipo e importação em memory_api.py

**Status:** CORRIGIDO

**Descrição:** Método `from_result` movido para dentro da classe `MemoryRecordResponse` (ao lado de `from_record`). Bloco dinâmico com `# type: ignore[attr-defined]` removido.

**Correção aplicada:** `memory_api.py` — `from_result` agora é um método de classe declarado normalmente. Sem supressão de type-check.

**Resultado:** Corrigido. Type-check limpo sem `type: ignore` para este método.

---


## P5 — Nenhuma ferramenta de qualidade configurada (lint/type-check/coverage)

**Status:** CORRIGIDO

**Descrição:** Criado `scripts/quality.mjs` com rotina reproduzível que executa:
1. `mypy` nos módulos de memória (memory_adapter.py, memory_store.py, memory_api.py)
2. `pytest` + `coverage` nos testes do Memory Core
3. Relatório de cobertura (text + HTML)

**Evidência:** Rotina executada com sucesso — mypy limpo, 9/9 testes passando, coverage 86% (memory_adapter 83%, memory_store 86%, testes 88%).

---

## P13 — Erros mypy remanescentes (type-check)

**Status:** CORRIGIDO

**Descrição:** Todos os erros mypy corrigidos:
- `memory_adapter.py`: `list[MemoryRecord]` → `List[MemoryRecord]`, `list[MemorySearchResult]` → `List[MemorySearchResult]`
- `memory_store.py`: `list[MemoryRecord]` → `List[MemoryRecord]`, `list[MemorySearchResult]` → `List[MemorySearchResult]`; `create()` agora verifica `None` antes de retornar
- `memory_api.py`: erros de iteração resolvidos indiretamente pelas correções de anotação acima

**Evidência:** `mypy` relata "Success: no issues found in 3 source files".

---



## P5 — Nenhuma ferramenta de qualidade configurada (lint/type-check/coverage)

**Status:** PENDENTE

**Descrição:** Não há `ruff`, `mypy`, `pyright` ou `coverage` configurados. Não há scripts padronizados de qualidade.

**Impacto:** Não há verificação automática de qualidade de código.

**Recomendação:** Instalar e configurar ruff (lint+format), mypy (type-check), pytest + coverage (testes).

---

## P6 — Build do frontend gera dist/ sem limpeza prévia

**Status:** CORRIGIDO

**Descrição:** Adicionada limpeza do diretório `dist/` antes do build em `poc/mission-007-ainex-ui/scripts/build.mjs` usando `rm("dist", { recursive: true, force: true })` antes de `mkdir("dist", ...)`.

**Resultado:** Build limpo garantido sem artefatos residuais.

---

## P7 — `.gitignore` ausente na raiz do workspace

**Status:** PENDENTE (verificação necessária)

**Descrição:** Não foi confirmado se existe `.gitignore` na raiz.

**Impacto:** Arquivos desnecessários (`.venv/`, `node_modules/`, `.env`, `data/`, `logs/`, `dist/`, `*.exe`) podem ser versionados.

**Recomendação:** Verificar e criar `.gitignore` na raiz.

---

## P8 — Nenhum teste de integração de ponta a ponta

**Status:** PENDENTE

**Descrição:** Não existem testes que cubram o fluxo completo de voz (ASR → LLM → TTS) sem áudio real.

**Impacto:** Lacuna na cobertura de regressão do pipeline.

**Recomendação:** Criar testes de integração estáticos (verificação de rotas, serialização, mensagens RTVI) sem áudio real.

---

## Missão 011-R1 — endurecimento do Governance Core

**Status:** IMPLEMENTADO E VALIDADO

Foram corrigidos os riscos do commit-base `d344116`: aprovações agora comparam todos os campos operacionais e o digest; o runtime não substitui `execution_id`; o registry aplica `resources` e `operations`; o consumo e a decisão usam transições SQLite condicionais com verificação de `rowcount`; schemas recursivos validam objetos, arrays, enums, limites e saída; `memory.search` consulta o SQLite Memory Core real; parâmetros sensíveis são redigidos no banco de aprovação; e timeouts registram `timeout_pending` porque threads Python não oferecem cancelamento rígido. Handlers cooperativos podem observar `CancellationToken`.

**Evidência:** 21 testes Python passaram, incluindo duas disputas concorrentes de aprovação, validação de saída, timeout cooperativo, replay, divergências de contexto e consulta real ao Memory Core. Ruff e compileall também passaram. O hard timeout de operações não cooperativas continua uma limitação explícita; operações sensíveis futuras deverão usar subprocesso isolado antes de receberem esse requisito.
