import "./style.css";
import { AinexVoiceSession } from "./rtvi-adapter.js";
import { createNeuralOrb } from "./neural-orb.js";
import { orbStateFromSession, SESSION_STATES } from "./session-state.js";

const session = new AinexVoiceSession();
// Expose for debugging
window.ainexSession = session;
const elements = {
  // Main controls
  conversation: document.querySelector("#conversation"),
  end: document.querySelector("#end-session"),
  error: document.querySelector("#error-message"),
  hint: document.querySelector("#mic-hint"),
  reconnect: document.querySelector("#reconnect-session"),
  railDescription: document.querySelector("#rail-description"),
  railState: document.querySelector("#rail-state"),
  start: document.querySelector("#start-session"),
  statusDetail: document.querySelector("#status-detail"),
  statusIndicator: document.querySelector("#status-indicator"),
  statusLabel: document.querySelector("#status-label"),
  voiceCore: document.querySelector("#voice-core"),
  orbCanvas: document.querySelector("#neural-orb"),
  orbStage: document.querySelector("#orb-stage"),
  orbStateLabel: document.querySelector("#orb-state-label"),
  orbStateDetail: document.querySelector("#orb-state-detail"),
  orbError: document.querySelector("#orb-error"),
  orbActions: document.querySelector(".voice-actions-main"),
  orbAudioLevels: document.querySelector("#orb-audio-levels"),
  orbShell: document.querySelector("#ainex-shell"),
  legacyShell: document.querySelector("#legacy-app-shell"),
  drawerToggle: document.querySelector("#drawer-toggle"),
  drawerLayer: document.querySelector("#drawer-layer"),
  drawer: document.querySelector("#navigation-drawer"),
  drawerClose: document.querySelector("#drawer-close"),
  drawerNotice: document.querySelector("#drawer-notice"),
  returnToOrb: document.querySelector("#return-to-orb"),

  // Audio device controls
  micSelect: document.querySelector("#mic-select"),
  speakerSelect: document.querySelector("#speaker-select"),
  botAudioToggle: document.querySelector("#bot-audio-toggle"),

  // Chat por texto
  textInput: document.querySelector("#text-input"),
  textSend: document.querySelector("#text-send"),

  // Panels
  conversationPanel: document.querySelector("#conversation-panel"),
  eventsPanel: document.querySelector("#events-panel"),
  settingsPanel: document.querySelector("#settings-panel"),
  eventsContent: document.querySelector("#events-content"),
  panelTabs: document.querySelectorAll(".panel-tab"),

  // Audio level indicators
  localAudioLevel: document.querySelector("#local-audio-level"),
  remoteAudioLevel: document.querySelector("#remote-audio-level"),

  // Debug panel
  debugPanel: document.querySelector("#debug-panel"),
  debugToggle: document.querySelector("#debug-toggle"),
  debugLog: document.querySelector("#debug-log"),

  // Settings
  settingsMicSelect: document.querySelector("#settings-mic-select"),
  settingsSpeakerSelect: document.querySelector("#settings-speaker-select"),
  settingsMicStatus: document.querySelector("#settings-mic-status"),
  settingsSpeakerStatus: document.querySelector("#settings-speaker-status"),

  // Memory panel
  memoryPanel: document.querySelector("#memory-panel"),
  memoryList: document.querySelector("#memory-list"),
  memorySearch: document.querySelector("#memory-search"),
  memoryAdd: document.querySelector("#memory-add"),
  memoryForm: document.querySelector("#memory-form"),
  memoryFormTitle: document.querySelector("#memory-form-title"),
  memoryFormId: document.querySelector("#memory-form-id"),
  memoryFormCategory: document.querySelector("#memory-form-category"),
  memoryFormContent: document.querySelector("#memory-form-content"),
  memoryFormSource: document.querySelector("#memory-form-source"),
  memoryFormState: document.querySelector("#memory-form-state"),
  memoryFormCancel: document.querySelector("#memory-form-cancel"),
  memoryFormSave: document.querySelector("#memory-form-save"),
  memoryDeleteConfirm: document.querySelector("#memory-delete-confirm"),
  memoryDeleteId: document.querySelector("#memory-delete-id"),
  memoryDeleteCancel: document.querySelector("#memory-delete-cancel"),
  memoryDeleteConfirmBtn: document.querySelector("#memory-delete-confirm-btn"),
  memoryFilters: document.querySelectorAll(".memory-filter"),
};

const copyByState = {
  idle: ["Microfone desligado", "Ative a voz quando quiser conversar", "Pronta para começar", "Toque no microfone para solicitar acesso e iniciar."],
  connecting: ["Conectando", "Estabelecendo conexão WebRTC", "Conectando", "Aguardando a sessão de voz."],
  connected: ["Conectada", "Aguardando sua fala", "Pronta para ouvir", "O microfone está ativo nesta sessão."],
  listening: ["Escutando", "Sua fala está sendo captada", "Escutando", "Pode falar. AINEX está ouvindo."],
  thinking: ["Processando", "Sua fala foi recebida", "Processando sua fala", "Aguardando a resposta do pipeline."],
  speaking: ["Respondendo", "AINEX está falando", "AINEX está respondendo", "A resposta de voz está sendo reproduzida."],
  error: ["Falha na conexão", "Confira o acesso ao microfone e tente novamente", "Falha na conexão", "Verifique a permissão do microfone e a disponibilidade do servidor."],
  closed: ["Microfone desligado", "A conversa foi encerrada", "Sessão encerrada", "Ative a voz quando quiser conversar."],
};

