import { invoke } from '@tauri-apps/api/core';

export type LatencyMetrics = {
  asrMs?: number;
  llmMs?: number;
  ttsMs?: number;
  e2eMs?: number;
};

type SpeechEvent = {
  onResult?: (transcript: string, isFinal: boolean) => void;
  onError?: (message: string) => void;
  onStart?: () => void;
  onEnd?: () => void;
};

export type SpeechProvider = 'web-speech' | 'google-live' | 'none';

interface SpeechService {
  isAvailable: () => boolean;
  provider: () => SpeechProvider;
  start: (lang?: string) => Promise<void>;
  stop: () => void;
  on: (events: SpeechEvent) => void;
}

class WebSpeechService implements SpeechService {
  private recognition: SpeechRecognition | null = null;
  private events: SpeechEvent = {};
  private _provider: SpeechProvider = 'web-speech';
  private _isAvailable = false;

  constructor() {
    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRecognition) {
      this.recognition = new SpeechRecognition();
      this._isAvailable = true;
      this._wireEvents();
    }
  }

  private _wireEvents(): void {
    const rec = this.recognition;
    if (!rec) return;
    rec.continuous = true;
    rec.interimResults = true;

    rec.onstart = () => {
      this.events.onStart?.();
    };

    rec.onend = () => {
      this.events.onEnd?.();
    };

    rec.onresult = (event: SpeechRecognitionEvent) => {
      let finalTranscript = '';
      let interimTranscript = '';
      for (let i = event.resultIndex; i < event.results.length; ++i) {
        const transcript = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalTranscript += transcript;
        } else {
          interimTranscript += transcript;
        }
      }
      if (finalTranscript) {
        this.events.onResult?.(finalTranscript, true);
      } else if (interimTranscript) {
        this.events.onResult?.(interimTranscript, false);
      }
    };

    rec.onerror = (event: SpeechRecognitionErrorEvent) => {
      this.events.onError?.(event.error || 'Erro de reconhecimento de fala');
    };
  }

  isAvailable(): boolean {
    return this._isAvailable;
  }

  provider(): SpeechProvider {
    return this._provider;
  }

  async start(lang = 'pt-BR'): Promise<void> {
    if (!this.recognition) throw new Error('Web Speech API não disponível');
    this.recognition.lang = lang;
    this.recognition.start();
  }

  stop(): void {
    if (this.recognition) {
      try { this.recognition.stop(); } catch { /* ignore */ }
    }
  }

  on(events: SpeechEvent): void {
    this.events = { ...this.events, ...events };
  }
}

class GoogleLiveService implements SpeechService {
  private events: SpeechEvent = {};
  private _isAvailable = false;

  constructor() {
    // Google Live API requer SDK/WebSocket e API key do Google.
    // Implementação prévia: só sinaliza indisponibilidade até ser configurada.
    this._isAvailable = false;
  }

  isAvailable(): boolean {
    return this._isAvailable;
  }

  provider(): SpeechProvider {
    return 'google-live';
  }

  async start(): Promise<void> {
    throw new Error('Google Live API não configurada (requer API key e SDK).');
  }

  stop(): void {
    // nada a parar
  }

  on(events: SpeechEvent): void {
    this.events = { ...this.events, ...events };
  }
}

/**
 * Serviço de fala único para o app.
 * Tenta Web Speech API primeiro; fallback para Google Live API apenas se Web Speech não estiver disponível.
 */
const webSpeech = new WebSpeechService();
const googleLive = new GoogleLiveService();

export const speechService: SpeechService = webSpeech.isAvailable()
  ? webSpeech
  : googleLive;

export { WebSpeechService, GoogleLiveService };

async function sendTextToBackend(text: string, tts: boolean, voice?: string): Promise<{
  text: string;
  audio_base64?: string | null;
  llm_ms?: number;
  tts_ms?: number | null;
  total_ms?: number;
}> {
  const res = await invoke<{ status: number; body: string }>('backend_request', {
    request: {
      method: 'POST',
      path: '/chat/text',
      body: JSON.stringify({ text, tts, voice }),
    },
  });
  if (res.status < 200 || res.status >= 300) {
    throw new Error(`API ${res.status}${res.body ? ': ' + res.body : ''}`);
  }
  return JSON.parse(res.body);
}

export { sendTextToBackend };
