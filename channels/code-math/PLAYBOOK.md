# โค้ดวันละโค้ด: channel playbook

The rules the shorts-maker follows for every โค้ดวันละโค้ด short. Hard rules win over everything else,
including the task prompt.

## The channel
- **โค้ดวันละโค้ด**: coding-interview problems solved, and maths and computer-science ideas explained, 
  **60-90 seconds**, **in Thai** (see Language) (user rule 2026-12-11, replaces "up to 3 minutes"; check.py
  enforces channel.json "length" 60-90 s). Aim for ~75 s. Never pad, and cut anything that repeats: one example,
  one cost picture, one compact code. Re-hook every ~12-15 s.
  Budget ~650-950 Thai letters (no spaces) for the whole script (LESSONS: ~10-12 letters/s).
  Thai is timed in seconds, not words: see Language for the letter budget.
  Code is **walked line by line** (user rule 2026-12-11): each line is written on the board as the voice explains
  what it does and why (not reading the symbols aloud). Keep solutions to **at most 6 lines of at most 24
  characters** (short names: `lo`, `best`, `p`) so the code is big enough to read on a phone.
- Feeling: **the "aha" click**. The viewer should feel clever, not lectured. Confident, warm, a little playful.
- Two kinds of title:
  - **Problem**: one real, numbered LeetCode problem (mostly; occasionally another site such as Codeforces or
    HackerRank; the title's notes say which). One coding problem (arrays, strings, hash maps, two pointers, sliding window, stacks, trees,
    graphs, binary search, DP, …): the slow idea, the insight, the fast solution, proven on screen.
  - **Concept**: one idea from maths or computer science (Big-O, recursion, primes, probability, a proof without
    words, how hashing works…), shown, not told.

## Language: Thai (this channel speaks Thai)
- The voice-over, on-screen board text, notes, thumbnail text and metadata are in **natural spoken Thai**: like a
  friendly tutor talking to a friend (ใช้ "เรา", "คุณ"; ending particles sparingly). Not textbook Thai, not translated
  English.
- Keep in English what Thai developers say in English: code, variable names, problem names ("Two Sum"), and terms
  like array, hash map, pointer, loop, index, Big O ("โอเอ็น" is fine to say for O(n)). Write those words in Latin
  letters in the script so the captions show them that way.
- Numbers in the script: write them as digits only when they appear on screen too; otherwise spell them in Thai.
- Length: Thai is measured in seconds, not words. Budget about 10 Thai letters (no spaces) per second as a first guess (e.g. ~1,200 for 2 minutes),
  then measure the first take and record the real rate in LESSONS.md (letters per second after the pause trim).
- Timing: `words.py` reads the language from brief.json and matches Thai letter by letter; its `matched` and
  `script_words` counts are letters. Under 85 % matched: listen for skipped lines.
- Thumbnail text: 2-5 Thai words (or a short mix like "รอบเดียวจบ O(N)").
- Metadata: Thai title in the form "LeetCode ข้อ 1: Two Sum ใน 1 รอบด้วย Hash Map" (see Metadata), Thai description;
  tags mix Thai and English ("leetcode", "อัลกอริทึม", "เขียนโปรแกรม", "python").

## Hard rules
1. **Only problems with a known, proven answer** (user rule 2026-12-11). Pick problems whose correct solution
   is already published and well established (an official editorial, or the widely accepted solution with its
   complexity). Before anything else, write in report.md where the known solution comes from (link) and its
   approach + complexity; our solution must match it. Never pick brand-new contest problems, premium/locked
   problems, or anything whose answer is disputed or unclear. If you can't confirm the known answer, stop and say so.
2. **The code works.** For a Problem short, the solution is written and tested before the script
   (`code\solution.py` + `code\test_solution.py`, run with Python, all passing; check.py runs the tests again).
   `test_solution.py` must also check the solution against a simple brute force on at least 200 random small
   inputs (fixed random seed), plus the examples and edge cases (empty, one element, duplicates, negatives…).
   The code on screen is that exact code (it may be shortened for the screen only by removing comments).
   Complexities said aloud must be right for that code.