let assistantMessage = null;
const userMessages = new Map();
const messageSequence = { value: 0 };
let activePanel = "conversation";
let memoryRequestSequence = 0;
let memorySearchDebounce = null;
const orb = createNeuralOrb(elements.orbCanvas);

function renderState(state) {
  const [label, detail, railState, railDescription] = copyByState[state] ?? copyByState.error;
  elements.statusIndicator.dataset.state = state;
  elements.orbStage.dataset.state = state;
  elements.voiceCore?.setAttribute("data-state", state);
  elements.statusLabel.textContent = label;
  elements.statusDetail.textContent = detail;
  elements.orbStateLabel.textContent = railState;
  elements.orbStateDetail.textContent = railDescription;
  elements.railState.textContent = railState;
  elements.railDescription.textContent = railDescription;
  elements.legacyShell.dataset.sessionState = state;
  elements.statusIndicator.setAttribute("aria-label", railState);
  elements.orbStage.setAttribute("aria-label", railState);
  orb.setState(orbStateFromSession(state));
  elements.start.disabled = state === SESSION_STATES.CONNECTING;
  elements.end.disabled = [SESSION_STATES.IDLE, SESSION_STATES.CLOSED].includes(state);
  // Botão principal sempre visível, nunca desaparece
  elements.start.hidden = false;
  elements.reconnect.hidden = state !== SESSION_STATES.ERROR;
  // Texto do botão conforme o estado
  const buttonTextByState = {
    [SESSION_STATES.IDLE]: "Iniciar conversa",
    [SESSION_STATES.CONNECTING]: "Conectando",
    [SESSION_STATES.CONNECTED]: "Conversando",
    [SESSION_STATES.LISTENING]: "Conversando",
    [SESSION_STATES.THINKING]: "Processando",
    [SESSION_STATES.SPEAKING]: "AINEX está falando",
    [SESSION_STATES.ERROR]: "Tentar novamente",
    [SESSION_STATES.CLOSED]: "Iniciar conversa",
  };
  elements.start.querySelector("span").textContent = buttonTextByState[state] ?? "Iniciar conversa";
  // Classe de estado para estilo visual do botão fixo
  elements.start.className = "mic-button";
  if (state === SESSION_STATES.CONNECTING) elements.start.classList.add("fixed", "connecting");
  else if (state === SESSION_STATES.CONNECTED || state === SESSION_STATES.LISTENING) elements.start.classList.add("fixed", "conversando");
  else if (state === SESSION_STATES.THINKING) elements.start.classList.add("fixed", "conversando");
  else if (state === SESSION_STATES.SPEAKING) elements.start.classList.add("fixed", "conversando");
  else if (state === SESSION_STATES.ERROR) elements.start.classList.add("fixed", "erro");
  else if (state === SESSION_STATES.CLOSED) elements.start.classList.add("fixed", "encerrar");
  else elements.start.classList.add("fixed");
  elements.hint.textContent =
    state === SESSION_STATES.LISTENING ? "AINEX está ouvindo sua fala." :
    state === SESSION_STATES.THINKING ? "Sua fala foi recebida." :
    state === SESSION_STATES.SPEAKING ? "A resposta está sendo reproduzida." :
    state === SESSION_STATES.CONNECTED ? "Microfone ativo nesta sessão." :
    "O microfone permanece desligado até você iniciar.";
  document.querySelectorAll("[data-step]").forEach((item) => {
    item.classList.toggle("is-active", item.dataset.step === state);
  });
}

function addMessage(role, text, { interim = false } = {}) {
  const welcome = document.querySelector("#welcome");
  welcome?.remove();
  const message = document.createElement("article");
  const body = document.createElement("p");
  const meta = document.createElement("span");
  message.className = `message message-${role}${interim ? " is-interim" : ""}`;
  message.dataset.messageId = String(++messageSequence.value);
  meta.className = "message-author";
  meta.textContent = role === "user" ? "Você" : "AINEX";
  body.className = "message-text";
  body.textContent = text;
  message.append(meta, body);
  elements.conversation.append(message);
  message.scrollIntoView({ block: "end", behavior: "smooth" });
  return message;
}

function updateMessage(message, text, interim) {
  if (!message) return addMessage("assistant", text);
  const textElement = message.querySelector(".message-text");
  if (textElement) textElement.textContent = text;
  message.classList.toggle("is-interim", interim);
  return message;
}

function handleTranscript({ text, final, user_id: userId }) {
  const content = String(text ?? "").trim();
  if (!content) return;
  const key = userId ?? "local";
  const existing = userMessages.get(key);
  const message = existing ? updateMessage(existing, content, !final) : addMessage("user", content, { interim: !final });
  userMessages.set(key, message);
  if (final) {
    userMessages.delete(key);
    // Novo turno do usuário: reseta o acumulador de resposta do assistente
    // para que a próxima bolha de AINEX seja criada como nova mensagem.
    assistantMessage = null;
  }
}

