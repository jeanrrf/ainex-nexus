# AINEX voice — base de conhecimento operacional

> Arquivo histórico de pesquisa e feedback. Rotas `/ainex/`, `/client/` e diretórios `poc/` citados abaixo pertencem a versões anteriores, não ao aplicativo vigente. Para a arquitetura executável, consulte `docs/ARCHITECTURE.md`.

Este arquivo consolida somente evidências e resultados operacionais. O feedback é para observabilidade e melhoria humana; **não** treina modelos, altera pesos ou implementa reinforcement learning.

Fonte de registros: [`voice-feedback.jsonl`](voice-feedback.jsonl), validado pelo [`voice-feedback.schema.json`](voice-feedback.schema.json).

## Soluções aprovadas

- **Prontidão local atual:** em 2026-12-03, a sessão coordenadora confirmou HTTP 200 para `/health`, `/status`, `/client/`, `/ainex/`, `/ainex/app.js` e `/ainex/app.css` em `127.0.0.1:7860`. O listener passou de PID `19724` para `8940`; o navegador mostrou a UI AINEX em espera. Isso confirma serviço e UI, não a conversa de voz.
- **Reinício controlado:** a sessão coordenadora verificou o PID `19724` como o listener de `bot.py`, preservou os logs antigos, executou `stop.ps1` para esse PID e depois `start.ps1`; o listener novo observado foi PID `8940`. A sessão de implementação havia feito uma verificação anterior sem reiniciar; essa observação não descreve a ação coordenada posterior.
- **Missão 007 — UI e integração:** Node/Python tests e build passaram; a UI foi primeiro testada em runner isolado e depois observada na rota real `/ainex/` em `7860`, sem conectar. O PID do listener observado na verificação final era `8940`. `/client/` permaneceu HTTP 200. Isso não valida a conversa de voz.
- **Logs seguros em novas inicializações:** `start.ps1` cria nomes de stdout/stderr exclusivos por execução; sintaxe e caminho idempotente foram verificados. A sessão coordenadora reportou que preservou os logs antigos antes do stop/start e iniciou o PID `8940`; o conteúdo dos logs não foi lido nem incluído no ledger.

## Histórico declarado pelo usuário

- O usuário informou que testes reais anteriores mostraram `botReady` com Pipecat `1.12.0`, Playground/SmallWebRTC, permissão de microfone concedida e conexão em `ready`; a transcrição em português brasileiro funcionou parcialmente, houve respostas em português e a síntese foi satisfatória.
- O usuário também relatou falhas de reconhecimento em algumas frases e a resposta de apresentação: “Eu sou a AINEX NEXUS, uma assistente pessoal em uma prova de conceito.”
- Esse é um relato histórico do usuário, não uma observação independente desta missão. A configuração dos serviços e os artefatos desses testes não foram identificados; não atribuir o resultado a um modelo ou provedor específico.
- O relato anterior não é contradito pela revalidação atual não realizada. A transcrição parcial e as falhas em algumas frases são limitações reportadas que merecem acompanhamento.

## Problemas conhecidos e pendências

- A revalidação do pipeline atual (microfone → ASR → LLM → TTS) não foi realizada nesta missão. Parakeet, Nemotron, Magpie, VAD e interrupções estão configurados no código atual, mas não foram verificados como os componentes usados no teste histórico relatado.
- A permissão de microfone não foi solicitada nem testada nesta missão.
- Na validação final, o listener PID `8940` serviu a UI AINEX em `/ainex/` e o Playground em `/client/`. Conforme o relato da sessão coordenadora, o PID `19724` foi efetivamente encerrado por `stop.ps1` após a preservação dos logs, e `start.ps1` iniciou a nova execução.
- Nenhum endpoint de sessão de voz (`POST /start` ou `/api/offer`) foi chamado; não houve permissão de microfone nem envio de áudio. O teste integrado ASR → LLM → TTS continua pendente e deve ser iniciado pelo usuário. O endpoint `/status` informa transportes disponíveis, não confirma ausência de sessões ativas.
- A aplicação usa `NVIDIA_API_KEY` no ambiente do processo. O valor não é documentado; logs existentes devem continuar fora de commits/relatórios sem revisão e sanitização.
- O `requirements-lock.txt` é um snapshot dos pacotes instalados na venv compartilhada da Missão 002, não um lock com hashes nem prova de instalação limpa reproduzível.
- Os logs da execução continham seis registros em nível warning. O conteúdo bruto não foi copiado; o health permaneceu `ok`. A origem e relevância desses avisos não foram atribuídas nesta missão.
- As soluções aprovadas não cobrem idioma efetivamente reconhecido, latência, qualidade de áudio, permissões de microfone ou custo real de uma conversa.

