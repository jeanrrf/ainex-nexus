import { useRef, useState } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import { extend } from '@react-three/fiber';
import { ShaderMaterial, Color } from 'three';

type OrbState = 'idle' | 'listening' | 'processing' | 'speaking' | 'error';

interface NeuralOrbProps {
  state?: OrbState;
}

const vertexShader = `
  varying vec3 vNormal;
  varying vec3 vPosition;
  void main() {
    vNormal = normalize(normalMatrix * normal);
    vPosition = position;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const fragmentShader = `
  uniform float uTime;
  uniform float uIntensity;
  uniform vec3 uColor;
  varying vec3 vNormal;
  varying vec3 vPosition;
  void main() {
    float noise = sin(vPosition.x * 10.0 + uTime) * sin(vPosition.y * 10.0 + uTime) * sin(vPosition.z * 10.0 + uTime);
    float rim = 1.0 - max(dot(vNormal, normalize(vec3(0,0,1))), 0.0);
    float glow = pow(rim, 3.0) * uIntensity;
    vec3 color = uColor * (0.3 + noise * 0.2 + glow);
    gl_FragColor = vec4(color, 1.0);
  }
`;

class NeuralOrbMaterial extends ShaderMaterial {
  constructor() {
    super({
      uniforms: {
        uTime: { value: 0 },
        uIntensity: { value: 1 },
        uColor: { value: new Color(0x00ff88) },
      },
      vertexShader,
      fragmentShader,
    });
  }
}

extend({ NeuralOrbMaterial });

declare module '@react-three/fiber' {
  interface ThreeElements {
    neuralOrbMaterial: ThreeElements['shaderMaterial'] & {
      uColor?: string | number;
    };
  }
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

export default function NeuralOrb({ state = 'idle' }: NeuralOrbProps) {
  const ref = useRef<import('three').Mesh>(null);
  const [time, setTime] = useState(0);
  const config = stateConfig[state];

  useFrame((_, delta) => {
    setTime((t) => t + delta);
    if (ref.current) {
      ref.current.rotation.y += delta * config.rotationSpeed;
      ref.current.rotation.x += delta * config.rotationSpeed * 0.6;
      const material = ref.current.material as ShaderMaterial;
      if (material && material.uniforms) {
        material.uniforms.uTime.value = time * config.pulseSpeed;
        material.uniforms.uIntensity.value = config.intensity;
      }
    }
  });

  const color = stateColors[state];

  return (
    <div className="absolute inset-0 w-full h-full bg-[#0a0a0a] flex items-center justify-center">
      <Canvas className="w-full h-full" gl={{ preserveDrawingBuffer: true, powerPreference: "high-performance" }}>
        <ambientLight intensity={0.5} />
        <pointLight position={[10, 10, 10]} intensity={1.5} />
        <mesh ref={ref} scale={2}>
          <sphereGeometry args={[1, 64, 64]} />
          <neuralOrbMaterial attach="material" uColor={color} />
        </mesh>
      </Canvas>
    </div>
  );
}

