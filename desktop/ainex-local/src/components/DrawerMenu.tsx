import { useEffect } from 'react';

interface DrawerMenuProps {
  open: boolean;
  onToggle: () => void;
}

const menuItems = [
  { label: 'Início', icon: 'home', href: '/' },
  { label: 'Conversa', icon: 'message-circle', href: '/chat' },
  { label: 'Memória', icon: 'brain', href: '/memory' },
  { label: 'Configurações', icon: 'settings', href: '/settings' },
  { label: 'Sobre', icon: 'info', href: '/about' },
];

export default function DrawerMenu({ open, onToggle }: DrawerMenuProps) {
  useEffect(() => {
    if (!open) return;
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onToggle();
    };
    const handleClickOutside = (e: MouseEvent) => {
      const target = e.target as HTMLElement;
      if (!target.closest('[data-drawer]')) onToggle();
    };
    document.addEventListener('keydown', handleEsc);
    document.addEventListener('click', handleClickOutside);
    return () => {
      document.removeEventListener('keydown', handleEsc);
      document.removeEventListener('click', handleClickOutside);
    };
  }, [open, onToggle]);

  if (!open) return null;

  return (
    <aside
      data-drawer
      className="fixed inset-y-0 left-0 z-40 w-64 bg-black/90 backdrop-blur-md border-r border-white/10 transform transition-transform duration-300 -translate-x-full sm:translate-x-0"
      aria-label="Menu de navegação"
    >
      <div className="flex flex-col h-full">
        <div className="p-6 border-b border-white/10">
          <h1 className="text-xl font-bold tracking-tight">AINEX LOCAL</h1>
        </div>
        <nav className="flex-1 p-4 space-y-1">
          {menuItems.map((item) => (
            <button
              key={item.label}
              className="w-full flex items-center gap-3 px-4 py-3 text-sm font-medium rounded-lg text-white/70 hover:bg-white/10 hover:text-white transition"
              aria-label={item.label}
            >
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6" />
              </svg>
              {item.label}
            </button>
          ))}
        </nav>
        <div className="p-4 border-t border-white/10">
          <button
            className="w-full flex items-center gap-3 px-4 py-3 text-sm font-medium rounded-lg text-white/70 hover:bg-white/10 hover:text-white transition"
            onClick={onToggle}
            aria-label="Fechar menu"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
            </svg>
            Fechar
          </button>
        </div>
      </div>
    </aside>
  );
}