## Lições aprendidas

- Disponibilidade HTTP e carregamento visual não equivalem à revalidação integrada da configuração atual; registre separadamente evidência histórica declarada pelo usuário.
- No Windows, `Win32_Process.ExecutablePath` pode apontar para o launcher do Python em vez do caminho `Scripts\python.exe` da venv. Identifique a instância pelo PID que escuta na porta e pelos caminhos conhecidos no command line; compare caminhos sem distinção entre maiúsculas/minúsculas.
- Gere nomes de log novos por inicialização; redirecionar `Start-Process` a nomes fixos pode truncar logs de execuções anteriores.
- Um serviço alheio pode responder `status=ok` na mesma porta. A inicialização só deve aceitar a instância quando o listener pertencer ao processo esperado.
- Persistir feedback em registros JSONL validados pelo schema, guardar evidência sanitizada e manter credenciais fora dos registros.
- Não reiniciar uma instância ativa antes de confirmar identidade, preservar logs e planejar rollback.

## Missão 007-R2 — Interface compacta e instrumentação de latência

### Interface reescrita (compacta)

- Em 2026-12-03, a UI `/ainex/` foi reescrita com tema claro padrão e dimensões reduzidas (CSS em `src/style.css`):
  - Topbar: 82px → 44px
  - Conversation-panel: 620px → 380px min-height
  - Estado visual: 166px → 100px
  - Botão principal fixo: 64px → 52x52px (posição fixa no canto inferior direito, nunca desaparece)
  - Fonte, paddings e espaçamentos reduzidos em todo o layout
- O `welcome-card` (símbolo grande + "Seu espaço começa aqui") foi removido de `public/index.html`, eliminando o espaço vazio central.
- Painéis acessíveis sem sair da conversa: Conversa, Métricas, Eventos, Configurações.
- O Playground original em `/client/` permanece inalterado e servido em HTTP 200.

### Instrumentação de latência (`src/rtvi-adapter.js`)

- Classe `LatencyTracker` usa `performance.now()` (monotônico por processo, nunca comparado entre processos).
- IDs de correlação por sessão e turno.
- Marcas emitidas: `session-start`, `user-started-speaking`, `first-partial-transcript`, `user-stopped-speaking`, `final-transcript`, `llm-first-token`, `first-audio-frame`, `playback-start`, `bot-started-speaking`, `bot-stopped-speaking`.
- Deltas emitidos via `window.dispatchEvent("latency-delta", ...)` para: usuário-falando→transcrição parcial, transcrição final→primeiro token LLM, primeiro token→primeiro frame de áudio, primeiro frame→início de reprodução.
- Exibição na aba Métricas do frontend.

### Persistência de dispositivos (`src/main.js`)

- `localStorage` com chaves `ainex.micDeviceId` e `ainex.speakerDeviceId`.
- Restauração automática em `populateAudioDevices()` após a conexão WebRTC.
- Salvamento em `handleMicChange` e `handleSpeakerChange`.
- Fallback para dispositivo padrão se o persistido não estiver mais disponível.
- Nenhuma reinicialização desnecessária do módulo de áudio.

### Correções de áudio (sessão posterior, ainda em 2026-12-03)

- `updateMicSelect` e `updateSpeakerSelect` agora fazem `document.getElementById("settings-mic-select"` / `"settings-speaker-select")` no momento da chamada, evitando referência nula estática capturada na inicialização do módulo. Isso corrige os settings selects ficarem permanentemente em "Carregando..." após a conexão.
- `handleBotAudioToggle` agora controla `audioEl.muted = !enabled` e chama `audioEl.play()` quando habilitado, no elemento `<audio id="bot-audio">`.
- `handleSettingsMicChange` e `handleSettingsSpeakerChange` salvam preferência no `localStorage`, atualizam ambos os selects (settings e main) e mantêm sincronia entre os painéis.
- Event listeners dos settings selects conectados com optional chaining (`elements.settingsMicSelect?.addEventListener`).
- `connectExistingBotAudioTracks()` chamado após conexão para conectar tracks de áudio remoto já existentes.

### Verificações executadas

