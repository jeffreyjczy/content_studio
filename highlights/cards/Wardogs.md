# Run card: Wardogs

This is everything a normal highlight run of one Wardogs recording needs. It replaces
reading `PROCEDURE.md` and the playbook `games\Wardogs.md` in full: open the playbook only
when one of the triggers at the end applies. Scripts do the detection, cutting and scoring;
your job is reading distances and headshots, dropping duplicates, and the checks.

Scripts: `<pipeline>` (run them from there). `<src>` = the recording,
`<work>` = `<work root>\<recording name>` (prep.py prints both paths).
Chain commands in one call where this card does, so the run takes few turns.

## Hard rules
1. The ledger decides what is processed. prep.py claims the recording; if the claim fails,
   stop. Never edit `<highlights>\_ledger.json` by hand.
2. Never modify, move or delete anything in `<recordings>`. Never run cleanup or trash.
3. Never delete or overwrite clips in `<highlights>` (only `--redo` of a clip you rendered
   in this run). After re-planning changes the clip list, the numbers shift: re-render with
   `--redo all`, which also recycles the old-numbered files. Never re-encode clips, never
   use `-hwaccel`, never copy whole recordings, never upload anything.
4. Don't render if prep.py says less than 5 GB is free on the highlights drive. Report it instead.
5. **Don't debug the pipeline.** Never read the scripts' source code and never write your
   own scripts to fix or redo their work. If a script fails or its output looks wrong, use
   the playbook's guidance; if that doesn't solve it, report the exact output. If nothing
   can be rendered: `python ledger.py fail "<src>" "<reason>"`.

## Flow
1. **Prepare** (claim, probe, detector, first-pass plan, kill sheets, scoreboard rows;
   about 2-3 min per 2 h of footage). Use the maximum tool timeout (600000 ms):
   ```
   python prep.py "<src>"
   ```
   If it times out, run it again with `--resume`.
2. **View every image under "VIEW NOW" in ONE message** (parallel Read calls):
   - **kill sheets** `kills_NN.jpg` (16 kills each). Per `K<n> <time>s shots <n>` row, find
     the user's newest kill feed entry on the right: the top row starting with an **orange
     shield and a white name** (a death entry or another kill can sit above it). Note:
     - the distance `[NN m]` after the weapon, and a **skull icon** before it = headshot;
     - **duplicates:** the same user entry (same victim, same distance) as the row before
       = the same kill seen twice. Drop it. Two user entries with different distances on
       a double kill are two kills;
     - unreadable feed (bright background, hidden): no `--shot` for that kill. Never guess.
   - **`scoreboards.jpg`**: the user's scoreboard row at every Tab opening, each labelled
     with its time and the detector's kill count up to then. KILLS falling back (to 0 or
     lower) means a new match started in between; "user row not on screen" lines tell
     nothing.
3. **Cross-check per match:** the change in KILLS from the first to the last readable row
   of a match, against the change in the detector's count over the same rows, minus your
   drops in between. Expect the detector to be a little low (some kills never show a
   readable banner; ~90 % found on the first two recordings): report the difference. If it
   is higher, look for a duplicate you missed.
4. **Final pass and render in one command:**
   ```
   python wardogs_plan.py "<src>" "<work>\kills.json" "<work>\plan.json" --shot 333.0=86 --shot 690.8=87h --drop 2386.9; python render_clip.py "<work>\plan.json" --check-dir "<work>\checks"
   ```
   (`--shot <time>=<metres>[h]` per kill you could read, `--drop <time>` per duplicate; the
   time as printed on the sheet.) Read the planner's WARNING lines. Only when a clip needs
   judgement first (a special play: vehicle kill, knife, a kill through smoke) run the
   planner alone, edit `plan.json` (title, hook, score_parts, `"skip": true` + `why`), then
   render.
5. **View all `<work>\checks\check_NN.jpg` in ONE message** (first, middle and last frame of 6
   clips each). Every clip must end **before** the downed screen (no third-person body, no
   bleed-out ring, no VIEW DAMAGE LOG). To fix one, end it earlier in one command:
   `python render_clip.py "<work>\plan.json" --check-dir "<work>\checks" --end NN=<source time>`,
   then view its new check image. A clip whose **first frame is a menu** (inventory,
   loadout, the big map) starts too early: in `plan.json` raise the first segment's (find
   the clip by its title: files are `NN - <title>.mp4`)
   `start` by 2-3 s (keep at least 2 s before the first kill), then
   `python render_clip.py "<work>\plan.json" --check-dir "<work>\checks" --redo NN`.
   render_clip.py prints FAILED for a technical problem: report it.
6. **Finish in one command:**
   `python ledger.py complete "<src>" "<out_dir>"; Remove-Item -Recurse -Force "<work>"`
   (out_dir is in the planner's first line). Then the report.

## Titles and scores
- The planner writes titles, hooks, YouTube text and scores from the kill count, rounds
  fired, distance, headshots and pace. Never name players, including the user.
- Adjust a score by hand only for something the script can't see: a no-scope, a kill from
  a moving vehicle, a knife kill, a wallbang, 1 HP left.

## Open the playbook (`games\Wardogs.md`) when
- a screen in an image is unfamiliar;
- the detector has more kills than the scoreboard, or 3+ fewer;
- prep.py or a script prints an ERROR or WARNING this card doesn't explain.

## Report (short)
The scoreboard KILLS at the first and last zoom next to the detector's count (after drops).
All clips, best first (file, score, length, title, one-line story). Kills you dropped as
duplicates and kills without a readable distance. Anything that didn't match the playbook.
Free space on the highlights drive.
