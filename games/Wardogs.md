# Playbook: Wardogs

**Scripted: yes.** `wardogs_killfeed.py` finds the kills and downs, `wardogs_plan.py` cuts
and scores them. The agent reads distances and headshots off the kill sheets and checks the
count against the scoreboard. A normal run follows the run card `cards\Wardogs.md`.

Large-scale modern military shooter on **official servers** (up to 100 players, 3 factions,
kill cam on). There are no rounds: one match can run for hours, and the user respawns
(redeploys) many times. A recording is usually **one long match**, or part of one.

**The focus is gunplay.** Every kill the user makes is clip material, and how it was made
decides the score: rounds fired, distance, headshot, and how fast multi-kills come.

## Recognising the screens (1920x1080, default HUD)

| Screen | What it looks like |
|---|---|
| **In play** | First person. Compass strip top centre. Cash top right: `-$5,665  $180,770` (match profit/loss, bank). Kill feed **left, middle height** (x 30-450, y 490-620). Minimap bottom left with the 3 faction scores (blue / red / green, e.g. `022 025 077`) and the objective (`CONTROL: <name>`, `ZONE CONTESTED`). Weapon bottom right: `GALIL // 5.56MM // SN ...`, a magazine **graphic** (no round count), magazine count `002`, helmet % / armour % / health |
| **Kill banner** (the kill signal) | ~200 px under the crosshair: one skull per kill above a box `+$3,000`, then `KILL CONFIRMED +$3,000`. A second kill while it's up adds a second KILL CONFIRMED line (and a second skull). It also shows `PLAYER REVIVE 200XP`, `250XP` (recon/long-range XP), `KILL ASSIST`, `SPOTTED KILL ASSIST`. Stays about 4.5 s; longer when lines stack |
| Event log | Under the cash, top right: `KILL +$3,000`, zone ticks `+$160` |
| **Kill feed entry** | `[faction icon] killer  [weapon]  [skull = headshot]  [86 m]  victim  [faction icon]`, newest on top. **The user's own entries: orange shield + white name.** Squadmates have the orange shield with a yellow name. The distance `[NN m]` appears on the user's own kills (and on the entry that kills the user). A `V`-shaped icon before the distance has been seen once (meaning unknown) |
| **Downed** | Third-person view of the user's body, grey/red tint, a bleed-out ring at the bottom centre with `GIVE UP F` / `CALL FOR HELP E`, `TOTAL BRIBE $0 / F1 BRIBE + $50`, and on the right a silhouette plus **`VIEW DAMAGE LOG`** with the attacker's hits. Teammates can revive (the next screen is first person again), otherwise the map / redeploy screens follow. **Never in a clip** |
| Death / redeploy | Big map with the deploy zone, `DEPLOYMENT BOARD`, `Deployment Available / SPAWN`; the vendor `REBUY LAST LOADOUT` with prices; the loadout screen (character model, gear grid); `// DEPLOYING...`, `WAITING TO DEPLOY` |
| Map / server loading | Wide shot of a stadium with helicopters, `OZETI`, `OFFICIAL WARDOGS | ASIA (SOUTH EAST) | #47`, `COMPILING MAP`; then `// SELECT FACTION` (blue / red / green), `// JOINING FACTION...` |
| **Scoreboard (Tab)** | `GLOBAL` top left, columns PLAYERS / CASH EARNED / **KILLS / ASSISTS / DEATHS** / REVIVES. The user's row is **outlined in gold**. Counts are for the whole match, which often started before the recording |
| Other | Binoculars (two-circle vignette), scopes, vehicles (driver/passenger views with a dashboard), the big tactical map (M key), mortar/artillery camera (aerial view of the ground) |

## What counts
- **A kill = a KILL CONFIRMED line.** The banner is only shown for the user's own kills.
- Assists (`KILL ASSIST`, `SPOTTED KILL ASSIST`) are not clipped and don't go in titles.
- Vehicle destroyed, revives, zone money: not clipped.
- Downs: the user may be revived, so the scoreboard's DEATHS is lower than the detector's
  downs. That's expected.
