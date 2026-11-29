"""Original synthesised sound effects for the Toybox Trials trailer.

Each design function returns (stereo signal (2, N), hit_offset_seconds): the hit
offset is the moment inside the file that should line up with the picture cue
(e.g. the 'bonk' inside stumble_bonk), so the track builder can place it exactly.
No recordings or samples are used: clicks, tines, membranes, air and squeaks are
all modal / additive / filtered-noise models.
"""
from __future__ import annotations

import numpy as np

from dsp import (SR, n_samples, fade, smoothstep, resonator_bank, bandpass, highpass, lowpass,
                 phase_from_freq, stft_shaped_noise, pan_gains, make_ir, convolve_stereo, mtof)
from instruments import music_box, glock, toy_bell, temple_block, brass, woodblock, clock_tick

TWO_PI = 2 * np.pi


def _t(n):
    return np.arange(n) / SR


class Canvas:
    """A stereo scratch buffer for building one effect."""

    def __init__(self, dur):
        self.x = np.zeros((2, n_samples(dur)))

    def add(self, t, sig, gain=1.0, pan=0.0):
        if sig.ndim == 1:
            gl, gr = pan_gains(pan)
            sig = np.stack([sig * gl, sig * gr])
        s = n_samples(t)
        if s >= self.x.shape[1]:
            return
        L = min(sig.shape[1], self.x.shape[1] - s)
        self.x[:, s:s + L] += sig[:, :L] * gain


def metal_click(rng, f=2900, vel=1.0, dur=0.03):
    n = n_samples(dur)
    j = 1 + rng.normal(0, 0.03)
    out = resonator_bank(n, [(f * j, 1.0, 0.004), (f * 1.62 * j, 0.7, 0.003), (f * 2.37 * j, 0.5, 0.002),
                             (f * 0.55 * j, 0.35, 0.007)])
    m = n_samples(0.0008)
    out[:m] += highpass(rng.standard_normal(m), 3000) * 0.8
    return fade(out * vel, 0.0001, 0.004)


def noise_burst(rng, dur, lo, hi, decay):
    n = n_samples(dur)
    return bandpass(rng.standard_normal(n), lo, hi) * np.exp(-_t(n) / decay)


def room(x, rng, mix=0.12, rt=0.45):
    ir = make_ir(rt, rt * 1.6, rng, predelay=0.004, damp_hz=7000)
    wet = convolve_stereo(np.pad(x, ((0, 0), (0, ir.shape[1]))), ir)
    y = np.pad(x, ((0, 0), (0, ir.shape[1]))) + wet * mix
    # trim the silent tail
    a = np.abs(y).max(axis=0)
    last = np.nonzero(a > 1e-4 * a.max())[0][-1] + n_samples(0.02)
    return fade(y[:, :last], 0.0, 0.02)


# ------------------------------------------------------------------------------ designs

def wind_up(rng):
    """A clockwork key being wound: 7 ratchet turns, spring tension rising."""
    C = Canvas(2.8)
    t = 0.05
    for turn in range(7):
        clicks = 6
        for k in range(clicks):
            tc = t + k * 0.034 + rng.normal(0, 0.002)
            v = 0.7 + 0.3 * rng.random()
            C.add(tc, metal_click(rng, 2600 + 120 * turn, v), 0.8, -0.15 + 0.05 * k)
            # spring 'zing' that climbs with the tension
            n = n_samples(0.05)
            fz = 820 + 95 * turn + 15 * k
            z = resonator_bank(n, [(fz, 0.25, 0.018), (fz * 2.01, 0.1, 0.01)])
            C.add(tc, z, 0.6, 0.1)
        # key body thunk at the end of each turn (re-grip)
        C.add(t + clicks * 0.034, resonator_bank(n_samples(0.06), [(310, 0.5, 0.015), (720, 0.25, 0.01)]), 0.7, 0.0)
        t += clicks * 0.034 + 0.12 + 0.02 * rng.random()
    return room(C.x, rng, 0.1), 0.05


