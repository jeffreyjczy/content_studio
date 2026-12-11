"""Story style for merge_highlights.py: one raid clip -> one calm long YouTube video.

Used for Arena Breakout Infinite raid clips (abi_plan.py, "type": "raid"), and for any single
clip with --style story. Unlike the montage styles, nothing is re-timed or beat-synced:
  * the clip's own cuts stay where the planner put them; each hard cut becomes a 0.4 s
    crossfade, or a 1 s dip to black when more than a minute of the raid was skipped
    (with a small "+2 MIN" in the middle of the picture as it comes back, so the viewer
    feels the time pass; the game's own raid timer is top-left already; --no-clock hides it)
  * no zoom punch, flash, shake, teaser or slow-motion
  * music is a quiet bed (default 20 dB under the measured game loudness, --music-level)
    that fades out to near silence around every fight (its build-up and aftermath),
    so footsteps and gunfire carry the tension; several tracks from a folder are chained
  * fade in from black, slow fade out after the end screen; loudness to --lufs (-14)
  * writes <out>.chapters.txt (YouTube chapters: 0:00 Deploy, 1:12 Fight 1: Garage, ...)
    and the usual <out>.json sidecar
"""
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

from paths import FFMPEG, encoder_args  # noqa: E402

XFADE, DIP = 0.4, 1.0        # crossfade at a normal cut / dip to black at a long skip
LONG_SKIP = 60.0             # seconds of raid skipped that count as a long skip
CLOCK_SHOW = 2.2
DUCK_RAMP = 2.0              # music fades over this many seconds into / out of a fight
DUCK_FLOOR_DB = -30.0        # music level inside a fight, relative to the bed
MUSIC_XF = 3.0               # crossfade between chained music tracks
FADE_IN, FADE_OUT, MUSIC_OUT = 0.8, 2.0, 4.0
FIGHT_PAD = 15.0             # kills without fight events: duck this long around them
RELEASE = 4.0                # the music comes back this long after a fight's last shot (the aftermath
                             # plays with music: tension in silence, release with music)
MIN_CHAPTER = 10.0           # YouTube needs chapters of at least 10 s
FONT = "C\\:/Windows/Fonts/arialbd.ttf"


def fmt(t):
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def pieces_of(meta, dur, seg_positions):
    """Continuous takes of the clip: [{t0, t1 (clip), s0, s1 (source), segs: [(seg, clip t0, t1)]}]."""
    segs = meta.get("segments") or []
    if not segs:
        return [{"t0": 0.0, "t1": dur, "s0": None, "s1": None, "segs": []}]
    out = []
    for j, (sg, (c0, c1)) in enumerate(zip(segs, seg_positions(meta))):
        prev = segs[j - 1] if j else None
        cont = prev is not None and not prev.get("hold") and abs(sg["start"] - prev["end"]) <= 0.05
        if cont:
            p = out[-1]
            p["t1"], p["s1"] = c1, sg["end"]
            p["segs"].append((sg, c0, c1))
        else:
            out.append({"t0": c0, "t1": c1, "s0": sg["start"], "s1": sg["end"], "segs": [(sg, c0, c1)]})
    out[-1]["t1"] = min(out[-1]["t1"], dur)
    # the end screen is on screen only briefly: freeze its last frame (planner's "end_hold")
    out[-1]["freeze"] = float(segs[-1].get("end_hold", 0))
    return out


def lay_out(pieces, raid_start):
    """Output start, transition and clock text for every piece. Returns the total length."""
    pos = 0.0
    for i, p in enumerate(pieces):
        p["len"] = p["t1"] - p["t0"] + p.get("freeze", 0.0)
        if i == 0:
            p["fade"], p["trans"], p["clock"] = 0.0, None, None
            p["out0"] = 0.0
        else:
            q = pieces[i - 1]
            skip = (p["s0"] - q["s1"]) if p["s0"] is not None and q["s1"] is not None else 0.0
            long_skip = skip >= LONG_SKIP
            p["fade"] = DIP if long_skip else XFADE
            p["trans"] = "fadeblack" if long_skip else "fade"
            p["skip"] = skip
            p["clock"] = None
            if long_skip:
                p["clock"] = f"+{max(1, round(skip / 60))} MIN"
            p["out0"] = pos - p["fade"]
        pos = p["out0"] + p["len"]
    return pos


