# DEVELOPMENT.md — Ambiente de desenvolvimento

## Stack

- Python 3.13.14
- Pipecat 1.12.0
- FastAPI
- SQLite (WAL + FTS5)
- Node.js + npm (frontend Tauri)
- Tauri 2.0
- React 18 + TypeScript + Vite 5 + Tailwind + Three.js

## Diretórios de trabalho

| Caminho | Propósito |
|---|---|
| `core/ainex-core/` | Backend Python (FastAPI, memória, pipeline de voz) |
| `desktop/ainex-local/` | Frontend desktop Tauri 2.0 (React + TypeScript + Vite) |
| `docs/` | Documentação da auditoria Missão 008-A |
| `research/upstream/nemotron-voice-agent-v2.3.1/` | Upstream NVIDIA (não modificar) |

## Instalação de dependências

### Python (backend)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r core/ainex-core/requirements.txt
```

### Node.js (frontend Tauri)

```powershell
cd desktop/ainex-local
npm install
```

## Ferramentas de qualidade

### Python — Ruff (lint + format)

Instalar:
```powershell
pip install ruff
```

Executar lint:
```powershell
ruff check core/ainex-core/
```

Executar format check:
```powershell
ruff format --check core/ainex-core/
```

Aplicar formatação:
```powershell
ruff format core/ainex-core/
```

### Python — Mypy (type-check)

Instalar:
```powershell
pip install mypy
```

Executar:
```powershell
mypy core/ainex-core/
```

### Python — Pytest + Coverage (testes)

Instalar:
```powershell
pip install pytest coverage
```

Executar testes:
```powershell
pytest core/ainex-core\tests\
```

Executar com cobertura:
```powershell
coverage run -m pytest core/ainex-core\tests\
coverage report
```

### Node.js

Testes:
```powershell
cd desktop/ainex-local
npm test
```

Build:
```powershell
cd desktop/ainex-local
npm run build
```

## Scripts padronizados

Não existem scripts Makefile ou scripts de lote na raiz. Os comandos acima devem ser executados diretamente no PowerShell.

## Procedimentos de manutenção

1. Antes de alterar código: executar testes de baseline.
2. Após alterar: reexecutar testes e verificar que não há regressão.
3. Antes de commitar: executar `ruff check` e `ruff format --check`.
4. Verificar `pip check` para dependências quebradas.
