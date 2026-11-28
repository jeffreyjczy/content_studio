"""Contact strips of the last seconds before possible defuses (Valorant spike, CS2 bomb).

valorant_plan.py / cs2_plan.py list "defuse_candidates" in plan.json: won rounds the user
was alive for, where no kill of theirs ended the round. This shows, for each one, the
middle of the screen once a second up to the round-win banner, one row per round, so a
glance tells whether the user was defusing:
  - Valorant: looking down at the spike, the user's hand on it, a defuse progress bar;
  - CS2: looking down at the bomb, the "Defusing" progress bar (with or without a kit).
It must be the user's own view: no spectating label, and alive (the planner already
dropped rounds the user died in).

Usage:
  python defuse_check.py <recording> <plan.json> <out_dir>

Writes out_dir/defuse_NN.jpg (6 rounds per image), each row labelled with the round
("R12 = match 2 round 5") and each tile with its time. Pass each confirmed defuse to the
planner's final pass as --defuse <R>: after kills, the clip runs on through the defuse;
without kills in that round, it becomes a "Ninja Defuse" clip.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

BIN = Path(r"C:\Users\jeffr\AppData\Local\Microsoft\WinGet\Packages"
           r"\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.1-full_build\bin")
CROP = (0.22, 0.30, 0.78, 0.95)   # x0, y0, x1, y1: the hands, the spike/bomb and the progress bar
TILE_W, PER_IMAGE = 170, 6


def grab(src, t, w, h):
    """One frame at t, cropped and scaled, as a BGR array (black if it can't be read)."""
    x0, y0, x1, y1 = CROP
    r = subprocess.run([str(BIN / "ffmpeg.exe"), "-v", "error", "-ss", f"{t:.2f}", "-i", src,
                        "-frames:v", "1", "-vf",
                        f"crop=iw*{x1 - x0:.3f}:ih*{y1 - y0:.3f}:iw*{x0:.3f}:ih*{y0:.3f},scale={w}:{h}",
                        "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True)
    if len(r.stdout) != w * h * 3:
        return np.zeros((h, w, 3), np.uint8)
    return np.frombuffer(r.stdout, np.uint8).reshape(h, w, 3).copy()


def label(img, text, scale=0.45):
    cv2.putText(img, text, (4, 15), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(img, text, (4, 15), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 255, 255), 1, cv2.LINE_AA)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("plan")
    ap.add_argument("out_dir")
    a = ap.parse_args()

    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    cands = plan.get("defuse_candidates", [])
    if not cands:
        print("no defuse candidates in plan.json")
        return
    lead = float(plan.get("defuse_lead", 10.0))
    x0, y0, x1, y1 = CROP
    th = int(TILE_W * (y1 - y0) / (x1 - x0) * 9 / 16) // 2 * 2
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for c in cands:
        ts = [c["end"] - lead - 1 + i for i in range(int(lead) + 3)]   # up to 1 s after the banner
        tiles = []
        for t in ts:
            im = grab(a.src, t, TILE_W, th)
            label(im, f"{int(t // 60)}:{t % 60:04.1f}")
            tiles.append(cv2.copyMakeBorder(im, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=(40, 40, 40)))
        head = np.zeros((tiles[0].shape[0], 150, 3), np.uint8)
        label(head, f"R{c['round']}", 0.6)
        cv2.putText(head, f"match {c['match']} rnd {c['round_in_match']}", (4, 38),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (220, 220, 220), 1, cv2.LINE_AA)
        cv2.putText(head, c["kind"], (4, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (220, 220, 220), 1, cv2.LINE_AA)
        rows.append(np.hstack([head] + tiles))
    width = max(r.shape[1] for r in rows)
    rows = [cv2.copyMakeBorder(r, 0, 3, 0, width - r.shape[1], cv2.BORDER_CONSTANT) for r in rows]
    for i in range(0, len(rows), PER_IMAGE):
        dst = out / f"defuse_{i // PER_IMAGE + 1:02d}.jpg"
        cv2.imwrite(str(dst), np.vstack(rows[i:i + PER_IMAGE]), [cv2.IMWRITE_JPEG_QUALITY, 85])
        print(f"{dst.name}: " + ", ".join(f"R{c['round']}" for c in cands[i:i + PER_IMAGE]))
    print(f"{len(cands)} candidate(s). Pass each round where the user defuses as --defuse <R>.")


if __name__ == "__main__":
    sys.exit(main())
