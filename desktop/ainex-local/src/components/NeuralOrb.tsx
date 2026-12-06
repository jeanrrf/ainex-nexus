import { useRef, useMemo, useEffect, useState } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import * as THREE from 'three';

type OrbState = 'idle' | 'listening' | 'processing' | 'speaking' | 'error';

interface NeuralOrbProps {
  state?: OrbState;
  audioLevel?: number;
}

const stateColors: Record<OrbState, THREE.Color> = {
  idle: new THREE.Color('#00ff88'),
  listening: new THREE.Color('#0088ff'),
  processing: new THREE.Color('#ff8800'),
  speaking: new THREE.Color('#ff0088'),
  error: new THREE.Color('#ff0000'),
};

const stateConfig: Record<OrbState, { intensity: number; rotationSpeed: number; pulseSpeed: number; noiseScale: number }> = {
  idle: { intensity: 1.0, rotationSpeed: 0.15, pulseSpeed: 0.5, noiseScale: 0.5 },
  listening: { intensity: 1.4, rotationSpeed: 0.35, pulseSpeed: 1.2, noiseScale: 1.0 },
  processing: { intensity: 1.8, rotationSpeed: 0.6, pulseSpeed: 2.0, noiseScale: 1.5 },
  speaking: { intensity: 2.5, rotationSpeed: 1.0, pulseSpeed: 3.0, noiseScale: 2.0 },
  error: { intensity: 3.0, rotationSpeed: 1.5, pulseSpeed: 5.0, noiseScale: 2.5 },
};

