# Testes e segurança — Missão 008

## Segurança implementada

### Controles de acesso

- Backend restrito a `127.0.0.1` (localhost). Não exposto em interfaces de rede externas.
- `NVIDIA_API_KEY` restrita ao ambiente do processo backend; nunca exposta ao frontend, nem registrada em logs, nem armazenada em banco.
- Sem Redis, Qdrant ou serviços externos introduzidos.

### Dados não sensíveis

- Nenhum áudio bruto persistido.
- Nenhuma transcrição identificável armazenada.
- Nenhum dado pessoal ou credencial registrado em `voice-feedback.jsonl` (campo `credential_values_recorded: false` em todas as entradas).
- Memory Core armazena apenas metadados textuais de memória (categoria, conteúdo, confiança, origem, estado).

### Auditoria

- Logs de stdout/stderr com nomes exclusivos por execução (`start.ps1`).
- Registros JSONL validados por schema (`voice-feedback.schema.json`), com classificação, causa, correção e evidências sanitizadas.

## Testes executados

| Teste | Resultado |
|---|---|
| 9/9 testes unitários `SQLiteMemoryStore` | Aprovados |
| Testes FastAPI/TestClient (CRUD, busca, stats, backup/restore) | Aprovados |
| Build frontend esbuild | Exit code 0 |
| HTTP GET `/health` | 200 |
| HTTP GET `/memories` | 200 (backend em execução) |

## Testes pendentes (requerem intervenção do usuário)

- Validação de conversação por voz completa (microfone → ASR → LLM → TTS → reprodução). Requer `NVIDIA_API_KEY` configurada pelo usuário.
- Validação visual no navegador (hard refresh em `http://127.0.0.1:7860/ainex/`). Bloqueada por indisponibilidade do browser-use MCP.

## Recomendações

- Antes de ativar gravação persistente de áudio, revisar `docs/recording-policy-008.md`.
- Nunca commitar `.env` ou arquivos com credenciais.
- Manter `NVIDIA_API_KEY` fora de logs e registros JSONL.
