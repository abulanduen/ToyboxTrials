"""Small numpy-only DSP toolkit for the Toybox Trials trailer score.

Everything here is deterministic and works on float64 arrays. Stereo buffers are
shaped (2, N). Nothing is sampled or loaded: every sound is built from maths.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import wave

import numpy as np

SR = 48000


# --------------------------------------------------------------------------- basics

def n_samples(seconds: float, sr: int = SR) -> int:
    return int(round(seconds * sr))


def tvec(dur: float, sr: int = SR) -> np.ndarray:
    return np.arange(n_samples(dur, sr)) / sr


def mtof(m: float) -> float:
    return 440.0 * 2.0 ** ((m - 69.0) / 12.0)


def db(x: float) -> float:
    return 10.0 ** (x / 20.0)


def pan_gains(pan: float) -> tuple[float, float]:
    """Constant-power pan, pan in [-1, 1]."""
    a = (pan + 1.0) * np.pi / 4.0
    return float(np.cos(a)), float(np.sin(a))


class Track:
    """A stereo buffer that notes are added into, with a parallel reverb send."""

    def __init__(self, dur: float, sr: int = SR):
        self.sr = sr
        self.n = n_samples(dur, sr)
        self.dry = np.zeros((2, self.n))
        self.send = np.zeros((2, self.n))

    def add(self, t: float, sig: np.ndarray, gain: float = 1.0, pan: float = 0.0,
            rev: float = 0.0, width_ms: float = 0.0):
        """Add a mono (N,) or stereo (2, N) signal at time t (s)."""
        if sig.ndim == 1:
            gl, gr = pan_gains(pan)
            st = np.zeros((2, sig.size + 64))
            st[0, :sig.size] = sig * gl
            if width_ms > 0:  # tiny Haas offset for width
                d = min(63, int(width_ms * self.sr / 1000))
                st[1, d:d + sig.size] = sig * gr
            else:
                st[1, :sig.size] = sig * gr
            sig = st
        start = n_samples(t, self.sr)
        if start >= self.n:
            return
        a0 = max(0, start)
        s0 = a0 - start
        length = min(sig.shape[1] - s0, self.n - a0)
        if length <= 0:
            return
        seg = sig[:, s0:s0 + length] * gain
        self.dry[:, a0:a0 + length] += seg
        if rev > 0:
            self.send[:, a0:a0 + length] += seg * rev


# --------------------------------------------------------------------------- envelopes

def adsr(n: int, a: float, d: float, s: float, r: float, hold: float | None = None,
         sr: int = SR) -> np.ndarray:
    """Linear-attack / exponential decay & release envelope, n samples long.
    hold = time (s) at which the release starts (default: n - release)."""
    t = np.arange(n) / sr
    total = n / sr
    if hold is None:
        hold = max(a + d, total - r)
    env = np.empty(n)
    att = t < a
    env[att] = (t[att] / max(a, 1e-6)) ** 0.8
    dec = ~att
    td = t[dec] - a
    env[dec] = s + (1 - s) * np.exp(-td / max(d, 1e-4) * 3.0)
    rel = t >= hold
    if rel.any():
        level = env[np.argmax(rel)] if rel.any() else s
        env[rel] = level * np.exp(-(t[rel] - hold) / max(r, 1e-4) * 5.0)
    return env


def fade(sig: np.ndarray, fin: float = 0.002, fout: float = 0.01, sr: int = SR) -> np.ndarray:
    sig = sig.copy()
    n = sig.shape[-1]
    a = min(n, n_samples(fin, sr))
    b = min(n, n_samples(fout, sr))
    if a > 0:
        sig[..., :a] *= np.linspace(0, 1, a) ** 2
    if b > 0:
        sig[..., n - b:] *= np.linspace(1, 0, b) ** 2
    return sig


def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


# --------------------------------------------------------------------------- filters (FFT, zero-phase)

def fft_filter(sig: np.ndarray, gain_fn, sr: int = SR) -> np.ndarray:
    """Apply a zero-phase magnitude response gain_fn(freqs) via FFT.
    sig may be (N,) or (C, N). Padded to avoid wrap-around."""
    n = sig.shape[-1]
    nfft = 1 << int(np.ceil(np.log2(n + 4096)))
    spec = np.fft.rfft(sig, nfft, axis=-1)
    f = np.fft.rfftfreq(nfft, 1.0 / sr)
    spec *= gain_fn(f)
    return np.fft.irfft(spec, nfft, axis=-1)[..., :n]


def lp_curve(fc: float, order: float = 2.0):
    return lambda f: 1.0 / np.sqrt(1.0 + (f / fc) ** (2 * order))


def hp_curve(fc: float, order: float = 2.0):
    return lambda f: 1.0 / np.sqrt(1.0 + (fc / np.maximum(f, 1e-3)) ** (2 * order))


def bp_curve(lo: float, hi: float, order: float = 2.0):
    l, h = hp_curve(lo, order), lp_curve(hi, order)
    return lambda f: l(f) * h(f)


def peak_curve(fc: float, gain_db: float, q: float = 1.0):
    g = db(gain_db) - 1.0
    return lambda f: 1.0 + g / (1.0 + (q * (np.maximum(f, 1e-3) / fc - fc / np.maximum(f, 1e-3))) ** 2)


def shelf_curve(fc: float, gain_db: float, high: bool = True):
    g = db(gain_db)
    def fn(f):
        x = (f / fc) ** 2
        w = x / (1 + x) if high else 1 / (1 + x)
        return 1 + (g - 1) * w
    return fn


def lowpass(sig, fc, order=2.0):
    return fft_filter(sig, lp_curve(fc, order))


def highpass(sig, fc, order=2.0):
    return fft_filter(sig, hp_curve(fc, order))


def bandpass(sig, lo, hi, order=2.0):
    return fft_filter(sig, bp_curve(lo, hi, order))


def resonator_bank(n: int, modes, sr: int = SR) -> np.ndarray:
    """Sum of exponentially decaying sinusoids. modes = [(freq, amp, decay_s, phase)]."""
    t = np.arange(n) / sr
    out = np.zeros(n)
    for m in modes:
        f, a, d = m[0], m[1], m[2]
        ph = m[3] if len(m) > 3 else 0.0
        if f >= sr * 0.47:
            continue
        out += a * np.exp(-t / d) * np.sin(2 * np.pi * f * t + ph)
    return out


def svf_bandpass_sweep(x: np.ndarray, fc: np.ndarray, q: float = 2.0, sr: int = SR) -> np.ndarray:
    """Time-varying state-variable band-pass (sample loop; use on short sounds only)."""
    y = np.zeros_like(x)
    low = band = 0.0
    damp = 1.0 / q
    f = 2.0 * np.sin(np.pi * np.clip(fc, 20, sr * 0.2) / sr)
    for i in range(x.size):
        high = x[i] - low - damp * band
        band += f[i] * high
        low += f[i] * band
        y[i] = band
    return y


def stft_shaped_noise(dur: float, shape_fn, rng: np.random.Generator, frame: int = 1024,
                      sr: int = SR) -> np.ndarray:
    """Noise whose spectrum follows shape_fn(t, freqs) -> magnitude, by overlap-add."""
    n = n_samples(dur, sr)
    hop = frame // 4
    win = np.hanning(frame)
    out = np.zeros(n + frame)
    freqs = np.fft.rfftfreq(frame, 1.0 / sr)
    norm = np.sum(win ** 2) / hop
    for start in range(0, n, hop):
        t = (start + frame / 2) / sr
        mag = shape_fn(t, freqs)
        ph = rng.uniform(0, 2 * np.pi, freqs.size)
        fr = np.fft.irfft(mag * np.exp(1j * ph), frame) * win
        out[start:start + frame] += fr
    out = out[:n] / norm
    return out


# --------------------------------------------------------------------------- time-varying helpers

def phase_from_freq(freq: np.ndarray, sr: int = SR, phase0: float = 0.0) -> np.ndarray:
    return phase0 + 2 * np.pi * np.cumsum(freq) / sr


def varispeed(src: np.ndarray, rate: np.ndarray) -> np.ndarray:
    """Read src (C, N) at a time-varying playback rate (per output sample)."""
    pos = np.concatenate([[0.0], np.cumsum(rate)[:-1]])
    idx = np.clip(pos, 0, src.shape[-1] - 2)
    i0 = idx.astype(int)
    fr = idx - i0
    return src[..., i0] * (1 - fr) + src[..., i0 + 1] * fr


def window_env(n: int, windows, ramp: float, sr: int = SR) -> np.ndarray:
    """1 inside the [start, end] windows, 0 outside, with raised-cosine ramps."""
    t = np.arange(n) / sr
    w = np.zeros(n)
    for a, b in windows:
        up = smoothstep((t - (a - ramp)) / ramp)
        dn = 1 - smoothstep((t - b) / ramp)
        w = np.maximum(w, np.minimum(up, dn))
    return w


# --------------------------------------------------------------------------- reverb

def make_ir(rt60: float, dur: float, rng: np.random.Generator, predelay: float = 0.012,
            damp_hz: float = 6000.0, early=None, sr: int = SR) -> np.ndarray:
    """Synthetic stereo impulse response: early taps + decorrelated decaying noise
    whose high frequencies die faster (frequency-dependent RT60)."""
    n = n_samples(dur, sr)
    t = np.arange(n) / sr
    ir = np.zeros((2, n))
    bands = [(0, 250, 1.15), (250, 1200, 1.0), (1200, 4000, 0.8), (4000, 9000, 0.55),
             (9000, 24000, 0.35)]
    for ch in range(2):
        noise = rng.standard_normal(n)
        spec = np.fft.rfft(noise)
        f = np.fft.rfftfreq(n, 1.0 / sr)
        acc = np.zeros(n)
        for lo, hi, k in bands:
            mask = ((f >= lo) & (f < hi)).astype(float)
            band = np.fft.irfft(spec * mask, n)
            acc += band * np.exp(-6.9 * t / (rt60 * k))
        # soft onset of the diffuse tail
        acc *= smoothstep((t - predelay) / 0.03)
        ir[ch] = acc
    ir = lowpass(ir, damp_hz, 1.0)
    taps = early if early is not None else [(0.007, 0.5, -0.6), (0.013, 0.35, 0.7), (0.019, 0.3, -0.2),
                                             (0.029, 0.22, 0.5), (0.041, 0.16, -0.8)]
    for dt, a, p in taps:
        gl, gr = pan_gains(p)
        k = n_samples(predelay * 0.5 + dt, sr)
        ir[0, k] += a * gl * 3
        ir[1, k + 3] += a * gr * 3
    ir /= np.sqrt(np.sum(ir ** 2) / 2)
    return ir


def convolve_stereo(x: np.ndarray, ir: np.ndarray) -> np.ndarray:
    """Convolve stereo x (2, N) with stereo ir (2, M); output trimmed to N."""
    n = x.shape[1]
    m = ir.shape[1]
    nfft = 1 << int(np.ceil(np.log2(n + m)))
    X = np.fft.rfft(x, nfft, axis=1)
    H = np.fft.rfft(ir, nfft, axis=1)
    # light cross-feed keeps the image coherent
    yl = np.fft.irfft(X[0] * H[0] * 0.85 + X[1] * H[0] * 0.15, nfft)[:n]
    yr = np.fft.irfft(X[1] * H[1] * 0.85 + X[0] * H[1] * 0.15, nfft)[:n]
    return np.stack([yl, yr])


# --------------------------------------------------------------------------- dynamics

def running_min(x: np.ndarray, radius: int) -> np.ndarray:
    """Centred running minimum (window 2*radius+1), O(N), van Herk / Gil-Werman."""
    if radius <= 0:
        return x.copy()
    w = 2 * radius + 1
    n = x.size
    pad = np.concatenate([np.full(radius, np.inf), x, np.full(radius, np.inf)])
    total = int(np.ceil(pad.size / w)) * w + w
    pad = np.concatenate([pad, np.full(total - pad.size, np.inf)])
    blocks = pad.reshape(-1, w)
    g = np.minimum.accumulate(blocks, axis=1).ravel()
    h = np.minimum.accumulate(blocks[:, ::-1], axis=1)[:, ::-1].ravel()
    i = np.arange(n)
    return np.minimum(h[i], g[i + w - 1])


def moving_avg(x: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0:
        return x.copy()
    w = 2 * radius + 1
    pad = np.concatenate([np.full(radius, x[0]), x, np.full(radius, x[-1])])
    c = np.concatenate([[0.0], np.cumsum(pad)])
    return (c[w:] - c[:-w]) / w


def oversampled_peak(x: np.ndarray, factor: int = 4) -> np.ndarray:
    """Per-sample true-peak estimate: max |x| over the oversampled points near each sample."""
    n = x.shape[-1]
    spec = np.fft.rfft(x, axis=-1)
    up = np.fft.irfft(spec, n * factor, axis=-1) * factor
    a = np.abs(up).max(axis=0).reshape(n, factor).max(axis=1)
    a = np.maximum(a, np.abs(x).max(axis=0))
    # include the neighbouring sample's inter-sample region
    return np.maximum(a, np.concatenate([a[1:], a[-1:]]))


def limiter_gain(x: np.ndarray, ceiling_db: float = -1.3, attack_ms: float = 1.5,
                 release_ms: float = 40.0, sr: int = SR) -> np.ndarray:
    """Look-ahead brick-wall gain curve on the true-peak estimate. Guaranteed g <= required."""
    pk = oversampled_peak(x)
    ceil = db(ceiling_db)
    req = np.minimum(1.0, ceil / np.maximum(pk, 1e-9))
    ra = max(1, int(attack_ms * sr / 1000))
    g = moving_avg(running_min(req, 2 * ra), ra)
    rr = max(1, int(release_ms * sr / 1000))
    g = moving_avg(running_min(g, 2 * rr), rr)
    return np.minimum(g, req)


def compressor_gain(x: np.ndarray, thresh_db: float, ratio: float, attack: float = 0.02,
                    release: float = 0.25, block: int = 48, sr: int = SR) -> np.ndarray:
    """Gentle RMS bus compressor. Recursion runs at block rate, gain interpolated."""
    n = x.shape[-1]
    nb = int(np.ceil(n / block))
    sq = np.zeros(nb * block)
    sq[:n] = (x ** 2).mean(axis=0)
    rms = np.sqrt(sq.reshape(nb, block).mean(axis=1) + 1e-12)
    rms = np.sqrt(moving_avg(rms ** 2, 6))  # ~12 ms window
    level = 20 * np.log10(rms)
    over = np.maximum(0.0, level - thresh_db)
    target = -over * (1 - 1 / ratio)
    ka = np.exp(-block / (attack * sr))
    kr = np.exp(-block / (release * sr))
    g = np.zeros(nb)
    cur = 0.0
    for i in range(nb):
        tg = target[i]
        k = ka if tg < cur else kr
        cur = tg + (cur - tg) * k
        g[i] = cur
    tb = (np.arange(nb) + 0.5) * block
    gs = np.interp(np.arange(n), tb, g)
    return 10 ** (gs / 20)


# --------------------------------------------------------------------------- loudness (BS.1770-4)

def _k_weight_mag(f, sr=SR):
    """Magnitude response of the BS.1770 K-weighting pre-filter + RLB high-pass (48 kHz coeffs)."""
    b1 = [1.53512485958697, -2.69169618940638, 1.19839281085285]
    a1 = [1.0, -1.69065929318241, 0.73248077421585]
    b2 = [1.0, -2.0, 1.0]
    a2 = [1.0, -1.99004745483398, 0.99007225036621]
    z = np.exp(-1j * 2 * np.pi * f / sr)
    def h(b, a):
        return (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)
    return np.abs(h(b1, a1) * h(b2, a2))


def integrated_lufs(x: np.ndarray, sr: int = SR) -> float:
    """Integrated loudness (gated), using a zero-phase K-weighting magnitude match.
    Within ~0.1 LU of ffmpeg's ebur128 for music; ffmpeg is used for the final report."""
    y = fft_filter(x, _k_weight_mag, sr)
    blk = int(0.4 * sr)
    hop = int(0.1 * sr)
    ms = []
    for s in range(0, y.shape[1] - blk + 1, hop):
        ms.append(np.mean(y[:, s:s + blk] ** 2, axis=1).sum())
    ms = np.array(ms)
    lk = -0.691 + 10 * np.log10(ms + 1e-20)
    ms = ms[lk > -70]
    if ms.size == 0:
        return -100.0
    rel = -0.691 + 10 * np.log10(ms.mean()) - 10
    lk = -0.691 + 10 * np.log10(ms + 1e-20)
    ms2 = ms[lk > rel]
    return float(-0.691 + 10 * np.log10(ms2.mean()))


