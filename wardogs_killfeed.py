"""Find the user's kills and downs in a Wardogs recording (official servers).

One pass over the recording's keyframes reads four places on the 1920x1080 frame:

Kill banner (about 200 px under the crosshair). Every kill the user makes shows
"KILL CONFIRMED +$N" there, under a box with the cash bonus and one skull per kill in the
banner. A kill while the banner is still up adds a second KILL CONFIRMED line (a double
kill shows two, then three...). Other lines share the banner ("PLAYER REVIVE", "250XP",
"KILL ASSIST") and only KILL CONFIRMED lines count. Within one banner the lines only add
up, so a banner gaining a line is a new kill. The white text drops out for a keyframe or
three on bright backgrounds (sand, sky): a banner seen again within SESSION_GAP, or within
BANNER_LIFE of its newest line, is the same banner.
Assists ("KILL ASSIST", "SPOTTED KILL ASSIST") are not counted: they come in pairs and don't
match the scoreboard's ASSISTS column.

Downs: the downed screen (GIVE UP / CALL FOR HELP, bleed-out ring) has "VIEW DAMAGE LOG"
on the right. A down can be revived, so downs outnumber the scoreboard's DEATHS, but a clip
never shows one: the user doesn't want to see their own death. Repeats within DOWN_REPEAT
are one down.

Scoreboard (Tab): the "GLOBAL" header top left. The user's row is outlined in gold, with
KILLS / ASSISTS / DEATHS / REVIVES for the whole match so far. The detector lists every
time it was open with its own kill count up to then; compare the CHANGE between two
scoreboards (the match usually started before the recording).

Shots: per kill, the gunshot onsets in the game audio (track 0) in the burst that ends at
the kill (onsets within BURST_GAP of each other; the user's own shots are the loudest).
1 = one-tap, 2-3 = burst. The HUD magazine is a graphic without a round count; on the
kills checked, its drop agreed with the sound. None = no shot heard (explosive, vehicle).

Distance and headshot are read by the agent from the kill sheets (--debug-dir): the user's
own kill feed entry (left side: orange shield, white name, then the weapon) shows
"[86 m]" and a skull icon before the distance on a headshot.

Only keyframes are decoded (NVIDIA: one every 0.5 s): 2 hours of 1080p take about 2 minutes.

Usage:
  python wardogs_killfeed.py <recording> <out.json> [--start s] [--end s] [--debug-dir dir]

Output JSON:
  "kills":    [{"t": 333.02, "banner": 333.57, "shots": 6}]   t = the last shot before the
              banner (the kill moment), banner = first keyframe showing it
  "downs":    [{"t": 4158.06}]
  "clusters": [{"start", "end", "kills", "kill_times", "died_at"}]   one fight each: kills
              <= CLUSTER_GAP apart with no down between; died_at = a down <= DOWN_NEAR after
  "scoreboards": [{"t": 4077.1, "kills": 11, "downs": 7}]   detector counts up to t
  "keyframe_interval": 0.5, "banner_raw": per keyframe the KILL CONFIRMED line scores

--debug-dir writes kills_NN.jpg: per kill the banner and the top of the kill feed about
1 s after it (16 kills per image), labelled with the kill number, time and shots.

Validated on "Wardogs 2026.09.05 - 14.38.05.02" (2 h 06 min, one match) against the
scoreboard opened at 8 moments: 36 kills found, 37 on the final scoreboard. The running count
was exact at 5 readings and one off at 3: one banner that vanished for 2.5 s on a bright
background was counted twice (39:44), and one kill in 1:52-2:01 was missed. Checked frame by
frame, the busiest fight (1:59:40-2:00:00, 4 kills in 16 s) was counted right. The
thresholds are fragile (tuned on this one recording): re-check on new footage.
"""
import argparse
import json
import re
import subprocess
import sys
import threading
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
BIN = Path(r"C:\Users\jeffr\AppData\Local\Microsoft\WinGet\Packages"
           r"\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.1-full_build\bin")
TPL_DIR = HERE / "templates" / "wardogs"

