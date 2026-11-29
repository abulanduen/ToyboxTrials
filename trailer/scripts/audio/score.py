"""The Toybox Trials trailer score, written as code.

Key: G major (Scene 1 in its relative E minor), with a chromatic, mischievous
turn for the comedy section and a final lift to A major for the invitation.

Pip's motif (original): D G F#-G B | A#-B D | C B A F# | G
  - an up-a-fourth, a cheeky neighbour turn, a leap to the top, a tumble home.
It appears slow and minor in the playroom, as the toy-trumpet fanfare, as the
wind-up strut, as the wrong-note gag, as the main theme and at the end.

Every section reads its times from the cue dict and fits its own beat grid to
the cue spacing, so the score re-renders cleanly when the edit moves.
"""
from __future__ import annotations

import numpy as np

from dsp import Track, smoothstep, mtof
from instruments import (music_box, glock, toy_bell, pizz_section, brass_section, brass, strings,
                         timpani, woodblock, temple_block, toy_snare, clock_tick, cricket_tick,
                         shimmer, riser, slide_whistle)

STEMS = ("melody", "rhythm", "accents", "pads")

# Chords: (bass root midi, intervals)
CH = {
    "G": (43, [0, 4, 7]), "D7": (38, [0, 4, 7, 10]), "D": (38, [0, 4, 7]), "C": (36, [0, 4, 7]),
    "E7": (40, [0, 4, 7, 10]), "Am": (45, [0, 3, 7]), "Am7": (45, [0, 3, 7, 10]),
    "Em": (40, [0, 3, 7]), "Cmaj7": (36, [0, 4, 7, 11]), "Eb": (39, [0, 4, 7]), "F": (41, [0, 4, 7]),
    "A": (45, [0, 4, 7]), "E": (40, [0, 4, 7]), "Bm": (47, [0, 3, 7]),
}

# Pip's motif in G, in beats: (beat, midi, length in beats). Register D5..D6.
MOTIF_A = [(0.0, 74, 0.5), (0.5, 79, 0.5), (1.0, 78, 0.25), (1.25, 79, 0.25), (1.5, 83, 1.0),
           (2.5, 82, 0.25), (2.75, 83, 0.25), (3.0, 86, 1.0),
           (4.0, 84, 0.5), (4.5, 83, 0.5), (5.0, 81, 0.5), (5.5, 78, 0.5), (6.0, 79, 1.5)]
MOTIF_A_CHORDS = [(0, "G"), (4, "D7"), (6, "G")]
# The answering phrase (C | Am7 D7)
ANSWER_B = [(0.0, 88, 0.5), (0.5, 86, 0.25), (0.75, 84, 0.25), (1.0, 83, 0.5), (1.5, 79, 0.5),
            (2.0, 76, 0.5), (2.5, 79, 0.5), (3.0, 84, 1.0),
            (4.0, 81, 0.5), (4.5, 83, 0.25), (4.75, 84, 0.25), (5.0, 86, 0.5), (5.5, 85, 0.25),
            (5.75, 86, 0.25), (6.0, 90, 1.0), (7.0, 86, 0.5), (7.5, 84, 0.5)]
ANSWER_B_CHORDS = [(0, "C"), (4, "Am7"), (6, "D7")]


def voicing(name: str, lo: int = 55, hi: int = 67, transpose: int = 0) -> list[int]:
    root, iv = CH[name]
    pcs = {(root + transpose + i) % 12 for i in iv}
    return [m for m in range(lo, hi + 1) if m % 12 in pcs]


def bass_root(name: str, transpose: int = 0) -> int:
    return CH[name][0] + transpose


def fifth(name: str, transpose: int = 0) -> int:
    r = bass_root(name, transpose)
    return r + 7 if r + 7 <= 50 else r - 5


def fit_beats(dur: float, target: float, multiple: int = 1) -> tuple[float, int]:
    nb = max(multiple, int(round(dur / target / multiple)) * multiple)
    return dur / nb, nb


class Layer:
    def __init__(self, dur):
        self.tr = {k: Track(dur) for k in STEMS}

    def __getitem__(self, k):
        return self.tr[k]


class TempoMap:
    """Piecewise-linear beat -> time map pinned to cue anchors."""

    def __init__(self, times, beats):
        self.times = np.asarray(times, float)
        self.beats = np.asarray(beats, float)

    def t(self, b):
        b = float(b)
        if b <= self.beats[0]:
            return self.times[0] + (b - self.beats[0]) * self.spb(0)
        if b >= self.beats[-1]:
            return self.times[-1] + (b - self.beats[-1]) * self.spb(len(self.beats) - 2)
        return float(np.interp(b, self.beats, self.times))

    def spb(self, seg):
        seg = int(np.clip(seg, 0, len(self.beats) - 2))
        return (self.times[seg + 1] - self.times[seg]) / (self.beats[seg + 1] - self.beats[seg])

    def dur(self, b, length):
        return self.t(b + length) - self.t(b)


def anchored_map(times, target, multiple=2):
    beats = [0]
    for a, b in zip(times[:-1], times[1:]):
        _, nb = fit_beats(b - a, target, multiple)
        beats.append(beats[-1] + nb)
    return TempoMap(times, beats), beats


# =========================================================================== the composer

