# Playbook: Counter-Strike 2

**Scripted: yes.** Scripts do the detection, cutting and scoring, so these runs use the lighter model (Sonnet, Highlight Studio's "Model for scripted games" setting).

**A normal run follows the run card `cards\Counter-Strike 2.md`**: `prep.py` runs the detector, the first
pass and every check image (Flow steps 1, 3, 5 and 6) in one call. This playbook is the full
reference for anything unusual. When you change a rule here, change the card too.

5v5 tactical shooter, very close to Valorant. A session has one or more **Competitive
matches** (MR12: first to 13 rounds, sides swap after round 12). Each round the user either
survives, or dies and then **spectates a teammate** until the round ends. Built from
two of the developer's recordings (Dust II won 13-6; Mirage lost 10-13, then Dust II won 13-8).

## Recordings
- AMD Adrenalin, **2560x1440 at 60 fps**, AV1, keyframe every **1 s**, 1 audio track in
  the mp4 (game audio).
- Each mp4 has a **sidecar `.m4a`** with the same name and length. It is about 16 dB quieter
  than the game audio, so it is most likely the **mic**. It isn't used (no Whisper for CS2).
  Leave it alone. `ledger.py` only tracks the mp4.
- Menu stretches between matches often show desktop windows over the CS2 menu. Some
  stretches are **black or white** (the game minimised): nothing is visible there.

## User rules (same as Valorant)
1. **Every kill the user gets is in a short.** Single kills too. One short per fight (one
   life in one round). The only exception is a kill with nothing visible on screen. List it
   as rejected with the reason.
2. **Only the user's own plays.** Never use footage from while the user is dead and
   spectating, even if a teammate gets a 4K or a clutch.
3. **Team kills and assists are never clips.**

## Flow (replaces PROCEDURE steps 4-9)

Scripts do the finding, cutting and scoring. Your job is the parts that need eyes: the map
names, the K-D-A cross-check, checking the detections, and the titles.
**No Whisper transcript, no loudness pass and no overview sheets** for CS2.

1. **Detector** (about 1 minute per hour of 1440p footage):
   ```
   python cs2_killfeed.py "<src>" "<work>\kills.json" --debug-dir "<work>\killfeed"
   ```
   How it works:
   - **Kill feed:** CS2 draws a **red outline** around every entry the local player is in.
     If the user's name comes first, it's a **kill**. If a teammate's name comes first
     ("Teammate + User"), it's an **assist**. If the victim's name is in the user's own team
     colour, it's a **team kill**. The user's name isn't configured: the script learns it
     as the name that appears in every outlined entry. It prints "user name found in N/M
     outlined entries": N should equal M, give or take 1-2 faded duplicates, which it ignores.
   - **Deaths:** the user's name on the **victim side** (right end) of an entry without an
     outline. Two sightings less than 30 s apart count as one death.
   - **Rounds:** the "ROUND WON" (gold) and "ROUND LOST" (red) banners.
   - **Matches:** the "VICTORY" (green) and "DEFEAT" (red) bands. It prints each match with
     rounds won-lost and K/D/A.
2. **Check the detections:**
   - View `<work>\killfeed\killfeed_NN.jpg`: one strip per outlined entry, labelled
     K (kill), A (assist), TK (team kill) or - (ignored). A **K** strip must start with the
     user's name, and an **A** strip must have it after the "+".
   - View `<work>\killfeed\deaths_NN.jpg`: the names in the kill feed at each death. The
     user's name must sit at the right end of a row.
   - Report anything wrong, and set `"skip": true` with the reason on that clip in step 7.
3. **Plan, first pass:**
   ```
   python cs2_plan.py "<src>" "<work>\kills.json" "<work>\plan.json"
   ```
   It prints, per match, two time windows to check with one `sheets.py` sheet each:
   - a **map** window: read the map from the minimap callouts ("Long Doors" = Dust II,
     "Palace" / "Jungle" = Mirage) or a Tab scoreboard ("Competitive | Dust II").
   - an **end screen** window after VICTORY/DEFEAT: the 5 **player cards**, each with
     ADR, **K-D-A** (e.g. "12-14-4") and HS%. The user's card has their name. The
     scoreboard may follow.
4. **Cross-check** the user's K-D-A on the card with the detector's K/D/A for that match.
   If they differ, look for the missing kill with `--every 1` sheets. Known gaps:
   - deaths or rounds during a black or menu stretch aren't seen. On 15.25 match 2 the
     detector found 13 of 14 deaths, and 19 of 21 round banners;
   - a match without an end screen in the recording can't be cross-checked. Say so.
5. **Taps** (kills with only 1-3 bullets score higher):
   ```
   python tap_check.py "<src>" "<work>\plan.json" "<work>\taps"
   ```
   It checks every single-kill clip (add `--all` to check the kills in multi-kill clips
   too, when there are only a few) and writes `tap_<kill time>.jpg`: the ammo counter 10
   times a second around the kill, each tile labelled with its time. Count how far the
   magazine drops from the first shot of that fight up to the kill time (e.g. 25 -> 24 = 1
   bullet, 25 -> 22 = 3). Shots after the kill time don't count (they may be at the next
   enemy). A reload resets the counter: add the bullets on both sides of it. 1-3 bullets is
   a tap; 4+ is a spray. If the counter is hidden or unclear, it's not a tap. Pass each
   confirmed tap to the final pass as `--tap <kill time>=<bullets>`.
