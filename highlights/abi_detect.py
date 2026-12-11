"""Arena Breakout Infinite: find raids, end screens, inventory screens, the operator counter
and dog-tag bodies in a recording, in one pass over its keyframes.

Every keyframe (about one a second) is scaled to 1920x1080 grey and matched against small
templates (templates/abi/) at their fixed places on screen:
  talk        "Hold to Talk" bottom-left: the in-raid HUD
  tabs        "Equip | Mission | Map" top-left: the in-raid inventory (own or a body / container)
  operators   "Operators Eliminated:" in the inventory header; the digit right after it is
              cropped from every inventory keyframe and compared, to find when it changes
  dogtags     the "Dog Tags" slot label in the right-hand panel while a body is open:
              only operator bodies have it
  success | failed   the end screens (the second word of the big title)
  spectating  "Currently Spectating" bottom-right

Raids: in-raid keyframes (HUD or inventory) less than 90 s apart form one raid. It ends at the
OPERATION SUCCESS / FAILED screen right after it. A raid in which "Currently Spectating" shows
before its end screen (the recording started after the user died) is marked spectating.
  start       first in-raid keyframe
  end_screen  last keyframe where the end-screen title is readable (it goes black about 1 s later)
  death       died raids: the last in-raid keyframe before the failed screen
Counter: every change of the "Operators Eliminated" digit inside a raid becomes a bracket
[last keyframe with the old value, first keyframe with the new one]: an operator kill happened
in between (the digit itself is read by the agent from the strip image).

Usage:
  python abi_detect.py <recording> <out.json> [--start s] [--end s] [--debug-dir DIR] [--reuse]
  (the keyframe scan is saved as <out>_scan.pkl; --reuse rebuilds the raids from it in a second)

Output JSON:
  "raids": [{"start", "end", "result": "extracted|died|unknown", "end_screen", "death",
             "spectating", "inventory": [[t0, t1], ...], "brackets": [{"from", "to", "change"}],
             "bodies": [{"t0", "t1", "dogtag": true, "kill": bool, "reopened": n, "last"}],
             "counter": [{"first", "last", "n"}]}]   (kill = opened inside / right after a counter bracket)
  "keyframes": number decoded, "seconds": time taken
With --debug-dir: counter_<raid>.jpg (the counter digit at every change, labelled with times),
bodies_<raid>.jpg (the body panel for every dog-tag body) and end_<raid>.jpg are written by
abi_prep.py, not here; here only flags.jpg (a per-keyframe flag dump) is written.
"""
import argparse
import json
import pickle
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
from paths import BIN  # noqa: E402

TPL = HERE / "templates" / "abi"
W, H = 1920, 1080
# name: (x0, y0) where the template was cut, search margin in px, match threshold
SPOTS = {
    "talk": ((28, 1050), 14, 0.72),
    "tabs": ((85, 28), 14, 0.72),
    "operators": ((1496, 24), (260, 10), 0.75),   # the header can shift sideways with the loot value
    "success": ((1000, 335), (80, 40), 0.65),
    "failed": ((1060, 335), (80, 40), 0.65),
    "spectating": ((1562, 854), (40, 30), 0.72),
}
DOG_BOX = (1490, 60, 1890, 1070)    # the right-hand (body) panel, searched as a whole
DOG_THR = 0.75
DIGIT = (198, -4, 30, 34)           # counter digit: x offset from the "operators" match, y offset, w, h
RAID_GAP = 90.0
END_AFTER = 40.0                    # an end screen at most this long after the raid's last in-raid frame
INV_GAP = 2.5
VISIT_GAP = 90.0                    # dog-tag inventories less than this apart = the same body again
KILL_BODY_AFTER = 120.0             # a body opened at most this long after the counter went up = that kill


def load_templates():
    t = {k: cv2.imread(str(TPL / f"{k}.png"), cv2.IMREAD_GRAYSCALE) for k in SPOTS}
    t["dogtags"] = cv2.imread(str(TPL / "dogtags.png"), cv2.IMREAD_GRAYSCALE)
    missing = [k for k, v in t.items() if v is None]
    if missing:
        sys.exit(f"missing templates in {TPL}: {missing}")
    return t


