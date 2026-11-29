/**
 * Pipwick for the trailer (his real body, wings and key from src/scene/Pipwick.tsx, posed by the
 * shot instead of by the Hub), and the trailer-only props for his "memories": racers, a start line,
 * the four instrument pads, a finish ribbon, a felt arena and a marble, confetti, a toy spotlight
 * and the Pavilion's party lights. Everything is driven from the rig each frame.
 */
import { useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { PALETTE, PAINT_JOBS } from '../../src/game/palette';
import { pipwickBody, wingGeo, keyGeo, keyStemGeo } from '../../src/scene/Pipwick';
import { MiniContender, createMiniAnim } from '../../src/character/MiniContender';
import { blobShadowTexture } from '../../src/scene/textures';
import type { Rig } from './shots';

export function PipRig({ rig }: { rig: Rig }) {
  const geo = useMemo(() => pipwickBody(), []);
  const mats = useMemo(
    () => ({
      body: new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.38, metalness: 0.15 }),
      wing: new THREE.MeshStandardMaterial({ color: PALETTE.toyBlue, roughness: 0.4, metalness: 0.15 }),
      brass: new THREE.MeshStandardMaterial({ color: PALETTE.brass, roughness: 0.32, metalness: 0.85 }),
      shadow: new THREE.MeshBasicMaterial({ map: blobShadowTexture(), transparent: true, depthWrite: false }),
    }),
    [],
  );
  const root = useRef<THREE.Group>(null!);
  const bird = useRef<THREE.Group>(null!);
  const wingL = useRef<THREE.Mesh>(null!);
  const wingR = useRef<THREE.Mesh>(null!);
  const key = useRef<THREE.Group>(null!);
  const shadow = useRef<THREE.Mesh>(null!);
  useFrame(() => {
    const p = rig.pip;
    root.current.visible = p.visible;
    shadow.current.visible = p.visible && p.shadow !== false;
    root.current.position.copy(p.pos);
    root.current.rotation.set(0, p.yaw, 0);
    bird.current.position.y = p.lift;
    bird.current.rotation.set(p.pitch, 0, p.roll, 'YXZ');
    const sq = p.squash;
    bird.current.scale.set(p.scale / Math.sqrt(sq), p.scale * sq, p.scale / Math.sqrt(sq));
    wingL.current.rotation.set(p.spread, 0, p.flap);
    wingR.current.rotation.set(p.spreadR ?? p.spread, 0, -(p.flapR ?? p.flap));
    key.current.rotation.z = p.key;
    shadow.current.position.set(p.pos.x, (p.groundY ?? 0) + 0.11, p.pos.z);
    const sc = Math.max(0.35, 1 - Math.max(0, p.pos.y - (p.groundY ?? 0) + p.lift) * 0.08);
    shadow.current.scale.setScalar(2.4 * sc * (p.scale / 1.2));
    mats.shadow.opacity = 0.8 * sc;
  });
  return (
    <>
      <group ref={root}>
        <group ref={bird}>
          <mesh geometry={geo} material={mats.body} castShadow userData={{ trailer: true }} />
          <mesh ref={wingL} geometry={wingGeo} material={mats.wing} position={[0.9, 2.05, -0.05]} castShadow />
          <mesh ref={wingR} geometry={wingGeo} material={mats.wing} position={[-0.9, 2.05, -0.05]} castShadow />
          <group ref={key} position={[0, 2.15, -1.25]}>
            <mesh geometry={keyStemGeo} material={mats.brass} position={[0, 0, 0.12]} />
            <mesh geometry={keyGeo} material={mats.brass} position={[0.22, 0, -0.05]} />
            <mesh geometry={keyGeo} material={mats.brass} position={[-0.22, 0, -0.05]} />
          </group>
        </group>
      </group>
      <mesh ref={shadow} rotation={[-Math.PI / 2, 0, 0]} material={mats.shadow} renderOrder={1}>
        <planeGeometry args={[1, 1]} />
      </mesh>
    </>
  );
}

// ------------------------------------------------------------------------------------- props

