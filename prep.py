"""Prepare a scripted-game recording (Valorant, Counter-Strike 2, Wardogs) in one go.

Runs, in order, everything a highlight run does before the agent has to look at anything:
claim in the ledger, probe, free space on the highlights drive, the kill feed detector, the planner's first
pass, and every check image (map / agent select and end-screen sheets, tap strips, defuse
rows). It ends with the list of images to view, so the agent can view them all in one
message instead of one script and one image per turn.

Usage:
  python prep.py "<recording>"             normal run (claims the recording)
  python prep.py "<recording>" --resume    again after a timeout: no claim, and the
                                           detector is skipped if kills.json exists
  python prep.py "<recording>" --zoom T    one frame at T s, 1280 px wide (readable
                                           scoreboards and player cards): <work>/zoom_T.jpg
  --no-claim                               for testing on a recording that is already done

Work folder: C:\\Work\\highlight-work\\<recording name>.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
from paths import HIGHLIGHTS_ROOT, WORK_ROOT  # noqa: E402
from paths import BIN  # noqa: E402  (ffmpeg folder, found per PC)
GAMES = {  # recordings folder name -> detector, planner, kill feed sheets to spot-check
    "Valorant": ("valorant_killfeed.py", "valorant_plan.py", ["killfeed"]),
    "Counter-Strike 2": ("cs2_killfeed.py", "cs2_plan.py", ["killfeed", "deaths"]),
    "Wardogs": ("wardogs_killfeed.py", "wardogs_plan.py", []),
}
MIN_FREE_GB = 5


def run(args, title):
    """Run a pipeline script, echo its output, stop prep on failure."""
    print(f"\n=== {title} ===", flush=True)
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, *args], cwd=HERE, env=env, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    out = (r.stdout + r.stderr).rstrip()
    if out:
        print(out, flush=True)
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
    fps = float(n) / float(dn or 1)
    audio = sum(1 for s in j["streams"] if s["codec_type"] == "audio")
    return float(j["format"]["duration"]), v["width"], v["height"], fps, v.get("codec_name"), audio


def zoom(src, work, t):
    work.mkdir(parents=True, exist_ok=True)
    dst = work / f"zoom_{t:g}.jpg"
    subprocess.run([str(BIN / "ffmpeg.exe"), "-v", "error", "-y", "-ss", f"{t}", "-i", src,
                    "-frames:v", "1", "-an", "-vf", "scale=1280:-2", "-q:v", "3", str(dst)], check=True)
    print(dst)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--no-claim", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--zoom", type=float, action="append", metavar="T")
    a = ap.parse_args()

    src = Path(a.src)
    work = WORK_ROOT / src.stem
    if a.zoom:
        for t in a.zoom:
            zoom(str(src), work, t)
        return
    if src.parent.name.lower() == "arena breakout infinite":   # its own prep (raids, not kills)
        sys.exit(subprocess.run([sys.executable, str(HERE / "abi_prep.py"), *sys.argv[1:]]).returncode)
    # recorders name game folders differently (NVIDIA: "VALORANT", "Counter-strike 2"): match case-insensitively
    game = next((g for g in GAMES if g.lower() == src.parent.name.lower()), src.parent.name)
    if game not in GAMES:
        sys.exit(f"ERROR: prep.py only handles {', '.join(GAMES)} (folder is '{game}'). Follow PROCEDURE.md.")
    detector, planner, feeds = GAMES[game]
    if not src.exists():
        sys.exit(f"ERROR: not found: {src}")

    if not (a.resume or a.no_claim):
        run(["ledger.py", "claim", str(src)], "Claim")
    work.mkdir(parents=True, exist_ok=True)

    print("\n=== Probe ===")
    dur, w, h, fps, codec, audio = probe(str(src))
    drive = HIGHLIGHTS_ROOT.anchor or str(HIGHLIGHTS_ROOT)
    free = shutil.disk_usage(drive).free / 1e9
    print(f"{dur:.0f} s ({dur / 60:.1f} min), {w}x{h} {fps:g} fps {codec}, {audio} audio track(s); "
          f"free on {drive} {free:.1f} GB")
    if free < MIN_FREE_GB:
        print(f"STOP: less than {MIN_FREE_GB} GB free on {drive}. Don't render; report it.")

    kills = work / "kills.json"
    if a.resume and kills.exists():
        print(f"\n=== Detector ===\nkills.json exists, detector skipped (--resume)")
    else:
        run([detector, str(src), str(kills), "--debug-dir", str(work / "killfeed")], "Detector")

    plan_path = work / "plan.json"
    run([planner, str(src), str(kills), str(plan_path)], "Plan, first pass")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))

    view = []          # (path, what to check)
    print("\n=== Screens ===")
    for cw in plan.get("check_windows", []):
        d = work / "screens" / f"m{cw['match']}_{cw['kind']}"
        out = run(["sheets.py", str(src), str(d), "--start", str(cw["start"]), "--end", str(cw["end"]),
                   "--every", str(cw["every"])], f"match {cw['match']} {cw['kind']}")
        for s in sorted(d.glob("sheet_*.jpg")):
            view.append((s, f"match {cw['match']}: {cw['what']}"))
    if not plan.get("check_windows") and game != "Wardogs":
        print("no map / agent / end-screen windows (see the planner's notes above)")

    if game == "Wardogs":
        # every kill sheet is needed: distance, headshot and duplicates are read from them
        for s in sorted((work / "killfeed").glob("kills_*.jpg")):
            view.append((s, "kill sheet: distance / headshot / duplicates per kill"))
        sb = work / "scoreboards.jpg"
        run(["wardogs_scoreboards.py", str(src), str(kills), str(sb)], "Scoreboards")
        if sb.exists():
            view.append((sb, "the user's scoreboard row at every Tab opening, with the detector's count"))
    elif any(sum(e["type"] == "kill" for e in c["events"]) == 1 for c in plan["clips"]):
        run(["tap_check.py", str(src), str(plan_path), str(work / "taps")], "Taps")
        for s in sorted((work / "taps").glob("tap_*.jpg")):
            view.append((s, f"tap check, kill at {s.stem[4:]} s"))

    if plan.get("defuse_candidates"):
        run(["defuse_check.py", str(src), str(plan_path), str(work / "defuse")], "Defuses")
        for s in sorted((work / "defuse").glob("defuse_*.jpg")):
            view.append((s, "defuse rows"))

    later = []
    for f in feeds:
        sheets = sorted((work / "killfeed").glob(f"{f}_*.jpg"))
        if sheets:
            view.append((sheets[0], f"{f} spot check"))
            later += [(s, f) for s in sheets[1:]]

    print("\n=== VIEW NOW: all of these in ONE message (parallel Read calls) ===")
    for p, what in view:
        print(f"{p}   [{what}]")
    if later:
        print("\n=== View ONLY if a match's K (killfeed) or D (deaths) differs from the scoreboard,"
              " or a match has no readable scoreboard ===")
        for p, f in later:
            print(f"{p}   [{f}]")
    print(f"\nwork: {work}\nplan: {plan_path}")


if __name__ == "__main__":
    main()