def wind_down(rng):
    """The spring running down: clicks slowing and dropping, then a slack clunk."""
    C = Canvas(1.2)
    t = 0.0
    k = 0
    while t < 0.75:
        u = t / 0.75
        C.add(t, metal_click(rng, 2900 - 1400 * u, 0.9 - 0.4 * u), 0.8, 0.2 - 0.4 * u)
        t += 0.016 + 0.11 * u ** 1.6
        k += 1
    n = n_samples(0.5)
    tt = _t(n)
    spr = np.sin(phase_from_freq(420 * np.exp(-tt * 2.5))) * np.exp(-tt / 0.12) * 0.4
    C.add(0.0, spr * smoothstep(tt / 0.01), 0.6, 0.0)
    C.add(0.8, resonator_bank(n_samples(0.15), [(180, 0.8, 0.03), (410, 0.4, 0.02), (1300, 0.2, 0.008)]), 0.8, 0.0)
    return room(C.x, rng, 0.1), 0.0


def clockwork_tick(rng):
    """Two seconds of loopable clockwork: tick-tock at 4 Hz with a faint gear whirr."""
    dur = 2.0
    C = Canvas(dur)
    for i in range(8):
        C.add(i * 0.25 + 0.005, clock_tick("tick" if i % 2 == 0 else "tock", 0.9, rng), 1.0, 0.25 if i % 2 == 0 else -0.25)
        C.add(i * 0.25 + 0.075, metal_click(rng, 5200, 0.12), 1.0, 0.0)
    n = n_samples(dur)
    tt = _t(n)
    whirr = bandpass(rng.standard_normal(n), 1800, 5000) * (0.5 + 0.5 * np.sin(TWO_PI * 32 * tt) ** 2) * 0.012
    C.x += np.stack([whirr, whirr[::-1]])
    return C.x, 0.0


def spotlight_on(rng):
    """A clunky toy spotlight switch (ka-CHUNK) and its warm buzzing hum with a flicker."""
    dur = 2.4
    C = Canvas(dur)
    C.add(0.0, metal_click(rng, 2200, 0.6), 0.6, -0.1)
    n = n_samples(0.25)
    tt = _t(n)
    thump = np.sin(phase_from_freq(130 * (1 + 0.5 * np.exp(-tt / 0.01)))) * np.exp(-tt / 0.05)
    clank = resonator_bank(n, [(820, 0.6, 0.06), (1930, 0.4, 0.05), (3120, 0.3, 0.04), (4700, 0.15, 0.02)])
    hitn = noise_burst(rng, 0.25, 500, 6000, 0.01)
    C.add(0.05, thump * 0.9 + clank * 0.6 + hitn * 0.5, 1.0, 0.0)
    # hum: 100 Hz buzz with odd-rich harmonics, flickering on
    n = n_samples(dur - 0.06)
    tt = _t(n)
    hum = np.zeros(n)
    for h in range(1, 26):
        hum += np.sin(TWO_PI * 100 * h * tt + rng.uniform(0, 6.28)) * (1.0 if h % 2 else 0.55) / h ** 0.9
    hum = bandpass(hum, 90, 5000)
    flick = np.ones(n)
    for a, b in [(0.02, 0.06), (0.11, 0.13), (0.19, 0.24)]:
        flick *= 1 - 0.85 * ((tt > a) & (tt < b))
    flick = np.convolve(flick, np.ones(96) / 96, mode="same")
    env = smoothstep(tt / 0.02) * (1 - 0.6 * smoothstep((tt - 0.3) / 0.5)) * (1 - smoothstep((tt - (dur - 0.8)) / 0.7))
    sizzle = highpass(rng.standard_normal(n), 6000) * (rng.random(n) < 0.004) * 0.6
    C.add(0.06, (hum * 0.09 + sizzle * 0.2) * flick * env, 1.0, 0.05)
    return room(C.x, rng, 0.12), 0.05