6. **Defuses** (a ninja defuse or a clutch defuse is a highlight too): the first pass lists
   "possible defuse(s)": won rounds you were alive for where no kill of yours ended the round.
   ```
   python defuse_check.py "<src>" "<work>\plan.json" "<work>\defuse"
   ```
   Each row of `defuse_NN.jpg` is one round (R<index>, match, round, "after kills" or "no
   kills" / "kills long before"): the middle of the screen once a second up to the round-win banner. The user
   defused if the view looks down at the bomb with the defuse kit or pliers and a defuse progress bar, in
   their own view (not spectating). Most rows show nothing of the kind: a teammate won the
   round, or the round ended on time/explosion. Pass each confirmed one as `--defuse <R>`.
   After kills, the clip runs on through the defuse to the banner; without kills in that
   round it becomes a "Ninja Defuse" clip. If you can tell the user was alone against enemies
   still alive (a CLUTCH banner, the enemy portraits), retitle it "Clutch Defuse".
7. **Plan, final pass** with the map names:
   ```
   python cs2_plan.py "<src>" "<work>\kills.json" "<work>\plan.json" --match "1=Mirage" --match "2=Dust II" --tap 1753.44=1 --defuse 12
   ```
   Edit `plan.json` only where it needs judgement: a better title or hook (claim only what
   is in the clip), a `"skip": true` with a reason, or a clutch you confirmed (see below).
8. **Render and verify:** PROCEDURE step 8 (`render_clip.py "<work>\plan.json" --check-dir
   "<work>\checks"`) and step 9 (view the check images). Clips that end on a death must end
   just BEFORE it (except trades, below) (the user does not want to see their death): the last check frame shows
   the user alive, with no death camera, grey screen or spectating. If one shows the death, set
   that clip's last segment `end` a little earlier in plan.json and render it again.
   Exception: a trade (the death within 3 s of the last kill) shows the death on purpose
   and ends 1 s (+ one keyframe) after it, so the death animation is not cut off.

**Round banners:** besides "ROUND WON"/"ROUND LOST", lobbies with team names show
"<TEAM> WINS THE ROUND" (pale text on a dark box); red text = the other team won, gold/blue =
the user's team. A flashbang that whites out the kill feed no longer splits one kill entry into
two kills (the entries are held through the flash).

## How the planner cuts (valorant_plan.py rules, "cs2" profile)
- One clip per life with kills. Kills more than 10 s apart become separate segments (hard
  cuts), and the waiting is dropped.
- Start 6 s before the first kill (the merger's cold/riser intro uses up to 6 s), 3 s before later segments.
- The gunfight is never cut: when the user's shots (ammo counter, fire_check.py) start earlier, the
  segment starts 2 s before the first shot (at most 15 s before the kill). A "fire" event marks the
  first shot; the merger keeps it when trimming. `--no-fire` turns this off.
- **After each kill group, keep `kill_tail_seconds` (settings.json, 4 s) before cutting away**,
  also before the jump to the next kills. If the user dies within 5 s, end **just before the
  death** (detected death time minus one keyframe interval minus 0.2 s, but not before the kill),
  so the red death camera is never shown. Exception, a trade: if the death comes within 3 s of the
  last kill, the clip shows it and ends 1 s after the detected death plus one keyframe
  interval (the detected time can be a keyframe early), so the death animation plays out. If "ROUND WON" appears within 5 s while the user is
  alive, end 2 s after the banner or `kill_tail_seconds` after the kill, whichever is later.
- **Kills after the round-end banner** (the losers hunted down after a defuse or a win) belong to
  that round. They don't change how the round ended: won/defused are judged on the kills before
  the banner, and the clip runs on in one piece through the defuse and banner to the last kill
  after it + `kill_tail_seconds` (a death after the banner is cut just before, never shown).
- 3+ kills: the last 2.5 s get `"layout": "blur"`, so a vertical Short shows the kill feed.
- A kill up to 15 s after the user's death (a grenade or molotov) is seen while spectating:
  it is skipped and listed. Report it.
- Scores: single kill 47, single kill then death 40, round-winning kill 60, double 63 (57 if
  the user dies, 67 if it wins the round), triple 73 (77 if it wins the round), 4K about 80,
  ACE higher (these are at a steady pace).
  Multi-kills also score by pace (average gap between kills): instant (<= 1.5 s) +7-10,
  quick (<= 3.5 s) +3-4, steady (<= 8 s) as above, spread out -3. A 1 s double is 73.
  Adjust by hand only for something special (a no-scope, a wallbang, a knife or
  Zeus kill, 1 HP, a clutch).
- **Taps** (`--tap`, a kill with only 1-3 bullets, checked in step 5): a single kill gets
  +3 action for a one-tap, +2 for a 2-3 bullet burst (one-tap 57, burst 53, round-winning
  one-tap 70); a multi-kill gets +1 action per tap. Titles say "One Tap" / "Burst Kill".
  An AWP or Deagle one-shot counts as a one-tap.
- **Defuses** (`--defuse`, step 6): a kill clip that ends with the user's defuse gets payoff 9
  (single kill + defuse 63, double + defuse 70); a ninja defuse with no kills is 63.
- Tested on 17.30: 12 clips, all 23 kills. Round-win clips end on the ROUND WON banner.

## Recognising the phases (for the sheets you do look at)

| Phase | What it looks like |
|---|---|
| Main menu | Character(s) in a warehouse, tabs **INVENTORY / LOADOUT / PLAY / STORE / NEWS** at the top |
| Match found | Green **"YOUR MATCH IS READY!"** dialog with an **ACCEPT** button |
| Freeze time / buy | Buy menu: a dark grid (Equipment / Pistols / Mid-Tier / Rifles / Grenades), "Buy Time Remaining", **"Dropped Weapons"** at the bottom |
| **Live round** | First person. Top centre: timer and score with 5 avatars per team (a dead player is grey with a skull). Top left: minimap with the callout name under it. Bottom left: money. Bottom centre: HP. Kill feed top right |
| **User kill** | Red-outlined kill feed entry starting with the user's name. The chat bottom left says **"+$300 for neutralizing an enemy"** (the amount depends on the weapon) |
| **User death** | The whole screen goes **red**, with a card in the middle: killer, **"killed you with the <weapon>"**. About 2 s later it fades to black, then spectating |
| **Spectating (exclude)** | Another player's view. The HUD takes that **teammate's colour** (pink, yellow...) |
| Tab scoreboard | "Competitive \| <Map>", Money / Kills / Deaths / Assists / HS% / DMG, with the user's row highlighted |
| Round end | Top centre: **"ROUND WON"** (gold) or **"ROUND LOST"** (red), with an MVP line under it |
| Half time | "SECOND HALF / Playing as Terrorists" (or CTs). Name colours swap: CT names are light blue, T names gold |
| **Match end** | **VICTORY** (green band) or **DEFEAT** (red band) with the final score (e.g. 13-8). Then 5 **player cards** (ADR, K-D-A, HS%), a rank XP bar ("Private Rank N"), sometimes the scoreboard, then the main menu |

Noise you'll see: a red debug line top left ("NNN fps on maps/de_dust2.vpk") and an
"Activate Windows" watermark bottom right. Ignore them.

## Titles and hooks
- Claim only kills the detector found in that clip's time range.
- Words: "Double Kill", "Triple Kill", **"4K"**, **"ACE"** (all 5 enemies by the user).
  Headshots show a head icon in the entry. "2 Headshots" is fine if the strips show them.
- **Clutch** ("1v2", "1v3"): only if the top bar shows the user as the last one alive on
  their team (the others grey with a skull) when the fight starts, and the user wins the
  round. Check a full-resolution crop of the top bar.
- Don't name victims or teammates. Leave in-game names out of titles.
- Hashtags: the planner adds `#cs2` `#counterstrike2`, the always_hashtags from
  settings.json, and the map (`#dust2`, `#mirage`).

## No match recaps
Don't make recaps for now.

## Report
Per match: map, result and score, and the user's K-D-A from the player card next to the
detector's count. Then all shorts, and any kill without a short with the reason. Say
whether "user name found in N/M" was complete.