function handleAssistantText({ text }) {
  const content = String(text ?? "");
  if (!content.trim()) return;
  // O TTS/LLM envia o texto acumulado completo a cada evento, não fragmentos
  // incrementais. Usamos o conteúdo direto para evitar duplicação.
  assistantMessage = updateMessage(assistantMessage, content, true);
}

function showError(message) {
  elements.error.textContent = message;
  elements.error.hidden = false;
  elements.orbError.textContent = message;
  elements.orbError.hidden = false;
}

function clearError() {
  elements.error.textContent = "";
  elements.error.hidden = true;
  elements.orbError.textContent = "";
  elements.orbError.hidden = true;
}

function updateMicSelect(mics) {
  const currentMic = session.getSelectedMic();
  const currentValue = currentMic?.deviceId ?? "";
  const options = mics.map((mic) => {
    const option = document.createElement("option");
    option.value = String(mic.deviceId ?? "");
    option.textContent =
      mic.label || `Microfone ${String(mic.deviceId ?? "").slice(0, 8)}`;
    option.selected = mic.deviceId === currentValue;
    return option;
  });
  elements.micSelect.replaceChildren(...options);
  // Re-query settings select at call time to avoid stale null reference
  const settingsMicSelect = document.getElementById("settings-mic-select");
  if (settingsMicSelect) {
    settingsMicSelect.replaceChildren(...options.map((option) => option.cloneNode(true)));
    settingsMicSelect.disabled = mics.length === 0;
  }
}

function updateSpeakerSelect(speakers) {
  const currentSpeaker = session.getSelectedSpeaker();
  const currentValue = currentSpeaker?.deviceId ?? "";
  const options = speakers.map((speaker) => {
    const option = document.createElement("option");
    option.value = String(speaker.deviceId ?? "");
    option.textContent =
      speaker.label || `Alto-falante ${String(speaker.deviceId ?? "").slice(0, 8)}`;
    option.selected = speaker.deviceId === currentValue;
    return option;
  });
  elements.speakerSelect.replaceChildren(...options);
  // Re-query settings select at call time to avoid stale null reference
  const settingsSpeakerSelect = document.getElementById("settings-speaker-select");
  if (settingsSpeakerSelect) {
    settingsSpeakerSelect.replaceChildren(
      ...options.map((option) => option.cloneNode(true)),
    );
    settingsSpeakerSelect.disabled = speakers.length === 0;
  }
}

function addEvent(event) {
  const placeholder = elements.eventsContent.querySelector(".empty-placeholder");
  if (placeholder) placeholder.remove();
  const item = document.createElement("div");
  item.className = "event-item";
  const time = new Date().toLocaleTimeString();
  const timeElement = document.createElement("span");
  timeElement.className = "event-time";
  timeElement.textContent = `[${time}]`;
  const typeElement = document.createElement("span");
  typeElement.className = "event-type";
  typeElement.textContent = String(event.type || "message");
  const dataElement = document.createElement("pre");
  dataElement.className = "event-data";
  dataElement.textContent = JSON.stringify(event.data || event, null, 2) ?? "";
  item.append(timeElement, typeElement, dataElement);
  elements.eventsContent.append(item);
  elements.eventsContent.scrollTop = elements.eventsContent.scrollHeight;
}

function clearEvents() {
  elements.eventsContent.innerHTML = `<div class="empty-placeholder" style="color: var(--faint); font-size: 10px; text-align: center; padding: 20px;">Sem eventos ainda. Converse com a AINEX para ver os eventos de sinalização.</div>`;
}

// ── Memory panel ────────────────────────────────────────────────────────

function showMemoryMessage(message, isError = false) {
  const placeholder = document.createElement("div");
  placeholder.className = "empty-placeholder";
  placeholder.textContent = message;
  if (isError) placeholder.style.color = "var(--danger)";
  elements.memoryList.replaceChildren(placeholder);
}

async function loadMemories() {
  if (!elements.memoryList) return;
  const requestId = ++memoryRequestSequence;
  try {
    const params = new URLSearchParams();
    if (memoryCurrentCategory !== "all") params.append("category", memoryCurrentCategory);
    params.append("limit", "100");

    const response = await fetch(`/memories?${params.toString()}`);
    if (!response.ok) throw new Error(`Falha ao carregar memórias: ${response.status}`);
    const memories = await response.json();
    if (requestId !== memoryRequestSequence) return;
    renderMemories(memories);
  } catch (error) {
    console.warn("[memory] Failed to load memories:", error);
    if (requestId === memoryRequestSequence) {
      showMemoryMessage("Não foi possível carregar as memórias.", true);
    }
  }
}

