# Missão 011 — Capability & Governance Core

## Resultado

Implementado o núcleo central de governança em `core/ainex-core/src/ainex_core/`:

- `governance`: contratos Pydantic imutáveis e `GovernanceStore` SQLite com WAL.
- `capabilities`: registry allow-list, schemas de entrada, handlers explícitos e estado de disponibilidade.
- `permissions`: concessões persistentes, revogáveis e auditáveis por sujeito, capacidade, recurso, operação e escopo.
- `approvals`: solicitação, decisão, expiração, vínculo ao digest dos parâmetros e consumo único.
- `audit`: registro de decisão, aprovação, resultado e erro sem parâmetros ou credenciais.
- `agent_runtime`: fluxo controlado com timeout e sem execução arbitrária.

## Integração e preservação

O runtime recebe `ExecutionContext` e executa somente capacidades registradas. O primeiro uso de uma operação sensível ou destrutiva retorna uma solicitação de aprovação; a execução só continua após decisão explícita vinculada ao mesmo `execution_id` e aos mesmos parâmetros. Nenhum shell, PowerShell, terminal ou acesso genérico ao sistema de arquivos foi adicionado.

O pipeline Pipecat/NVIDIA, o Memory Core e a UI React/Tauri foram preservados. A integração com a futura Central de Controle React fica representada pelos contratos serializáveis do registry, permissões e aprovações; não foram criados controles de interface para capacidades inexistentes.

Também foi aplicada CSP explícita ao Tauri e removida a permissão não utilizada `shell:allow-open`.

## Validação real

- `pytest core/ainex-core/tests -q`: **8 passed**.
- `ruff check` nos módulos novos e testes: **All checks passed**.
- `compileall` do pacote Python: **passou**.
- `npm run build` em `desktop/ainex-local`: **passou**.

## Limitações remanescentes

- O backend local ainda depende do isolamento loopback/origin existente; autenticação de identidade entre Tauri e FastAPI não foi introduzida porque não há provisionamento de segredo no fluxo atual.
- Os handlers de negócio ainda são deliberadamente mínimos; capacidades reais devem ser adicionadas uma por vez, com schema, risco, permissão, timeout e testes próprios.
- A auditoria armazena metadados de operação, não o payload completo, portanto a futura Central de Controle deverá apresentar parâmetros a partir da solicitação de aprovação antes do consumo.

## Próxima missão recomendada

Adicionar uma API interna autenticada para listar capacidades, consultar permissões e decidir aprovações, seguida de uma capacidade real de baixo risco (por exemplo, consulta ao Memory Core) com contrato de saída validado.
