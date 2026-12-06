import { useEffect, useState, useCallback, useRef } from 'react';
import NeuralOrb from './components/NeuralOrb';
import DrawerMenu from './components/DrawerMenu';
import { memoryApi, chatApi, type MemoryRecord } from './lib/api';
import { AinexWebRTC } from './lib/webrtc';
import { invoke } from '@tauri-apps/api/core';

type OrbState = 'idle' | 'listening' | 'processing' | 'speaking' | 'error';

export default function App() {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [memories, setMemories] = useState<MemoryRecord[]>([]);
  const [health, setHealth] = useState<{ status: string; provider_configured: boolean } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [orbState, setOrbState] = useState<OrbState>('idle');
  const [audioLevel, setAudioLevel] = useState(0);
  const [voiceSessionActive, setVoiceSessionActive] = useState(false);
  const [backendStarted, setBackendStarted] = useState(false);
  const [transcript, setTranscript] = useState<string>('');
  const webrtcRef = useRef<AinexWebRTC | null>(null);

  const startBackend = useCallback(async () => {
    try {
      await invoke('start_backend');
      setBackendStarted(true);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro ao iniciar backend");
    }
  }, []);


  const checkHealth = useCallback(async () => {
    try {
      const h = await invoke<{ status: string; provider_configured: boolean }>('health_check');
      setHealth({ status: h.status, provider_configured: h.provider_configured });
    } catch (err) {
      setHealth({ status: "offline", provider_configured: false });
    }
  }, []);

  useEffect(() => {
    let mounted = true;
    startBackend().then(() => checkHealth());
    memoryApi.list({ limit: 50 }).then((m) => {
      if (mounted) setMemories(m);
    }).catch(() => {
      if (mounted) setMemories([]);
    });
    return () => { mounted = false; };
  }, []);

  useEffect(() => {
    if (!backendStarted) return;
    const interval = setInterval(checkHealth, 5000);
    return () => clearInterval(interval);
  }, [backendStarted, checkHealth]);

  useEffect(() => {
    return () => {
      if (webrtcRef.current) {
        webrtcRef.current.disconnect();
      }
    };
  }, []);

  const handleStartVoice = async () => {
    if (!backendStarted) return;
    try {
      setError(null);
      const client = new AinexWebRTC();
      webrtcRef.current = client;

      client.onStateChange((state: 'idle' | 'listening' | 'processing' | 'speaking' | 'error') => {
        if (state === 'listening') setOrbState('listening');
        else if (state === 'processing') setOrbState('processing');
        else if (state === 'speaking') setOrbState('speaking');
        else if (state === 'idle') setOrbState('idle');
        else if (state === 'error') setOrbState('error');
      });

      client.onAudioLevel((level: number) => setAudioLevel(level));
      client.onTranscript((text: string) => setTranscript(text));
      client.onError((err: string) => {
        setOrbState('error');
        setError(err);
        setVoiceSessionActive(false);
      });

      await client.connect();
      setVoiceSessionActive(true);
    } catch (err) {
      setOrbState('error');
      setError(err instanceof Error ? err.message : "Erro ao iniciar sessão de voz");
      setVoiceSessionActive(false);
    }
  };

  const handleStopVoice = async () => {
    if (webrtcRef.current) {
      webrtcRef.current.disconnect();
      webrtcRef.current = null;
    }
    setOrbState('idle');
    setVoiceSessionActive(false);
    setAudioLevel(0);
    setTranscript('');
  };

  const handleSendText = async (text: string) => {
    setOrbState('processing');
    setLoading(true);
    setError(null);
    try {
      await chatApi.text({ text });
      setOrbState('speaking');
      setAudioLevel(0.7);
      setTimeout(() => {
        setOrbState('idle');
        setAudioLevel(0);
      }, 2000);
    } catch (err) {
      setOrbState('error');
      setError(err instanceof Error ? err.message : "Erro ao processar mensagem");
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget;
    const fd = new FormData(form);
    const category = fd.get("category") as string;
    const content = fd.get("content") as string;
    if (!category || !content) return;
    setLoading(true);
    setError(null);
    try {
      const created = await memoryApi.create({ category, content, state: "approved" });
      setMemories([created, ...memories]);
      form.reset();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro ao criar memória");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative w-full h-full overflow-hidden bg-slate-950 text-slate-100">
      <NeuralOrb state={orbState} audioLevel={audioLevel} />
      <DrawerMenu open={drawerOpen} onToggle={() => setDrawerOpen(!drawerOpen)} />
      <button
        className="fixed top-4 left-4 z-50 p-2 rounded-full bg-black/50 backdrop-blur hover:bg-black/70 transition"
        aria-label="Abrir menu"
        onClick={() => setDrawerOpen(true)}
      >
        <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16M4 18h16" />
        </svg>
      </button>

      <aside className="fixed top-0 right-0 z-40 w-full md:w-96 h-full bg-slate-900 border-l border-slate-800 p-6 overflow-y-auto transform translate-x-full transition-transform duration-300 md:translate-x-0 shadow-2xl">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-xl font-semibold text-white">AINEX NEXUS</h2>
          <button
            className="text-slate-400 hover:text-white"
            onClick={() => setDrawerOpen(false)}
            aria-label="Fechar painel"
          >
            <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        <div className="mb-6 p-4 rounded-lg bg-slate-800/50 border border-slate-700">
          <div className="flex items-center gap-2 mb-2">
            <span className={`w-2 h-2 rounded-full ${health?.status === "ok" ? "bg-green-500" : "bg-red-500"}`}></span>
            <span className="text-sm text-slate-300">Backend: {health?.status ?? "desconhecido"}</span>
          </div>
          <div className="text-xs text-slate-500">
            Provedor NVIDIA: {health?.provider_configured ? "configurado" : "não configurado"}
          </div>
          <div className="mt-2 text-xs text-slate-500">
            Estado: {orbState === 'idle' ? 'Inativo' : orbState === 'listening' ? 'Ouvindo' : orbState === 'processing' ? 'Processando' : orbState === 'speaking' ? 'Falando' : 'Erro'}
          </div>
          {!backendStarted && (
            <button
              onClick={startBackend}
              className="mt-3 w-full py-2 rounded bg-blue-600 hover:bg-blue-500 text-sm font-medium text-white transition"
            >
              Iniciar Backend
            </button>
          )}
          {backendStarted && (
            <button
              onClick={checkHealth}
              className="mt-3 w-full py-2 rounded bg-slate-700 hover:bg-slate-600 text-sm font-medium text-white transition"
            >
              Verificar Saúde
            </button>
          )}
        </div>

        <div className="mb-6 p-4 rounded-lg bg-slate-800/50 border border-slate-700">
          <h3 className="text-sm font-semibold text-slate-300 mb-3">Controle de Voz</h3>
          <div className="flex gap-2">
            <button
              onClick={handleStartVoice}
              disabled={voiceSessionActive || !backendStarted}
              className={`flex-1 py-3 rounded font-medium text-white transition ${voiceSessionActive ? 'bg-slate-600 opacity-50' : 'bg-green-600 hover:bg-green-500'}`}
            >
              {voiceSessionActive ? 'Ouvindo...' : 'Iniciar Voz'}
            </button>
            <button
              onClick={handleStopVoice}
              disabled={!voiceSessionActive}
              className={`flex-1 py-3 rounded font-medium text-white transition ${!voiceSessionActive ? 'bg-slate-600 opacity-50' : 'bg-red-600 hover:bg-red-500'}`}
            >
              Parar Voz
            </button>
          </div>
          <div className="mt-3 text-xs text-slate-500">
            {voiceSessionActive ? 'Sessão de voz ativa' : 'Sessão de voz inativa'}
          </div>
        </div>

        <form onSubmit={handleCreate} className="space-y-3 mb-6">
          <label className="block text-xs font-medium text-slate-400 uppercase tracking-wider">Nova memória</label>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <select
              name="category"
              className="block w-full rounded bg-slate-800 border border-slate-700 px-3 py-2 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
              defaultValue="personal"
            >
              <option value="personal">Pessoal</option>
              <option value="project">Projeto</option>
              <option value="episodic">Episódica</option>
              <option value="operational">Operacional</option>
            </select>
            <input
              name="content"
              type="text"
              placeholder="Conteúdo da memória"
              className="block w-full rounded bg-slate-800 border border-slate-700 px-3 py-2 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full py-2 rounded bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-sm font-medium text-white transition"
          >
            {loading ? "Salvando..." : "Salvar memória"}
          </button>
          {error && <p className="text-xs text-red-400">{error}</p>}
        </form>

        {transcript && (
          <div className="mb-4 p-3 rounded bg-slate-800/50 border border-slate-700">
            <h3 className="text-xs font-semibold text-slate-400 mb-1 uppercase">Transcrição</h3>
            <p className="text-sm text-slate-200">{transcript}</p>
          </div>
        )}

        <div className="mb-6 p-4 rounded-lg bg-slate-800/50 border border-slate-700">
          <h3 className="text-sm font-semibold text-slate-300 mb-2">Conversa por Texto</h3>
          <div className="flex gap-2">
            <input
              id="text-input"
              type="text"
              placeholder="Digite sua mensagem..."
              className="flex-1 rounded bg-slate-800 border border-slate-700 px-3 py-2 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
              disabled={loading}
            />
            <button
              onClick={() => {
                const input = document.getElementById("text-input") as HTMLInputElement | null;
                if (input?.value.trim()) {
                  handleSendText(input.value);
                  input.value = "";
                }
              }}
              disabled={loading}
              className="py-2 px-4 rounded bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-sm font-medium text-white transition"
            >
              Enviar
            </button>
          </div>
          {error && <p className="text-xs text-red-400 mt-2">{error}</p>}
        </div>

        <div className="mb-4">
          <h3 className="text-sm font-semibold text-slate-300 mb-2">Memórias ({memories.length})</h3>
          <ul className="space-y-2 max-h-96 overflow-y-auto pr-2">
            {memories.length === 0 ? (
              <p className="text-xs text-slate-500 italic">Nenhuma memória ainda.</p>
            ) : (
              memories.map((m) => (
                <li key={m.id} className="p-2 rounded bg-slate-800 border border-slate-700/50">
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-xs font-medium text-blue-400">{m.category}</span>
                    <span className="text-xs text-slate-500">{m.state}</span>
                  </div>
                  <p className="text-sm text-slate-200 truncate">{m.content}</p>
                  <p className="text-xs text-slate-500">{m.source} · {new Date(m.updated_at).toLocaleString("pt-BR")}</p>
                </li>
              ))
            )}
          </ul>
        </div>
      </aside>
    </div>
  );
}
