/**
 * Cliente WebRTC/RTVI para conexão com o backend Pipecat da AINEX.
 *
 * Estabelece uma conexão WebRTC com o backend FastAPI (porta 7860),
 * captura áudio do microfone, envia para o backend e reproduz
 * áudio de resposta. Expõe eventos de estado para o Neural Orb.
 */

type OrbState = 'idle' | 'listening' | 'processing' | 'speaking' | 'error';

type WebRTCEvents = {
  onStateChange?: (state: OrbState) => void;
  onAudioLevel?: (level: number) => void;
  onTranscript?: (text: string, final: boolean) => void;
  onError?: (message: string) => void;
  onConnected?: () => void;
  onDisconnected?: () => void;
};

export class AinexWebRTC {
  private pc: RTCPeerConnection | null = null;
  private localStream: MediaStream | null = null;
  private remoteStream: MediaStream | null = null;
  private audioElement: HTMLAudioElement | null = null;
  private analyser: AnalyserNode | null = null;
  private audioContext: AudioContext | null = null;
  private microphoneStream: MediaStream | null = null;

  private events: WebRTCEvents = {};
  private connected = false;
  private currentState: OrbState = 'idle';
  private audioLevel = 0;
  private animationFrame: number | null = null;

  private readonly ICE_SERVERS: RTCIceServer[] = [
    { urls: 'stun:stun.l.google.com:19302' },
  ];

  constructor(events: WebRTCEvents = {}) {
    this.events = events;
    this.audioElement = new Audio();
    this.audioElement.autoplay = true;
  }

  /** Registra callback de mudança de estado da sessão. */
  onStateChange(cb: (state: OrbState) => void): void {
    this.events.onStateChange = cb;
  }

  /** Registra callback de nível de áudio (0.0 a 1.0). */
  onAudioLevel(cb: (level: number) => void): void {
    this.events.onAudioLevel = cb;
  }

  /** Registra callback de transcrição de áudio. */
  onTranscript(cb: (text: string, final?: boolean) => void): void {
    this.events.onTranscript = cb;
  }

  /** Registra callback de erro. */
  onError(cb: (message: string) => void): void {
    this.events.onError = cb;
  }

  /** Registra callback de conexão estabelecida. */
  onConnected(cb: () => void): void {
    this.events.onConnected = cb;
  }

  /** Registra callback de desconexão. */
  onDisconnected(cb: () => void): void {
    this.events.onDisconnected = cb;
  }

  /**
   * Inicializa o contexto de áudio e o analisador para medir nível de áudio.
   */
  private async initAudio(): Promise<void> {
    if (this.audioContext) return;
    this.audioContext = new (window.AudioContext || (window as any).webkitAudioContext)();
    this.analyser = this.audioContext.createAnalyser();
    this.analyser.fftSize = 256;
  }

  /**
   * Retorna o nível atual de áudio (0.0 a 1.0).
   */
  getLevel(): number {
    return this.audioLevel;
  }

  /**
   * Retorna se a conexão está ativa.
   */
  isConnected(): boolean {
    return this.connected;
  }

  /**
   * Retorna o estado atual da sessão.
   */
  getState(): OrbState {
    return this.currentState;
  }

  private setState(state: OrbState): void {
    if (this.currentState === state) return;
    this.currentState = state;
    this.events.onStateChange?.(state);
  }

  private startLevelMonitoring(): void {
    if (!this.analyser || !this.audioContext) return;
    const dataArray = new Uint8Array(this.analyser.frequencyBinCount);
    const tick = () => {
      if (!this.analyser) return;
      this.analyser.getByteFrequencyData(dataArray);
      let sum = 0;
      for (let i = 0; i < dataArray.length; i++) {
        sum += dataArray[i];
      }
      const avg = sum / dataArray.length;
      this.audioLevel = Math.min(avg / 128, 1.0);
      this.events.onAudioLevel?.(this.audioLevel);
      this.animationFrame = requestAnimationFrame(tick);
    };
    tick();
  }

