import assert from "node:assert/strict";
import test from "node:test";
import { createNeuralOrb } from "../src/neural-orb.js";
import { NEURAL_ORB_STATES } from "../src/session-state.js";

test("caps canvas density and cleans up observers when reduced motion is enabled", () => {
  const originalGlobals = new Map(
    ["window", "document", "ResizeObserver"].map((key) => [
      key,
      { exists: Reflect.has(globalThis, key), value: globalThis[key] },
    ]),
  );
  const motionListeners = new Set();
  const documentListeners = new Set();
  let observerDisconnects = 0;
  let animationRequests = 0;
  let canvasLabel = "";
  const motionQuery = {
    matches: true,
    addEventListener(_type, listener) {
      motionListeners.add(listener);
    },
    removeEventListener(_type, listener) {
      motionListeners.delete(listener);
    },
  };
  const gradient = { addColorStop() {} };
  const context = {
    arc() {},
    beginPath() {},
    clearRect() {},
    createLinearGradient() { return gradient; },
    createRadialGradient() { return gradient; },
    ellipse() {},
    fill() {},
    fillRect() {},
    lineTo() {},
    moveTo() {},
    restore() {},
    save() {},
    setTransform() {},
    stroke() {},
  };
  const canvas = {
    getBoundingClientRect: () => ({ width: 320, height: 240 }),
    getContext: () => context,
    setAttribute: (_name, value) => { canvasLabel = value; },
  };
  globalThis.window = {
    devicePixelRatio: 3,
    matchMedia: () => motionQuery,
    requestAnimationFrame: () => { animationRequests += 1; return animationRequests; },
    cancelAnimationFrame() {},
  };
  globalThis.document = {
    hidden: false,
    addEventListener(_type, listener) { documentListeners.add(listener); },
    removeEventListener(_type, listener) { documentListeners.delete(listener); },
  };
  globalThis.ResizeObserver = class {
    observe() {}
    disconnect() { observerDisconnects += 1; }
  };

  try {
    const orb = createNeuralOrb(canvas);
    assert.equal(canvas.width, 480);
    assert.equal(canvas.height, 360);
    assert.equal(animationRequests, 0);

    orb.setState(NEURAL_ORB_STATES.ERROR);
    assert.equal(canvasLabel, "Esfera neural: error.");
    orb.setInputLevel(0.5);
    orb.setOutputLevel(2);
    orb.destroy();
    orb.destroy();

    assert.equal(observerDisconnects, 1);
    assert.equal(motionListeners.size, 0);
    assert.equal(documentListeners.size, 0);
  } finally {
    for (const [key, original] of originalGlobals) {
      if (original.exists) globalThis[key] = original.value;
      else Reflect.deleteProperty(globalThis, key);
    }
  }
});
