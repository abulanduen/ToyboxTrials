/**
 * The trailer's cinematic shots. Each shot poses the rig (camera, focus, Pipwick, props, overlays)
 * for a time t in seconds since the shot began. World units are the game's: 1 = 1 cm, table top y = 0.
 */
import * as THREE from 'three';

export interface PipPose {
  visible: boolean;
  pos: THREE.Vector3;
  yaw: number;
  pitch: number;
  roll: number;
  /** Extra height of the body above `pos` (hops), in cm. */
  lift: number;
  /** Wing angle out from the body (rad): 0.12 at rest. */
  flap: number;
  /** Wings swept forward (rad). */
  spread: number;
  /** Right wing on its own (pointing): overrides `flap`/`spread` for that wing. */
  flapR?: number;
  spreadR?: number;
  squash: number;
  key: number;
  headTilt: number;
  scale: number;
  groundY?: number;
  shadow?: boolean;
}

export interface Racer { x: number; y?: number; z: number; yaw: number; hopT?: number; cheer?: number }
export interface PropsState {
  racers?: Racer[];
  startLine?: { x: number; z: number; yaw: number };
  ribbon?: { x: number; z: number; yaw: number; broken: number };
  pads?: { x: number; z: number; yaw: number; lit: number[]; wrong: number };
  arena?: { x: number; z: number };
  marble?: { x: number; y?: number; z: number; roll?: number; yaw?: number };
  confetti?: { x: number; y: number; z: number; t: number };
  spot?: { x: number; z: number; h: number; on: number };
  lights?: { x: number; z: number; yaw: number; on: number };
}

export interface Rig {
  t: number;
  cam: { pos: THREE.Vector3; look: THREE.Vector3; fov: number; roll: number };
  focus: THREE.Vector3;
  focusRange: number;
  bokeh: number;
  pip: PipPose;
  props: PropsState;
  canvasFilter: string;
  logo: { opacity: number; scale: number; x?: number; y: number };
  fade: number;
}

export interface Shot {
  duration: number;
  village?: boolean;
  update: (t: number, r: Rig) => void;
}

// ------------------------------------------------------------------------------------ helpers
export const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
export const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
export const smooth = (x: number) => { const k = clamp01(x); return k * k * (3 - 2 * k); };
export const easeOut = (x: number) => 1 - Math.pow(1 - clamp01(x), 3);
export const easeIn = (x: number) => Math.pow(clamp01(x), 3);
/** 0..1 across [a, b]. */
export const span = (t: number, a: number, b: number) => clamp01((t - a) / (b - a));
const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
const tmp = new THREE.Vector3();
export function setV(v: THREE.Vector3, a: THREE.Vector3 | [number, number, number], b?: THREE.Vector3 | [number, number, number], k = 0) {
  const A = Array.isArray(a) ? tmp.set(a[0], a[1], a[2]).clone() : a;
  if (!b) return v.copy(A);
  const B = Array.isArray(b) ? V(b[0], b[1], b[2]) : b;
  return v.copy(A).lerp(B, k);
}
/** Pip at rest at (x, y, z) facing yaw. */
export function pipRest(r: Rig, x: number, y: number, z: number, yaw: number, t: number) {
  const p = r.pip;
  p.visible = true;
  p.pos.set(x, y, z);
  p.groundY = y;
  p.yaw = yaw;
  p.pitch = 0;
  p.roll = 0;
  p.lift = 0.08 + Math.sin(t * 2.4) * 0.04;
  p.flap = 0.12 + Math.sin(t * 1.3) * 0.03;
  p.spread = 0;
  p.flapR = undefined;
  p.spreadR = undefined;
  p.squash = 1;
  p.key = t * 1.6;
  p.headTilt = 0;
  p.scale = 1.2;
  p.shadow = true;
}
/** A hop that starts at t0 and lasts d seconds, height h: returns the lift. */
export const hop = (t: number, t0: number, d = 0.32, h = 0.7) => (t >= t0 && t <= t0 + d ? Math.sin(((t - t0) / d) * Math.PI) * h : 0);
/** Face from (x, z) towards (tx, tz). */
export const faceTo = (x: number, z: number, tx: number, tz: number) => Math.atan2(tx - x, tz - z);