function renderMemories(memories) {
  if (!elements.memoryList) return;
  const fragment = document.createDocumentFragment();
  if (!memories || memories.length === 0) {
    showMemoryMessage("Nenhuma memória encontrada.");
    return;
  }
  const stateLabels = {
    approved: "aprovada",
    candidate: "candidata",
    deprecated: "obsoleta",
    excluded: "excluída",
  };
  for (const mem of memories) {
    const item = document.createElement("article");
    item.className = "memory-item";
    const header = document.createElement("div");
    header.className = "memory-item-header";
    const category = document.createElement("span");
    category.className = "memory-category";
    category.textContent = String(mem.category ?? "");
    const state = String(mem.state ?? "");
    const stateBadge = document.createElement("span");
    stateBadge.classList.add("memory-state");
    if (Object.hasOwn(stateLabels, state)) {
      stateBadge.classList.add(`state-${state}`);
    }
    stateBadge.textContent = stateLabels[state] ?? "desconhecida";
    header.append(category, stateBadge);

    const content = document.createElement("div");
    content.className = "memory-content";
    content.textContent = String(mem.content ?? "");

    const metadata = document.createElement("div");
    metadata.className = "memory-item-meta";
    const source = document.createElement("span");
    source.className = "memory-source";
    source.textContent = `Origem: ${String(mem.source ?? "")}`;
    const confidence = document.createElement("span");
    confidence.className = "memory-confidence";
    const confidenceValue = Number(mem.confidence);
    confidence.textContent = Number.isFinite(confidenceValue)
      ? `Confiança: ${(confidenceValue * 100).toFixed(0)}%`
      : "Confiança: indisponível";
    const updated = document.createElement("span");
    updated.className = "memory-updated";
    const updatedDate = new Date(mem.updated_at);
    updated.textContent = Number.isNaN(updatedDate.valueOf())
      ? "Data indisponível"
      : updatedDate.toLocaleDateString("pt-BR");
    metadata.append(source, confidence, updated);

    const actions = document.createElement("div");
    actions.className = "memory-item-actions";
    const id = String(mem.id ?? "");
    const edit = document.createElement("button");
    edit.className = "memory-action edit";
    edit.dataset.id = id;
    edit.title = "Editar";
    edit.type = "button";
    edit.textContent = "Editar";
    const remove = document.createElement("button");
    remove.className = "memory-action delete";
    remove.dataset.id = id;
    remove.title = "Excluir";
    remove.type = "button";
    remove.textContent = "Excluir";
    actions.append(edit, remove);

    item.append(header, content, metadata, actions);
    fragment.append(item);
  }
  elements.memoryList.replaceChildren(fragment);
  // Attach action listeners
  elements.memoryList.querySelectorAll(".memory-action.edit").forEach(btn => {
    btn.addEventListener("click", () => openEditForm(btn.dataset.id));
  });
  elements.memoryList.querySelectorAll(".memory-action.delete").forEach(btn => {
    btn.addEventListener("click", () => openDeleteConfirm(btn.dataset.id));
  });
}

async function openEditForm(memoryId) {
  memoryEditId = memoryId;
  if (!elements.memoryFormTitle || !elements.memoryFormId || !elements.memoryFormCategory ||
      !elements.memoryFormContent || !elements.memoryFormSource || !elements.memoryFormState ||
      !elements.memoryForm || !elements.memoryList) return;
  elements.memoryFormTitle.textContent = "Editar memória";
  elements.memoryFormId.value = memoryId;
  elements.memoryForm.style.display = "block";
  elements.memoryList.style.display = "none";
  try {
    const response = await fetch(`/memories/${encodeURIComponent(String(memoryId))}`);
    if (!response.ok) throw new Error(`Falha ao carregar memória: ${response.status}`);
    const mem = await response.json();
    if (memoryEditId !== memoryId) return;
    elements.memoryFormCategory.value = mem.category;
    elements.memoryFormContent.value = mem.content;
    elements.memoryFormSource.value = mem.source;
    elements.memoryFormState.value = mem.state;
  } catch (error) {
    console.warn("[memory] Failed to fetch memory for edit:", error);
    showError(`Erro ao carregar memória: ${error.message}`);
  }
}

function openDeleteConfirm(memoryId) {
  memoryDeleteTargetId = memoryId;
  if (!elements.memoryDeleteConfirm || !elements.memoryDeleteId) return;
  elements.memoryDeleteId.value = memoryId;
  elements.memoryDeleteConfirm.style.display = "block";
}

function closeEditForm() {
  if (!elements.memoryForm || !elements.memoryList) return;
  elements.memoryForm.style.display = "none";
  elements.memoryList.style.display = "block";
  memoryEditId = null;
  elements.memoryFormContent.value = "";
}

function closeDeleteConfirm() {
  if (!elements.memoryDeleteConfirm) return;
  elements.memoryDeleteConfirm.style.display = "none";
  memoryDeleteTargetId = null;
}

async function saveMemory() {
  if (!elements.memoryFormContent || !elements.memoryFormCategory ||
      !elements.memoryFormSource || !elements.memoryFormState) return;
  const content = elements.memoryFormContent.value.trim();
  if (!content) return;
  const payload = {
    category: elements.memoryFormCategory.value,
    content,
    source: elements.memoryFormSource.value || "usuário",
    state: elements.memoryFormState.value,
    confidence: 1.0,
    relevance: 1.0,
  };
  const method = memoryEditId ? "PUT" : "POST";
  const url = memoryEditId
    ? `/memories/${encodeURIComponent(String(memoryEditId))}`
    : "/memories";
  try {
    const response = await fetch(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) throw new Error(`Falha ao salvar memória: ${response.status}`);
    closeEditForm();
    await refreshMemories();
  } catch (error) {
    console.warn("[memory] Failed to save memory:", error);
    showError(`Erro ao salvar memória: ${error.message}`);
  }
}

