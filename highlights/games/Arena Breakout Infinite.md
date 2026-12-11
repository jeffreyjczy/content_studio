# Playbook: Arena Breakout Infinite
**Scripted: yes.** (2026-12-01: `abi_prep.py` / `abi_detect.py` / `abi_plan.py`; a normal run follows `cards\Arena Breakout Infinite.md`.)

Extraction shooter. A session contains several **raids**, with lobby time in between.
Each raid ends in **extraction** (success) or **death** (failure).

**Output: Raid Story videos (user decision, 2026-11-30).** One YouTube video = **one raid**:
the whole raid with only the quiet parts cut out. No Shorts and no fight-only moment clips
for this game. Fights here are slow: the tension is in the minute before the first shot
(listening for footsteps, holding an angle, peeking) and the payoff is the aftermath, the
loot and the extract. So every fight keeps **15 s before the first shot and 15 s after the
last** (`settings.json` `abi_fight_lead_seconds` / `abi_fight_tail_seconds`), more when the
build-up is longer.

## What makes a good raid video (what the cut has to keep)
The raid is the story. Viewers of extraction-shooter videos watch for the stakes and the
tension, not just for kills:
1. **Stakes:** the deploy (map, zone, first look around). Lockdown and Forbidden zones are higher stakes than Normal.
2. **Tension:** sneaking with a sound cue, footsteps, distant shots, holding an angle, the mic going quiet or a callout. Keep it.
3. **Contact and fight:** the whole exchange, including repositioning, healing mid-fight and the push.
4. **Aftermath:** checking the body, healing, **looting the operator's body (user rule: always keep it, whole)**. The music comes back here (release).
5. **The risk of carrying it out:** moving to the extract with loot, another fight on the way.
6. **Payoff:** the extract countdown and the OPERATION SUCCESS screen with the Loot Value, or a death after a real fight.
   A raid that ends in death after a good fight is still a story ("the raid that went wrong").

Cut: walking, running between places, sneaking with nothing happening, long inventory sorting,
waiting in a corner with nothing heard. Sound is the content: game audio and mic always come
first, and the music stays out of fights.

Setting, for titles and descriptions (flavour only, never claimed as gameplay): Kamona, an
island nation where factions fight over what's left after the government collapsed. Maps: Farm,
Valley, Northridge, Armory, TV Station, Airport. Zones: Normal, Lockdown, Forbidden.

## Recognising the phases (from contact sheets)

| Phase | What it looks like |
|---|---|
| Lobby | Dark menu UI with tabs along the bottom (Storage, Missions, Contracts, Market...). Stash grids, market price lists, loadout, the "Return to Team" / ready screen, event banners. The ready screen shows the map and zone at the bottom left (e.g. "TV Station · Lockdown Zone") |
| Queue / loading / deploy | Matchmaking, loading screens, the start-of-raid gear screen |
| **In raid** | First-person view with HUD: body-status silhouette bottom-left, compass strip top-centre, weapon/ammo bottom-right, the game's raid timer top-left. Scope view = black circle vignette |
| In-raid looting | Inventory screen *during* a raid: character model left, item grids, "Last Value" at top right. Many short looting screens means one raid with lots of looting |
| Taking damage / low HP | Red edges around the screen. **Not to be confused with the extraction alarm**: when an extract is activated ("Extraction Point Alarm" banner top-right), the whole area glows red. That's lighting, not damage |
| Death | Sudden cut away from first-person, "Operation Failed" / KIA screens, then spectating a teammate (spectate card with names) |
| Extraction | "Hold position" countdown at an extract point, then the **end screen** (below) |
| **End screen (success)** | Confirmed by the user. Large **"OPERATION SUCCESS"** text over a dimmed game view, with mode, map and raid time above it (e.g. "Tactical Ops · TV Station · Lockdown Zone · 00:06:24"). Below it: "Perfect Raid" (sometimes), **Loot Value** (e.g. 375,335), **Total Eliminations**, **Operators Elim'd**, and a "Results" button. **It fades in over about 0.5 s and is fully readable for only about 1 s**, then the screen goes black for loading. Find its exact second with a 1 s zoom sheet (`--every 1`) |
| End screen (failure) | "OPERATION FAILED" / KIA, then spectating |

Use the end screen's numbers in titles and your report. **Operators Elim'd = player kills, which is the number that matters.** Total Eliminations includes AI/NPC kills; don't feature it in hooks or titles.

## Operator vs NPC (user rule)
**Only operator (player) kills count** for titles, hooks and ranking. NPC fights stay in the
video (shorter), but never count as kills.
- There's usually **no kill feed** for operator kills. The reliable proof is the **"Operators Eliminated" counter in the in-raid inventory header** (top right, next to "Last Value"). Compare it on inventory screens before and after a fight. Players also move and fight like players (gear, flanking, return fire). A body with no counter change is an NPC.
- **Dog tags (user rule, 2026-12-01):** an operator's body has a "Dog Tags" slot with an orange "Hero Dog Tag"; NPC bodies don't. Every looting of an operator body is kept (see below).
- If you're unsure whether a kill was an operator, mark the fight `"kind": "npc"` and don't claim it.

