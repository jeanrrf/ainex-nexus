import { useEffect, useState } from 'react';
import NeuralOrb from './components/NeuralOrb';
import DrawerMenu from './components/DrawerMenu';
import { memoryApi, healthApi, type MemoryRecord } from './lib/api';

export default function App() {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [memories, setMemories] = useState<MemoryRecord[]>([]);
  const [health, setHealth] = useState<{ status: string; provider_configured: boolean } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    healthApi.check().then((h) => {
      if (mounted) setHealth({ status: h.status, provider_configured: h.provider_configured });
    }).catch(() => {
      if (mounted) setHealth({ status: "offline", provider_configured: false });
    });
    memoryApi.list({ limit: 50 }).then((m) => {
      if (mounted) setMemories(m);
    }).catch(() => {
      if (mounted) setMemories([]);
    });
    return () => { mounted = false; };
  }, []);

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
      <NeuralOrb />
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
          <h2 className="text-xl font-semibold text-white">Memória Core</h2>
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
