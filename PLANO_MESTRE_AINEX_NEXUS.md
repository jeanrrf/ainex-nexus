# Plano Mestre AINEX NEXUS — 63 Tarefas Organizadas por Fase

> Gerado automaticamente a partir do documento de arquitetura mestre.  
> Fonte de verdade: tabelas SQL da sessão (`todos`/`todo_deps`).  
> Data: 2026-12-06

---

## 📊 Visão Geral

| Fase | Tarefas | Status Inicial | Dependência Principal |
|------|---------|----------------|----------------------|
| **Fase -1** | 5 | 🟢 Pronta para iniciar | — |
| **Fase 0** | 9 | 🔴 Bloqueada | Fase -1 completa |
| **Fase 1** | 7 | 🔴 Bloqueada | Fase 0 completa |
| **Fase 2** | 7 | 🔴 Bloqueada | Fase 1 completa |
| **Fase 3** | 5 | 🔴 Bloqueada | Fase 2 + Fase -1 |
| **Fase 4** | 5 | 🔴 Bloqueada | Fase 3 completa |
| **Fase 5** | 7 | 🔴 Bloqueada | Fase 4 completa |
| **Security Findings (A-1..A-18)** | 18 | 🔴 Bloqueadas | Mapeadas às fases correspondentes |
| **TOTAL** | **63** | | |

> **Legenda**: 🟢 = Sem dependências pendentes | 🔴 = Bloqueada por dependências

---

## 🎯 Fase -1: Gate de Voz & Observabilidade (Bloqueante p/ Fase 3)
*Pré-requisito obrigatório: estabilizar pipeline de voz, logs, métricas e benchmark A/B antes de acoplar Desktop Control por voz.*

| ID | Título | Descrição | Dependências | Status |
|----|--------|-----------|--------------|--------|
| `fase-minus1-voice-gate` | **Fase -1: Gate de Voz & Observabilidade (Bloqueante p/ Fase 3)** | Pré-requisito obrigatório: estabilizar pipeline de voz, logs, métricas e benchmark A/B antes de acoplar Desktop Control por voz. | — | ⏳ Pendente |
| `fase-minus1-stt-metrics` | STT: Métricas de latência e WER por turno | Coletar latência end-to-end e Word Error Rate por turno de fala; exportar CSV para análise. | `fase-minus1-voice-gate` | ⏳ Pendente |
| `fase-minus1-tts-metrics` | TTS: Métricas de latência first-byte e MOS estimado | Medir time-to-first-byte do Magpie e qualidade percebida; logar por sessão. | `fase-minus1-voice-gate` | ⏳ Pendente |
| `fase-minus1-pipeline-ab` | Pipeline A/B: Parakeet vs Whisper (baseline) | Benchmark comparativo de latência e acurácia; definir critério de gate para produção. | `fase-minus1-voice-gate` | ⏳ Pendente |
| `fase-minus1-observability` | Observabilidade unificada: logs estruturados + métricas Prometheus | Structured logging (JSON), métricas de latência por stage (STT/LLM/TTS), health checks. | `fase-minus1-voice-gate` | ⏳ Pendente |

---

## 🔒 Fase 0: Fundação & Segurança (Semana 1-2)
*Hardening crítico: autenticação mútua Tauri↔Backend, rate limiting, validação de origem, sanitização de logs, CSP estrito, secrets management, auditoria de dependências, testes de penetração básicos.*