## What the scripts do (abi_detect.py, abi_plan.py)
`abi_prep.py "<src>"` runs all of it and writes the check images; the run card has the flow.
- **Raids** (`abi_detect.py`, one pass over the keyframes, about 2.5 min for 3 h): the in-raid HUD
  ("Hold to Talk" bottom-left) or the in-raid inventory ("Equip | Mission | Map" tabs) marks raid
  time; the raid ends at the OPERATION SUCCESS / FAILED title. `end_screen` = the last keyframe
  the title is readable (the screen goes black about 1 s later). A raid where "Currently
  Spectating" shows before its end screen (the recording started after the user died) is
  marked `spectating` and skipped.
- **Operator kills:** the "Operators Eliminated: N" digit in the inventory header is compared
  on every inventory keyframe. Each change is a **bracket** [last time the old value was seen,
  first time the new one was]: a kill happened in between. The planner makes the biggest
  gunfight inside the bracket an operator fight and extends it through later gunfire up to the
  counter change (gaps under 60 s), so the kill moment is in it. A died raid whose end screen
  counts more kills than the counter caught (a trade right before dying) gets the last gunfire
  before the death.
- **Dog tags:** an operator's body has a **"Dog Tags" slot** in its panel (the right-hand panel
  when a body is open), holding an orange **"Hero Dog Tag"**. NPC bodies have no such slot. The
  detector finds the label; a body opened inside (or up to 2 min after) a counter bracket is
  the user's kill: its looting is kept (every reopening, at most 40 s in total, chapter
  "Looting the body"). Other operator bodies (killed by someone else, or opened again much
  later) keep their first 15 s ("Another operator's body").
- **Gunfire:** loud seconds in the game audio (rms_a0), except while an inventory is open
  (looting sounds) and on the end screen. AI fights are kept with 8 s around them, unchecked.
- **Cuts:** the raid starts 1.5 s after its first keyframe (the loading card with player names
  is gone by then), the end screen ends 0.1 s before `end_screen` (it can turn black 0.15 s after it) and the story merger freezes it.
- **Failure screen:** OPERATION FAILED / "Extraction Failed" also shows Loot Value, Total
  Eliminations and **Operators Elim'd** for about 2 s. For a short death raid it is the only proof.

## Manual fallback (only when the scripts miss something)
Use contact sheets (PROCEDURE step 5; overview labels are the real frame times) and zooms
(`python abi_prep.py "<src>" --zoom T` or `sheets.py --every 1/2 --start --end`), then add to
the raid in raids.json:
- a raid the detector missed: a whole raid entry (`start`, `end`, `result`, `end_screen` or `death`);
- a kill no bracket covers (the end screen counts more operators than the planner placed):
  `"fights": [{"t": <a second inside the fight>, "kind": "operator", "label": "<place>", "kills": [<kill second>]}]`;
- a longer build-up than 15 s (sneaking to a sound, holding an angle, a callout): `"lead": 40` in that fight entry;
- a loud stretch that is no fight: `"drop": [<second>]`; a stretch to keep: `"keep": [[t0, t1, "label"]]`;
- a valuable pick-up outside a body: `"loot": [{"t": <second>, "dur": 5, "label": "..."}]`.
Then re-run abi_plan.py and render_clip.py as in the run card.

The user then makes the video in Highlight Studio (or `merge_highlights.py <out.mp4> "<raid clip>" --music <folder>`), which picks the **story** style by itself for a raid clip: the clip's cuts become crossfades, a long skip dips to black with "+2 MIN", the music is a quiet bed that drops out from each operator fight's build-up until 4 s after its last shot, the end screen is frozen for 3 s, and YouTube chapters are written next to the video.

## Text
- **Title** (max 70 characters): zone + map + result, using Operators Elim'd and Loot Value only. E.g. "Lockdown TV Station: 3 Operators, 1.2M Extracted", "Forbidden Northridge: 1v3 in the Hotel, Then It Went Wrong". No claims the raid doesn't show.
- **Hook** (for the thumbnail, max 2 short lines): the stakes or the best fight, e.g. "1 VS 3 / LOCKDOWN TV STATION".
- **Story:** 3-5 sentences, the raid in order: where they went, what they heard, the fights, the loot, how it ended.
- **Description:** 1-2 sentences (map, zone, result) plus "Arena Breakout: Infinite". Chapters come from the merger's `.chapters.txt`.
- **Chapter names:** the planner names chapters from your fight `label` ("Fight 1: Garage"), loot `label` and keep labels. Give every operator fight a short place-name label.

## Ranking (when several raids are good)
Operator multi-kill or clutch (1v2+), win or lose → extract with operator kills and a high Loot Value → single operator fight → a death after a real fight against operators. NPC-only raids are skipped unless the loot is exceptional.

## Other notes
- Mic commentary may be in any language. Talk right before a fight is often a callout: `--mic` lets it pull the build-up earlier.
- Avoid scoreboard/spectate cards showing other players' names where you can (end a death raid 2.5 s after the death, before spectating).
- Fights sheets (PROCEDURE step 5, `--fights`): NPC fights and looting are loud too, so many windows are scav fights or inventory screens. Tested on an 84 min recording: 70 windows, 21 fights sheets + 11 overview sheets.
- Clips are horizontal, full-frame, at the source resolution. No layout hints are needed (no Shorts).
