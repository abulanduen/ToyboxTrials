"""Synthesised instruments for the Toybox Trials trailer score.

All voices are additive / modal models built from scratch (no samples):
music-box tines, glockenspiel and toy bells, pizzicato strings, toy trumpet
(synth brass), string pads, timpani-like toy drum, woodblock, temple blocks,
a toy snare on wood, clockwork ticks and a cricket-like chirp.

Every function returns a mono float64 array unless noted. Randomness always
comes from an explicit numpy Generator so renders are deterministic.
"""
from __future__ import annotations

import numpy as np

from dsp import SR, mtof, n_samples, fade, smoothstep, phase_from_freq, resonator_bank, lowpass, highpass, bandpass

TWO_PI = 2 * np.pi


def _t(n):
    return np.arange(n) / SR


# --------------------------------------------------------------------------- music box

def music_box(midi: float, vel: float = 0.8, rng=None, length: float | None = None,
              bend_cents=None, damp: float | None = None) -> np.ndarray:
    """A plucked steel tine: strong fundamental, inharmonic cantilever modes that
    die fast, a soft pluck tick and a +3 cent twin for a gentle shimmer.
    bend_cents: optional callable t -> cents (for the sour-note gag).
    damp: optional time (s) at which the tine is damped (stopped)."""
    rng = rng or np.random.default_rng(1)
    f0 = mtof(midi)
    T = float(np.clip(2.4 * (880.0 / f0) ** 0.55, 0.55, 4.0))
    dur = length if length is not None else min(T * 1.7, 4.5)
    n = n_samples(dur)
    t = _t(n)
    cents = bend_cents(t) if bend_cents is not None else 0.0
    ratio = 2.0 ** (np.asarray(cents) / 1200.0)
    partials = [  # ratio, amp, decay factor
        (1.0, 1.0, 1.0),
        (1.0 * 2 ** (3 / 1200), 0.32, 0.8),
        (2.0, 0.05 + 0.04 * vel, 0.32),
        (5.93, 0.26 + 0.2 * vel, 0.11),
        (9.7, 0.05 * vel, 0.05),
        (14.6, 0.03 * vel, 0.025),
    ]
    out = np.zeros(n)
    for r, a, k in partials:
        f = f0 * r * ratio
        if np.max(f) > SR * 0.45:
            continue
        ph = phase_from_freq(np.broadcast_to(f, (n,)), phase0=rng.uniform(0, TWO_PI))
        out += a * np.exp(-t / (T * k)) * np.sin(ph)
    # pluck: the comb tooth leaving the pin
    m = n_samples(0.004)
    click = rng.standard_normal(m) * np.exp(-np.arange(m) / (m / 4))
    click = highpass(click, 2500)
    out[:m] += click * 0.18 * vel
    env = smoothstep(t / 0.0015)
    if damp is not None and damp < dur:
        env *= np.where(t < damp, 1.0, np.exp(-(t - damp) / 0.03))
    return fade(out * env * vel * 0.5, 0.0005, 0.05)


# --------------------------------------------------------------------------- glockenspiel / toy bells

def glock(midi: float, vel: float = 0.8, rng=None, length: float | None = None) -> np.ndarray:
    rng = rng or np.random.default_rng(2)
    f0 = mtof(midi)
    T = float(np.clip(1.6 * (1200.0 / f0) ** 0.35, 0.4, 2.6))
    dur = length if length is not None else min(T * 1.6, 3.5)
    n = n_samples(dur)
    t = _t(n)
    modes = [(f0, 1.0, T), (f0 * 2.756, 0.28 * (0.6 + vel * 0.5), T * 0.28),
             (f0 * 5.404, 0.12 * vel, T * 0.1), (f0 * 8.933, 0.05 * vel, T * 0.05),
             (f0 * 1.002, 0.25, T * 0.9)]
    out = resonator_bank(n, [(f, a, d, rng.uniform(0, TWO_PI)) for f, a, d in modes])
    m = n_samples(0.003)
    hitn = rng.standard_normal(m) * np.exp(-np.arange(m) / (m / 5))
    out[:m] += lowpass(hitn, 7000) * 0.25 * vel
    return fade(out * vel * 0.45 * smoothstep(t / 0.0008), 0.0003, 0.05)


