import { useEffect } from 'react';
import { Home, MessageCircle, Brain, Settings, Info, X, ShieldCheck, Layers, SlidersHorizontal } from 'lucide-react';

export type NavTab = 'home' | 'chat' | 'memory' | 'approvals' | 'capabilities' | 'permissions' | 'settings' | 'about';

interface DrawerMenuProps {
  open: boolean;
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  onClose: () => void;
}

const menuItems: { id: NavTab; label: string; Icon: typeof Home }[] = [
  { id: 'home', label: 'Início', Icon: Home },
  { id: 'chat', label: 'Conversa', Icon: MessageCircle },
  { id: 'memory', label: 'Memória', Icon: Brain },
  { id: 'approvals', label: 'Aprovações', Icon: ShieldCheck },
  { id: 'capabilities', label: 'Capacidades', Icon: Layers },
  { id: 'permissions', label: 'Permissões', Icon: SlidersHorizontal },
  { id: 'settings', label: 'Configurações', Icon: Settings },
  { id: 'about', label: 'Sobre', Icon: Info },
];

export default function DrawerMenu({ open, activeTab, onSelectTab, onClose }: DrawerMenuProps) {
  useEffect(() => {
    if (!open) return;
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    const handleClickOutside = (e: MouseEvent) => {
      const target = e.target as HTMLElement;
      if (!target.closest('[data-drawer]') && !target.closest('[data-drawer-trigger]')) {
        onClose();
      }
    };
    document.addEventListener('keydown', handleEsc);
    document.addEventListener('mousedown', handleClickOutside);
    return () => {
      document.removeEventListener('keydown', handleEsc);
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <aside
      data-drawer
      className="fixed inset-y-0 left-0 z-50 w-64 bg-slate-950/95 backdrop-blur-md border-r border-white/10 shadow-2xl"
      aria-label="Menu de navegação"
    >
      <div className="flex flex-col h-full">
        <div className="p-6 border-b border-white/10 flex items-center justify-between">
          <div>
            <h1 className="text-lg font-bold tracking-tight text-white">AINEX NEXUS</h1>
            <p className="text-xs text-slate-400">Assistente Autônoma</p>
          </div>
          <button
            onClick={onClose}
            aria-label="Fechar menu"
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/10 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 p-4 space-y-1">
          {menuItems.map(({ id, label, Icon }) => {
            const isActive = activeTab === id;
            return (
              <button
                key={id}
                onClick={() => {
                  onSelectTab(id);
                  onClose();
                }}
                className={`w-full flex items-center gap-3 px-4 py-3 text-sm font-medium rounded-lg transition ${
                  isActive
                    ? 'bg-blue-600/25 text-blue-300 border border-blue-500/30'
                    : 'text-white/70 hover:bg-white/10 hover:text-white'
                }`}
                aria-label={label}
                aria-current={isActive ? 'page' : undefined}
              >
                <Icon className="w-5 h-5 shrink-0" />
                {label}
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-white/10 text-xs text-slate-500">
          Loopback 127.0.0.1:7860
        </div>
      </div>
    </aside>
  );
}