def stumble_bonk(rng):
    """Trip-trip (tiny scuffing feet), a hollow plastic BONK, and dizzy little stars."""
    C = Canvas(1.5)
    for i, tt in enumerate([0.0, 0.07, 0.125]):
        tap = resonator_bank(n_samples(0.03), [(2100 + 300 * i, 0.6, 0.006), (3400, 0.4, 0.004), (700, 0.4, 0.008)])
        C.add(tt, tap, 0.6, -0.2 + 0.15 * i)
    scrape = noise_burst(rng, 0.12, 1500, 6000, 0.05) * smoothstep(_t(n_samples(0.12)) / 0.02)
    C.add(0.13, scrape, 0.25, 0.1)
    n = n_samples(0.4)
    tt = _t(n)
    f = 520 * (0.78 + 0.22 * np.exp(-tt / 0.03))
    bonk = sum(a * np.exp(-tt / d) * np.sin(phase_from_freq(f * r)) for r, a, d in
               [(1.0, 1.0, 0.11), (1.58, 0.4, 0.06), (2.43, 0.2, 0.03), (0.5, 0.35, 0.05)])
    bonk = bonk + noise_burst(rng, 0.4, 300, 4000, 0.006) * 0.6
    C.add(0.25, bonk * smoothstep(tt / 0.001), 1.0, 0.0)
    for i, m in enumerate([100, 97, 100, 97, 100, 97]):
        g = glock(m, 0.5, rng, length=0.4)
        C.add(0.42 + i * 0.1, g * (1 + 0.3 * np.sin(TWO_PI * 9 * _t(g.size))), 0.45 * (1 - i / 7), -0.5 + 0.2 * i)
    return room(C.x, rng, 0.12), 0.25


def sour_note(rng):
    """A music-box tine that plays the wrong note and sags out of tune."""
    C = Canvas(2.0)
    sag = lambda t: -80.0 * smoothstep(t / 1.0)
    C.add(0.0, music_box(95 - 0.42, 0.9, rng, length=1.9, bend_cents=sag), 1.0, -0.1)
    C.add(0.0, music_box(94 + 0.22, 0.8, rng, length=1.9, bend_cents=sag), 0.9, 0.15)
    C.add(0.0, metal_click(rng, 1800, 0.5), 0.4, 0.0)  # clunk of the comb
    # a dull 'plunk' from the mechanism a moment later
    C.add(0.32, music_box(70.3, 0.5, rng, length=0.7, damp=0.15), 0.6, 0.0)
    return room(C.x, rng, 0.15), 0.0


def deflate_womp(rng):
    """A toy balloon deflating with a squeal, then a rubbery low 'womp'."""
    C = Canvas(1.8)
    n = n_samples(0.6)
    tt = _t(n)
    f = (950 - 620 * smoothstep(tt / 0.6)) * (1 + 0.06 * np.sin(TWO_PI * 26 * tt))
    ph = phase_from_freq(f)
    squeal = (np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)) * (0.6 + 0.4 * np.sin(TWO_PI * 26 * tt + 1))
    env = smoothstep(tt / 0.03) * (1 - smoothstep((tt - 0.42) / 0.18))
    air = bandpass(rng.standard_normal(n), 900, 5000) * 0.35
    C.add(0.0, (squeal * 0.4 + air) * env, 0.8, 0.2)
    n = n_samples(0.9)
    tt = _t(n)
    fw = 110 * np.exp(-tt * 1.1)
    w = np.sin(phase_from_freq(fw)) + 0.4 * np.sin(2 * phase_from_freq(fw))
    wenv = smoothstep(tt / 0.02) * np.exp(-tt / 0.28)
    rub = lowpass(rng.standard_normal(n), 600) * np.exp(-tt / 0.05) * 0.4
    C.add(0.45, (w * 0.8 + rub) * wenv, 1.0, 0.0)
    # muted 'wah' toy trombone on top of the thud
    wah = lambda t: 1.0 - smoothstep(t / 0.6)
    C.add(0.45, brass(43, 0.6, 0.9, rng, glide_to=37, glide_start=0.05, wah=wah, vibrato=0.3, bright=0.7), 2.2, 0.0)
    return room(C.x, rng, 0.12), 0.45


