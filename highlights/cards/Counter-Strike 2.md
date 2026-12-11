# Run card: Counter-Strike 2

This is everything a normal highlight run of one CS2 recording needs. It replaces reading
`PROCEDURE.md` and the playbook `games\Counter-Strike 2.md` in full: open the playbook only
when one of the triggers at the end applies. Scripts do the detection, cutting and scoring;
your job is the parts that need eyes.

Scripts: `<pipeline>` (run them from there). `<src>` = the recording,
`<work>` = `<work root>\<recording name>` (prep.py prints both paths).
Chain commands in one call where this card does, so the run takes few turns.

## Hard rules
1. The ledger decides what is processed. prep.py claims the recording; if the claim fails,
   stop. Never edit `<highlights>\_ledger.json` by hand.
2. Never modify, move or delete anything in `<recordings>`. Never run cleanup or trash.
3. Never delete or overwrite clips in `<highlights>` (only `--redo` of a clip you rendered
   in this run). After re-planning changes the clip list (a skip, a dropped --defuse), the
   numbers shift: re-render with `--redo all`, which also recycles the old-numbered files. Never re-encode clips, never use `-hwaccel`, never copy whole recordings,
   never upload anything.
4. Don't render if prep.py says less than 5 GB is free on the highlights drive. Report it instead.
5. **Don't debug the pipeline.** Never read the scripts' source code and never write your
   own scripts to fix or redo their work. If a script fails or its output looks wrong, use
   the playbook's guidance for that situation; if that doesn't solve it, report the exact
   output. If nothing can be rendered: `python ledger.py fail "<src>" "<reason>"`.

## Flow
1. **Prepare** (claim, probe, detector, first-pass plan and every check image; 2-4 min per
   hour of footage). Use the maximum tool timeout (600000 ms):
   ```
   python prep.py "<src>"
   ```
   If it times out, run it again with `--resume` (it skips the claim and a finished detector).
   It prints the detector's matches and K/D/A, "user name found in N/M outlined entries",
   the first-pass clip list, and the images to view.
2. **View every image under "VIEW NOW" in ONE message** (parallel Read calls):
   - **map sheet:** the map from the minimap callouts ("Long Doors" = Dust II, "Palace" /
     "Jungle" = Mirage) or a Tab scoreboard ("Competitive | Dust II").
   - **end sheet:** find the tile with the scoreboard (Kills / Deaths / Assists, the user's
     row highlighted) or the 5 player cards (K-D-A like "12-14-4"). The tiles are too small
     to read numbers, so grab that moment readable: `python prep.py "<src>" --zoom <t>`
     (several `--zoom` allowed), then view `<work>\zoom_<t>.jpg`.
   - **tap strips** (`tap_<kill time>.jpg`, the ammo counter 10 times a second): count how
     far the magazine drops from the first shot of that fight up to the kill time (25 -> 24
     = 1 bullet). Shots after the kill time don't count. A reload resets the counter: add
     both sides. 1-3 bullets is a tap, 4+ is a spray; hidden or unclear is not a tap. An AWP
     or Deagle one-shot is a one-tap.
   - **defuse rows** (one round per row, once a second up to the round-win banner): the user
     defused if their own view looks down at the bomb with the kit or pliers and a
     "Defusing" progress bar. Most rows show nothing like it (a teammate won, time ran out).
     A defuse inside a smoke (grey screen) still counts if the progress bar shows. Kills after
     the round-win banner stay in the same clip: the planner runs it through the defuse to them.
   - **killfeed_01 / deaths_01 (spot check):** a K strip starts with the user's name, an A
     strip has it after the "+"; in deaths strips the user's name is at the right end.
3. **Cross-check** each match: the user's K-D-A (scoreboard or card) against the detector's
   K/D/A.
   - K and D both equal: the detections are confirmed. Don't view the other kill feed sheets.
   - K differs, or no readable end screen: view all the remaining `killfeed_NN`. D differs:
     view the remaining `deaths_NN`. Then follow the playbook's Flow steps 2 and 4 and report
     the difference. A false detection: `"skip": true` with the reason in `why` on that clip.
   - Fewer deaths detected than on the scoreboard means some clips may run into a death:
     look extra carefully at the last frame of every clip in step 5.
4. **Final pass and render in one command:**
   ```
   python cs2_plan.py "<src>" "<work>\kills.json" "<work>\plan.json" --match "1=Dust II" --tap 1753.44=1 --defuse 12; python render_clip.py "<work>\plan.json" --check-dir "<work>\checks"
   ```
   (`--match` per match with the map, `--tap <kill time>=<bullets>` per tap, `--defuse <R>`
   per confirmed defuse round.) Only when a clip needs judgement first (a confirmed clutch,
   a special play, a skip) run the planner alone, edit `plan.json` (title, hook, score_parts,
   `"skip": true` + `why`), then render. Read the planner's WARNING lines.
5. **View all `<work>\checks\check_NN.jpg` in ONE message** (first, middle and last frame of 6
   clips each). Every clip is the user's own first-person view (no spectating: the HUD in a
   teammate's colour). A clip that ends on a death (not a trade) must end just BEFORE it: no red death
   screen, no fade to black. To fix one, end it earlier in one command (it saves plan.json and re-renders only that clip):
   `python render_clip.py "<work>\plan.json" --check-dir "<work>\checks" --end NN=<source time>`,
   then view its new check image. In a trade (the death within 3 s of the last kill) the planner
   shows the death and runs 1 s (+ one keyframe) past it: the last check frame shows the death
   screen, which is correct; don't cut it earlier. render_clip.py prints FAILED for a technical problem: report it.
6. **Finish in one command:**
   `python ledger.py complete "<src>" "<out_dir>"; Remove-Item -Recurse -Force "<work>"`
   (out_dir is in the planner's first line). Then the report.

## Titles and scores
- The planner writes titles, hooks, YouTube text and scores. Claim only kills the detector
  found in that clip. Never name players.
- "Clutch 1vN" only if the top bar shows the user as the last one alive on their team
  (others grey with a skull) when the fight starts, and the user wins the round. A defuse
  in that situation: retitle it "Clutch Defuse".
- Adjust a score by hand only for something special the script can't see: a no-scope, a
  wallbang, a knife or Zeus kill, 1 HP, a clutch.

## Open the playbook (`games\Counter-Strike 2.md`) when
- a screen in an image is unfamiliar, or you can't tell whose view it is ("Recognising the
  phases");
- a K or D mismatch, a match without an end screen, or "user name found in N/M" with N more
  than 2 below M (Flow steps 2 and 4);
- a clutch, ACE or other special title ("Titles and hooks"), or a hand-changed score ("How
  the planner cuts");
- prep.py or a script prints an ERROR or WARNING this card doesn't explain.

## Report (short)
Per match: map, result and score, the user's K-D-A from the scoreboard next to the
detector's K/D/A. All clips, best first (file, score, length, title, one-line story). Any
kill without a clip, with the reason. Whether "user name found in N/M" was complete.
Anything that didn't match the playbook. Free space on the highlights drive.