def to_out(pieces, clip_t):
    for p in pieces:
        if p["t0"] - 0.01 <= clip_t <= p["t1"] + 0.01:
            return p["out0"] + (clip_t - p["t0"])
    return None


def src_to_out(pieces, s):
    """Source time -> output time, or None when that moment was cut."""
    for p in pieces:
        for sg, c0, c1 in p["segs"]:
            if sg["start"] - 0.01 <= s <= sg["end"] + 0.01:
                return to_out(pieces, c0 + (s - sg["start"]))
    return None


def fight_windows(meta, pieces):
    """Output-time windows where the music stays down: every fight's kept build-up..aftermath."""
    ev = meta.get("events") or []
    wins = []
    # operator fights: silent from the start of the build-up (listening for footsteps);
    # AI fights aren't real tension: the music only drops just before the first shot
    raw = [((e["keep"][0] if e.get("keep") and e.get("kind") == "operator" else e["t"] - 2.0),
            e.get("t_end", e["t"]) + RELEASE)
           for e in ev if e.get("type") == "fight"]
    if not raw:
        raw = [(e["t"] - FIGHT_PAD, e["t"] + RELEASE) for e in ev if e.get("type") in ("kill", "action", "death")]
    for k0, k1 in raw:
        # the parts of the window that survived the cut, in output time
        for p in pieces:
            for sg, c0, c1 in p["segs"]:
                a, b = max(k0, sg["start"]), min(k1, sg["end"])
                if b > a:
                    o0, o1 = to_out(pieces, c0 + a - sg["start"]), to_out(pieces, c0 + b - sg["start"])
                    if o0 is not None and o1 is not None:
                        wins.append([o0, o1])
    wins.sort()
    merged = []
    for w in wins:
        if merged and w[0] - merged[-1][1] <= 2 * DUCK_RAMP + 4:
            merged[-1][1] = max(merged[-1][1], w[1])
        else:
            merged.append(w)
    return merged


def duck_expr(wins, floor_db):
    """volume= expression: 1 in the bed, floor inside the windows, linear ramps of DUCK_RAMP."""
    if not wins:
        return "1"
    floor = 10 ** (floor_db / 20)
    R = DUCK_RAMP
    terms = [f"clip((t-{a - R:.2f})/{R},0,1)*clip(({b + R:.2f}-t)/{R},0,1)" for a, b in wins]
    d = terms[0]
    for x in terms[1:]:
        d = f"max({d},{x})"
    return f"1-{1 - floor:.4f}*{d}"


def chapters(meta, pieces, total):
    rows = []
    for i, p in enumerate(pieces):
        for sg, c0, c1 in p["segs"]:
            name = sg.get("chapter") or sg.get("label") or "Raid"
            t = max(0.0, to_out(pieces, c0) or 0.0)
            # a new take starts a new chapter (two AI fights in a row stay two chapters)
            if not rows or rows[-1][1] != name or rows[-1][2] != i:
                rows.append([t, name, i])
    if not rows:
        return []
    rows[0][0] = 0.0
    # chapters shorter than MIN_CHAPTER join the one before (the first joins the next)
    out = []
    for i, (t, name, _) in enumerate(rows):
        end = rows[i + 1][0] if i + 1 < len(rows) else total
        if out and end - t < MIN_CHAPTER:
            continue
        if out and t - out[-1][0] < MIN_CHAPTER:
            out[-1][1] = name if out[-1][0] > 0 else out[-1][1]
            continue
        out.append([t, name])
    # the same name twice gets a number (YouTube shows them side by side)
    seen = {}
    for row in out:
        n = seen[row[1]] = seen.get(row[1], 0) + 1
        if n > 1:
            row[1] = f"{row[1]} ({n})"
    return out