def boing_wobble(rng):
    """A spring doorstop 'boi-oi-oi-oing' with a wobble that slows down."""
    dur = 1.7
    n = n_samples(dur)
    tt = _t(n)
    rate = 15.0 - 8.0 * smoothstep(tt / 1.4)
    wob = 0.32 * np.exp(-tt * 2.2) * np.sin(TWO_PI * np.cumsum(rate) / SR)
    rise = 0.7 + 0.5 * smoothstep(tt / 0.06)
    f = 190 * rise * (1 + wob)
    ph = phase_from_freq(f)
    tone = np.zeros(n)
    for h in range(1, 14):
        tone += np.sin(h * ph) / h * (1 + 1.2 * np.exp(-((190 * h - 1100) / 500) ** 2))
    tone = tone + 0.6 * np.concatenate([np.zeros(n_samples(0.004)), tone[:-n_samples(0.004)]])  # spring comb
    env = smoothstep(tt / 0.004) * np.exp(-tt / 0.5)
    thwack = noise_burst(rng, 0.05, 800, 7000, 0.006)
    C = Canvas(dur)
    C.add(0.0, tone * env * 0.25, 1.0, 0.0)
    C.add(0.0, thwack, 0.7, 0.0)
    C.add(0.0, resonator_bank(n_samples(0.2), [(2200, 0.4, 0.05), (3300, 0.25, 0.04)]), 0.5, 0.2)
    return room(C.x, rng, 0.1), 0.0


def whoosh(rng):
    """Air rushing past: a band of noise sweeping up then away, panning L to R."""
    dur, peak = 1.2, 0.8
    def shape(t, f):
        u = t / dur
        c = 300 + 2600 * np.exp(-((t - peak) / 0.25) ** 2) + 500 * u
        bw = 0.55
        return np.exp(-((np.log(np.maximum(f, 20)) - np.log(c)) / bw) ** 2)
    a = stft_shaped_noise(dur, shape, rng)
    n = a.size
    tt = _t(n)
    env = np.where(tt < peak, (tt / peak) ** 2.5, np.exp(-(tt - peak) / 0.12))
    sig = a * env
    p = np.clip((tt - 0.2) / 0.9, 0, 1) * 2 - 1
    out = np.stack([sig * np.cos((p + 1) * np.pi / 4), sig * np.sin((p + 1) * np.pi / 4)])
    rum = lowpass(rng.standard_normal(n), 180) * env * 0.4
    out += rum
    return fade(out, 0.01, 0.05), peak


def title_hit(rng):
    """Logo hit: a reverse swell into a soft sub thump, a toy-box lid clack,
    bright bell cluster and a long sparkle tail."""
    dur, hit = 3.4, 0.35
    C = Canvas(dur)
    pre = n_samples(hit)
    tt = _t(pre)
    sw = bandpass(rng.standard_normal(pre), 2000, 12000) * (tt / hit) ** 3
    C.add(0.0, np.stack([sw, bandpass(rng.standard_normal(pre), 2000, 12000) * (tt / hit) ** 3]), 0.35)
    n = n_samples(1.0)
    t2 = _t(n)
    sub = np.sin(phase_from_freq(55 * (1 + 0.6 * np.exp(-t2 / 0.04)))) * np.exp(-t2 / 0.35)
    C.add(hit, sub * smoothstep(t2 / 0.003), 0.8, 0.0)
    C.add(hit, temple_block(560, 0.9, rng, drop=0.08), 0.8, 0.0)
    C.add(hit, woodblock(1300, 0.6, rng), 0.5, 0.2)
    for m, p in [(93, -0.4), (97, 0.3), (100, -0.1), (105, 0.45), (95, 0.1)]:
        C.add(hit + rng.uniform(0, 0.01), toy_bell(m, 0.7, rng, length=2.8), 0.5, p)
    n = n_samples(2.8)
    t3 = _t(n)
    sp = np.stack([bandpass(rng.standard_normal(n), 6000, 15000), bandpass(rng.standard_normal(n), 6000, 15000)])
    sp *= np.exp(-t3 / 0.7) * (0.6 + 0.4 * (rng.random(n) < 0.03)) * smoothstep(t3 / 0.005)
    C.add(hit, sp, 0.12)
    return room(C.x, rng, 0.18, 0.9), hit


