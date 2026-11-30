# "In This Town…": narration script, timings and storyboard

Narrator: **Pip**, the game's Pipwick: the Hub's wind-up tin songbird in a postman's cap (coral body,
cream belly, blue wings, brass key; `src/scene/Pipwick.tsx`, `docs/VOICE.md`). In the game he is the
self-appointed Welcomer of the Playroom. Two lines are trailer fiction, not game lore:

- **"I was the first bird ever made"**: proposed backstory; nothing in the game says it.
- **"I'm hosting"**: in the game, the Tournament Curator runs the Pavilion and Pipwick welcomes
  newcomers. Here Pip hosts. That's trailer comedy; the game is unchanged.

The table below is the original script, which the preview was timed to. The final cut uses the
recorded voiceover (`audio/pip_voiceover.mp3`, 35.1 s), cut into 24 phrases and placed by
`voice_timing.json`.

## As recorded (final cut)

The recorded wording differs slightly from the script: "Some are fast, some are clever",
"Pretty impressive, right?", "I've watched every tournament…" (the line "I've been here longer than
anyone" was not recorded) and "…contenders coming". No line lands late and nothing is sped up.

| In (s) | Phrase | Over |
|---|---|---|
| 0.60 | In this town, every toy dreams of being number one. | the Playroom |
| 4.30 | Some are fast, | Wind-Up Dash |
| 5.70 | some are clever, | Copycat Conductor |
| 6.82 | and some will do absolutely anything to win. | Hoop Clash → Pip's perch |
| 10.10 | And me? | Pip turns |
| 12.40 | I'm Pip. | spotlight on |
| 14.00 | I was the very first bird ever made. | |
| 16.60 | Pretty impressive, right? | |
| 19.0–21.5 | *(silence: the music runs down)* | |
| 21.60 | Well, not exactly. | |
| 24.10 | You see, | the Scoreboard |
| 25.50 | I've watched every tournament, | memory: the race |
| 27.30 | every champion, | |
| 28.50 | every ridiculous defeat. | memory: the sour note |
| 31.60 | And somehow, | memory: celebrating early |
| 33.60 | I've never won a single one. | memory: knocked out |
| 37.20 | But that's all right, | Pip perks up |
| 39.40 | because this time, | the Pavilion |
| 40.45 | I'm not competing. | |
| 41.50 | I'm hosting, | the big hit |
| 45.20 | and I've got a whole new batch of contenders coming. | gameplay |
| 49.40 | Including you. | Pip points |
| 51.30 | So, what do you say? | close-up |
| 53.10 | Think you've got what it takes to reach the top? | the finale |
| 55.60 | Welcome to Toybox Trials. | the title |

## Original script (the preview's timing)

| # | Scene | Target in (s) | Line | Delivery |
|---|---|---|---|---|
| 1 | 1 The Playroom | 0.6 | "In this town, every toy dreams of being number one." | hushed, storyteller |
| 2 | 1 | 4.3 | "Some are faster." | dry |
| 3 | 1 | 5.7 | "Some are smarter." | dry |
| 4 | 1 | 7.1 | "And some will do absolutely anything to win." | a little ominous |
| 5 | 2 Meet Pip | 10.1 | "And me?" | brightening, pleased with himself |
| 6 | 2 | 12.4 | "I'm Pip." | grand: the spotlight's on |
| 7 | 2 | 14.0 | "I was the first bird ever made." | grander still |
| 8 | 2 | 16.6 | "Sounds impressive, right?" | fishing for applause |
| — | 2 | 19.0–21.5 | *(music stops: hold the silence)* | |
| 9 | 2 | 21.6 | "Well… not exactly." | deflated, small |
| 10 | 3 Confession | 24.1 | "You see, I've been here longer than anyone." | confiding |
| 11 | 3 | 26.4 | "I've seen every tournament. Every champion. Every ridiculous defeat." | brisk list, over the gags |
| 12 | 3 | 31.6 | "And somehow…" | slowing |
| 13 | 3 | 33.6 | "I've never won a single one." | flat, honest |
| — | 3 | 36.0–37.0 | *(comic pause)* | |
| 14 | 4 Reveal | 37.2 | "But that's alright!" | perking right up |
| 15 | 4 | 39.4 | "Because this time…" | teasing |
| 16 | 4 | 40.6 | "I'm not competing." | |
| 17 | 4 | 41.5 | "I'm hosting." | triumphant, on the hit |
| 18 | 5 Challenge | 45.2 | "And I've got a whole new batch of contenders arriving." | showman, over gameplay |
| 19 | 5 | 49.4 | "Including you." | straight to camera |
| 20 | 5 | 51.3 | "So, what do you say?" | head cocked |
| 21 | 6 Invitation | 53.1 | "Think you've got what it takes to reach the top?" | warm challenge |
| 22 | 6 | 55.6 | "Welcome to Toybox Trials!" | big, on the logo |

Word budget: about 125 words in 58.5 s (about 2.1 words a second, with the pauses). If the
recording runs long, cut in this order rather than speeding Pip up:
1. Line 11 → "I've seen every tournament. Every champion." (−3 words)
2. Line 18 → "And I've got new contenders arriving." (−4 words)
3. Line 1 → "In this town, every toy wants to be number one." (−1 word)
4. Line 4 → "And some will do anything to win." (−1 word)

## Storyboard (preview cut)

`C` = cinematic shot rendered from the trailer stage (the real Playroom, Hub and Pipwick model,
scripted camera; `stage/shots.ts`). `G` = real gameplay recorded from the production build with bots
and real key input (`scripts/capture-games.cjs`). Memory shots carry a warm sepia grade and are
plainly staged: they are not gameplay.

| In–out (s) | Kind | Shot | What we see | Sound |
|---|---|---|---|---|
| 0.0–4.2 | C `room` | Fade up in the huge playroom; the camera glides down from the room to the tabletop toy town (the Hub). Toys potter about the plaza. | music box, ticks |
| 4.2–5.6 | G `dash` | Wind-Up Dash: racers sprinting down the course. "Some are faster." | pulse starts |
| 5.6–7.0 | G `copycat` | Copycat Conductor: the instruments light the sequence. "Some are smarter." | |
| 7.0–8.6 | G `hoopclash` | Hoop Clash: a team scrambles for the ball under the basket. "…anything to win." | |
| 8.6–10.0 | C `perch` | Over Pip's shoulder: he watches the plaza from the top of the Scoreboard. | |
| 10.0–12.0 | C `andme` | Front: Pip snaps round to camera with a hop. "And me?" | |
| 12.0–19.0 | C `heroic` | Low hero angle in the plaza: a toy spotlight clunks on, Pip puffs up, wings out, hops, turns his best side, leans in. | toy fanfare |
| 19.0–24.0 | C `awkward` | The spotlight sputters out. Pip is left mid-pose, deflates, glances left and right, shrugs. "Well… not exactly." | music runs down, silence, tiptoe |
| 24.0–26.0 | C `board` | Pip waddles up to the Scoreboard and gazes up at the champions; the picture warms into memory. | pizzicato groove |
| 26.0–28.6 | C `race` (memory) | Sports ground: the racers burst off the line; Pip starts late and faceplants. | bonk |
| 28.6–31.4 | C `notes` (memory) | Four instrument pads light gold, then coral; Pip pecks blue: red. He scratches his cap. | sour note |
| 31.4–34.2 | C `early` (memory) | Pip stops short of the finish ribbon to celebrate (confetti); a racer zips past and snaps the ribbon. Pip wilts. | flourish → womp |
| 34.2–36.0 | C `ko` (memory) | Centre circle: Pip braces; a giant marble rolls in and sends him spinning out of the ring. | boing |
| 36.0–37.0 | C `sheepish` | Back in the plaza: Pip droops, looking away. | comic pause |
| 37.0–39.2 | C `perkup` | Pip springs up, wings high. "But that's alright!" | build begins |
| 39.2–42.4 | C `pavilion` | Pip on the Tournament Pavilion's finial; its party lights flicker on; on "I'm hosting" they blaze, a spotlight hits him and confetti bursts. | big hit at 41.5 |
| 42.4–49.3 | G ×5 | Rapid cuts of real play: Red Light's STOP! catching a toy, Siege's chain lightning, Hoop Hustle's shots dropping in, Midnight Hunger, Wind-Up Dash's swinging rocket gates | main theme |
| 49.3–51.2 | C `you` | Pip turns from profile to the lens and points a wing. "Including you." | accent |
| 51.2–53.0 | C `whatsay` | Extreme close: head cocked. "So, what do you say?" | pull back |
| 53.0–58.5 | C `finale` | Pip on the Hub's fingerpost; the camera cranes up over the whole toy town; the Toybox Trials sign drops in at 55.5 with confetti; hold. | lift, title hit, button |