const vertexShader = `
  varying vec3 vNormal;
  varying vec3 vPosition;
  varying vec2 vUv;
  
  void main() {
    vNormal = normalize(normalMatrix * normal);
    vPosition = (modelMatrix * vec4(position, 1.0)).xyz;
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const fragmentShader = `
  uniform float uTime;
  uniform float uIntensity;
  uniform float uPulseSpeed;
  uniform float uNoiseScale;
  uniform float uRotationSpeed;
  uniform vec3 uBaseColor;
  uniform vec3 uGlowColor;
  uniform float uAudioLevel;
  uniform float uStateTransition;
  
  varying vec3 vNormal;
  varying vec3 vPosition;
  varying vec2 vUv;
  
  // Simplex 3D noise
  vec3 mod289(vec3 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
  vec4 mod289(vec4 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
  vec4 permute(vec4 x) { return mod289(((x * 34.0) + 1.0) * x); }
  vec4 taylorInvSqrt(vec4 r) { return 1.79284291400159 - 0.85373472095314 * r; }
  
  float snoise(vec3 v) {
    const vec2 C = vec2(1.0/6.0, 1.0/3.0);
    const vec4 D = vec4(0.0, 0.5, 1.0, 2.0);
    
    vec3 i  = floor(v + dot(v, C.yyy));
    vec3 x0 = v - i + dot(i, C.xxx);
    
    vec3 g = step(x0.yzx, x0.xyz);
    vec3 l = 1.0 - g;
    vec3 i1 = min(g.xyz, l.zxy);
    vec3 i2 = max(g.xyz, l.zxy);
    
    vec3 x1 = x0 - i1 + C.xxx;
    vec3 x2 = x0 - i2 + C.yyy;
    vec3 x3 = x0 - D.yyy;
    
    i = mod289(i);
    vec4 p = permute(permute(permute(
      i.z + vec4(0.0, i1.z, i2.z, 1.0))
      + i.y + vec4(0.0, i1.y, i2.y, 1.0))
      + i.x + vec4(0.0, i1.x, i2.x, 1.0));
    
    float n_ = 1.0/7.0;
    vec3 ns = n_ * D.wyz - D.xzx;
    
    vec4 j = p - 49.0 * floor(p * ns.z * ns.z);
    
    vec4 x_ = floor(j * ns.z);
    vec4 y_ = floor(j - 7.0 * x_);
    
    vec4 x = x_ * ns.x + ns.yyyy;
    vec4 y = y_ * ns.x + ns.yyyy;
    vec4 h = 1.0 - abs(x) - abs(y);
    
    vec4 b0 = vec4(x.xy, y.xy);
    vec4 b1 = vec4(x.zw, y.zw);
    
    vec4 s0 = floor(b0) * 2.0 + 1.0;
    vec4 s1 = floor(b1) * 2.0 + 1.0;
    vec4 sh = -step(h, vec4(0.0));
    
    vec4 a0 = b0.xzyw + s0.xzyw * sh.xxyy;
    vec4 a1 = b1.xzyw + s1.xzyw * sh.zzww;
    
    vec3 p0 = vec3(a0.xy, h.x);
    vec3 p1 = vec3(a0.zw, h.y);
    vec3 p2 = vec3(a1.xy, h.z);
    vec3 p3 = vec3(a1.zw, h.w);
    
    vec4 norm = taylorInvSqrt(vec4(dot(p0, p0), dot(p1, p1), dot(p2, p2), dot(p3, p3)));
    p0 *= norm.x; p1 *= norm.y; p2 *= norm.z; p3 *= norm.w;
    
    vec4 m = max(0.6 - vec4(dot(x0, x0), dot(x1, x1), dot(x2, x2), dot(x3, x3)), 0.0);
    m = m * m;
    return 42.0 * dot(m * m, vec4(dot(p0, x0), dot(p1, x1), dot(p2, x2), dot(p3, x3)));
  }
  
  // FBM noise
  float fbm(vec3 p, float scale) {
    float value = 0.0;
    float amplitude = 0.5;
    float frequency = scale;
    for (int i = 0; i < 5; i++) {
      value += amplitude * snoise(p * frequency);
      amplitude *= 0.5;
      frequency *= 2.0;
    }
    return value;
  }
  
  void main() {
    vec3 normal = normalize(vNormal);
    vec3 viewDir = normalize(-vPosition);
    
    // Base sphere with displacement
    float displacement = fbm(vPosition * uNoiseScale + uTime * uRotationSpeed, uNoiseScale) * 0.15 * uIntensity;
    float pulse = 1.0 + sin(uTime * uPulseSpeed) * 0.1 * uIntensity;
    float audioPulse = 1.0 + uAudioLevel * 0.3 * uIntensity;
    
    float radius = 1.0 + displacement;
    radius *= pulse * audioPulse;
    
    // Fresnel effect for glow
    float fresnel = pow(1.0 - abs(dot(normal, viewDir)), 3.0);
    
    // Neural network lines
    float lines = 0.0;
    vec3 rotatedPos = vPosition;
    float rotAngle = uTime * uRotationSpeed;
    rotatedPos.xz = mat2(cos(rotAngle), -sin(rotAngle), sin(rotAngle), cos(rotAngle)) * vPosition.xz;
    
    for (int i = 0; i < 6; i++) {
      float angle = float(i) * 3.14159 / 3.0 + rotAngle;
      vec3 lineDir = vec3(cos(angle), 0.0, sin(angle));
      float dist = length(vPosition - lineDir * dot(vPosition, lineDir));
      lines += smoothstep(0.05, 0.0, dist) * 0.3;
    }
    
    // Particle field
    float particles = 0.0;
    for (int i = 0; i < 8; i++) {
      vec3 p = vPosition * 2.0 + uTime * 0.3 + float(i) * 1.37;
      float n = snoise(p);
      particles += smoothstep(0.7, 1.0, n) * 0.15;
    }
    
    // Core color
    vec3 color = uBaseColor * (0.5 + 0.5 * pulse);
    
    // Add neural lines
    color += uGlowColor * lines * (0.5 + 0.5 * sin(uTime * 2.0));
    
    // Add particles
    color += uBaseColor * particles * (1.0 + uAudioLevel);
    
    // Fresnel glow
    color += uGlowColor * fresnel * 0.8 * uIntensity;
    
    // Inner glow
    float innerGlow = smoothstep(0.8, 1.0, radius - length(vPosition));
    color += uBaseColor * innerGlow * 0.5;
    
    // State transition effect
    color *= (0.5 + 0.5 * uStateTransition);
    
    // Alpha based on fresnel and state
    float alpha = 0.6 + fresnel * 0.4;
    alpha *= (0.7 + 0.3 * uStateTransition);
    
    gl_FragColor = vec4(color, alpha);
  }
`;

interface NeuralOrbSphereProps {
  state: OrbState;
  audioLevel: number;
}

function NeuralOrbSphere({ state, audioLevel }: NeuralOrbSphereProps) {
  const meshRef = useRef<THREE.Mesh>(null);
  const config = stateConfig[state];
  const baseColor = stateColors[state];
  const glowColor = baseColor.clone().multiplyScalar(1.5);
  
  const [transition, setTransition] = useState(0);
  
  useEffect(() => {
    let target = 1;
    const interval = setInterval(() => {
      setTransition(t => {
        if (t >= target) {
          target = target === 1 ? 0.8 : 1;
          return t;
        }
        return Math.min(t + 0.02, target);
      });
    }, 50);
    return () => clearInterval(interval);
  }, [state]);
  
  useFrame((_, delta) => {
    if (meshRef.current) {
      meshRef.current.rotation.y += delta * config.rotationSpeed * 0.5;
      meshRef.current.rotation.x += delta * config.rotationSpeed * 0.2;
    }
  });

  const material = useMemo(() => new THREE.ShaderMaterial({
    vertexShader,
    fragmentShader,
    uniforms: {
      uTime: { value: 0 },
      uIntensity: { value: config.intensity },
      uPulseSpeed: { value: config.pulseSpeed },
      uNoiseScale: { value: config.noiseScale },
      uRotationSpeed: { value: config.rotationSpeed },
      uBaseColor: { value: baseColor },
      uGlowColor: { value: glowColor },
      uAudioLevel: { value: audioLevel },
      uStateTransition: { value: transition },
    },
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
  }), [config.intensity, config.pulseSpeed, config.noiseScale, config.rotationSpeed, baseColor, glowColor]);

  useFrame((_, delta) => {
    if (material.uniforms) {
      material.uniforms.uTime.value += delta;
      material.uniforms.uAudioLevel.value = audioLevel;
      material.uniforms.uStateTransition.value = transition;
    }
  });

  return (
    <mesh ref={meshRef} geometry={new THREE.SphereGeometry(1, 64, 64)} material={material} />
  );
}

function NeuralOrbGlow({ state, audioLevel }: NeuralOrbSphereProps) {
  const config = stateConfig[state];
  const baseColor = stateColors[state];
  
  const material = useMemo(() => new THREE.ShaderMaterial({
    vertexShader: `
      varying vec3 vNormal;
      void main() {
        vNormal = normalize(normalMatrix * normal);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform float uTime;
      uniform float uIntensity;
      uniform vec3 uColor;
      uniform float uAudioLevel;
      varying vec3 vNormal;
      void main() {
        float fresnel = pow(1.0 - abs(dot(vNormal, vec3(0.0, 0.0, 1.0))), 2.0);
        float pulse = 1.0 + sin(uTime * 0.5) * 0.2 * uIntensity;
        float audio = 1.0 + uAudioLevel * 0.5;
        vec3 color = uColor * fresnel * pulse * audio * 0.4;
        gl_FragColor = vec4(color, fresnel * 0.6);
      }
    `,
    uniforms: {
      uTime: { value: 0 },
      uIntensity: { value: config.intensity },
      uColor: { value: baseColor },
      uAudioLevel: { value: audioLevel },
    },
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.BackSide,
  }), [config.intensity, baseColor]);

  useFrame((_, delta) => {
    if (material.uniforms) {
      material.uniforms.uTime.value += delta;
      material.uniforms.uAudioLevel.value = audioLevel;
    }
  });

  return (
    <mesh geometry={new THREE.SphereGeometry(1.4, 32, 32)} material={material} />
  );
}

function NeuralOrbParticles({ state, audioLevel }: NeuralOrbSphereProps) {
  const config = stateConfig[state];
  const baseColor = stateColors[state];
  const pointsRef = useRef<THREE.Points>(null);
  
  const positions = useMemo(() => {
    const positions = new Float32Array(200 * 3);
    for (let i = 0; i < 200; i++) {
      const radius = 0.8 + Math.random() * 0.8;
      const theta = Math.random() * Math.PI * 2;
      const phi = Math.acos(2 * Math.random() - 1);
      positions[i * 3] = radius * Math.sin(phi) * Math.cos(theta);
      positions[i * 3 + 1] = radius * Math.sin(phi) * Math.sin(theta);
      positions[i * 3 + 2] = radius * Math.cos(phi);
    }
    return positions;
  }, []);
  
  const geometry = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    return geo;
  }, [positions]);

  const material = useMemo(() => new THREE.PointsMaterial({
    color: baseColor,
    size: 0.02,
    transparent: true,
    opacity: 0.6,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    sizeAttenuation: true,
  }), [baseColor]);

  useFrame((_, delta) => {
    if (pointsRef.current) {
      pointsRef.current.rotation.y += delta * config.rotationSpeed * 0.3;
      pointsRef.current.rotation.x += delta * config.rotationSpeed * 0.1;
      material.opacity = 0.4 + audioLevel * 0.4;
      material.size = 0.015 + audioLevel * 0.02;
    }
  });

  return <points ref={pointsRef} geometry={geometry} material={material} />;
}

function NeuralOrbInner({ state, audioLevel }: NeuralOrbSphereProps) {
  const config = stateConfig[state];
  const baseColor = stateColors[state];
  const meshRef = useRef<THREE.Mesh>(null);
  
  const material = useMemo(() => new THREE.MeshBasicMaterial({
    color: baseColor,
    transparent: true,
    opacity: 0.15,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    side: THREE.DoubleSide,
  }), [baseColor]);

  useFrame((_, delta) => {
    if (meshRef.current) {
      const pulse = 1 + Math.sin(performance.now() * 0.001 * config.pulseSpeed) * 0.1 * config.intensity;
      const audioPulse = 1 + audioLevel * 0.2;
      meshRef.current.scale.setScalar(pulse * audioPulse);
      meshRef.current.rotation.y += delta * config.rotationSpeed * 0.2;
    }
  });

  return (
    <mesh ref={meshRef} geometry={new THREE.SphereGeometry(0.6, 32, 32)} material={material} />
  );
}

function NeuralOrbScene({ state, audioLevel }: NeuralOrbSphereProps) {
  return (
    <>
      <ambientLight intensity={0.3} />
      <pointLight position={[0, 2, 2]} intensity={1} color={stateColors[state]} />
      <NeuralOrbGlow state={state} audioLevel={audioLevel} />
      <NeuralOrbSphere state={state} audioLevel={audioLevel} />
      <NeuralOrbInner state={state} audioLevel={audioLevel} />
      <NeuralOrbParticles state={state} audioLevel={audioLevel} />
    </>
  );
}

export default function NeuralOrb({ state = 'idle', audioLevel = 0 }: NeuralOrbProps) {
  return (
    <div className="absolute inset-0 w-full h-full bg-[#0a0a0a]">
      <Canvas
        camera={{ position: [0, 0, 3.5], fov: 45 }}
        style={{ width: '100%', height: '100%', display: 'block' }}
        gl={{ antialias: true, alpha: true, preserveDrawingBuffer: false }}
      >
        <NeuralOrbScene state={state} audioLevel={audioLevel} />
      </Canvas>
    </div>
  );
}