  private stopLevelMonitoring(): void {
    if (this.animationFrame !== null) {
      cancelAnimationFrame(this.animationFrame);
      this.animationFrame = null;
    }
    this.audioLevel = 0;
    this.events.onAudioLevel?.(0);
  }

  /**
   * Conecta ao backend via WebRTC e inicia a captura de microfone.
   */
  async connect(): Promise<void> {
    if (this.connected) return;

    try {
      await this.initAudio();

      // Solicita acesso ao microfone
      this.microphoneStream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
          sampleRate: 16000,
        },
      });

      this.localStream = this.microphoneStream;

      // Conecta o microfone ao analisador para monitoramento de nível
      if (this.audioContext && this.analyser) {
        const source = this.audioContext.createMediaStreamSource(this.microphoneStream);
        source.connect(this.analyser);
      }

      this.startLevelMonitoring();

      // Cria a conexão WebRTC
      this.pc = new RTCPeerConnection({
        iceServers: this.ICE_SERVERS,
      });

      // Adiciona tracks de áudio locais
      if (this.localStream) {
        for (const track of this.localStream.getAudioTracks()) {
          this.pc.addTrack(track, this.localStream);
        }
      }

      // Trata tracks remotos (áudio de resposta do backend)
      this.pc.ontrack = (event) => {
        if (event.track.kind === 'audio') {
          if (!this.remoteStream) {
            this.remoteStream = new MediaStream();
          }
          this.remoteStream.addTrack(event.track);
          if (this.audioElement) {
            this.audioElement.srcObject = this.remoteStream;
          }
        }
      };

      // Trata candidatos ICE
      this.pc.onicecandidate = (event) => {
        if (!event.candidate) return;
        // Os candidatos são enviados via sinalização (SDP offer/answer)
        // Neste modelo, o backend gerencia a sinalização via RTVI
      };

      this.pc.onconnectionstatechange = () => {
        if (this.pc?.connectionState === 'connected') {
          this.connected = true;
          this.setState('listening');
          this.events.onConnected?.();
        } else if (this.pc?.connectionState === 'disconnected' || this.pc?.connectionState === 'failed') {
          this.connected = false;
          this.setState('idle');
          this.events.onDisconnected?.();
        }
      };

      // Cria offer e envia para o backend via sinalização HTTP
      const offer = await this.pc.createOffer({
        offerToReceiveAudio: true,
      });
      await this.pc.setLocalDescription(offer);

      // Envia o offer para o backend via endpoint de sinalização
      const signalRes = await fetch('http://127.0.0.1:7860/rtvi/signal', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          sdp: offer.sdp,
          type: offer.type,
        }),
      });

      if (!signalRes.ok) {
        throw new Error(`Falha na sinalização: ${signalRes.status}`);
      }

      const signalData = await signalRes.json();

      // Aplica o answer remoto
      await this.pc.setRemoteDescription({
        sdp: signalData.sdp,
        type: signalData.type as RTCSdpType,
      });

      // Adiciona candidatos ICE remotos se fornecidos
      if (signalData.candidates) {
        for (const candidate of signalData.candidates) {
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

  /**
   * Desconecta a sessão WebRTC e libera o microfone.
   */
  async disconnect(): Promise<void> {
    this.stopLevelMonitoring();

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

    this.microphoneStream = null;

    if (this.audioElement) {
      this.audioElement.srcObject = null;
    }

    this.remoteStream = null;
    this.connected = false;
    this.setState('idle');
    this.events.onDisconnected?.();
  }

  /**
   * Envia um texto para o backend (canal de texto paralelo à voz).
   */
  async sendText(text: string): Promise<{ text: string; audio_base64?: string; language: string }> {
    const res = await fetch('http://127.0.0.1:7860/chat/text', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text }),
    });
    if (!res.ok) {
      const body = await res.text().catch(() => '');
      throw new Error(`API ${res.status} ${res.statusText}${body ? ': ' + body : ''}`);
    }
    return res.json();
  }
}

export const ainexWebRTC = new AinexWebRTC();
export type { OrbState, WebRTCEvents };