# Regions in 1920x1080 coordinates (frames are scaled to 1920x1080 first).
W = 520
BX, BY, BH = 700, 660, 180            # kill banner band (520 wide)
FX, FY, FW, FH = 20, 470, 440, 130     # top of the kill feed (left side)
DX, DY, DW, DH = 1640, 650, 300, 120   # VIEW DAMAGE LOG (downed screen)
SX, SY, SW, SH = 400, 150, 300, 80     # scoreboard "GLOBAL" header
FRAME_H = BH + FH + DH + SH

KC_MIN, KC_LOW, KC_X = 0.6, 0.45, (150, 220)        # KILL CONFIRMED line: score, x range in the band
DL_MIN, SB_MIN = 0.6, 0.6
SESSION_GAP = 1.5      # banner gone longer than this ...
BANNER_LIFE = 3.0      # ... and no new line for this long: the next banner is a new one
DOWN_REPEAT = 20.0     # the downed screen again within this is the same down
SB_GAP = 5.0
CLUSTER_GAP = 30.0     # kills further apart than this are separate fights
DOWN_NEAR = 10.0       # a down this soon after a fight ends that fight's clip
BURST_GAP = 1.0        # shots further apart than this start a new burst
SHOT_LOOKBACK = 4.0


def load_tpl(name):
    t = cv2.imread(str(TPL_DIR / name), cv2.IMREAD_GRAYSCALE)
    if t is None:
        sys.exit(f"missing template {TPL_DIR / name}")
    return t


def lines(gray, tpl, mn, xr):
    """y of each separate line where tpl matches (x inside xr), top to bottom."""
    r = cv2.matchTemplate(gray, tpl, cv2.TM_CCOEFF_NORMED)
    r = r[:, xr[0]:min(xr[1], r.shape[1])]
    ys = []
    col = r.max(axis=1)
    order = np.argsort(-col)
    for y in order:
        if col[y] < mn:
            break
        if all(abs(int(y) - v) > 10 for v in ys):
            ys.append(int(y))
    return sorted(ys)


def best(gray, tpl):
    return float(cv2.matchTemplate(gray, tpl, cv2.TM_CCOEFF_NORMED).max())


