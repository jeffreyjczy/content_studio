"""When did the gunfight before a kill start? Reads the user's own shots off the ammo counter.

The kill feed only says when a kill happened. A long spray or a fight with a weapon switch
can start 5-10 s earlier, and a fixed lead before the kill cuts that off. Every shot changes
the magazine count, so the first shot of the fight is the first change of the counter in an
unbroken run of changes leading up to the kill.

How it works, per kill: the ammo digits are read at 10 fps from LOOK s before the kill to
just after it. A frame counts as a shot when the bright digit pixels ("ink") change by
CHANGE or more, with the counter on screen in both frames (so drawing a weapon, when the
counter appears from nothing, is not a shot; nor is the settling SETTLE s after that). The
run anchors on a change within ANCHOR s before the kill (or just after it: the detector sees
a kill up to one keyframe late) and goes back while the gaps stay at most FIRE_GAP s. A
reload or weapon switch in the middle of a fight changes the counter too, which keeps the
run going, as it should. No change near the kill (a knife, grenade or molotov kill, or a
hidden HUD) gives None: the planner then keeps its fixed lead.

Usage (a check; valorant_plan.py / cs2_plan.py call fire_starts() themselves):
  python fire_check.py <recording> <valorant|cs2> <kill time> [<kill time> ...]
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from paths import BIN  # noqa: E402  (ffmpeg folder, found per PC)

# The magazine number only (not the reserve), as fractions of the frame, and how its ink looks.
# CS2: light-blue digits ("30 / 90"), left part of the counter right of the centre emblem.
# Valorant: white digits, right-aligned, left of the "|||  60" reserve.
PROFILES = {
    # CS2 digits are light blue (CT) or gold (T, mean brightness ~185, right at any gray
    # threshold, so the whole number flickered with the background): the brightest channel
    # is ~245+ for both, and for the white flash when the count changes.
    "cs2": {"crop": (0.612, 0.925, 0.668, 0.975), "ink": "max", "thr": 220},
    "valorant": {"crop": (0.650, 0.925, 0.700, 0.975), "ink": "white", "thr": 215},
}
FPS = 10
W_OUT = 96            # the crop is scaled to this width, so thresholds don't depend on resolution
LOOK = 14.0           # seconds before the kill that are read
ANCHOR = 2.5          # a shot this close before the detected kill time starts the run
AFTER = 0.4           # ... or this long after it
FIRE_GAP = 2.0        # a pause longer than this between shots ends the run
CHANGE = 0.15         # share of the digit ink that has to change for a shot
MIN_INK = 0.02        # share of the crop that has to be ink for the counter to be on screen
SETTLE = 0.3          # changes this soon after the counter appears are the draw animation


def _frames(src, t0, t1, prof):
    x0, y0, x1, y1 = prof["crop"]
    h_out = max(8, round(W_OUT * (y1 - y0) / (x1 - x0) * 9 / 16) // 2 * 2)
    vf = (f"fps={FPS},{{dl}}crop=iw*{x1 - x0:.4f}:ih*{y1 - y0:.4f}:iw*{x0:.4f}:ih*{y0:.4f},"
          f"scale={W_OUT}:{h_out},format=rgb24")
    raw = b""
    # GPU decoding (AMD and NVIDIA both do D3D11), only the 10 fps frames are copied back:
    # about twice as fast as the CPU on 1440p60 AV1, same pixels. The CPU is the fallback.
    for hw, dl in ((["-hwaccel", "d3d11va", "-hwaccel_output_format", "d3d11"], "hwdownload,format=nv12,"),
                   ([], "")):
        cmd = [str(BIN / "ffmpeg.exe"), "-v", "error", *hw, "-ss", f"{t0:.3f}", "-i", src,
               "-t", f"{t1 - t0:.3f}", "-an", "-vf", vf.replace("{dl}", dl), "-f", "rawvideo", "-"]
        r = subprocess.run(cmd, capture_output=True)
        raw = r.stdout
        if r.returncode == 0 and raw:
            break
    f = np.frombuffer(raw, np.uint8)
    n = len(f) // (W_OUT * h_out * 3)
    return f[: n * W_OUT * h_out * 3].reshape(n, h_out, W_OUT, 3)


def shots(src, t_kill, profile, look=LOOK):
    """Times (in the recording) of the counter changes that count as shots near a kill."""
    prof = PROFILES[profile]
    t0 = max(0.0, t_kill - look)
    f = _frames(src, t0, t_kill + AFTER + 0.2, prof)
    if not len(f):
        return []
    if prof["ink"] == "white":
        ink = f.min(axis=3) > prof["thr"]
    else:
        ink = f.max(axis=3) > prof["thr"]
    area = ink[0].size
    on = ink.reshape(len(ink), -1).sum(axis=1) >= MIN_INK * area
    out, appeared = [], -99.0
    for i in range(1, len(ink)):
        t = t0 + i / FPS
        if on[i] and not on[i - 1]:
            appeared = t
        if not (on[i] and on[i - 1]) or t - appeared <= SETTLE:
            continue
        diff = (ink[i] ^ ink[i - 1]).sum() / max(ink[i].sum(), ink[i - 1].sum())
        if diff >= CHANGE:
            out.append(round(t, 2))
    return out


def fire_start(src, t_kill, profile, look=LOOK):
    """First shot of the unbroken run of shots up to the kill, or None (no shots near it)."""
    s = [t for t in shots(src, t_kill, profile, look) if t <= t_kill + AFTER]
    near = [t for t in s if t >= t_kill - ANCHOR]
    if not near:
        return None
    first = near[0]
    for t in reversed([t for t in s if t < first]):
        if first - t > FIRE_GAP:
            break
        first = t
    return first


def fire_starts(src, kill_times, profile, cache=None):
    """{kill time: first shot or None}; results are kept in the cache file (a JSON next to
    kills.json), since the planner runs several times per recording."""
    memo = {}
    if cache and Path(cache).exists():
        try:
            memo = json.loads(Path(cache).read_text(encoding="utf-8"))
        except ValueError:
            memo = {}
    key = lambda t: f"{profile}:{t:.2f}"   # noqa: E731
    todo = [t for t in kill_times if key(t) not in memo]
    for t in todo:
        memo[key(t)] = fire_start(src, t, profile)
    if cache and todo:
        Path(cache).write_text(json.dumps(memo, indent=0), encoding="utf-8")
    return {t: memo[key(t)] for t in kill_times}


if __name__ == "__main__":
    if len(sys.argv) < 4 or sys.argv[2] not in PROFILES:
        sys.exit(__doc__)
    for k in map(float, sys.argv[3:]):
        s = shots(sys.argv[1], k, sys.argv[2])
        print(f"kill {k}: fire starts {fire_start(sys.argv[1], k, sys.argv[2])}; shots {s}")