| ID | Título | Descrição | Dependências | Status |
|----|--------|-----------|--------------|--------|
| `fase0-foundation-security` | **Fase 0: Fundação & Segurança (Semana 1-2)** | Hardening crítico: autenticação mútua Tauri↔Backend, rate limiting, validação de origem, sanitização de logs, CSP estrito, secrets management, auditoria de dependências, testes de penetração básicos. | `fase-minus1-voice-gate` | ⏳ Pendente |
| `fase0-mutual-auth` | Autenticação mútua Tauri ↔ Backend (mTLS ou token assinado) | Eliminar gap P2 (TECHNICAL_DEBT.md): sem auth inter-processo. Implementar challenge-response ou mTLS. | `fase-minus1-voice-gate` | ⏳ Pendente |
| `fase0-rate-limiting` | Rate limiting adaptativo por endpoint | Token bucket por sessão/IP; burst control; headers Retry-After; logs de abuso. | `fase-minus1-voice-gate` | ⏳ Pendente |
| `fase0-origin-validation` | Validação estrita de Origin/Referer + TrustedHostMiddleware | Permitir apenas localhost:portas conhecidas + tauri://*; rejeitar mutações de origens externas. | `fase-minus1-voice-gate` | ⏳ Pendente |
| `fase0-log-sanitization` | Sanitização de logs (sem secrets, PII, tokens) | Redact NVIDIA_API_KEY, AINEX_SESSION_TOKEN, IPs, user content em logs de erro. | `fase-minus1-voice-gate` | ⏳ Pendente |
| `fase0-csp-hardening` | CSP estrito no Tauri + frontend | Remover unsafe-inline/eval; nonces para scripts inline; frame-ancestors none. | `fase-minus1-voice-gate` | ⏳ Pendente |
| `fase0-secrets-management` | Secrets management: .env apenas em runtime, nunca no repo | Validação de NVIDIA_API_KEY no startup; rotação suportada; zero secrets em logs/build. | `fase-minus1-voice-gate` | ⏳ Pendente |
| `fase0-dep-audit` | Auditoria de dependências (cargo audit, npm audit, pip-audit) | CI gate: falhar build em vulnerabilidades HIGH/CRITICAL; SBOM opcional. | `fase-minus1-voice-gate` | ⏳ Pendente |
| `fase0-pentest-basic` | Testes de penetração básicos (OWASP Top 10 local) | Fuzzing de endpoints, path traversal, injection, auth bypass; relatório de achados. | `fase-minus1-voice-gate` | ⏳ Pendente |

---

## 🧠 Fase 1: Memória Persistente & Contexto (Semana 3-4)
*SQLite WAL + FTS5 + migrações versionadas; API CRUD /memories*; busca semântica híbrida (FTS5 + embeddings opcional); TTL e retenção; backup/restore; contexto compartilhado voz+texto; MemoryContextProcessor injetando memória no pipeline Pipecat.*

| ID | Título | Descrição | Dependências | Status |
|----|--------|-----------|--------------|--------|
| `fase1-memory-context` | **Fase 1: Memória Persistente & Contexto (Semana 3-4)** | SQLite WAL + FTS5 + migrações versionadas; API CRUD /memories*; busca semântica híbrida (FTS5 + embeddings opcional); TTL e retenção; backup/restore; contexto compartilhado voz+texto; MemoryContextProcessor injetando memória no pipeline Pipecat. | `fase0-foundation-security` | ⏳ Pendente |
| `fase1-sqlite-wal-fts5` | SQLite WAL + FTS5 + migrações versionadas (já implementado) | Verificar migrações em migrations/001_initial_schema.sql; testes de integridade. | `fase0-foundation-security`, `fase1-memory-context` | ⏳ Pendente |
| `fase1-memory-api` | API CRUD /memories* + busca + stats + backup/restore | Endpoints: POST/GET/PUT/DELETE /memories, GET /memories/search, GET /memories/stats, POST /memories/backup, POST /memories/restore. | `fase0-foundation-security`, `fase1-sqlite-wal-fts5` | ⏳ Pendente |
| `fase1-hybrid-search` | Busca semântica híbrida: FTS5 + embeddings (opcional) | FTS5 para keyword; embeddings (sentence-transformers local) para semântica; rerank híbrido. | `fase0-foundation-security`, `fase1-memory-api` | ⏳ Pendente |
| `fase1-ttl-retention` | TTL e política de retenção configurável | Campo expires_at; job de limpeza periódica; config por usuário/tipo de memória. | `fase0-foundation-security`, `fase1-memory-api` | ⏳ Pendente |
| `fase1-backup-restore` | Backup/restore automático (JSON + SQL dump) | Agendamento diário; retenção 30 dias; restore point-in-time; verificação de integridade. | `fase0-foundation-security`, `fase1-memory-api` | ⏳ Pendente |
| `fase1-shared-context` | Contexto compartilhado voz + texto (MemoryContextProcessor) | Injeção de memórias relevantes no pipeline Pipecat antes do LLM; cache de contexto por sessão. | `fase0-foundation-security`, `fase1-memory-api` | ⏳ Pendente |

---

## ⚙️ Fase 2: Governance & Agent Runtime (Semana 5-6)
*Conectar AgentRuntime ao planner de conversa; registrar capabilities seguras; políticas de permissão/approval/audit; handlers com validação de saída; timeout e cancelamento cooperativo.*

