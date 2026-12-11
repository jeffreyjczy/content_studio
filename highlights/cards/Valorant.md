# Run card: Valorant

This is everything a normal highlight run of one Valorant recording needs. It replaces
reading `PROCEDURE.md` and the playbook `games\Valorant.md` in full: open the playbook only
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
1. **Prepare** (claim, probe, detector, first-pass plan and every check image; about 2-3
   min per hour of footage). Use the maximum tool timeout (600000 ms):
   ```
   python prep.py "<src>"
   ```
   If it times out, run it again with `--resume` (it skips the claim and a finished detector).
   It prints the matches with the detector's K/D, the clusters (kills per life), the
   first-pass clip list, and the images to view.
2. **View every image under "VIEW NOW" in ONE message** (parallel Read calls):
   - **agent sheet** (agent select / map card): the map (top left, or the big loading card)
     and the agent. The big agent name is whatever is **hovered**, not necessarily locked
     in: confirm it with the loading screen or the in-game ability icons. If several agent
     selects appear (a dodge or requeue), the last one before the match counts. If the
     planner says the recording starts mid-match, leave that match's agent unnamed unless
     the abilities show it.
   - **end sheet:** find the tile with the scoreboard (the user's row highlighted
     yellow/gold) or the MVP card (5 agents with K/D/A). The tiles are too small to read
     numbers, so grab that moment readable: `python prep.py "<src>" --zoom <t>` (several
     `--zoom` allowed), then view `<work>\zoom_<t>.jpg`. If the game went straight to the
     lobby, there's no scoreboard: say so.
   - **tap strips** (`tap_<kill time>.jpg`, the ammo counter 10 times a second): count how
     far the magazine drops from the first shot of that fight up to the kill time (25 -> 24
     = 1 bullet). Shots after the kill time don't count. A reload resets the counter: add
     both sides. 1-3 bullets is a tap, 4+ is a spray; hidden or unclear is not a tap.
   - **defuse rows** (one round per row, once a second up to the round-win banner): the user
     defused if their own view looks down at the spike with their hand on it and a defuse
     progress bar. Most rows show nothing like it (a teammate won, time ran out).
     A defuse inside a smoke (grey screen) still counts if the progress bar shows. Kills after
     the round-win banner stay in the same clip: the planner runs it through the defuse to them.
   - **killfeed_01 (spot check):** each strip shows a gold-outlined "Me": on the left for a
     K strip (a kill), on the right for a D strip (a death).
3. **Cross-check** each match: the scoreboard's K and D against the detector's K/D.
   - Both equal: the detections are confirmed. Don't view the other kill feed sheets.
   - Either differs, or no readable scoreboard: view all the remaining `killfeed_NN`, then
     follow the playbook's Flow steps 2 and 4 and report the difference. A false detection:
     `"skip": true` with the reason in `why` on that clip.
   - Fewer deaths detected than on the scoreboard means some clips may run into a death:
     look extra carefully at the last frame of every clip in step 5.
4. **Final pass and render in one command:**
   ```
   python valorant_plan.py "<src>" "<work>\kills.json" "<work>\plan.json" --match "1=Breeze/Viper" --match "2=Sunset/Reyna" --tap 1753.44=1 --defuse 12; python render_clip.py "<work>\plan.json" --check-dir "<work>\checks"
   ```
   (`--match "N=Map/Agent"` per match, `--tap <kill time>=<bullets>` per tap, `--defuse <R>`
   per confirmed defuse round.) Only when a clip needs judgement first (a confirmed CLUTCH,
   a special play, a skip) run the planner alone, edit `plan.json` (title, hook,
   score_parts, `"skip": true` + `why`), then render. Read the planner's WARNING lines and
   any skipped kills (utility after a death): report those.
5. **View all `<work>\checks\check_NN.jpg` in ONE message** (first, middle and last frame of 6
   clips each). Every clip is the user's own first-person view (no spectating: "< SWITCH
   PLAYER >" bottom left). A clip that ends on a death (not a trade) must end just BEFORE it: no red
   death camera, no grey screen. To fix one, end it earlier in one command (it saves plan.json and re-renders only that clip):
   `python render_clip.py "<work>\plan.json" --check-dir "<work>\checks" --end NN=<source time>`,
   then view its new check image. In a trade (the death within 3 s of the last kill) the planner
   shows the death and runs 1 s (+ one keyframe) past it: the last check frame shows the death
   screen, which is correct; don't cut it earlier. render_clip.py prints FAILED for a technical problem: report it.
6. **Finish in one command:**
   `python ledger.py complete "<src>" "<out_dir>"; Remove-Item -Recurse -Force "<work>"`
   (out_dir is in the planner's first line). Then the report.

## Titles and scores
- The planner writes titles, hooks, YouTube text and scores. Claim only kills the detector
  found in that clip. Multi-kill words: Double Kill, Triple Kill, Quadra Kill, ACE (5 by
  the user). Never name players.
- Never use an ACE, CLUTCH or FLAWLESS banner in a title unless it's the user's: a CLUTCH
  banner is the user's only if it shows "Me" under it (check a `--zoom` frame). A defuse in
  a confirmed clutch: retitle it "Clutch Defuse".
- Adjust a score by hand only for something the script can't see (low HP, a crazy flick).

## Open the playbook (`games\Valorant.md`) when
- a screen in an image is unfamiliar, or you can't tell whose view it is ("Recognising the
  phases");
- a K or D mismatch, or a match without a scoreboard (Flow steps 2 and 4, "Notes from
  earlier runs");
- a clutch, ACE or other special title ("Titles and hooks"), or a hand-changed score ("How
  the planner cuts");
- prep.py or a script prints an ERROR or WARNING this card doesn't explain.

## Report (short)
Per match: map, agent, result and score, the user's K/D from the scoreboard next to the
detector's count. Rounds with an unknown result (CLUTCH/ACE banners). All clips, best first
(file, score, length, title, one-line story). Any kill without a clip, with the reason.
Anything that didn't match the playbook. Free space on the highlights drive.