def run(a, items, seg_positions, probe, loudness, free_name):
    if len(items) != 1:
        sys.exit("--style story makes one video from one raid clip: pass exactly one clip")
    it = items[0]
    clip = it["file"]
    meta = it.get("meta") or {}
    dur, has_audio = probe(clip)
    raid_start = meta.get("raid_start")
    pieces = pieces_of(meta, dur, seg_positions)
    total = lay_out(pieces, raid_start)
    wins = fight_windows(meta, pieces)
    chaps = chapters(meta, pieces, total)
    W, H = (int(x) for x in (a.size or ("2560x1440" if a.hq else "1920x1080")).lower().split("x"))
    mbps = max(12, round(12 * W * H / (1920 * 1080)))

    tracks = []
    if a.music:
        p = Path(a.music)
        from merge_highlights import MUSIC_EXT
        pool = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.suffix.lower() in MUSIC_EXT)
        if not pool:
            sys.exit(f"no music in {p}")
        rng = random.Random(a.seed)
        rng.shuffle(pool)
        need, k = total + 5, 0
        while need > 0 and k < 40:
            t = pool[k % len(pool)]
            td, _ = probe(t)
            tracks.append((t, td))
            need -= td - MUSIC_XF
            k += 1

    print(f"\nstory plan ({total / 60:.1f} min, {len(pieces)} takes from {clip.name}):")
    for p in pieces:
        tr = (f"{p['trans']} {p['fade']:.1f}s" + (f", skipped {p['skip']:.0f}s" if p.get("skip") else "")
              + (f", clock {p['clock']}" if p.get("clock") and a.clock else "")) if p["trans"] else "fade in"
        print(f"  {fmt(p['out0']):>7}  [{tr}]  clip {p['t0']:.1f}-{p['t1']:.1f}  "
              f"{' + '.join(dict.fromkeys((sg.get('chapter') or sg.get('label') or '') for sg, _, _ in p['segs']))}")
    print(f"  music down around {len(wins)} fight(s): " + ", ".join(f"{fmt(x)}-{fmt(y)}" for x, y in wins))
    if tracks:
        print("  music: " + ", ".join(t.name for t, _ in tracks))
    print("  chapters:\n" + "\n".join(f"    {fmt(t)} {n}" for t, n in chaps))
    if len(chaps) < 3:
        print("  note: YouTube shows chapters only when there are at least 3")

    info = {"length": round(total, 2), "style": "story", "music": str(tracks[0][0]) if tracks else None,
            "music_tracks": [str(t) for t, _ in tracks],
            "chapters": [[round(t, 1), n] for t, n in chaps],
            "music_down": [[round(x, 2), round(y, 2)] for x, y in wins],
            "intro": "none", "outro": "fade",
            # one row per take (the Studio preview lists them like clips)
            "clips": [{"file": str(clip), "starts_at": round(p["out0"], 2), "in": round(p["t0"], 2),
                       "out": round(p["t1"], 2), "transition_in": p["trans"], "family": "story",
                       "skip_marker": p.get("clock"), "actions_from": "fights",
                       "score": meta.get("score")} for p in pieces]}
    if a.dry_run:
        if a.plan_json:
            Path(a.plan_json).write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8")
        return

    # ---------------------------------------------------------------- graph
    cmd = [FFMPEG, "-v", "error", "-y"]
    for p in pieces:
        cmd += ["-ss", f"{p['t0']:.3f}", "-t", f"{p['t1'] - p['t0']:.3f}", "-i", str(clip)]
    m0 = len(pieces)
    for t, _ in tracks:
        cmd += ["-i", str(t)]
    tmp = Path(tempfile.mkdtemp(prefix="story_"))
    f = []
    for i, p in enumerate(pieces):
        v = (f"[{i}:v]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,"
             f"setsar=1,format=yuv420p")
        if p.get("freeze"):
            v += f",tpad=stop_mode=clone:stop_duration={p['freeze']:.3f}"
        if p.get("clock") and a.clock:
            tf = tmp / f"clock_{i}.txt"
            tf.write_text(p["clock"], encoding="utf-8")
            tfp = str(tf).replace("\\", "/").replace(":", "\\:")
            fs = round(H / 22)
            al = f"if(lt(t,0.4),t/0.4,if(lt(t,{CLOCK_SHOW - 0.4}),1,max(0,({CLOCK_SHOW}-t)/0.4)))"
            v += (f",drawtext=fontfile='{FONT}':textfile='{tfp}':expansion=none:fontsize={fs}:fontcolor=white:"
                  f"shadowcolor=black@0.7:shadowx=2:shadowy=2:x=(w-text_w)/2:y=(h-text_h)/2:"
                  f"alpha='{al}':enable='lt(t,{CLOCK_SHOW})'")
        f.append(v + ",settb=AVTB[v%d]" % i)
        if has_audio:
            f.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo"
                     + (f",apad=pad_dur={p['freeze']:.3f}" if p.get("freeze") else "") + f"[a{i}]")
        else:
            f.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{p['len']:.3f}[a{i}]")
    vprev, aprev = "v0", "a0"
    for i in range(1, len(pieces)):
        p = pieces[i]
        f.append(f"[{vprev}][v{i}]xfade=transition={p['trans']}:duration={p['fade']:.3f}:offset={p['out0']:.3f}[vx{i}]")
        f.append(f"[{aprev}][a{i}]acrossfade=d={p['fade']:.3f}:c1=tri:c2=tri[ax{i}]")
        vprev, aprev = f"vx{i}", f"ax{i}"
    f.append(f"[{vprev}]fade=t=in:d={FADE_IN},fade=t=out:st={max(0, total - FADE_OUT):.3f}:d={FADE_OUT}[vout]")

    gl = loudness(clip) if has_audio else None
    game_gain = (a.lufs - gl) if gl is not None else 0.0
    f.append(f"[{aprev}]volume={a.game_volume}*{10 ** (game_gain / 20):.4f},"
             f"afade=t=in:d={FADE_IN},afade=t=out:st={max(0, total - FADE_OUT):.3f}:d={FADE_OUT}[game]")
    if tracks:
        level = a.music_level if a.music_level is not None else -20.0
        names = []
        for k, (t, td) in enumerate(tracks):
            ml = loudness(t)
            g = (a.lufs + level - ml) if ml is not None else a.music_volume
            f.append(f"[{m0 + k}:a]aresample=48000,aformat=channel_layouts=stereo,volume={g:.1f}dB[m{k}]")
            names.append(f"m{k}")
        mprev = names[0]
        for k in range(1, len(names)):
            f.append(f"[{mprev}][{names[k]}]acrossfade=d={MUSIC_XF}:c1=tri:c2=tri[mx{k}]")
            mprev = f"mx{k}"
        f.append(f"[{mprev}]atrim=0:{total:.3f},asetpts=PTS-STARTPTS,"
                 f"volume='{duck_expr(wins, DUCK_FLOOR_DB)}':eval=frame,"
                 f"afade=t=in:d=3,afade=t=out:st={max(0, total - MUSIC_OUT):.3f}:d={MUSIC_OUT}[mus]")
        f.append("[game][mus]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.95:level=disabled[aout]")
    else:
        f.append("[game]alimiter=limit=0.95:level=disabled[aout]")

    out = free_name(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".part")
    gf = tmp / "graph.txt"
    gf.write_text(";\n".join(f), encoding="utf-8")
    cmd += ["-/filter_complex", str(gf), "-map", "[vout]", "-map", "[aout]", "-t", f"{total:.3f}",
            *encoder_args(mbps), "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-movflags", "+faststart",
            "-f", "mp4", str(part)]
    print(f"\nrendering {total / 60:.1f} min ...")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        part.unlink(missing_ok=True)
        sys.exit(f"ffmpeg failed:\n{r.stderr[-3000:]}\n(graph: {gf})")
    part.replace(out)
    actual, _ = probe(out)
    info.update(out=str(out), length=round(actual, 2))
    out.with_suffix(".json").write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8")
    ch = out.with_name(out.stem + ".chapters.txt")
    ch.write_text("\n".join(f"{fmt(t)} {n}" for t, n in chaps) + "\n", encoding="utf-8")
    print(f"\nstory video -> {out}  planned {total:.1f}s, actual {actual:.1f}s\nchapters -> {ch}")