| ID | Título | Descrição | Dependências | Status |
|----|--------|-----------|--------------|--------|
| `fase2-governance-runtime` | **Fase 2: Governance & Agent Runtime (Semana 5-6)** | Conectar AgentRuntime ao planner de conversa; registrar capabilities seguras; políticas de permissão/approval/audit; handlers com validação de saída; timeout e cancelamento cooperativo. | `fase1-memory-context` | ⏳ Pendente |
| `fase2-connect-runtime` | Conectar AgentRuntime ao conversation planner (gap P3) | Dispatcher no bot.py: detectar intent de tool use → AgentRuntime.execute(); fallback para texto puro. | `fase1-memory-context`, `fase2-governance-runtime` | ⏳ Pendente |
| `fase2-capability-registry` | CapabilityRegistry: registrar capabilities built-in + extensíveis | memory.search (READ), desktop.control (HIGH), file.read (READ), file.write (WRITE), net.request (NETWORK); schemas JSON Schema. | `fase1-memory-context`, `fase2-governance-runtime` | ⏳ Pendente |
| `fase2-permission-engine` | PermissionEngine: grant/revoke com escopo e risk level | Por subject (user/session/agent); escopo resource-level; herança; auditoria de mudanças. | `fase1-memory-context`, `fase2-capability-registry` | ⏳ Pendente |
| `fase2-approval-engine` | ApprovalEngine: exact-binding, expiring, one-time, parameter digest | Hash dos parâmetros para replay protection; TTL configurável; revogação imediata. | `fase1-memory-context`, `fase2-permission-engine` | ⏳ Pendente |
| `fase2-audit-engine` | AuditEngine: decisões + outcomes imutáveis | Append-only log; assinatura criptográfica opcional; query por subject/capability/timerange. | `fase1-memory-context`, `fase2-approval-engine` | ⏳ Pendente |
| `fase2-handler-validation` | Handlers com validação de entrada/saída + timeout | Pydantic v2 para input/output; timeout 30s default; cancelamento cooperativo (P1 TECHNICAL_DEBT.md). | `fase1-memory-context`, `fase2-capability-registry` | ⏳ Pendente |

---

## 🖥️ Fase 3: Desktop Control por Voz (Semana 7-8)
*Capability desktop.control (HIGH risk); handlers: app.launch, window.focus, input.type, input.click, shell.exec; approval obrigatório por ação; sandbox de comandos permitidos; feedback visual no Orb.*

| ID | Título | Descrição | Dependências | Status |
|----|--------|-----------|--------------|--------|
| `fase3-desktop-control` | **Fase 3: Desktop Control por Voz (Semana 7-8)** | Capability desktop.control (HIGH risk); handlers: app.launch, window.focus, input.type, input.click, shell.exec; approval obrigatório por ação; sandbox de comandos permitidos; feedback visual no Orb. | `fase-minus1-voice-gate`, `fase2-governance-runtime` | ⏳ Pendente |
| `fase3-capability-desktop` | Capability desktop.control com operações seguras | allowlist de apps/comandos; validação de args; sem shell injection; dry-run mode. | `fase2-governance-runtime`, `fase3-desktop-control` | ⏳ Pendente |
| `fase3-voice-intent` | Intent classifier para desktop control (voice → capability) | Classificador leve (regex + embedding) no pipeline; confidence threshold; fallback para ask-clarification. | `fase2-governance-runtime`, `fase3-desktop-control` | ⏳ Pendente |
| `fase3-approval-flow` | Approval flow por voz: confirmar ação antes de executar | TTS pergunta "Confirmar abrir Chrome?"; usuário responde sim/não; approval consumido atomicamente. | `fase2-approval-engine`, `fase3-capability-desktop` | ⏳ Pendente |
| `fase3-orb-feedback` | Feedback visual no Orb durante desktop control | Estado "executing" com animação distinta; progress ring; erro → estado error com cor. | `fase2-governance-runtime`, `fase3-desktop-control` | ⏳ Pendente |

---

## 🤖 Fase 4: Agentes Especializados (Semana 9-10)
*AgentRuntime multi-agent: planner → executor → critic; delegação de tarefas complexas; memória de trabalho por agente; handoff com contexto.*

