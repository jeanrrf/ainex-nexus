import { NEURAL_ORB_STATES } from "./session-state.js";

const NODE_COUNT = 110;
const DUST_COUNT = 90;
const ORBIT_COUNT = 4;
const MAX_PIXEL_RATIO = 1.5;
const TAU = Math.PI * 2;
const CONNECT_DISTANCE_RATIO = 0.42;
const NODE_SIZE_MIN = 0.5;
const NODE_SIZE_MAX = 1.6;

const STATE_PALETTE = {
  [NEURAL_ORB_STATES.IDLE]: {
    primary: [0, 240, 255], // ciano neon
    secondary: [30, 144, 255], // azul elétrico
    accent: [138, 43, 226], // violeta azulado
    glow: 0.85,
    speed: 0.10,
    pulse: 0.014,
  },
  [NEURAL_ORB_STATES.LISTENING]: {
    primary: [0, 255, 220], // ciano brilhante
    secondary: [0, 180, 255], // azul ciano
    accent: [138, 43, 226],
    glow: 1.05,
    speed: 0.22,
    pulse: 0.045,
  },
  [NEURAL_ORB_STATES.PROCESSING]: {
    primary: [190, 60, 255], // violeta intenso
    secondary: [138, 43, 226], // violeta
    accent: [0, 240, 255], // ciano
    glow: 1.35,
    speed: 0.42,
    pulse: 0.07,
  },
  [NEURAL_ORB_STATES.SPEAKING]: {
    primary: [0, 255, 240], // ciano luminoso
    secondary: [255, 255, 255], // branco-brilho
    accent: [180, 220, 255], // azul claro
    glow: 1.1,
    speed: 0.26,
    pulse: 0.055,
  },
  [NEURAL_ORB_STATES.ERROR]: {
    primary: [255, 40, 82], // vermelho alarme
    secondary: [255, 80, 40], // laranja
    accent: [255, 0, 60], // magenta vermelho
    glow: 0.9,
    speed: 0.06,
    pulse: 0.02,
  },
};

function rgba(r, g, b, a) {
  return `rgba(${r},${g},${b},${a})`;
}

function createPoints(count, seed) {
  const points = [];
  const goldenAngle = Math.PI * (3 - Math.sqrt(5));

  for (let index = 0; index < count; index += 1) {
    const y = 1 - (index / (count - 1)) * 2;
    const ringRadius = Math.sqrt(Math.max(0, 1 - y * y));
    const angle = index * goldenAngle + seed;
    points.push({
      x: Math.cos(angle) * ringRadius,
      y,
      z: Math.sin(angle) * ringRadius,
      phase: (index * 2.399963229728653) % TAU,
      size: NODE_SIZE_MIN + ((index * 17) % 7) * 0.18,
      offset: Math.random() * TAU,
    });
  }

  return points;
}

function clampLevel(value) {
  const level = Number(value);
  return Number.isFinite(level) ? Math.min(1, Math.max(0, level)) : 0;
}

