import { invoke } from '@tauri-apps/api/core';

/**
 * Cliente WebRTC/RTVI para conexão com o backend Pipecat da AINEX.
 */

type OrbState = 'idle' | 'listening' | 'processing' | 'speaking' | 'error';

export type LatencyMetrics = {
  asrMs?: number;
  llmMs?: number;
  ttsMs?: number;
  e2eMs?: number;
};

export type AudioLevels = {
  input: number;
  output: number;
};

type WebRTCEvents = {
  onStateChange?: (state: OrbState) => void;
  onAudioLevel?: (levels: AudioLevels) => void;
  onTranscript?: (text: string, final: boolean, role: 'user' | 'assistant') => void;
  onLatency?: (metrics: LatencyMetrics) => void;
  onEvent?: (eventLabel: string) => void;
  onError?: (message: string) => void;
  onConnected?: () => void;
  onDisconnected?: () => void;
};

export class AinexWebRTC {
  private pc: RTCPeerConnection | null = null;
  private dataChannel: RTCDataChannel | null = null;
  private localStream: MediaStream | null = null;
  private remoteStream: MediaStream | null = null;
  private audioElement: HTMLAudioElement | null = null;
  private inputAnalyser: AnalyserNode | null = null;
  private outputAnalyser: AnalyserNode | null = null;
  private audioContext: AudioContext | null = null;
  private pcId: string | null = null;

  private events: WebRTCEvents = {};
  private connected = false;
  private microphoneMuted = false;
  private currentState: OrbState = 'idle';
  private inputAudioLevel = 0;
  private outputAudioLevel = 0;
  private lastLevelNotify = 0;
  private animationFrame: number | null = null;

  private readonly ICE_SERVERS: RTCIceServer[] = [
    { urls: 'stun:stun.l.google.com:19302' },
  ];

  constructor(events: WebRTCEvents = {}) {
    this.events = events;
    this.audioElement = new Audio();
    this.audioElement.autoplay = true;
  }

  onStateChange(cb: (state: OrbState) => void): void {
    this.events.onStateChange = cb;
  }

  onAudioLevel(cb: (levels: AudioLevels) => void): void {
    this.events.onAudioLevel = cb;
  }

  onTranscript(cb: (text: string, final: boolean, role: 'user' | 'assistant') => void): void {
    this.events.onTranscript = cb;
  }

  onLatency(cb: (metrics: LatencyMetrics) => void): void {
    this.events.onLatency = cb;
  }

  onEvent(cb: (eventLabel: string) => void): void {
    this.events.onEvent = cb;
  }

  onError(cb: (message: string) => void): void {
    this.events.onError = cb;
  }

  onConnected(cb: () => void): void {
    this.events.onConnected = cb;
  }

  onDisconnected(cb: () => void): void {
    this.events.onDisconnected = cb;
  }

  private async initAudio(): Promise<void> {
    if (this.audioContext) return;
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    this.audioContext = new AudioCtx();
    this.inputAnalyser = this.audioContext.createAnalyser();
    this.outputAnalyser = this.audioContext.createAnalyser();
    for (const analyser of [this.inputAnalyser, this.outputAnalyser]) {
      analyser.fftSize = 512;
      analyser.smoothingTimeConstant = 0.72;
    }
  }

  getLevel(): number {
    return Math.max(this.inputAudioLevel, this.outputAudioLevel);
  }

  isConnected(): boolean {
    return this.connected;
  }

  isMicrophoneMuted(): boolean {
    return this.microphoneMuted;
  }

  setMicrophoneMuted(muted: boolean): void {
    const track = this.localStream?.getAudioTracks()[0];
    if (!track) throw new Error('O microfone ainda não está disponível.');
    track.enabled = !muted;
    this.microphoneMuted = muted;
    if (muted) {
      this.inputAudioLevel = 0;
      this.events.onAudioLevel?.({ input: 0, output: this.outputAudioLevel });
    }
  }

  getState(): OrbState {
    return this.currentState;
  }

  private setState(state: OrbState): void {
    if (this.currentState === state) return;
    this.currentState = state;
    this.events.onStateChange?.(state);
  }