def frames(src, start, end):
    """Yield (time, frame stack) for every keyframe."""
    times = []
    cmd = [str(BIN / "ffmpeg.exe"), "-hide_banner", "-skip_frame", "nokey"]
    if start:
        cmd += ["-ss", str(start)]
    if end:
        cmd += ["-to", str(end)]
    fc = (f"[0:v]scale=1920:1080,split=4[a][b][c][d];"
          f"[a]crop={W}:{BH}:{BX}:{BY}[k];"
          f"[b]crop={FW}:{FH}:{FX}:{FY},pad={W}:{FH}[f];"
          f"[c]crop={DW}:{DH}:{DX}:{DY},pad={W}:{DH}[l];"
          f"[d]crop={SW}:{SH}:{SX}:{SY},pad={W}:{SH}[s];"
          f"[k][f][l][s]vstack=4,showinfo[out]")
    cmd += ["-copyts", "-i", src, "-an", "-filter_complex", fc, "-map", "[out]",
            "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def read_err():
        for line in p.stderr:
            mt = re.search(rb"pts_time:([0-9.]+)", line)
            if mt:
                times.append(float(mt.group(1)))
    th = threading.Thread(target=read_err, daemon=True)
    th.start()
    size = W * FRAME_H * 3
    i = 0
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        while len(times) <= i and th.is_alive():
            th.join(0.01)
        t = times[i] if i < len(times) else (times[-1] + 0.5 if times else float(i))
        i += 1
        yield t, np.frombuffer(buf, np.uint8).reshape(FRAME_H, W, 3)
    p.wait()


def audio_env(src, t0, dur, sr=16000):
    """Loudness of game audio (track 0) in dB, every 10 ms, from t0."""
    raw = subprocess.run([str(BIN / "ffmpeg.exe"), "-v", "error", "-ss", f"{max(0.0, t0):.3f}",
                          "-t", f"{dur:.3f}", "-i", src, "-map", "0:a:0", "-ac", "1", "-ar", str(sr),
                          "-f", "s16le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    hop = sr // 100
    n = len(x) // hop
    if not n:
        return np.zeros(0)
    e = np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1))
    return 20 * np.log10(e + 1e-6)


def onsets(src, a, b):
    """Times of gunshot-like onsets between a and b: a jump of 9 dB within 30 ms that comes
    within 14 dB of the loudest moment of the window."""
    e = audio_env(src, a, b - a)
    if not len(e):
        return []
    mx, out = e.max(), []
    for i in range(3, len(e)):
        if e[i] - e[i - 3] >= 9 and e[i] >= mx - 14 and (not out or i - out[-1] >= 6):
            out.append(i)
    return [round(a + i / 100, 2) for i in out]


def count_kills(pts, gap=None, life=None):
    """Kill times from the per-keyframe KILL CONFIRMED line counts (see the module doc)."""
    gap, life = gap or SESSION_GAP, life or BANNER_LIFE
    out, cur, last_seen, last_inc = [], 0, -1e9, -1e9
    for t, n in pts:
        if t - last_seen > gap and t - last_inc > life:
            # a banner that comes back within a few seconds already showing 2+ lines is the
            # old one gaining a line after a long dropout (a fresh banner starts with one)
            cur = n - 1 if n >= 2 and t - last_seen <= 6.0 else 0
        if n > cur:
            out += [t] * (n - cur)
            cur, last_inc = n, t
        last_seen = t
    return out


def groups(points, gap):
    out = []
    for t, v in points:
        if out and t - out[-1][-1][0] <= gap:
            out[-1].append((t, v))
        else:
            out.append([(t, v)])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float)
    ap.add_argument("--debug-dir")
    a = ap.parse_args()

    kc = load_tpl("kill_confirmed.png")
    dl, sb = load_tpl("damage_log.png"), load_tpl("scoreboard.png")
    kc_pts, dl_pts, sb_pts, raw = [], [], [], []
    feeds = {}            # keyframe time -> feed crop, kept near banners for the sheets
    recent = []           # last few (t, feed) for when the banner appears
    prev_t, steps = None, []
    for t, f in frames(a.src, a.start, a.end):
        if prev_t is not None:
            steps.append(t - prev_t)
        prev_t = t
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        band = g[:BH]
        kcl = lines(band, kc, KC_LOW, KC_X)
        n_kc = len(kcl)
        if n_kc:
            r = cv2.matchTemplate(band, kc, cv2.TM_CCOEFF_NORMED)[:, KC_X[0]:KC_X[1]].max(axis=1)
            raw.append((round(t, 2), [round(float(r[y]), 2) for y in kcl]))
            n_kc = sum(r[y] >= KC_MIN for y in kcl)
        if n_kc:
            kc_pts.append((t, n_kc))
        y = BH + FH
        if best(g[y:y + DH, :DW], dl) >= DL_MIN:
            dl_pts.append((t, 1))
        y += DH
        if best(g[y:y + SH, :SW], sb) >= SB_MIN:
            sb_pts.append((t, 1))
        feed = f[BH:BH + FH, :FW].copy()
        recent = (recent + [(t, feed, f[:BH].copy())])[-4:]
        if n_kc:
            for rt, rf, rb in recent:
                feeds[rt] = (rf, rb)
        elif kc_pts and t - kc_pts[-1][0] <= 1.6:
            feeds[t] = (feed, f[:BH].copy())
    kf = float(np.median(steps)) if steps else 0.5

    # Within one banner the KILL CONFIRMED lines only add up (a double kill shows two), so
    # a banner gaining a line is a new kill. The text often drops out for a keyframe or
    # three on bright backgrounds: a banner seen again within SESSION_GAP, or within
    # BANNER_LIFE of its newest line, is the same banner. Tuned on 2026.09.05 14.38 against
    # six scoreboard readings.
    kills = [{"banner": round(t, 2)} for t in count_kills(kc_pts)]
    downs = [{"t": round(g_[0][0], 2)} for g_ in groups(dl_pts, DOWN_REPEAT)]

    # shots per kill from the game audio
    prev_b = None
    for k in kills:
        tb = k["banner"]
        lo = tb - SHOT_LOOKBACK if prev_b is None else max(tb - SHOT_LOOKBACK, prev_b + 0.05)
        ons = [x for x in onsets(a.src, lo, tb + 0.05) if x <= tb + 0.05]
        burst = []
        for x in reversed(ons):
            if burst and burst[0] - x > BURST_GAP:
                break
            burst.insert(0, x)
        if burst and tb - burst[-1] <= kf + 0.6:
            k["t"], k["shots"] = round(burst[-1] + 0.05, 2), len(burst)
        else:
            k["t"], k["shots"] = round(tb - kf / 2, 2), None   # no shot heard (explosive, vehicle, quiet)
        prev_b = tb
    kills = [{"t": k["t"], "banner": k["banner"], "shots": k["shots"]} for k in kills]

    clusters = []
    for k in kills:
        c = clusters[-1] if clusters else None
        down_between = c and any(c["end"] < d["t"] <= k["t"] for d in downs)
        if c and k["t"] - c["end"] <= CLUSTER_GAP and not down_between:
            c["kill_times"].append(k["t"])
            c["kills"] += 1
            c["end"] = k["t"]
        else:
            clusters.append({"start": k["t"], "end": k["t"], "kills": 1, "kill_times": [k["t"]], "died_at": None})
    for c in clusters:
        nd = [d["t"] for d in downs if c["end"] - kf <= d["t"] <= c["end"] + DOWN_NEAR]
        c["died_at"] = nd[0] if nd else None

    scoreboards = []
    for g_ in groups(sb_pts, SB_GAP):
        t = g_[len(g_) // 2][0]
        scoreboards.append({"t": round(t, 2), "kills": sum(k["t"] <= t for k in kills),
                            "downs": sum(d["t"] <= t for d in downs)})

    out = {"kills": kills, "downs": downs, "clusters": clusters,
           "scoreboards": scoreboards, "keyframe_interval": round(kf, 3), "banner_raw": raw}
    Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")

    if a.debug_dir:
        dd = Path(a.debug_dir)
        dd.mkdir(parents=True, exist_ok=True)
        rows = []
        ft = np.array(sorted(feeds))
        for n, k in enumerate(kills, 1):
            if not len(ft):
                break
            want = k["banner"] + 1.0
            t = float(ft[np.argmin(abs(ft - want))])
            feed, band = feeds[t]
            band = cv2.resize(band[30:150, 60:460], (320, 96))
            band = cv2.copyMakeBorder(band, 0, FH - 96, 0, 0, cv2.BORDER_CONSTANT, value=0)
            row = np.hstack([band, feed])
            label = f"K{n} {k['t']:.1f}s shots {k['shots'] if k['shots'] is not None else '?'}"
            cv2.putText(row, label, (4, FH - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 3)
            cv2.putText(row, label, (4, FH - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 1)
            rows.append(cv2.copyMakeBorder(row, 0, 4, 0, 4, cv2.BORDER_CONSTANT, value=(60, 60, 60)))
        for p in dd.glob("kills_*.jpg"):
            p.unlink()
        for si in range(0, len(rows), 16):
            chunk = rows[si:si + 16]
            while len(chunk) % 2:
                chunk.append(np.zeros_like(chunk[0]))
            img = np.vstack([np.hstack(chunk[i:i + 2]) for i in range(0, len(chunk), 2)])
            cv2.imwrite(str(dd / f"kills_{si // 16 + 1:02d}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 88])

    print(f"{len(kills)} kills, {len(downs)} downs, {len(clusters)} fights;"
          f" keyframe every {kf:.2f} s")
    taps = [k for k in kills if k["shots"] is not None and k["shots"] <= 3]
    print(f"shots heard: {sum(k['shots'] is not None for k in kills)}/{len(kills)} kills;"
          f" 1-3 shots: {len(taps)}")
    for s in scoreboards:
        print(f"scoreboard open at {s['t']:.0f}s: detector so far {s['kills']} K,"
              f" {s['downs']} downs")


if __name__ == "__main__":
    main()
