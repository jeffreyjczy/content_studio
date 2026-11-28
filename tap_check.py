"""Ammo-counter strips around each kill, to spot taps: kills with only 1-3 bullets
(a one-tap, or a short burst of 2-3).

The kill feed doesn't say how many bullets were fired, but the ammo counter does: count
how far the magazine drops in the fight before the kill (e.g. 25 -> 24 is 1 bullet,
25 -> 23 is 2). A spray (4+ bullets) doesn't count. A reload resets the counter: count
the bullets on both sides of it.

Usage:
  python tap_check.py <recording> <plan.json> <out_dir> [--all] [--before 3.0] [--after 1.0]

Reads the kill times from plan.json (valorant_plan.py / cs2_plan.py output). By default
only clips with a single kill are checked, where a tap changes the score most; --all
checks every kill. Writes one image per kill, out_dir/tap_<kill time>.jpg: 8 x 5 crops of
the ammo counter (bottom centre-right), 10 per second, from --before s before the detected
kill time to --after s after it, read left to right, top to bottom, each labelled with its
time in the recording. The detector sees a kill up to one keyframe (0.5-1 s) late, so the
shot itself is usually 0.5-1.5 s before the detected time (sometimes right at it).

Pass the taps you confirm to the planner's final pass: --tap <kill time>=<bullets> (repeat it),
e.g. --tap 1753.44=1 --tap 1980.37=3.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

BIN = Path(r"C:\Users\jeffr\AppData\Local\Microsoft\WinGet\Packages"
           r"\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.1-full_build\bin")
FONT = "C\\:/Windows/Fonts/arialbd.ttf"
# Ammo counter as fractions of the frame, wide enough for both games:
# Valorant "22 | 46" right of the X ability, CS2 "24 / 21" right of the centre emblem.
CROP = (0.60, 0.905, 0.745, 0.99)   # x0, y0, x1, y1
EVENT_OFFSET = 0.3                   # the planner writes kill events 0.3 s before the kill


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("plan")
    ap.add_argument("out_dir")
    ap.add_argument("--all", action="store_true", help="check every kill, not only single-kill clips")
    ap.add_argument("--before", type=float, default=3.0)
    ap.add_argument("--after", type=float, default=1.0)
    a = ap.parse_args()

    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    kills = []
    for c in plan["clips"]:
        ks = [round(e["t"] + EVENT_OFFSET, 2) for e in c.get("events", []) if e["type"] == "kill"]
        if a.all or len(ks) == 1:
            kills += [(k, c["title"]) for k in ks]
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    x0, y0, x1, y1 = CROP
    n = 0
    for k, title in sorted(kills):
        start = max(0.0, k - a.before)
        label = (f"drawtext=fontfile='{FONT}':text='%{{pts\\:hms\\:{start}}}':"
                 "x=3:y=3:fontsize=14:fontcolor=yellow:box=1:boxcolor=black@0.7:boxborderw=2")
        vf = (f"fps=10,crop=iw*{x1 - x0:.3f}:ih*{y1 - y0:.3f}:iw*{x0:.3f}:ih*{y0:.3f},"
              f"scale=200:-2,{label},tile=8x5:padding=2")
        dst = out / f"tap_{k:.2f}.jpg"
        r = subprocess.run([str(BIN / "ffmpeg.exe"), "-v", "error", "-y", "-ss", f"{start:.2f}",
                            "-t", f"{k + a.after - start:.2f}", "-i", a.src, "-an", "-vf", vf,
                            "-frames:v", "1", "-q:v", "3", str(dst)])
        if r.returncode:
            sys.exit(r.returncode)
        n += 1
        print(f"{dst.name}  kill at {k:.2f}s  ({title})")
    print(f"{n} kill(s) checked. A tap: the magazine drops by only 1-3 in the fight before the kill."
          " Pass each confirmed one with --tap <kill time>=<bullets>.")


if __name__ == "__main__":
    sys.exit(main())