3. **Our own words, our own examples.** Never copy a problem statement, its examples, constraints, title art or
   any code from LeetCode or any other site or book. Describe the task in our own words, make our own example
   inputs. A problem's common name ("Two Sum", "Valid Parentheses") may be said and used in the title; you may
   say "a classic interview problem". Never show any site's logo, UI, screenshots or colours, and never imply
   the short is made by or with any company.
4. **Concepts are correct and sourced.** Every claim in a Concept short (a theorem, a number, a date, who
   discovered what) has a row in `sources.md`: `claim | source | link | what the source says`. Prefer textbooks,
   university course pages, papers, official language docs. Maths shown on screen must be right; check any
   formula by computing a small case.
5. **No outside media.** No images, video, music, sound effects or fonts from anywhere. Everything on screen is
   drawn by the renderer's own scenes. No stock, no AI images, no screenshots. check.py fails music and any
   asset it can't account for.
6. **No uploads.** The agent never uploads anything. The user uploads from the app.
7. **Safe zone.** Nothing important in the top 8 %, the right 16 % or the bottom 25 % of the frame. The teaching
   scenes sit in the middle band by default; keep code lines ≤ 34 characters so the code is big enough to read
   on a phone.
8. **One question, answered.** Every short answers the one question its title asks. No bait titles.

## Script
Write `script.md` with a `## Voice-over` section (only the spoken words). Above it: the title, kind, the
one-line promise, and the beat plan.