def frames(src, start, end):
    """Yield (time, 1920x1080 grey frame) for every keyframe."""
    times = []
    cmd = [str(BIN / "ffmpeg.exe"), "-hide_banner", "-skip_frame", "nokey"]
    if start:
        cmd += ["-ss", str(start)]
    if end:
        cmd += ["-to", str(end)]
    cmd += ["-copyts", "-i", src, "-an", "-vf", f"scale={W}:{H},format=gray,showinfo",
            "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def read_err():
        for line in p.stderr:
            m = re.search(rb"pts_time:([0-9.]+)", line)
            if m:
                times.append(float(m.group(1)))
    th = threading.Thread(target=read_err, daemon=True)
    th.start()
    size, i = W * H, 0
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        while len(times) <= i and th.is_alive():
            th.join(0.01)
        t = times[i] if i < len(times) else (times[-1] + 1.0 if times else float(i))
        i += 1
        yield t, np.frombuffer(buf, np.uint8).reshape(H, W)
    p.wait()


def match(img, tpl, spot):
    (x0, y0), m, _ = spot
    mx, my = (m, m) if isinstance(m, int) else m
    th, tw = tpl.shape
    xa, ya = max(0, x0 - mx), max(0, y0 - my)
    xb, yb = min(W, x0 + tw + mx), min(H, y0 + th + my)
    roi = img[ya:yb, xa:xb]
    if roi.shape[0] < th or roi.shape[1] < tw:
        return 0.0, (x0, y0)
    r = cv2.matchTemplate(roi, tpl, cv2.TM_CCOEFF_NORMED)
    _, mv, _, ml = cv2.minMaxLoc(r)
    return float(mv), (xa + ml[0], ya + ml[1])


def scan(src, start, end):
    tpl = load_templates()
    rows, crops = [], {}
    t0 = time.time()
    for t, g in frames(src, start, end):
        f = {}
        for k in ("talk", "tabs", "spectating"):
            f[k] = match(g, tpl[k], SPOTS[k])[0] >= SPOTS[k][2]
        # (the word OPERATION is drawn differently on the two screens: match the second word only)
        f["success"] = match(g, tpl["success"], SPOTS["success"])[0] >= SPOTS["success"][2]
        f["failed"] = match(g, tpl["failed"], SPOTS["failed"])[0] >= SPOTS["failed"][2]
        f["dogtag"] = False
        f["digit"] = None
        if f["tabs"]:
            s, (x, y) = match(g, tpl["operators"], SPOTS["operators"])
            if s >= SPOTS["operators"][2]:
                dx, dy, dw, dh = DIGIT
                c = g[y + dy:y + dy + dh, x + dx:x + dx + dw]
                if c.shape == (dh, dw):
                    crops[round(t, 2)] = c.copy()
                    f["digit"] = round(t, 2)
            x0, y0, x1, y1 = DOG_BOX
            r = cv2.matchTemplate(g[y0:y1, x0:x1], tpl["dogtags"], cv2.TM_CCOEFF_NORMED)
            f["dogtag"] = float(r.max()) >= DOG_THR
        rows.append((t, f))
    return rows, crops, time.time() - t0


def runs(ts, gap):
    out = []
    for t in ts:
        if out and t - out[-1][1] <= gap:
            out[-1][1] = t
        else:
            out.append([t, t])
    return out


def same(a, b):
    """Two counter digit crops show the same digit (small normalised difference)."""
    a = a.astype(np.float32)
    b = b.astype(np.float32)
    # binarise on the bright text so the background behind the header doesn't matter
    ta, tb = a > max(140, a.max() * 0.6), b > max(140, b.max() * 0.6)
    if not ta.any() and not tb.any():
        return True
    best = 0.0
    for dx in (-2, -1, 0, 1, 2):          # tolerate a pixel or two of shift
        sb = np.roll(tb, dx, axis=1)
        inter, union = (ta & sb).sum(), (ta | sb).sum()
        best = max(best, inter / union if union else 1.0)
    return best >= 0.7


def build(rows, crops):
    inraid = [t for t, f in rows if f["talk"] or f["tabs"]]
    raids = []
    for a, b in runs(inraid, RAID_GAP):
        if b - a < 30:
            continue
        r = {"start": round(a, 2), "last_inraid": round(b, 2), "result": "unknown", "end_screen": None,
             "death": None, "spectating": False}
        succ = [t for t, f in rows if f["success"] and a <= t <= b + END_AFTER]
        fail = [t for t, f in rows if f["failed"] and a <= t <= b + END_AFTER]
        if succ and (not fail or succ[0] <= fail[0]):
            r["result"], r["end_screen"] = "extracted", round(runs(succ, 3)[0][1], 2)
        elif fail:
            r["result"], r["end_screen"] = "died", round(runs(fail, 3)[0][1], 2)
            before = [t for t in inraid if t < fail[0]]
            r["death"] = round(before[-1] + 0.5, 2) if before else None
        end = r["end_screen"] or b
        r["end"] = round(end + 0.5, 2)
        spec = [t for t, f in rows if f["spectating"] and a <= t <= end - 1]
        r["spectating"] = len(spec) >= 3
        inv = [t for t, f in rows if f["tabs"] and a <= t <= end]
        r["inventory"] = [[round(x, 2), round(y + 1.0, 2)] for x, y in runs(inv, INV_GAP)]
        dog = [t for t, f in rows if f["dogtag"] and a <= t <= end]
        visits = []
        for x, y in runs(dog, INV_GAP + 3):
            # the whole inventory stretch the dog tag was seen in
            iv = next(([p, q] for p, q in r["inventory"] if p - 1 <= x <= q + 1), [x, y + 1])
            if visits and iv[0] - visits[-1]["last"] <= VISIT_GAP:
                visits[-1]["last"] = iv[1]          # the same body opened again
                visits[-1]["reopened"] += 1
                if iv[0] > visits[-1]["runs"][-1][1]:
                    visits[-1]["runs"].append(iv)
            else:
                visits.append({"t0": iv[0], "t1": iv[1], "last": iv[1], "dogtag": True, "reopened": 0,
                               "seen": round(x, 2), "runs": [iv]})
        r["bodies"] = visits
        # counter: group consecutive equal digit crops; a change = a bracket
        seq = [(t, crops[f["digit"]]) for t, f in rows if f["digit"] is not None and a <= t <= end]
        groups = []
        for t, c in seq:
            if groups and same(groups[-1]["crop"], c):
                groups[-1]["last"] = t
                groups[-1]["n"] += 1
            else:
                groups.append({"first": t, "last": t, "crop": c, "n": 1})
        # a value seen only once between two equal ones is noise (a half-faded header)
        clean = []
        for g in groups:
            if clean and same(clean[-1]["crop"], g["crop"]):
                clean[-1]["last"], clean[-1]["n"] = g["last"], clean[-1]["n"] + g["n"]
            elif g["n"] == 1 and clean and groups.index(g) + 1 < len(groups):
                continue
            else:
                clean.append(g)
        # the counter never goes down in a raid: a value that matches an earlier one means
        # everything in between was the same value misread (glare, a half-faded header)
        k = 1
        while k < len(clean):
            j = next((j for j in range(k - 1) if same(clean[j]["crop"], clean[k]["crop"])), None)
            if j is None:
                k += 1
                continue
            clean[j]["last"] = clean[k]["last"]
            clean[j]["n"] = sum(g["n"] for g in clean[j:k + 1])
            del clean[j + 1:k + 1]
            k = j + 1
        r["counter"] = [{"first": round(g["first"], 2), "last": round(g["last"], 2), "n": g["n"]} for g in clean]
        r["brackets"] = [{"from": round(p["last"], 2), "to": round(q["first"], 2)} for p, q in zip(clean, clean[1:])]
        # a dog-tag body opened inside a counter bracket (or just after it) is the user's kill;
        # the others are operators killed by someone else, or bodies opened again later
        for k in r["brackets"]:
            cand = [v for v in visits if k["from"] - 2 <= v["t0"] <= k["to"] + KILL_BODY_AFTER and not v.get("kill")]
            if cand:
                cand[0]["kill"] = True
                k["body"] = cand[0]["t0"]
        for v in visits:
            v.setdefault("kill", False)
        r["_crops"] = [g["crop"] for g in clean]
        raids.append(r)
    return raids


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--start", type=float)
    ap.add_argument("--end", type=float)
    ap.add_argument("--debug-dir")
    ap.add_argument("--reuse", action="store_true", help="reuse the keyframe scan saved next to out.json")
    a = ap.parse_args()
    out = Path(a.out)
    cache = out.with_name(out.stem + "_scan.pkl")   # the per-keyframe flags: --reuse skips the video pass
    if a.reuse and cache.exists():
        rows, crops, secs = pickle.loads(cache.read_bytes())
    else:
        rows, crops, secs = scan(a.src, a.start, a.end)
        cache.write_bytes(pickle.dumps((rows, crops, secs)))
    raids = build(rows, crops)
    if a.debug_dir:
        d = Path(a.debug_dir)
        d.mkdir(parents=True, exist_ok=True)
        for i, r in enumerate(raids, 1):
            if r["_crops"]:
                tiles = []
                for g, c in zip(r["counter"], r["_crops"]):
                    tile = np.zeros((c.shape[0] + 18, 150), np.uint8)
                    tile[18:, :c.shape[1]] = c
                    cv2.putText(tile, f"{g['first']:.0f}-{g['last']:.0f}", (2, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.4, 255, 1)
                    tiles.append(tile)
                cv2.imwrite(str(d / f"counter_raw_{i}.png"), np.vstack(tiles))
    for r in raids:
        crops_r = r.pop("_crops")
        np.save(out.with_name(out.stem + f"_counter_{raids.index(r) + 1}.npy"),
                np.array(crops_r) if crops_r else np.zeros((0,)), allow_pickle=False)
    flags = {k: sum(1 for _, f in rows if f[k]) for k in ("talk", "tabs", "success", "failed", "spectating", "dogtag")}
    out.write_text(json.dumps({"source": a.src, "keyframes": len(rows), "seconds": round(secs, 1),
                               "flags": flags, "raids": raids}, indent=1), encoding="utf-8")
    print(f"{len(rows)} keyframes in {secs:.0f}s; flags: {flags}")
    for i, r in enumerate(raids, 1):
        print(f"raid {i}: {r['start']:.0f}-{r['end']:.0f} {r['result']}{' SPECTATING' if r['spectating'] else ''}"
              f" end_screen {r['end_screen']} death {r['death']}  inventory {len(r['inventory'])}x"
              f"  counter changes {len(r['brackets'])}  dog-tag bodies {len(r['bodies'])}")
        for b in r["brackets"]:
            print(f"    counter changed between {b['from']:.0f} and {b['to']:.0f}")
        for b in r["bodies"]:
            again = f"  (opened {1 + b['reopened']}x)" if b["reopened"] else ""
            print(f"    dog-tag body {b['t0']:.0f}-{b['t1']:.0f}{'  YOUR KILL' if b['kill'] else ''}{again}")


if __name__ == "__main__":
    main()
