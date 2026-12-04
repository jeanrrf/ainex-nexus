# DEVELOPMENT.md — Ambiente de desenvolvimento

## Stack

- Python 3.13.14
- Pipecat 1.12.0
- FastAPI
- SQLite (WAL + FTS5)
- Node.js + npm (frontend)
- esbuild 0.28.2 (build frontend)
- @pipecat-ai/client-js 1.16.0
- @pipecat-ai/small-webrtc-transport 1.11.2

## Diretórios de trabalho

| Caminho | Propósito |
|---|---|
| `poc/mission-005-pipecat-voice/` | Backend Python (bot.py, memory_api.py, start.ps1, stop.ps1) |
| `poc/mission-007-ainex-ui/` | Frontend (HTML, JS, CSS, testes Node) |
| `poc/mission-008-memory/` | Memory Core (SQLite, migrations, testes Python) |
| `docs/` | Documentação da auditoria Missão 008-A |
| `research/upstream/nemotron-voice-agent-v2.3.1/` | Upstream NVIDIA (não modificar) |

## Instalação de dependências

### Python (backend)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r poc/mission-005-pipecat-voice/requirements-lock.txt
```

### Node.js (frontend)

```powershell
cd poc/mission-007-ainex-ui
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
ruff check poc/mission-005-pipecat-voice/ poc/mission-008-memory/
```

Executar format check:
```powershell
ruff format --check poc/mission-005-pipecat-voice/ poc/mission-008-memory/
```

Aplicar formatação:
```powershell
ruff format poc/mission-005-pipecat-voice/ poc/mission-008-memory/
```

### Python — Mypy (type-check)

Instalar:
```powershell
pip install mypy
```

Executar:
```powershell
mypy poc/mission-005-pipecat-voice/ poc/mission-008-memory/
```

### Python — Pytest + Coverage (testes)

Instalar:
```powershell
pip install pytest coverage
```

Executar testes:
```powershell
pytest poc/mission-008-memory\tests\ poc/mission-007-ainex-ui\tests\
```

Executar com cobertura:
```powershell
coverage run -m pytest poc/mission-008-memory\tests\ poc/mission-007-ainex-ui\tests\
coverage report
```

### Node.js

Testes:
```powershell
cd poc/mission-007-ainex-ui
npm test
```

Build:
```powershell
cd poc/mission-007-ainex-ui
npm run build
```

## Scripts padronizados

Não existem scripts Makefile ou scripts de lote na raiz. Os comandos acima devem ser executados diretamente no PowerShell.

## Procedimentos de manutenção

1. Antes de alterar código: executar testes de baseline (13/13 devem passar).
2. Após alterar: reexecutar testes e verificar que não há regressão.
3. Antes de commitar: executar `ruff check` e `ruff format --check`.
4. Verificar `pip check` para dependências quebradas.
