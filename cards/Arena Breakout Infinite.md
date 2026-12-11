# Run card: Arena Breakout Infinite

Everything a normal run of one Arena Breakout Infinite recording needs. It replaces reading
`PROCEDURE.md` and the playbook `games\Arena Breakout Infinite.md` in full: open the playbook
only when one of the triggers at the end applies. Scripts find the raids, end screens,
operator kills (the "Operators Eliminated" counter), dog-tag bodies and the fights, and cut
one clip per raid. Your job: read the end screens, name the fights, write the text, check.

Output: **one clip per raid** ("Raid Story": the whole raid with the quiet parts cut, 15 s
kept before and after every operator fight, body loots kept). No Shorts for this game.

Scripts: `<pipeline>` (run them from there). `<src>` = the recording,
`<work>` = `<work root>\<recording name>` (abi_prep.py prints both paths).

## Hard rules
1. The ledger decides what is processed. abi_prep.py claims the recording; if the claim
   fails, stop. Never edit `<highlights>\_ledger.json` by hand.
2. Never modify, move or delete anything in `<recordings>`. Never run cleanup or trash.
3. Never delete or overwrite clips in `<highlights>` (only `--redo` of a clip you rendered in
   this run; after re-planning changes the clip list, use `--redo all`). Never re-encode
   clips, never copy whole recordings, never upload anything.
4. Don't render if abi_prep.py says less than 5 GB is free on the highlights drive. Report it.
5. **Don't debug the pipeline.** Never read the scripts' source code and never write your own
   scripts to redo their work. If a script fails or its output looks wrong, use the playbook;
   if that doesn't solve it, report the exact output. If nothing can be rendered:
   `python ledger.py fail "<src>" "<reason>"`.
6. **Only claim operator kills the end screen proves** (Operators Elim'd). Never use Total
   Eliminations (it includes AI) in a title or hook. Never name players, including the user.

## Flow
1. **Prepare** (claim, probe, loudness, mic transcript, detector, draft raids.json, first-pass
   plan, check images; about 5-15 min for a 3 h recording, most of it the transcript). Use the
   maximum tool timeout (600000 ms):
   ```
   python abi_prep.py "<src>"
   ```
   If it times out, run it again with `--resume` (it keeps what is done).
2. **View every image under "VIEW NOW" in ONE message** (parallel Read calls):
   - **`end.jpg`**: one end screen per raid. Read the line above the title
     (`<mode> · <map> · <zone> · <raid time>`), **Loot Value** and **Operators Elim'd**.
     OPERATION SUCCESS = extracted, OPERATION FAILED = died.
   - **`counter.jpg`**: the inventory header at every value of "Operators Eliminated" (two
     crops per row: the first and the last time it was seen). Note how much each step goes up
     (0 -> 2 is a double kill). A row showing no header is a closing inventory: ignore it.
   - **`bodies.jpg`**: the body panel of each body linked to a kill: a **"Dog Tags" slot with
     an orange tag** = an operator body (expected for every one).
   - **`fights.jpg`**: 4 frames before the last shot of each operator fight. Give each a short
     place name for its chapter ("Sofa Room", "Office Corridor", "Studio", "Control Room").
3. **Fill in `<work>\raids.json`** (the draft; edit it with the Write tool or Python, never
   PowerShell `Set-Content`). Per raid, in order:
   - `map`, `zone` (e.g. "TV Station", "Lockdown"), `mode`, `operators`, `loot_value` from end.jpg;
   - in `brackets`, add `"change": 2` where the counter went up by 2 or more;
   - `fight_labels`: the place names of the raid's operator fights from fights.jpg, in time
     order, e.g. `["Sofa Room", "Studio"]` (they become the chapters "Fight 1: Sofa Room", ...);
   - `title` (max 70 characters), `hook` (2 short lines), `story` (3-5 sentences), see Titles;
   - raids with `"skip": true` already (spectating) stay skipped. A died raid with Operators
     Elim'd 0 skips by itself.
   Leave `fights`, `drop`, `loot` and `keep` empty: the scripts handle them. Use `fights` only
   when the playbook tells you to (a kill the scripts missed).
4. **Plan and render in one command:**
   ```
   python abi_plan.py "<work>\raids.json" "<work>\rms_a0.txt" "<work>\plan.json" --mic "<work>\mic.json"; python render_clip.py "<work>\plan.json" --check-dir "<work>\checks"
   ```
   (leave out `--mic ...` if there is no mic.json). Read the planner's output: each raid's
   operator fights must match its Operators Elim'd (a NOTE line says when the counter went up
   but no gunfire was found). Keep % is usually 40-65 %.
5. **View all `<work>\checks\check_NN.jpg` in ONE message** (first, middle and last frame of
   each clip). First frame: in the raid (no loading card with player names). Last frame: the
   OPERATION SUCCESS screen with readable numbers, or the death. render_clip.py prints FAILED
   for a technical problem: report it.
6. **Finish in one command:**
   `python ledger.py complete "<src>" "<out_dir>"; Remove-Item -Recurse -Force "<work>"`
   (out_dir is in raids.json). Then the report.

## Titles and text
- **Title:** zone + map + result. Extracted: `"Lockdown TV Station: 3 Operators, 3.95M Extracted"`
  (Loot Value as K or M). Died: `"Lockdown TV Station: 1 Operator Down, Then It Went Wrong"`.
  A raid with 3+ operators or a big loot can lead with that ("4 Operators and 4.8M Out of
  Lockdown TV Station"). No claims the raid doesn't show.
- **Hook:** the stakes or the best fight, e.g. `"4 OPERATORS / LOCKDOWN TV STATION"`.
- **Story:** where they went, the fights in order (place names), the loot, how it ended.
- Text language: `<pipeline>\settings.json` (`youtube_language`, `hook_language`).
- Scores are computed by the planner; leave them.

## Open the playbook (`games\Arena Breakout Infinite.md`) when
- end.jpg is missing a raid, or shows something other than OPERATION SUCCESS / FAILED;
- a raid's operator fights don't match its Operators Elim'd after the plan;
- abi_prep.py or a script prints an ERROR this card doesn't explain.

## Report (short)
Per raid: map, zone, result, Operators Elim'd, Loot Value, clip or skipped (why). All clips,
best first (file, score, length, keep %, title). Any mismatch between the counter, the bodies
and the end screen. Free space on the highlights drive.
