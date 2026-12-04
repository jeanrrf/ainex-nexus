import { useState } from 'react';
import NeuralOrb from './components/NeuralOrb';
import DrawerMenu from './components/DrawerMenu';

export default function App() {
  const [drawerOpen, setDrawerOpen] = useState(false);

  return (
    <div className="relative w-full h-full overflow-hidden">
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
    </div>
  );
}