def toy_bell(midi: float, vel: float = 0.8, rng=None, length: float = 3.0) -> np.ndarray:
    """A small bright hand-bell (for chord hits and the title)."""
    rng = rng or np.random.default_rng(3)
    f0 = mtof(midi)
    n = n_samples(length)
    t = _t(n)
    T = float(np.clip(2.2 * (1000.0 / f0) ** 0.3, 0.6, 3.0))
    modes = [(f0 * 0.5, 0.25, T * 1.2), (f0, 1.0, T), (f0 * 1.19, 0.35, T * 0.6),
             (f0 * 1.5, 0.3, T * 0.5), (f0 * 2.0, 0.45, T * 0.45), (f0 * 2.51, 0.2, T * 0.25),
             (f0 * 3.01, 0.15, T * 0.18), (f0 * 4.1, 0.08, T * 0.1)]
    out = resonator_bank(n, [(f, a, d, rng.uniform(0, TWO_PI)) for f, a, d in modes])
    # slow shimmer from a split mode pair
    out += 0.3 * np.exp(-t / T) * np.sin(TWO_PI * f0 * 1.0035 * t)
    return fade(out * vel * 0.3 * smoothstep(t / 0.001), 0.0003, 0.2)


# --------------------------------------------------------------------------- pizzicato strings

def pizz(midi: float, vel: float = 0.8, rng=None, bright: float = 1.0, length: float | None = None,
         bend_cents=None) -> np.ndarray:
    """A plucked bowed-string: harmonic series with a pluck-position comb,
    faster decay for upper harmonics, slight inharmonicity, a pitch snap at the
    attack and a body resonance."""
    rng = rng or np.random.default_rng(4)
    f0 = mtof(midi)
    T0 = float(np.clip(0.9 * (110.0 / f0) ** 0.45, 0.16, 1.4))
    dur = length if length is not None else min(T0 * 2.8, 3.0)
    n = n_samples(dur)
    t = _t(n)
    pos = 0.13 + 0.04 * rng.random()
    snap = 1.0 + 0.006 * np.exp(-t / 0.012)
    if bend_cents is not None:
        snap = snap * 2.0 ** (bend_cents(t) / 1200.0)
    out = np.zeros(n)
    B = 0.00012
    nh = int(min(28, (SR * 0.42) / f0))
    for h in range(1, nh + 1):
        fh = f0 * h * np.sqrt(1 + B * h * h)
        a = abs(np.sin(np.pi * h * pos)) / h ** (1.25 - 0.25 * bright * vel)
        dec = T0 / (1 + 0.45 * (h - 1) * (1.2 - 0.4 * bright))
        out += a * np.exp(-t / dec) * np.sin(phase_from_freq(fh * snap, phase0=rng.uniform(0, TWO_PI)))
    # body: a couple of wooden resonances and a gentle top roll-off
    from dsp import peak_curve, lp_curve, fft_filter
    body = lambda f: peak_curve(280, 4, 2)(f) * peak_curve(520, 3, 2.5)(f) * peak_curve(2900, 2, 1.5)(f) * lp_curve(6500 + 3000 * bright, 1.5)(f)
    out = fft_filter(out, body)
    env = smoothstep(t / 0.002)
    return fade(out * env * vel * 0.35, 0.0005, 0.03)


def pizz_section(track, time, midi, vel=0.8, pan=0.0, gain=1.0, rev=0.25, rng=None, voices=3,
                 spread=0.5, bright=1.0, length=None):
    """A small pizzicato section: detuned players with tiny timing offsets."""
    rng = rng or np.random.default_rng(5)
    for v in range(voices):
        det = (v - (voices - 1) / 2) * 7.0 + rng.normal(0, 2.0)
        dt = abs(rng.normal(0, 0.006))
        p = np.clip(pan + (v - (voices - 1) / 2) * spread / max(voices - 1, 1), -1, 1)
        sig = pizz(midi + det / 100.0, vel * (0.85 + 0.3 * rng.random()), rng, bright, length)
        track.add(time + dt, sig, gain / np.sqrt(voices), p, rev)