| ID | Título | Descrição | Dependências | Status |
|----|--------|-----------|--------------|--------|
| `fase4-specialized-agents` | **Fase 4: Agentes Especializados (Semana 9-10)** | AgentRuntime multi-agent: planner → executor → critic; delegação de tarefas complexas; memória de trabalho por agente; handoff com contexto. | `fase3-desktop-control` | ⏳ Pendente |
| `fase4-agent-planner` | Planner agent: decompor goal em steps executáveis | LLM com prompt estruturado; output JSON steps; validação de dependências entre steps. | `fase3-desktop-control`, `fase4-specialized-agents` | ⏳ Pendente |
| `fase4-agent-executor` | Executor agent: executar steps via capabilities | Loop: pick step → check perms → request approval → execute → record outcome; retry com backoff. | `fase3-desktop-control`, `fase4-agent-planner` | ⏳ Pendente |
| `fase4-agent-critic` | Critic agent: validar outcome vs goal | Comparar resultado esperado vs real; sugerir correção ou escalar para usuário. | `fase3-desktop-control`, `fase4-agent-executor` | ⏳ Pendente |
| `fase4-agent-handoff` | Handoff com contexto preservado entre agentes | Shared working memory; summary generation; checkpoint/restore. | `fase3-desktop-control`, `fase4-agent-critic` | ⏳ Pendente |

---

## ✅ Fase 5: Homologação & Produção (Semana 11-12)
*Critérios de aceite: latência P95 < 800ms voz, WER < 15% PT-BR, 0 vulnerabilidades HIGH/CRIT, 90%+ testes passing, backup/restore verificado, docs operacionais completos.*

| ID | Título | Descrição | Dependências | Status |
|----|--------|-----------|--------------|--------|
| `fase5-homologation` | **Fase 5: Homologação & Produção (Semana 11-12)** | Critérios de aceite: latência P95 < 800ms voz, WER < 15% PT-BR, 0 vulnerabilidades HIGH/CRIT, 90%+ testes passing, backup/restore verificado, docs operacionais completos. | `fase4-specialized-agents` | ⏳ Pendente |
| `fase5-latency-sla` | SLA latência voz: P95 < 800ms end-to-end | Benchmark contínuo em CI; alerta se regressão > 10%; otimização de pipeline (batching, model quantization). | `fase4-specialized-agents`, `fase5-homologation` | ⏳ Pendente |
| `fase5-wer-target` | WER PT-BR < 15% em cenários reais | Dataset de avaliação curado; teste semanal; fine-tuning Parakeet se necessário. | `fase4-specialized-agents`, `fase5-homologation` | ⏳ Pendente |
| `fase5-security-gate` | Security gate: 0 vuln HIGH/CRIT + pentest aprovado | cargo audit, npm audit, pip-audit em CI; relatório de pentest assinado. | `fase4-specialized-agents`, `fase5-homologation` | ⏳ Pendente |
| `fase5-test-coverage` | Cobertura de testes > 90% (unit + integration + e2e) | pytest + playwright para e2e; mutation testing opcional; gate em PR. | `fase4-specialized-agents`, `fase5-homologation` | ⏳ Pendente |
| `fase5-backup-verified` | Backup/restore verificado em staging | Drill mensal; RTO < 5min, RPO < 1h; documentado em OPERATIONS.md. | `fase4-specialized-agents`, `fase5-homologation` | ⏳ Pendente |
| `fase5-ops-docs` | Documentação operacional completa (runbooks, troubleshooting) | OPERATIONS.md expandido; runbooks por cenário; on-call rotation se aplicável. | `fase4-specialized-agents`, `fase5-homologation` | ⏳ Pendente |

---

## 🛡️ Security Findings — Remediação (A-1 a A-18)
*Mapeados 1:1 para tarefas de implementação nas fases correspondentes.*

