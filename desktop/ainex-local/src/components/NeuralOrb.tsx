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

export default function NeuralOrb({ state = 'idle' }: NeuralOrbProps) {
  const ref = useRef<import('three').Mesh>(null);
  const [time, setTime] = useState(0);

  useFrame((_, delta) => {
    setTime((t) => t + delta);
    if (ref.current) {
      ref.current.rotation.y += delta * 0.5;
      ref.current.rotation.x += delta * 0.3;
      const material = ref.current.material as ShaderMaterial;
      if (material && material.uniforms) {
        material.uniforms.uTime.value = time;
        material.uniforms.uIntensity.value = state === 'speaking' ? 2 : 1;
      }
    }
  });

  const color = stateColors[state];

  return (
    <Canvas className="absolute inset-0 w-full h-full" shadows>
      <ambientLight intensity={0.3} />
      <pointLight position={[10, 10, 10]} intensity={1} />
      <mesh ref={ref} scale={2}>
        <sphereGeometry args={[1, 64, 64]} />
        <neuralOrbMaterial attach="material" uColor={color} />
      </mesh>
    </Canvas>
  );
}

