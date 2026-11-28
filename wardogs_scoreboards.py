"""One image with the user's scoreboard row from every time Tab was open (Wardogs).

The scoreboard ("GLOBAL") outlines the user's row in gold and fills its rank cell gold.
This finds that row in one frame per opening listed in kills.json ("scoreboards") and stacks
the rows, each labelled with the time and the detector's kill count up to then, under the
column header (PLAYERS / CASH EARNED / KILLS / ASSISTS / DEATHS / REVIVES). If the user's
row was scrolled out of view, the line says so.

A drop in KILLS from one row to the next means a new match started in between (the counts
are per match); a rejoin of the same server keeps them.

Usage:
  python wardogs_scoreboards.py <recording> <kills.json> <out.jpg>
"""
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

BIN = Path(r"C:\Users\jeffr\AppData\Local\Microsoft\WinGet\Packages"
           r"\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.1-full_build\bin")
X0, X1 = 370, 1570          # table columns (1920x1080)
RANK = (372, 400)           # x of the rank cell, gold-filled on the user's row
TOP, BOTTOM = 290, 970      # rows area
HEAD = (255, 290)           # column header


def frame(src, t):
    raw = subprocess.run([str(BIN / "ffmpeg.exe"), "-v", "error", "-ss", f"{t:.2f}", "-i", src,
                          "-frames:v", "1", "-vf", "scale=1920:1080", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                         capture_output=True).stdout
    if len(raw) < 1920 * 1080 * 3:
        return None
    return np.frombuffer(raw, np.uint8).reshape(1080, 1920, 3)


def gold_row(f):
    hsv = cv2.cvtColor(f[TOP:BOTTOM, RANK[0]:RANK[1]], cv2.COLOR_BGR2HSV)
    gold = (hsv[..., 0] >= 15) & (hsv[..., 0] <= 35) & (hsv[..., 1] >= 120) & (hsv[..., 2] >= 140)
    prof = gold.mean(axis=1)
    ys = np.where(prof > 0.5)[0]
    if len(ys) < 8:
        return None
    return TOP + int(np.median(ys))


def main():
    src, kills, out = sys.argv[1:4]
    sbs = json.loads(Path(kills).read_text(encoding="utf-8")).get("scoreboards", [])
    rows, head = [], None
    for s in sbs:
        f = frame(src, s["t"])
        if f is None:
            continue
        y = gold_row(f)
        label = f"{s['t']:.0f}s  detector: {s['kills']} K"
        if head is None:
            head = f[HEAD[0]:HEAD[1], X0:X1].copy()
        if y is None:
            row = np.zeros((26, X1 - X0, 3), np.uint8)
            label += "  (user row not on screen)"
        else:
            row = f[y - 13:y + 13, X0:X1].copy()
        tag = np.zeros((26, 330, 3), np.uint8)
        cv2.putText(tag, label, (4, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
        rows.append(np.hstack([tag, row]))
    if not rows:
        print("no scoreboard openings")
        return
    head = np.hstack([np.zeros((head.shape[0], 330, 3), np.uint8), head])
    img = np.vstack([head] + rows)
    cv2.imwrite(out, img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(f"{out}: {len(rows)} scoreboard openings")


if __name__ == "__main__":
    main()
