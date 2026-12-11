"""Split a multi-kill short into smaller shorts, one per kill.

    python split_kills.py plan <short.mp4> [--json OUT]
    python split_kills.py make <short.mp4> [--pieces 0,2] [--each] [--json OUT]

make puts the chosen pieces together into ONE new short (pieces next to each other keep the
footage between them; a skipped piece is cut out). --each makes one short per piece instead.

The kill times come from the short's clips.json entry (events, mapped onto the clip through its
segments). Kills less than GROUP_GAP s apart stay together in one piece (a spray double kill is
one moment). Pieces never overlap, so two of them can sit in one merge without footage playing
twice; they never cross a hard cut inside the short either.

Each piece is cut from the short file itself (the recording may already be cleaned up) and
re-encoded so the cuts are frame-exact. It is added to the same folder and clips.json with
segments and events in source time, so the merge, auto-fill and the cards treat it like any
other short. The original short is left alone. Entries carry split_from / split_range, so
making the same piece again is skipped."""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from paths import FFMPEG, FFPROBE, encoder_args  # noqa: E402
from merge_highlights import seg_positions, clip_time_map, probe  # noqa: E402
from render_clip import write_youtube_txt, safe_title  # noqa: E402

LEAD = 3.0        # seconds kept before a piece's first kill
TAIL = 2.5        # seconds kept after its last kill
LAST_TAIL = 6.0   # the short's last piece keeps up to this much (round win, multi-kill feed)
GROUP_GAP = 2.5   # kills closer than this are one piece
FIRE_PRE = 1.0    # a gunfight that started earlier: keep from this long before its first shot
MIN_GAP = 0.8     # between two pieces: at least this long after the earlier piece's last kill
COUNT = {1: "Kill", 2: "Double Kill", 3: "Triple Kill", 4: "Quadra Kill", 5: "Ace"}


def load(short):
    f = Path(short)
    mj = f.parent / "clips.json"
    if not mj.exists():
        raise ValueError("This short has no clips.json, so its kill times are unknown.")
    data = json.loads(mj.read_text(encoding="utf-8-sig"))
    entry = next((c for c in data.get("clips", []) if str(c.get("file", "")).lower() == f.name.lower()), None)
    if entry is None:
        raise ValueError("This short isn't listed in its clips.json.")
    return f, mj, data, entry


def takes(meta, dur):
    """Clip ranges of the continuous takes (segments back to back in the source)."""
    segs, pos = meta.get("segments") or [], seg_positions(meta)
    if not segs:
        return [(0.0, dur)]
    out = []
    for j, (sg, (t0, t1)) in enumerate(zip(segs, pos)):
        if out and abs(sg["start"] - segs[j - 1]["end"]) <= 0.05 and not segs[j - 1].get("hold"):
            out[-1][1] = t1
        else:
            out.append([t0, t1])
    out[-1][1] = min(max(out[-1][1], 0.0), dur) or dur
    return [tuple(t) for t in out]


def plan(short):
    f, _, _, meta = load(short)
    dur = probe(f)[0] if not meta.get("length") else float(meta["length"])
    tmap = clip_time_map(meta)
    ev = meta.get("events") or []
    kills = sorted(t for t in (tmap(e["t"]) for e in ev if e.get("type") in ("kill", "action")) if t is not None)
    deaths = sorted(t for t in (tmap(e["t"]) for e in ev if e.get("type") == "death") if t is not None)
    fires = sorted(t for t in (tmap(e["t"]) for e in ev if e.get("type") == "fire") if t is not None)
    if len(kills) < 2:
        return {"ok": True, "file": str(f), "kills": len(kills), "pieces": [],
                "note": "This short has fewer than 2 known kills, so there's nothing to split."}
    tk = takes(meta, dur)
    take_of = lambda t: next((i for i, (a, b) in enumerate(tk) if a - 0.05 <= t <= b + 0.05), len(tk) - 1)
    groups = []
    for k in kills:
        if groups and take_of(k) == take_of(groups[-1][-1]) and k - groups[-1][-1] < GROUP_GAP:
            groups[-1].append(k)
        else:
            groups.append([k])
    pieces = []
    for i, g in enumerate(groups):
        a0, b0 = tk[take_of(g[0])]
        last = i == len(groups) - 1
        start = g[0] - LEAD
        fs = [x for x in fires if g[0] - 8.0 <= x <= g[0]]
        if fs:
            start = min(start, fs[0] - FIRE_PRE)
        end = g[-1] + (LAST_TAIL if last else TAIL)
        dd = [d for d in deaths if g[-1] <= d <= end + 0.5]       # dying right after: show it
        if dd:
            end = max(end, dd[0] + 1.0)
        pieces.append({"kills": g, "start": max(a0, start), "end": min(b0, end), "take": take_of(g[0])})
    for p, q in zip(pieces, pieces[1:]):            # no overlap inside a take
        if p["take"] == q["take"] and p["end"] > q["start"]:
            lo, hi = p["kills"][-1] + MIN_GAP, q["kills"][0] - 0.3
            m = min(max((p["kills"][-1] + q["kills"][0]) / 2, lo), hi)
            p["end"], q["start"] = m, m
    done = {tuple(c.get("split_range") or ()) for c in load(short)[2].get("clips", [])
            if str(c.get("split_from", "")).lower() == f.name.lower()}
    n = len(kills)
    out = []
    for i, p in enumerate(pieces):
        k0 = kills.index(p["kills"][0]) + 1
        rng = (round(p["start"], 2), round(p["end"], 2))
        out.append({"i": i, "in": rng[0], "out": rng[1], "len": round(rng[1] - rng[0], 2),
                    "kills": [round(k - p["start"], 2) for k in p["kills"]], "first": k0, "count": len(p["kills"]),
                    "label": (f"Kill {k0}" if len(p["kills"]) == 1 else f"Kills {k0}-{k0 + len(p['kills']) - 1}") + f" of {n}",
                    "take": p["take"], "done": rng in done})
    return {"ok": True, "file": str(f), "kills": n, "pieces": out}