- Never name other players (they're in the kill feed and scoreboard). Never put the
  user's in-game name in titles or text either.

## How the scripts work
- `wardogs_killfeed.py` (see its docstring): keyframes only, ~2 min per 2 h. Kill banner
  lines, downed screen, scoreboard openings; per kill the rounds fired, counted from the
  gunshot onsets in the game audio (track 0) in the burst that ends at the kill.
  `--debug-dir` writes the **kill sheets** `kills_NN.jpg` (16 kills each): the banner and the
  top of the kill feed 1 s after each kill, labelled `K<n> <time>s shots <n>`.
- `wardogs_plan.py` (see its docstring): one clip per fight (kills <= 30 s apart, no down
  between), segments split at 10 s gaps, 6 s lead, `kill_tail_seconds` tail, and a fight
  that ends in a down stops just before it. Scores:

| Part | Rule |
|---|---|
| hook | 5 / 6 / 7 for 1 / 2 / 3+ kills; +1 for an instant multi-kill (<= 1.5 s between kills); +1 for a single kill at 150 m+ |
| action | 3 / 6 / 8 / 9 / 10 for 1-5 kills; pace: <= 1.5 s +2, <= 3.5 s +1, <= 8 s 0, slower -1; **gunplay per kill: one-tap +2, 2-3 round burst +1, headshot +1, 150 m+ +3, 80 m+ +2, 40 m+ +1** (a single kill gets all of it, a multi-kill half the sum). Above 10 spills into the hook |
| payoff | survived 6 (one kill) / 7 (more); went down right after 4 / 5 |

  Examples from 2026.09.05 14.38: a 5-kill fight 90, a fast double 80, a 71 m one-tap
  headshot 60, a 95 m burst kill 57, a plain close kill 47, a kill then a down 40.
- Titles: `One-Tap Headshot at 71 m`, `Burst Kill at 95 m`, `Long Shot at 111 m`,
  `Double Kill, 1 One-Tap Then Down`, `5 Kills, 1 Headshot`, `Clean Kill`. Hooks:
  `ONE-TAP HEADSHOT / 71 M`, `DOUBLE KILL / IN 1.2 SECONDS`.
- Layout: a fight with 3+ kills, or with a kill at 80 m+, gets a `blur` last 2.5 s, so
  vertical Shorts keep the kill feed (with the distance) on screen.

## Reading the kill sheets (the agent's main job)
For each `K<n>` row find **the user's newest entry** in the feed crop on the right: the top
row that starts with the orange shield and a white name. Usually it's the top row; a
death entry or another kill can sit above it.
- Distance: the `[NN m]` after the weapon. Pass `--shot <time>=<NN>`.
- Headshot: a skull icon between the weapon and the distance: `--shot <time>=<NN>h`.
- **Duplicate:** a row whose user entry is the same as the row before it (same victim,
  same distance; the banner text vanished on a bright background and came back) is not a
  new kill: `--drop <time>`. If two kills of a double show at once, the feed has two user
  entries (two distances): not a duplicate.
- Unreadable (bright sky/sand behind the feed, the feed hidden by a map): leave the kill
  without `--shot`. Never guess a distance.
- The `shots` number on the label comes from the audio: 1 = one-tap, 2-3 = burst. A `?`
  means no gunshot was heard right before the banner (explosive, vehicle, or the kill
  credit came late); such a kill never gets a tap bonus.

## Cross-check with the scoreboard
`wardogs_scoreboards.py` (run by prep.py) stacks the user's gold row from every Tab
opening into `scoreboards.jpg`, labelled with the detector's kill count up to then. Counts
are per match: KILLS falling back means a new match (a rejoin of the same server keeps
them). Per match, the change in KILLS should equal the change in the detector's count. On 2026.09.05 14.38 the detector found 33 of the
37 scoreboard kills after duplicates were dropped (~90 %); on 21.30 (not used for tuning)
20 of 19 in one match (one duplicate) and 17 of 20 in the next: some kills show no banner the
detector can see (white text on bright sand or sky for the whole 4 s). Report the
difference; missing kills can't be clipped. More detected than on the scoreboard means a
duplicate was missed: check the kill sheets again.

## Skip / never
- Downed screens, the death map, redeploy, vendor, loadout, loading, faction select, Tab.
- Spectating doesn't exist here (the user redeploys), so every in-play frame is the user's.
- Kills while the user drives or flies a vehicle can show the banner too: they're still
  kills, but the view is a vehicle. Keep them (the score says what they're worth).

## Not handled yet (ideas for later)
- Match end screen and match result: no recording seen with the end of a match yet.
- Vehicle destroyed banners, squad wipes, revive clutches.
- Reading the distance automatically: the feed text is small and often on a bright
  background; a digit reader worked on dark backgrounds only.
