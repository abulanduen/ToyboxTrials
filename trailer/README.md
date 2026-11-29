# Toybox Trials trailer: "In This Town…"

A 58.5-second story trailer narrated by **Pip** (the game's Pipwick). The narration script, the
timings and the storyboard are in [SCRIPT.md](SCRIPT.md). Everything here is separate from the game:
the game's build and dependencies are untouched (two of the game's own model functions are exported
so the trailer can draw Pipwick from his real model and light the room the game's way).

## What's in here

| Path | What |
|---|---|
| `SCRIPT.md` | Narration with target times, the cut list if it runs long, scene-by-scene storyboard |
| `edl.json` | The cut: which frames play when (cinematic shots and gameplay clips) |
| `voice_timing.json` | Where each narration line should start |
| `stage/` | The cinematic stage: a separate page rendering the game's own Playroom, Hub and Pipwick with a scripted camera (`shots.ts`) and a few trailer-only props (`rig.tsx`: racers, start line, instrument pads, finish ribbon, felt ring, marble, confetti, toy spotlight, party lights) |
| `scripts/capture-stage.cjs` | Renders cinematic shots frame by frame → `cinematics/<shot>/` |
| `scripts/capture-games.cjs` | Records real gameplay from the game's build (bots, real key input) → `footage/<clip>/` |
| `scripts/capture-logo.cjs` | Saves the game's own title sign → `assets/trailer-logo.png` |
| `scripts/audio/` | The score and sound effects, synthesised in code from `audio/cues.json` (see `audio/README.md`) |
| `scripts/edit.py` | Assembles the picture and sound → `exports/` |
| `audio/pip_voiceover.mp3` | **Yours**: the ElevenLabs narration goes here |

Renders (`cinematics/`, `footage/`), the built stage, generated audio and `exports/` are not in git:
they are reproducible and large.

## How it's made

This machine has no GPU, so nothing is screen-recorded in real time. Both capture scripts run the
page on Playwright's fake clock and step it exactly one frame at a time (`clock.fastForward`, one
render per frame), screenshotting each frame. Motion is therefore perfectly even however slowly a
frame renders (about 6–8 s per 1080p frame here, High quality with depth of field).

- **Cinematics** are staged in the game's real world: the Playroom, the Hub, the gates table's
  sports ground and Pipwick's real model (posed by the shot instead of by the Hub). Pip's "memories"
  (the stumble, the wrong note, the early celebration, the knock-out) are shot there with
  trailer-only props and a warm sepia grade. They are character comedy, not gameplay.
- **Gameplay** is real play in the production build: each trial opened from its practice card with
  bots, played with real key presses, the game's own HUD on screen.
- **Music and effects** are original, synthesised in numpy (no samples, no borrowed melodies).

## Rebuild everything

```bash
npm run build && npx vite preview --port 4173 --strictPort &           # the game (for gameplay and the logo)
npx vite build --config trailer/vite.config.ts
npx vite preview --config trailer/vite.config.ts &                     # the stage, on :4400
node trailer/scripts/capture-logo.cjs
bash trailer/scripts/render-all-cinematics.sh 30                       # ~3 h here at 1080p (resumable)
node trailer/scripts/capture-games.cjs                                 # ~1.5 h (all clips; or name some)
python3 trailer/scripts/audio/compose.py                               # ~80 s
python3 trailer/scripts/edit.py                                        # → exports/Toybox_Trials_Pip_Trailer_Preview.mp4
```

Frame rate: the frames are rendered at 30 fps and the export runs at 60 fps (each frame shown
twice), which keeps the render to a few hours on this CPU. For true 60 fps motion, render at 60
(`render-all-cinematics.sh 60`, `capture-games.cjs <clips> 60`) and set `"fps": 60` in
`edl.json`: about twice the render time, no other change.

## Adding the voiceover

1. Export the ElevenLabs narration as one file, lines in script order, with a short pause (about
   half a second) between lines. Save it as `trailer/audio/pip_voiceover.mp3`.
2. Run:
   ```bash
   python3 trailer/scripts/edit.py --voice audio/pip_voiceover.mp3
   ```
   The script splits the recording at its pauses, lays each line at its start time from
   `voice_timing.json` (a line that would overlap the previous one waits for it), ducks the music
   and effects under the voice, normalises the mix (-14 LUFS, -1 dBTP) and writes
   `exports/Toybox_Trials_Pip_Trailer_Final.mp4`. It prints where every line landed and how late
   any line is (also in `exports/voice_placements.json`), and warns if the narration outruns the
   picture.
3. If the pauses don't split cleanly into the 22 lines (two lines run together, or a long breath
   splits one), list the recording's ranges yourself in `voice_timing.json` → `"segments"`:
   `[[0.00, 3.10], [3.55, 4.40], …]`, one per line, in seconds.
4. If lines land late, retime the cut: lengthen shots in `edl.json` (each cinematic shot has half
   a second of extra frames after its end), move the music hits in `audio/cues.json` to the new
   times and run `compose.py` again, then `edit.py --voice …`. If it can't fit in 60 seconds, cut
   words rather than speeding Pip up: SCRIPT.md lists the cuts in order.

## Checking an export

```bash
ffprobe -v error -show_entries format=duration:stream=codec_name,profile,width,height,r_frame_rate,pix_fmt,sample_rate,channels -of compact trailer/exports/Toybox_Trials_Pip_Trailer_Preview.mp4
ffmpeg -nostats -i trailer/exports/Toybox_Trials_Pip_Trailer_Preview.mp4 -af loudnorm=print_format=summary -f null - 2>&1 | grep -E "Integrated|True Peak"
```
Expected: H.264 High, 1920x1080, 60 fps, yuv420p; AAC LC 48 kHz stereo; under 60 s; about
-14 LUFS, true peak under -1 dBTP.