def spans_of(pieces):
    """The clip ranges a set of chosen pieces becomes: neighbouring pieces in one take join into
    one continuous range (the footage between them stays), anything else is cut across."""
    out = []
    for p in sorted(pieces, key=lambda x: x["i"]):
        if out and out[-1]["last"] == p["i"] - 1 and out[-1]["take"] == p["take"]:
            out[-1].update(out=p["out"], last=p["i"])
        else:
            out.append({"in": p["in"], "out": p["out"], "take": p["take"], "last": p["i"]})
    return [(s["in"], s["out"]) for s in out]


def label_of(pieces, nkills):
    """'Kill 3 of 5', 'Kills 1-3 of 5' (one run of kills) or 'Kills 1, 3 & 4 of 5'."""
    ks = [p["first"] + j for p in sorted(pieces, key=lambda x: x["i"]) for j in range(p["count"])]
    if len(ks) == 1:
        return f"Kill {ks[0]} of {nkills}"
    if ks == list(range(ks[0], ks[-1] + 1)):
        return f"Kills {ks[0]}-{ks[-1]} of {nkills}"
    return f"Kills {', '.join(map(str, ks[:-1]))} & {ks[-1]} of {nkills}"


def _piece_meta(meta, chosen, spans, npieces, nkills, fname, label):
    segs, pos = [], 0.0
    for a, b in spans:
        for sg, (t0, t1) in zip(meta.get("segments") or [], seg_positions(meta)):
            lo, hi = max(a, t0), min(b, t1)
            if hi - lo < 0.05:
                continue
            s0 = sg["start"] + (lo - t0)
            s1 = min(sg["end"], s0 + (hi - lo))
            n = {k: v for k, v in sg.items() if k not in ("start", "end", "clip_start", "clip_end", "hold")}
            n.update({"start": round(s0, 3), "end": round(s1, 3),
                      "clip_start": round(pos + lo - a, 3), "clip_end": round(pos + hi - a, 3)})
            segs.append(n)
        pos += b - a
    src = [(s["start"], s["end"]) for s in segs]
    ev = [e for e in meta.get("events") or [] if any(s0 - 0.01 <= e["t"] <= s1 + 0.01 for s0, s1 in src)]
    parts = meta.get("score_parts") or {}
    base = round((meta.get("score") or 50) / 10)
    hook, act, pay = (int(parts.get(k, base)) for k in ("hook", "action", "payoff"))
    idx = {p["i"] for p in chosen}
    first, last = 0 in idx, npieces - 1 in idx
    count = sum(p["count"] for p in chosen)
    sp = {"hook": hook if first else max(3, hook - 1),
          "action": max(2, min(10, act - (nkills - count))),
          "payoff": pay if last else max(3, pay - 2)}
    m = {k: v for k, v in meta.items() if k in ("type", "match", "round", "game", "map")}
    m.update({"file": fname, "segments": segs, "events": ev, "length": round(pos, 2),
              "score_parts": sp, "score": round(sum(sp.values()) * 10 / 3), "encoding": "split",
              "match_end": meta.get("match_end") if last else None,
              "split_from": meta["file"], "split_range": [spans[0][0], spans[-1][1]],
              "why": f"Split from {meta['file']}: {label.lower()}."})
    if len(spans) > 1:
        m["split_spans"] = [list(x) for x in spans]
    return m


