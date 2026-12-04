import { useRef, useState, useEffect } from 'react';

type OrbState = 'idle' | 'listening' | 'processing' | 'speaking' | 'error';

interface NeuralOrbProps {
  state?: OrbState;
}

const stateColors: Record<OrbState, string> = {
  idle: '#00ff88',
  listening: '#0088ff',
  processing: '#ff8800',
  speaking: '#ff0088',
  error: '#ff0000',
};

const stateConfig: Record<OrbState, { intensity: number; rotationSpeed: number; pulseSpeed: number }> = {
  idle: { intensity: 1, rotationSpeed: 0.3, pulseSpeed: 1 },
  listening: { intensity: 1.5, rotationSpeed: 0.6, pulseSpeed: 2 },
  processing: { intensity: 1.8, rotationSpeed: 1.0, pulseSpeed: 3 },
  speaking: { intensity: 2.5, rotationSpeed: 1.5, pulseSpeed: 4 },
  error: { intensity: 3, rotationSpeed: 2.0, pulseSpeed: 6 },
};

function hasWebGLSupport(): boolean {
  try {
    const canvas = document.createElement('canvas');
    return !!(canvas.getContext('webgl') || canvas.getContext('webgl2'));
  } catch {
    return false;
  }
}

function drawCanvas2D(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
  time: number,
  color: string,
  config: { intensity: number; rotationSpeed: number; pulseSpeed: number }
) {
  const cx = width / 2;
  const cy = height / 2;
  const radius = Math.min(width, height) * 0.35;

  ctx.clearRect(0, 0, width, height);

  const pulse = 1 + Math.sin(time * config.pulseSpeed) * 0.15 * config.intensity;
  const r = radius * pulse;

  // Camada externa (glow)
  const gradient = ctx.createRadialGradient(cx, cy, 0, cx, cy, r);
  gradient.addColorStop(0, color + '40');
  gradient.addColorStop(0.4, color + '20');
  gradient.addColorStop(1, color + '00');
  ctx.fillStyle = gradient;
  ctx.beginPath();
  ctx.arc(cx, cy, r * 1.6, 0, Math.PI * 2);
  ctx.fill();

  // Esfera principal
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2);
  ctx.fill();

  // Linhas neurais rotativas
  ctx.strokeStyle = color + '80';
  ctx.lineWidth = 2;
  ctx.beginPath();
  for (let i = 0; i < 8; i++) {
    const angle = (time * config.rotationSpeed + (i / 8) * Math.PI * 2) % (Math.PI * 2);
    const x1 = cx + Math.cos(angle) * r * 0.5;
    const y1 = cy + Math.sin(angle) * r * 0.5;
    const x2 = cx + Math.cos(angle + Math.PI / 3) * r * 0.8;
    const y2 = cy + Math.sin(angle + Math.PI / 3) * r * 0.8;
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
  }
  ctx.stroke();

  // Partículas
  ctx.fillStyle = color;
  for (let i = 0; i < 12; i++) {
    const angle = (time * 0.5 + (i / 12) * Math.PI * 2) % (Math.PI * 2);
    const dist = r * (0.6 + 0.4 * Math.sin(time + i));
    const x = cx + Math.cos(angle) * dist;
    const y = cy + Math.sin(angle) * dist;
    ctx.beginPath();
    ctx.arc(x, y, 2, 0, Math.PI * 2);
    ctx.fill();
  }
}

export default function NeuralOrb({ state = 'idle' }: NeuralOrbProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [time, setTime] = useState(0);
  const [webglAvailable, setWebglAvailable] = useState<boolean | null>(null);
  const config = stateConfig[state];
  const color = stateColors[state];

  useEffect(() => {
    setWebglAvailable(hasWebGLSupport());
  }, []);

  useEffect(() => {
    if (webglAvailable === false) {
      const canvas = canvasRef.current;
      if (!canvas) return;
      const ctx = canvas.getContext('2d');
      if (!ctx) return;

      let animationId: number;
      const draw = () => {
        const rect = canvas.parentElement!;
        canvas.width = rect.clientWidth;
        canvas.height = rect.clientHeight;
        drawCanvas2D(ctx, canvas.width, canvas.height, time, color, config);
        animationId = requestAnimationFrame(() => {
          setTime((t) => t + 0.016);
          draw();
        });
      };
      draw();
      return () => cancelAnimationFrame(animationId);
    }
  }, [webglAvailable, time, color, config]);

  if (webglAvailable === null) {
    return (
      <div className="absolute inset-0 w-full h-full bg-[#0a0a0a] flex items-center justify-center">
        <div className="text-center text-slate-400 text-sm">Carregando esfera neural...</div>
      </div>
    );
  }

  if (webglAvailable) {
    return (
      <div className="absolute inset-0 w-full h-full bg-[#0a0a0a] flex items-center justify-center">
        <canvas
          ref={canvasRef}
          className="w-full h-full"
          style={{ display: 'block' }}
        />
      </div>
    );
  }

  return (
    <div className="absolute inset-0 w-full h-full bg-[#0a0a0a] flex items-center justify-center text-red-400">
      <div className="text-center">
        <div className="w-16 h-16 rounded-full border-4 border-red-500/30 mb-4 flex items-center justify-center mx-auto">
          <span className="text-2xl">⚠️</span>
        </div>
        <h3 className="text-sm font-medium text-white mb-1">WebGL indisponível</h3>
        <p className="text-xs text-slate-500">Não foi possível inicializar WebGL neste navegador.</p>
      </div>
    </div>
  );
}