async function deleteMemory() {
  if (!memoryDeleteTargetId) return;
  try {
    const response = await fetch(
      `/memories/${encodeURIComponent(String(memoryDeleteTargetId))}`,
      {
        method: "DELETE",
      },
    );
    if (!response.ok && response.status !== 204) throw new Error(`Falha ao excluir memória: ${response.status}`);
    closeDeleteConfirm();
    await refreshMemories();
  } catch (error) {
    console.warn("[memory] Failed to delete memory:", error);
    showError(`Erro ao excluir memória: ${error.message}`);
  }
}

async function searchMemories(query) {
  const searchQuery = query.trim();
  if (!searchQuery) {
    await loadMemories();
    return;
  }
  const requestId = ++memoryRequestSequence;
  try {
    const body = { query: searchQuery, limit: 20 };
    if (memoryCurrentCategory !== "all") body.category = memoryCurrentCategory;
    const response = await fetch("/memories/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!response.ok) throw new Error(`Falha na busca: ${response.status}`);
    const results = await response.json();
    if (requestId !== memoryRequestSequence) return;
    renderMemories(results.map(r => r.record));
  } catch (error) {
    console.warn("[memory] Search failed:", error);
    if (requestId === memoryRequestSequence) {
      showMemoryMessage("Não foi possível concluir a busca.", true);
    }
  }
}

function refreshMemories() {
  if (memorySearchDebounce) {
    clearTimeout(memorySearchDebounce);
    memorySearchDebounce = null;
  }
  const query = elements.memorySearch?.value ?? "";
  return query.trim() ? searchMemories(query) : loadMemories();
}

// ── Memory event listeners ────────────────────────────────────────────

function initMemoryControls() {
  if (!elements.memoryAdd || !elements.memoryFormCancel || !elements.memoryFormSave ||
      !elements.memoryForm || !elements.memoryDeleteCancel || !elements.memoryDeleteConfirmBtn ||
      !elements.memorySearch) return;

  elements.memoryAdd.addEventListener("click", () => {
    memoryEditId = null;
    if (!elements.memoryFormTitle || !elements.memoryFormId || !elements.memoryFormCategory ||
        !elements.memoryFormContent || !elements.memoryFormSource || !elements.memoryFormState ||
        !elements.memoryList) return;
    elements.memoryFormTitle.textContent = "Nova memória";
    elements.memoryFormId.value = "";
    elements.memoryFormCategory.value = "personal";
    elements.memoryFormContent.value = "";
    elements.memoryFormSource.value = "usuário";
    elements.memoryFormState.value = "candidate";
    elements.memoryForm.style.display = "block";
    elements.memoryList.style.display = "none";
  });

  elements.memoryFormCancel.addEventListener("click", closeEditForm);
  elements.memoryFormSave.addEventListener("click", saveMemory);

  elements.memoryDeleteCancel.addEventListener("click", closeDeleteConfirm);
  elements.memoryDeleteConfirmBtn.addEventListener("click", deleteMemory);

  elements.memorySearch.addEventListener("input", (e) => {
    const query = e.target.value;
    memoryRequestSequence += 1;
    if (memorySearchDebounce) clearTimeout(memorySearchDebounce);
    memorySearchDebounce = setTimeout(() => {
      memorySearchDebounce = null;
      searchMemories(query);
    }, 250);
  });

  elements.memoryFilters.forEach(filter => {
    filter.addEventListener("click", () => {
      elements.memoryFilters.forEach(f => f.classList.toggle("active", f === filter));
      memoryCurrentCategory = filter.dataset.category ?? "all";
      refreshMemories();
    });
  });
}

function setActivePanel(panel) {
  const panels = ["conversation", "events", "settings", "memory"];
  if (!panels.includes(panel)) return;
  activePanel = panel;
  elements.panelTabs.forEach(tab => {
    tab.classList.toggle("active", tab.dataset.panel === panel);
  });
  const isConversation = panel === "conversation";
  elements.eventsPanel.classList.toggle("hidden", panel !== "events");
  elements.settingsPanel.classList.toggle("hidden", panel !== "settings");
  elements.memoryPanel.classList.toggle("hidden", panel !== "memory");
  elements.conversation.classList.toggle("hidden", !isConversation);
  document.querySelector(".conversation-heading")?.classList.toggle("hidden", !isConversation);
  document.querySelector(".composer")?.classList.toggle("hidden", !isConversation);
  elements.legacyShell.dataset.activePanel = panel;
  elements.legacyShell.hidden = false;
  elements.legacyShell.classList.add("utility-mode");
  elements.orbShell.hidden = true;
  closeDrawer(false);
  elements.returnToOrb.focus();
  if (panel === "memory") {
    refreshMemories();
  }
}

window.setActivePanel = setActivePanel;

function returnToOrb() {
  elements.legacyShell.hidden = true;
  elements.legacyShell.classList.remove("utility-mode");
  elements.orbShell.hidden = false;
  closeDrawer();
}

function setDrawerOpen(open, restoreFocus = true) {
  elements.drawerLayer.hidden = !open;
  elements.drawer.setAttribute("aria-hidden", String(!open));
  elements.drawer.inert = !open;
  elements.drawerToggle.setAttribute("aria-expanded", String(open));
  elements.drawerToggle.setAttribute("aria-label", open ? "Fechar menu" : "Abrir menu");
  if (open) elements.drawerClose.focus();
  else if (restoreFocus) elements.drawerToggle.focus();
}

function closeDrawer(restoreFocus = true) {
  if (!elements.drawerLayer.hidden) setDrawerOpen(false, restoreFocus);
}

function selectDrawerView(view, label) {
  elements.drawerNotice.hidden = true;
  elements.drawerNotice.textContent = "";
  if (view === "assistant") {
    returnToOrb();
    return;
  }
  if (view === "settings") {
    setActivePanel("settings");
    return;
  }
  if (view === "audit") {
    setActivePanel("events");
    return;
  }
  if (view === "memory") {
    setActivePanel("memory");
    return;
  }
  if (view === "text") {
    setActivePanel("conversation");
    return;
  }

  elements.drawerNotice.textContent = `${label} ainda não implementado. Nenhuma ação foi executada.`;
  elements.drawerNotice.hidden = false;
}

function initializeOrbInterface() {
  elements.orbActions.append(elements.start, elements.end, elements.reconnect);
  elements.orbAudioLevels.append(document.querySelector(".audio-levels"));
  elements.settingsPanel.append(document.querySelector("#audio-devices-card"));
  elements.legacyShell.querySelector(".topbar").append(elements.error);

  elements.drawerToggle.addEventListener("click", () => {
    setDrawerOpen(elements.drawerLayer.hidden);
  });
  elements.drawerClose.addEventListener("click", closeDrawer);
  elements.drawerLayer.querySelector(".drawer-scrim").addEventListener("click", closeDrawer);
  elements.returnToOrb.addEventListener("click", returnToOrb);
  elements.drawer.querySelectorAll("[data-drawer-view]").forEach((button) => {
    button.addEventListener("click", () => {
      selectDrawerView(button.dataset.drawerView, button.querySelector("span")?.textContent ?? button.textContent.trim());
    });
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !elements.drawerLayer.hidden) closeDrawer();
  });
  window.addEventListener("pagehide", (event) => {
    if (!event.persisted) orb.destroy();
  });
}

