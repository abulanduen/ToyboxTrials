/**
 * Trailer cinematic stage. Renders the game's own Playroom (Room), Hub (Village), lights and grade,
 * with Pipwick built from his real model, a scripted camera and a few trailer-only props, for the
 * cinematic shots of the trailer. One shot per page load: `?shot=<id>` (see ./shots.ts).
 *
 * Time is the page's clock: the capture script (trailer/scripts/capture-stage.cjs) installs
 * Playwright's fake clock, calls `__trailer.start()` and steps the clock one frame at a time, so
 * every frame is exact however slowly this machine renders. Nothing here is part of the game.
 */
import { StrictMode, Suspense, useEffect, useMemo, useRef } from 'react';
import { createRoot } from 'react-dom/client';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Environment, Lightformer } from '@react-three/drei';
import { Bloom, DepthOfField, EffectComposer, ToneMapping, Vignette } from '@react-three/postprocessing';
import { ToneMappingMode } from 'postprocessing';
import * as THREE from 'three';
import { PALETTE } from '../../src/game/palette';
import { useGame } from '../../src/game/store';
import { Lights } from '../../src/scene/PlayroomScene';
import { Room } from '../../src/scene/Room';
import { Village } from '../../src/scene/Village';
import { DEFAULT_FOV } from '../../src/scene/cameraDefaults';
import { pipwickBody } from '../../src/scene/Pipwick';
import { SHOTS, type Rig } from './shots';
import { PipRig, Props } from './rig';

const params = new URLSearchParams(location.search);
const shotId = params.get('shot') ?? 'room';
let shot = SHOTS[shotId];
if (!shot) throw new Error(`unknown shot ${shotId}`);

// The capture runs on High (real depth of field, shadows), with the performance guard off.
useGame.setState({ quality: 'high', autoQuality: false, tourSeen: true, tutorials: false, screen: 'playing' } as never);

const rig: Rig = {
  t: 0,
  cam: { pos: new THREE.Vector3(0, 30, 70), look: new THREE.Vector3(), fov: DEFAULT_FOV, roll: 0 },
  focus: new THREE.Vector3(),
  focusRange: 38,
  bokeh: 4.5,
  pip: { visible: true, pos: new THREE.Vector3(), yaw: 0, pitch: 0, roll: 0, lift: 0, flap: 0.12, spread: 0, squash: 1, key: 0, headTilt: 0, scale: 1.2 },
  props: {},
  canvasFilter: '',
  logo: { opacity: 0, scale: 1, x: 0, y: 0 },
  fade: 0,
};

const trailer = {
  started: false,
  start0: 0,
  ready: false,
  frames: 0,
  duration: shot.duration,
  start() {
    trailer.started = true;
    trailer.start0 = performance.now();
  },
  /** Switch to another shot in the same page (saves reloading and recompiling shaders). */
  setShot(id: string) {
    if (!SHOTS[id]) throw new Error(`unknown shot ${id}`);
    shot = SHOTS[id];
    trailer.duration = shot.duration;
    trailer.started = false;
  },
};
(window as unknown as { __trailer: typeof trailer }).__trailer = trailer;