# --------------------------------------------------------------------------- brass (toy trumpet / trombone)

def brass(midi: float, dur: float, vel: float = 0.8, rng=None, bright: float = 1.0,
          glide_to: float | None = None, glide_start: float = 0.0, wah=None,
          vibrato: float = 1.0, release: float = 0.12, attack: float = 0.025) -> np.ndarray:
    """Additive toy trumpet. Brightness follows loudness (brass 'blat'),
    a small pitch scoop on the attack, delayed vibrato and a nasal formant.
    glide_to: target midi for a glissando (womp). wah: callable t -> 0..1 mute."""
    rng = rng or np.random.default_rng(6)
    total = dur + release + 0.05
    n = n_samples(total)
    t = _t(n)
    m = np.full(n, float(midi))
    if glide_to is not None:
        u = smoothstep((t - glide_start) / max(dur - glide_start, 1e-3))
        m = midi + (glide_to - midi) * u
    scoop = -35.0 * np.exp(-t / 0.035)
    vib_depth = vibrato * 14.0 * smoothstep((t - 0.18) / 0.25)
    vib = vib_depth * np.sin(TWO_PI * (5.4 + 0.3 * rng.random()) * t + rng.uniform(0, TWO_PI))
    drift = rng.normal(0, 1.5)
    f = 440.0 * 2 ** ((m - 69) / 12 + (scoop + vib + drift) / 1200)
    # amplitude envelope with a little overshoot
    amp = np.where(t < attack, (t / attack) ** 1.5, 1.0)
    amp *= 1.0 + 0.25 * np.exp(-np.maximum(t - attack, 0) / 0.06) * (t >= attack)
    amp *= np.where(t > dur, np.exp(-(t - dur) / (release / 4)), 1.0)
    bright_env = (0.35 + 0.65 * amp / 1.25) * (3.0 + 6.0 * vel * bright)
    if wah is not None:
        bright_env = bright_env * (0.35 + 0.65 * wah(t))
    out = np.zeros(n)
    ph = phase_from_freq(f, phase0=rng.uniform(0, TWO_PI))
    fmean = float(np.mean(f))
    nh = int(min(32, SR * 0.4 / fmean))
    for h in range(1, nh + 1):
        fh = fmean * h
        formant = 1.0 + 1.4 * np.exp(-((fh - 1400.0) / 700.0) ** 2) + 0.5 * np.exp(-((fh - 3000) / 900.0) ** 2)
        w = np.exp(-(h - 1) / bright_env) * formant / h ** 0.35
        out += w * np.sin(h * ph)
    breath = lowpass(rng.standard_normal(n), 3000) * 0.015 * amp
    out = (out + breath) * amp
    return fade(out * vel * 0.12, 0.001, 0.02)


def brass_section(track, time, midi, dur, vel=0.8, pan=0.0, gain=1.0, rev=0.3, rng=None,
                  voices=2, **kw):
    rng = rng or np.random.default_rng(7)
    for v in range(voices):
        det = (v - (voices - 1) / 2) * 6.0
        sig = brass(midi + det / 100.0, dur, vel, rng, **kw)
        track.add(time + abs(rng.normal(0, 0.004)), sig, gain / np.sqrt(voices),
                  np.clip(pan + (v - 0.5) * 0.35, -1, 1), rev)


# --------------------------------------------------------------------------- strings pad / swell