### Retention (read before every script)
**The first 1.5 seconds**
- The first spoken words ARE the hook: no greeting, no channel name, no "In this video", no "Today we'll solve".
- Hook types that work for code and maths: a wrong-looking claim ("This loop is faster than the one with no
  loop."), a challenge ("You have one pass and no extra memory. Find the duplicate."), a cost ("The obvious
  answer takes eleven days on this input."), a trick with a number ("Add every number from 1 to 100 in two seconds.").
- First frame = the problem already moving: an array lighting up, code typing, a curve shooting up. Big
  `text` (2-4 words) on the hook shot: the challenge or the number.

**Hold them: the open loop**
- Show the naive way first and let it fail visibly (the slow curve, the timer, the nested loop). Hold the
  insight back until about the middle; the payoff (tests passing, the fast curve) comes in the last fifth.
- **Re-hook every ~12-15 s**: "But there's a catch." / "Here's the trick." / "Now watch the pointers." Vary it.
- Speak to the viewer: "you", "your loop", "if you tried this in an interview".
- Make cost physical: "a million checks", "faster than you can blink", "a list as long as a phone book".
- Name the technique after showing it ("that's called a sliding window"), not before.

**The hook IS the cover question** (user rule 2026-12-11): the first spoken line and the first board text say
the same question as `thumbnail.question` (same words, same example), so a viewer who tapped the cover gets the
question they came for in the first second.

**Ask the viewer once** (user rule 2026-12-11): right before the trick is revealed, one line that invites a guess,
e.g. "หยุดคิด 3 วิ ถ้าเป็นคุณจะทำยังไง พิมพ์ในคอมเมนต์" (vary the words), on a Talk shot with the teacher in
`think`. Then reveal. Exactly once per short, never at the end.

**The ending**
- End on the payoff or a one-line rule the viewer can reuse ("When you see pairs, think hash map."), then stop.
  No outro, no "follow for more", and **no teaser of the next video, even in a series** (user rule 2026-12-11;
  this overrides the agent's series ending rule). Best: the last line answers the hook's question in the hook's words.

**The hook lab (every script, before the voice)**: write 5 hooks, score them 1-10 (would a bored scroller stop?
specific? one picture? opens a question?), keep the best under `## Hooks considered`. Then the **swipe test**:
mark every sentence a bored viewer would swipe on, fix it, and write `## Retention check` (one line per rule).

### Problem formula: "The Simple Way, What It Costs, The Better Way" (user rules 2026-12-11)
Times are shares of the short (a 75 s short: multiply by 75 s). The hook is always in the first 3 s.
For 60-90 s: ONE cost picture only. Show the slow way's cost with the `Compare` race at step 7 (skip the separate
`Complexity` graph in step 4: just say the count over the brute-force Array), and keep the Card to one shot.
1. **Hook (first 3 s)**: the challenge in one line, with the constraint that makes it hard.
2. **The task (~8 %)**: in our own words, with our own small example (Card, then the data on screen).
3. **The simple way (~15 %)**: the obvious solution a beginner would write, shown and allowed: animate it on the
   data (Array with i/j pointers, a short brute-force `Code` walk). It works, and say so.
4. **What it costs (~12 %)**: count its work out loud in plain words, step by step: "n numbers; for each one we
   check the other n; that's n times n, n squared: O(n²)". Make it physical with a real number ("ถ้ามี 10,000 ตัว
   = 100 ล้านครั้ง"). Use `Complexity` (show only the curves you talk about) or the counter in `Compare`.
   Also say the space it uses when it matters.
5. **The better way (~15 %)**: the one insight that removes the wasted work, shown on the same data (the map
   fills, the pointers move, the window slides). Say exactly WHICH work it removes.
6. **The code, line by line (~25 %)**: `Code` with `walk`: every line written as you explain it (≤ 6 lines).
7. **Cost compared (~12 %)**: `Compare`: simple vs better side by side (code, Big-O, step counters racing for the
   same n, the verdict "เร็วกว่า 10,000 เท่า"). Say the new time AND space complexity and why (each lookup is O(1),
   one pass over n → O(n)); be honest about any trade-off (more memory).
8. **Proof + rule (last ~8 %)**: `Tests` pass, then one reusable rule ("เจอโจทย์หาคู่ ให้นึกถึง Hash Map"). Stop.

**Explaining complexity (every Problem short; Concepts when they're about algorithms):** always derive it, never
just announce it. Count what the code does in words (loops inside loops multiply; one loop over n is n; halving
each time is log n; sorting first costs n log n). Name the Big-O only after the counting, and say it in Thai with
the English symbol ("โอของเอ็นกำลังสอง, O(n²)"). Compare with a number of steps for one realistic n.

### Concept formula: "See It, Then Name It"
1. **Hook (0-3 s)**: the surprising result or question, as a real-life situation (see Real-life stories).
2. **Small case (3-20 s)**: work it on the real objects (Items, Tiles, Array with `item`), then the numbers.
3. **The pattern (20-45 s)**: why it works, in 2-3 PICTURES, not algebra (Tiles beats `k | a` lines).
4. **The name (45-60 s)**: now name it, with at most one short formula (Math scene) and the 3-line code.
5. **Why it matters (60-75 s)**: where the viewer meets it; end on the reusable idea.

### Real-life stories (user rule 2026-12-11)
Tell every problem with **real things people know** instead of bare numbers, and keep the SAME story from the
cover question through the hook, the example and the ending. The numbers stay (on tags, on the objects), the
story makes them matter. Pick one story per short; never mix two. Examples:
| Problem shape | Story | Scenes |
|---|---|---|
| best buy/sell, max difference | durian / mango prices at the market each day (฿) | Array `item: "durian"`, values = prices |
| matching brackets, undo, LIFO | a pile of plates; boxes inside boxes; shoes off before socks | Stack `item: "plate"` or `"box"` |
| GCD / equal groups | fruit gift baskets (ส้ม 252, แอปเปิ้ล 105 → most identical baskets); biggest floor tiles | Items, Tiles |
| pairs that add to a target, sorting colours | pool balls | Array `item: "ball"` (numbers drawn on the balls) |
| counting / sums | eggs in trays, coins in a jar | Items `item: "egg"` / `"coin"` |
| queues, BFS | the line at 7-Eleven | Queue `item` |
| prefix sums, running totals | a money bag that grows day by day | Array `item: "bag"` |
Object kinds: orange, apple, mango, durian, ball, coin, plate, box, basket, book, bag, egg, cup. Values on
`ball`/`coin` are drawn on the object; the others get a chalk tag under them (prices, counts).
The code still uses the plain names (`prices`, `s`): say once "ราคาทุเรียนก็คือ array prices" and move on.

### Writing rules
- Every sentence = one picture. If a sentence can't be drawn, rewrite it.
- Say symbols as words: "n squared", "O of n log n", "i plus one". Write numbers as spoken ("one million").
- Short sentences (4-12 words). Present tense. One idea per sentence.
- `<short pause>` before a reveal, at most 3 per script. Emphasis = one word in CAPITALS, at most twice.

### Series
- **Problem series**: one pattern across problems (easy → medium → hard), each part a complete short that also
  stands alone. No teaser at the end (user rule 2026-12-11).
- **Concept series**: a short course; each idea used by the next.
- Titles get " (Part n)", thumbnails "PART n", descriptions "Part n of N: <series>".

## Voice
`python pipeline\tts_gemini.py script.md voice.wav --voice <channel voice> --model <channel tts_model> --style "<channel voice_style>"`
(values in brief.json → channel). Check `words.py`'s matched count: under 90 % means the TTS skipped or changed
words (spell out symbols). Cap pauses over 0.6 s at 0.5 s (see LESSONS.md). Over 76 s: trim the script.

## Pictures: scene vocabulary (render/src/scenes/edu)
All teaching scenes draw on a dark board (drifting dot grid, faint floating symbols) in the channel colour, take
`camera: {move, amount}` (push, pull, drift, dive, reveal, rise, flyby, orbit, static) and optional `text`.
**Times inside props (`at`, `from`, `to`) are absolute seconds on the short's timeline (words.json)**, so a step
lands on the word that names it. Most take `label` (a name above) and steps with a `note` (a line under).

| scene | use for | key props |
|---|---|---|
| `Talk` | big handwritten lines (hook, rule, ending) | `lines: [{text, at, color, size, mark}]`, `align`, `top` (chalkboard channels) |
| `Card` | the task in our own words, at the start | `heading`, `badge` Easy/Medium/Hard, `lines` (2-4 short lines), `example: {input, output, why}`, `from`, `gap` |
| `Code` | the solution, written line by line | `code` (\n between lines, ≤ 24 chars a line, ≤ 6 lines: short code is drawn big), `lang`, `title`, **`walk: [{at, line, to?, note?, lines?}]`** (the whole code is on the board from the start; at `at` the lines after the previous step up to `to ?? line` light up and `note` shows; lines are 1-based; the default for solutions. Keep the Code shot on screen ≥ 2.5 s after the last step so viewers can read it), or `type: {from, to}`, `highlight: [{at, lines, note}]` |
| `Array` | arrays, strings, two pointers, sliding window, sorting | `values`, `label`, `steps: [{at, pointers:{l:0,r:5}, swap:[a,b], set:{"3":7}, mark:{"2":"found","0-1":"dim"}, window:[l,r], note}]`, **`item`** (a real object per value: see Real-life stories) |
| `Grid` | DP tables, matrices, boards | `values` (2D, null = empty), `rowLabels`, `colLabels`, `reveal: {from, to, order}` (fills cell by cell), `steps: [{at, cells:[[r,c,value?]], color, arrows:[[[r1,c1],[r2,c2]]], note}]` |
| `LinkedList` | linked lists, reversal, fast/slow pointers | `values`, `steps: [{at, pointers:{prev:null,curr:0}, link:{"1":0}, mark, note}]` |
| `Stack` / `Queue` | brackets, monotonic stacks, BFS queues | `items`, `steps: [{at, push:v}, {at, pop:true}, {at, note}]`, **`item`** (plates / boxes / books / coins instead of cells) |
| `HashMap` | seen-sets, counts, memo tables | `entries`, `steps: [{at, set:[k,v]}, {at, get:k, hit?}, {at, note}]` |
| `Tree` | binary trees, BSTs, recursion trees | `nodes` (level order with null, like [3,9,20,null,null,15,7]), `grow: {from, to}`, `steps: [{at, mark:{"9":"visited","#3":"found"}, edge:[3,9], note}]` |
| `Graph` | graphs, BFS/DFS, shortest paths | `nodes` (ids, or {id,x,y} 0..1), `edges: [[a,b,weight?]]`, `directed`, `steps: [{at, mark, edge:[a,b], queue:[…], note}]`, `queueLabel` |
| `Math` | formulas, derivations | `lines: [{tex, at, color}]` (stacked) or `steps: [{at, tex, note}]` (one line that changes), `highlight: [{at, line}]`, `size` (LaTeX via KaTeX) |
| `Plot` | functions, growth, probability curves | `fns: [{expr:"x^2", label, color, at, draw}]` (expr: + - * / ^, sin cos tan exp log ln log2 sqrt abs floor, pi, e; implicit 2x), `x:[min,max]`, `y:[min,max]`, `points: [{x,y,label,at}]`, `highlight: [{at, fn}]` |
| `Compare` | simple way vs better way and what each costs | `left`/`right`: `{title, code?, big:"O(n²)", steps:"n^2", space?, note?}`, `n` (10000), `unit` ("ครั้ง"), `from`, `rightAt`, `raceAt`, `race`, `verdict` |
| `Items` | real objects counted (the hook "ส้ม 252 ลูก") | `rows: [{item, count, label, at, max?, color?}]` (up to `max`=12 objects pop in, then "× count"), `label`, `steps: [{at, note}]` |
| `Tiles` | biggest square tiles on an a × b floor (Euclid / GCD you can see) | `a`, `b`, `at` (first tile), `every` (s per tile, 0.6), `unit` ("ซม."), `label`, `steps: [{at, note}]`; the last round's square is yellow |
| `Complexity` | "how fast is it" | `show` (["1","log n","n","n log n","n^2","2^n"]), `from`, `highlight: [{at, fn:"n log n"}]` |
| `Tests` | the payoff | `cases: [{input, expected, ok}]`, `stats: ["O(n) time","O(1) space"]`, `from`, `gap`, `verdict` |

### The teacher and the chalkboard (this channel's look)
The whole short is a lesson at a chalkboard. The board stays on screen the whole time and every shot is written
on it (default transition `wipe`, like chalk being written left to right; `fade` for calm moments, `flash` at
most once for the insight). Our own cartoon teacher stands in front, bottom left, talks in time with the voice
and moves between poses. Captions sit to the right of the teacher automatically.
- Each shot may set `"teacher": {"pose", "mood", "look", "show", "keys": [{"at", "pose", "mood"}]}`.
  Poses: `point` (at the board: default for diagram shots), `explain` (hands moving with the voice: default for
  Talk), `write` (chalk on the board: use while Code types), `think` (hand at chin: the slow way, "hmm"),
  `wow` (both hands up: the insight), `shrug` (the slow way fails), `count` (one hand up: "first…").
  Moods: `happy`, `proud` (the payoff), `surprised` (the insight), `thinking`, `oops` (a bug, the slow answer).
  Change pose with the voice: put a key on the word ("but WAIT" → wow). At least 4 different poses per short.
  `"show": false` hides the teacher for a shot that needs the full board (rare).
- **`Talk`** scene: big handwritten lines on the board, written as the voice says them:
  `lines: [{text, at, color, size, mark}]` (size 88 default, 110 for a title; `mark`: underline / circle / box /
  cross), `align`, `top`. The teacher stands bigger for Talk shots. Use it for the hook, the task in one line,
  the key rule, and the ending. Keep lines short (≤ 18 Thai letters or ≤ 16 Latin characters a line).
- Everything on the board is drawn in chalk (pastel colours, handwriting). Code stays monospace.

Colour names for marks: `active`, `compare`, `visited`, `done`, `found`, `bad`, `dim`, `pivot`, `window`, `path`
(or any CSS colour). Use `found`/`done` (green) only for the right answer, `bad` (red) for what fails.

Space scenes (Starfield, Nebula, Galaxy…) may be used sparingly for a metaphor ("as many steps as stars in the
galaxy"), never as filler.

**Motion: no shot may feel still.** Every step changes something; if a shot has no step for 2.5 s, add one
(a pointer moves, a cell fills, a line lights, the teacher changes pose). **The chalkboard never zooms or
drifts** (user rule 2026-12-11): the renderer ignores `camera` in chalk style, so don't plan camera moves; the
motion comes from writing, pointers and the teacher. Transitions as on space channels (`zoom` default, `whip` for "next", `flash` for the insight,
at most twice). New shot every 3-6 s (teaching shots may hold longer than space shots while steps keep moving).

Rules:
- One data example carries the whole short: the same values in the Card, the Array and the Tests.
- Keep the same structure on screen while its steps play; cut when the idea changes, not mid-animation.
- Highlight the code line on the word that explains it (words.json time).
- Thumbnail (`shots.json` → `thumbnail`): the cover is the classroom (board + teacher pointing at it), drawn by the
  renderer. Write on the board the QUESTION the short answers, never the answer:
  `"question"`: the problem as a question a viewer wants answered, in natural Thai, 2-3 short lines split with `\n`,
  ending in `?` (≤ ~14 Thai characters per line), e.g. `"ซื้อวันไหน ขายวันไหน\nกำไรสูงสุด?"`, `"วงเล็บแบบนี้\nปิดถูกไหม?"`,
  `"ห.ร.ม. ของ\n252 กับ 105\nคือเท่าไหร่?"`. Use the short's own example numbers where it helps.
  `"example"` (optional): one line of the video's data shown in a chalk box under the question, e.g. `"5  2  6  1  4  8"`
  or `"( [ { } ] )"`. Skip it when the question already has the numbers.
  Keep `scene` and `text` too (`text`: 2-3 words, the fallback when there is no question). The label
  "LeetCode ข้อ <n>" comes from the title by itself.

## Captions
Burned in by the renderer (1-3 words, the spoken word lit in the channel's caption colour). Write code words in
the script in Latin letters, the way they're spoken ("hash map", "i plus one") so captions read well.

## Sound
Voice only. **No music and no sound effects.** check.py fails a short with music.

## Metadata (`meta.json`)
```json
{"title": "…", "description": "…", "tags": ["…"]}
```
- **title**: **Problem titles always follow "LeetCode ข้อ <number>: <what it teaches, in Thai>"** (user rule 2026-12-11),
  e.g. "LeetCode ข้อ 1: Two Sum ใน 1 รอบด้วย Hash Map", "LeetCode ข้อ 53: Subarray ที่รวมมากสุด ในรอบเดียว".
  A problem from another site uses its own name and id the same way ("Codeforces ข้อ 4A: ..."). Concept titles
  stay free-form. Keep the whole title ≤ 70 characters. No ALL CAPS, no clickbait.
- **description**: line 1 = the hook as a sentence; line 2 = the original problem so viewers can practise it
  ("Practise it: LeetCode 1. Two Sum", the site and the problem's name, no link); line 3 = the key idea and the
  complexity; then the
  channel tagline; then 3-6 hashtags (channel hashtags + topic: #Python #Algorithms #CodingInterview #Math).
  No links, no sources, no "Narration: AI voice" line.
- **tags**: 8-15 plain topic words (no #), ≤ 450 characters in total.

## Quality gates (in this order; fix, don't loop forever)
1. **Code gate** (Problem shorts, before the script): tests pass; the complexity you'll say is right.
2. **Script gate** (before the voice): hook lab and swipe test done; every Concept claim has a sources.md row;
   the Thai letter budget (see Language).
3. **Stills review**: `node render\render.mjs <folder> --stills <one time per shot, late in the shot>`, one
   contact sheet, LOOK at it small: code readable on a phone? the step on screen matches the line said? nothing
   under the captions? Fix the 3 worst problems, at most 2 rounds.
4. **Final render**: `node render\render.mjs <folder>` (also makes thumbnail.png). Look at thumbnail.png.
5. **Publish-ready review** (agent step 8; user rule: the short must be publishable as is). For this channel also:
   60-90 s; the cover question, the first board line and the first spoken line ask the same question; one story
   from start to end; the "ask the viewer" line once, before the trick; code ≤ 6 lines and readable; no teaser.
6. **check.py** must say ok.
Score yourself honestly 1-10 on hook, pictures, script, voice, and write the scores in report.md.

## Learning loop
- Read `LESSONS.md` before writing anything; it wins over this playbook when they disagree (it's newer).
- Read `stats.json` if it exists: which past titles got the most views. Use what worked.
- At the end of every short, add **at most 2 lines** to LESSONS.md, only things that would change how the
  next short is made, as `- [aspect] rule -> proof (short folder name, what you saw)`. Keep it under 60 lines.