def crowd_toys_cheer(rng):
    """A tiny tin-toy crowd: rubber squeaks, tin clicks, little bells, kazoo toots,
    clockwork whirrs. No voices."""
    dur = 2.8
    C = Canvas(dur)
    penta = [72, 74, 76, 79, 81, 84, 86, 88, 91]
    for i in range(95):
        t0 = rng.uniform(0, 2.2) ** 1.3 / 2.2 ** 0.3
        dens = np.exp(-max(0, t0 - 1.1) / 0.5)
        if rng.random() > dens:
            continue
        p = rng.uniform(-0.9, 0.9)
        kind = rng.random()
        if kind < 0.4:  # rubber squeak, upward chirp
            ln = rng.uniform(0.05, 0.13)
            n = n_samples(ln)
            tt = _t(n)
            f0 = rng.uniform(1100, 2400)
            f = f0 * (1 + rng.uniform(0.2, 0.6) * smoothstep(tt / ln)) * (1 + 0.02 * np.sin(TWO_PI * 40 * tt))
            ph = phase_from_freq(f)
            s = (np.sin(ph) + 0.3 * np.sin(2 * ph)) * np.sin(np.pi * tt / ln) ** 1.5
            C.add(t0, s, 0.16, p)
        elif kind < 0.65:  # tin click
            C.add(t0, metal_click(rng, rng.uniform(2500, 4500), 0.6), 0.25, p)
        elif kind < 0.8:  # little bell
            C.add(t0, glock(rng.choice(penta) + 12, 0.4, rng, length=0.5), 0.3, p)
        elif kind < 0.93:  # kazoo toot
            ln = rng.uniform(0.08, 0.16)
            C.add(t0, brass(rng.choice(penta), ln, 0.6, rng, vibrato=0.0, release=0.03, bright=1.3), 0.35, p)
        else:  # clockwork whirr
            for k in range(6):
                C.add(t0 + k * 0.018, metal_click(rng, 3800, 0.35), 0.2, p)
    return room(C.x, rng, 0.15, 0.6), 0.0


def wing_flap(rng):
    """Little tin wings: air puffs with a metallic flutter, slowing down."""
    C = Canvas(1.2)
    t = 0.0
    for i in range(7):
        n = n_samples(0.09)
        tt = _t(n)
        puff = bandpass(rng.standard_normal(n), 350, 2200) * np.sin(np.pi * np.clip(tt / 0.07, 0, 1)) ** 2
        tin = resonator_bank(n, [(2300 * (1 + rng.normal(0, 0.02)), 0.5, 0.02), (3700, 0.35, 0.015),
                                 (5150, 0.25, 0.01)])
        C.add(t, puff * 0.6 + tin * 0.35, 0.9 - 0.06 * i, 0.25 if i % 2 else -0.25)
        t += 0.105 + 0.012 * i
    return room(C.x, rng, 0.1), 0.0


def tiny_footsteps(rng):
    """Tiny plastic feet pattering across a tabletop."""
    C = Canvas(2.0)
    t = 0.0
    for i in range(9):
        n = n_samples(0.04)
        k = 1 + (0.06 if i % 2 else -0.04) + rng.normal(0, 0.02)
        tap = resonator_bank(n, [(1800 * k, 0.6, 0.009), (3100 * k, 0.4, 0.006), (4400 * k, 0.25, 0.004),
                                 (620 * k, 0.5, 0.012)])
        tap[:n_samples(0.001)] += highpass(rng.standard_normal(n_samples(0.001)), 2000) * 0.4
        C.add(t, tap, 0.6 + 0.2 * rng.random(), 0.2 if i % 2 else -0.2)
        if i == 5:  # a squeaky joint
            C.add(t + 0.03, metal_click(rng, 5200, 0.2), 0.4, 0.0)
        t += 0.17 + rng.normal(0, 0.02)
    return room(C.x, rng, 0.1), 0.0


