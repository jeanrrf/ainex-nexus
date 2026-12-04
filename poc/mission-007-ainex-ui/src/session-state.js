export const SESSION_STATES = Object.freeze({
  IDLE: "idle",
  CONNECTING: "connecting",
  CONNECTED: "connected",
  LISTENING: "listening",
  THINKING: "thinking",
  SPEAKING: "speaking",
  ERROR: "error",
  CLOSED: "closed",
});

export const NEURAL_ORB_STATES = Object.freeze({
  IDLE: "idle",
  LISTENING: "listening",
  PROCESSING: "processing",
  SPEAKING: "speaking",
  ERROR: "error",
});

export function orbStateFromSession(sessionState) {
  switch (sessionState) {
    case SESSION_STATES.LISTENING:
      return NEURAL_ORB_STATES.LISTENING;
    case SESSION_STATES.THINKING:
      return NEURAL_ORB_STATES.PROCESSING;
    case SESSION_STATES.SPEAKING:
      return NEURAL_ORB_STATES.SPEAKING;
    case SESSION_STATES.ERROR:
      return NEURAL_ORB_STATES.ERROR;
    default:
      return NEURAL_ORB_STATES.IDLE;
  }
}

export function stateFromTransport(transportState, currentState) {
  const state = String(transportState ?? "").toLowerCase();
  if (state === "connecting" || state === "initializing") return SESSION_STATES.CONNECTING;
  if (state === "connected" || state === "ready") {
    return SESSION_STATES.CONNECTED;
  }
  if (state === "error") return SESSION_STATES.ERROR;
  if (state === "disconnecting" || state === "disconnected") return SESSION_STATES.CLOSED;
  return currentState;
}

export function stateFromRtviMessage(messageType, currentState) {
  switch (messageType) {
    case "bot-ready":
      return SESSION_STATES.CONNECTED;
    case "user-started-speaking":
    case "vad-user-started-speaking":
      return SESSION_STATES.LISTENING;
    case "user-stopped-speaking":
    case "bot-llm-started":
    case "bot-llm-stopped":
      return SESSION_STATES.THINKING;
    case "bot-started-speaking":
    case "bot-tts-started":
      return SESSION_STATES.SPEAKING;
    case "bot-stopped-speaking":
    case "bot-tts-stopped":
      return SESSION_STATES.CONNECTED;
    default:
      return currentState;
  }
}