function updateAudioLevel(element, level) {
  if (!element) return;
  const normalizedLevel = Math.min(1, Math.max(0, Number(level) || 0));
  element.style.width = `${normalizedLevel * 100}%`;
}

const STORAGE_KEYS = {
  micDeviceId: "ainex.micDeviceId",
  speakerDeviceId: "ainex.speakerDeviceId",
};

// Memory state
let memoryEditId = null;
let memoryDeleteTargetId = null;
let memoryCurrentCategory = "all";

function loadPreferredDeviceId(key) {
  try {
    return localStorage.getItem(key) || null;
  } catch (error) {
    console.warn("Failed to read localStorage:", error);
    return null;
  }
}

function savePreferredDeviceId(key, deviceId) {
  try {
    if (deviceId) localStorage.setItem(key, deviceId);
  } catch (error) {
    console.warn("Failed to write localStorage:", error);
  }
}

async function populateAudioDevices() {
  try {
    // Enumerate devices directly via the browser API so the settings selects
    // are populated with real devices even when the transport's initDevices
    // is patched as a no-op (to avoid microphone permission during init).
    let mics = [];
    let speakers = [];
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      mics = devices.filter(d => d.kind === "audioinput");
      speakers = devices.filter(d => d.kind === "audiooutput");
    } catch (enumError) {
      console.warn("[main] enumerateDevices failed, falling back to transport:", enumError);
    }

    // Fallback to transport-provided devices if enumeration returned nothing
    if (!mics || mics.length === 0) {
      const transportMics = await session.getMics();
      mics = transportMics || [];
    }
    if (!speakers || speakers.length === 0) {
      const transportSpeakers = await session.getSpeakers();
      speakers = transportSpeakers || [];
    }

    updateMicSelect(mics);
    updateSpeakerSelect(speakers);

    // Restore preferred microphone from localStorage
    const preferredMic = loadPreferredDeviceId(STORAGE_KEYS.micDeviceId);
    if (preferredMic && mics.some(m => m.deviceId === preferredMic)) {
      elements.micSelect.value = preferredMic;
      try {
        await session.setMic(preferredMic);
      } catch (error) {
        console.warn("Failed to restore preferred mic:", error);
      }
    }

    // Restore preferred speaker from localStorage
    const preferredSpeaker = loadPreferredDeviceId(STORAGE_KEYS.speakerDeviceId);
    if (preferredSpeaker && speakers.some(s => s.deviceId === preferredSpeaker)) {
      elements.speakerSelect.value = preferredSpeaker;
      try {
        await session.setSpeaker(preferredSpeaker);
      } catch (error) {
        console.warn("Failed to restore preferred speaker:", error);
      }
    }
  } catch (error) {
    console.warn("Failed to populate audio devices:", error);
  }
}