function reset(r: Rig) {
  r.props = {};
  r.canvasFilter = '';
  r.logo.opacity = 0;
  r.logo.x = 0;
  r.fade = 0;
  r.focusRange = 38;
  r.bokeh = 4.5;
  r.cam.roll = 0;
  r.cam.fov = 50;
}

// ------------------------------------------------------------------------------------ places
import { FINGERPOST, PAVILION, SCOREBOARD } from '../../src/scene/layout';

/** The plaza spot in front of the fountain where Pip gives his speech. */
const STAGE = { x: 3, z: 9 };
/** Top of the Scoreboard (13 cm of domino frame) where Pip perches. */
const SB_TOP = SCOREBOARD.h;
/** The Pavilion's bottle-cap finial, front edge (Pavilion-local +z is out of its door). */
const PAV_F = { x: Math.sin(PAVILION.rot), z: Math.cos(PAVILION.rot) };
const CAP = { x: PAVILION.x + PAV_F.x * 0.7, y: PAVILION.h + 0.6 + 6.4 + 0.4, z: PAVILION.z + PAV_F.z * 0.7 };
/** The gates table's marble pitch (centre circle). */
const PITCH = { x: 26, z: -131 };
const MEMORY = 'sepia(0.5) saturate(0.82) brightness(1.03) contrast(1.04)';

function cam(r: Rig, from: [number, number, number], to: [number, number, number], k: number, lookFrom: [number, number, number], lookTo: [number, number, number], fov = 50) {
  setV(r.cam.pos, from, to, k);
  setV(r.cam.look, lookFrom, lookTo, k);
  r.cam.fov = fov;
}
const chest = (r: Rig, dy = 2.6) => r.focus.set(r.pip.pos.x, r.pip.pos.y + dy, r.pip.pos.z);