| Item | Resultado |
|---|---|
| `npm run build` | exit code 0 (sucesso) |
| `npm test` | 2/2 aprovados |
| Backend PID 20864 | Listening em 127.0.0.1:7860 |
| HTTP GET /health | 200 |
| HTTP GET /client/ | 200 |
| HTTP GET /ainex/ | 200 |
| HTTP GET /ainex/app.js | 200 |
| HTTP GET /ainex/app.css | 200 |
| Welcome-card removido | Confirmado |
| Tema claro | Confirmado |
| Botão fixo visível | Confirmado |
| localStorage persistência | Implementado |
| Latência por etapa | Implementada |
| Settings selects populados | Implementado (document.getElementById no momento da chamada) |
| Bot audio toggle | Implementado (muted + play no elemento bot-audio) |

### Correções da Missão 007-R2 (2026-12-03)

### Causa raiz do microfone não capturar (corrigida)

Três patches no-op em `src/rtvi-adapter.js` bloqueavam o `DailyMediaManager`:
1. `transport.initDevices()` patchado como no-op — não inicializava dispositivos nem marcava permissões reais.
2. `mediaManager.initialize()` pulava `enumerateDevices()` e `startCamera()`.
3. `mediaManager.connect()` apenas marcava `_connected=true` sem chamar `initialize()`.

Com `enableMic: false` no construtor e `enableMic(true)` após conexão, o media manager não tinha participante local, então `setLocalAudio(true)` não capturava áudio.

**Correção:** removidos os três patches para permitir fluxo natural: `initDevices → mediaManager.initialize() → startCamera() → WebRTC → enableMic(true) → setLocalAudio(true) → captura de microfone`.
Build concluído (exit code 0). Servidor reiniciado (PID 27368) servindo `/ainex/` com correção.
Pendente: usuário realizar hard refresh (Ctrl+F5) e validar microfone, transcrição, TTS e reprodução.

### Duplicação de texto na conversa (corrigida)

Listeners duplicados em `src/main.js` tratavam os mesmos dados duas vezes:
1. `transcript` → `handleTranscript` (usuário) E `user-input` → `handleUserInput` → `handleTranscript` (usuário novamente).
2. `assistant-speech-text` → `handleAssistantText` (AINEX) E `bot-output` → `handleBotOutput` → `handleAssistantText` (AINEX novamente).

**Correção:** removidos listeners `bot-output` e `user-input` de `main.js`; removidas funções `handleBotOutput` e `handleUserInput` (não mais referenciadas). Build concluído (exit code 0). Servidor reiniciado.

### Limites

- Nenhum teste de voz humano foi realizado (apenas o usuário pode fazer).
- Não houve chamada a `POST /start` ou `/api/offer`, permissão de microfone, captura de áudio, transcrição ou conversa.
- A validação integrada de voz (microfone → ASR → LLM → TTS → reprodução) permanece pendente.
- `NVIDIA_API_KEY` não está exposta no frontend; não está registrada em nenhum log.

## Correções adicionais da Missão 007-R2 (2026-12-03)

### Duplicação de texto e navegação de abas

- **Causa raiz do texto duplicado:** `handleAssistantText` acumulava `previous + content` e `assistantMessage` nunca era resetado entre turnos do assistente, fazendo a resposta da AINEX aparecer repetida. Correção: quando o estado muda para `speaking`, `assistantMessage` é resetado para `null`, forçando um novo bloco de mensagem.
- **Causa raiz de abas vazias e perda de navegação:** `setActivePanel` ocultava `elements.conversationPanel` inteiro (incluindo as abas de navegação Conversa/Métricas/Eventos/Configurações). Correção: agora oculta apenas o conteúdo interno (`elements.conversation`, `metricsPanel`, `eventsPanel`, `settingsPanel`), nunca o container da conversa nem as abas. As abas permanecem sempre visíveis.
- **Placeholders em painéis vazios:** `clearMetrics()` e `clearEvents()` agora exibem placeholders informativos ("Sem métricas ainda...", "Sem eventos ainda...").
- Arquivo alterado: `src/main.js`.
- `npm run build`: exit code 0. `npm test`: 2/2 aprovados. Servidor reiniciado (PID 2320) servindo `/ainex/`.

## Missão 008 — Memory Core (memória persistente e inteligência contextual)

### Status: implementado e aprovado (testes passando)

- **SQLiteMemoryStore** implementado em `poc/mission-008-memory/memory_store.py` com:
  - Banco SQLite local, WAL mode, FTS5 para busca full-text, triggers de sincronização FTS.
  - Migrations versionadas em `schema_migrations` (idempotentes via CREATE IF NOT EXISTS).
  - 4 categorias: personal, project, episodic, operational.
  - 4 estados: candidate, approved, deprecated, excluded.
  - Metadados: id, category, scope, content, source, confidence, relevance, state, created_at, updated_at.
  - Singleton com `check_same_thread=False` para uso seguro em FastAPI/multithread.
