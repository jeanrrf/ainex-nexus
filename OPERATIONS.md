# OPERATIONS.md — Operações

## Inicialização

```powershell
# Ativar ambiente virtual Python
.venv\Scripts\Activate.ps1

# Iniciar backend
poc\mission-005-pipecat-voice\start.ps1

# O backend escuta em 127.0.0.1:7860
# Interface: http://127.0.0.1:7860/ainex/
# Playground: http://127.0.0.1:7860/client/
```

O `start.ps1` verifica se já existe um processo na porta 7860 e não inicia duplicado.

## Encerramento

```powershell
poc\mission-005-pipecat-voice\stop.ps1
```

O `stop.ps1` encerra o PID do backend registrado.

## Health check

```powershell
# Retorna 200 se o backend estiver ativo
curl http://127.0.0.1:7860/health
```

## Logs

- Backend: `backend_start.log` (gerado pelo start.ps1)
- Memória: `voice-feedback.jsonl` (registros de feedback de voz)
- Banco de memória: `poc/mission-008-memory/data/ainex_memory.db`

## Recuperação

- Se o backend travar: executar `stop.ps1` e depois `start.ps1`.
- Se o banco de memória estiver corrompido: restaurar a partir de backup via endpoint `POST /memories/restore`.

## Backup

```powershell
# Backup do banco de memória
curl -X POST "http://127.0.0.1:7860/memories/backup?destination=C:\caminho\backup.db"
```

## Diagnóstico

| Sintoma | Ação |
|---|---|
| Porta 7860 em uso | Verificar processo existente; usar stop.ps1 |
| Voz não responde | Verificar NVIDIA_API_KEY |
| Assets não carregam | Executar npm run build no frontend |
| Testes falham | Reexecutar pytest e npm test |

## Rollback

Não há versionamento automático. Antes de alterações, copiar manualmente os arquivos afetados para restauração.