def pop_confetti(rng):
    """A party-popper pop and a shower of paper confetti."""
    C = Canvas(2.6)
    n = n_samples(0.2)
    tt = _t(n)
    crack = highpass(rng.standard_normal(n), 1500) * np.exp(-tt / 0.004)
    thump = np.sin(phase_from_freq(120 * (1 + np.exp(-tt / 0.01)))) * np.exp(-tt / 0.03)
    tube = resonator_bank(n, [(720, 0.5, 0.025), (1650, 0.25, 0.012)])
    C.add(0.0, crack * 0.9 + thump * 0.7 + tube, 1.0, 0.0)
    for i in range(420):
        t0 = 0.03 + rng.exponential(0.55)
        if t0 > 2.3:
            continue
        ln = rng.uniform(0.002, 0.01)
        g = bandpass(rng.standard_normal(n_samples(0.012)), 2500, 9000) * np.exp(-_t(n_samples(0.012)) / ln)
        C.add(t0, g, 0.05 * np.exp(-t0 / 1.0), rng.uniform(-0.9, 0.9))
    for i in range(5):
        C.add(0.1 + rng.uniform(0, 1.0), glock(rng.choice([100, 103, 105, 107]), 0.25, rng, length=0.5), 0.2,
              rng.uniform(-0.7, 0.7))
    return room(C.x, rng, 0.12), 0.0


DESIGNS = {
    "wind_up": wind_up,
    "wind_down": wind_down,
    "clockwork_tick": clockwork_tick,
    "spotlight_on": spotlight_on,
    "stumble_bonk": stumble_bonk,
    "sour_note": sour_note,
    "deflate_womp": deflate_womp,
    "boing_wobble": boing_wobble,
    "whoosh": whoosh,
    "title_hit": title_hit,
    "crowd_toys_cheer": crowd_toys_cheer,
    "wing_flap": wing_flap,
    "tiny_footsteps": tiny_footsteps,
    "pop_confetti": pop_confetti,
}


def render_all(seed: int = 4242) -> dict:
    """Render every effect, peak-normalised to -3 dBFS. Returns name -> (signal, hit_offset)."""
    out = {}
    for i, (name, fn) in enumerate(DESIGNS.items()):
        rng = np.random.default_rng(seed + 101 * i)
        x, hit = fn(rng)
        x = x - x.mean(axis=1, keepdims=True)
        x = fade(x, 0.0005, 0.01)
        pk = np.max(np.abs(x)) + 1e-12
        out[name] = (x * (10 ** (-3 / 20) / pk), hit)
    return out


# Where each effect goes on sfx_track.wav: (name, cue key or number, offset s, gain dB, pan shift)
def placements(c: dict):
    womp = c["scene3_gag_early_celebration"] + c.get("scene3_gag_early_celebration_womp_offset", 0.5)
    return [
        ("tiny_footsteps", c["scene1_pulse_start"] - 0.1, -9.0),
        ("wing_flap", c["scene2_meet_pip_start"] + 0.15, -7.0),
        ("spotlight_on", c["scene2_fanfare_hit"], -5.0),
        ("wind_down", c["scene2_dropout"], -4.0),
        ("tiny_footsteps", c["scene2_tiptoe_start"] + 0.05, -13.0),
        ("stumble_bonk", c["scene3_gag_stumble_bonk"], -4.0),
        ("sour_note", c["scene3_gag_sour_note"], -7.0),
        ("deflate_womp", womp, -4.0),
        ("boing_wobble", c["scene3_gag_knockout_boing"], -4.0),
        ("wind_up", c["scene4_reveal_start"] + 0.1, -7.0),
        ("pop_confetti", c["scene4_hosting_hit"], -4.0),
        ("crowd_toys_cheer", c["scene4_hosting_hit"] + 0.1, -9.0),
        ("whoosh", c["scene5_challenge_start"], -10.0),
        ("wing_flap", c["scene6_invitation_lift"] + 0.05, -10.0),
        ("whoosh", c["scene6_title_hit"], -8.0),
        ("title_hit", c["scene6_title_hit"], -4.0),
        ("crowd_toys_cheer", c["scene6_button_note"] + 0.05, -14.0),
    ]