| ID | Finding | Descrição | Tarefa de Implementação (Dependência) | Status |
|----|---------|-----------|----------------------------------------|--------|
| `sec-a1-mutual-auth` | **A-1**: Autenticação mútua Tauri↔Backend (mTLS/token assinado) | Eliminar trust implícito em localhost; challenge-response em cada request sensível. | `fase0-mutual-auth` | ⏳ Pendente |
| `sec-a2-rate-limit` | **A-2**: Rate limiting adaptativo por sessão/endpoint | Prevenir DoS local; token bucket com burst; métricas de rejeição. | `fase0-rate-limiting` | ⏳ Pendente |
| `sec-a3-origin-validation` | **A-3**: Validação estrita Origin/Referer + TrustedHost | Bloquear requests de origens não permitidas; log de tentativas. | `fase0-origin-validation` | ⏳ Pendente |
| `sec-a4-log-sanitization` | **A-4**: Sanitização de logs (secrets, PII, tokens) | Redaction automática via middleware; testes de vazamento. | `fase0-log-sanitization` | ⏳ Pendente |
| `sec-a5-csp` | **A-5**: CSP estrito (sem unsafe-inline/eval) | Nonces para scripts; frame-ancestors none; report-uri para violações. | `fase0-csp-hardening` | ⏳ Pendente |
| `sec-a6-secrets` | **A-6**: Secrets management (NVIDIA_API_KEY, session token) | Validação no startup; rotação; zero em repo/logs/build artifacts. | `fase0-secrets-management` | ⏳ Pendente |
| `sec-a7-dep-audit` | **A-7**: Auditoria contínua de dependências | CI gate: cargo audit, npm audit, pip-audit; SBOM; dependabot alerts. | `fase0-dep-audit` | ⏳ Pendente |
| `sec-a8-path-traversal` | **A-8**: Prevenção path traversal em file capabilities | Normalização de path; chroot virtual; allowlist de diretórios. | `fase2-capability-registry` | ⏳ Pendente |
| `sec-a9-shell-injection` | **A-9**: Prevenção shell injection em desktop.control | Nunca usar shell=True; allowlist de comandos; validação estrita de args. | `fase3-capability-desktop` | ⏳ Pendente |
| `sec-a10-authz` | **A-10**: Autorização granular por capability + resource | PermissionEngine com escopo resource-level; deny by default. | `fase2-permission-engine` | ⏳ Pendente |
| `sec-a11-approval-replay` | **A-11**: Approval replay protection (parameter digest) | Hash dos parâmetros no approval; rejeitar se digest divergir. | `fase2-approval-engine` | ⏳ Pendente |
| `sec-a12-audit-tamper` | **A-12**: Audit log tamper-evident (append-only + sig) | Hash chain ou assinatura Ed25519; verificação periódica. | `fase2-audit-engine` | ⏳ Pendente |
| `sec-a13-handler-timeout` | **A-13**: Handler timeout + cancelamento cooperativo (P1) | Timeout configurável; cancellation token propagado; forced kill não disponível. | `fase2-handler-validation` | ⏳ Pendente |
| `sec-a14-output-validation` | **A-14**: Validação de saída de handlers (schema) | Pydantic output model; reject se não conformar; log de violação. | `fase2-handler-validation` | ⏳ Pendente |
| `sec-a15-privilege-escalation` | **A-15**: Prevenção privilege escalation via capabilities | Capability risk levels (READ/WRITE/NETWORK/HIGH); approval obrigatório para HIGH. | `fase2-capability-registry` | ⏳ Pendente |
| `sec-a16-data-exfil` | **A-16**: Prevenção exfiltração de dados (net.request) | Allowlist de domínios; size limits; content-type validation; audit de payloads. | `fase2-capability-registry` | ⏳ Pendente |
| `sec-a17-denial-service` | **A-17**: Proteção DoS local (resource quotas) | Memory/CPU limits por handler; queue depth; circuit breaker. | `fase2-handler-validation` | ⏳ Pendente |
| `sec-a18-supply-chain` | **A-18**: Supply chain security (SBOM, signed releases) | Cosign para assinatura; SLSA level 2+; provenance attestation. | `fase0-dep-audit` | ⏳ Pendente |

---

## 🔗 Grafo de Dependências (Resumo)