  private startLevelMonitoring(): void {
    if (!this.inputAnalyser || !this.outputAnalyser || !this.audioContext) return;
    const inputData = new Uint8Array(this.inputAnalyser.fftSize);
    const outputData = new Uint8Array(this.outputAnalyser.fftSize);
    const rms = (analyser: AnalyserNode, data: Uint8Array) => {
      analyser.getByteTimeDomainData(data);
      let sum = 0;
      for (const sample of data) {
        const normalized = (sample - 128) / 128;
        sum += normalized * normalized;
      }
      return Math.sqrt(sum / data.length);
    };
    const smooth = (current: number, target: number, delta: number) => {
      const speed = target > current ? 12 : 5;
      return current + (target - current) * (1 - Math.exp(-speed * delta));
    };
    const tick = () => {
      if (!this.inputAnalyser || !this.outputAnalyser) return;
      const now = performance.now();
      const delta = Math.min((now - (this.lastLevelNotify || now)) / 1000, 0.1);
      const inputTarget = this.microphoneMuted
        ? 0
        : Math.min(Math.max((rms(this.inputAnalyser, inputData) - 0.012) * 7, 0), 1);
      const outputTarget = Math.min(Math.max((rms(this.outputAnalyser, outputData) - 0.008) * 8, 0), 1);
      this.inputAudioLevel = smooth(this.inputAudioLevel, inputTarget, delta);
      this.outputAudioLevel = smooth(this.outputAudioLevel, outputTarget, delta);
      if (now - this.lastLevelNotify >= 50) {
        this.lastLevelNotify = now;
        this.events.onAudioLevel?.({ input: this.inputAudioLevel, output: this.outputAudioLevel });
      }
      this.animationFrame = requestAnimationFrame(tick);
    };
    tick();
  }

  private stopLevelMonitoring(): void {
    if (this.animationFrame !== null) {
      cancelAnimationFrame(this.animationFrame);
      this.animationFrame = null;
    }
    this.inputAudioLevel = 0;
    this.outputAudioLevel = 0;
    this.lastLevelNotify = 0;
    this.events.onAudioLevel?.({ input: 0, output: 0 });
  }

  private handleRtviMessage(raw: string): void {
    try {
      const msg = JSON.parse(raw) as { type?: string; data?: Record<string, unknown>; label?: string };
      const msgType = msg.type ?? '';
      const data = msg.data ?? (msg as unknown as Record<string, unknown>);

      if (msgType) {
        this.events.onEvent?.(msgType);
      }

      if (msgType === 'user-started-speaking') {
        this.setState('listening');
      } else if (msgType === 'user-stopped-speaking' || msgType === 'bot-llm-started') {
        this.setState('processing');
      } else if (msgType === 'bot-llm-stopped') {
        this.setState('listening');
      } else if (msgType === 'bot-started-speaking' || msgType === 'bot-tts-started') {
        this.setState('speaking');
      } else if (msgType === 'bot-stopped-speaking' || msgType === 'bot-tts-stopped') {
        this.setState('listening');
      } else if (msgType === 'user-transcription') {
        const text = String(data.text ?? '');
        if (text) this.events.onTranscript?.(text, Boolean(data.final ?? true), 'user');
      } else if (msgType === 'bot-transcription' || msgType === 'bot-tts-text') {
        const text = String(data.text ?? '');
        if (text) this.events.onTranscript?.(text, true, 'assistant');
      } else if (msgType === 'server-message' || msgType === 'latency-metric') {
        const nested = data.message ?? data.payload ?? data.data;
        const decodedNested = typeof nested === 'string'
          ? (() => { try { return JSON.parse(nested) as unknown; } catch { return null; } })()
          : nested;
        const payload = (decodedNested && typeof decodedNested === 'object' ? decodedNested : data) as {
          name?: string;
          value_ms?: number;
          metrics?: Record<string, number>;
        };
        if (payload.metrics) {
          const metrics: LatencyMetrics = {};
          for (const [name, value] of Object.entries(payload.metrics)) {
            this.assignLatencyMetric(metrics, name, value);
          }
          this.events.onLatency?.(metrics);
        } else if (payload.name && typeof payload.value_ms === 'number') {
          const metrics: LatencyMetrics = {};
          this.assignLatencyMetric(metrics, payload.name, payload.value_ms);
          this.events.onLatency?.(metrics);
        }
      }
    } catch {
      // Ignora mensagens não JSON no canal de dados
    }
  }

  private assignLatencyMetric(metrics: LatencyMetrics, name: string, value: number): void {
    if (!Number.isFinite(value) || value < 0) return;
    if (name === 'asr-latency-ms' || name === 'asrMs') metrics.asrMs = value;
    else if (name === 'llm-latency-ms' || name === 'llmMs') metrics.llmMs = value;
    else if (name === 'tts-latency-ms' || name === 'ttsMs') metrics.ttsMs = value;
    else if (name === 'e2e-backend-latency-ms' || name === 'llm-to-audio-ms' || name === 'e2eMs') metrics.e2eMs = value;
  }

  private attachDataChannel(dc: RTCDataChannel): void {
    this.dataChannel = dc;
    dc.onmessage = (ev) => {
      if (typeof ev.data === 'string') {
        this.handleRtviMessage(ev.data);
      }
    };
  }