def strings(midi: float, dur: float, vel: float = 0.6, rng=None, attack: float = 0.35,
            release: float = 0.6, swell: bool = False, voices: int = 4, cutoff: float = 3500) -> np.ndarray:
    """Soft ensemble strings (detuned additive saws, vibrato, low-passed).
    Returns stereo (2, N)."""
    rng = rng or np.random.default_rng(8)
    total = dur + release
    n = n_samples(total)
    t = _t(n)
    f0 = mtof(midi)
    out = np.zeros((2, n))
    nh = int(min(24, SR * 0.4 / f0))
    for v in range(voices):
        det = (v - (voices - 1) / 2) * 9.0 + rng.normal(0, 2)
        vib = 9.0 * np.sin(TWO_PI * (4.8 + rng.random()) * t + rng.uniform(0, TWO_PI))
        f = f0 * 2 ** ((det + vib) / 1200)
        ph = phase_from_freq(f, phase0=rng.uniform(0, TWO_PI))
        sig = np.zeros(n)
        for h in range(1, nh + 1):
            sig += np.sin(h * ph) / h ** 1.15
        p = (v / max(voices - 1, 1)) * 2 - 1
        out[0] += sig * np.cos((p + 1) * np.pi / 4)
        out[1] += sig * np.sin((p + 1) * np.pi / 4)
    if swell:
        env = smoothstep(t / max(dur, 1e-3)) ** 1.6
    else:
        env = smoothstep(t / attack)
    env = env * np.where(t > dur, np.exp(-(t - dur) / (release / 4)), 1.0)
    out = lowpass(out, cutoff, 1.5) * env
    return fade(out * vel * 0.06, 0.002, 0.05)


# --------------------------------------------------------------------------- percussion

def timpani(midi: float, vel: float = 0.8, rng=None, length: float = 2.2, roll: float = 0.0) -> np.ndarray:
    """Toy timpani: tuned membrane modes with a small pitch drop and felt-mallet strike."""
    rng = rng or np.random.default_rng(9)
    f0 = mtof(midi)
    n = n_samples(length)
    t = _t(n)
    glide = 1.0 + 0.035 * vel * np.exp(-t / 0.05)
    out = np.zeros(n)
    modes = [(1.0, 1.0, 0.9), (1.504, 0.55, 0.55), (1.742, 0.3, 0.4), (2.0, 0.28, 0.35),
             (2.245, 0.16, 0.25), (2.494, 0.1, 0.2), (0.62, 0.35, 0.18)]
    for r, a, d in modes:
        out += a * np.exp(-t / (d * (1.0 if midi < 50 else 0.7))) * np.sin(
            phase_from_freq(f0 * r * glide, phase0=rng.uniform(0, TWO_PI)))
    m = n_samples(0.03)
    strike = lowpass(rng.standard_normal(m), 1800) * np.exp(-np.arange(m) / (m / 6))
    out[:m] += strike * 0.6 * vel
    return fade(out * vel * 0.35 * smoothstep(t / 0.002), 0.0005, 0.1)


def woodblock(freq: float = 1100, vel: float = 0.8, rng=None) -> np.ndarray:
    rng = rng or np.random.default_rng(10)
    n = n_samples(0.12)
    f = freq * (1 + rng.normal(0, 0.01))
    out = resonator_bank(n, [(f, 1.0, 0.03), (f * 2.43, 0.45, 0.016), (f * 3.87, 0.22, 0.01),
                             (f * 0.52, 0.2, 0.02)])
    m = n_samples(0.002)
    out[:m] += bandpass(rng.standard_normal(m), 1500, 9000) * 0.5
    return fade(out * vel * 0.5, 0.0002, 0.02)


def temple_block(freq: float = 480, vel: float = 0.8, rng=None, drop: float = 0.06) -> np.ndarray:
    """Hollow wooden 'tock' with a tiny downward pitch at the strike."""
    rng = rng or np.random.default_rng(11)
    n = n_samples(0.3)
    t = _t(n)
    g = 1 + drop * np.exp(-t / 0.015)
    out = np.zeros(n)
    for r, a, d in [(1.0, 1.0, 0.085), (1.47, 0.35, 0.05), (2.9, 0.16, 0.025), (4.2, 0.07, 0.015)]:
        out += a * np.exp(-t / d) * np.sin(phase_from_freq(freq * r * g, phase0=rng.uniform(0, 6.28)))
    m = n_samples(0.003)
    out[:m] += bandpass(rng.standard_normal(m), 800, 6000) * 0.35
    return fade(out * vel * 0.45, 0.0002, 0.03)


