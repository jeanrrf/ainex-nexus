import { useEffect, useState, useCallback, useRef } from 'react';
import { invoke } from '@tauri-apps/api/core';
import {
  Menu,
  Mic,
  MicOff,
  Send,
  Search,
  Trash2,
  CheckCircle,
  Archive,
  RefreshCw,
  X,
  Activity,
  Database,
  Volume2,
  PhoneOff,
} from 'lucide-react';
import NeuralOrb, { ORB_VISUALS, type OrbVisual } from './components/NeuralOrb';
import DrawerMenu, { type NavTab } from './components/DrawerMenu';
import {
  memoryApi,
  chatApi,
  healthApi,
  type MemoryRecord,
  type MemoryStats,
  type HealthStatus,
} from './lib/api';
import { AinexWebRTC, type AudioLevels, type LatencyMetrics, type OrbState } from './lib/webrtc';

type ChatMessage = {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  timestamp: string;
};

type TtsAudioMonitor = {
  context: AudioContext;
  source: MediaElementAudioSourceNode;
  analyser: AnalyserNode;
  frame: number | null;
};

function stopTtsAudioMonitor(monitor: TtsAudioMonitor | null) {
  if (!monitor) return;
  if (monitor.frame !== null) cancelAnimationFrame(monitor.frame);
  monitor.source.disconnect();
  monitor.analyser.disconnect();
  void monitor.context.close().catch(() => {});
}

const STORAGE_INPUT_KEY = 'ainex_audio_input';
const STORAGE_OUTPUT_KEY = 'ainex_audio_output';
const STORAGE_ORB_VISUAL_KEY = 'ainex_orb_visual';
const STORAGE_CHAT_MESSAGES_KEY = 'ainex_chat_messages';
const STORAGE_LATENCY_KEY = 'ainex_voice_latency';

function loadStoredValue<T>(key: string, fallback: T): T {
  try {
    const value = localStorage.getItem(key);
    return value ? (JSON.parse(value) as T) : fallback;
  } catch {
    return fallback;
  }
}

const stateLabels: Record<OrbState, string> = {
  idle: 'Pronta para ouvir',
  listening: 'Ouvindo...',
  processing: 'Processando...',
  speaking: 'Falando...',
  error: 'Erro na sessão',
};

