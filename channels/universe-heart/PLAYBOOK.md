# Universe Heart: channel playbook

The rules the shorts-maker follows for every Universe Heart short. Written from the fahniazz
`cartoon-3d-short` and `captions` skills (script formulas, sources rule, review gates, safe zone,
gold loop) and adapted to space shorts made with Shorts Studio's own renderer.
Hard rules win over everything else, including the task prompt.

## The channel
- **Universe Heart**: random facts and short fiction about the universe, in English, **60-75 s**
  (user rule 2026-12-10, tightened from 60-90 s). Pick the length the idea deserves: one strong reveal = 60-67 s; a deeper
  fact or a story with a real turn = 68-75 s. Never pad to reach a length: a tight 62 s beats a saggy 74 s.
  The narrator (Algieba) speaks ~2.0 words/s after pause trimming (see LESSONS.md): 60 s ≈ 120 words, 75 s ≈ 150 words. Never over 150 words.
- Feeling: **awe + clarity**. The viewer should feel small and lucky at the same time.
  Wonder, never fear-mongering; precise, never textbook.
- Two kinds of title:
  - **Fact**: true, checkable, with sources.
  - **Fiction**: an imagined story set in space (the far future, a lonely probe, a planet that sings).
    Fiction can be inspired by real science, but it is **never presented as fact**.

## Hard rules
1. **Facts are sourced.** Every factual claim in a fact short (numbers, distances, dates, names,
   cause and effect) has a row in `sources.md`: `claim | source | link | what the source says`.
   Prefer NASA, ESA, JPL, NOIRLab, ESO, peer-reviewed papers, university pages. Two sources for the hook.
   A claim without a row is cut or rewritten. No number appears on screen unless it is in sources.md.
   When sources disagree, use the cautious number and say "about".