  async connect(options?: { inputDeviceId?: string; outputDeviceId?: string }): Promise<void> {
    if (this.connected) return;

    try {
      await this.initAudio();
      if (this.audioContext?.state === 'suspended') {
        await this.audioContext.resume();
      }

      const audioConstraints: MediaTrackConstraints = {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
        channelCount: 1,
        sampleRate: 16000,
      };
      if (options?.inputDeviceId) {
        audioConstraints.deviceId = { exact: options.inputDeviceId };
      }

      this.localStream = await navigator.mediaDevices.getUserMedia({
        audio: audioConstraints,
      });
      this.microphoneMuted = false;

      if (this.audioContext && this.inputAnalyser) {
        const source = this.audioContext.createMediaStreamSource(this.localStream);
        source.connect(this.inputAnalyser);
      }

      if (options?.outputDeviceId && this.audioElement) {
        const elWithSink = this.audioElement as HTMLAudioElement & {
          setSinkId?: (id: string) => Promise<void>;
        };
        if (typeof elWithSink.setSinkId === 'function') {
          await elWithSink.setSinkId(options.outputDeviceId).catch(() => {});
        }
      }

      this.startLevelMonitoring();

      this.pc = new RTCPeerConnection({ iceServers: this.ICE_SERVERS });

      const dc = this.pc.createDataChannel('rtvi', { ordered: true });
      this.attachDataChannel(dc);
      this.pc.ondatachannel = (ev) => this.attachDataChannel(ev.channel);

      for (const track of this.localStream.getAudioTracks()) {
        this.pc.addTrack(track, this.localStream);
      }

      this.pc.ontrack = (event) => {
        if (event.track.kind === 'audio') {
          if (!this.remoteStream) {
            this.remoteStream = new MediaStream();
          }
          this.remoteStream.addTrack(event.track);
          if (this.audioElement) {
            this.audioElement.srcObject = this.remoteStream;
            void this.audioElement.play().catch(() => {
              // Autoplay pode ser bloqueado pelo navegador até interação do usuário
            });
          }
          if (this.audioContext && this.outputAnalyser) {
            try {
              const remoteSrc = this.audioContext.createMediaStreamSource(this.remoteStream);
              remoteSrc.connect(this.outputAnalyser);
            } catch {
              // WebView2 pode restringir MediaStreamSource em tracks remotos
            }
          }
        }
      };

      this.pc.onconnectionstatechange = () => {
        const st = this.pc?.connectionState;
        if (st === 'connected') {
          this.connected = true;
          this.setState('listening');
          this.events.onEvent?.('webrtc-connected');
          this.events.onConnected?.();
        } else if (st === 'disconnected' || st === 'failed' || st === 'closed') {
          this.connected = false;
          this.setState('idle');
          this.events.onEvent?.(`webrtc-${st}`);
          if (st === 'failed') {
            this.events.onError?.('A sessão de voz foi interrompida antes da resposta em áudio.');
          }
          this.events.onDisconnected?.();
        }
      };

      const offer = await this.pc.createOffer({ offerToReceiveAudio: true });
      await this.pc.setLocalDescription(offer);

      const signalData = await invoke<{ status: number; body: string }>('backend_request', {
        request: {
          method: 'POST',
          path: '/rtvi/signal',
          body: JSON.stringify({
            sdp: offer.sdp,
            type: offer.type,
            pc_id: this.pcId,
          }),
        },
      });

      if (signalData.status < 200 || signalData.status >= 300) {
        throw new Error(`Falha na sinalização (${signalData.status}): ${signalData.body}`);
      }

      const signal = JSON.parse(signalData.body) as {
        sdp: string;
        type: RTCSdpType;
        pc_id?: string;
        candidates?: RTCIceCandidateInit[];
      };

      if (signal.pc_id) {
        this.pcId = signal.pc_id;
      }

      await this.pc.setRemoteDescription({
        sdp: signal.sdp,
        type: signal.type,
      });

      if (signal.candidates) {
        for (const candidate of signal.candidates) {
          await this.pc.addIceCandidate(candidate);
        }
      }
    } catch (err) {
      this.setState('error');
      const msg = err instanceof Error ? err.message : 'Erro desconhecido no WebRTC';
      this.events.onError?.(msg);
      throw err;
    }
  }

  async disconnect(): Promise<void> {
    this.stopLevelMonitoring();

    if (this.dataChannel) {
      this.dataChannel.close();
      this.dataChannel = null;
    }

    if (this.pc) {
      this.pc.close();
      this.pc = null;
    }

    if (this.localStream) {
      for (const track of this.localStream.getTracks()) {
        track.stop();
      }
      this.localStream = null;
    }

    if (this.audioContext) {
      await this.audioContext.close().catch(() => {});
      this.audioContext = null;
      this.inputAnalyser = null;
      this.outputAnalyser = null;
    }

    if (this.audioElement) {
      this.audioElement.srcObject = null;
    }

    this.remoteStream = null;
    this.pcId = null;
    this.connected = false;
    this.microphoneMuted = false;
    this.setState('idle');
    this.events.onDisconnected?.();
  }
}

export type { OrbState, WebRTCEvents };
