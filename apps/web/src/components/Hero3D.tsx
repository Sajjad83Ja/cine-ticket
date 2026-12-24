// Lazy chunk: three.js + R3F + drei live only here (the hero is the only 3D on the site).
// GLB: assets/3d/hero.glb copied to public/hero/hero.glb. Framing/lighting per assets/3d/README.md.

import { useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Environment, Lightformer, useGLTF } from '@react-three/drei';
import * as THREE from 'three';
import { fa } from '../content/fa';

const MODEL_URL = '/hero/hero.glb';

interface Hero3DProps {
  onReady: () => void;
  onError: () => void;
}

interface SceneProps {
  active: boolean;
  onReady: () => void;
}

function CinemaModel({ active, onReady }: SceneProps) {
  // Plain GLB (no Draco/meshopt) — skip decoder wiring so nothing external is ever fetched.
  const { scene } = useGLTF(MODEL_URL, false, false);
  const invalidate = useThree((s) => s.invalidate);
  const group = useRef<THREE.Group>(null);
  const pointer = useRef({ x: 0, y: 0 });
  const readySent = useRef(false);
  const elapsed = useRef(0);

  // Beam cones are alpha-blended; disable depth write so they sort cleanly behind the screen.
  useMemo(() => {
    scene.traverse((obj) => {
      const mesh = obj as THREE.Mesh;
      if (!mesh.isMesh) return;
      const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      for (const mat of mats) {
        if (mat && /^Beam/i.test(mat.name)) {
          mat.depthWrite = false;
          mat.transparent = true;
          mesh.renderOrder = 2;
        }
      }
    });
  }, [scene]);

  // Pointer parallax via window so the canvas itself stays pointer-events: none (never blocks scroll/CTA).
  useEffect(() => {
    const onMove = (e: PointerEvent) => {
      pointer.current.x = (e.clientX / window.innerWidth) * 2 - 1;
      pointer.current.y = (e.clientY / window.innerHeight) * 2 - 1;
      if (active) invalidate();
    };
    window.addEventListener('pointermove', onMove, { passive: true });
    return () => window.removeEventListener('pointermove', onMove);
  }, [active, invalidate]);

  // Resume the demand loop when the hero becomes visible again.
  useEffect(() => {
    if (active) invalidate();
  }, [active, invalidate]);

  useFrame((_state, delta) => {
    if (!active) return;
    // Shortcut: clamps large tab-switch deltas to avoid a jump when the loop resumes.
    const dt = Math.min(delta, 0.05);
    elapsed.current += dt;
    const t = elapsed.current;
    const g = group.current;
    if (g) {
      const targetY = Math.sin(t * 0.32) * 0.14 + pointer.current.x * 0.22;
      const targetX = Math.sin(t * 0.24) * 0.02 - pointer.current.y * 0.055;
      g.rotation.y += (targetY - g.rotation.y) * Math.min(1, dt * 3.2);
      g.rotation.x += (targetX - g.rotation.x) * Math.min(1, dt * 3.2);
      g.position.y = Math.sin(t * 0.8) * 0.035;
    }
    if (!readySent.current) {
      readySent.current = true;
      onReady();
    }
    // Keep rendering while active (frameloop="demand").
    invalidate();
  });

  return <primitive ref={group} object={scene} />;
}

function Lights() {
  return (
    <>
      <hemisphereLight args={['#cfd6ff', '#0a0a12', 0.55]} />
      {/* Warm amber spill just past the projector lens */}
      <pointLight position={[-0.2, 1.15, 0.25]} color="#ffb347" intensity={16} distance={9} decay={2} />
      {/* Cool teal rim from back-left (behind the projector, high) */}
      <directionalLight position={[-4, 5, -4]} color="#2fd6c9" intensity={1.7} />
      {/* Warm rim from back-right (behind the screen) */}
      <directionalLight position={[4, 4, -3]} color="#ffd9a0" intensity={1.5} />
      {/* Procedural, fully local environment reflections for brass/metal (no HDRI fetch) */}
      <Environment resolution={128} frames={1} environmentIntensity={0.35}>
        <Lightformer form="rect" color="#2fd6c9" intensity={1.2} position={[-4, 3, -4]} scale={[6, 4, 1]} />
        <Lightformer form="rect" color="#ffd9a0" intensity={1.1} position={[4, 3, -3]} scale={[5, 3, 1]} />
        <Lightformer form="circle" color="#ffb347" intensity={0.8} position={[-1, 4, 2]} scale={3} />
      </Environment>
    </>
  );
}

export default function Hero3D({ onReady, onError }: Hero3DProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const [inView, setInView] = useState(true);
  const [tabVisible, setTabVisible] = useState(() => typeof document === 'undefined' || document.visibilityState === 'visible');

  // Pause the render loop when the hero is off-screen (NFR-19).
  useEffect(() => {
    const el = hostRef.current;
    if (!el || typeof IntersectionObserver === 'undefined') return;
    const io = new IntersectionObserver(
      (entries) => {
        const entry = entries[0];
        if (entry) setInView(entry.isIntersecting);
      },
      { threshold: 0.01 },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  // Pause when the tab is hidden (NFR-19).
  useEffect(() => {
    const onVis = () => setTabVisible(document.visibilityState === 'visible');
    document.addEventListener('visibilitychange', onVis);
    return () => document.removeEventListener('visibilitychange', onVis);
  }, []);

  const active = inView && tabVisible;

  return (
    <div
      className="hero3d"
      ref={hostRef}
      role="img"
      aria-label={fa.hero.figureLabel}
    >
      <Canvas
        frameloop="demand"
        dpr={[1, 1.75]}
        camera={{ position: [-2.55, 2.75, 5.65], fov: 38, near: 0.1, far: 60 }}
        gl={{ antialias: true, alpha: true, powerPreference: 'high-performance' }}
        style={{ pointerEvents: 'none' }}
        onCreated={({ gl, camera }) => {
          gl.toneMapping = THREE.ACESFilmicToneMapping;
          gl.toneMappingExposure = 1.15;
          camera.lookAt(0, 1.02, 0);
          gl.domElement.setAttribute('aria-hidden', 'true');
          gl.domElement.addEventListener('webglcontextlost', (e) => {
            e.preventDefault();
            onError();
          });
        }}
        fallback={<img className="hero__poster" src="/hero/hero-poster.webp" alt={fa.hero.posterAlt} />}
      >
        <Lights />
        <CinemaModel active={active} onReady={onReady} />
      </Canvas>
    </div>
  );
}
