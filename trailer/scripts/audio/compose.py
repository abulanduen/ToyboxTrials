#!/usr/bin/env python3
"""Render the Toybox Trials trailer score, stems and sound effects from cues.json.

    python3 trailer/scripts/audio/compose.py            # everything
    python3 trailer/scripts/audio/compose.py --no-sfx   # music + stems only
    python3 trailer/scripts/audio/compose.py --cues other.json

Outputs (under trailer/audio/):
    music.wav                    mastered score, 48 kHz / 24-bit stereo, exactly cues["end"] long
    stems/{melody,rhythm,accents,pads}.wav   the score split for ducking (sum == music.wav)
    sfx/*.wav                    individual effects
    sfx_track.wav                effects placed at their cue times
    preview_music_plus_sfx.wav   quick listening mix
    render_report.json           measured loudness / peaks / silence checks

Everything is synthesised in numpy; nothing is sampled. Renders are deterministic.
Needs: Python 3, numpy. ffmpeg (optional) is used to measure loudness for the report.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True  # keep the repo free of __pycache__
sys.path.insert(0, HERE)

from dsp import (SR, n_samples, make_ir, convolve_stereo, fft_filter, bp_curve, hp_curve, shelf_curve,
                 window_env, varispeed, smoothstep, compressor_gain, limiter_gain, integrated_lufs,
                 write_wav, ffmpeg_measure, ffmpeg_window_rms, db, oversampled_peak)
from score import Composer, STEMS
import sfx as sfxmod

REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(REPO, "trailer", "audio")

TARGET_LUFS = -16.0
CEILING_DB = -1.4           # limiter ceiling on the 4x-oversampled (true-peak) estimate
REVERB_RETURN = 0.55
WINDDOWN_S = 0.7


def log(msg):
    print(f"[compose] {msg}", flush=True)


def render_layer(layer, ir, env=None):
    """dry + reverb(send) per stem; env (N,) multiplies dry and send before the reverb."""
    out = {}
    for k in STEMS:
        tr = layer[k]
        dry, send = tr.dry, tr.send
        if env is not None:
            dry, send = dry * env, send * env
        wet = convolve_stereo(send, ir) if np.any(send) else 0.0
        out[k] = dry + wet * REVERB_RETURN
    return out


def wind_down(x, t_drop, dur=WINDDOWN_S):
    """Toy wind-down stop: from t_drop the music slows to a halt (pitch and tempo
    sag together, like a music box running out of spring), then true silence."""
    i0 = n_samples(t_drop)
    nd = n_samples(dur)
    src = x[:, i0:i0 + n_samples(dur * 1.2)]
    u = np.arange(nd) / nd
    rate = (1 - u) ** 1.7
    slowed = varispeed(src, rate) * ((1 - u) ** 0.8)
    y = x.copy()
    y[:, i0:i0 + nd] = slowed[:, :nd]
    y[:, i0 + nd:] = 0.0
    return y


def master(stems, c, dur):
    n = n_samples(dur)
    t = np.arange(n) / SR
    # 1) cleanup EQ (zero-phase, linear: applied per stem so stems still sum to the mix)
    eq = lambda f: hp_curve(32, 2)(f) * shelf_curve(9000, 1.5, True)(f)
    # 2) voice-band dip under narration windows
    wins = [tuple(w) for w in c.get("voice_windows", [])]
    dip = db(-float(c.get("voice_dip_db", 3.0)))
    wv = window_env(n, wins, 0.15) if wins else np.zeros(n)
    # 3) the pull-back under the Scene 5 line
    ramp = 0.25
    ds, de = c["scene5_speech_duck_start"], c["scene5_speech_duck_end"]
    wd = window_env(n, [(ds, de - ramp)], ramp)
    duck = 1 - wd * (1 - db(-float(c.get("scene5_speech_duck_db", 4.0))))
    # 4) end: ring out, then silence exactly at the end
    tail = 1 - smoothstep((t - (dur - 0.35)) / 0.33)
    out = {}
    for k, x in stems.items():
        x = fft_filter(x[:, :n], eq)
        mid = fft_filter(x, bp_curve(300, 3000, 1.5))
        x = x - mid * (wv * (1 - dip))
        out[k] = x * duck * tail
    mix = sum(out.values())
    # gentle glue compression (shared gain curve)
    g_comp = compressor_gain(mix, thresh_db=-20.0, ratio=1.8, attack=0.015, release=0.25)
    for k in out:
        out[k] *= g_comp
    mix = mix * g_comp
    # loudness: iterate master gain + true-peak limiter to TARGET_LUFS
    gain = db(TARGET_LUFS - integrated_lufs(mix))
    for it in range(4):
        g_lim = limiter_gain(mix * gain, CEILING_DB)
        y = mix * gain * g_lim
        lufs = integrated_lufs(y)
        log(f"  master pass {it + 1}: gain {20 * np.log10(gain):+.2f} dB, LUFS {lufs:.2f}, "
            f"max limiter GR {-20 * np.log10(g_lim.min()):.2f} dB")
        if abs(lufs - TARGET_LUFS) < 0.05:
            break
        gain *= db(TARGET_LUFS - lufs)
    for k in out:
        out[k] = out[k] * gain * g_lim
    music = sum(out.values())
    music -= music.mean(axis=1, keepdims=True) * 0  # DC is removed by the high-pass already
    info = {"limiter_max_gr_db": float(-20 * np.log10(g_lim.min())),
            "limiter_gr_over_1db_seconds": float(np.sum(g_lim < db(-1.0)) / SR),
            "master_gain_db": float(20 * np.log10(gain))}
    return music, out, info


def build_sfx(c, dur, rendered):
    n = n_samples(dur)
    track = np.zeros((2, n))
    placed = []
    for name, cue_t, gdb in sfxmod.placements(c):
        x, hit = rendered[name]
        start = cue_t - hit
        s = n_samples(start)
        a0 = max(0, s)
        L = min(x.shape[1] - (a0 - s), n - a0)
        if L > 0:
            track[:, a0:a0 + L] += x[:, a0 - s:a0 - s + L] * db(gdb)
        placed.append({"sfx": name, "hit_at": round(cue_t, 3), "file_starts_at": round(start, 3), "gain_db": gdb})
    t = np.arange(n) / SR
    track *= 1 - smoothstep((t - (dur - 0.2)) / 0.19)
    g = limiter_gain(track, -3.0)
    return track * g, placed


def measure(path, label):
    m = ffmpeg_measure(path)
    if m:
        log(f"  {label}: {m['I']:.1f} LUFS integrated, true peak {m['TP']:.1f} dBTP, LRA {m['LRA']:.1f} LU")
    return m


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cues", default=os.path.join(OUT, "cues.json"))
    ap.add_argument("--no-sfx", action="store_true")
    args = ap.parse_args()
    t_start = time.time()
    with open(args.cues) as f:
        c = json.load(f)
    if int(c.get("sample_rate", SR)) != SR:
        raise SystemExit("only 48 kHz is supported")
    dur = float(c["end"])
    n = n_samples(dur)

    log("composing ...")
    comp = Composer(c).compose()
    rng = np.random.default_rng(777)
    ir = make_ir(1.5, 2.6, rng, predelay=0.014, damp_hz=7500)

    log("rendering layers + reverb ...")
    main_st = render_layer(comp.main, ir)
    pre_st = render_layer(comp.pre, ir)
    pre_st = {k: wind_down(v, c["scene2_dropout"]) for k, v in pre_st.items()}
    cut = 1 - window_env(n, comp.groove_cuts, 0.012)
    cut *= (np.arange(n) / SR >= c["scene3_confession_start"] - 0.02)
    groove_st = render_layer(comp.groove, ir, env=cut)
    a, b = comp.knock_fade
    kenv = 1 - smoothstep((np.arange(n) / SR - a) / (b - a))
    knock_st = {k: v * kenv for k, v in render_layer(comp.knock, ir).items()}
    stems = {k: main_st[k] + pre_st[k] + groove_st[k] + knock_st[k] for k in STEMS}

    log("mastering ...")
    music, stems_m, minfo = master(stems, c, dur)

    os.makedirs(os.path.join(OUT, "stems"), exist_ok=True)
    write_wav(os.path.join(OUT, "music.wav"), music)
    # calibrate against ffmpeg's BS.1770 meter (our internal meter is a close FFT approximation)
    m = ffmpeg_measure(os.path.join(OUT, "music.wav"))
    if m and abs(m["I"] - TARGET_LUFS) > 0.05:
        trim = TARGET_LUFS - m["I"]
        trim = min(trim, -1.0 - m["TP"])  # never push the true peak above -1 dBTP
        log(f"  ffmpeg calibration trim {trim:+.2f} dB")
        music = music * db(trim)
        stems_m = {k: v * db(trim) for k, v in stems_m.items()}
        minfo["ffmpeg_calibration_trim_db"] = round(trim, 2)
        write_wav(os.path.join(OUT, "music.wav"), music)
    for k, x in stems_m.items():
        write_wav(os.path.join(OUT, "stems", f"{k}.wav"), x)

    report = {"cues_file": os.path.relpath(args.cues, REPO), "duration_s": dur, "sample_rate": SR,
              "bit_depth": 24, "tempo": comp.tempo_info, "fanfare_bpm": round(60 / comp.fan_beat, 1),
              "groove_bpm": round(60 / comp.groove_beat, 1), "playroom_bpm_3_4": round(60 / comp.s1_beat, 1),
              "master": minfo}

    if not args.no_sfx:
        log("rendering sound effects ...")
        rendered = sfxmod.render_all()
        os.makedirs(os.path.join(OUT, "sfx"), exist_ok=True)
        for name, (x, hit) in rendered.items():
            write_wav(os.path.join(OUT, "sfx", f"{name}.wav"), x)
        report["sfx_hit_offsets_s"] = {k: round(v[1], 3) for k, v in rendered.items()}
        track, placed = build_sfx(c, dur, rendered)
        write_wav(os.path.join(OUT, "sfx_track.wav"), track)
        report["sfx_track_placements"] = placed
        prev = music + track
        prev *= limiter_gain(prev, -1.4)
        write_wav(os.path.join(OUT, "preview_music_plus_sfx.wav"), prev)

    log("measuring ...")
    report["internal_lufs_music"] = round(integrated_lufs(music), 2)
    report["sample_peak_dbfs_music"] = round(float(20 * np.log10(np.abs(music).max())), 2)
    report["truepeak_est_dbtp_music"] = round(float(20 * np.log10(oversampled_peak(music).max())), 2)
    report["dc_offset_music"] = [float(v) for v in music.mean(axis=1)]
    for name in ["music.wav", "sfx_track.wav", "preview_music_plus_sfx.wav"]:
        p = os.path.join(OUT, name)
        if os.path.exists(p):
            m = measure(p, name)
            if m:
                report.setdefault("ffmpeg_loudnorm", {})[name] = m
    p = os.path.join(OUT, "music.wav")
    checks = {"dropout": (c["scene2_dropout"] + WINDDOWN_S + 0.05, c["scene2_tiptoe_start"] - 0.05),
              "comic_pause": (c["scene3_pause_start"] + 0.05, c["scene4_reveal_start"] - 0.05),
              "last_50ms": (dur - 0.05, dur)}
    for k, (a, b) in checks.items():
        seg = music[:, n_samples(a):n_samples(b)]
        rms = 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-12)
        pk = 20 * np.log10(np.abs(seg).max() + 1e-12)
        report.setdefault("silence_checks", {})[k] = {"from": round(a, 2), "to": round(b, 2),
                                                      "rms_dbfs": round(float(rms), 1), "peak_dbfs": round(float(pk), 1)}
        log(f"  silence check {k} {a:.2f}-{b:.2f}s: RMS {rms:.1f} dBFS, peak {pk:.1f} dBFS")
    with open(os.path.join(OUT, "render_report.json"), "w") as f:
        json.dump(report, f, indent=2)
    log(f"done in {time.time() - t_start:.1f} s")


if __name__ == "__main__":
    main()