function Racer({ i, rig }: { i: number; rig: Rig }) {
  const g = useRef<THREE.Group>(null!);
  const anim = useRef(createMiniAnim());
  const paint = PAINT_JOBS[(i * 3 + 1) % PAINT_JOBS.length];
  useFrame(() => {
    const r = rig.props.racers?.[i];
    g.current.visible = !!r;
    if (!r) return;
    g.current.position.set(r.x, r.y ?? 0, r.z);
    g.current.rotation.set(0, r.yaw, 0);
    anim.current.hopT = r.hopT ?? 99;
    anim.current.cheerT = r.cheer ?? -1;
  });
  return (
    <group ref={g}>
      <MiniContender paint={paint} anim={anim} scale={1.15} />
    </group>
  );
}

const DOMINO = new THREE.BoxGeometry(1.1, 2.2, 0.55);
const PAD_COLOURS = [PALETTE.coral, PALETTE.honey, PALETTE.toyBlue, PALETTE.sage];

export function Props({ rig }: { rig: Rig }) {
  const mats = useMemo(
    () => ({
      cream: new THREE.MeshStandardMaterial({ color: PALETTE.cream, roughness: 0.55 }),
      ink: new THREE.MeshStandardMaterial({ color: PALETTE.ink, roughness: 0.6 }),
      wood: new THREE.MeshStandardMaterial({ color: PALETTE.woodMid, roughness: 0.7 }),
      felt: new THREE.MeshStandardMaterial({ color: PALETTE.felt, roughness: 1 }),
      ribbon: new THREE.MeshStandardMaterial({ color: PALETTE.coral, roughness: 0.6, side: THREE.DoubleSide }),
      marble: new THREE.MeshPhysicalMaterial({ color: '#9FD3E6', roughness: 0.08, metalness: 0, clearcoat: 1, transparent: true, opacity: 0.88 }),
      swirl: new THREE.MeshStandardMaterial({ color: PALETTE.coral, roughness: 0.3 }),
      beam: new THREE.MeshBasicMaterial({ color: '#FFF2C8', transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide }),
      pool: new THREE.MeshBasicMaterial({ color: '#FFF0C0', transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending }),
      can: new THREE.MeshStandardMaterial({ color: PALETTE.inkPurple, roughness: 0.4, metalness: 0.4 }),
      bulbs: new THREE.MeshStandardMaterial({ color: '#FFE3A0', emissive: '#FFC861', emissiveIntensity: 0 }),
      pads: PAD_COLOURS.map((c) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.4, emissive: c, emissiveIntensity: 0 })),
      confetti: new THREE.MeshStandardMaterial({ roughness: 0.6, side: THREE.DoubleSide }),
    }),
    [],
  );
  const grp = {
    start: useRef<THREE.Group>(null!),
    ribbon: useRef<THREE.Group>(null!),
    ribbonL: useRef<THREE.Mesh>(null!),
    ribbonR: useRef<THREE.Mesh>(null!),
    pads: useRef<THREE.Group>(null!),
    padMeshes: useRef<THREE.Mesh[]>([]),
    mat: useRef<THREE.Group>(null!),
    marble: useRef<THREE.Group>(null!),
    spot: useRef<THREE.Group>(null!),
    spotLight: useRef<THREE.SpotLight>(null!),
    lights: useRef<THREE.Group>(null!),
    lightsPoint: useRef<THREE.PointLight>(null!),
    confetti: useRef<THREE.InstancedMesh>(null!),
  };
  const N = 90;
  const confettiSeed = useMemo(() => {
    let s = 7;
    const r = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
    return Array.from({ length: N }, () => ({ a: r() * Math.PI * 2, up: 7 + r() * 9, out: 2 + r() * 5, spin: 4 + r() * 10, c: r() }));
  }, []);
  const confettiGeo = useMemo(() => {
    const g = new THREE.PlaneGeometry(0.32, 0.18);
    return g;
  }, []);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const colours = useMemo(() => [PALETTE.coral, PALETTE.honey, PALETTE.toyBlue, PALETTE.sage, PALETTE.cream].map((c) => new THREE.Color(c)), []);

  useFrame(() => {
    const p = rig.props;
    // start line: a row of dominoes either side and a painted line
    grp.start.current.visible = !!p.startLine;
    if (p.startLine) {
      grp.start.current.position.set(p.startLine.x, 0, p.startLine.z);
      grp.start.current.rotation.y = p.startLine.yaw;
    }
    // finish ribbon between two posts; `broken` 0..1 swings the halves apart
    grp.ribbon.current.visible = !!p.ribbon;
    if (p.ribbon) {
      grp.ribbon.current.position.set(p.ribbon.x, 0, p.ribbon.z);
      grp.ribbon.current.rotation.y = p.ribbon.yaw;
      const b = p.ribbon.broken;
      grp.ribbonL.current.rotation.y = -b * 1.3;
      grp.ribbonR.current.rotation.y = b * 1.3;
      grp.ribbonL.current.scale.x = 1 - b * 0.45;
      grp.ribbonR.current.scale.x = 1 - b * 0.45;
    }
    // instrument pads
    grp.pads.current.visible = !!p.pads;
    if (p.pads) {
      grp.pads.current.position.set(p.pads.x, 0, p.pads.z);
      grp.pads.current.rotation.y = p.pads.yaw;
      p.pads.lit.forEach((v, i) => {
        const m = mats.pads[i];
        m.emissiveIntensity = v * 1.6;
        if (p.pads!.wrong === i) {
          m.color.set('#E2463A');
          m.emissive.set('#E2463A');
          m.emissiveIntensity = 1.4;
        } else {
          m.color.set(PAD_COLOURS[i]);
          m.emissive.set(PAD_COLOURS[i]);
        }
      });
    }
    // felt arena + marble
    grp.mat.current.visible = !!p.arena;
    if (p.arena) grp.mat.current.position.set(p.arena.x, 0, p.arena.z);
    grp.marble.current.visible = !!p.marble;
    if (p.marble) {
      grp.marble.current.position.set(p.marble.x, p.marble.y ?? 1.6, p.marble.z);
      grp.marble.current.rotation.set(p.marble.roll ?? 0, p.marble.yaw ?? 0, 0, 'YXZ');
    }
    // toy spotlight: a beam cone and a pool of light, plus a real spot light
    const sp = p.spot;
    grp.spot.current.visible = !!sp;
    grp.spotLight.current.intensity = sp ? sp.on * 260 : 0;
    if (sp) {
      grp.spotLight.current.position.set(sp.x, sp.h, sp.z);
      grp.spotLight.current.target.position.set(sp.x, 0, sp.z);
      grp.spotLight.current.target.updateMatrixWorld();
      grp.spot.current.position.set(sp.x, 0, sp.z);
      mats.beam.opacity = 0.07 * sp.on;
      mats.pool.opacity = 0.26 * sp.on;
    }
    // party lights round the Pavilion
    grp.lights.current.visible = !!p.lights;
    if (p.lights) {
      grp.lights.current.position.set(p.lights.x, 0, p.lights.z);
      grp.lights.current.rotation.y = p.lights.yaw;
      mats.bulbs.emissiveIntensity = p.lights.on * 3;
      grp.lightsPoint.current.intensity = p.lights.on * 260;
    }
    // confetti burst
    const c = p.confetti;
    grp.confetti.current.visible = !!c && c.t >= 0;
    if (c && c.t >= 0) {
      for (let i = 0; i < N; i++) {
        const s = confettiSeed[i];
        const t = c.t;
        const x = c.x + Math.cos(s.a) * s.out * Math.min(1, t * 1.6);
        const z = c.z + Math.sin(s.a) * s.out * Math.min(1, t * 1.6);
        const y = Math.max(0.1, c.y + s.up * t - 9.8 * 1.1 * t * t + Math.sin(t * 6 + s.a) * 0.3);
        dummy.position.set(x, y, z);
        dummy.rotation.set(t * s.spin, t * s.spin * 0.7, s.a);
        dummy.scale.setScalar(1);
        dummy.updateMatrix();
        grp.confetti.current.setMatrixAt(i, dummy.matrix);
      }
      grp.confetti.current.instanceMatrix.needsUpdate = true;
    }
  });

  useMemo(() => {
    // per-instance colours, once
    queueMicrotask(() => {
      const m = grp.confetti.current;
      if (!m) return;
      for (let i = 0; i < N; i++) m.setColorAt(i, colours[Math.floor(confettiSeed[i].c * colours.length)]);
      if (m.instanceColor) m.instanceColor.needsUpdate = true;
    });
  }, [colours, confettiSeed]); // eslint-disable-line react-hooks/exhaustive-deps

  const bulbs = useMemo(() => {
    const out: [number, number, number][] = [];
    for (let i = 0; i < 26; i++) {
      const k = i / 25;
      out.push([-7.4 + k * 14.8, 7.7 - Math.sin(k * Math.PI * 4) * 0.25, 5.3]);
    }
    return out;
  }, []);

  return (
    <>
      {[0, 1, 2, 3].map((i) => <Racer key={i} i={i} rig={rig} />)}
      <group ref={grp.start}>
        {[-7.5, -6.2, 6.2, 7.5].map((x) => <mesh key={x} geometry={DOMINO} material={mats.cream} position={[x, 1.1, 0]} castShadow />)}
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.06, 0]} material={mats.cream}>
          <planeGeometry args={[11, 0.45]} />
        </mesh>
        {[-5, -2.5, 0, 2.5, 5].map((x) => (
          <mesh key={x} rotation={[-Math.PI / 2, 0, 0]} position={[x, 0.07, 0]} material={mats.ink}>
            <planeGeometry args={[1.1, 0.45]} />
          </mesh>
        ))}
      </group>
      <group ref={grp.ribbon}>
        {[-4.6, 4.6].map((x) => (
          <mesh key={x} position={[x, 2.2, 0]} material={mats.wood} castShadow>
            <cylinderGeometry args={[0.22, 0.26, 4.4, 10]} />
          </mesh>
        ))}
        {/* each half hangs from its post and swings open from there */}
        <group ref={grp.ribbonL as never} position={[-4.6, 3.4, 0]}>
          <mesh position={[2.3, 0, 0]} material={mats.ribbon}>
            <boxGeometry args={[4.6, 0.5, 0.04]} />
          </mesh>
        </group>
        <group ref={grp.ribbonR as never} position={[4.6, 3.4, 0]}>
          <mesh position={[-2.3, 0, 0]} material={mats.ribbon}>
            <boxGeometry args={[4.6, 0.5, 0.04]} />
          </mesh>
        </group>
      </group>
      <group ref={grp.pads}>
        <mesh position={[0, 0.05, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.felt} receiveShadow>
          <planeGeometry args={[13, 4.6]} />
        </mesh>
        {PAD_COLOURS.map((_, i) => (
          <mesh key={i} ref={(m) => { if (m) grp.padMeshes.current[i] = m; }} position={[-4.65 + i * 3.1, 0.45, 0]} material={mats.pads[i]} castShadow receiveShadow>
            <cylinderGeometry args={[1.25, 1.35, 0.8, 24]} />
          </mesh>
        ))}
      </group>
      <group ref={grp.mat}>
        <mesh position={[0, 0.06, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.felt} receiveShadow>
          <circleGeometry args={[7, 40]} />
        </mesh>
        <mesh position={[0, 0.25, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.wood} castShadow receiveShadow>
          <torusGeometry args={[7, 0.3, 8, 48]} />
        </mesh>
      </group>
      <group ref={grp.marble}>
        <mesh material={mats.marble} castShadow>
          <sphereGeometry args={[1.6, 28, 20]} />
        </mesh>
        <mesh material={mats.swirl} rotation={[0.4, 0, 0.3]}>
          <torusGeometry args={[0.8, 0.18, 8, 24, Math.PI * 1.3]} />
        </mesh>
      </group>
      <group ref={grp.spot}>
        <mesh position={[0, 9, 0]} material={mats.beam}>
          <cylinderGeometry args={[0.6, 4.2, 18, 32, 1, true]} />
        </mesh>
        <mesh position={[0, 0.12, 0]} rotation={[-Math.PI / 2, 0, 0]} material={mats.pool}>
          <circleGeometry args={[4.2, 40]} />
        </mesh>
        <mesh position={[0, 18.6, 0]} material={mats.can}>
          <cylinderGeometry args={[0.9, 0.7, 1.6, 16]} />
        </mesh>
      </group>
      <spotLight ref={grp.spotLight} angle={0.32} penumbra={0.55} decay={1.2} distance={0} color="#FFF0CC" castShadow={false} />
      <group ref={grp.lights}>
        {bulbs.map(([x, y, z], i) => (
          <mesh key={i} position={[x, y, z]} material={mats.bulbs}>
            <sphereGeometry args={[0.22, 8, 6]} />
          </mesh>
        ))}
        <pointLight ref={grp.lightsPoint} position={[0, 6.5, 8]} color="#FFC861" distance={40} decay={1.4} intensity={0} />
      </group>
      <instancedMesh ref={grp.confetti} args={[confettiGeo, mats.confetti, N]} frustumCulled={false} />
    </>
  );
}