/** Runs first each frame: the shot sets the rig for this moment. */
function Director() {
  const { camera, scene } = useThree();
  const hidden = useRef(false);
  useFrame(() => {
    trailer.frames++;
    if (trailer.frames > 6) trailer.ready = true;
    const t = trailer.started ? (performance.now() - trailer.start0) / 1000 : 0;
    rig.t = t;
    shot.update(t, rig);
    const cam = camera as THREE.PerspectiveCamera;
    cam.position.copy(rig.cam.pos);
    cam.up.set(Math.sin(rig.cam.roll), Math.cos(rig.cam.roll), 0);
    cam.lookAt(rig.cam.look);
    if (cam.fov !== rig.cam.fov) {
      cam.fov = rig.cam.fov;
      cam.updateProjectionMatrix();
    }
    const gl = document.querySelector('canvas');
    if (gl && gl.style.filter !== rig.canvasFilter) gl.style.filter = rig.canvasFilter;
    const logo = document.getElementById('logo') as HTMLImageElement;
    logo.style.opacity = String(rig.logo.opacity);
    logo.style.transform = `translate(calc(-50% + ${rig.logo.x ?? 0}vw), calc(-50% + ${rig.logo.y}vh)) scale(${rig.logo.scale})`;
    (document.getElementById('fade') as HTMLElement).style.opacity = String(rig.fade);
    // The game's own Pipwick waits at his home spot: hide him (and his shadow) so ours is the only one.
    if (!hidden.current) {
      const body = pipwickBody();
      scene.traverse((o) => {
        const m = o as THREE.Mesh;
        if (!m.isMesh || m.geometry !== body || m.userData.trailer) return;
        const root = m.parent?.parent;
        if (!root) return;
        root.visible = false;
        const sibs = root.parent?.children ?? [];
        const next = sibs[sibs.indexOf(root) + 1] as THREE.Mesh | undefined;
        if (next?.isMesh && (next.geometry as THREE.BufferGeometry).type === 'PlaneGeometry') next.visible = false;
        hidden.current = true;
      });
    }
  }, -10);
  return null;
}

function Grade() {
  const target = useMemo(() => new THREE.Vector3(), []);
  const dof = useRef<{ target?: THREE.Vector3; cocMaterial?: { worldFocusRange: number }; bokehScale?: number } | null>(null);
  useFrame(() => {
    target.copy(rig.focus);
    if (dof.current) {
      dof.current.target = target;
      if (dof.current.cocMaterial) dof.current.cocMaterial.worldFocusRange = rig.focusRange;
      dof.current.bokehScale = rig.bokeh;
    }
  });
  return (
    <EffectComposer multisampling={4} enableNormalPass={false}>
      <DepthOfField ref={dof as never} target={target} worldFocusRange={38} bokehScale={4.5} resolutionScale={0.5} />
      <Bloom intensity={0.35} luminanceThreshold={1.0} luminanceSmoothing={0.2} mipmapBlur levels={5} />
      <Vignette offset={0.28} darkness={0.55} eskil={false} />
      <ToneMapping mode={ToneMappingMode.ACES_FILMIC} />
    </EffectComposer>
  );
}

function Stage() {
  return (
    <>
      <color attach="background" args={['#CDB79C']} />
      <fog attach="fog" args={['#D4BFA2', 140, 560]} />
      <Environment resolution={64} frames={1}>
        <Lightformer form="rect" intensity={2.2} color="#FFE7C2" position={[30, 40, -60]} scale={[60, 40, 1]} />
        <Lightformer form="rect" intensity={0.7} color="#BFD6EA" position={[-60, 20, 40]} scale={[60, 30, 1]} />
        <Lightformer form="ring" intensity={1.4} color={PALETTE.honey} position={[-30, 50, -40]} scale={8} />
        <Lightformer form="rect" intensity={0.5} color="#8A6A4E" position={[0, -30, 0]} rotation={[Math.PI / 2, 0, 0]} scale={[200, 200, 1]} />
      </Environment>
      <Lights quality="high" />
      <Room />
      <Village />
      <PipRig rig={rig} />
      <Props rig={rig} />
      <Director />
      <Grade />
    </>
  );
}

function App() {
  useEffect(() => {
    const logo = document.getElementById('logo') as HTMLImageElement;
    logo.src = new URL('../assets/trailer-logo.png', import.meta.url).href;
  }, []);
  return (
    <Canvas
      shadows="soft"
      dpr={1}
      gl={{ antialias: false, powerPreference: 'high-performance', stencil: false, preserveDrawingBuffer: false }}
      camera={{ fov: DEFAULT_FOV, near: 0.6, far: 900, position: [0, 30, 70] }}
      onCreated={({ gl }) => {
        gl.toneMapping = THREE.ACESFilmicToneMapping;
        gl.toneMappingExposure = 1.05;
      }}
    >
      <Suspense fallback={null}>
        <Stage />
      </Suspense>
    </Canvas>
  );
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
