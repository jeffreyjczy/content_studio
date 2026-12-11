"""Arena Breakout Infinite: prepare a recording in one go (the run card's first step).

Runs everything before the agent has to look at anything: claim in the ledger, probe,
free space, game-audio loudness, the mic transcript, abi_detect.py (raids, end screens,
inventory screens, the Operators Eliminated counter, dog-tag bodies), a DRAFT raids.json
from that, the planner's first pass, and the check images. The agent then only reads the
images, fills in what a script can't read (map, zone, Operators Elim'd, Loot Value, place
names, titles) and runs the planner and render_clip.py.

Usage:
  python abi_prep.py "<recording>"            normal run (claims the recording)
  python abi_prep.py "<recording>" --resume   again after a timeout (no claim; reuses the
                                              detector scan, loudness and transcript)
  python abi_prep.py "<recording>" --zoom T   one frame at T s, 1280 px wide: <work>/zoom_T.jpg
  --no-mic        skip the mic transcript (no mic track, or to save time)
  --no-claim      for testing on a recording that is already done

Work folder: <work root>\\<recording name>. Writes there:
  rms_a0.txt, mic.json, detect.json, raids.json (draft), plan.json (first pass), and
  check\\end.jpg       the end screen of every raid (mode, map, zone, raid time, Loot Value,
                       Total Eliminations, Operators Elim'd)
  check\\counter.jpg   the inventory header at every change of the Operators Eliminated counter
  check\\bodies.jpg    the body panel of every body linked to a kill (dog tag check)
  check\\fights.jpg    4 frames before the last shot of every operator fight (name the place)
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
from paths import BIN, FFMPEG, HIGHLIGHTS_ROOT, WORK_ROOT  # noqa: E402

GAME = "Arena Breakout Infinite"
MIN_FREE_GB = 5
FONT = cv2.FONT_HERSHEY_SIMPLEX


def run(args, title, py=None, fatal=True):
    print(f"\n=== {title} ===", flush=True)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", HF_HUB_DISABLE_SYMLINKS_WARNING="1")
    r = subprocess.run([py or sys.executable, *args], cwd=HERE, env=env, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    out = (r.stdout + r.stderr).rstrip()
    if out:
        print(out, flush=True)
    if r.returncode and not fatal:
        print(f"\nWARNING: {title} failed (exit code {r.returncode}); carrying on without it.")
        return None
    if r.returncode:
        print(f"\nERROR: {title} failed (exit code {r.returncode}). Stop here and report this output;"
              " run `ledger.py fail` if nothing can be rendered.")
        sys.exit(2)
    return out


def probe(src):
    r = subprocess.run([str(BIN / "ffprobe.exe"), "-v", "error", "-show_entries",
                        "stream=codec_type,codec_name,width,height,r_frame_rate:format=duration",
                        "-of", "json", src], capture_output=True, text=True, check=True)
    j = json.loads(r.stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    n, _, dn = v["r_frame_rate"].partition("/")
    audio = sum(1 for s in j["streams"] if s["codec_type"] == "audio")
    return float(j["format"]["duration"]), v["width"], v["height"], float(n) / float(dn or 1), audio


def grab(src, t):
    """One frame at t (accurate seek), as a 1920x1080 BGR array."""
    raw = subprocess.run([FFMPEG, "-v", "error", "-ss", f"{t:.3f}", "-i", src, "-frames:v", "1",
                          "-vf", "scale=1920:1080", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                         capture_output=True).stdout
    if len(raw) < 1920 * 1080 * 3:
        return np.zeros((1080, 1920, 3), np.uint8)
    return np.frombuffer(raw, np.uint8).reshape(1080, 1920, 3).copy()


def label(img, text, scale=0.6):
    out = np.zeros((img.shape[0] + 26, img.shape[1], 3), np.uint8)
    out[26:] = img
    cv2.putText(out, text, (6, 19), FONT, scale, (0, 255, 255), 1, cv2.LINE_AA)
    return out


def grid(tiles, cols, path):
    if not tiles:
        return None
    h = max(t.shape[0] for t in tiles)
    w = max(t.shape[1] for t in tiles)
    tiles = [cv2.copyMakeBorder(t, 0, h - t.shape[0], 0, w - t.shape[1], cv2.BORDER_CONSTANT) for t in tiles]
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)]
    img = np.vstack(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), img, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return path


def fmt(t):
    t = int(round(t))
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def zoom(src, work, t):
    work.mkdir(parents=True, exist_ok=True)
    dst = work / f"zoom_{t:g}.jpg"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-ss", f"{t}", "-i", src, "-frames:v", "1", "-an",
                    "-vf", "scale=1280:-2", "-q:v", "3", str(dst)], check=True)
    print(dst)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--no-claim", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--no-mic", action="store_true")
    ap.add_argument("--zoom", type=float, action="append", metavar="T")
    a = ap.parse_args()

    src = Path(a.src)
    work = WORK_ROOT / src.stem
    if a.zoom:
        for t in a.zoom:
            zoom(str(src), work, t)
        return
    if src.parent.name.lower() != GAME.lower():
        sys.exit(f"ERROR: abi_prep.py is for {GAME} recordings (folder is '{src.parent.name}').")
    if not src.exists():
        sys.exit(f"ERROR: not found: {src}")
    if not (a.resume or a.no_claim):
        run(["ledger.py", "claim", str(src)], "Claim")
    work.mkdir(parents=True, exist_ok=True)

    print("\n=== Probe ===")
    dur, w, h, fps, audio = probe(str(src))
    drive = HIGHLIGHTS_ROOT.anchor or str(HIGHLIGHTS_ROOT)
    free = shutil.disk_usage(drive).free / 1e9
    print(f"{dur:.0f} s ({dur / 60:.1f} min), {w}x{h} {fps:g} fps, {audio} audio track(s); free on {drive} {free:.1f} GB")
    if free < MIN_FREE_GB:
        print(f"STOP: less than {MIN_FREE_GB} GB free on {drive}. Don't render; report it.")
    mic_track = 1 if audio >= 2 else None

    rms = work / "rms_a0.txt"
    if not (a.resume and rms.exists()):
        print("\n=== Game-audio loudness ===", flush=True)
        # the file name is relative: ffmpeg's filter option parser doesn't take a drive colon
        subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(src), "-vn", "-map", "0:a:0", "-af",
                        "aresample=8000,asetnsamples=8000,astats=metadata=1:reset=1,"
                        "ametadata=print:key=lavfi.astats.Overall.RMS_level:file=rms_a0.txt",
                        "-f", "null", "NUL"], cwd=work, check=True)
        print(f"{rms}")

    mic = work / "mic.json"
    if mic_track is not None and not a.no_mic and not (a.resume and mic.exists()):
        wpy = HERE / ".venv" / "Scripts" / "python.exe"
        run(["transcribe.py", str(src), str(mic_track), str(mic)], "Mic transcript",
            py=str(wpy) if wpy.exists() else None, fatal=False)   # it only refines build-ups

    det = work / "detect.json"
    dargs = ["abi_detect.py", str(src), str(det)] + (["--reuse"] if a.resume else [])
    run(dargs, "Detector")
    d = json.loads(det.read_text(encoding="utf-8"))

    # ---- draft raids.json: everything the detector knows; the agent adds what it reads
    out_dir = str(HIGHLIGHTS_ROOT / GAME / src.stem)
    raids = []
    for r in d["raids"]:
        raids.append({
            "start": r["start"], "end": r["end"], "result": r["result"],
            "end_screen": r["end_screen"], "death": r["death"], "spectating": r["spectating"],
            "map": None, "zone": None, "mode": None, "operators": None, "loot_value": None,
            "inventory": r["inventory"], "brackets": r["brackets"],
            "bodies": [{"t0": b["t0"], "t1": b["t1"], "dogtag": True, "kill": b["kill"], "runs": b["runs"],
                        "bracket": b["kill"]}
                       for b in r["bodies"]],
            "fight_labels": [], "fights": [], "loot": [], "keep": [], "drop": [],
            "title": None, "hook": "", "story": "", "skip": bool(r["spectating"])})
    spec = {"source": str(src), "out_dir": out_dir, "mic_track": mic_track, "raids": raids}
    raids_path = work / "raids.json"
    if a.resume and raids_path.exists():
        print(f"\nraids.json exists, kept (--resume): {raids_path}")
    else:
        raids_path.write_text(json.dumps(spec, indent=1, ensure_ascii=False), encoding="utf-8")
    plan_path = work / "plan.json"
    pargs = ["abi_plan.py", str(raids_path), str(rms), str(plan_path)]
    if mic.exists():
        pargs += ["--mic", str(mic)]
    run(pargs, "Plan, first pass")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))

    # ---- check images
    print("\n=== Check images ===", flush=True)
    chk = work / "check"
    s = str(src)
    ends, counters, bodies, fights = [], [], [], []
    for i, r in enumerate(d["raids"], 1):
        tag = f"raid {i} ({fmt(r['start'])}-{fmt(r['end'])})"
        if r["spectating"]:
            continue
        if r["end_screen"] is not None:
            f = grab(s, r["end_screen"] - 0.15)
            # title, the mode / map / zone / raid-time line above it and the numbers below (centred)
            ends.append(label(cv2.resize(f[260:820, 600:1320], (540, 420)), f"{tag} {r['result']}", 0.5))
        for g in r["counter"]:
            # the header at the first and the last keyframe with this value (one of them can
            # catch the inventory opening or closing)
            pair = np.hstack([grab(s, g["first"])[8:58, 1280:1920], grab(s, g["last"])[8:58, 1280:1920]])
            counters.append(label(pair, f"{tag}  {fmt(g['first'])} ... {fmt(g['last'])}  ({g['n']} keyframes)", 0.45))
        for b in r["bodies"]:
            if b["kill"]:
                f = grab(s, b["seen"] + 0.1)
                bodies.append(label(cv2.resize(f[40:1000, 1480:1900], (280, 640)), f"{tag} {fmt(b['t0'])}", 0.4))
    for c in plan["clips"]:
        if c.get("skip"):
            continue
        for e in c["events"]:
            if e["type"] == "fight" and e.get("kind") == "operator":
                t1 = e["t_end"]
                row = [cv2.resize(grab(s, t1 - dt), (384, 216)) for dt in (6, 4, 2, 0)]
                fights.append(label(np.hstack(row), f"fight {fmt(e['t'])}-{fmt(t1)}  [{e['label']}]  frames at -6/-4/-2/0 s", 0.5))
    view = []
    for name, tiles, cols, what in (("end.jpg", ends, 4, "end screens: read mode / map / zone / raid time, Loot Value, Operators Elim'd"),
                                    ("counter.jpg", counters, 1, "Operators Eliminated at every change (one row per value)"),
                                    ("bodies.jpg", bodies, 6, "bodies linked to a kill: dog tag in the 'Dog Tags' slot?"),
                                    ("fights.jpg", fights, 1, "operator fights: name the place (chapter label)")):
        p = grid(tiles, cols, chk / name)
        if p:
            view.append((p, what))
    print("\n=== VIEW NOW: all of these in ONE message (parallel Read calls) ===")
    for p, what in view:
        print(f"{p}   [{what}]")
    print(f"\nwork: {work}\nraids (draft): {raids_path}\nplan: {plan_path}")


if __name__ == "__main__":
    main()