def ffmpeg_measure(path: str) -> dict | None:
    """Measure integrated loudness / true peak / LRA with ffmpeg's loudnorm analyser."""
    if shutil.which("ffmpeg") is None:
        return None
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af",
           "loudnorm=I=-16:TP=-1:LRA=11:print_format=json", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    txt = r.stderr
    try:
        js = json.loads(txt[txt.rindex("{"):txt.rindex("}") + 1])
        return {"I": float(js["input_i"]), "TP": float(js["input_tp"]), "LRA": float(js["input_lra"])}
    except (ValueError, KeyError):
        return None


def ffmpeg_window_rms(path: str, start: float, dur: float) -> float | None:
    """RMS level (dBFS) of a time window, via ffmpeg astats."""
    if shutil.which("ffmpeg") is None:
        return None
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-ss", f"{start}", "-t", f"{dur}", "-i", path,
           "-af", "astats=metadata=0:measure_perchannel=none", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    for line in r.stderr.splitlines():
        if "RMS level dB" in line:
            try:
                return float(line.split(":")[-1])
            except ValueError:
                return -999.0
    return None


# --------------------------------------------------------------------------- wav io

def write_wav(path: str, x: np.ndarray, sr: int = SR, bits: int = 24):
    """Write mono (N,) or stereo (2, N) float audio as PCM WAV (TPDF-dithered at 16-bit)."""
    if x.ndim == 1:
        x = x[None, :]
    x = np.clip(x, -1.0, 1.0)
    ch, n = x.shape
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if bits == 24:
        q = np.round(x.T * 8388607.0).astype(np.int32).ravel()
        b = q.astype("<i4").view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
        width = 3
    else:
        rng = np.random.default_rng(7)
        d = (rng.random(x.shape) - rng.random(x.shape)) / 32767.0
        q = np.round(np.clip(x + d, -1, 1).T * 32767.0).astype("<i2").ravel()
        b = q.tobytes()
        width = 2
    with wave.open(path, "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(width)
        w.setframerate(sr)
        w.writeframes(b)


def temp_wav(x: np.ndarray) -> str:
    fd, p = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    write_wav(p, x)
    return p