async function connect() {
  clearError();
  assistantMessage = null;
  userMessages.clear();
  clearEvents();
  try {
    await session.connect();
    // Enable microphone after connection is established (initialized with mic disabled to avoid permission prompt during init)
    try {
      await session.enableMic(true);
    } catch (micError) {
      console.warn("[main] Failed to enable mic:", micError);
      // Não bloqueia o restante — dispositivos ainda podem ser listados
    }
    // Populate audio devices after connection (executa mesmo se o mic falhar)
    await populateAudioDevices();
    // Check for existing remote audio tracks (in case they were added before callback registration)
    await connectExistingBotAudioTracks();
  } catch (error) {
    showError(error instanceof Error ? error.message : "Não foi possível iniciar a sessão.");
  }
}

async function connectExistingBotAudioTracks() {
  try {
    // Use the public method on the session class
    session.connectExistingRemoteAudioTracks?.();
  } catch (error) {
    console.warn("[main] Failed to connect existing bot audio tracks:", error);
  }
}

async function handleMicChange(event) {
  const micId = event.target.value;
  try {
    await session.setMic(micId);
    savePreferredDeviceId(STORAGE_KEYS.micDeviceId, micId);
    const mics = await session.getMics();
    updateMicSelect(mics);
  } catch (error) {
    showError(`Erro ao trocar microfone: ${error.message}`);
  }
}

async function handleSpeakerChange(event) {
  const speakerId = event.target.value;
  try {
    await session.setSpeaker(speakerId);
    savePreferredDeviceId(STORAGE_KEYS.speakerDeviceId, speakerId);
    const speakers = await session.getSpeakers();
    updateSpeakerSelect(speakers);
  } catch (error) {
    showError(`Erro ao trocar alto-falante: ${error.message}`);
  }
}

async function handleSettingsMicChange(event) {
  const micId = event.target.value;
  try {
    await session.setMic(micId);
    savePreferredDeviceId(STORAGE_KEYS.micDeviceId, micId);
    const mics = await session.getMics();
    updateMicSelect(mics);
    // Also update the main panel select to stay in sync
    elements.micSelect.value = micId;
  } catch (error) {
    showError(`Erro ao trocar microfone: ${error.message}`);
  }
}

async function handleSettingsSpeakerChange(event) {
  const speakerId = event.target.value;
  try {
    await session.setSpeaker(speakerId);
    savePreferredDeviceId(STORAGE_KEYS.speakerDeviceId, speakerId);
    const speakers = await session.getSpeakers();
    updateSpeakerSelect(speakers);
    elements.speakerSelect.value = speakerId;
  } catch (error) {
    showError(`Erro ao trocar alto-falante: ${error.message}`);
  }
}

function handleBotAudioToggle(event) {
  const enabled = event.target.checked;
  const audioEl = document.getElementById("bot-audio");
  if (audioEl) {
    audioEl.muted = !enabled;
    if (enabled && audioEl.srcObject) {
      audioEl.play().catch((err) => console.warn("Bot audio play failed:", err));
    }
  }
}

// ── Chat por texto ─────────────────────────────────────────────────────

async function handleTextSend() {
  const input = elements.textInput;
  if (!input || elements.textSend.disabled) return;
  const text = input.value.trim();
  if (!text) return;

  // Desabilita o botão enquanto envia
  elements.textSend.disabled = true;
  input.disabled = true;
  elements.textSend.textContent = "Enviando...";

  // Exibe a mensagem do usuário imediatamente
  addMessage("user", text);
  input.value = "";

  // Cria uma mensagem temporária do assistente para exibir a resposta
  const assistantMsg = addMessage("assistant", "", { interim: true });

  try {
    const response = await fetch("/chat/text", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });

    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      throw new Error(
        errData.detail || errData.error || `Falha no servidor: ${response.status}`,
      );
    }

    const data = await response.json();
    const replyText = data.text || "";

    // Atualiza a mensagem do assistente com a resposta (não interim)
    updateMessage(assistantMsg, replyText, false);

    // Toca o áudio TTS se disponível
    if (data.audio_base64) {
      try {
        const audioEl = document.getElementById("bot-audio");
        if (audioEl) {
          const audioBytes = Uint8Array.from(atob(data.audio_base64), c => c.charCodeAt(0));
          const blob = new Blob([audioBytes], { type: "audio/wav" });
          const url = URL.createObjectURL(blob);
          audioEl.src = url;
          await audioEl.play().catch((err) => console.warn("TTS play failed:", err));
        }
      } catch (playErr) {
        console.warn("[text-chat] Falha ao reproduzir áudio TTS:", playErr);
      }
    }
  } catch (error) {
    console.warn("[text-chat] Erro:", error);
    updateMessage(assistantMsg, `Erro: ${error.message}`, false);
    showError(error.message);
  } finally {
    elements.textSend.disabled = !input.value.trim();
    input.disabled = false;
    elements.textSend.textContent = "Enviar";
    input.focus();
  }
}

function initTextChat() {
  if (!elements.textInput || !elements.textSend) return;

  // Habilita/desabilita o botão conforme o input tem conteúdo
  elements.textInput.addEventListener("input", () => {
    elements.textSend.disabled = !elements.textInput.value.trim();
  });

  // Enviar ao pressionar Enter
  elements.textInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleTextSend();
    }
  });

  elements.textSend.addEventListener("click", handleTextSend);
}

