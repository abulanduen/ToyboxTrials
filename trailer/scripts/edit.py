#!/usr/bin/env python3
"""
Assembles the trailer from trailer/edl.json with FFmpeg.

  python3 trailer/scripts/edit.py                       → exports/Toybox_Trials_Pip_Trailer_Preview.mp4 (music + SFX)
  python3 trailer/scripts/edit.py --voice audio/pip_voiceover.mp3
                                                        → exports/Toybox_Trials_Pip_Trailer_Final.mp4

Picture: each EDL segment is cut from its frame folder (PNG frames rendered at the EDL's fps),
scaled to 1920x1080 if needed and joined with hard cuts. The output runs at 60 fps (each 30 fps
frame shown twice unless the frames were rendered at 60) in H.264 High, yuv420p.

Sound: audio/music.wav + audio/sfx_track.wav (both rendered from audio/cues.json). With --voice,
the narration is split into lines at its pauses, each line is placed at its target time from
voice_timing.json (or pushed later if the previous line runs long), the music and effects duck
under it, and the mix is normalised for YouTube (-14 LUFS, -1 dBTP). AAC stereo 48 kHz.

Missing frame folders (a shot not rendered yet) become black with the shot's name, so a partial
preview still has the full timing.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
W, H = 1920, 1080


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        sys.stderr.write(' '.join(cmd) + '\n' + r.stderr[-3000:])
        raise SystemExit(f'ffmpeg failed ({r.returncode})')
    return r


def probe_duration(path):
    r = run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path])
    return float(r.stdout.strip())


def build_picture(edl, tmp, out_fps):
    fps = edl['fps']
    parts = []
    t = 0.0
    for i, seg in enumerate(edl['segments']):
        folder = os.path.join(ROOT, seg['src'])
        n = round(seg['dur'] * fps)
        start = round(seg.get('in', 0) * fps)
        part = os.path.join(tmp, f'seg{i:02d}.mkv')
        have = sorted(f for f in os.listdir(folder) if f.endswith('.png')) if os.path.isdir(folder) else []
        enough = len(have) >= start + n
        if enough:
            vf = f'scale={W}:{H}:flags=lanczos,setsar=1,format=yuv420p'
            run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(fps), '-start_number', str(start), '-i', os.path.join(folder, '%05d.png'),
                 '-frames:v', str(n), '-vf', vf, '-c:v', 'libx264', '-preset', 'medium', '-crf', '10', '-r', str(fps), part])
        else:
            label = seg['src'].replace(':', ' ')
            run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c=0x2B2433:s={W}x{H}:r={fps}:d={seg["dur"]}',
                 '-vf', f"drawtext=text='{label} (not rendered yet)':fontcolor=0xF3E7D3:fontsize=44:x=(w-tw)/2:y=(h-th)/2,format=yuv420p",
                 '-frames:v', str(n), '-c:v', 'libx264', '-preset', 'medium', '-crf', '10', part])
        print(f'  {t:6.2f}–{t + seg["dur"]:6.2f}  {seg["src"]:<22} {"" if enough else "MISSING (" + str(len(have)) + " frames, need " + str(start + n) + ")"}')
        parts.append(part)
        t += seg['dur']
    lst = os.path.join(tmp, 'parts.txt')
    with open(lst, 'w') as f:
        f.writelines(f"file '{p}'\n" for p in parts)
    video = os.path.join(tmp, 'picture.mkv')
    run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', video])
    return video, t


def split_voice(voice, tmp, min_silence=0.28, noise_db=-38):
    """Speech segments [(start, end)] in the recording, split at pauses."""
    r = subprocess.run(['ffmpeg', '-i', voice, '-af', f'silencedetect=noise={noise_db}dB:d={min_silence}', '-f', 'null', '-'], capture_output=True, text=True)
    dur = probe_duration(voice)
    starts, ends = [], []
    for line in r.stderr.splitlines():
        if 'silence_start' in line:
            starts.append(float(line.split('silence_start:')[1].split()[0]))
        if 'silence_end' in line:
            ends.append(float(line.split('silence_end:')[1].split('|')[0]))
    segs, cur = [], 0.0
    for s, e in zip(starts, ends + [dur]):
        if s - cur > 0.12:
            segs.append((max(0.0, cur - 0.04), s + 0.06))
        cur = e
    if dur - cur > 0.12:
        segs.append((max(0.0, cur - 0.04), dur))
    return segs


def place_voice(voice, timing, tmp):
    """Cuts the recording into its lines and lays them on the timeline. Returns (wav, placements)."""
    segs = split_voice(voice, tmp)
    lines = timing['lines']
    manual = timing.get('segments')
    if manual:
        segs = [tuple(x) for x in manual]
    elif len(segs) != len(lines):
        print(f'  note: found {len(segs)} spoken segments for {len(lines)} script lines; '
              'set "segments" in voice_timing.json to say which recording ranges are which line (see README).')
    placements, prev_end = [], 0.0
    for i, (a, b) in enumerate(segs):
        target = lines[i]['at'] if i < len(lines) else prev_end + 0.3
        at = max(target, prev_end + 0.15)
        placements.append({'line': lines[i]['text'] if i < len(lines) else f'(extra segment {i + 1})', 'from': round(a, 3), 'to': round(b, 3), 'at': round(at, 3), 'late_by': round(at - target, 3)})
        prev_end = at + (b - a)
    inputs, filters = [], []
    for i, p in enumerate(placements):
        inputs += ['-ss', str(p['from']), '-t', str(p['to'] - p['from']), '-i', voice]
        ms = int(round(p['at'] * 1000))
        filters.append(f'[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo,adelay={ms}|{ms}[v{i}]')
    mix = ''.join(f'[v{i}]' for i in range(len(placements)))
    filters.append(f'{mix}amix=inputs={len(placements)}:normalize=0[out]')
    out = os.path.join(tmp, 'voice_placed.wav')
    run(['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', ';'.join(filters), '-map', '[out]', '-c:a', 'pcm_s16le', out])
    return out, placements


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--voice', help='narration recording (e.g. audio/pip_voiceover.mp3), relative to trailer/')
    ap.add_argument('--out', help='output file (default exports/Toybox_Trials_Pip_Trailer_{Preview,Final}.mp4)')
    ap.add_argument('--fps', type=int, default=60, help='output frame rate (default 60)')
    args = ap.parse_args()

    edl = json.load(open(os.path.join(ROOT, 'edl.json')))
    music = os.path.join(ROOT, 'audio', 'music.wav')
    sfx = os.path.join(ROOT, 'audio', 'sfx_track.wav')
    final = bool(args.voice)
    out = args.out or os.path.join(ROOT, 'exports', 'Toybox_Trials_Pip_Trailer_Final.mp4' if final else 'Toybox_Trials_Pip_Trailer_Preview.mp4')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = tempfile.mkdtemp(prefix='trailer-edit-')
    try:
        print('picture:')
        video, length = build_picture(edl, tmp, args.fps)
        end = min(edl.get('end', length), length)
        if end > 60:
            raise SystemExit(f'cut is {end:.2f} s: over the 60 s limit')
        if final:
            voice_path = os.path.join(ROOT, args.voice) if not os.path.isabs(args.voice) else args.voice
            timing = json.load(open(os.path.join(ROOT, 'voice_timing.json')))
            placed, placements = place_voice(voice_path, timing, tmp)
            print('voice:')
            for p in placements:
                late = f"  ({p['late_by']:+.2f} s late)" if p['late_by'] > 0.05 else ''
                print(f"  {p['at']:6.2f}  [{p['from']:.2f}–{p['to']:.2f}]  {p['line']}{late}")
            json.dump(placements, open(os.path.join(ROOT, 'exports', 'voice_placements.json'), 'w'), indent=1)
            last = max(p['at'] + p['to'] - p['from'] for p in placements)
            if last > end - 0.3:
                print(f'  WARNING: narration ends at {last:.2f} s, past the picture ({end:.2f} s): trim lines (SCRIPT.md lists cuts) or lengthen shots.')
            # Music and effects duck under the voice (sidechain), then everything is normalised.
            fc = ('[1:a][2:a]amix=inputs=2:normalize=0[bed];'
                  '[3:a]asplit=2[vk][vm];'
                  '[bed][vk]sidechaincompress=threshold=0.02:ratio=5:attack=15:release=380:makeup=1[duck];'
                  '[duck][vm]amix=inputs=2:normalize=0[a]')
            audio_in = ['-i', music, '-i', sfx, '-i', placed]
        else:
            fc = '[1:a][2:a]amix=inputs=2:normalize=0[a]'
            audio_in = ['-i', music, '-i', sfx]
        # Mix, then normalise in two passes (measure, then a linear gain): one dynamic pass missed
        # the target by 2 LU on this score. -14 LUFS (YouTube's reference), peaks under -1.5 dBTP
        # so the AAC encode stays under -1.
        mixed = os.path.join(tmp, 'mix.wav')
        run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo', *audio_in, '-filter_complex', fc.replace('[1:a]', '[1:a]', 1),
             '-map', '[a]', '-t', f'{end:.3f}', '-c:a', 'pcm_f32le', '-ar', '48000', mixed])
        meas = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', mixed, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=20:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
        m = json.loads(meas[meas.rindex('{'):meas.rindex('}') + 1])
        norm = (f"loudnorm=I=-14:TP=-1.5:LRA=20:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
                f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
        mastered = os.path.join(tmp, 'master.wav')
        run(['ffmpeg', '-v', 'error', '-y', '-i', mixed, '-af', norm + ',aresample=48000', '-c:a', 'pcm_s24le', mastered])
        print('encode:')
        run(['ffmpeg', '-v', 'error', '-y', '-i', video, '-i', mastered, '-filter_complex', f'[0:v]fps={args.fps}[v]',
             '-map', '[v]', '-map', '1:a', '-t', f'{end:.3f}',
             '-c:v', 'libx264', '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-preset', 'slow', '-crf', '17', '-g', str(args.fps), '-bf', '2',
             '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-ac', '2', '-movflags', '+faststart', out])
        info = run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=codec_name,width,height,r_frame_rate,sample_rate,channels', '-of', 'json', out]).stdout
        print(out)
        print(info)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
