import { PipecatClient } from "@pipecat-ai/client-js";
import { SmallWebRTCTransport } from "@pipecat-ai/small-webrtc-transport";
import { stateFromRtviMessage, stateFromTransport } from "./session-state.js";

// Latency instrumentation using monotonic clocks per process.
// Timestamps are never compared across processes — only within this frontend.
function monotonic() {
  return performance.now();
}

function correlationId() {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 9)}`;
}

class LatencyTracker {
  #sessionId;
  #turnId;
  #marks;
  #turnStart;

  constructor() {
    this.#sessionId = correlationId();
    this.#turnId = null;
    this.#marks = new Map(); // eventId -> { name, timestamp }
    this.#turnStart = null;
  }

  startTurn() {
    this.#turnId = correlationId();
    this.#turnStart = monotonic();
    this.#marks.clear();
    this.mark("session-start", this.#sessionId);
  }

  mark(name, detail = null) {
    const ts = monotonic();
    const eventId = correlationId();
    this.#marks.set(name, { timestamp: ts, eventId, detail });
    this.#emit("latency-metric", {
      sessionId: this.#sessionId,
      turnId: this.#turnId,
      event: name,
      timestamp: ts,
      monotonic: true,
      detail,
    });
    return { timestamp: ts, eventId };
  }

  delta(fromName, toName, detail = null) {
    const from = this.#marks.get(fromName);
    const to = this.#marks.get(toName);
    if (!from || !to) return null;
    return {
      event: `${fromName}-to-${toName}`,
      durationMs: to.timestamp - from.timestamp,
      fromEventId: from.eventId,
      toEventId: to.eventId,
      detail,
    };
  }

  #emit(name, detail) {
    if (typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent(name, { detail }));
    }
  }
}

const latency = new LatencyTracker();

export class AinexVoiceSession extends EventTarget {
  #client = null;
  #state = "idle";
  #transport = null;
  #botAudioElement = null;

  get state() {
    return this.#state;
  }

  get client() {
    return this.#client;
  }

  get transport() {
    return this.#transport;
  }

  #getBotAudioElement() {
    if (!this.#botAudioElement) {
      this.#botAudioElement = document.getElementById("bot-audio");
    }
    return this.#botAudioElement;
  }

  #connectBotAudioTrack(track) {
    const audioEl = this.#getBotAudioElement();
    if (audioEl && track) {
      const toggle = document.getElementById("bot-audio-toggle");
      audioEl.muted = toggle ? !toggle.checked : false;
      audioEl.srcObject = new MediaStream([track]);
      const playPromise = audioEl.play();
      if (playPromise) {
        playPromise.then(() => {
          latency.mark("playback-start", { trackId: track?.id });
          const playbackDelta = latency.delta("first-audio-frame", "playback-start");
          if (playbackDelta) this.#emit("latency-delta", playbackDelta);
        }).catch((err) => {
          console.warn("Bot audio play failed:", err);
        });
      }
    }
  }

  #disconnectBotAudioTrack(track) {
    const audioEl = this.#getBotAudioElement();
    if (audioEl && audioEl.srcObject) {
      const tracks = audioEl.srcObject.getTracks();
      if (tracks.includes(track)) {
        audioEl.srcObject = null;
      }
    }
  }

  async connect() {
    if (this.#client) await this.disconnect();
    this.#setState("connecting");

    const transport = new SmallWebRTCTransport({ waitForICEGathering: true });
    this.#transport = transport;

      // Patch transport to handle binary audio data from data channel
      // The SmallWebRTCTransport doesn't set binaryType on data channel,
      // so audio data arrives as Blob instead of ArrayBuffer.
      // Also handleMessage tries to JSON.parse binary data which fails.
      this.#patchTransportForBinaryAudio(transport);

    const client = new PipecatClient({
      transport,
          enableMic: false, // Start with mic disabled to avoid permission prompt during initialization
      enableCam: false,
      callbacks: {
        onConnected: () => {
          latency.startTurn();
          this.#setState("connected");
        },
        onDisconnected: () => {
          if (this.#state !== "error") this.#setState("closed");
          this.#disconnectBotAudioTrack(null); // Clear any remaining track
        },
        onTransportStateChanged: (state) => {
          const nextState = stateFromTransport(state, this.#state);
          if (this.#state === "error" && nextState === "closed") return;
          this.#setState(nextState);
        },
        onBotReady: () => this.#setState("connected"),
        onBotDisconnected: () => {
          if (this.#state !== "error") this.#setState("closed");
        },
        onError: (error) => this.#emitError(error),
        onDeviceError: (error) => this.#emitError(error),
        onBotStartedSpeaking: () => {
          this.#applyRtviState("bot-started-speaking");
          latency.mark("bot-started-speaking");
        },
        onBotStoppedSpeaking: () => this.#applyRtviState("bot-stopped-speaking"),
        onUserStartedSpeaking: () => {
          this.#applyRtviState("user-started-speaking");
          latency.mark("user-started-speaking");
        },
        onUserStoppedSpeaking: () => {
          this.#applyRtviState("user-stopped-speaking");
          latency.mark("user-stopped-speaking");
        },
        onUserTranscript: (data) => {
          this.#emit("transcript", data);
          if (data?.final) {
            latency.mark("final-transcript", data);
            const llmDelta = latency.delta("user-stopped-speaking", "final-transcript");
            if (llmDelta) this.#emit("latency-delta", llmDelta);
          } else {
            latency.mark("first-partial-transcript", data);
            const partialDelta = latency.delta("user-started-speaking", "first-partial-transcript");
            if (partialDelta) this.#emit("latency-delta", partialDelta);
          }
        },
        onBotTtsText: (data) => {
          this.#emit("assistant-speech-text", data);
          latency.mark("llm-first-token", data);
          const tokenDelta = latency.delta("final-transcript", "llm-first-token");
          if (tokenDelta) this.#emit("latency-delta", tokenDelta);
        },
        onBotLlmStarted: () => this.#applyRtviState("bot-llm-started"),
        // New callbacks for Playground parity
        onAvailableMicsUpdated: (mics) => this.#emit("mics-updated", { mics }),
        onAvailableSpeakersUpdated: (speakers) => this.#emit("speakers-updated", { speakers }),
        onMicUpdated: (mic) => this.#emit("mic-updated", { mic }),
        onSpeakerUpdated: (speaker) => this.#emit("speaker-updated", { speaker }),
        onMetrics: (data) => this.#emit("metrics", { data }),
        onServerMessage: (data) => this.#emit("server-message", { data }),
        onBotOutput: (data) => this.#emit("bot-output", { data }),
        onUserInput: (data) => this.#emit("user-input", { data }),
        onBotInterrupted: () => this.#emit("bot-interrupted"),
        onLocalAudioLevel: (level) => this.#emit("local-audio-level", { level }),
        onRemoteAudioLevel: (level, participant) => this.#emit("remote-audio-level", { level, participant }),
        onTrackStarted: (track, participant) => {
          this.#emit("track-started", { track, participant });
          latency.mark("first-audio-frame", { trackId: track?.id });
          const audioDelta = latency.delta("llm-first-token", "first-audio-frame");
          if (audioDelta) this.#emit("latency-delta", audioDelta);
          // Connect bot's remote audio track to audio element
          if (participant && !participant.local && track.kind === "audio") {
            this.#connectBotAudioTrack(track);
          }
        },
        onTrackStopped: (track, participant) => {
          this.#emit("track-stopped", { track, participant });
          // Disconnect bot's remote audio track
          if (participant && !participant.local && track.kind === "audio") {
            this.#disconnectBotAudioTrack(track);
          }
        },
        onBotLlmStopped: () => this.#applyRtviState("bot-llm-stopped"),
        onBotTtsStarted: () => this.#applyRtviState("bot-tts-started"),
        onBotTtsStopped: () => this.#applyRtviState("bot-tts-stopped"),
      },
    });
    this.#client = client;

    try {
      await client.startBotAndConnect({
        endpoint: `${window.location.origin}/start`,
        requestData: { transport: "webrtc" },
      });
    } catch (error) {
      this.#emitError(error);
      throw error;
    }
  }

  async disconnect() {
    const client = this.#client;
    this.#client = null;
    this.#transport = null;
    if (client) {
      try {
        await client.disconnect();
      } finally {
        this.#setState("closed");
      }
    } else {
      this.#setState("closed");
    }
  }

  // Expose transport methods for UI controls
  async getMics() {
    return this.#transport?.getAllMics() ?? [];
  }

  async getSpeakers() {
    return this.#transport?.getAllSpeakers() ?? [];
  }

  async setMic(micId) {
    return this.#transport?.updateMic(micId);
  }

  async setSpeaker(speakerId) {
    return this.#transport?.updateSpeaker(speakerId);
  }

  getSelectedMic() {
    return this.#transport?.selectedMic;
  }

  getSelectedSpeaker() {
    return this.#transport?.selectedSpeaker;
  }

  enableMic(enable) {
    this.#transport?.enableMic(enable);
  }

    // Connect any existing remote audio tracks (for tracks created before callback registration)
    connectExistingRemoteAudioTracks() {
      const pc = this.#transport?.pc;
      if (!pc) return;
    
      const receivers = pc.getReceivers();
      for (const receiver of receivers) {
        const track = receiver.track;
        if (track && track.kind === "audio" && track.readyState === "live") {
          console.log("[AINEX] Found existing remote audio track, connecting:", track.id);
          this.#connectBotAudioTrack(track);
        }
      }
    }

  #applyRtviState(messageType) {
    const state = stateFromRtviMessage(messageType, this.#state);
    if (state !== this.#state) this.#setState(state);
  }

  #setState(state) {
    this.#state = state;
    this.#emit("state", { state });
  }

  #emitError(error) {
    const message =
      error instanceof Error
        ? error.message
        : String(error?.message ?? error?.data?.message ?? "Falha na conexão.");
    this.#setState("error");
    this.#emit("error", { message });
  }

  #emit(name, detail) {
    this.dispatchEvent(new CustomEvent(name, { detail }));
  }

    #patchTransportForBinaryAudio(transport) {
      // Wait for the peer connection to be created, then patch the data channel
      const originalStartNewPeerConnection = transport.startNewPeerConnection.bind(transport);
      transport.startNewPeerConnection = async (...args) => {
        await originalStartNewPeerConnection(...args);
      
        // Patch the data channel after it's created
        if (transport.dc) {
          console.log("[AINEX] Data channel created, readyState:", transport.dc.readyState);
          // Set binaryType to arraybuffer so we receive ArrayBuffer instead of Blob
          transport.dc.binaryType = "arraybuffer";
        
          // Store original message handler
          const originalMessageHandler = transport.dc.onmessage;
        
          // Replace with our handler that handles both text and binary
          transport.dc.onmessage = (evt) => {
            const data = evt.data;
          
            // Handle binary audio data (ArrayBuffer)
            if (data instanceof ArrayBuffer) {
              console.log("[AINEX] Received binary audio data, size:", data.byteLength);
              // Forward to media manager for playback
              if (transport.mediaManager && typeof transport.mediaManager.bufferBotAudio === "function") {
                transport.mediaManager.bufferBotAudio(data);
                        } else {
                          console.warn("[AINEX] mediaManager or bufferBotAudio not available");
              }
              return;
            }
          
            // Handle Blob (fallback - convert to ArrayBuffer)
            if (data instanceof Blob) {
              console.log("[AINEX] Received Blob audio data, size:", data.size);
              data.arrayBuffer().then((arrayBuffer) => {
                if (transport.mediaManager && typeof transport.mediaManager.bufferBotAudio === "function") {
                  transport.mediaManager.bufferBotAudio(arrayBuffer);
                          } else {
                            console.warn("[AINEX] mediaManager or bufferBotAudio not available");
                }
              }).catch((err) => {
                console.warn("[AINEX] Failed to convert Blob to ArrayBuffer:", err);
              });
              return;
            }
          
            // Handle text messages (JSON signaling)
            if (typeof data === "string") {
                        console.log("[AINEX] Received text message:", data.substring(0, 200));
              if (originalMessageHandler) {
                originalMessageHandler(evt);
              } else {
                // Fallback to transport's handleMessage
                transport.handleMessage(data);
              }
              return;
            }
          
            // Unknown data type
            console.warn("[AINEX] Unknown data channel message type:", typeof data, data);
          };
        
          // Also listen for open event to confirm binaryType is set
          transport.dc.addEventListener("open", () => {
            console.log("[AINEX] Data channel opened, binaryType:", transport.dc.binaryType);
          });
        } else {
          console.warn("[AINEX] No data channel after startNewPeerConnection");
        }
      };
    }
}