def toy_snare(vel: float = 0.7, rng=None, length: float = 0.2) -> np.ndarray:
    """A small snare played on a wooden toy drum: shell knock + bright snappy wires."""
    rng = rng or np.random.default_rng(12)
    n = n_samples(length)
    t = _t(n)
    shell = resonator_bank(n, [(330, 0.6, 0.03), (520, 0.35, 0.02), (190, 0.4, 0.04)])
    wires = bandpass(rng.standard_normal(n), 1800, 9000) * np.exp(-t / 0.045)
    return fade((shell + wires * 0.55) * vel * 0.4, 0.0002, 0.02)


def clock_tick(kind: str = "tick", vel: float = 0.6, rng=None) -> np.ndarray:
    rng = rng or np.random.default_rng(13)
    n = n_samples(0.06)
    k = 1.0 if kind == "tick" else 0.74
    out = resonator_bank(n, [(3300 * k, 1.0, 0.005), (5200 * k, 0.6, 0.0035), (7700 * k, 0.35, 0.0025),
                             (1450 * k, 0.35, 0.01)])
    m = n_samples(0.001)
    out[:m] += highpass(rng.standard_normal(m), 3000) * 0.6
    # the escapement's tiny second click
    off = n_samples(0.011)
    out[off:] += 0.3 * out[:n - off]
    return fade(out * vel * 0.4, 0.0001, 0.01)


def cricket_tick(vel: float = 0.4, rng=None) -> np.ndarray:
    """Three quick little chirps, like a tiny tin cricket."""
    rng = rng or np.random.default_rng(14)
    n = n_samples(0.16)
    t = _t(n)
    out = np.zeros(n)
    for i in range(3):
        t0 = i * 0.032
        env = np.exp(-((t - t0 - 0.006) / 0.004) ** 2)
        out += env * np.sin(TWO_PI * 4600 * t) * (1 + 0.3 * np.sin(TWO_PI * 9200 * t))
    return fade(out * vel * 0.4, 0.0005, 0.01)


def shimmer(dur: float, rng, vel: float = 0.5, lo: float = 5000, hi: float = 14000) -> np.ndarray:
    """A toy 'crash': bright filtered noise with a soft tail. Stereo."""
    n = n_samples(dur)
    t = _t(n)
    env = np.exp(-t / (dur * 0.3)) * smoothstep(t / 0.004)
    out = np.stack([bandpass(rng.standard_normal(n), lo, hi), bandpass(rng.standard_normal(n), lo, hi)])
    return fade(out * env * vel * 0.12, 0.0005, 0.1)


def riser(dur: float, rng, vel: float = 0.5) -> np.ndarray:
    """Reverse-swell air riser for the build into a hit. Stereo."""
    from dsp import stft_shaped_noise
    def shape(tt, f):
        u = np.clip(tt / dur, 0, 1)
        c = 400 + 5000 * u ** 2
        return np.exp(-((np.log(np.maximum(f, 20)) - np.log(c)) / 0.7) ** 2)
    a = stft_shaped_noise(dur, shape, rng)
    b = stft_shaped_noise(dur, shape, rng)
    n = a.size
    t = _t(n)
    env = (t / dur) ** 2.2
    out = np.stack([a, b]) * env
    out /= np.max(np.abs(out)) + 1e-9
    return fade(out * vel * 0.25, 0.01, 0.004)


def slide_whistle(curve_midi, dur: float, vel: float = 0.6, rng=None) -> np.ndarray:
    """Toy slide whistle: near-sine tone with breath, pitch from curve_midi(t)."""
    rng = rng or np.random.default_rng(15)
    n = n_samples(dur)
    t = _t(n)
    m = curve_midi(t)
    f = 440.0 * 2 ** ((m - 69) / 12) * (1 + 0.004 * np.sin(TWO_PI * 6 * t))
    ph = phase_from_freq(f)
    tone = np.sin(ph) + 0.12 * np.sin(2 * ph) + 0.04 * np.sin(3 * ph)
    breath = bandpass(rng.standard_normal(n), 1500, 7000) * 0.05
    env = smoothstep(t / 0.03) * np.where(t > dur - 0.08, smoothstep((dur - t) / 0.08), 1.0)
    return fade((tone + breath) * env * vel * 0.22, 0.001, 0.01)