export function createNeuralOrb(canvas) {
  const context = canvas.getContext("2d", { alpha: true });
  if (!context) throw new Error("Canvas 2D indisponível para a esfera neural.");

  const motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  const nodes = createPoints(NODE_COUNT, 0.61);
  const dust = createPoints(DUST_COUNT, 2.17);
  let width = 0;
  let height = 0;
  let pixelRatio = 1;
  let frameId = 0;
  let previousTime = 0;
  let elapsed = 0;
  let state = NEURAL_ORB_STATES.IDLE;
  let inputLevel = 0;
  let outputLevel = 0;
  let disposed = false;

  function resize() {
    const bounds = canvas.getBoundingClientRect();
    width = Math.max(1, bounds.width);
    height = Math.max(1, bounds.height);
    pixelRatio = Math.min(window.devicePixelRatio || 1, MAX_PIXEL_RATIO);
    canvas.width = Math.round(width * pixelRatio);
    canvas.height = Math.round(height * pixelRatio);
    context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
    draw();
  }

  function project(point, centerX, centerY, radius, rotation, rotationX) {
    const cosY = Math.cos(rotation);
    const sinY = Math.sin(rotation);
    const cosX = Math.cos(rotationX);
    const sinX = Math.sin(rotationX);

    let x = point.x * cosY - point.z * sinY;
    let z = point.x * sinY + point.z * cosY;
    let y = point.y * cosX - z * sinX;
    const depth = point.y * sinX + z * cosX;

    const perspective = 0.88 + (depth + 1) * 0.18;
    return {
      x: centerX + x * radius * perspective,
      y: centerY + y * radius * perspective,
      z: depth,
      size: point.size * perspective,
      phase: point.phase,
    };
  }

  function draw() {
    if (disposed || width === 0 || height === 0) return;
    const style = STATE_PALETTE[state];
    const [pr, pg, pb] = style.primary;
    const [sr, sg, sb] = style.secondary;
    const [ar, ag, ab] = style.accent;
    const intensity = style.glow;
    const activeLevel =
      state === NEURAL_ORB_STATES.LISTENING ? inputLevel : outputLevel;
    const pulse =
      1 +
      Math.sin(elapsed * (state === NEURAL_ORB_STATES.PROCESSING ? 3.4 : 1.6)) *
        (state === NEURAL_ORB_STATES.IDLE ? 0.012 : 0.028 + activeLevel * 0.05);
    const radius = Math.min(width * 0.34, height * 0.33, 260) * pulse;
    const centerX = width * 0.5;
    const centerY = height * (height < 600 ? 0.38 : 0.45);
    const rotation = elapsed * style.speed;
    const rotationX = rotation * 0.5;

    context.clearRect(0, 0, width, height);
    context.save();
    context.globalCompositeOperation = "lighter";

    // Aura externa difusa (neon glow)
    const aura = context.createRadialGradient(
      centerX,
      centerY,
      radius * 0.5,
      centerX,
      centerY,
      radius * 2.1,
    );
    aura.addColorStop(0, rgba(pr, pg, pb, 0.16 * intensity));
    aura.addColorStop(0.4, rgba(sr, sg, sb, 0.07 * intensity));
    aura.addColorStop(0.72, rgba(ar, ag, ab, 0.025 * intensity));
    aura.addColorStop(1, "rgba(4, 12, 46, 0)");
    context.fillStyle = aura;
    context.beginPath();
    context.arc(centerX, centerY, radius * 2.1, 0, TAU);
    context.fill();

    // Globo central com brilho de borda
    const globe = context.createRadialGradient(
      centerX - radius * 0.32,
      centerY - radius * 0.36,
      radius * 0.05,
      centerX,
      centerY,
      radius,
    );
    globe.addColorStop(0, "rgba(6, 18, 56, 0.04)");
    globe.addColorStop(0.68, "rgba(2, 8, 30, 0.26)");
    globe.addColorStop(0.92, rgba(0, 200, 255, 0.12));
    globe.addColorStop(1, rgba(80, 230, 255, 0.3));
    context.fillStyle = globe;
    context.beginPath();
    context.arc(centerX, centerY, radius, 0, TAU);
    context.fill();

    // Borda neon da esfera
    const rim = context.createLinearGradient(
      centerX - radius,
      centerY,
      centerX + radius,
      centerY,
    );
    rim.addColorStop(0, rgba(pr, pg, pb, 0.8 * intensity));
    rim.addColorStop(0.48, rgba(sr, sg, sb, 0.62 * intensity));
    rim.addColorStop(1, rgba(ar, ag, ab, 0.84 * intensity));
    context.strokeStyle = rim;
    context.lineWidth = 2.2;
    context.shadowBlur = 24 + activeLevel * 18;
    context.shadowColor = rgba(pr, pg, pb, 0.85);
    context.beginPath();
    context.arc(centerX, centerY, radius * 0.985, 0, TAU);
    context.stroke();
    context.shadowBlur = 0;

    // Projetar nós em 2D
    const projected = nodes.map((point) =>
      project(point, centerX, centerY, radius, rotation, rotationX),
    );

    // Conexões neurais entre nós próximos
    context.lineWidth = Math.max(0.4, radius / 700);
    for (let index = 0; index < projected.length; index += 1) {
      const point = projected[index];
      for (let nextIndex = index + 1; nextIndex < projected.length; nextIndex += 1) {
        const next = projected[nextIndex];
        const dx = point.x - next.x;
        const dy = point.y - next.y;
        const distance = Math.hypot(dx, dy);
        const limit = radius * CONNECT_DISTANCE_RATIO;
        if (distance > limit) continue;

        const depthOpacity = Math.max(
          0,
          Math.min(1, (point.z + next.z + 1.5) / 2.5),
        );
        const baseOpacity =
          (0.22 + (1 - distance / limit) * 0.5) * depthOpacity * intensity;
        const levelBoost = 1 + activeLevel * 0.6;
        const opacity = Math.min(1, baseOpacity * levelBoost);

        const neuralPulse =
          0.6 + Math.sin(elapsed * 2 + point.phase + next.phase) * 0.35;
        const finalOpacity = opacity * neuralPulse;

        const hueShift = (point.phase + next.phase) % TAU;
        let color;
        if (state === NEURAL_ORB_STATES.ERROR) {
          color = rgba(255, 70, 110, finalOpacity);
        } else if (hueShift < TAU * 0.34) {
          color = rgba(pr, pg, pb, finalOpacity);
        } else if (hueShift < TAU * 0.66) {
          color = rgba(sr, sg, sb, finalOpacity);
        } else {
          color = rgba(ar, ag, ab, finalOpacity);
        }

        context.strokeStyle = color;
        context.beginPath();
        context.moveTo(point.x, point.y);
        context.lineTo(next.x, next.y);
        context.stroke();
      }
    }

    // Nós LED brilhantes
    for (const point of projected) {
      if (point.z < -0.55) continue;
      const frontness = Math.max(0.14, (point.z + 1) / 2);
      const sparkle =
        0.55 +
        Math.sin(elapsed * 1.5 + point.phase + point.offset) * 0.25 +
        activeLevel * 0.2;
      const opacity = Math.min(1, frontness * sparkle * intensity);
      const dotRadius =
        point.size * (1.2 + activeLevel * 0.9 + Math.sin(elapsed + point.phase) * 0.15);
      const hueShift = point.phase % TAU;
      let color;
      if (state === NEURAL_ORB_STATES.ERROR) {
        color = rgba(255, 110, 150, opacity);
      } else if (hueShift < TAU * 0.34) {
        color = rgba(pr, pg, pb, opacity);
      } else if (hueShift < TAU * 0.66) {
        color = rgba(sr, sg, sb, opacity);
      } else {
        color = rgba(ar, ag, ab, opacity);
      }

      context.fillStyle = color;
      context.beginPath();
      context.arc(point.x, point.y, dotRadius, 0, TAU);
      context.fill();

      // Brilho pontual (LED) nos nós da frente
      if (frontness > 0.78 && dotRadius > 1.0) {
        context.shadowBlur = 8 + activeLevel * 12;
        context.shadowColor = rgba(pr, pg, pb, 0.75);
        context.fill();
        context.shadowBlur = 0;
      }
    }

    // Órbitas elétricas ao redor da esfera
    for (let orbit = 0; orbit < ORBIT_COUNT; orbit += 1) {
      const tilt = ((orbit - ORBIT_COUNT / 2) * Math.PI) / 8;
      const orbitSpeed = orbit % 2 === 0 ? 0.65 : -0.5;
      const orbitAngle = rotation * orbitSpeed + tilt;
      const orbitRadiusX = radius * (1.18 + orbit * 0.03);
      const orbitRadiusY = radius * (0.3 + orbit * 0.02);

      const isAccent = orbit === ORBIT_COUNT - 1;
      context.strokeStyle = isAccent
        ? rgba(ar, ag, ab, 0.4 * intensity)
        : rgba(sr, sg, sb, 0.36 * intensity);
      context.lineWidth = isAccent ? 1.4 : 1.1;
      context.shadowBlur = isAccent ? 12 + activeLevel * 8 : 0;
      context.shadowColor = isAccent ? rgba(ar, ag, ab, 0.6) : "transparent";
      context.beginPath();
      context.ellipse(
        centerX,
        centerY,
        orbitRadiusX,
        orbitRadiusY,
        orbitAngle,
        0,
        TAU,
      );
      context.stroke();
      context.shadowBlur = 0;
    }

    // Partículas de poeira flutuando (LED pontuais ao redor)
    for (let index = 0; index < dust.length; index += 1) {
      const mote = dust[index];
      const angle = mote.phase + rotation * 0.07 + index * 0.13;
      const distance = radius * (1.12 + ((index * 31) % 70) / 100);
      const x = centerX + Math.cos(angle) * distance;
      const y =
        centerY +
        Math.sin(angle * 0.68 + mote.y + elapsed * 0.15) * distance * 0.5;
      const size = 0.3 + (index % 5) * 0.16;
      const opacity =
        0.1 +
        (index % 6) * 0.025 +
        Math.sin(elapsed * 0.8 + mote.offset) * 0.08;
      context.fillStyle = state === NEURAL_ORB_STATES.ERROR
        ? rgba(255, 90, 120, opacity)
        : rgba(pr, pg, pb, opacity);
      context.fillRect(x, y, size, size);
    }

    // Anel de chão (reflexo/base)
    const floorGlow = context.createRadialGradient(
      centerX,
      centerY + radius * 1.25,
      1,
      centerX,
      centerY + radius * 1.25,
      radius * 1.05,
    );
    floorGlow.addColorStop(0, rgba(pr, pg, pb, 0.16 * intensity));
    floorGlow.addColorStop(0.4, rgba(ar, ag, ab, 0.09 * intensity));
    floorGlow.addColorStop(1, "rgba(4, 10, 40, 0)");
    context.fillStyle = floorGlow;
    context.beginPath();
    context.ellipse(
      centerX,
      centerY + radius * 1.25,
      radius * 1.05,
      radius * 0.15,
      0,
      0,
      TAU,
    );
    context.fill();

    context.restore();
  }

  function animate(time) {
    frameId = 0;
    if (disposed || document.hidden || motionQuery.matches) return;
    if (previousTime) elapsed += Math.min(48, time - previousTime) / 1000;
    previousTime = time;
    draw();
    frameId = window.requestAnimationFrame(animate);
  }

  function stopAnimation() {
    if (frameId) window.cancelAnimationFrame(frameId);
    frameId = 0;
    previousTime = 0;
  }

  function startAnimation() {
    if (disposed || document.hidden || motionQuery.matches || frameId) return;
    frameId = window.requestAnimationFrame(animate);
  }

  function handleMotionChange() {
    stopAnimation();
    draw();
    startAnimation();
  }

  function handleVisibilityChange() {
    if (document.hidden) {
      stopAnimation();
      return;
    }
    startAnimation();
  }

  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  motionQuery.addEventListener("change", handleMotionChange);
  document.addEventListener("visibilitychange", handleVisibilityChange);
  resize();
  startAnimation();

  return {
    setState(nextState) {
      if (!Object.hasOwn(STATE_PALETTE, nextState)) return;
      state = nextState;
      canvas.setAttribute("aria-label", `Esfera neural: ${nextState}.`);
      draw();
    },
    setInputLevel(level) {
      inputLevel = clampLevel(level);
    },
    setOutputLevel(level) {
      outputLevel = clampLevel(level);
    },
    destroy() {
      if (disposed) return;
      disposed = true;
      stopAnimation();
      observer.disconnect();
      motionQuery.removeEventListener("change", handleMotionChange);
      document.removeEventListener("visibilitychange", handleVisibilityChange);
      context.clearRect(0, 0, width, height);
    },
  };
}