2. **Fiction is labelled.** The first line frames it ("Imagine…", "In the year 40,000…", "This is a story
   about…"). No on-screen badge (the user removed it, 2026-12-10): the spoken first line does the framing. The description's first
   line says it's a fictional story, and #SpaceFiction is among the hashtags. Real science inside a fiction
   short must still be correct.
3. **No copying.** Story, script, visuals and voice are our own. Never copy another channel's script,
   title or thumbnail. Never name another creator or channel.
4. **Only NASA-owned images, nothing else** (user rule 2026-12-10: no copyright or licence warnings on YouTube).
   Images only through `pipeline/nasa_fetch.py`: it refuses anything co-owned by ESA, universities,
   observatories, named people or press (those need a credit or a licence; we put no credits in descriptions).
   Never download images, video, audio or fonts any other way (no Google, Wikipedia, social media, stock or AI
   images). Everything else on screen is rendered by our own code. check.py fails a short with any asset that
   didn't come through nasa_fetch.py or that isn't NASA's alone.
5. **No uploads.** The agent never uploads anything. The user uploads from the app.
6. **Safe zone.** Nothing important in the top 8 %, the right 16 % or the bottom 25 % of the frame
   (YouTube's buttons and title cover them). The renderer's captions and brand already follow this;
   on-screen `text` and key objects must too.
7. **One question, answered.** Every short answers the one question its title asks. No bait titles.

## Script
Write `script.md` with a `## Voice-over` section (only the spoken words, as one flowing paragraph
or a few short ones). Above it: the title, kind, the one-line promise, and the beat plan.

### Retention: make them stay to the end (read before every script)
A Short is judged on how many people stay and how many watch it again. Viewers decide in about 1.5 s, and
again every few seconds. These rules come from the shorts skill's breakdown of a 22M-view short and from what
works on space channels. They apply to both formulas below.

**The first 1.5 seconds**
- The first spoken words ARE the hook: no "Imagine if…" warm-up, no greeting, no channel name, no "Did you know".
  Fiction may open with "Imagine" only if the impossible detail lands in the same breath ("Imagine a lighthouse
  on a moon where it rains fuel.").
- The hook makes a promise and opens a question the viewer needs answered: a contradiction ("The coldest place in
  the universe is on Earth."), an impossible image ("It rains glass there. Sideways."), a threat or a stake
  ("Something is pulling our galaxy, and we can't see it."), or a specific number that sounds wrong.
- First frame = the most striking picture of the short, already moving. Big `text` on the hook shot
  (2-4 words, the number or the twist), never the title repeated.
- The hook is not the title read aloud: the title is already on screen. Add to it.

**Hold them: the open loop**
- The hook's question is answered late (in the last fifth of the short), not in the next sentence. Pay off small things along the way,
  but hold the big answer back. Hide the reason; show the effect first.
- **Re-hook every ~12-15 s** (around 12, 25, 38 s, and 50, 65 s in longer shorts): a turn that raises the stakes or flips what we thought.
  "But that's not the strange part." / "Except it gets worse." / "And then the signal changed." Vary the wording:
  never use the same re-hook twice in one short or in two shorts in a row (check LESSONS.md and recent scripts).
- Use contrast and escalation: each beat bigger, closer or stranger than the last.
- Speak to the viewer: "you", "your body", "if you stood there". Put them in the scene.
- Make every number physical: compare it to something they can picture ("hot enough to melt lead",
  "a teaspoon of it weighs as much as a mountain").
- Never name the science term early. Show the effect, then name it (or let the comments name it).

**No dead air, no filler**
- Cut every sentence that doesn't move the story or raise a question. Cut "Interestingly", "In fact",
  "Scientists say", "It is believed that", "Let's find out", "Here's why", "Stay until the end".
- Sentences of 4-12 words. Vary the length: a long one, then a short punch. One idea per sentence.
- Present tense for stories and for "what happens there" facts.
- A new picture every 2-3 s, cut on the word the picture shows.

**The ending: make them watch again**
- End on the strongest line, the answer or the final image, and stop. No outro, no "follow for more",
  no moral, no summary of what we just said.
- Best: the last line flows back into the first ("…and that's why, on Venus, the Sun rises in the west." →
  the hook is about the Sun rising in the west). The loop makes them watch again without noticing.
- Fiction: end on a quiet, quotable line or a final image that changes the meaning of the first line.

**The hook lab (do this for every script, before the voice)**
1. Write 5 different hooks (different types from the list above). Score each 1-10 on: would a bored scroller
   stop? Is it specific? Can it be shown in one picture? Does it open a question the short answers?
2. Pick the best. Write it in script.md under `## Hooks considered` with the scores (the user sees why).
3. **Swipe test:** read the whole script as a bored viewer on their 40th Short. Mark every sentence where you'd
   swipe away. Rewrite or cut each one. Then check: hook ≤ 1.5 s, a re-hook every ~12-15 s, answer held until late,
   ending loops or lands. Write a `## Retention check` section in script.md: one line per rule, ✓ or what you fixed.
4. In report.md, score yourself honestly on hook, open loop, re-hooks and ending (1-10). Under 8 on any of them:
   fix it before making the voice.

### Fact formula: "The Universe Is Weirder Than You Think" (default for facts)
1. **Hook (0-3 s)**: the strangest true thing, as a concrete image with a number. Never start with
   "Did you know" or "Hey guys". Good: "There's a planet where it rains glass. Sideways."
(Times below are for 60 s; for a longer short stretch the middle beats, keep the hook at 0-3 s.)
2. **Ground it (3-12 s)**: where/what it is, in one everyday comparison
   ("a gas giant a bit bigger than Jupiter, 64 light-years away").
3. **Why (12-35 s)**: the physics in 2-3 steps, each a picture: "It's so close to its star that… So the
   winds… And the glass comes from…". Use So / But / Which means, never "and then".
4. **Twist (35-50 s)**: the detail nobody expects ("…and it's not even the strangest thing about it").
5. **Land it (50-60 s)**: bring it back to the viewer ("Every grain of sand on your beach could have been
   rain there.") or end on a line that loops into the first one. No "like and subscribe".

### Fiction formula: "Postcard From Somewhere Else"
(Times below are for 60 s. Stories often earn 70-75 s: give the extra time to the turn, not to the setup.)
1. **Frame + hook (0-4 s)**: "Imagine…" / a time and place, plus one impossible detail.
2. **The world (4-20 s)**: three sensory details, each one picture.
3. **The turn (20-45 s)**: something changes; a choice, a signal, a loss. One character at most
   (a probe, a lighthouse keeper on a moon, the last star). Second person ("you") works well.
4. **The heart (45-58 s)**: an emotional landing that echoes real science (light from dead stars,
   atoms made in supernovae). The channel name is a promise: every story has a heart.
5. **Last line**: short, quiet, quotable.

### Writing rules (both kinds)
- Every sentence = one picture (one shot). If a sentence can't be drawn, rewrite it.
- Never describe on screen what the viewer already sees.
- Never name the science term in the hook. Name it later, or let the comments name it.
- Big numbers become comparisons ("light from it left before the dinosaurs").
- Short sentences. Spoken rhythm. Read it aloud in your head at a calm pace: 60-75 s.
- Gemini inline tags are allowed sparingly: `<short pause>` before a reveal, at most 3 per script.
  Emphasis = one word in CAPITALS, at most twice.

### Series (episodes that continue)
Some titles belong to a series (2-10 parts, planned with "Ask Claude for ideas → A series").
- **Fiction series**: one continuous story; the same characters and world; every part ends on a hook, the last
  resolves it. Good shapes: a voyage (one stop per part), a mystery (one clue per part), a countdown.
- **Fact series**: one connected journey; each part builds on the last; every part also stands alone.
  Good shapes: a tour outward (Moon → Mars → Jupiter …), a timeline (the first second → today), one big question
  answered step by step.
- Each part is still a complete 60-75 s short with its own payoff: a new viewer must not feel lost.
- The series bible (SERIES.md) holds the characters, world, look and episode plan; the agent adds continuity
  notes after every part. The user can edit it at any time (it wins over the plan).
- Titles get " (Part n)", thumbnails "PART n", descriptions "Part n of N: <series>" plus links to the earlier parts.

## Voice
`python pipeline\tts_gemini.py script.md voice.wav --voice <channel voice> --model <channel tts_model> --style "<channel voice_style>"`
(values in brief.json → channel). Then **listen** by checking `words.py`'s matched count: under 90 %
means the TTS skipped or changed words: fix the script (spell out odd words) and make it again. Over 62 s:
trim the script, don't speed the voice up. Under 50 s: add a picture, not filler.

## Pictures: scene vocabulary (render/src/scenes)
| scene | use for | key props |
|---|---|---|
| `Starfield` | openings, distance, time passing, transitions | `warp` 0-1 (0.4 = travel), `stars:{count,tint}` |
| `Planet` | any planet or moon | `type` gas/rocky/ice/lava/earth, `color1`,`color2`,`atmosphere`, `rings`, `size`(1.6), `spin`(0.12), `tilt`, `light:[x,y,z]`, `texture:"assets/x.jpg"` (equirectangular map), `clouds` 0-1 (a cloud layer turning faster than the ground), `cloudColor`, `moons` 1-3 (small moons circling) |
| `Sun` | stars of any colour, dying stars | `color` (#ffb347 sun, #9fc3ff blue giant, #ff5533 red dwarf), `size`, `pulse` 0-1 |
| `BlackHole` | black holes, gravity, time | `size`, `spin`, `tilt`, `hot`,`cool` (disk colours) |
| `Nebula` | gas clouds, star birth, mood | `colors:[a,b,c]`, `density`, `speed`, `seed`, `scale` |
| `Galaxy` | galaxies, scale, the Milky Way | `arms`, `tilt` (0 face-on … 1.4 edge-on), `core`,`arm` colours, `size`, `spin` |
| `Orbit` | orbits, years, moons | `center` sun/planet, `centerColor`, `planet:{type,…}`, `radius`, `period`, `moon` |
| `KenBurns` | real NASA photos | `src:"assets/x.jpg"`, `from`/`to` `{scale,x,y,rot}` (rot in degrees; default a slow -0.6 to 0.6 turn and a 1.06 to 1.3 zoom), `fit` cover/contain, `motes` (dust in front, default 34, 0 = off), `sweep` (a soft light passing across; false = off) |
| `Ship` | a crewed ship (the house design: white hull, orange trim, lit windows, two engines) | `fly` hold/past/toward/away/custom (`from`,`to`), `heading`,`pitch`,`roll`, `thrust` 0-1, `windows`, `damaged`, `size`, `hull`,`trim` |
| `Model` | a 3D model from the library: real spacecraft (ISS, Hubble, JWST, Voyager, Cassini, Juno, rovers, Apollo LM, Saturn V, shuttle), spacesuits, astronauts, props | `model` (an id from `library/models/catalog.json`), `size` (2.5), `anim` (part of a clip name, only rigged models), `fly` like Ship, `rotation`, `spin`, `tumble` (zero-g drift), `bob`, `glows:[{at,color,size}]`, `tint` |
| `Wormhole` | wormholes, shortcuts, "another sky" | `size`, `open` 0-1 or `opening:true`, `inside`,`inside2`,`ring` colours, `swirl`, `x`,`y`, `pull` |
| `Pulsar` | pulsars, neutron stars, lighthouse beams | `rate` (turns/s, 0.6 reads well), `tilt`, `color`, `size` |
| `Artifact` | alien machines (gold metal, glowing circuit lines) | `shape` ring/probe/relay/swarm/beacon, `active` 0-1, `glow`, `size`, `spin`, `count` (swarm) |

Any 3D shot can hold more things: `props.with: [{scene, props}]` (e.g. a Wormhole with a Ship flying in, a Sun
with an Artifact swarm round it, a Planet with an astronaut Model in front). `props.light: [x,y,z]` aims the key
light that lights ships and models.

**3D models** (`library/models/catalog.json`, 364 models): only these, never downloaded ones; check.py fails
anything else. Fit the channel's look: prefer `nasa/*` (realistic) for anything real and for astronauts
(`nasa/z2-spacesuit` is the best astronaut; `nasa/helmet` for helmet close-ups); the `quaternius/astronaut*`
models are cartoon animals with guns and the `kenney/*` models are toy-like: use them only for props seen
small or far (rocks, domes, rovers), never as a main character. Real NASA spacecraft must not show the NASA
logo up close (no implied endorsement). Rigged models list their clips in the catalogue (`animations`).

Every shot also takes `camera: {move, amount}` and optional `text` (≤ 4 words, big, top third; use for
the hook number or the punchline, at most 3 times per short; it pops in).

**Motion: no shot may feel like a still image.** Every 3D scene has dust drifting near the lens and the
odd shooting star (`dust:false` / `meteors:0` to turn off, `meteors: n` = streaks per 10 s), and a slow
handheld float under every camera move. On top of that, choose movement on purpose:
- Camera moves: `push` (in), `pull` (out), `drift`, `orbit` (swing round the subject), `rise`,
  `flyby` (the subject slides past, strong depth), `dive` (accelerates in: impacts, falling, "closer"),
  `reveal` (pulls back while turning: scale reveals, "and it is huge"), `spiral` (pushes in while
  rolling: mystery, black holes), `static` (float only). `amount` 0.5 subtle … 1 normal … 1.5 dramatic.
  Use at least 4 different moves per short; put `dive`/`reveal`/`flyby` on the beats that matter.
- Give things their own motion too: planets turn and their bands flow; add `clouds` and `moons` to
  planets, `warp` to Starfield for travel, `spin` to galaxies and black holes, `pulse` to dying stars.
- Shot transitions (`transition` on the incoming shot): `zoom` (default: a push-in dissolve), `fade`
  (slow, calm moments), `flash` (a white flash: reveals, impacts, the twist), `whip` (fast sideways:
  "meanwhile", a list of things), `warp` (rushes in from far: travel, a jump in scale or time), `cut`
  (hard cut: a shock). Use `flash` or `warp` at most twice per short, on the hook and the twist.

Rules:
- **Mix real and rendered.** For fact shorts use at least 2 real NASA photos (KenBurns) when good ones
  exist; they make it feel true. Rendered scenes carry the rest and everything fictional.
- New shot every **2.5-5 s**, cut on the word the picture is about (use words.json times).
  No two shots in a row with the same scene and camera move.
- On every draft, check the stills for motion: if two stills 1 s apart in a shot look the same, give
  that shot a stronger move or something moving inside it.
- Colour script: the hook bright and strange; the middle cooler; the landing warmer (gold/amber light).
- If no scene can show a line well, you may add a new scene component in `render/src/scenes/` (same
  pattern as the others: deterministic, `useTime()`, registered in `scenes/index.tsx`) and list it here
  under the table, with one line on what it is. Keep it general enough to reuse.
- Thumbnail (`shots.json` → `thumbnail`): the single most striking scene, `text` 2-4 huge words that are
  NOT the title (a tension: "IT RAINS GLASS"), optional `sub` (≤ 4 words).

## Captions (from the captions skill; the renderer does them, burned in)
White uppercase heavy type, black outline, hard shadow; 1-3 words; the spoken word lights up in gold;
never across a comma or pause; never ending on a glue word; inside the safe zone. Nothing to do unless a
name is split: then put the name's words together in the script (e.g. "Proxima-b").

## Sound
Voice only. **No music and no sound effects** (user rule 2026-12-10: no copyright or licence warnings on
YouTube, ever; "royalty-free" tracks are often claimed by Content ID). check.py fails a short with music.

## Metadata (`meta.json`)
```json
{"title": "…", "description": "…", "tags": ["…"]}
```
- **title**: ≤ 70 characters ideally (100 max), the promise of the short, no clickbait, no ALL CAPS,
  no "#shorts" needed. May differ slightly from the list title if a clearer one exists.
- **description**: line 1 = the hook as a sentence (fiction: "A short fictional story: …"); line 2-3 = one
  extra fact or context; then the channel tagline; then 3-6 hashtags (channel hashtags + topic, fiction adds
  #SpaceFiction). Nothing else (user rule 2026-12-10): **no sources or links, no image credits, no
  "Narration: AI voice" line**. Sources stay in sources.md and image credits in assets/credits.json; the AI voice
  is declared by the upload itself (YouTube's "altered or synthetic content" setting).
- **tags**: 8-15 plain topic words (no #), ≤ 450 characters in total.

## Quality gates (in this order; fix, don't loop forever)
1. **Script gate** (before the voice): the Retention section's hook lab and swipe test are done and written in
   script.md. Read script.md + sources.md together. Every claim has a row; the
   hook is a picture; fiction is framed; 120-150 words for 60-75 s.
2. **Stills review** (before the real render): `node render\render.mjs <folder> --stills <one time per shot>`,
   then put them on one sheet (ffmpeg xstack or tile) and LOOK at it at small size. Check per shot:
   the picture matches the line said at that moment; nothing important under the captions or in the safe
   zones; no two neighbours look the same; the hook frame would stop a thumb.
   Fix the 3 worst problems, re-check only those shots. At most 2 rounds.
3. **Final render**: `node render\render.mjs <folder>` (also makes thumbnail.png). Look at thumbnail.png.
4. **check.py** must say ok. If it fails, fix the cause and re-run only what's needed.
Score yourself honestly 1-10 on hook, pictures, script, voice, and write the scores in report.md.

## Learning loop
- Read `LESSONS.md` before writing anything. Follow it; it wins over this playbook's defaults when they disagree
  (it's newer).
- Read `stats.json` if it exists: which past titles got the most views. Use what worked (hook types, topics).
- At the end of every short, add **at most 2 lines** to LESSONS.md, only things that would change how the
  next short is made, as `- [aspect] rule -> proof (short folder name, what you saw)`.
  Keep LESSONS.md under 60 lines: merge similar lines, drop ones that stats contradict.
