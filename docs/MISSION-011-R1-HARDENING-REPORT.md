# Missão 011-R1 — Hardening do Governance Core

## Problemas corrigidos

- A aprovação não podia mais substituir silenciosamente o `execution_id`; consumo agora exige `approval_id`, `execution_id`, requester, capacidade, recurso, operação, escopo e digest idênticos.
- `resources` e `operations` do Capability Registry agora são aplicados antes da autorização e do handler.
- `decide` e `consume` usam updates condicionais e verificam `rowcount`, bloqueando decisões concorrentes e replay.
- Schemas recursivos validam objetos, arrays, tipos, enums, limites, propriedades adicionais e saída do handler.
- `memory.search` deixou de ser placeholder e consulta o `SQLiteMemoryStore` existente.
- Parâmetros de aprovação têm redação de credenciais; o digest continua calculado sobre os parâmetros originais.
- Timeout registra `timeout_pending` e solicita cancelamento cooperativo sem alegar hard cancel. Handlers compatíveis recebem `CancellationToken`; handlers síncronos não cooperativos permanecem executando na thread até terminar.

## Arquivos modificados

- `core/ainex-core/src/ainex_core/governance/models.py`
- `core/ainex-core/src/ainex_core/capabilities/registry.py`
- `core/ainex-core/src/ainex_core/capabilities/builtins.py`
- `core/ainex-core/src/ainex_core/approvals/engine.py`
- `core/ainex-core/src/ainex_core/agent_runtime/runtime.py`
- `core/ainex-core/src/ainex_core/agent_runtime/__init__.py`
- `core/ainex-core/tests/test_governance_hardening.py`
- `docs/ARCHITECTURE.md`, `docs/MODULE_INVENTORY.md`, `TECHNICAL_DEBT.md`

## Validação

- `pytest core/ainex-core/tests -q`: 21 testes aprovados.
- `ruff check` nos módulos e testes da governança: aprovado.
- `compileall` do pacote Python: aprovado.
- Build React/Tauri: preservar e executar novamente antes da publicação final.

## Limitações

Threads Python não podem ser interrompidas à força com segurança. O runtime expõe essa realidade no status e na auditoria. A próxima etapa deve criar um executor subprocesso isolado para operações que precisem de limite rígido; nenhuma capacidade sensível deve ser adicionada antes disso.