elements.start.addEventListener("click", connect);
elements.reconnect.addEventListener("click", connect);
elements.end.addEventListener("click", async () => {
  clearError();
  await session.disconnect();
});
elements.micSelect?.addEventListener("change", handleMicChange);
elements.speakerSelect?.addEventListener("change", handleSpeakerChange);
elements.settingsMicSelect?.addEventListener("change", handleSettingsMicChange);
elements.settingsSpeakerSelect?.addEventListener("change", handleSettingsSpeakerChange);
elements.botAudioToggle?.addEventListener("change", handleBotAudioToggle);

// Chat por texto
initTextChat();

elements.panelTabs.forEach(tab => {
  tab.addEventListener("click", () => setActivePanel(tab.dataset.panel));
});

session.addEventListener("state", ({ detail }) => renderState(detail.state));
session.addEventListener("transcript", ({ detail }) => handleTranscript(detail));
session.addEventListener("assistant-speech-text", ({ detail }) => handleAssistantText(detail));
session.addEventListener("error", ({ detail }) => showError(detail.message));
session.addEventListener("mics-updated", ({ detail }) => updateMicSelect(detail.mics));
session.addEventListener("speakers-updated", ({ detail }) => updateSpeakerSelect(detail.speakers));
session.addEventListener("server-message", ({ detail }) => {
  const { data } = detail || {};
  addEvent({ type: "server", data: data });
});
session.addEventListener("bot-interrupted", () => {
  addEvent({ type: "interrupted", data: { message: "Bot interrupted" } });
  if (assistantMessage) {
    assistantMessage.classList.remove("is-interim");
    assistantMessage = null;
  }
});
session.addEventListener("local-audio-level", ({ detail }) => {
  updateAudioLevel(elements.localAudioLevel, detail.level);
  orb.setInputLevel(detail.level);
});
session.addEventListener("remote-audio-level", ({ detail }) => {
  updateAudioLevel(elements.remoteAudioLevel, detail.level);
  orb.setOutputLevel(detail.level);
});

session.addEventListener("state", ({ detail }) => {
  // Quando a sessão volta para conectada/escuta após a fala do assistente,
  // marca a última bolha como resposta final (não mais interim).
  if ((detail.state === "connected" || detail.state === "listening") && assistantMessage) {
    assistantMessage.classList.remove("is-interim");
  }
});

// Track event listeners for bot audio playback
session.addEventListener("track-started", ({ detail }) => {
  const { track, participant } = detail;
  if (participant && !participant.local && track.kind === "audio") {
    console.log("[main] Bot audio track started:", track.id);
  }
});

session.addEventListener("track-stopped", ({ detail }) => {
  const { track, participant } = detail;
  if (participant && !participant.local && track.kind === "audio") {
    console.log("[main] Bot audio track stopped:", track.id);
  }
});

// Debug panel functionality
function initDebugPanel() {
  if (!elements.debugPanel || !elements.debugToggle || !elements.debugLog) return;

  // Make debug panel accessible via keyboard shortcut (Ctrl+Shift+D)
  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey && e.shiftKey && e.key === "D") {
      e.preventDefault();
      elements.debugPanel.style.display = 
        elements.debugPanel.style.display === "none" ? "flex" : "none";
    }
  });

  elements.debugToggle.addEventListener("click", () => {
    elements.debugPanel.style.display = "none";
  });

  // Expose global debug function for rtvi-adapter
  window.ainexDebug = (message, type = "info") => {
    const entry = document.createElement("div");
    entry.className = "debug-entry";
    entry.classList.add(["info", "error"].includes(type) ? type : "info");
    const timestamp = new Date().toLocaleTimeString();
    const timeElement = document.createElement("span");
    timeElement.className = "debug-timestamp";
    timeElement.textContent = `[${timestamp}]`;
    const messageElement = document.createElement("span");
    messageElement.textContent = String(message);
    entry.append(timeElement, messageElement);
    elements.debugLog.appendChild(entry);
    elements.debugLog.scrollTop = elements.debugLog.scrollHeight;
  };

  console.log("[AINEX] Debug panel initialized. Press Ctrl+Shift+D to toggle.");
}

// Patch console.log to also send to debug panel
const originalConsoleLog = console.log.bind(console);
console.log = (...args) => {
  originalConsoleLog(...args);
  if (window.ainexDebug) {
    const message = args.map(a => typeof a === 'object' ? JSON.stringify(a) : String(a)).join(' ');
    if (message.startsWith('[AINEX]') || message.startsWith('[main]')) {
      window.ainexDebug(message, 'info');
    }
  }
};

const originalConsoleWarn = console.warn.bind(console);
console.warn = (...args) => {
  originalConsoleWarn(...args);
  if (window.ainexDebug) {
    const message = args.map(a => typeof a === 'object' ? JSON.stringify(a) : String(a)).join(' ');
    if (message.startsWith('[AINEX]') || message.startsWith('[main]')) {
      window.ainexDebug(message, 'error');
    }
  }
};

initDebugPanel();

// Initialize memory panel controls
initMemoryControls();

clearEvents();

initializeOrbInterface();
renderState(SESSION_STATES.IDLE);
