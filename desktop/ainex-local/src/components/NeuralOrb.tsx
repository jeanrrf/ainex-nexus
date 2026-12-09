import { Suspense, useEffect, useMemo } from 'react';
import { Canvas, useFrame, useLoader, useThree } from '@react-three/fiber';
import * as THREE from 'three';

export type OrbState = 'idle' | 'listening' | 'processing' | 'speaking' | 'error';
export type OrbVisual = 'flow' | 'aqua' | 'wave' | 'halo';

export const ORB_VISUALS: { id: OrbVisual; name: string; description: string; image: string; preview: string }[] = [
  {
    id: 'flow',
    name: 'Fluxo de energia',
    description: 'Modelo 1 · partículas neon rosa e ciano',
    image: '/orbs/flow.webp',
    preview: '/orbs/flow-thumb.webp',
  },
  {
    id: 'aqua',
    name: 'Esfera ciano',
    description: 'Modelo 2 · esfera de partículas em 4K',
    image: '/orbs/aqua.webp',
    preview: '/orbs/aqua-thumb.webp',
  },
  {
    id: 'wave',
    name: 'Onda neural',
    description: 'Modelo 3 · superfície rosa e azul',
    image: '/orbs/wave.webp',
    preview: '/orbs/wave-thumb.webp',
  },
  {
    id: 'halo',
    name: 'Anel de luz',
    description: 'Modelo 4 · halo violeta e ciano',
    image: '/orbs/halo.webp',
    preview: '/orbs/halo-thumb.webp',
  },
];

interface NeuralOrbProps {
  state?: OrbState;
  audioLevel?: number;
  visual?: OrbVisual;
}

const STATE_ACTIVITY: Record<OrbState, number> = {
  idle: 0.14,
  listening: 0.38,
  processing: 0.62,
  speaking: 0.76,
  error: 0.28,
};

const vertexShader = `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const fragmentShader = `
  uniform sampler2D uMap;
  uniform float uTime;
  uniform float uAudio;
  uniform float uActivity;
  uniform float uMode;
  uniform float uTextureAspect;
  uniform float uScreenAspect;
  varying vec2 vUv;

  void main() {
    vec2 imageUv = vUv;
    if (uTextureAspect > uScreenAspect) {
      float visibleWidth = uScreenAspect / uTextureAspect;
      imageUv.x = (vUv.x - 0.5) * visibleWidth + 0.5;
    } else {
      float visibleHeight = uTextureAspect / uScreenAspect;
      imageUv.y = (vUv.y - 0.5) * visibleHeight + 0.5;
    }

    vec2 local = (imageUv - 0.5) * vec2(uTextureAspect, 1.0);
    float radius = length(local);
    float orbMask = 1.0 - smoothstep(0.39, 0.62, radius);
    float ringMask = 1.0 - smoothstep(0.025, 0.15, abs(radius - 0.43));
    // Audio RMS chega normalizado entre 0 e 1 pelo analisador WebRTC.
    // A resposta começa em níveis baixos para não deixar a esfera visualmente inerte.
    float audioMotion = smoothstep(0.025, 0.42, uAudio);
    float activity = max(uActivity, audioMotion * 0.52);

    float waveA = sin(local.x * 19.0 + local.y * 13.0 + uTime * (0.7 + activity * 1.4));
    float waveB = cos(local.y * 22.0 - local.x * 16.0 - uTime * (0.5 + activity * 1.1));
    float waveC = sin((local.x - local.y) * 31.0 + uTime * 0.65);
    float modeMotion = uMode < 0.5 ? 0.72 : (uMode < 1.5 ? 0.38 : (uMode < 2.5 ? 1.28 : 0.54));
    float motion = (0.0025 + activity * 0.0045 + audioMotion * 0.004) * modeMotion;
    vec2 direction = vec2(waveA + waveB * 0.55, waveB - waveC * 0.45);
    float mask = uMode > 2.5 ? ringMask : orbMask;

    // Preserve the source artwork: animate only its internal light/refraction.
    float breathing = sin(uTime * (0.72 + activity * 0.35)) * (0.0022 + activity * 0.0028);
    float radial = 1.0 - smoothstep(0.08, 0.62, radius);
    imageUv += direction * motion * mask * vec2(1.0 / uTextureAspect, 1.0);
    imageUv += normalize(local + vec2(0.0001)) * breathing * radial * vec2(1.0 / uTextureAspect, 1.0);
    float audioRipple = sin(radius * 42.0 - uTime * (2.0 + audioMotion * 5.0)) * audioMotion;
    imageUv += normalize(local + vec2(0.0001)) * audioRipple * 0.0032 * mask * vec2(1.0 / uTextureAspect, 1.0);

    vec4 color = texture2D(uMap, clamp(imageUv, 0.001, 0.999));
    float visualMask = uMode > 2.5 ? ringMask : orbMask;
    float pulse = 1.0 + (activity * 0.045 + audioMotion * 0.085) * visualMask;
    color.rgb *= pulse;

    // Reflexo especular percorre a superfície sem redesenhar a arte original.
    float angle = atan(local.y, local.x);
    float lightAngle = uTime * (0.22 + activity * 0.16) + 0.8;
    float angleDelta = atan(sin(angle - lightAngle), cos(angle - lightAngle));
    float specular = exp(-pow(angleDelta / 0.34, 2.0) - pow((radius - 0.27) / 0.16, 2.0));
    float rimPhase = sin(angle * 7.0 - uTime * (1.1 + audioMotion * 2.2));
    float rim = exp(-pow((radius - 0.405 - rimPhase * 0.006), 2.0) / 0.00042) * visualMask;
    color.rgb += vec3(0.10, 0.34, 0.62) * specular * visualMask * (0.10 + activity * 0.22 + audioMotion * 0.30);
    color.rgb += vec3(0.025, 0.22, 0.38) * rim * (0.10 + activity * 0.18 + audioMotion * 0.42);

    float innerGlow = pow(max(0.0, 1.0 - radius / 0.58), 2.0) * visualMask;
    color.rgb += vec3(0.035, 0.16, 0.24) * innerGlow * (0.12 + activity * 0.18 + audioMotion * 0.32);

    if (uMode > 2.5) {
      vec3 haloColor = mix(vec3(0.42, 0.22, 1.0), vec3(0.12, 0.78, 1.0), smoothstep(-0.2, 0.38, local.x));
      color.rgb += haloColor * ringMask * (0.02 + activity * 0.045 + audioMotion * 0.06);
    }

    gl_FragColor = vec4(color.rgb, 1.0);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }
`;

function OrbImage({ visual, state, audioLevel }: { visual: OrbVisual; state: OrbState; audioLevel: number }) {
  const image = ORB_VISUALS.find((item) => item.id === visual) ?? ORB_VISUALS[0];
  const texture = useLoader(THREE.TextureLoader, image.image);
  const { size, camera } = useThree();
  const mode = visual === 'flow' ? 0 : visual === 'aqua' ? 1 : visual === 'wave' ? 2 : 3;
  const activity = STATE_ACTIVITY[state];

  useEffect(() => {
    texture.colorSpace = THREE.SRGBColorSpace;
    texture.minFilter = THREE.LinearMipmapLinearFilter;
    texture.magFilter = THREE.LinearFilter;
    texture.generateMipmaps = true;
    texture.needsUpdate = true;
  }, [texture]);

  useEffect(() => {
    if (camera instanceof THREE.OrthographicCamera) {
      const aspect = size.width / size.height;
      camera.left = -aspect;
      camera.right = aspect;
      camera.top = 1;
      camera.bottom = -1;
      camera.updateProjectionMatrix();
    }
  }, [camera, size.height, size.width]);

  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        uniforms: {
          uMap: { value: texture },
          uTime: { value: 0 },
          uAudio: { value: 0 },
          uActivity: { value: activity },
          uMode: { value: mode },
          uTextureAspect: { value: texture.image.width / texture.image.height },
          uScreenAspect: { value: 1 },
        },
        vertexShader,
        fragmentShader,
        depthWrite: false,
      }),
    [texture],
  );

  useFrame(({ clock }, delta) => {
    material.uniforms.uTime.value = clock.getElapsedTime();
    material.uniforms.uAudio.value = THREE.MathUtils.damp(material.uniforms.uAudio.value, audioLevel, 5, delta);
    material.uniforms.uActivity.value = THREE.MathUtils.damp(material.uniforms.uActivity.value, activity, 3.5, delta);
    material.uniforms.uMode.value = mode;
    material.uniforms.uScreenAspect.value = size.width / size.height;
  });

  const aspect = size.width / size.height;
  return (
    <mesh material={material}>
      <planeGeometry args={[aspect * 2, 2]} />
    </mesh>
  );
}

export default function NeuralOrb({ state = 'idle', audioLevel = 0, visual = 'flow' }: NeuralOrbProps) {
  return (
      <div className="absolute inset-x-0 top-0 bottom-20 overflow-hidden bg-black" aria-label={`Orb AINEX: ${visual}`}>
      <Canvas
        orthographic
        camera={{ position: [0, 0, 1], left: -1, right: 1, top: 1, bottom: -1, near: 0.1, far: 10 }}
        dpr={[1, 2]}
        gl={{ antialias: true, alpha: false, powerPreference: 'high-performance' }}
        style={{ display: 'block', width: '100%', height: '100%' }}
      >
        <Suspense fallback={null}>
          <OrbImage visual={visual} state={state} audioLevel={audioLevel} />
        </Suspense>
      </Canvas>
    </div>
  );
}