```mermaid
graph TD
    A[fase-minus1-voice-gate] --> B[fase0-foundation-security]
    A --> C[fase3-desktop-control]
    B --> D[fase1-memory-context]
    D --> E[fase2-governance-runtime]
    E --> C
    C --> F[fase4-specialized-agents]
    F --> G[fase5-homologation]
    
    A --> A1[fase-minus1-stt-metrics]
    A --> A2[fase-minus1-tts-metrics]
    A --> A3[fase-minus1-pipeline-ab]
    A --> A4[fase-minus1-observability]
    
    B --> B1[fase0-mutual-auth]
    B --> B2[fase0-rate-limiting]
    B --> B3[fase0-origin-validation]
    B --> B4[fase0-log-sanitization]
    B --> B5[fase0-csp-hardening]
    B --> B6[fase0-secrets-management]
    B --> B7[fase0-dep-audit]
    B --> B8[fase0-pentest-basic]
    
    D --> D1[fase1-sqlite-wal-fts5]
    D1 --> D2[fase1-memory-api]
    D2 --> D3[fase1-hybrid-search]
    D2 --> D4[fase1-ttl-retention]
    D2 --> D5[fase1-backup-restore]
    D2 --> D6[fase1-shared-context]
    
    E --> E1[fase2-connect-runtime]
    E --> E2[fase2-capability-registry]
    E2 --> E3[fase2-permission-engine]
    E3 --> E4[fase2-approval-engine]
    E4 --> E5[fase2-audit-engine]
    E2 --> E6[fase2-handler-validation]
    
    C --> C1[fase3-capability-desktop]
    C --> C2[fase3-voice-intent]
    C1 --> C3[fase3-approval-flow]
    C --> C4[fase3-orb-feedback]
    
    F --> F1[fase4-agent-planner]
    F1 --> F2[fase4-agent-executor]
    F2 --> F3[fase4-agent-critic]
    F3 --> F4[fase4-agent-handoff]
    
    G --> G1[fase5-latency-sla]
    G --> G2[fase5-wer-target]
    G --> G3[fase5-security-gate]
    G --> G4[fase5-test-coverage]
    G --> G5[fase5-backup-verified]
    G --> G6[fase5-ops-docs]
    
    B1 --> S1[sec-a1-mutual-auth]
    B2 --> S2[sec-a2-rate-limit]
    B3 --> S3[sec-a3-origin-validation]
    B4 --> S4[sec-a4-log-sanitization]
    B5 --> S5[sec-a5-csp]
    B6 --> S6[sec-a6-secrets]
    B7 --> S7[sec-a7-dep-audit]
    B7 --> S18[sec-a18-supply-chain]
    E2 --> S8[sec-a8-path-traversal]
    E2 --> S15[sec-a15-privilege-escalation]
    E2 --> S16[sec-a16-data-exfil]
    C1 --> S9[sec-a9-shell-injection]
    E3 --> S10[sec-a10-authz]
    E4 --> S11[sec-a11-approval-replay]
    E5 --> S12[sec-a12-audit-tamper]
    E6 --> S13[sec-a13-handler-timeout]
    E6 --> S14[sec-a14-output-validation]
    E6 --> S17[sec-a17-denial-service]
```

---

## 🚀 Como Usar

### Iniciar a primeira tarefa (pronta para começar):
```sql
UPDATE todos SET status = 'in_progress' WHERE id = 'fase-minus1-voice-gate';
```

### Marcar como concluída e desbloquear próximas:
```sql
UPDATE todos SET status = 'done' WHERE id = 'fase-minus1-voice-gate';
-- Verificar quais ficaram prontas:
SELECT t.id, t.title FROM todos t
WHERE t.status = 'pending'
AND NOT EXISTS (
    SELECT 1 FROM todo_deps td
    JOIN todos dep ON td.depends_on = dep.id
    WHERE td.todo_id = t.id AND dep.status != 'done'
);
```

### Exportar para GitHub Issues (sugestão):
```bash
# Cada fase vira um milestone; cada tarefa vira uma issue
# Security findings viram issues com label "security" vinculadas às issues de implementação
```

---

## 📝 Notas

1. **Fonte de verdade**: As tabelas SQL da sessão (`todos`/`todo_deps`) são a fonte canônica. Este markdown é um snapshot para visualização.
2. **Atualizações**: Modifique as tabelas SQL para refletir progresso real; regenere este markdown quando necessário.
3. **Security findings**: Não são tarefas separadas de implementação — são requisitos de validação/aceite mapeados 1:1 para as tarefas das fases 0-3.
4. **Gap P3 (TECHNICAL_DEBT.md)**: `fase2-connect-runtime` endereça explicitamente "Governance runtime not connected to conversation planner".
5. **Gap P1 (TECHNICAL_DEBT.md)**: `fase2-handler-validation` / `sec-a13-handler-timeout` endereçam "Handler cancellation is cooperative only".

---

*Documento gerado em 2026-12-06T21:20:35-03:00*