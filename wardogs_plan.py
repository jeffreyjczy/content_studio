"""Turn wardogs_killfeed.py output into a render plan (plan.json for render_clip.py).

Gunplay first: every kill the detector found becomes part of a clip, and the score and
title come from how the kill was made: how many rounds it took (the detector's shot count
from the game audio), the distance and whether it was a headshot (read by the agent from the
kill sheets and passed with --shot), and for multi-kills how fast they came.

Usage:
  python wardogs_plan.py <recording> <kills.json> <plan.json>
         [--shot 333.02=86 --shot 690.84=87h ...] [--drop 2386.92 ...] [--out-dir DIR]

  --shot T=D[h]  the kill at T (the time on the kill sheet, +-1 s) was at D metres; "h" =
                 headshot (skull icon before the distance in the user's feed entry)
  --drop T       not a kill of its own: a duplicate row on the kill sheet (same feed entry
                 as the row before), or not the user's

Cut rules (games/Wardogs.md):
  - one clip per fight (detector cluster: kills <= 30 s apart, no down between); kills more
    than 10 s apart become separate segments, waiting in between dropped
  - start 6 s before the first kill, 3 s before later segments; segments at least 4 s
  - end kill_tail_seconds (settings.json) after the last kill; if the user goes down within
    10 s, end just BEFORE the down (down time - one keyframe - 0.2 s): never shown
  - a long-range kill (>= 80 m) or 3+ kills: the last 2.5 s get "layout": "blur" (the merger
    keeps the whole frame, so the kill feed with the distance stays in vertical Shorts)
Scores (hook/action/payoff 0-10, score = sum * 10 / 3):
  - kills: action 3 / 6 / 8 / 9 / 10 for 1 / 2 / 3 / 4 / 5+; hook 5 / 6 / 7
  - multi-kill pace (average gap between kills): <= 1.5 s +1 hook +2 action, <= 3.5 s +1
    action, <= 8 s 0, slower -1 action
  - gunplay per kill (GUNPLAY): one-tap +2, 2-3 round burst +1, headshot +1, distance
    >= 150 m +3, >= 80 m +2, >= 40 m +1; a single kill gets the full bonus, a multi-kill
    half the sum (rounded up). Action above 10 spills into the hook.
  - payoff: survived 6 (one kill) / 7 (more); went down 4 / 5
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

from valorant_plan import pace

HERE = Path(__file__).resolve().parent
BIN = Path(r"C:\Users\jeffr\AppData\Local\Microsoft\WinGet\Packages"
           r"\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.1-full_build\bin")

GAME, PLAYBOOK, OUT_ROOT = "Wardogs", "games/Wardogs.md", r"E:\Highlights\Wardogs"
TAGS = ["#wardogs"]
JOIN_GAP = 10.0
LEAD_FIRST, LEAD_LATER = 6.0, 3.0     # 6 s: the merger's cold/riser intro keeps up to 6 s
TAIL, DOWN_NEAR, DEATH_GAP = 4.0, 10.0, 0.2
MIN_SEG, BLUR_TAIL = 4.0, 2.5
LONG = 80                              # metres: a long shot (blur tail, title)
SNIPE = 150
WORD = {1: "Kill", 2: "Double Kill", 3: "Triple Kill", 4: "Quad Kill"}


def audio_tracks(src):
    r = subprocess.run([str(BIN / "ffprobe.exe"), "-v", "error", "-select_streams", "a",
                        "-show_entries", "stream=index", "-of", "csv=p=0", src],
                       capture_output=True, text=True)
    return len([x for x in r.stdout.split() if x.strip()])


def gunplay(k):
    """Bonus points and words for one kill: rounds, headshot, distance."""
    pts, words = 0, []
    s, d, hs = k.get("shots"), k.get("dist"), k.get("headshot")
    if s == 1:
        pts += 2
        words.append("One-Tap")
    elif s in (2, 3):
        pts += 1
        words.append("Burst")
    if hs:
        pts += 1
        words.append("Headshot")
    if d is not None:
        pts += 3 if d >= SNIPE else 2 if d >= LONG else 1 if d >= 40 else 0
    return pts, words


def score(ks, died):
    n = len(ks)
    hook = {1: 5, 2: 6}.get(n, 7)
    action = {1: 3, 2: 6, 3: 8, 4: 9}.get(n, 10)
    kts = [k["t"] for k in ks]
    pc = pace(kts) if n >= 2 else None
    if pc:
        hook += pc[1]
        action = max(1, action + pc[2])
    bonus = sum(gunplay(k)[0] for k in ks)
    action += bonus if n == 1 else math.ceil(bonus / 2)
    if n == 1 and ks[0].get("dist") is not None and ks[0]["dist"] >= SNIPE:
        hook += 1                      # the shot itself is the hook
    hook, action = min(10, hook + max(0, action - 10)), min(10, action)
    payoff = (4 if n == 1 else 5) if died else (6 if n == 1 else 7)
    return round((hook + action + payoff) * 10 / 3), {"hook": hook, "action": action, "payoff": payoff}


def describe(ks, died):
    """(title, hook idea, story, extra hashtags)"""
    n = len(ks)
    hs = sum(1 for k in ks if k.get("headshot"))
    taps = [k for k in ks if k.get("shots") == 1]
    dists = [k["dist"] for k in ks if k.get("dist") is not None]
    far = max(dists) if dists else None
    tags = []
    if hs:
        tags.append("#headshot")
    if taps:
        tags.append("#onetap")
    if far is not None and far >= SNIPE:
        tags.append("#sniper")
    if n == 1:
        k = ks[0]
        words = gunplay(k)[1]
        core = " ".join(words) if words else ("Long Shot" if far is not None and far >= LONG else "Clean Kill")
        if words and words[-1] != "Headshot":
            core += " Kill"
        title = core + (f" at {far} m" if far is not None and far >= 40 else "")
        if died:
            title += " Before Going Down"
        hook = core.upper() + (f" / {far} M" if far is not None and far >= 40 else "") \
            + (" / THEN DOWN" if died else "")
        how = {1: "a single round", 2: "a 2-round burst", 3: "a 3-round burst"}.get(k.get("shots"))
        story = ("The user drops an enemy" + (f" at {far} m" if far is not None else "")
                 + (" with a headshot" if k.get("headshot") else "")
                 + (f", {how}" if how else "") + (", then goes down" if died else "") + ".")
        return title, hook, story, tags
    word = WORD.get(n, f"{n} Kills")
    pc = pace([k["t"] for k in ks])
    extra = []
    if hs:
        extra.append(f"{hs} Headshot{'s' if hs > 1 else ''}")
    elif taps:
        extra.append(f"{len(taps)} One-Tap{'s' if len(taps) > 1 else ''}")
    title = word + (", " + extra[0] if extra else "") + (" Then Down" if died else "")
    span = ks[-1]["t"] - ks[0]["t"]
    hook = f"{word.upper()} / " + (f"IN {span:.1f} SECONDS" if span <= 5 else
                                    ("THEN GOES DOWN" if died else (extra[0].upper() if extra else "ONE FIGHT")))
    story = (f"The user takes out {n} enemies in {span:.0f} s"
             + (f", {hs} with headshots" if hs else "")
             + (f", the farthest at {far} m" if far is not None and far >= 40 else "")
             + (", then goes down" if died else "") + ".")
    if pc:
        story += f" Pace: {pc[0]} ({pc[3]} s between kills)."
    return title, hook, story, tags


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("kills")
    ap.add_argument("out")
    ap.add_argument("--shot", action="append", default=[], metavar="T=D[h]")
    ap.add_argument("--drop", action="append", default=[], type=float, metavar="T")
    ap.add_argument("--out-dir")
    a = ap.parse_args()

    d = json.loads(Path(a.kills).read_text(encoding="utf-8"))
    settings = json.loads((HERE / "settings.json").read_text(encoding="utf-8"))
    always = settings.get("always_hashtags", ["#gaming"])
    tail = float(settings.get("kill_tail_seconds", TAIL))
    kf = float(d.get("keyframe_interval", 0.5))
    kills = [dict(k) for k in d["kills"]]
    downs = [x["t"] for x in d["downs"]]

    def find(t):
        near = [k for k in kills if abs(k["t"] - t) <= 1.0 or abs(k["banner"] - t) <= 1.0]
        return min(near, key=lambda k: abs(k["t"] - t)) if near else None

    warnings = []
    for t in a.drop:
        k = find(t)
        if k is None:
            warnings.append(f"--drop {t} matches no kill")
        else:
            k["dropped"] = True
    for x in a.shot:
        t, _, v = x.partition("=")
        k = find(float(t))
        v = v.strip().lower()
        if k is None or not v:
            warnings.append(f"--shot {x} matches no kill" if k is None else f"--shot {x}: no distance")
            continue
        k["headshot"] = v.endswith("h")
        k["dist"] = int(v.rstrip("h")) if v.rstrip("h") else None
    kills = [k for k in kills if not k.get("dropped")]

    # fights: kills <= 30 s apart with no down between (same rule as the detector)
    fights = []
    for k in kills:
        f = fights[-1] if fights else None
        if f and k["t"] - f[-1]["t"] <= 30 and not any(f[-1]["t"] < x <= k["t"] for x in downs):
            f.append(k)
        else:
            fights.append([k])

    clips, title_count = [], {}
    for ks in fights:
        kts = [k["t"] for k in ks]
        nd = [x for x in downs if kts[-1] - kf <= x <= kts[-1] + DOWN_NEAR]
        died_at = nd[0] if nd else None
        died = died_at is not None
        groups = [[ks[0]]]
        for k in ks[1:]:
            (groups[-1].append(k) if k["t"] - groups[-1][-1]["t"] <= JOIN_GAP else groups.append([k]))
        segs = []
        for gi, g in enumerate(groups):
            s = g[0]["t"] - (LEAD_FIRST if gi == 0 else LEAD_LATER)
            e = g[-1]["t"] + tail
            if gi == len(groups) - 1 and died:
                e = max(died_at - kf - DEATH_GAP, g[-1]["t"])
            s = max(s, segs[-1]["end"] if segs else 0.0)
            if e - s < MIN_SEG:
                s = max(e - MIN_SEG, segs[-1]["end"] if segs else 0.0)
            if segs and s - segs[-1]["end"] < 3.0:
                segs[-1]["end"] = round(e, 2)
                segs[-1]["label"] += f" + {len(g)} kill(s)"
                continue
            segs.append({"start": round(s, 2), "end": round(e, 2),
                         "label": f"{len(g)} kill(s)" + (" + down" if died and gi == len(groups) - 1 else "")})
        far = max([k.get("dist") or 0 for k in ks])
        if (len(ks) >= 3 or far >= LONG) and segs[-1]["end"] - segs[-1]["start"] >= BLUR_TAIL + 3.5:
            last = segs[-1]
            cut = round(last["end"] - BLUR_TAIL, 2)
            segs[-1] = {"start": last["start"], "end": cut, "label": last["label"]}
            segs.append({"start": cut, "end": last["end"], "label": "kill feed", "layout": "blur"})

        title, hook, story, extra = describe(ks, died)
        title_count[title] = title_count.get(title, 0) + 1
        if title_count[title] > 1:
            title = f"{title} {title_count[title]}"
        sc, parts = score(ks, died)
        tags = TAGS + [t for t in always if t not in TAGS] + extra
        events = [{"t": round(k["t"] - 0.1, 2), "type": "kill"} for k in ks]
        if died:
            events.append({"t": round(segs[-1]["end"] - 0.05, 2), "type": "death"})
        pc = pace(kts)
        clips.append({
            "title": title, "type": "moment", "score": sc, "score_parts": parts,
            "hook": hook, "story": story,
            "youtube": {"title": f"{title} | Wardogs"[:70],
                        "description": f"{WORD.get(len(ks), str(len(ks)) + ' kills') if len(ks) > 1 else 'A kill'}"
                                       f" on an official Wardogs server.",
                        "hashtags": tags[:6]},
            "segments": segs, "events": events,
            "why": "Detector: " + "; ".join(
                f"kill {k['t']:.1f}s shots {k.get('shots') if k.get('shots') is not None else '?'}"
                + (f" {k['dist']} m" if k.get("dist") is not None else "")
                + (" headshot" if k.get("headshot") else "") for k in ks)
                + (f"; down at {died_at:.1f}s" if died else "; survived")
                + (f"; pace {pc[0]} ({pc[3]} s)" if pc else ""),
        })

    # lives for the timeline: from each down to the next
    timeline, start = [], 0.0
    for x in downs + [None]:
        n = sum(1 for k in kills if start <= k["t"] < (x if x is not None else 1e12))
        timeline.append({"phase": f"life {len(timeline) + 1}", "start": round(start, 1),
                         "end": round(x, 1) if x is not None else None,
                         "result": "down" if x is not None else "recording ends", "kills": n})
        if x is not None:
            start = x

    stem = Path(a.src).stem
    plan = {"source": a.src, "game": GAME, "playbook": PLAYBOOK,
            "out_dir": a.out_dir or str(Path(OUT_ROOT) / stem),
            "mic_track": 1 if audio_tracks(a.src) >= 2 else None,
            "timeline": timeline, "clips": clips}
    Path(a.out).write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")

    told = sum(1 for k in kills if "dist" in k)
    print(f"{len(clips)} clips, {len(kills)} kills ({told} with distance from --shot), "
          f"{len(downs)} downs; mic track: {plan['mic_track']}; out_dir: {plan['out_dir']}")
    for c in sorted(clips, key=lambda c: -c["score"]):
        ln = sum(s["end"] - s["start"] for s in c["segments"])
        print(f"  {c['score']:3d}  {ln:5.1f}s  {len(c['segments'])} seg  {c['title']}")
    for w in warnings:
        print("  WARNING: " + w)


if __name__ == "__main__":
    sys.exit(main())