def _cut(src, spans, mbps, out):
    """Encode the spans of `src` back to back into `out` (frame-exact)."""
    if len(spans) == 1:
        a, b = spans[0]
        cmd = ["-ss", f"{a:.3f}", "-i", str(src), "-t", f"{b - a:.3f}", "-map", "0:v:0", "-map", "0:a:0?"]
    else:
        has_audio = bool(subprocess.run([FFPROBE, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                                         "-of", "csv=p=0", str(src)], capture_output=True, text=True).stdout.strip())
        fc, ins = [], ""
        for j, (a, b) in enumerate(spans):
            fc.append(f"[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS[v{j}]")
            ins += f"[v{j}]"
            if has_audio:
                fc.append(f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS[a{j}]")
                ins += f"[a{j}]"
        fc.append(f"{ins}concat=n={len(spans)}:v=1:a={int(has_audio)}[v]" + ("[a]" if has_audio else ""))
        cmd = ["-i", str(src), "-filter_complex", ";".join(fc), "-map", "[v]"] + (["-map", "[a]"] if has_audio else [])
    return subprocess.run([FFMPEG, "-v", "error", "-y", *cmd, *encoder_args(mbps), "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)],
                          capture_output=True, text=True)


def make(short, which=None, each=False):
    """Cut the chosen pieces into ONE new short (each=True: one short per piece)."""
    f, mj, data, meta = load(short)
    pl = plan(short)
    chosen = [p for p in pl["pieces"] if which is None or p["i"] in which]
    if not chosen:
        return {"ok": True, "made": [], "note": "No pieces picked."}
    done = {tuple(x for sp in (c.get("split_spans") or [c.get("split_range") or ()]) for x in sp)
            for c in data.get("clips", []) if str(c.get("split_from", "")).lower() == f.name.lower()}
    groups = [[p] for p in chosen] if each else [chosen]
    todo = []
    for g in groups:
        spans = [(round(a, 2), round(b, 2)) for a, b in spans_of(g)]
        if tuple(x for sp in spans for x in sp) not in done:
            todo.append((g, spans))
    if not todo:
        return {"ok": True, "made": [], "skipped": len(groups), "note": "That short was already made."}
    dur, _, w, h = probe(f, size=True)
    mbps = min(80, max(20, round(30 * (w * h) / (1920 * 1080))))
    yt = meta.get("youtube") or {}
    title = re.sub(r"\s*[|]\s*[^|]+$", "", yt.get("title") or re.sub(r"^\d+[a-z]*\s*-\s*", "", f.stem)).strip()
    game_tail = (yt.get("title") or "")[len(title):].strip()          # "| CS2"
    # pieces are named after the short they come from (01 -> 01a, 01b ...), so they sort right
    # after it in Studio and in Explorer (and a pipeline rerun's stale sweep, which only knows
    # "NN - ", leaves them alone)
    code = lambda name: (m.group(1) if (m := re.match(r"(\d+[a-z]*)\s*-", name)) else None)
    taken = {code(str(c.get("file", ""))) for c in data.get("clips", [])} | {code(x.name) for x in f.parent.glob("*.mp4")}
    prefix = code(f.name) or f"{max((int(re.match(r'\d+', t).group()) for t in taken if t), default=0) + 1:02d}"

    def next_code():
        for k in range(26):
            c = prefix + chr(97 + k)
            if c not in taken:
                taken.add(c)
                return c
        raise RuntimeError("No free name left for another piece.")
    made = []
    for g, spans in todo:
        label = label_of(g, pl["kills"])
        if len(g) == 1:
            p = g[0]
            what = COUNT.get(p["count"], f"{p['count']} Kills") if p["count"] > 1 else f"Kill {p['first']}"
        else:
            what = re.sub(r" of \d+$", "", label)
        stem = f"{next_code()} - {safe_title(f'{title} - {what}')}"
        out = f.parent / f"{stem}.mp4"
        r = _cut(f, spans, mbps, out)
        if r.returncode or not out.exists():
            out.unlink(missing_ok=True)
            raise RuntimeError(f"ffmpeg failed on {label}:\n{r.stderr[-800:]}")
        m = _piece_meta(meta, g, spans, len(pl["pieces"]), pl["kills"], out.name, label)
        m["length"] = round(probe(out)[0], 2)
        ytn = {"title": f"{title} ({label.lower()}) {game_tail}".strip()[:100],
               "description": yt.get("description") or "", "hashtags": yt.get("hashtags") or []}
        m["youtube"] = ytn
        m["story"] = f"{label} from: {meta.get('story') or title}"
        m["hook"] = what.upper()
        data.setdefault("clips", []).append(m)
        mj.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")   # after each short
        write_youtube_txt(out, {**ytn, "story": m["story"], "hook": m["hook"]})
        made.append(str(out))
    return {"ok": True, "made": made, "skipped": len(groups) - len(todo)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["plan", "make"])
    ap.add_argument("short")
    ap.add_argument("--pieces", help="comma-separated piece numbers (from plan) to make; default all")
    ap.add_argument("--each", action="store_true", help="one short per piece instead of one short of all of them")
    ap.add_argument("--json", help="write the result here")
    a = ap.parse_args()
    try:
        res = plan(a.short) if a.cmd == "plan" else make(a.short, {int(x) for x in a.pieces.split(",")} if a.pieces else None, a.each)
    except (ValueError, RuntimeError, OSError) as e:
        res = {"ok": False, "error": str(e)}
    txt = json.dumps(res, indent=1, ensure_ascii=False)
    if a.json:
        Path(a.json).write_text(txt, encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