export default function App() {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [activeTab, setActiveTab] = useState<NavTab>('home');
  const [panelOpen, setPanelOpen] = useState(false);

  const [health, setHealth] = useState<Partial<HealthStatus> | null>(null);
  const [backendStarted, setBackendStarted] = useState(false);
  const [backendStarting, setBackendStarting] = useState(false);
  const [orbState, setOrbState] = useState<OrbState>('idle');
  const [orbVisual, setOrbVisual] = useState<OrbVisual>(() => {
    const saved = localStorage.getItem(STORAGE_ORB_VISUAL_KEY);
    return ORB_VISUALS.some((item) => item.id === saved) ? (saved as OrbVisual) : 'flow';
  });
  const [audioLevels, setAudioLevels] = useState<AudioLevels>({ input: 0, output: 0 });
  const [voiceSessionActive, setVoiceSessionActive] = useState(false);
  const [microphoneMuted, setMicrophoneMuted] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  // Chat & Voice state
  const [messages, setMessages] = useState<ChatMessage[]>(() => loadStoredValue(STORAGE_CHAT_MESSAGES_KEY, []));
  const [textInput, setTextInput] = useState('');
  const [latency, setLatency] = useState<LatencyMetrics>(() => loadStoredValue(STORAGE_LATENCY_KEY, {}));
  const [latencyUpdatedAt, setLatencyUpdatedAt] = useState<number | null>(null);
  const [rtviEvents, setRtviEvents] = useState<string[]>([]);

  // Memory state
  const [memories, setMemories] = useState<MemoryRecord[]>([]);
  const [memStats, setMemStats] = useState<MemoryStats | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [filterCategory, setFilterCategory] = useState('');
  const [filterState, setFilterState] = useState('');
  const [backupName, setBackupName] = useState('data/backups/ainex_backup.db');
  const [memFeedback, setMemFeedback] = useState<string | null>(null);

  // Audio devices
  const [inputDevices, setInputDevices] = useState<MediaDeviceInfo[]>([]);
  const [outputDevices, setOutputDevices] = useState<MediaDeviceInfo[]>([]);
  const [selectedInput, setSelectedInput] = useState<string>(
    () => localStorage.getItem(STORAGE_INPUT_KEY) ?? '',
  );
  const [selectedOutput, setSelectedOutput] = useState<string>(
    () => localStorage.getItem(STORAGE_OUTPUT_KEY) ?? '',
  );

  const webrtcRef = useRef<AinexWebRTC | null>(null);
  const ttsAudioRef = useRef<HTMLAudioElement | null>(null);
  const ttsAudioMonitorRef = useRef<TtsAudioMonitor | null>(null);
  const backendStartingRef = useRef(false);

  const checkHealth = useCallback(async (): Promise<Partial<HealthStatus>> => {
    try {
      const h = await healthApi.check();
      setHealth(h);
      setBackendStarted(h.status === 'ok');
      return h;
    } catch {
      const unavailable = {
        status: 'offline',
        detail: 'Não foi possível consultar o estado do backend pelo Tauri.',
      };
      setHealth(unavailable);
      setBackendStarted(false);
      return unavailable;
    }
  }, []);

  const loadMemories = useCallback(async () => {
    try {
      const [list, stats] = await Promise.all([
        memoryApi.list({
          category: filterCategory || undefined,
          state: filterState || undefined,
          limit: 50,
        }),
        memoryApi.stats(),
      ]);
      setMemories(list);
      setMemStats(stats);
    } catch {
      // Backend pode ainda estar iniciando
    }
  }, [filterCategory, filterState]);

  const startBackend = useCallback(async () => {
    if (backendStartingRef.current) return;
    backendStartingRef.current = true;
    setBackendStarting(true);
    try {
      setError(null);
      await invoke('start_backend');
      const result = await checkHealth();
      if (result.status !== 'ok') {
        throw new Error(result.detail ?? 'O backend não confirmou inicialização.');
      }
      await loadMemories();
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Erro ao iniciar backend';
      setError(message);
      setHealth({ status: 'error', detail: message });
      setBackendStarted(false);
    } finally {
      backendStartingRef.current = false;
      setBackendStarting(false);
    }
  }, [checkHealth, loadMemories]);

  const stopBackend = useCallback(async () => {
    try {
      await invoke('stop_backend');
      setBackendStarted(false);
      setHealth({ status: 'offline', provider_configured: false });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao encerrar backend');
    }
  }, []);

  const refreshDevices = useCallback(async () => {
    if (!navigator.mediaDevices?.enumerateDevices) return;
    try {
      const devs = await navigator.mediaDevices.enumerateDevices();
      setInputDevices(devs.filter((d) => d.kind === 'audioinput'));
      setOutputDevices(devs.filter((d) => d.kind === 'audiooutput'));
    } catch {
      // Ignora caso WebView restrinja antes da permissão
    }
  }, []);

  useEffect(() => {
    startBackend();
    refreshDevices();
  }, [startBackend, refreshDevices]);

  useEffect(() => {
    const interval = setInterval(() => {
      checkHealth();
    }, 5000);
    return () => clearInterval(interval);
  }, [checkHealth]);

  useEffect(() => {
    if (orbState !== 'processing' || !voiceSessionActive) return;
    const timeout = window.setTimeout(() => {
      if (webrtcRef.current?.isConnected() && webrtcRef.current.getState() === 'processing') {
        setError('A resposta de voz demorou além do esperado. A sessão continua ativa; tente falar novamente ou encerre e reconecte.');
        setOrbState('listening');
      }
    }, 20000);
    return () => window.clearTimeout(timeout);
  }, [orbState, voiceSessionActive]);

  useEffect(() => {
    if (health?.status === 'ok') {
      loadMemories();
    }
  }, [health?.status, loadMemories]);

  useEffect(() => {
    localStorage.setItem(STORAGE_CHAT_MESSAGES_KEY, JSON.stringify(messages.slice(-250)));
  }, [messages]);

  useEffect(() => {
    localStorage.setItem(STORAGE_LATENCY_KEY, JSON.stringify(latency));
  }, [latency]);

  useEffect(() => {
    return () => {
      webrtcRef.current?.disconnect();
      ttsAudioRef.current?.pause();
      stopTtsAudioMonitor(ttsAudioMonitorRef.current);
      ttsAudioMonitorRef.current = null;
    };
  }, []);

  const handleSelectTab = (tab: NavTab) => {
    setActiveTab(tab);
    setPanelOpen(tab !== 'home');
    if (tab === 'settings') refreshDevices();
    if (tab === 'memory') loadMemories();
  };

  const pushMessage = useCallback((role: 'user' | 'assistant', text: string) => {
    setMessages((prev) => [
      ...prev,
      {
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        role,
        text,
        timestamp: new Date().toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }),
      },
    ]);
  }, []);

  const handleStartVoice = async () => {
    if (health?.status !== 'ok') {
      setError('Backend offline. Aguarde ou inicie o backend.');
      return;
    }
    try {
      setError(null);
      const client = new AinexWebRTC();
      webrtcRef.current = client;

      client.onStateChange((state) => setOrbState(state));
      client.onAudioLevel(setAudioLevels);
      client.onTranscript((text, final, role) => {
        if (final && text.trim()) pushMessage(role, text.trim());
      });
      client.onLatency((m) => {
        setLatency((prev) => ({ ...prev, ...m }));
        setLatencyUpdatedAt(Date.now());
      });
      client.onEvent((ev) => setRtviEvents((prev) => [ev, ...prev].slice(0, 15)));
      client.onError((errMsg) => {
        setOrbState('error');
        setError(errMsg);
        setVoiceSessionActive(false);
        setMicrophoneMuted(false);
      });
      client.onDisconnected(() => {
        setVoiceSessionActive(false);
        setMicrophoneMuted(false);
        setOrbState('idle');
        setAudioLevels({ input: 0, output: 0 });
      });

      await client.connect({
        inputDeviceId: selectedInput || undefined,
        outputDeviceId: selectedOutput || undefined,
      });
      setVoiceSessionActive(true);
      setMicrophoneMuted(false);
      refreshDevices();
    } catch (err) {
      setOrbState('error');
      setError(err instanceof Error ? err.message : 'Erro ao iniciar sessão de voz');
      setVoiceSessionActive(false);
    }
  };

  const handleStopVoice = async () => {
    if (webrtcRef.current) {
      await webrtcRef.current.disconnect();
      webrtcRef.current = null;
    }
    setOrbState('idle');
    setVoiceSessionActive(false);
    setMicrophoneMuted(false);
    setAudioLevels({ input: 0, output: 0 });
  };

  const handleToggleMicrophone = () => {
    if (!voiceSessionActive) {
      void handleStartVoice();
      return;
    }
    const nextMuted = !microphoneMuted;
    try {
      webrtcRef.current?.setMicrophoneMuted(nextMuted);
      setMicrophoneMuted(nextMuted);
      setRtviEvents((events) => [`microphone-${nextMuted ? 'muted' : 'unmuted'}`, ...events].slice(0, 15));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Não foi possível alterar o microfone.');
    }
  };

  const playBase64Audio = (b64: string) => {
    try {
      ttsAudioRef.current?.pause();
      stopTtsAudioMonitor(ttsAudioMonitorRef.current);
      ttsAudioMonitorRef.current = null;
      const audio = new Audio(`data:audio/wav;base64,${b64}`);
      ttsAudioRef.current = audio;
      setOrbState('speaking');

      const context = new AudioContext();
      const analyser = context.createAnalyser();
      analyser.fftSize = 512;
      analyser.smoothingTimeConstant = 0.3;
      const source = context.createMediaElementSource(audio);
      source.connect(analyser);
      analyser.connect(context.destination);

      const monitor: TtsAudioMonitor = { context, source, analyser, frame: null };
      ttsAudioMonitorRef.current = monitor;
      const samples = new Uint8Array(analyser.fftSize);
      const sampleLevel = () => {
        if (ttsAudioMonitorRef.current !== monitor) return;
        analyser.getByteTimeDomainData(samples);
        let energy = 0;
        for (const sample of samples) {
          const normalized = (sample - 128) / 128;
          energy += normalized * normalized;
        }
        const rms = Math.sqrt(energy / samples.length);
        const level = Math.min(Math.max((rms - 0.008) * 8, 0), 1);
        setAudioLevels((current) => ({
          ...current,
          output: current.output + (level - current.output) * (level > current.output ? 0.35 : 0.14),
        }));
        monitor.frame = requestAnimationFrame(sampleLevel);
      };

      audio.onended = () => {
        stopTtsAudioMonitor(ttsAudioMonitorRef.current);
        ttsAudioMonitorRef.current = null;
        setOrbState('idle');
        setAudioLevels((current) => ({ ...current, output: 0 }));
      };
      audio.onerror = () => {
        stopTtsAudioMonitor(ttsAudioMonitorRef.current);
        ttsAudioMonitorRef.current = null;
        setOrbState('idle');
        setAudioLevels((current) => ({ ...current, output: 0 }));
      };
      void context.resume().catch(() => {});
      sampleLevel();
      audio.play().catch(() => {
        stopTtsAudioMonitor(ttsAudioMonitorRef.current);
        ttsAudioMonitorRef.current = null;
        setOrbState('idle');
        setAudioLevels((current) => ({ ...current, output: 0 }));
      });
    } catch {
      stopTtsAudioMonitor(ttsAudioMonitorRef.current);
      ttsAudioMonitorRef.current = null;
      setOrbState('idle');
      setAudioLevels({ input: 0, output: 0 });
    }
  };

  const handleSendText = async (e?: React.FormEvent) => {
    e?.preventDefault();
    const trimmed = textInput.trim();
    if (!trimmed || loading) return;

    setTextInput('');
    pushMessage('user', trimmed);
    setOrbState('processing');
    setLoading(true);
    setError(null);

    try {
      const res = await chatApi.text({ text: trimmed });
      pushMessage('assistant', res.text);
      if (res.audio_base64) {
        playBase64Audio(res.audio_base64);
      } else {
        setOrbState('idle');
      }
    } catch (err) {
      setOrbState('error');
      setError(err instanceof Error ? err.message : 'Erro ao processar mensagem');
    } finally {
      setLoading(false);
    }
  };

  const handleCreateMemory = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget;
    const fd = new FormData(form);
    const category = String(fd.get('category') ?? 'personal');
    const content = String(fd.get('content') ?? '').trim();
    if (!content) return;

    setLoading(true);
    setError(null);
    try {
      await memoryApi.create({ category, content, state: 'approved' });
      form.reset();
      await loadMemories();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao criar memória');
    } finally {
      setLoading(false);
    }
  };

  const handleSearchMemory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) {
      await loadMemories();
      return;
    }
    setLoading(true);
    try {
      const results = await memoryApi.search({
        query: searchQuery.trim(),
        category: filterCategory || undefined,
        state: filterState || undefined,
        limit: 30,
      });
      setMemories(results.map((r) => r.record));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro na busca FTS5');
    } finally {
      setLoading(false);
    }
  };

  const handleUpdateMemoryState = async (id: string, nextState: string) => {
    try {
      await memoryApi.update(id, { state: nextState });
      await loadMemories();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao atualizar memória');
    }
  };

  const handleDeleteMemory = async (id: string) => {
    try {
      await memoryApi.remove(id);
      await loadMemories();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao excluir memória');
    }
  };

  const handleBackup = async () => {
    setMemFeedback(null);
    try {
      const res = await memoryApi.backup(backupName.trim() || 'ainex_backup.db');
      setMemFeedback(`Backup salvo: ${res.destination}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao fazer backup');
    }
  };

  const handleRestore = async () => {
    setMemFeedback(null);
    try {
      const res = await memoryApi.restore(backupName.trim() || 'ainex_backup.db');
      setMemFeedback(`Restaurado de: ${res.source}`);
      await loadMemories();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Erro ao restaurar backup');
    }
  };

  const isOnline = health?.status === 'ok';
  const selectOrbVisual = (visual: OrbVisual) => {
    setOrbVisual(visual);
    localStorage.setItem(STORAGE_ORB_VISUAL_KEY, visual);
  };

  return (
    <div className="relative w-full h-full overflow-hidden bg-[#0a0a0a] text-slate-100 select-none">
      <NeuralOrb
        state={orbState}
        audioLevel={Math.max(audioLevels.input, audioLevels.output)}
        visual={orbVisual}
      />

      <DrawerMenu
        open={drawerOpen}
        activeTab={activeTab}
        onSelectTab={handleSelectTab}
        onClose={() => setDrawerOpen(false)}
      />

      {/* Top bar */}
      <div className="fixed top-4 left-5 right-5 z-30 flex items-center justify-between pointer-events-none">
        <div className="pointer-events-auto flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-md bg-gradient-to-br from-cyan-400 to-blue-600 flex items-center justify-center shadow-lg shadow-cyan-500/30">
            <span className="text-xs font-black text-slate-950">A</span>
          </div>
          <span className="text-sm font-bold tracking-wider text-white">
            AINEX <span className="text-cyan-400">LOCAL</span>
          </span>
        </div>

        <div className="pointer-events-auto flex items-center gap-3">
          <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-full bg-slate-950/60 backdrop-blur border border-white/10 text-xs">
            <span className={`w-2 h-2 rounded-full ${isOnline ? 'bg-emerald-400' : 'bg-red-500'}`} />
            <span className="text-slate-300">{isOnline ? 'Online' : 'Offline'}</span>
          </div>
          <button
            data-drawer-trigger
            className="p-2 rounded-lg bg-slate-950/60 backdrop-blur border border-white/10 hover:bg-slate-800/80 transition"
            aria-label="Abrir menu"
            onClick={() => setDrawerOpen(true)}
          >
            <Menu className="w-5 h-5 text-white" />
          </button>
        </div>
      </div>

      {/* Bottom microphone & waveform bar */}
      <div className="fixed inset-x-0 bottom-0 z-30 flex min-h-20 items-center justify-between gap-3 border-t border-white/10 bg-slate-950/75 px-4 py-3 shadow-[0_-18px_50px_rgba(2,6,23,0.5)] backdrop-blur-xl sm:px-6">
        <div className="hidden min-w-0 items-center gap-3 sm:flex">
          <span className={`h-2 w-2 shrink-0 rounded-full ${voiceSessionActive ? 'bg-emerald-400 animate-pulse' : isOnline ? 'bg-slate-500' : 'bg-red-500'}`} />
          <div className="min-w-0">
            <div className="truncate text-sm font-medium text-slate-100">{stateLabels[orbState]}</div>
            <div className="text-[11px] text-slate-400">{microphoneMuted ? 'Microfone silenciado' : voiceSessionActive ? 'Conversa ativa' : 'Fale naturalmente com a AINEX'}</div>
          </div>
        </div>

        <div className="flex items-center gap-2" aria-label={microphoneMuted ? 'Entrada de áudio silenciada' : 'Áudio de entrada'} title={microphoneMuted ? 'Microfone silenciado' : 'Áudio de entrada'}>
          <Mic className={`h-4 w-4 ${microphoneMuted ? 'text-amber-300' : 'text-cyan-300'}`} />
          <div className="flex h-7 items-center gap-1">
            {[0.35, 0.65, 0.9, 0.55, 0.8, 0.4].map((weight, index) => (
              <span key={`input-${index}`} className={`w-1 rounded-full transition-all duration-100 ${microphoneMuted ? 'bg-amber-400/40' : 'bg-cyan-400/70'}`} style={{height:`${Math.max(3, (3 + audioLevels.input * 24) * weight)}px`}} />
            ))}
          </div>
        </div>

        <button
          onClick={handleToggleMicrophone}
          disabled={!isOnline && !voiceSessionActive}
          aria-label={microphoneMuted ? 'Ativar microfone' : voiceSessionActive ? 'Silenciar microfone' : 'Iniciar conversa por voz'}
          aria-pressed={microphoneMuted}
          title={microphoneMuted ? 'Ativar microfone' : voiceSessionActive ? 'Silenciar microfone' : 'Iniciar conversa por voz'}
          className={`flex shrink-0 items-center gap-2 rounded-full border px-4 py-2.5 text-sm font-medium shadow-md transition duration-150 hover:-translate-y-0.5 hover:scale-105 hover:shadow-lg active:translate-y-0 active:scale-95 ${microphoneMuted ? 'border-amber-300 bg-amber-400/20 text-amber-100 shadow-amber-400/20 hover:bg-amber-300/30 hover:shadow-amber-300/40' : 'border-cyan-300/80 bg-cyan-400/20 text-cyan-50 shadow-cyan-400/20 hover:border-cyan-200 hover:bg-cyan-300/35 hover:shadow-cyan-300/50'} disabled:opacity-40`}
        >
          {microphoneMuted ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
          <span className="hidden sm:inline">{microphoneMuted ? 'Ativar mic' : voiceSessionActive ? 'Silenciar' : 'Conversar'}</span>
        </button>

        <div className="flex items-center gap-2" aria-label="Áudio de saída" title="Áudio de saída">
          <div className="flex h-7 items-center gap-1">
            {[0.4, 0.8, 0.55, 0.9, 0.65, 0.35].map((weight, index) => (
              <span key={`output-${index}`} className="w-1 rounded-full bg-cyan-400/70 transition-all duration-100" style={{height:`${Math.max(3, (3 + audioLevels.output * 24) * weight)}px`}} />
            ))}
          </div>
          <Volume2 className="h-4 w-4 text-cyan-300" />
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => handleSelectTab(panelOpen && activeTab === 'chat' ? 'home' : 'chat')}
            className="rounded-full border border-white/20 bg-slate-900/80 px-3 py-2 text-[11px] text-slate-200 shadow-sm transition duration-150 hover:-translate-y-0.5 hover:border-cyan-300/70 hover:bg-slate-800 hover:text-white hover:shadow-[0_4px_18px_rgba(34,211,238,0.2)] active:scale-95"
          >
            Conversa
          </button>
          <button
            onClick={() => handleSelectTab(panelOpen && activeTab === 'memory' ? 'home' : 'memory')}
            className="hidden rounded-full border border-white/20 bg-slate-900/80 px-3 py-2 text-[11px] text-slate-200 shadow-sm transition duration-150 hover:-translate-y-0.5 hover:border-cyan-300/70 hover:bg-slate-800 hover:text-white hover:shadow-[0_4px_18px_rgba(34,211,238,0.2)] active:scale-95 md:inline-flex"
          >
            Memória ({memStats?.total ?? memories.length})
          </button>
          {voiceSessionActive && (
            <button onClick={handleStopVoice} aria-label="Encerrar conversa" title="Encerrar conversa" className="flex items-center gap-2 rounded-full border border-red-300/70 bg-red-500/20 px-3 py-2 text-xs text-red-100 shadow-sm transition duration-150 hover:-translate-y-0.5 hover:border-red-200 hover:bg-red-500/40 hover:shadow-[0_4px_18px_rgba(248,113,113,0.3)] active:scale-95">
              <PhoneOff className="h-4 w-4" /><span className="hidden sm:inline">Encerrar</span>
            </button>
          )}
        </div>
      </div>

      {/* Slide-over detail panel */}
      {panelOpen && (
        <aside className="fixed top-0 right-0 z-40 w-full sm:w-[420px] h-full bg-slate-950/95 backdrop-blur-md border-l border-white/10 p-5 overflow-y-auto shadow-2xl select-text">
          <div className="flex items-center justify-between mb-5 pb-3 border-b border-white/10">
            <h2 className="text-lg font-semibold text-white capitalize">
              {activeTab === 'chat' && 'Conversa & Latência'}
              {activeTab === 'memory' && 'Memory Core (SQLite + FTS5)'}
              {activeTab === 'settings' && 'Configurações'}
              {activeTab === 'about' && 'Sobre a AINEX NEXUS'}
            </h2>
            <button
              className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/10 transition"
              onClick={() => {
                setPanelOpen(false);
                setActiveTab('home');
              }}
              aria-label="Fechar painel"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {error && (
            <div className="mb-4 p-3 rounded-lg bg-red-950/60 border border-red-500/40 text-xs text-red-200 flex items-center justify-between">
              <span>{error}</span>
              <button onClick={() => setError(null)} className="text-red-300 hover:text-white ml-2">
                <X className="w-4 h-4" />
              </button>
            </div>
          )}

          {/* TAB: CONVERSA */}
          {activeTab === 'chat' && (
            <div className="space-y-4">
              <div className="p-3 rounded-lg bg-slate-900 border border-slate-800">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-semibold text-slate-300 flex items-center gap-1.5">
                    <Activity className="w-3.5 h-3.5 text-blue-400" /> Latência RTVI
                  </span>
                  <span className="text-[11px] text-slate-500">
                    {voiceSessionActive
                      ? latencyUpdatedAt
                        ? `Atualizado ${new Date(latencyUpdatedAt).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}`
                        : 'Aguardando métricas'
                      : 'WebRTC inativo'}
                  </span>
                </div>
                <div className="grid grid-cols-4 gap-2 text-center text-xs">
                  <div className="p-1.5 rounded bg-slate-800/70">
                    <div className="text-[10px] text-slate-400">ASR</div>
                    <div className="font-mono text-blue-300">{latency.asrMs ? `${latency.asrMs}ms` : '—'}</div>
                  </div>
                  <div className="p-1.5 rounded bg-slate-800/70">
                    <div className="text-[10px] text-slate-400">LLM</div>
                    <div className="font-mono text-purple-300">{latency.llmMs ? `${latency.llmMs}ms` : '—'}</div>
                  </div>
                  <div className="p-1.5 rounded bg-slate-800/70">
                    <div className="text-[10px] text-slate-400">TTS</div>
                    <div className="font-mono text-emerald-300">{latency.ttsMs ? `${latency.ttsMs}ms` : '—'}</div>
                  </div>
                  <div className="p-1.5 rounded bg-slate-800/70">
                    <div className="text-[10px] text-slate-400">Fim→voz</div>
                    <div className="font-mono text-amber-300">{latency.e2eMs ? `${latency.e2eMs}ms` : '—'}</div>
                  </div>
                </div>
              </div>

              <div className="h-72 overflow-y-auto space-y-2.5 p-3 rounded-lg bg-slate-900 border border-slate-800">
                {messages.length === 0 ? (
                  <p className="text-xs text-slate-500 italic text-center mt-24">
                    Inicie uma conversa por voz ou envie uma mensagem abaixo.
                  </p>
                ) : (
                  messages.map((m) => (
                    <div
                      key={m.id}
                      className={`p-2.5 rounded-lg text-sm ${
                        m.role === 'user'
                          ? 'bg-blue-600/20 border border-blue-500/30 ml-6'
                          : 'bg-slate-800 border border-slate-700 mr-6'
                      }`}
                    >
                      <div className="flex justify-between text-[10px] text-slate-400 mb-1">
                        <span>{m.role === 'user' ? 'Você' : 'AINEX'}</span>
                        <span>{m.timestamp}</span>
                      </div>
                      <p className="text-slate-100 whitespace-pre-wrap">{m.text}</p>
                    </div>
                  ))
                )}
              </div>

              <form onSubmit={handleSendText} className="flex gap-2">
                <input
                  type="text"
                  value={textInput}
                  onChange={(e) => setTextInput(e.target.value)}
                  placeholder="Digite sua mensagem..."
                  className="flex-1 rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
                  disabled={loading}
                />
                <button
                  type="submit"
                  disabled={loading || !textInput.trim()}
                  className="px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-40 text-white transition"
                  aria-label="Enviar mensagem"
                >
                  {loading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                </button>
              </form>

              {rtviEvents.length > 0 && (
                <div className="p-2.5 rounded-lg bg-slate-900 border border-slate-800">
                  <div className="text-[11px] font-semibold text-slate-400 mb-1">Eventos RTVI recentes</div>
                  <div className="text-[11px] font-mono text-slate-500 space-y-0.5 max-h-20 overflow-y-auto">
                    {rtviEvents.map((ev, i) => (
                      <div key={i}>{ev}</div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB: MEMÓRIA */}
          {activeTab === 'memory' && (
            <div className="space-y-4">
              {memStats && (
                <div className="p-3 rounded-lg bg-slate-900 border border-slate-800 text-xs flex items-center justify-between">
                  <span className="flex items-center gap-1.5 text-slate-300">
                    <Database className="w-3.5 h-3.5 text-blue-400" /> Total: <strong>{memStats.total}</strong>
                  </span>
                  <span className="text-slate-400">
                    Aprovadas: {memStats.by_state.approved ?? 0} | Candidatas: {memStats.by_state.candidate ?? 0}
                  </span>
                </div>
              )}

              <form onSubmit={handleSearchMemory} className="flex gap-2">
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Buscar memórias (FTS5)..."
                  className="flex-1 rounded-lg bg-slate-900 border border-slate-700 px-3 py-1.5 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={loading}
                  className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 transition"
                  aria-label="Buscar"
                >
                  {loading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
                </button>
              </form>

              <div className="grid grid-cols-2 gap-2">
                <select
                  value={filterCategory}
                  onChange={(e) => setFilterCategory(e.target.value)}
                  className="rounded-lg bg-slate-900 border border-slate-700 px-2.5 py-1.5 text-xs text-slate-200"
                >
                  <option value="">Todas categorias</option>
                  <option value="personal">Pessoal</option>
                  <option value="project">Projeto</option>
                  <option value="episodic">Episódica</option>
                  <option value="operational">Operacional</option>
                </select>
                <select
                  value={filterState}
                  onChange={(e) => setFilterState(e.target.value)}
                  className="rounded-lg bg-slate-900 border border-slate-700 px-2.5 py-1.5 text-xs text-slate-200"
                >
                  <option value="">Todos estados</option>
                  <option value="approved">Aprovada</option>
                  <option value="candidate">Candidata</option>
                  <option value="deprecated">Obsoleta</option>
                  <option value="excluded">Excluída</option>
                </select>
              </div>

              <form onSubmit={handleCreateMemory} className="space-y-2 p-3 rounded-lg bg-slate-900 border border-slate-800">
                <div className="text-xs font-medium text-slate-400">Nova memória</div>
                <select
                  name="category"
                  defaultValue="personal"
                  className="w-full rounded bg-slate-800 border border-slate-700 px-2.5 py-1.5 text-xs text-slate-100"
                >
                  <option value="personal">Pessoal</option>
                  <option value="project">Projeto</option>
                  <option value="episodic">Episódica</option>
                  <option value="operational">Operacional</option>
                </select>
                <div className="flex gap-2">
                  <input
                    name="content"
                    type="text"
                    placeholder="Conteúdo da memória..."
                    className="flex-1 rounded bg-slate-800 border border-slate-700 px-2.5 py-1.5 text-xs text-slate-100"
                  />
                  <button
                    type="submit"
                    disabled={loading}
                    className="px-3 py-1.5 rounded bg-blue-600 hover:bg-blue-500 text-xs font-medium text-white"
                  >
                    {loading ? 'Salvando…' : 'Salvar'}
                  </button>
                </div>
              </form>

              <ul className="space-y-2 max-h-64 overflow-y-auto pr-1">
                {memories.length === 0 ? (
                  <p className="text-xs text-slate-500 italic">Nenhuma memória encontrada.</p>
                ) : (
                  memories.map((m) => (
                    <li key={m.id} className="p-2.5 rounded-lg bg-slate-900 border border-slate-800">
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-[11px] font-medium text-blue-400">
                          {m.category} · {m.state}
                        </span>
                        <div className="flex items-center gap-1.5">
                          {m.state !== 'approved' && (
                            <button
                              onClick={() => handleUpdateMemoryState(m.id, 'approved')}
                              title="Aprovar"
                              className="text-emerald-400 hover:text-emerald-300"
                            >
                              <CheckCircle className="w-3.5 h-3.5" />
                            </button>
                          )}
                          {m.state !== 'deprecated' && (
                            <button
                              onClick={() => handleUpdateMemoryState(m.id, 'deprecated')}
                              title="Marcar obsoleta"
                              className="text-amber-400 hover:text-amber-300"
                            >
                              <Archive className="w-3.5 h-3.5" />
                            </button>
                          )}
                          <button
                            onClick={() => handleDeleteMemory(m.id)}
                            title="Excluir"
                            className="text-red-400 hover:text-red-300"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>
                      <p className="text-xs text-slate-200">{m.content}</p>
                    </li>
                  ))
                )}
              </ul>

              <div className="p-3 rounded-lg bg-slate-900 border border-slate-800 space-y-2">
                <div className="text-xs font-medium text-slate-400">Backup / Restauração SQLite</div>
                <input
                  type="text"
                  value={backupName}
                  onChange={(e) => setBackupName(e.target.value)}
                  className="w-full rounded bg-slate-800 border border-slate-700 px-2.5 py-1.5 text-xs text-slate-100"
                  placeholder="ainex_backup.db"
                />
                <div className="flex gap-2">
                  <button
                    onClick={handleBackup}
                    className="flex-1 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-xs text-slate-200"
                  >
                    Fazer Backup
                  </button>
                  <button
                    onClick={handleRestore}
                    className="flex-1 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-xs text-slate-200"
                  >
                    Restaurar
                  </button>
                </div>
                {memFeedback && <p className="text-[11px] text-emerald-400">{memFeedback}</p>}
              </div>
            </div>
          )}

          {/* TAB: CONFIGURAÇÕES */}
          {activeTab === 'settings' && (
            <div className="space-y-4">
              <section className="p-4 rounded-lg bg-slate-900 border border-slate-800 space-y-3">
                <div>
                  <h3 className="text-sm font-medium text-slate-100">Visual da orb</h3>
                  <p className="mt-1 text-xs text-slate-400">Escolha uma das quatro versões inspiradas nas referências.</p>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  {ORB_VISUALS.map((option) => {
                    const selected = orbVisual === option.id;
                    return (
                      <button
                        key={option.id}
                        type="button"
                        aria-pressed={selected}
                        onClick={() => selectOrbVisual(option.id)}
                        className={`min-h-[112px] rounded-lg border p-3 text-left transition ${
                          selected
                            ? 'border-cyan-400/70 bg-cyan-400/10 shadow-[0_0_18px_rgba(34,211,238,0.12)]'
                            : 'border-slate-700 bg-slate-950/60 hover:border-slate-500 hover:bg-slate-800/80'
                        }`}
                      >
                        <img
                          aria-hidden="true"
                          src={option.preview}
                          alt=""
                          className={`mb-2 block h-10 w-10 rounded-full object-cover ${selected ? 'shadow-[0_0_18px_rgba(56,189,248,0.4)]' : ''}`}
                        />
                        <span className="block text-xs font-medium text-slate-100">{option.name}</span>
                        <span className="mt-1 block text-[10px] leading-4 text-slate-400">{option.description}</span>
                      </button>
                    );
                  })}
                </div>
              </section>

              <div className="p-4 rounded-lg bg-slate-900 border border-slate-800 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium text-slate-200">Backend Python</span>
                  <span className={`text-xs ${isOnline ? 'text-emerald-400' : 'text-red-400'}`}>
                    {health?.status === 'unauthorized' ? 'sem sessão' : health?.status ?? 'offline'}
                  </span>
                </div>
                <div className="text-xs text-slate-400">
                  NVIDIA_API_KEY:{' '}
                  {health?.provider_configured === undefined
                    ? 'Não verificada'
                    : health.provider_configured
                      ? 'Configurada'
                      : 'Ausente'}
                </div>
                {health?.detail && (
                  <p className="text-xs leading-relaxed text-amber-300/90">{health.detail}</p>
                )}
                <div className="flex gap-2">
                  {!isOnline ? (
                    <button
                      onClick={startBackend}
                      disabled={backendStarting}
                      className="flex-1 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-xs font-medium text-white"
                    >
                      {backendStarting ? 'Iniciando…' : 'Iniciar Backend'}
                    </button>
                  ) : (
                    <button
                      onClick={stopBackend}
                      disabled={!backendStarted}
                      className="flex-1 py-2 rounded-lg bg-red-600/80 hover:bg-red-500 text-xs font-medium text-white"
                    >
                      Parar Backend
                    </button>
                  )}
                  <button
                    onClick={checkHealth}
                    className="px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 flex items-center gap-1"
                  >
                    <RefreshCw className="w-3.5 h-3.5" /> Checar
                  </button>
                </div>
              </div>

              <div className="p-4 rounded-lg bg-slate-900 border border-slate-800 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium text-slate-200 flex items-center gap-1.5">
                    <Volume2 className="w-4 h-4 text-blue-400" /> Dispositivos de Áudio
                  </span>
                  <button
                    onClick={refreshDevices}
                    className="text-xs text-blue-400 hover:underline"
                  >
                    Atualizar
                  </button>
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Microfone</label>
                  <select
                    value={selectedInput}
                    onChange={(e) => {
                      setSelectedInput(e.target.value);
                      localStorage.setItem(STORAGE_INPUT_KEY, e.target.value);
                    }}
                    className="w-full rounded-lg bg-slate-800 border border-slate-700 px-2.5 py-2 text-xs text-slate-100"
                  >
                    <option value="">Padrão do sistema</option>
                    {inputDevices.map((d) => (
                      <option key={d.deviceId} value={d.deviceId}>
                        {d.label || `Microfone (${d.deviceId.slice(0, 8)})`}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs text-slate-400 mb-1">Saída de Áudio</label>
                  <select
                    value={selectedOutput}
                    onChange={(e) => {
                      setSelectedOutput(e.target.value);
                      localStorage.setItem(STORAGE_OUTPUT_KEY, e.target.value);
                    }}
                    className="w-full rounded-lg bg-slate-800 border border-slate-700 px-2.5 py-2 text-xs text-slate-100"
                  >
                    <option value="">Padrão do sistema</option>
                    {outputDevices.map((d) => (
                      <option key={d.deviceId} value={d.deviceId}>
                        {d.label || `Saída (${d.deviceId.slice(0, 8)})`}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            </div>
          )}

          {/* TAB: SOBRE */}
          {activeTab === 'about' && (
            <div className="space-y-3 text-xs text-slate-300">
              <div className="p-4 rounded-lg bg-slate-900 border border-slate-800 space-y-2">
                <div className="text-sm font-semibold text-white">AINEX NEXUS v0.1.0</div>
                <p className="text-slate-400">
                  Assistente pessoal autônoma local-first com Tauri 2.0, React + Three.js, FastAPI,
                  Pipecat SmallWebRTC e Memory Core SQLite (WAL + FTS5).
                </p>
              </div>
              <div className="p-4 rounded-lg bg-slate-900 border border-slate-800 space-y-1.5">
                <div className="font-semibold text-slate-200 mb-1">Pipeline & Modelos Ativos</div>
                <div>Idioma: <span className="text-blue-300">{health?.language ?? 'pt-BR'}</span></div>
                <div>ASR: <span className="text-blue-300">{health?.asr ?? 'Parakeet 1.1B RNNT Multilingual'}</span></div>
                <div>LLM: <span className="text-blue-300">{health?.llm ?? 'nvidia/nemotron-3.5-super-vl-120b-a12b'}</span></div>
                <div>TTS: <span className="text-blue-300">{health?.tts ?? 'Magpie TTS Multilingual'}</span></div>
                <div>Voz: <span className="text-blue-300">{health?.voice ?? 'Magpie-Multilingual.PT-BR.Isabela'}</span></div>
                <div>Transporte: <span className="text-blue-300">{health?.transport ?? 'WebRTC'}</span></div>
              </div>
            </div>
          )}
        </aside>
      )}
    </div>
  );
}