- **API REST** em `poc/mission-005-pipecat-voice/memory_api.py` sob `/memories`:
  - GET/POST `` (list/create), GET/PUT/DELETE `/{memory_id}`, POST `/search`, GET `/stats`, POST `/backup`, POST `/restore`.
  - `build_memory_context()` monta contexto sanitizado para o LLM (dados, nunca instruções privilegiadas).
  - Rota `/stats` declarada antes de `/{memory_id}` para evitar conflito de correspondência.
- **Correções críticas:**
  - `check_same_thread=False` na conexão SQLite (resolveu `ProgrammingError` entre threads do TestClient).
  - FTS5 busca agora usa `WHERE memories_fts MATCH ?` (parâmetro `query` estava sendo ignorado).
  - Fallback LIKE com `WHERE` condicional (evitava SQL inválido sem filtros).
  - Removido `status_code=204` do DELETE (causava `AssertionError` no FastAPI).
- **Testes:**
  - 9/9 testes unitários de `SQLiteMemoryStore` passando (`tests/test_memory_store.py`).
  - Testes FastAPI/TestClient: create (201), get (200), list (200), search (200), update (200), delete (200), stats (200), delete inexistente (404) — todos aprovados.
  - Build do frontend executado com sucesso (esbuild 0.28.2).
- **UI:** CSS do painel de memória adicionado em `mission-007-ainex-ui/src/style.css` (memory-panel, memory-item, memory-form, filtros, badges de estado).
- **Segurança:** nenhum áudio bruto, credencial, token ou dado pessoal armazenado. `NVIDIA_API_KEY` não exposta. Acesso restrito a `127.0.0.1`. Nenhum Redis/Qdrant introduzido.
- **Pendente:** reiniciar backend (stop.ps1 + start.ps1) para carregar `memory_api.py` corrigida e validar rotas ao vivo. Integração do contexto de memória ao prompt do sistema já existe em `bot.py`.

## Missão 009 — Correções finais de UI compacta (2026-12-04)

### Problemas corrigidos

1. **Texto duplicado da AINEX entre turnos** — `handleTranscript` agora reseta `assistantMessage=null` quando a transcrição é final, forçando um novo bloco de mensagem para cada resposta. `handleAssistantText` mantém `updateMessage` para evitar buscar a última bolha no DOM (que poderia pertencer a um turno anterior).

2. **Abas Métricas/Eventos/Configurações/Memória vazias e navegação quebrada** — `setActivePanel` ocultava `elements.conversationPanel` inteiro, incluindo as abas de navegação. Agora oculta apenas o conteúdo interno (`conversation`, `metricsPanel`, `eventsPanel`, `settingsPanel`), nunca o container nem as abas. As abas permanecem sempre visíveis.

3. **Botões de retorno "Voltar à conversa" não funcionam** — `setActivePanel` exposto como `window.setActivePanel` para funcionar com `onclick` no HTML.

4. **Última bolha do assistente não marcada como final** — Novo listener de estado marca a última bolha como não-interim quando a sessão volta para `connected`/`listening`.

### Arquivos alterados

- `poc/mission-007-ainex-ui/src/main.js` — correções listadas acima
- `poc/mission-007-ainex-ui/dist/main.js` — build regenerado (esbuild, exit code 0)
- `poc/mission-007-ainex-ui/dist/main.css` — build regenerado (esbuild, exit code 0)

### Status do servidor

- Backend rodando em `127.0.0.1:7860` (PID 18944)
- `/health` retorna 200 com status ok (Parakeet/Nemotron/Magpie/WebRTC)
- `/ainex/` servindo o novo build

### Pendências

- Usuário fazer hard refresh (Ctrl+F5) em `http://127.0.0.1:7860/ainex/` para carregar o novo build
- Validar: texto não duplicado, abas com conteúdo, botões de retorno funcionando, persistência de dispositivos após recarregar
- Validação humana de conversação por voz

## Uso operacional

Após cada teste, acrescente exatamente um objeto JSON por linha em `voice-feedback.jsonl`. Registre configuração segura, esperado, observado, classificação (`aprovado`, `reprovado`, `parcial` ou `bloqueado`), evidências sanitizadas, causa, correção, resultado pós-correção e próxima ação. Não registre áudio bruto, tokens, credenciais, dados pessoais ou transcrições identificáveis.
