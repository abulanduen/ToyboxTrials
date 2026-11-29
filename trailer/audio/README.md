# Toybox Trials trailer: score and sound effects

All audio here is **original and synthesised in code** (Python + numpy) by
`trailer/scripts/audio/`. It uses no samples, loops, sound libraries or recordings, and it
doesn't copy or imitate any existing melody. The tines, plucks, brass, membranes,
wood, clicks, air and squeaks are all additive, modal or filtered-noise models
built from scratch, so the score is safe for a public upload. Pip's motif (D G F#-G B | A#-B D | C B A F# | G) was written for this
trailer.

## Files

| File | What it is |
|---|---|
| `cues.json` | The cue sheet: every scene boundary and hit time the score is fitted to, plus the estimated narration windows. |
| `music.wav` | The mastered score. 48 kHz, 24-bit stereo, exactly `end` (58.5 s) long. |
| `stems/melody.wav` | Music-box lead, glockenspiel doubling, fanfare trumpet lead, the tiptoe line. |
| `stems/rhythm.wav` | Pizzicato bass and chords, woodblock, temple blocks, toy snare, clockwork ticks, groove timpani. |
| `stems/accents.wav` | Hits and stings: fanfare low brass and timpani, toy bells, shimmer "crashes", rolls, risers, the four gag stings, the "Including you" stab, the title hit and the button. |
| `stems/pads.wav` | Soft string pads and beds. |
| `sfx/*.wav` | Individual effects, 48 kHz / 24-bit stereo, each peak-normalised to -3 dBFS. |
| `sfx_track.wav` | The effects placed at their cue times on one 58.5 s stereo track, mixed to sit under the music. |
| `preview_music_plus_sfx.wav` | A quick listening mix of music and sfx_track, with a safety limiter. |
| `render_report.json` | Measured loudness and peaks, tempos, silence checks, sfx placements and hit offsets from the last render. |

The four stems use the same master gain, compressor and limiter curve as the mix,
so **stems summed = music.wav**. The measured residual is -132 dBFS. Duck or rebalance them freely.

### Sound effects

| File | Sound | Hit offset* |
|---|---|---|
| `wind_up.wav` | A clockwork key winding: 7 ratchet turns with rising spring tension | 0.05 s |
| `wind_down.wav` | The spring running down: the clicks slow and drop in pitch, then a slack clunk | 0 |
| `clockwork_tick.wav` | 2 s of loopable tick-tock (4 Hz) with a faint gear whirr | 0 |
| `spotlight_on.wav` | A clunky toy spotlight switch (ka-CHUNK), then a flickering electrical hum | 0.05 s |
| `stumble_bonk.wav` | Trip-trip of tiny feet, a hollow plastic BONK, dizzy little stars | 0.25 s |
| `sour_note.wav` | A music-box tine playing the wrong note and sagging out of tune | 0 |
| `deflate_womp.wav` | A toy balloon deflating with a squeal, then a rubbery "womp" with a muted toy trombone | 0.45 s |
| `boing_wobble.wav` | A spring doorstop "boi-oi-oi-oing" whose wobble slows down | 0 |
| `whoosh.wav` | Air sweeping up and past, panning left to right | 0.8 s (peak) |
| `title_hit.wav` | A reverse swell, sub thump, toy-box lid clack, bright bell cluster and sparkle tail | 0.35 s |
| `crowd_toys_cheer.wav` | A tin-toy "crowd" of rubber squeaks, tin clicks, little bells, kazoo toots and clockwork whirrs. No voices. | 0 |
| `wing_flap.wav` | Little tin wings: air puffs with a metallic flutter | 0 |
| `tiny_footsteps.wav` | Tiny plastic feet pattering across a tabletop | 0 |
| `pop_confetti.wav` | A party-popper pop and a shower of paper confetti | 0 |

\*The hit offset is the moment inside the file that should land on the picture cue.
`sfx_track.wav` already accounts for it.

### What sfx_track.wav contains (with the default cues)