class Composer:
    # global balance (linear)
    G_MB = 0.9      # music box
    G_GL = 0.55     # glockenspiel
    G_PZ = 1.25     # pizzicato
    G_BR = 0.9      # brass
    G_WD = 0.7      # wood percussion
    G_TK = 0.35     # clock ticks
    G_TI = 0.8      # timpani
    G_ST = 1.0      # strings pads
    G_BL = 0.6      # toy bells

    def __init__(self, cues: dict, seed: int = 20261129):
        self.c = cues
        self.dur = float(cues["end"])
        self.rng = np.random.default_rng(seed)
        self.main = Layer(self.dur)    # everything that plays straight
        self.pre = Layer(self.dur)     # Scene 2 up to the drop-out: gets the wind-down stop
        self.groove = Layer(self.dur)  # Scene 3 groove: gets the gag cut-outs
        self.knock = Layer(self.dur)   # Scene 3 knockout sting: faded out into the comic pause
        self.groove_cuts: list[tuple[float, float]] = []
        self.notes = []

    # ----------------------------------------------------------------- note helpers
    def mb(self, L, t, midi, vel=0.7, pan=0.15, gain=1.0, rev=0.42, stem="melody", **kw):
        L[stem].add(t, music_box(midi, vel, self.rng, **kw), gain * self.G_MB, pan, rev)

    def gl(self, L, t, midi, vel=0.6, pan=-0.2, gain=1.0, rev=0.4, stem="melody", **kw):
        L[stem].add(t, glock(midi, vel, self.rng, **kw), gain * self.G_GL, pan, rev)

    def bell(self, L, t, midi, vel=0.7, pan=0.0, gain=1.0, rev=0.5, stem="accents", length=3.0):
        L[stem].add(t, toy_bell(midi, vel, self.rng, length), gain * self.G_BL, pan, rev)

    def pz(self, L, t, midi, vel=0.7, pan=0.0, gain=1.0, rev=0.22, stem="rhythm", voices=3, spread=0.5,
           bright=1.0, length=None):
        pizz_section(L[stem], t, midi, vel, pan, gain * self.G_PZ, rev, self.rng, voices, spread, bright, length)

    def br(self, L, t, midi, dur, vel=0.8, pan=0.0, gain=1.0, rev=0.28, stem="melody", voices=2, **kw):
        brass_section(L[stem], t, midi, dur, vel, pan, gain * self.G_BR, rev, self.rng, voices, **kw)

    def st(self, L, t, midis, dur, vel=0.5, gain=1.0, rev=0.4, stem="pads", **kw):
        for m in midis:
            L[stem].add(t, strings(m, dur, vel, self.rng, **kw), gain * self.G_ST / np.sqrt(len(midis)), 0.0, rev)

    def ti(self, L, t, midi, vel=0.8, pan=-0.1, gain=1.0, rev=0.25, stem="accents", length=2.2):
        L[stem].add(t, timpani(midi, vel, self.rng, length), gain * self.G_TI, pan, rev)

    def ti_roll(self, L, t0, t1, midi, v0, v1, rate=14.0, stem="accents"):
        n = max(1, int((t1 - t0) * rate))
        for i in range(n):
            u = i / max(n - 1, 1)
            self.ti(L, t0 + i / rate + self.rng.normal(0, 0.004), midi, v0 + (v1 - v0) * u,
                    pan=-0.1 + 0.08 * (i % 2), stem=stem, length=0.9)

    def wb(self, L, t, freq=1500, vel=0.4, pan=0.3, gain=1.0, rev=0.15, stem="rhythm"):
        L[stem].add(t, woodblock(freq, vel, self.rng), gain * self.G_WD, pan, rev)

    def tb(self, L, t, freq=480, vel=0.5, pan=-0.25, gain=1.0, rev=0.15, stem="rhythm", drop=0.06):
        L[stem].add(t, temple_block(freq, vel, self.rng, drop), gain * self.G_WD, pan, rev)

    def sn(self, L, t, vel=0.4, pan=0.1, gain=1.0, rev=0.2, stem="rhythm"):
        L[stem].add(t, toy_snare(vel, self.rng), gain * self.G_WD, pan, rev)

    def tick(self, L, t, kind="tick", vel=0.5, pan=0.0, gain=1.0, rev=0.2, stem="rhythm"):
        L[stem].add(t, clock_tick(kind, vel, self.rng), gain * self.G_TK, pan, rev)

    def roll_wood(self, L, t0, t1, r0, r1, v0, v1, stem="rhythm", snare=False):
        t = t0
        i = 0
        while t < t1:
            u = (t - t0) / (t1 - t0)
            v = v0 + (v1 - v0) * u ** 1.5
            if snare:
                self.sn(L, t, v, pan=0.1 * (1 if i % 2 else -1), stem=stem)
            else:
                self.wb(L, t, 1350 + 150 * (i % 2), v, pan=0.25 * (1 if i % 2 else -1), stem=stem)
            t += 1.0 / (r0 + (r1 - r0) * u)
            i += 1

    def shim(self, L, t, dur, vel=0.5, stem="accents", rev=0.35):
        L[stem].add(t, shimmer(dur, self.rng, vel), 1.0, 0.0, rev)

    # ----------------------------------------------------------------- the score
    def compose(self):
        self.scene1()
        self.scene2()
        self.scene3()
        self.scene4()
        self.scene5_6()
        return self

    # Scene 1 ------------------------------------------------------------------
    def scene1(self):
        c, L = self.c, self.main
        t0, t1, tp = c["scene1_playroom_start"], c["scene2_meet_pip_start"], c["scene1_pulse_start"]
        dur = t1 - t0
        best = None
        for n in range(2, 9):
            Lb = dur / n
            if not (1.9 <= Lb <= 3.2):
                continue
            err = abs((tp - t0) / Lb - round((tp - t0) / Lb))
            score = err + 0.05 * abs(Lb - 2.5)
            if best is None or score < best[0]:
                best = (score, n, Lb)
        _, nbars, bar = best if best else (0, 4, dur / 4)
        beat = bar / 3.0
        pulse_bar = int(round((tp - t0) / bar))
        self.s1_beat = beat

        # chords per bar, anchored so the last bar resolves into Scene 2
        prog = ["Em", "Em", "Cmaj7", "Am"]
        prog = (["Em"] * max(0, nbars - 4) + prog)[-nbars:]
        # clockwork: a soft tick-tock on every beat, fading in from near-silence
        for k in range(nbars * 3):
            t = t0 + k * beat
            amp = 0.25 + 0.75 * smoothstep((t - t0) / (bar * 1.5))
            self.tick(L, t + 0.02, "tick" if k % 2 == 0 else "tock", 0.55 * amp, pan=0.35 if k % 2 == 0 else -0.35)
            if t >= tp - 1e-6:  # little gear chatter on the off-beats once the toys move
                self.tick(L, t + beat / 2, "tock", 0.18, pan=0.1, gain=0.7)

        # the music-box melody (Pip's motif, slow and in minor), anchored to the end
        mel = [(0, 1, 83, 0.55), (0, 2, 88, 0.6),
               (1, 0, 87, 0.5), (1, 0.5, 88, 0.55), (1, 1, 91, 0.7),
               (2, 0, 90, 0.6), (2, 1, 88, 0.55), (2, 2, 83, 0.5),
               (3, 0, 84, 0.55), (3, 1, 81, 0.5), (3, 2, 78, 0.55)]
        low = [(0, 0, [64, 71]), (1, 0, [64, 71]), (2, 0, [60, 67]), (3, 0, [57, 64]), (3, 2, [62])]
        off = nbars - 4
        for b, bt, m, v in mel:
            if b + off < 0:
                continue
            t = t0 + (b + off) * bar + bt * beat
            fade_in = 0.55 + 0.45 * smoothstep((t - t0) / max(tp - t0, 0.1))
            self.mb(L, t + self.rng.normal(0, 0.006), m, v * 0.85, pan=0.2, rev=0.55, gain=0.5 * fade_in)
        for b, bt, ms in low:
            if b + off < 0:
                continue
            for m in ms:
                self.mb(L, t0 + (b + off) * bar + bt * beat, m, 0.3, pan=-0.25, rev=0.5, gain=0.22,
                        length=bar * 0.9, damp=bar * 0.8)
        # a breath of low strings underneath (kept below the voice band)
        pads = {"Em": [40, 47], "Cmaj7": [36, 43], "Am": [45, 52]}
        for i, ch in enumerate(prog):
            ts = t0 + i * bar + (0.4 if i == 0 else 0.0)
            self.st(L, ts, pads[ch], bar - (0.4 if i == 0 else 0.0) + 0.1, (0.26 if i == 0 else 0.34 + 0.08 * i), attack=(1.8 if i == 0 else 0.8),
                    release=0.8, cutoff=900)
        self.st(L, t0 + (nbars - 1) * bar + 2 * beat, [38, 45], beat, 0.42, attack=0.2, release=0.5, cutoff=900)

        # the light pulse: tiny toys start competing
        for i in range(pulse_bar, nbars):
            ch = prog[i]
            tb = t0 + i * bar
            root = bass_root(ch) if ch != "Am" else 45
            self.pz(L, tb, root, 0.55 + 0.1 * (i - pulse_bar), pan=-0.1, voices=2)
            for k in (1, 2):
                for m in voicing(ch, 59, 67):
                    self.pz(L, tb + k * beat, m, 0.22, pan=0.25, voices=1, length=0.3, gain=0.6)
            self.tb(L, tb, 430, 0.3, pan=-0.3)
            for k in range(1, 6):
                self.wb(L, tb + k * beat / 2, 1700, 0.13 + 0.05 * (k % 2), pan=0.35)
            if i == nbars - 1:
                self.pz(L, tb + 2 * beat, 38, 0.5, pan=-0.1, voices=2)
        tps = t0 + pulse_bar * bar
        for k, m in enumerate([88, 91, 95, 100]):
            self.gl(L, tps + k * 0.07, m, 0.3 - 0.04 * k, pan=-0.4 + 0.25 * k, gain=0.8)

    # Scene 2 ------------------------------------------------------------------
    def scene2(self):
        c, P = self.c, self.pre
        t0, hit, fend, drop = c["scene2_meet_pip_start"], c["scene2_fanfare_hit"], c["scene2_fanfare_end"], c["scene2_dropout"]

        # --- "Meet Pip": a bright ding, then a roll into the spotlight
        b, nb = fit_beats(hit - t0, 0.5)
        self.bell(P, t0, 79, 0.55, pan=0.1)
        self.bell(P, t0 + 0.02, 86, 0.4, pan=0.3)
        self.gl(P, t0, 91, 0.45)
        self.pz(P, t0, 43, 0.7, pan=-0.1)
        self.pz(P, t0 + (nb // 2) * b, 38, 0.6, pan=-0.1)
        self.st(P, t0, [43, 50, 59], (hit - t0) * 0.55, 0.32, attack=0.4, release=0.4, cutoff=1500)
        roll0 = max(t0, hit - 1.0)
        self.roll_wood(P, roll0, hit - 0.03, 16, 30, 0.08, 0.6, stem="accents", snare=True)
        self.ti_roll(P, roll0, hit - 0.03, 38, 0.08, 0.45, 12)
        self.st(P, hit - 1.15, [50, 54, 57, 60], 1.15, 0.65, swell=True, release=0.3, cutoff=3000, stem="accents")

        # --- the heroic mini-fanfare (11 beats, always fitted to hit -> fanfare_end)
        bf = (fend - hit) / 11.0
        self.fan_beat = bf
        T = lambda d: hit + d * bf
        D = lambda d: d * bf
        lead = [(0.0, [67, 71, 74, 79], 0.85, 1.0),
                (1.0, [74], 0.28, 0.7), (1.333, [74], 0.28, 0.75), (1.667, [74], 0.28, 0.8),
                (2.0, [79], 0.95, 0.95), (3.0, [78], 0.45, 0.85), (3.5, [79], 0.45, 0.85),
                (4.0, [83], 1.4, 0.95), (5.5, [82], 0.22, 0.8), (5.75, [83], 0.22, 0.85),
                (6.0, [86], 1.9, 1.0),
                (8.0, [75, 79, 82], 0.92, 0.95), (9.0, [77, 81, 84], 0.92, 0.97),
                (10.0, [67, 71, 74, 79, 83, 86], 1.0, 1.0)]
        for d, ms, ln, v in lead:
            for m in ms:
                self.br(P, T(d), m, D(ln), v, pan=0.05, gain=1.0 / np.sqrt(len(ms)) * 1.45, bright=1.1)
        low = [(0.0, [55, 59], 0.85), (2.0, [55, 59, 62], 1.9), (4.0, [54, 57, 62], 1.9),
               (6.0, [55, 59, 62], 1.9), (8.0, [51, 55, 58], 0.92), (9.0, [53, 57, 60], 0.92),
               (10.0, [55, 59, 62], 1.0)]
        for d, ms, ln in low:
            for m in ms:
                self.br(P, T(d), m - 12, D(ln), 0.6, pan=-0.3, gain=0.5 / np.sqrt(len(ms)), stem="accents",
                        bright=0.7, vibrato=0.4)
        for d, m, v in [(0, 43, 1.0), (2, 38, 0.7), (4, 43, 0.8), (6, 43, 1.0), (8, 39, 0.85), (9, 41, 0.9), (10, 43, 1.0)]:
            self.ti(P, T(d), m, v)
        self.ti_roll(P, T(4.5), T(5.9), 38, 0.2, 0.7, 14)
        self.ti_roll(P, T(10.3), T(11.0), 43, 0.25, 0.55, 14)
        for m in (79, 83, 86):
            self.gl(P, T(0), m, 0.7, stem="accents")
        self.bell(P, T(0), 79, 0.8)
        self.gl(P, T(6), 86, 0.7, stem="accents")
        self.gl(P, T(6), 91, 0.5, stem="accents")
        for m in (79, 83, 86, 91):
            self.gl(P, T(10), m, 0.75, stem="accents")
        self.bell(P, T(10), 79, 0.85)
        self.bell(P, T(10), 86, 0.6, pan=0.3)
        self.shim(P, T(0), 2.0, 0.6)
        self.shim(P, T(10), 2.4, 0.7)
        for k, m in enumerate([79, 83, 86, 91, 95, 98]):  # sparkle up into the spotlight
            self.gl(P, T(0) + 0.03 + k * 0.035, m, 0.45, pan=-0.5 + 0.2 * k, stem="accents", gain=0.7)
        for d, chord, ln in [(0, [55, 59, 62, 67], 4), (4, [54, 57, 62, 66], 2), (6, [55, 59, 62, 67], 2),
                             (8, [51, 55, 58, 63], 1), (9, [53, 57, 60, 65], 1), (10, [55, 59, 62, 67], 1)]:
            self.st(P, T(d), chord, D(ln), 0.55, attack=0.06, release=0.5, cutoff=4000)
        for d, m in [(0, 43), (2, 43), (4, 38), (6, 43), (8, 39), (9, 41), (10, 43)]:
            self.pz(P, T(d), m, 0.8, pan=-0.15)
        for d in (1, 3, 5, 7):
            self.sn(P, T(d), 0.4)
            self.wb(P, T(d + 0.5), 1500, 0.18)

        # --- the champion's strut (continues past the drop-out: that tail feeds the wind-down)
        S = lambda d: fend + d * bf
        nstrut = int(np.ceil((drop - fend) / bf)) + 4
        for k in range(nstrut):
            self.pz(P, S(k), 43 if k % 2 == 0 else 50, 0.7, pan=-0.15, voices=2)
            for m in voicing("G", 59, 67):
                self.pz(P, S(k + 0.5), m, 0.3, pan=0.25, voices=1, length=0.25)
            self.tb(P, S(k), 640 if k % 2 else 440, 0.4)
            self.wb(P, S(k + 0.5), 1600, 0.15)
        for d, m, ln in MOTIF_A:
            self.mb(P, S(d), m + 12, 0.75, pan=0.15)
            if ln >= 1.0:
                self.gl(P, S(d), m + 12, 0.35)

    # Scene 3 ------------------------------------------------------------------
    def scene3(self):
        c, L, G = self.c, self.main, self.groove
        t0, tpause, ttip = c["scene3_confession_start"], c["scene3_pause_start"], c["scene2_tiptoe_start"]
        g1, g2, g3, g4 = (c["scene3_gag_stumble_bonk"], c["scene3_gag_sour_note"],
                          c["scene3_gag_early_celebration"], c["scene3_gag_knockout_boing"])
        womp = g3 + c.get("scene3_gag_early_celebration_womp_offset", 0.5)
        b, nb = fit_beats(tpause - t0, 0.5, 4)
        self.groove_beat = b

        # --- hesitant tiptoe (anchored to land on the groove's first downbeat)
        tip = [(0, 59, 0.45), (1, 60, 0.4), (2, 61, 0.5), (2.5, 62, 0.55), (3.5, 64, 0.45), (4, 63, 0.42), (4.5, 62, 0.5)]
        for d, m, v in tip:
            t = t0 - (5 - d) * b
            if t < ttip - 1e-6:
                continue
            self.pz(L, t, m, v, pan=-0.25 + 0.1 * (d % 2), stem="melody", voices=2, spread=0.3, bright=0.6,
                    length=0.35, gain=0.8)
            if d in (0, 1, 2):
                self.tb(L, t + 0.01, 900, 0.12, pan=0.3)

        # --- the comedy groove (G | E7 | Am | D7), cut out for each gag
        prog = ["G", "E7", "Am", "D7"]
        approach = {"G": 41, "E7": 44, "Am": 39, "D7": 42}  # chromatic approach to the next root
        answers = {"G": [(2.5, 83), (3.0, 82), (3.25, 83), (3.5, 86)],
                   "E7": [(2.5, 80), (3.0, 83), (3.5, 86)],
                   "Am": [(2.5, 84), (3.0, 83), (3.5, 81)],
                   "D7": [(2.5, 78), (3.0, 81), (3.25, 84), (3.5, 86)]}
        T = lambda k: t0 + k * b
        for bar in range(nb // 4):
            ch = prog[bar % 4]
            k0 = bar * 4
            self.pz(G, T(k0), bass_root(ch), 0.8, pan=-0.15)
            self.pz(G, T(k0 + 2), fifth(ch), 0.62, pan=-0.15)
            self.pz(G, T(k0 + 3.5), approach[ch], 0.48, pan=-0.15, voices=2)
            for k in (1, 3):
                for m in voicing(ch, 55, 67):
                    self.pz(G, T(k0 + k), m, 0.32, pan=0.3, voices=1, length=0.22, gain=0.7)
            for k in range(4):
                self.tb(G, T(k0 + k), 700 if k % 2 else 470, 0.36 if k % 2 else 0.3, pan=0.25 if k % 2 else -0.25)
                self.wb(G, T(k0 + k + 0.5), 1550, 0.13 + 0.03 * self.rng.random(), pan=0.4)
            if bar % 2 == 1:
                self.wb(G, T(k0 + 3.75), 1550, 0.1, pan=0.4)
            for d, m in answers[ch]:
                self.mb(G, T(k0 + d), m, 0.45, pan=0.2, rev=0.38, gain=0.75)
        # groove stops for each gag (comic stop-time)
        self.groove_cuts = [(g1 - 0.05, g1 + 0.55), (g2 - 0.04, g2 + 0.6),
                            (g3 - 0.04, womp + 0.85), (g4 - 0.04, tpause + 10.0)]

        # --- gag 1: stumble at the race start (trip-trip-BONK, dizzy stars)
        A = "accents"
        for i, m in enumerate([67, 66, 65]):
            self.pz(L, g1 - 0.16 + i * 0.055, m, 0.5, pan=0.2, stem=A, voices=1, length=0.2)
        self.tb(L, g1, 250, 1.0, pan=0.0, stem=A, drop=0.28, gain=1.3)
        self.ti(L, g1, 36, 0.55, length=0.8)
        self.pz(L, g1, 43, 0.55, stem=A, voices=2)
        self.pz(L, g1, 44, 0.5, stem=A, voices=2)
        for i, m in enumerate([100, 97, 100, 97, 100]):
            self.gl(L, g1 + 0.18 + i * 0.11, m, 0.32 - 0.05 * i, pan=-0.4 + 0.2 * i, stem=A, gain=0.7)

        # --- gag 2: the wrong note (motif lead-in, then a sour, sagging tine)
        for rel, m in [(-1.5, 86), (-1.0, 91), (-0.5, 90), (-0.25, 91)]:  # D G F#-G ... (B expected)
            self.mb(L, g2 + rel * b, m, 0.6, stem=A)
        sag = lambda t: -75.0 * smoothstep(t / 0.9)
        self.mb(L, g2, 95 - 0.45, 0.85, stem=A, bend_cents=sag, pan=0.1)
        self.mb(L, g2, 94 + 0.2, 0.75, stem=A, bend_cents=sag, pan=0.25)
        self.pz(L, g2 + 0.38, 38, 0.45, stem=A, voices=2)

        # --- gag 3: celebrating too early (flourish ... womp)
        for i, m in enumerate([79, 83, 86, 91, 95]):
            self.gl(L, g3 + i * 0.055, m, 0.55, pan=-0.3 + 0.15 * i, stem=A)
            self.mb(L, g3 + i * 0.055, m, 0.5, stem=A, pan=0.2, damp=womp - g3 - i * 0.055)
        hold = max(0.1, womp - (g3 + 0.26) - 0.02)
        for m in (67, 71, 74, 79):
            self.br(L, g3 + 0.26, m, hold, 0.95, stem=A, gain=0.55, release=0.03, bright=1.2)
        self.ti(L, g3 + 0.26, 43, 0.6)
        self.sn(L, g3 + 0.26, 0.5, stem=A)
        wah = lambda t: 1.0 - smoothstep(t / 0.75)
        self.br(L, womp, 46, 0.78, 0.95, stem=A, glide_to=40.5, glide_start=0.1, wah=wah, vibrato=0.5,
                bright=0.8, gain=1.1, release=0.15)
        self.pz(L, womp, 34, 0.6, stem=A, voices=2)

        # --- gag 4: knocked out of the arena (thwack, slide-whistle away, distant plink).
        # Rendered in its own layer that is faded out (reverb included) into the pause.
        K = self.knock
        self.ti(K, g4, 43, 0.75, length=1.0)
        self.tb(K, g4, 380, 0.8, stem=A, drop=0.1)
        up = lambda t: 72 + 26 * smoothstep(t / 0.55) - 2.5 * smoothstep((t - 0.55) / 0.15)
        K[A].add(g4 + 0.03, slide_whistle(up, 0.72, 0.7, self.rng), 1.0, 0.25, 0.4)
        self.gl(K, g4 + 0.8, 103, 0.18, pan=0.7, stem=A, gain=0.6, length=0.5)
        self.knock_fade = (tpause - 0.2, tpause + 0.08)
        # --- the held comedic pause: one tiny cricket-like tick
        tr = c["scene4_reveal_start"]
        L[A].add(tpause + 0.45 * (tr - tpause), cricket_tick(0.35, self.rng), 0.22, 0.5, 0.25)

    # Scene 4 ------------------------------------------------------------------
    def scene4(self):
        c, L = self.c, self.main
        t0, hit = c["scene4_reveal_start"], c["scene4_hosting_hit"]
        b, nb = fit_beats(hit - t0, 0.45, 2)
        T = lambda k: t0 + k * b
        groups = nb // 2
        names = ["D", "Em", "F#m", "G"]
        tops = {"D": [74, 81, 86, 81], "Em": [76, 83, 88, 83], "F#m": [78, 85, 90, 85], "G": [79, 86, 91, 86]}
        seq = (["D"] * max(0, groups - 5) + names)[-(groups - 1):] if groups > 1 else []
        for gi, name in enumerate(seq):
            k0 = gi * 2
            u = gi / max(groups - 1, 1)
            for j, m in enumerate(tops[name]):
                self.mb(L, T(k0 + j * 0.5), m, 0.45 + 0.3 * u, pan=0.2 - 0.1 * (j % 2), rev=0.35)
            self.gl(L, T(k0), tops[name][2], 0.3 + 0.35 * u)
            self.ti(L, T(k0), 38, 0.3 + 0.4 * u)
        # last group: a 16th-note run up to the hit
        kl = (groups - 1) * 2
        for j, m in enumerate([74, 78, 81, 84, 86, 90, 93, 96]):
            self.mb(L, T(kl + j * 0.25), m, 0.6 + 0.04 * j, pan=-0.2 + 0.06 * j, rev=0.3)
            if j % 2 == 0:
                self.gl(L, T(kl + j * 0.25), m, 0.4 + 0.05 * j)
        self.ti_roll(L, T(kl), hit - 0.03, 38, 0.3, 0.8, 16)
        # D pedal in the pizzicato, eighths, growing
        for k in range(nb * 2):
            u = k / (nb * 2)
            self.pz(L, T(k * 0.5), 38 if k % 2 == 0 else 50, 0.35 + 0.45 * u, pan=-0.15, voices=2)
        # winding clockwork ticks, then a wooden roll that speeds up
        for k in range(int(nb * 2)):
            self.tick(L, T(k * 0.5), "tick" if k % 2 == 0 else "tock", 0.35, pan=0.3 * (1 if k % 2 else -1))
        self.roll_wood(L, T(max(0, nb - 4)), hit - 0.02, 8, 26, 0.12, 0.6)
        self.roll_wood(L, T(max(0, nb - 2)), hit - 0.02, 18, 30, 0.1, 0.55, snare=True)
        self.st(L, t0, [38, 45], (hit - t0) * 0.5, 0.35, attack=0.8, release=0.5, cutoff=1200)
        self.st(L, T(max(0, nb - 4)), [50, 54, 57, 60], hit - T(max(0, nb - 4)), 0.7, swell=True,
                release=0.2, cutoff=3500, stem="accents")
        L["accents"].add(hit - 1.6, riser(1.6, self.rng, 0.55), 1.0, 0.0, 0.2)
        for i in range(3):  # brass pick-up triplet
            self.br(L, hit - b + i * b / 3, 74, b / 3 * 0.8, 0.75 + 0.05 * i, gain=0.7)
        # THE HIT: "I'm hosting"
        self.big_hit(hit, "G")

    def big_hit(self, t, chord, transpose=0, vel=1.0):
        L = self.main
        A = "accents"
        root = CH[chord][0] + transpose
        stab = [root + 12, root + 16, root + 19, root + 24, root + 28, root + 31]
        for m in stab:
            self.br(L, t, m, 0.42, 1.0 * vel, stem=A, gain=0.55, bright=1.2)
        self.ti(L, t, root, 1.0 * vel, length=2.5)
        self.pz(L, t, root - 12, 0.9, stem=A, voices=2)
        self.pz(L, t, root, 0.9, stem=A, voices=3)
        self.bell(L, t, root + 36, 0.8 * vel)
        self.bell(L, t, root + 43, 0.6 * vel, pan=0.3)
        for m in (root + 48, root + 52, root + 55):
            self.gl(L, t, m, 0.6 * vel, stem=A)
        self.shim(L, t, 2.2, 0.75 * vel)
        self.tb(L, t, 420, 0.7, stem=A)

    # Scenes 5 + 6 ---------------------------------------------------------------
    def scene5_6(self):
        c, L = self.c, self.main
        hit, ch5, acc, lift = (c["scene4_hosting_hit"], c["scene5_challenge_start"],
                               c["scene5_including_you_accent"], c["scene6_invitation_lift"])
        title, button, end = c["scene6_title_hit"], c["scene6_button_note"], c["end"]
        tm, beats = anchored_map([hit, ch5, acc, lift, title, button], 0.445, 2)
        nA, nB, nC, nL, nF = np.diff(beats)
        bA, bB, bC, bL = beats[0], beats[1], beats[2], beats[3]
        bT, bBtn = beats[4], beats[5]
        T = tm.t

        def lead(phrase, start, nbeats, transpose=0, vel=0.7, glock_long=True, brass_dbl=False, anchor_end=False):
            shift = (nbeats - phrase[-1][0] - phrase[-1][2]) if anchor_end else 0
            for d, m, ln in phrase:
                bpos = start + d + shift
                if bpos < start - 1e-6 or bpos >= start + nbeats - 1e-6:
                    continue
                t = T(bpos)
                self.mb(L, t, m + 12 + transpose, vel, pan=0.12, rev=0.36, gain=0.8)
                if glock_long and ln >= 0.75:
                    self.gl(L, t, m + 12 + transpose, 0.35, pan=-0.25)
                if brass_dbl:
                    self.br(L, t, m + transpose, tm.dur(bpos, ln) * 0.92, 0.75, gain=0.45, pan=-0.05)

        def chords_for(chart, start, nbeats):
            out = []
            for i, (d, name) in enumerate(chart):
                if d >= nbeats:
                    break
                nxt = chart[i + 1][0] if i + 1 < len(chart) else nbeats
                out.append((start + d, name, min(nxt, nbeats) - d))
            return out

        def groove(start, nbeats, chart, transpose=0, level=1.0, bass_octaves=True, chords=True, drive=False,
                   pad_vel=0.3, brass_stabs=False, timp=True):
            for b0, name, ln in chords_for(chart, start, nbeats):
                self.st(L, T(b0), [m for m in voicing(name, 50, 62, transpose)], tm.dur(b0, ln), pad_vel * level,
                        attack=0.08, release=0.35, cutoff=2500)
                if brass_stabs:
                    for m in voicing(name, 62, 72, transpose)[:3]:
                        self.br(L, T(b0), m, tm.dur(b0, 0.3), 0.7, stem="accents", gain=0.45 * level, release=0.06)
            for k in range(int(nbeats)):
                bk = start + k
                name = [n for b0, n, ln in chords_for(chart, start, nbeats) if b0 <= bk][-1]
                root = bass_root(name, transpose)
                bass = root if k % 2 == 0 else fifth(name, transpose)
                self.pz(L, T(bk), bass, 0.8 * level, pan=-0.15)
                if bass_octaves:
                    self.pz(L, T(bk + 0.5), bass + 12, 0.45 * level, pan=-0.05, voices=2)
                if chords and k % 2 == 1:
                    for m in voicing(name, 55, 67, transpose):
                        self.pz(L, T(bk), m, 0.32 * level, pan=0.3, voices=1, length=0.22, gain=0.75)
                self.tb(L, T(bk), 690 if k % 2 else 460, (0.42 if k % 2 else 0.36) * level,
                        pan=0.25 if k % 2 else -0.25)
                if k % 2 == 1:
                    self.sn(L, T(bk), 0.33 * level)
                self.wb(L, T(bk + 0.5), 1550, (0.16 + 0.03 * self.rng.random()) * level, pan=0.4)
                if drive:
                    for s in (0.25, 0.75):
                        self.tick(L, T(bk + s), "tick", 0.3 * level, pan=0.2)
                if timp and k % 4 == 0:
                    self.ti(L, T(bk), root, 0.5 * level, stem="rhythm", length=1.2)
                    self.gl(L, T(bk), voicing(name, 88, 100, transpose)[-1], 0.3 * level, stem="accents")

        # --- 5a: the main theme bursts in (G)
        lead(MOTIF_A, bA, nA, vel=0.72)
        groove(bA, nA, MOTIF_A_CHORDS)
        # --- 5b: the challenge: answer phrase, fuller, then a stop-time fill into the accent
        nB_phrase = min(8, nB - 2) if nB >= 4 else nB
        lead(ANSWER_B, bB, nB_phrase, vel=0.72)
        groove(bB, nB_phrase, ANSWER_B_CHORDS, drive=True, pad_vel=0.4, brass_stabs=True)
        for k in range(int(nB - nB_phrase)):  # fill
            bk = bB + nB_phrase + k
            self.pz(L, T(bk), 38, 0.85, pan=-0.15)
            self.pz(L, T(bk), 50, 0.6, pan=0.1)
            self.tb(L, T(bk), 460, 0.5)
            self.br(L, T(bk), 62, tm.dur(bk, 0.25), 0.75, stem="accents", gain=0.5, release=0.05)
            self.br(L, T(bk), 66, tm.dur(bk, 0.25), 0.75, stem="accents", gain=0.5, release=0.05)
        if nB - nB_phrase >= 1:
            self.roll_wood(L, T(bA + nA + nB - 1), T(bC) - 0.02, 16, 30, 0.15, 0.6, snare=True)
        # --- 5c: "Including you": a dramatic flat-six stab, then pull back under the line
        A = "accents"
        for m in (63, 67, 70, 75, 79):
            self.br(L, T(bC), m, tm.dur(bC, 0.9), 1.0, stem=A, gain=0.55, bright=1.2)
        self.ti(L, T(bC), 39, 1.0, length=2.4)
        self.pz(L, T(bC), 27, 0.9, stem=A, voices=2)
        self.pz(L, T(bC), 39, 0.9, stem=A, voices=2)
        self.bell(L, T(bC), 87, 0.7)
        self.shim(L, T(bC), 1.6, 0.6)
        self.st(L, T(bC), [51, 58, 63, 67], tm.dur(bC, 1.5), 0.6, attack=0.03, release=0.6, cutoff=3500, stem=A)
        chartC = [(0, "G"), (4, "C"), (6, "E7")] if nC >= 8 else [(0, "G"), (max(0, nC - 2), "E7")]
        groove(bC + 1, nC - 1, [(max(0, d - 1), n) for d, n in chartC], level=0.85, bass_octaves=False,
               chords=True, pad_vel=0.25, timp=False)
        for j, m in enumerate([76, 80, 83, 86]):  # glock pick-up into the lift
            self.gl(L, T(bL - 2 + j * 0.5), m + 12, 0.35 + 0.08 * j)
            self.mb(L, T(bL - 2 + j * 0.5), m + 12, 0.4 + 0.08 * j)

        # --- 6a: the lift: Pip's motif in A, landing its last note on the title hit
        lead(MOTIF_A[:-1], bL, nL, transpose=2, vel=0.8, brass_dbl=True, anchor_end=False)
        groove(bL, nL, [(0, "G"), (4, "D7")], transpose=2, level=1.05, drive=True, pad_vel=0.45, brass_stabs=True)
        self.ti(L, T(bL), 45, 0.85)
        self.bell(L, T(bL), 81, 0.6)
        self.shim(L, T(bL), 1.4, 0.45)
        L[A].add(T(bT) - 1.3, riser(1.3, self.rng, 0.6), 1.0, 0.0, 0.2)
        self.roll_wood(L, T(bT - 1), T(bT) - 0.02, 18, 30, 0.15, 0.65, snare=True)

        # --- 6b: TITLE HIT: bright bell chord (A add9)
        tt = T(bT)
        self.mb(L, tt, 81 + 12, 0.85, pan=0.1)
        self.br(L, tt, 81, 0.9, 0.9, gain=0.5)
        for m in (81, 85, 88, 93):
            self.bell(L, tt, m, 0.75, pan=(m - 87) / 12)
        for m in (93, 95, 97, 100, 105):
            self.gl(L, tt + 0.005 * (m - 93), m, 0.55, stem=A, pan=(m - 99) / 10)
        for m in (57, 61, 64, 69):
            self.br(L, tt, m, 0.6, 0.95, stem=A, gain=0.5, bright=1.2)
        self.ti(L, tt, 45, 1.0, length=2.4)
        self.pz(L, tt, 33, 0.9, stem=A, voices=2)
        self.pz(L, tt, 45, 0.9, stem=A, voices=3)
        self.shim(L, tt, 2.6, 0.85)
        self.st(L, tt, [45, 52, 57, 61, 64], max(0.3, T(bBtn) - tt - 0.1), 0.45, attack=0.05, release=0.4,
                cutoff=3000)
        # --- 6c: closing flourish (the motif's opening once more, softly), run up to the button
        fl = [(0.5, 76 + 2, 0.5), (1.0, 79 + 2, 0.5), (1.5, 78 + 2, 0.25), (1.75, 79 + 2, 0.25), (2.0, 83 + 2, 0.75)]
        for d, m, ln in fl:
            if d < nF - 1.5:
                self.mb(L, T(bT + d), m + 12, 0.55, pan=0.15)
                if ln >= 0.75:
                    self.gl(L, T(bT + d), m + 12, 0.3)
        for k in range(int(nF)):
            self.pz(L, T(bT + k), 45 if k % 2 == 0 else 52, 0.5, pan=-0.15, voices=2)
            self.tb(L, T(bT + k), 690 if k % 2 else 460, 0.3)
        run = [69, 73, 76, 81, 85, 88, 93]
        r0 = T(bBtn) - 0.36
        for j, m in enumerate(run):
            tj = r0 + j * 0.05
            self.pz(L, tj, m - 12, 0.55, stem="melody", voices=1, length=0.25, pan=-0.4 + 0.13 * j)
            self.gl(L, tj, m + 12, 0.38 + 0.04 * j, pan=-0.4 + 0.13 * j)
        # --- 6d: the button
        tb = T(bBtn)
        for m in (45, 57, 64, 69, 73):
            self.pz(L, tb, m, 0.95, stem=A, voices=2, length=0.6)
        for m in (69, 73, 76, 81):
            self.br(L, tb, m, 0.16, 1.0, stem=A, gain=0.5, release=0.05, bright=1.2)
        self.ti(L, tb, 45, 0.95, length=1.4)
        self.wb(L, tb, 1450, 0.7, stem=A, pan=0.2)
        self.tb(L, tb, 470, 0.7, stem=A)
        self.gl(L, tb, 105, 0.55, stem=A)
        self.bell(L, tb, 93, 0.55)
        self.mb(L, tb, 93, 0.7, pan=0.1)
        self.shim(L, tb, 0.9, 0.4)
        self.tempo_info = {"main_theme_beats": [int(x) for x in beats],
                           "main_theme_bpm": [round(60.0 / tm.spb(i), 1) for i in range(len(beats) - 1)]}