export const SHOTS: Record<string, Shot> = {
  // ---------------------------------------------------------------- 1. The Playroom (0:00–0:10)
  room: {
    duration: 4.2,
    update(t, r) {
      reset(r);
      pipRest(r, 7, 0, 15, Math.PI + 0.5, t);
      const k = smooth(t / 4.6);
      cam(r, [-80, 88, 238], [-17, 19, 47], k, [0, -12, -24], [2, 3, 0], lerp(46, 40, k));
      r.focus.set(0, 2, -2);
      r.focusRange = lerp(320, 70, k);
      r.fade = 1 - smooth(t / 0.8);
    },
  },
  perch: {
    duration: 1.4,
    update(t, r) {
      reset(r);
      pipRest(r, SCOREBOARD.x, SB_TOP, SCOREBOARD.z + 0.2, 0.15, t);
      r.pip.pitch = 0.18; // looking down over the plaza
      const k = smooth(t / 1.8);
      cam(r, [-3.6, SB_TOP + 4.6, SCOREBOARD.z - 7.5], [-2.6, SB_TOP + 4.0, SCOREBOARD.z - 6.2], k, [2, 0.5, 12], [2, 0.5, 11], 44);
      r.focus.set(2, 1, 10);
      r.focusRange = 46;
    },
  },
  andme: {
    duration: 2.0,
    update(t, r) {
      reset(r);
      const cx = lerp(4.2, 2.8, smooth(t / 2.4));
      const cz = lerp(SCOREBOARD.z + 9, SCOREBOARD.z + 6.6, smooth(t / 2.4));
      pipRest(r, SCOREBOARD.x, SB_TOP, SCOREBOARD.z + 0.2, 0, t);
      const look = faceTo(SCOREBOARD.x, SCOREBOARD.z, cx, cz);
      const turn = smooth(span(t, 0.25, 0.55));
      r.pip.yaw = lerp(-0.75, look, turn);
      r.pip.pitch = lerp(0.22, -0.04, turn);
      r.pip.lift += hop(t, 0.5, 0.3, 0.55);
      r.pip.flap = 0.12 + hop(t, 0.5, 0.3, 0.6);
      cam(r, [cx, SB_TOP + 2.9, cz], [cx, SB_TOP + 2.6, cz], 0, [SCOREBOARD.x, SB_TOP + 2.3, SCOREBOARD.z], [SCOREBOARD.x, SB_TOP + 2.3, SCOREBOARD.z], 36);
      chest(r);
      r.focusRange = 16;
    },
  },
  // ---------------------------------------------------------------- 2. Meet Pip (0:10–0:24)
  heroic: {
    duration: 7.0,
    update(t, r) {
      reset(r);
      const k = smooth(t / 7.4);
      cam(r, [6.2, 0.7, 19.5], [5.0, 0.9, 16.6], k, [3, 3.4, 9], [3, 3.4, 9], lerp(32, 29, k));
      r.cam.roll = 0.05;
      pipRest(r, STAGE.x, 0, STAGE.z, faceTo(STAGE.x, STAGE.z, r.cam.pos.x, r.cam.pos.z), t);
      const p = r.pip;
      // the spotlight clunks on, splutters once
      const on = t < 0.08 ? 0 : t < 0.14 ? 1 : t < 0.2 ? 0.25 : 1;
      r.props.spot = { x: STAGE.x, z: STAGE.z, h: 18.6, on };
      // chest out, wings up: the legend arrives
      p.squash = 1 + 0.12 * easeOut(span(t, 0.3, 0.9));
      p.flap = lerp(0.12, 1.15, easeOut(span(t, 0.35, 0.8))) + 0.05 * Math.sin(t * 9);
      p.spread = 0.25 * easeOut(span(t, 0.35, 0.8));
      p.key = t * 4.5;
      p.lift += hop(t, 1.9, 0.45, 1.0) + hop(t, 3.6, 0.5, 1.3);
      p.flap += hop(t, 3.6, 0.5, 0.5) * Math.sin(t * 40);
      p.yaw += 0.45 * Math.sin(Math.PI * span(t, 3.4, 4.8)); // a heroic profile
      p.pitch = 0.12 * smooth(span(t, 5.3, 5.8)); // "sounds impressive, right?" leaning in
      if (t > 5.3) p.flap = lerp(p.flap, 0.7, smooth(span(t, 5.3, 5.7)));
      chest(r, 2.8);
      r.focusRange = 26;
      r.bokeh = 5;
    },
  },
  awkward: {
    duration: 5.0,
    update(t, r) {
      reset(r);
      const k = smooth(t / 5.4);
      cam(r, [4.5, 2.65, 15.3], [4.0, 2.55, 14.3], k, [3, 2.7, 9], [3, 2.7, 9], 30);
      pipRest(r, STAGE.x, 0, STAGE.z, faceTo(STAGE.x, STAGE.z, r.cam.pos.x, r.cam.pos.z), t);
      const p = r.pip;
      // the spotlight runs down
      const on = t < 0.05 ? 1 : t < 0.12 ? 0.3 : t < 0.2 ? 0.8 : t < 0.3 ? 0.1 : t < 0.36 ? 0.5 : Math.max(0, 0.5 - (t - 0.36) * 2);
      r.props.spot = { x: STAGE.x, z: STAGE.z, h: 18.6, on };
      // frozen mid-pose, then the air goes out of him
      const d = smooth(span(t, 1.0, 2.0));
      p.squash = lerp(1.12, 0.95, d);
      p.flap = lerp(1.15, 0.1, d);
      p.spread = lerp(0.25, 0, d);
      p.lift = t < 1.0 ? 0.08 : p.lift;
      p.key = 4.5 + Math.min(t, 1.2) * 0.8;
      const base = p.yaw;
      p.yaw = base - 0.55 * Math.sin(Math.PI * span(t, 2.0, 2.6)) + 0.5 * Math.sin(Math.PI * span(t, 2.6, 3.2));
      p.pitch = 0.1 * smooth(span(t, 3.3, 3.6));
      const shrug = Math.sin(Math.PI * span(t, 3.6, 4.1));
      p.flap += shrug * 0.45;
      p.lift += shrug * 0.15;
      chest(r, 2.6);
      r.focusRange = 14;
    },
  },
  // ---------------------------------------------------------------- 3. Pip's confession (0:24–0:37)
  board: {
    duration: 2.0,
    update(t, r) {
      reset(r);
      const walk = easeOut(span(t, 0, 1.2));
      const z = lerp(SCOREBOARD.z + 9.5, SCOREBOARD.z + 6.4, walk);
      pipRest(r, 1.4, 0, z, Math.PI, t);
      const p = r.pip;
      p.roll = t < 1.2 ? Math.sin(t * 14) * 0.1 : 0; // a waddle
      p.lift = t < 1.2 ? Math.abs(Math.sin(t * 14)) * 0.2 : p.lift;
      p.pitch = -0.28 * smooth(span(t, 1.1, 1.5)); // looking up at the board
      const k = smooth(t / 2.2);
      cam(r, [5.4, 1.5, SCOREBOARD.z + 16], [4.2, 1.8, SCOREBOARD.z + 13.5], k, [0, 7.5, SCOREBOARD.z], [0, 7.8, SCOREBOARD.z], 46);
      r.focus.set(0, 7, SCOREBOARD.z);
      r.focusRange = 30;
      const m = smooth(span(t, 1.6, 2.0));
      r.canvasFilter = m > 0 ? `sepia(${0.5 * m}) saturate(${1 - 0.18 * m}) brightness(${1 + 0.03 * m})` : '';
    },
  },
  race: {
    duration: 2.6,
    update(t, r) {
      reset(r);
      r.canvasFilter = MEMORY;
      const X = PITCH.x - 50;
      const Z = PITCH.z + 4;
      r.props.startLine = { x: X, z: Z, yaw: Math.PI / 2 };
      const go = 0.2;
      r.props.racers = [-5, -2.5, 2.5, 5].map((dz, i) => {
        const tt = Math.max(0, t - go - i * 0.04);
        const x = X - 1.2 + 15 * tt;
        return { x, z: Z + dz, yaw: Math.PI / 2, hopT: t > go ? ((t * 3.4 + i * 0.27) % 1) * 0.6 : 99 };
      });
      // Pip: off the line late, then trips over his own feet at 0.6 s
      const run = Math.max(0, t - 0.25);
      const fall = smooth(span(t, 0.6, 0.82));
      const slide = t < 0.6 ? 13 * run : 13 * 0.35 + 6 * Math.min(0.35, t - 0.6) - 4 * Math.pow(Math.min(0.35, t - 0.6), 2);
      pipRest(r, X - 1.2 + slide, 0, Z, Math.PI / 2, t);
      const p = r.pip;
      p.lift = t < 0.6 ? Math.abs(Math.sin(run * 16)) * 0.25 : hop(t, 0.84, 0.22, 0.25);
      p.flap = t < 0.6 ? 0.4 + Math.sin(t * 30) * 0.3 : lerp(0.4, 0.95, fall);
      p.pitch = 1.45 * fall;
      p.key = t * 6;
      const k = smooth(t / 2.8);
      cam(r, [X + 5, 2.6, Z + 17], [X + 6, 2.8, Z + 16], k, [X + 3, 1.2, Z], [X + 6, 1.2, Z], 46);
      chest(r, 1.8);
      r.focusRange = 22;
    },
  },
  notes: {
    duration: 2.8,
    update(t, r) {
      reset(r);
      r.canvasFilter = MEMORY;
      const X = PITCH.x - 40;
      const Z = PITCH.z - 1;
      const lit = [0, 0, 0, 0];
      if (t > 0.1 && t < 0.35) lit[1] = 1;
      if (t > 0.42 && t < 0.67) lit[0] = 1;
      const wrong = t > 0.86 && t < 1.7 ? 2 : -1;
      r.props.pads = { x: X, z: Z, yaw: 0, lit, wrong };
      const padX = X - 4.65 + 2 * 3.1; // the blue pad
      pipRest(r, padX, 0, Z + 2.6, Math.PI, t);
      const p = r.pip;
      // watches the sequence (head follows), pecks the wrong pad, jumps back, scratches his cap
      p.yaw = Math.PI + (t < 0.4 ? 0.3 : t < 0.7 ? 0.55 : 0);
      const peck = Math.sin(Math.PI * span(t, 0.72, 0.9));
      p.pitch = 0.7 * peck;
      p.pos.z -= 0.6 * peck;
      const recoil = easeOut(span(t, 0.9, 1.15));
      p.pos.z += 1.2 * recoil;
      p.lift += hop(t, 0.9, 0.28, 0.6);
      p.squash = 1 - 0.08 * Math.sin(Math.PI * span(t, 0.88, 1.1));
      const scratch = span(t, 1.5, 2.6);
      p.flapR = scratch > 0 && scratch < 1 ? 1.9 + Math.sin(t * 24) * 0.15 : undefined;
      p.spreadR = scratch > 0 && scratch < 1 ? 0.9 : undefined;
      p.yaw = lerp(p.yaw, faceTo(p.pos.x, p.pos.z, r.cam.pos.x, r.cam.pos.z), smooth(span(t, 1.4, 1.8)));
      p.roll = 0.18 * smooth(span(t, 1.6, 2.0));
      const k = smooth(t / 3);
      cam(r, [X + 5.5, 4.6, Z - 7.5], [X + 4.6, 4.2, Z - 6.8], k, [X + 1.4, 1.1, Z + 1.6], [X + 1.4, 1.2, Z + 1.8], 42);
      chest(r, 1.8);
      r.focusRange = 20;
    },
  },
  early: {
    duration: 2.8,
    update(t, r) {
      reset(r);
      r.canvasFilter = MEMORY;
      const RX = PITCH.x - 18; // the finish ribbon
      const Z = PITCH.z + 4;
      const broken = smooth(span(t, 0.8, 1.0));
      r.props.ribbon = { x: RX, z: Z, yaw: Math.PI / 2, broken };
      // Pip pulls up two centimetres short to celebrate…
      const arrive = easeOut(span(t, 0, 0.32));
      pipRest(r, lerp(RX - 9, RX - 2.4, arrive), 0, Z + 1.2, Math.PI / 2, t);
      const p = r.pip;
      const party = t > 0.35 && t < 1.05;
      p.yaw = lerp(Math.PI / 2, faceTo(p.pos.x, p.pos.z, r.cam.pos.x, r.cam.pos.z), smooth(span(t, 0.3, 0.5)));
      if (party) {
        p.lift += Math.abs(Math.sin((t - 0.35) * 12)) * 0.9;
        p.flap = 1.1 + Math.sin(t * 34) * 0.35;
        p.spread = 0.2;
        p.key = t * 9;
      }
      r.props.confetti = { x: p.pos.x, y: 3.5, z: p.pos.z, t: t >= 0.4 ? t - 0.4 : -1 };
      // …while somebody else wins it
      const rx = t < 0.8 ? lerp(RX - 10, RX, span(t, 0.45, 0.8)) : RX + 28 * (t - 0.8);
      r.props.racers = [{ x: rx, z: Z + 3.6, yaw: Math.PI / 2, hopT: ((t * 3.6) % 1) * 0.6 }];
      // the air goes out of him; he turns to watch it go
      const womp = smooth(span(t, 1.15, 1.7));
      if (t > 1.05) {
        p.flap = lerp(0.9, 0.08, womp);
        p.squash = lerp(1, 0.93, womp);
        p.yaw = lerp(p.yaw, Math.PI / 2, smooth(span(t, 1.0, 1.3)));
        p.pitch = 0.15 * womp;
      }
      const k = smooth(t / 3);
      cam(r, [RX + 9, 3.4, Z + 8.5], [RX + 8, 3.0, Z + 7.8], k, [RX - 3.5, 1.8, Z], [RX - 3, 1.8, Z], 42);
      chest(r, 2);
      r.focusRange = 24;
    },
  },
  ko: {
    duration: 1.8,
    update(t, r) {
      reset(r);
      r.canvasFilter = MEMORY;
      r.props.arena = { x: PITCH.x, z: PITCH.z };
      const hit = 0.8;
      const mx = t < hit ? lerp(PITCH.x - 15, PITCH.x - 2.7, t / hit) : PITCH.x - 2.7 + 5 * (t - hit);
      r.props.marble = { x: mx, z: PITCH.z, roll: 0, yaw: 0 };
      r.props.marble.roll = (mx - (PITCH.x - 15)) / 1.6;
      pipRest(r, PITCH.x, 0, PITCH.z, faceTo(PITCH.x, PITCH.z, PITCH.x + 7, PITCH.z + 12), t);
      const p = r.pip;
      // braced, fists up (wings), sees it coming too late
      p.squash = 0.96;
      p.flap = 0.5 + Math.sin(t * 8) * 0.06;
      p.yaw = lerp(p.yaw, faceTo(PITCH.x, PITCH.z, PITCH.x - 10, PITCH.z), smooth(span(t, 0.55, 0.72)));
      if (t > hit) {
        const u = t - hit;
        p.pos.x += 17 * u;
        p.pos.y = Math.max(0, 15 * u - 18 * u * u);
        p.groundY = 0;
        p.roll = -u * 13;
        p.pitch = u * 4;
        p.flap = 1.3 + Math.sin(t * 40) * 0.4;
        p.squash = 1 + 0.15 * Math.sin(Math.PI * Math.min(1, u / 0.15));
      }
      cam(r, [PITCH.x + 8, 4.2, PITCH.z + 12.5], [PITCH.x + 8.5, 4.6, PITCH.z + 12.8], smooth(t / 2), [PITCH.x - 1.5, 1.8, PITCH.z], [PITCH.x + 1.5, 2.6, PITCH.z], 44);
      r.focus.set(PITCH.x, 2, PITCH.z);
      r.focusRange = 26;
    },
  },
  sheepish: {
    duration: 1.0,
    update(t, r) {
      reset(r);
      cam(r, [4.1, 2.3, 13.7], [3.95, 2.3, 13.4], smooth(t), [3, 2.35, 9], [3, 2.35, 9], 32);
      pipRest(r, STAGE.x, 0, STAGE.z, faceTo(STAGE.x, STAGE.z, r.cam.pos.x, r.cam.pos.z) - 0.5, t);
      const p = r.pip;
      p.flap = 0.05;
      p.pitch = 0.26;
      p.squash = 0.94;
      p.roll = Math.sin(t * 3) * 0.04;
      p.key = t * 0.6;
      p.lift = 0.06;
      chest(r, 2.3);
      r.focusRange = 14;
    },
  },
  // ---------------------------------------------------------------- 4. The reveal (0:37–0:45)
  perkup: {
    duration: 2.2,
    update(t, r) {
      reset(r);
      const k = smooth(span(t, 0.2, 2.4));
      cam(r, [4.1, 2.3, 13.7], [6.2, 4.6, 19.5], k, [3, 2.4, 9], [3, 3.0, 9], lerp(32, 38, k));
      pipRest(r, STAGE.x, 0, STAGE.z, faceTo(STAGE.x, STAGE.z, r.cam.pos.x, r.cam.pos.z), t);
      const p = r.pip;
      const up = smooth(span(t, 0.15, 0.35));
      p.pitch = lerp(0.26, -0.05, up);
      p.squash = lerp(0.94, 1.08, up) + 0.06 * Math.sin(Math.PI * span(t, 0.35, 0.6));
      p.lift += hop(t, 0.2, 0.5, 1.6);
      p.flap = lerp(0.05, 0.9, up) + hop(t, 0.2, 0.5, 0.6) * Math.sin(t * 46);
      p.spread = 0.15 * up;
      p.key = t * 6;
      chest(r, 2.6);
      r.focusRange = lerp(14, 22, k);
    },
  },
  pavilion: {
    duration: 3.2,
    update(t, r) {
      reset(r);
      const hit = 2.3;
      const k = smooth(t / 3.4);
      const fx = PAV_F.x, fz = PAV_F.z;
      const base: [number, number, number] = [PAVILION.x + fx * 27, 2.6, PAVILION.z + fz * 27];
      const end: [number, number, number] = [PAVILION.x + fx * 17 + fz * 2.5, 12.5, PAVILION.z + fz * 17 - fx * 2.5];
      cam(r, base, end, k, [CAP.x, CAP.y + 1.5, CAP.z], [CAP.x, CAP.y + 2.2, CAP.z], 38);
      pipRest(r, CAP.x, CAP.y, CAP.z, PAVILION.rot, t);
      const p = r.pip;
      // lights come up on "this time…", all the way on "I'm hosting"
      const on = t < 0.9 ? 0 : t < hit ? 0.45 * smooth(span(t, 0.9, 1.5)) + 0.08 * Math.sin(t * 20) * (t < 1.5 ? 1 : 0) : 1;
      r.props.lights = { x: PAVILION.x, z: PAVILION.z, yaw: PAVILION.rot, on };
      r.props.spot = t >= hit ? { x: CAP.x, z: CAP.z, h: CAP.y + 16, on: 0.45 } : undefined;
      if (t >= hit) {
        p.lift += hop(t, hit, 0.45, 1.2);
        p.flap = 1.2 + Math.sin(t * 30) * 0.12;
        p.spread = 0.25;
        p.squash = 1.1;
        p.key = t * 8;
      } else {
        p.squash = 1 + 0.06 * smooth(span(t, 0.8, 1.6));
      }
      r.props.confetti = { x: CAP.x, y: CAP.y + 2, z: CAP.z, t: t >= hit ? t - hit : -1 };
      chest(r, 2.6);
      r.focusRange = 30;
    },
  },
  // ---------------------------------------------------------------- 5. The challenge (0:45–0:53)
  you: {
    duration: 1.9,
    update(t, r) {
      reset(r);
      const k = smooth(t / 2.2);
      cam(r, [4.6, 2.75, 16.4], [4.0, 2.75, 14.6], k, [3, 2.85, 9], [3, 2.9, 9], 30);
      pipRest(r, STAGE.x, 0, STAGE.z, 0, t);
      const p = r.pip;
      const face = faceTo(STAGE.x, STAGE.z, r.cam.pos.x, r.cam.pos.z);
      p.yaw = lerp(face + 1.45, face, smooth(span(t, 0.25, 0.6)));
      p.lift += hop(t, 0.55, 0.28, 0.45);
      // points at you with his right wing
      const point = smooth(span(t, 0.6, 0.85));
      p.flapR = lerp(0.12, 1.5, point);
      p.spreadR = lerp(0, 1.25, point);
      p.pitch = 0.08 * point;
      chest(r, 2.8);
      r.focusRange = 12;
    },
  },
  whatsay: {
    duration: 1.8,
    update(t, r) {
      reset(r);
      const k = smooth(t / 2.1);
      cam(r, [3.9, 2.95, 14.3], [3.6, 3.0, 13.3], k, [3, 3.05, 9], [3, 3.1, 9], 28);
      pipRest(r, STAGE.x, 0, STAGE.z, faceTo(STAGE.x, STAGE.z, r.cam.pos.x, r.cam.pos.z), t);
      const p = r.pip;
      const lean = smooth(span(t, 0.2, 0.6));
      p.pitch = 0.16 * lean;
      p.roll = 0.22 * lean; // head cocked: "well?"
      p.flap = 0.12 + 0.35 * lean;
      p.lift += hop(t, 1.25, 0.25, 0.35);
      chest(r, 3);
      r.focusRange = 10;
    },
  },
  // ---------------------------------------------------------------- 6. The invitation (0:53–0:59)
  finale: {
    duration: 5.5,
    update(t, r) {
      reset(r);
      const F = { x: FINGERPOST.x, y: FINGERPOST.h, z: FINGERPOST.z };
      const k = smooth(t / 5.0);
      cam(r, [F.x + 3.2, F.y + 2.6, F.z + 8.5], [F.x + 11, F.y + 14, F.z + 28], k, [F.x, F.y + 2.4, F.z], [F.x + 1, 4, F.z - 10], lerp(34, 44, k));
      pipRest(r, F.x, F.y, F.z, faceTo(F.x, F.z, r.cam.pos.x, r.cam.pos.z), t);
      const p = r.pip;
      const reveal = 2.5;
      p.lift += hop(t, reveal, 0.42, 1.1) + hop(t, reveal + 0.55, 0.32, 0.6);
      p.flap = t > reveal && t < reveal + 1 ? 1.1 + Math.sin(t * 34) * 0.3 : 0.12;
      p.key = t * 3;
      const fk = smooth(span(t, 0.6, 3.0));
      r.focus.set(lerp(F.x, F.x + 2, fk), lerp(F.y + 2.5, 4, fk), lerp(F.z, F.z - 8, fk));
      r.focusRange = lerp(14, 140, fk);
      const lo = smooth(span(t, reveal - 0.1, reveal + 0.35));
      r.logo.opacity = lo;
      r.logo.scale = t < reveal ? 0.6 : lerp(0.6, 1.0, easeOut(span(t, reveal - 0.1, reveal + 0.3))) + 0.08 * Math.sin(Math.PI * span(t, reveal + 0.15, reveal + 0.55));
      r.logo.y = -22;
      r.logo.x = 24; // right of the fingerpost: Pip (hopping on its top) stays in view
      r.props.confetti = { x: F.x, y: F.y + 3, z: F.z, t: t >= reveal ? t - reveal : -1 };
    },
  },
};
