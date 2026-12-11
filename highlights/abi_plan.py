"""Arena Breakout Infinite: turn the agent's raid notes into a render plan (one clip per raid).

One YouTube video = one raid. The clip is the whole raid with the quiet parts cut out
(walking, sneaking with nothing happening), but every fight keeps its build-up and its
aftermath: by default 15 s before the first shot and 15 s after the last
(settings.json abi_fight_lead_seconds / abi_fight_tail_seconds). merge_highlights.py
--style story then turns the clip into the finished long video.

Usage:
  python abi_plan.py <raids.json> <rms_a0.txt> <plan.json> [--mic <mic.json>]
                     [--shot-db 10] [--shot-pct 90]

raids.json (written by the agent from the contact sheets):
{
 "source": "E:\\\\Recordings\\\\Arena Breakout Infinite\\\\<file>.mp4",
 "out_dir": "<highlights>\\\\Arena Breakout Infinite\\\\<stem>", "mic_track": 1,
 "raids": [{
   "start": 120.0, "end": 990.0,        // first in-raid frame .. end screen gone / death screen
   "map": "TV Station", "zone": "Lockdown", "mode": "Tactical Ops",
   "result": "extracted",                // or "died"
   "end_screen": 975.5,                  // extracted: second the OPERATION SUCCESS numbers are readable
   "death": null,                        // died: second of the death
   "extract": 948.0,                     // optional: arrival at the extract point
   "operators": 2, "loot_value": 375335, // from the end screen (Operators Elim'd, never Total Eliminations)
   "fights": [{"t": 495, "kind": "operator", "label": "Garage", "lead": 40, "kills": [497.1, 503.4]}],
                                         // fights you checked; t = any time inside the fight.
                                         // kind operator|npc; lead = seconds of build-up to keep (default 15)
   "bodies": [{"t0": 512, "t1": 538, "dogtag": true, "label": "Garage operator"}],
                                         // looting a body: t0 = the body's inventory opens, t1 = it closes.
                                         // dogtag = a dog tag is in the body's inventory = it was an operator
   "fight_labels": ["Garage", "Studio"],  // place names for the operator fights, in time order
   "loot":  [{"t": 610, "dur": 5, "label": "Rare find"}],
   "keep":  [[700, 712, "Bridge"]],      // any extra stretch to keep (a bridge, a funny moment)
   "drop":  [812.0],                     // an auto-detected "fight" that isn't one (a door, the mic)
   "title": "...", "hook": "...", "story": "...", "youtube": {...},
   "score": 70, "score_parts": {...},    // optional (a default is computed)
   "skip": false
 }]
}

What it does per raid:
  - gunfire: seconds of the game audio well above the minute around them and among the
    loudest of the raid (--shot-db / --shot-pct); shots <= 25 s apart are one fight
  - fights the agent listed take their kind, label and lead; auto-detected fights the agent
    didn't list count as NPC fights and keep only 8 s before / after
  - a body with a dog tag proves the fight before it (ending at most 3 min before the body
    is opened) was an operator fight: that fight is upgraded to operator (full build-up and
    aftermath). Every body loot is kept whole (1 s before it opens to 1 s after it closes)
  - with --mic: an operator fight's build-up reaches back to mic talk just before it
    (callouts like "footsteps"), up to 45 s before the first shot
  - keeps: deploy (first 9 s), fights, loot, keep, extract arrival (5 s), the end screen
    (6 s before it to 1.6 s after; the story merger freezes its last frame 3 s), or the death + 2.5 s
  - stretches less than 8 s apart are joined (no hard cut for a few seconds of walking)
Writes plan.json for render_clip.py (type "raid", events with every fight, kill and
death, raid_start for the merger's raid clock, a chapter name on every segment) and
prints how much of each raid is kept.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
from paths import HIGHLIGHTS_ROOT  # noqa: E402

GAME, PLAYBOOK = "Arena Breakout Infinite", "games/Arena Breakout Infinite.md"
OUT_ROOT = HIGHLIGHTS_ROOT / GAME
TAGS = ["#arenabreakout", "#arenabreakoutinfinite", "#extractionshooter"]
FIGHT_GAP = 25.0          # shots closer than this are one fight
LEAD, TAIL = 15.0, 15.0   # operator fight build-up / aftermath (settings.json overrides)
NPC_PAD = 8.0             # NPC-only fights: build-up and aftermath
MIC_REACH = 45.0          # mic talk this far before the first shot can extend the build-up
MIC_CHAIN = 10.0          # ... as long as the talk is no more than this apart
DEPLOY = 9.0
BODY_REACH = 180.0        # a dog-tag body proves the fight that ended at most this long before it
BODY_PAD, BODY_LONG = 1.0, 45.0   # keep around a body loot / warn when a body loot is longer
BODY_KILL_MAX = 40.0      # the body of the user's own kill: keep at most this much of the looting
BODY_OTHER_MAX = 15.0     # another operator's body (killed by someone else, or opened again)
BRACKET_CHAIN = 60.0      # counter fight: later gunfire this close still belongs to it
START_SKIP = 1.5          # the first keyframe of a raid still shows the loading card with player names
EXTRACT_ARRIVE = 5.0
END_PRE, END_POST, END_HOLD = 6.0, -0.1, 3.0   # end_screen = the LAST keyframe the numbers are readable; it can go black 0.15 s later
DEATH_POST = 2.5
JOIN = 8.0                # keep stretches closer than this are joined
MIN_SEG = 3.0


def load_rms(path):
    txt = Path(path).read_text(encoding="utf-8", errors="replace")
    t = np.array([float(x) for x in re.findall(r"pts_time:([0-9.]+)", txt)])
    v = np.array([float(x) if re.match(r"^-?[0-9.]+$", x) else -120.0
                  for x in re.findall(r"RMS_level=(\S+)", txt)])
    n = min(len(t), len(v))
    if not n:
        sys.exit(f"no loudness values in {path}")
    return t[:n], v[:n]


def shots(t, v, r0, r1, db, pct, mute=()):
    """Seconds inside r0..r1 that sound like gunfire: well above the minute around them
    and among the loudest of the raid. Seconds inside `mute` (inventory screens: looting
    sounds, the end screen) never count."""
    m = (t >= r0) & (t <= r1)
    for a, b in mute:
        m &= ~((t >= a) & (t <= b))
    if m.sum() < 10:
        return []
    idx = np.nonzero(m)[0]
    base = np.array([np.median(v[max(0, i - 30):i + 31]) for i in idx])
    vv = v[idx]
    hot = (vv - base >= db) & (vv >= np.percentile(vv, pct))
    return [float(x) for x in t[idx][hot]]


def cluster(times, gap):
    """[[first, last, number of gunfire seconds]]"""
    out = []
    for x in sorted(times):
        if out and x - out[-1][1] <= gap:
            out[-1][1] = x
            out[-1][2] += 1
        else:
            out.append([x, x, 1])
    return out


def mic_lead(first, segs, reach):
    """Earliest start of mic talk chained back from just before the first shot."""
    talk = sorted((s["start"], s["end"]) for s in segs
                  if first - reach <= s["end"] <= first + 1 and (s.get("text") or "").strip())
    start, edge = None, first
    for s0, s1 in reversed(talk):
        if edge - s1 > MIC_CHAIN:
            break
        start, edge = s0, s0
    return start


def fmt(t):
    t = int(round(t))
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def short_value(v):
    if not v:
        return ""
    return f"{v / 1e6:.1f}M".replace(".0M", "M") if v >= 1e6 else f"{round(v / 1000)}K"


def plan_raid(r, t, v, a, lead_def, tail_def, mic):
    r0, r1 = float(r["start"]) + START_SKIP, float(r["end"])
    died = r.get("result") == "died"
    if r.get("end_screen") is not None and not died:
        r1 = max(r1, float(r["end_screen"]) + END_POST + 0.1)   # never cut the end screen off
    mute = [(float(x) - 1.0, float(y) + 1.0) for x, y in r.get("inventory", [])]
    if r.get("end_screen") is not None:
        mute.append((float(r["end_screen"]) - 3.0, r1 + 5))
    fights = [{"t0": x0, "t1": x1, "n": n, "src": "auto"}
              for x0, x1, n in cluster(shots(t, v, r0, r1, a.shot_db, a.shot_pct, mute), FIGHT_GAP)]
    for d in r.get("drop", []):
        fights = [f for f in fights if not f["t0"] - 2 <= float(d) <= f["t1"] + 2]
    # the agent's fights: take over the auto fight they fall in (or a near one), else add one
    for g in r.get("fights", []):
        gt = float(g["t"])
        kills = [float(k) for k in g.get("kills", [])]
        span = [min([gt] + kills), max([gt] + kills)]
        near = [f for f in fights if f["t0"] - FIGHT_GAP <= span[1] and span[0] <= f["t1"] + FIGHT_GAP
                and f["src"] == "auto"]
        if near:
            t0, t1 = min([span[0]] + [f["t0"] for f in near]), max([span[1]] + [f["t1"] for f in near])
            fights = [f for f in fights if f not in near]
        else:
            t0, t1 = span
        fights.append({"t0": t0, "t1": t1, "src": "agent", "kind": g.get("kind", "operator"),
                       "label": g.get("label"), "lead": g.get("lead"), "tail": g.get("tail"), "kills": kills})
    fights.sort(key=lambda f: f["t0"])
    # counter brackets (abi_detect.py): the "Operators Eliminated" digit went up between `from`
    # and `to`, so an operator was killed in between: the last gunfire before the kill's body
    # (or before `to`) becomes an operator fight, unless the agent already placed one there
    notes = []
    for k in r.get("brackets", []):
        k0, k1 = float(k["from"]) - 2, float(k["to"]) + 2
        if any(f.get("kind") == "operator" and f["t1"] >= k0 and f["t0"] <= k1 for f in fights):
            continue
        # gunfire that started inside the bracket (it may go on after the counter was seen)
        cand = [f for f in fights if f["t0"] <= k1 and f["t1"] >= k0 and f["src"] == "auto"]
        if not cand:
            notes.append(f"counter went up between {fmt(k['from'])} and {fmt(k['to'])} but no gunfire was found there:"
                         " add the fight to \"fights\"")
            continue
        # the biggest gunfight in the bracket, extended through the later gunfire up to the
        # counter change (a kill ends the engagement), as long as the gaps stay under a minute
        f = max(cand, key=lambda f: (f.get("n", 1), f["t0"]))
        for c in sorted((c for c in cand if c["t0"] > f["t1"]), key=lambda c: c["t0"]):
            if c["t0"] - f["t1"] > BRACKET_CHAIN:
                break
            f["t1"], f["n"] = c["t1"], f.get("n", 1) + c.get("n", 1)
            fights.remove(c)
        f["kind"], f["by_counter"] = "operator", True
        f["kills_n"] = int(k.get("change") or 1)
    # a death raid whose end screen counts more operator kills than are placed (a trade right
    # before dying, never seen in an inventory): the last gunfire before the death is that fight
    ops_known = int(r.get("operators") or 0)
    if died and r.get("death") is not None:
        missing = ops_known - sum(1 for f in fights if f.get("kind") == "operator")
        dt = float(r["death"])
        for f in sorted((f for f in fights if f["src"] == "auto" and f.get("kind") != "operator"
                         and f["t0"] <= dt and dt - f["t1"] <= 60), key=lambda f: -f["t1"])[:max(0, missing)]:
            f["kind"], f["by_endscreen"] = "operator", True
    # bodies: a dog tag in the body's inventory = an operator. The fight before it was against them.
    bodies = []
    for b in r.get("bodies", []):
        b0, b1 = float(b["t0"]), float(b["t1"])
        tag = bool(b.get("dogtag", True))
        kill = bool(b.get("kill", tag))     # the user's own kill (abi_detect.py links it to the counter)
        # the times the body's inventory was open (abi_detect.py: every reopening of the same body)
        runs = [[float(x), float(y)] for x, y in (b.get("runs") or [[b0, b1]])]
        if not kill:
            runs = runs[:1]
        if not b.get("full"):
            budget, cut = (BODY_KILL_MAX if kill else BODY_OTHER_MAX), []
            for x, y in runs:
                if budget <= 0.5:
                    break
                cut.append([x, min(y, x + budget)])
                budget -= cut[-1][1] - x
            runs = cut
        b1 = max(y for _, y in runs)
        f = max((f for f in fights if f["t0"] <= b0 + 5 and b0 - f["t1"] <= BODY_REACH),
                key=lambda f: f["t1"], default=None)
        note = ""
        if kill and tag and f is None and not b.get("bracket"):
            note = "no fight found before it: add the fight to \"fights\""
        elif kill and tag and f.get("kind") != "operator" and not b.get("bracket"):
            f["kind"], f["by_dogtag"] = "operator", True
            f["label"] = f.get("label") or b.get("label")
            note = f"fight {fmt(f['t0'])} upgraded to operator (dog tag)"
        if b.get("full") and b1 - b0 > BODY_LONG:
            note += ("; " if note else "") + f"long ({b1 - b0:.0f}s): split it into the interesting picks?"
        bodies.append({"t0": b0, "t1": b1, "dogtag": tag, "kill": kill, "label": b.get("label"), "note": note,
                       "runs": runs})

    # place names for the operator fights, in time order (the run card's "fight_labels")
    names = list(r.get("fight_labels") or [])
    for f in sorted((f for f in fights if f.get("kind") == "operator"), key=lambda f: f["t0"]):
        if not names:
            break
        nm = names.pop(0)
        if nm and not f.get("label"):
            f["label"] = nm

    spans = []   # [t0, t1, chapter, priority, extra]

    def add(x0, x1, chap, prio, **kw):
        x0, x1 = max(r0, x0), min(r1, x1)
        if x1 - x0 >= 0.5:
            spans.append([x0, x1, chap, prio, kw])

    add(r0, r0 + DEPLOY, "Deploy", 1)
    nf = 0
    for f in fights:
        op = f.get("kind", "npc") == "operator"
        if op:
            nf += 1
        lead = float(f.get("lead") or (lead_def if op else NPC_PAD))
        tail = float(f.get("tail") or (tail_def if op else NPC_PAD))
        start = f["t0"] - lead
        if op and mic:
            m = mic_lead(f["t0"], mic, MIC_REACH)
            if m is not None and m - 2 < start:
                f["mic_from"] = round(m, 1)
                start = max(f["t0"] - MIC_REACH, m - 2)
        f["keep"] = [round(max(r0, start), 2), round(min(r1, f["t1"] + tail), 2)]
        name = f.get("label") or ("Firefight" if op else "AI fight")
        chap = f"Fight {nf}: {name}" if op else name
        f["chapter"] = chap
        add(start, f["t1"] + tail, chap, 3 if op else 2)
    for b in bodies:
        chap = "Looting the body" if b["kill"] else ("Another operator's body" if b["dogtag"] else (b["label"] or "Looting"))
        for x, y in b.get("runs") or [[b["t0"], b["t1"]]]:
            add(x - BODY_PAD, y + BODY_PAD, chap, 2.5 if b["kill"] else 2)   # a fight keeps its chapter name
    for l in r.get("loot", []):
        add(float(l["t"]), float(l["t"]) + float(l.get("dur", 5)), l.get("label") or "Loot", 2)
    for k in r.get("keep", []):
        add(float(k[0]), float(k[1]), k[2] if len(k) > 2 else "Moving on", 1)
    hold_at = None
    if died:
        d = float(r.get("death") or r1)
        r1 = min(r1, d + DEATH_POST)
        spans = [s for s in spans if s[0] < r1]
        for s in spans:
            s[1] = min(s[1], r1)
        add(d - 4, r1, "Death", 3)
    else:
        if r.get("extract") is not None:
            add(float(r["extract"]), float(r["extract"]) + EXTRACT_ARRIVE, "Extract", 2)
        if r.get("end_screen") is not None:
            es = float(r["end_screen"])
            hold_at = es + END_POST
            add(es - END_PRE, hold_at, "Extract", 4)

    # join: sort, merge overlapping or close spans; the chapter of the strongest part wins,
    # but a fight chapter that starts the merged stretch keeps its name
    spans.sort(key=lambda s: s[0])
    merged = []
    for s in spans:
        if merged and s[0] - merged[-1][1] <= JOIN:
            m = merged[-1]
            m[1] = max(m[1], s[1])
            m[4].setdefault("parts", []).append(s[2])
            if s[3] > m[3]:
                m[2], m[3] = s[2], s[3]
        else:
            merged.append([s[0], s[1], s[2], s[3], {"parts": [s[2]]}])
    segs = []
    for x0, x1, chap, _, kw in merged:
        if x1 - x0 < MIN_SEG and chap not in ("Extract", "Death"):
            continue
        sg = {"start": round(x0, 2), "end": round(x1, 2), "label": " + ".join(dict.fromkeys(kw["parts"])),
              "chapter": chap}
        if hold_at is not None and abs(x1 - hold_at) < 0.05:
            sg["end_hold"] = END_HOLD   # frozen by the story merger (a "hold" would make
                                        # render_clip.py re-encode the whole raid)
        segs.append(sg)
    for n in notes:
        bodies.append({"t0": 0, "t1": 0, "dogtag": False, "kill": False, "label": None, "note": n, "only_note": True})
    if not segs:
        return None, fights, bodies

    events = []
    for f in fights:
        events.append({"t": round(f["t0"], 2), "type": "fight", "t_end": round(f["t1"], 2),
                       "kind": f.get("kind", "npc"), "label": f["chapter"],
                       "keep": f["keep"]})
        events += [{"t": round(k, 2), "type": "kill"} for k in f.get("kills", [])]
    events += [{"t": round(b["t0"], 2), "type": "body_loot", "t_end": round(b["t1"], 2), "dogtag": b["dogtag"]}
               for b in bodies]
    if died and r.get("death") is not None:
        events.append({"t": round(float(r["death"]), 2), "type": "death"})
    if r.get("end_screen") is not None and not died:
        events.append({"t": round(float(r["end_screen"]), 2), "type": "end_screen"})
    events.sort(key=lambda e: e["t"])

    ops = int(r.get("operators") or 0)
    op_fights = [f for f in fights if f.get("kind") == "operator"]
    kills = sum(len(f.get("kills", [])) for f in op_fights)
    if r.get("score") is not None:
        score, parts = int(r["score"]), r.get("score_parts", {})
    else:
        hook = min(10, 4 + 2 * len(op_fights))
        action = min(10, 2 + 2 * len(op_fights) + max(ops, kills))
        payoff = (6 + (2 if ops else 0) + (2 if (r.get("loot_value") or 0) >= 500000 else 0)) if not died else 4 + min(3, ops)
        parts = {"hook": hook, "action": action, "payoff": min(10, payoff)}
        score = round(sum(parts.values()) * 10 / 3)
    zone = (r.get("zone") or "").strip()
    place = " ".join(x for x in (zone, r.get("map") or "") if x).strip() or "Raid"
    if died:
        auto = f"{place}: {ops} Operator{'s' if ops != 1 else ''} Down, Then It Went Wrong" if ops else f"{place}: The Raid That Went Wrong"
    else:
        val = short_value(r.get("loot_value"))
        auto = f"{place}: {ops} Operator{'s' if ops != 1 else ''}" + (f", {val} Extracted" if val else ", Extracted") \
            if ops else f"{place}: {val + ' ' if val else ''}Loot Extracted"
    title = r.get("title") or auto
    yt = dict(r.get("youtube") or {})
    yt.setdefault("title", title[:70])
    yt.setdefault("description", f"Full raid on {place} in Arena Breakout: Infinite, quiet parts cut out.")
    clip = {"title": title, "type": "raid", "score": score, "score_parts": parts,
            "hook": r.get("hook", ""), "story": r.get("story", ""), "youtube": yt,
            "raid_start": r0, "raid_end": float(r["end"]), "map": r.get("map"), "zone": r.get("zone"),
            "mode": r.get("mode"), "result": r.get("result"), "operators": ops,
            "loot_value": r.get("loot_value"), "segments": segs, "events": events,
            "why": r.get("why") or f"Raid {fmt(r0)}-{fmt(float(r['end']))}: {len(op_fights)} operator fight(s), "
                                   f"{len(fights) - len(op_fights)} AI fight(s), {r.get('result')}"}
    if died and r.get("operators") == 0:
        clip["skip"] = True   # died without killing an operator: no story (user rule)
    if r.get("skip") or r.get("spectating"):
        clip["skip"] = True   # spectating = the recording started after the user died: not their raid
    return clip, fights, bodies


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("raids")
    ap.add_argument("rms")
    ap.add_argument("out")
    ap.add_argument("--mic", help="mic transcript (transcribe.py output): talk right before a fight extends its build-up")
    ap.add_argument("--shot-db", type=float, default=10.0)
    ap.add_argument("--shot-pct", type=float, default=90.0)
    a = ap.parse_args()

    spec = json.loads(Path(a.raids).read_text(encoding="utf-8-sig"))
    settings = json.loads((HERE / "settings.json").read_text(encoding="utf-8"))
    lead = float(settings.get("abi_fight_lead_seconds", LEAD))
    tail = float(settings.get("abi_fight_tail_seconds", TAIL))
    always = settings.get("always_hashtags", ["#gaming"])
    mic = json.loads(Path(a.mic).read_text(encoding="utf-8")).get("segments", []) if a.mic else None
    t, v = load_rms(a.rms)
    src = spec["source"]
    out_dir = spec.get("out_dir") or str(OUT_ROOT / Path(src).stem)

    clips, timeline = [], []
    for n, r in enumerate(spec.get("raids", []), 1):
        timeline.append({"phase": f"raid {n}", "start": r["start"], "end": r["end"], "result": r.get("result")})
        clip, fights, bodies = plan_raid(r, t, v, a, lead, tail, mic)
        raw = float(r["end"]) - float(r["start"])
        print(f"\nraid {n}  {fmt(r['start'])}-{fmt(r['end'])}  {r.get('map') or '?'} {r.get('zone') or ''}"
              f"  {r.get('result') or '?'}  ({raw / 60:.1f} min)")
        for f in fights:
            extra = f"  build-up from mic at {fmt(f['mic_from'])}" if f.get("mic_from") else ""
            print(f"  {f.get('kind', 'npc'):8} fight {fmt(f['t0'])}-{fmt(f['t1'])}"
                  f"  keep {fmt(f['keep'][0])}-{fmt(f['keep'][1])}  {f['chapter']}"
                  f"{'  (auto)' if f['src'] == 'auto' and not (f.get('by_dogtag') or f.get('by_counter') or f.get('by_endscreen')) else ''}"
                  f"{'  (operator: dog tag)' if f.get('by_dogtag') else ''}"
                  f"{'  (operator: counter went up)' if f.get('by_counter') else ''}"
                  f"{'  (operator: end screen count, last gunfire before the death)' if f.get('by_endscreen') else ''}{extra}")
        for b in bodies:
            if b.get("only_note"):
                print(f"  NOTE     {b['note']}")
                continue
            print(f"  body     {fmt(b['t0'])}-{fmt(b['t1'])}  {'YOUR KILL, ' if b['kill'] else ''}{'dog tag' if b['dogtag'] else 'no dog tag'}"
                  f"{'  ' + b['label'] if b['label'] else ''}{'  -- ' + b['note'] if b['note'] else ''}")
        if not clip:
            print("  nothing to keep")
            continue
        kept = sum(s["end"] - s["start"] for s in clip["segments"])
        hold = sum(s.get("end_hold", 0) for s in clip["segments"])
        print(f"  -> {len(clip['segments'])} segments, {kept / 60:.1f} min kept of {raw / 60:.1f}"
              f" ({kept / max(raw, 1):.0%}){f' + {hold:.0f}s end-screen hold' if hold else ''}"
              f"  score {clip['score']}  \"{clip['title']}\"{'  SKIP' if clip.get('skip') else ''}")
        for s in clip["segments"]:
            print(f"     {fmt(s['start'])}-{fmt(s['end'])}  {s['end'] - s['start']:5.1f}s  [{s['chapter']}]  {s['label']}")
        yt = clip["youtube"]
        tags = list(dict.fromkeys((yt.get("hashtags") or []) + TAGS + always))
        yt["hashtags"] = tags[:6]
        clips.append(clip)

    plan = {"source": src, "game": GAME, "playbook": PLAYBOOK, "out_dir": out_dir,
            "mic_track": spec.get("mic_track"), "timeline": timeline, "clips": clips}
    Path(a.out).write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\n{len(clips)} raid clip(s) -> {a.out}")


if __name__ == "__main__":
    main()