| Time | Effect | Time | Effect |
|---|---|---|---|
| 4.9 | tiny_footsteps (toys start competing) | 32.7 | deflate_womp (womp lands at gag + 0.5 s) |
| 10.15 | wing_flap (Pip flutters in) | 35.0 | boing_wobble |
| 12.0 | spotlight_on (the clunk lands on the fanfare) | 37.1 | wind_up (Pip perks up) |
| 19.0 | wind_down (the comic drop-out) | 41.5 | pop_confetti + crowd_toys_cheer ("I'm hosting") |
| 21.55 | tiny_footsteps, softer (the tiptoe) | 45.0 | whoosh (into the gameplay cuts) |
| 26.6 | stumble_bonk | 53.05 | wing_flap (the invitation) |
| 29.4 | sour_note | 55.5 | whoosh + title_hit |
| | | 57.65 | crowd_toys_cheer, small |

## Re-rendering after the edit changes

1. Edit `trailer/audio/cues.json`. Times are seconds from the first frame. Keep the order of the
   cues. Replace `voice_windows` with the real narration line timings once the voiceover exists.
   The score dips its 300 Hz–3 kHz band by `voice_dip_db` inside those windows. Use `[]` to turn the dip off.
2. From the repo root, run:

   ```bash
   python3 trailer/scripts/audio/compose.py          # about 90 s; everything
   python3 trailer/scripts/audio/compose.py --no-sfx # music + stems only
   ```

   You need Python 3 and numpy. ffmpeg is optional: it calibrates the final loudness and
   provides the measurements in the report. Renders are deterministic because every seed is fixed.

### How the score adapts to the cues

- **Scene 1** is in 3/4. The bar length is chosen so that a whole number of bars fills the scene and
  the pulse starts on a bar line. The melody is anchored to resolve into Scene 2.
- **The fanfare** always has 11 beats, stretched from `scene2_fanfare_hit` to `scene2_fanfare_end`.
  The strut that follows keeps the same beat.
- **The drop-out:** at `scene2_dropout` the whole Scene 2 layer (reverb included) slows to a halt in
  0.7 s, like a music box running out of spring. It stays truly silent until `scene2_tiptoe_start`.
- **The tiptoe** is anchored backwards from `scene3_confession_start` so that it lands on the groove's first downbeat.
- **The comedy groove** fits whole bars between the confession start and the pause. Each gag cue cuts the groove
  out for a comic stop-time, fires its sting, and the groove comes back on the grid. The celebration
  womp lands at `scene3_gag_early_celebration` + `..._womp_offset`. The knockout sting fades into the pause.
  A single tiny cricket tick plays in the pause.
- **The build** fits an even number of beats from `scene4_reveal_start` to `scene4_hosting_hit`.
- **The main theme to the end** follows a tempo map pinned to the hosting hit, challenge start, "Including you"
  accent, lift, title hit and button. Each span gets an even number of beats near 135 BPM. The last span is
  a natural ritardando into the button.

## Measured loudness (last render, default cues)

Measured with `ffmpeg -af loudnorm=print_format=json` (BS.1770):

| File | Integrated | True peak | LRA | Length |
|---|---|---|---|---|
| `music.wav` | **-16.0 LUFS** | **-1.9 dBTP** | 10.7 LU | 58.500 s |
| `sfx_track.wav` | -22.7 LUFS | -6.1 dBTP | 18.6 LU | 58.500 s |
| `preview_music_plus_sfx.wav` | -15.6 LUFS | -1.4 dBTP | 11.0 LU | 58.500 s |

Other measurements from the last render:

- `music.wav` has no clipped samples. The DC offset is below 1e-6. The limiter never engaged (0 dB gain reduction):
  -16 LUFS was reached with headroom to spare.
- The comic drop-out, 19.75–21.45 s, is digital silence: RMS -150 dBFS.
- The comic pause, 36.05–36.95 s, measures RMS -56 dBFS, with a peak of -32 dBFS from the single cricket tick.
- The final 50 ms measure RMS -65 dBFS: the score rings out to silence at 58.5 s.

The numbers above are for the default cues. Check `render_report.json` after each re-render.
