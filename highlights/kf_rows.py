"""Cut the user's own kill-feed entries out of a video, one tight image per kill, for the
stacked kill feed on Shorts (merge_highlights --killfeed).

CS2: the user's entries have a red outline (cs2_killfeed.find_boxes). Valorant: the user is
"Me" on the killer side (valorant_killfeed.find_me); the entry is the ribbon around it.
New entries are added at the BOTTOM of the feed in both games, so for each kill the
topmost of the user's entries that isn't already taken is that kill's entry.

Usage (debug): python kf_rows.py <video> <game> <t> [<t> ...] --out dir
"""
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cs2_killfeed as CS
import valorant_killfeed as VK
from paths import FFMPEG, FFPROBE

GAMES = {"counter-strike 2": (CS.X0, CS.Y0, CS.W, CS.H), "valorant": (VK.X0, VK.Y0, VK.W, VK.H)}
# seconds after the kill to look (entries fade in; flashes), then just before it as a last
# resort: the logged time can be late and the feed can vanish right after (round end, effects)
TRIES = (0.6, 1.0, 1.5, 2.2, 3.0, 0.2, -0.3, -0.8)
# how long an entry stays in the game's feed (s), a bit over: Valorant ~5 s (measured), CS2 ~8 s
LIFE = {"valorant": 6.0, "counter-strike 2": 10.0}
PRE = 2.5          # entries on screen this long before the first kill belong to earlier kills
# same entry: 0.87-0.99 even across a zoom effect in merged 16:9 videos; different entries < 0.6
SAME = 0.75     # seconds after the kill to look (entries fade in; flashes)


def game_of(text):
    t = (text or "").lower()
    return next((g for g in GAMES if g in t), None)


def grab(video, t):
    """Full frame at t (native resolution, BGR) or None."""
    r = subprocess.run([FFMPEG, "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", str(video), "-frames:v", "1",
                        "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
    if r.returncode or not r.stdout:
        return None
    return cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR)


def mine(frame, game):
    """The user's entries in this frame, top to bottom: (x0, y0, x1, y1) in frame pixels."""
    fh, fw = frame.shape[:2]
    k = fw / 1920
    X0, Y0, W, H = GAMES[game]
    small = cv2.resize(frame, (1920, round(fh / k)), interpolation=cv2.INTER_AREA)
    feed = small[Y0:Y0 + H, X0:X0 + W]
    boxes = []
    if game == "counter-strike 2":
        for y0, y1, x0, x1 in CS.find_boxes(feed):
            boxes.append((x0 - 1, y0 - 1, x1 + 2, y1 + 2))
    else:
        for x, y, v in VK.find_me(feed):
            if X0 + x > VK.KILLER_SIDE_MAX_X or VK.gold_near(feed, x, y) < VK.GOLD_MIN:
                continue
            boxes.append(val_entry(feed, x, y))
    out = []
    for x0, y0, x1, y1 in sorted(boxes, key=lambda b: b[1]):
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(W, x1), min(H, y1)
        out.append((round((X0 + x0) * k), round((Y0 + y0) * k), round((X0 + x1) * k), round((Y0 + y1) * k)))
    return out


# Valorant entry around a "Me" hit (template top-left), 1920 scale: measured on 1080p footage,
# the chevron tip is 78 px left of "Me", the ribbon spans 11 px above to 23 px below it, and
# every entry ends at x = 1900 (right-aligned). The multi-kill badge left of it is left out.
VAL_LEFT, VAL_UP, VAL_DOWN, VAL_RIGHT = 78, 12, 24, 1900


def val_entry(feed, x, y):
    return (x - VAL_LEFT, y - VAL_UP, VAL_RIGHT - VK.X0, y + VAL_DOWN)


def _sig(img):
    """The entry's white text and icons (scene-independent: panels are semi-transparent)."""
    # only the right part (victim name and portrait): the left part (the user's own name /
    # portrait, often the same gun) is alike in all of the user's entries
    m = (img.min(axis=2) > 200).astype(np.float32)
    m = m[:, int(m.shape[1] * 0.45):]
    m = cv2.resize(m, (160, 12), interpolation=cv2.INTER_AREA)
    m -= m.mean()
    return m / (np.linalg.norm(m) or 1)


def window(video, t0, t1, box, fps=30):
    """[(time, crop)] of box (x0, y0, x1, y1, native pixels) for every frame from t0 to t1 at fps."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    t0 = max(0.0, t0)
    r = subprocess.run([FFMPEG, "-v", "error", "-ss", f"{t0:.3f}", "-i", str(video), "-t", f"{max(0.05, t1 - t0):.3f}",
                        "-vf", f"fps={fps},crop={w}:{h}:{x0}:{y0}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                       capture_output=True)
    n = len(r.stdout) // (w * h * 3)
    a = np.frombuffer(r.stdout[:n * w * h * 3], np.uint8).reshape(n, h, w, 3) if n else []
    return [(t0 + i / fps, a[i]) for i in range(n)]


def appears(video, game, t_seen, sig, back=2.2, fps=20):
    """The first moment the entry (sig) is on screen: scans forward from back seconds before
    and finds the user's entries in each frame wherever they are, so a zoom/shake effect at
    the kill (merged 16:9 videos have one) doesn't hide it. The game draws the entry the
    moment the kill happens."""
    fr = grab(video, t_seen)
    h, w = fr.shape[:2] if fr is not None else (1080, 1920)
    for t, img in window(video, t_seen - back, t_seen + 0.04, (0, 0, w, h), fps):
        for x0, y0, x1, y1 in mine(img, game):
            c = img[y0:y1, x0:x1]
            if c.size and float((_sig(c) * sig).sum()) >= SAME:
                return t
    return t_seen


def rows_for(video, game, kills):
    """{kill time: (entry image (BGR), time the entry appears)} for each kill time (video
    seconds); kills whose entry couldn't be found are left out. An entry is only used once,
    while it can still be on screen: the same text again after its LIFE is a new entry
    (Valorant: Clove's ultimate brings her back, so "Me -> Clove" can come twice)."""
    taken, got = [], {}          # taken: [(sig, time it was first on screen)]
    life = LIFE.get(game, 10.0)
    if not kills:
        return got
    # entries already up before the first kill (kills from before the clip) aren't its. Looked
    # for PRE s early: CS2 kill times come from 1 s keyframes, so the entry can be drawn up to
    # ~1.3 s BEFORE the logged kill; taking it as "old" would shift every kill onto the next
    # one's entry. Entries last 5-8 s, so a kill from before the clip is still up then.
    fr = grab(video, max(0.0, min(kills) - PRE))
    if fr is not None:
        for x0, y0, x1, y1 in mine(fr, game):
            if fr[y0:y1, x0:x1].size:
                taken.append((_sig(fr[y0:y1, x0:x1]), max(0.0, min(kills) - PRE)))
    for t in sorted(kills):
        for d in TRIES:
            fr = grab(video, t + d)
            if fr is None:
                break
            hit = None
            for box in mine(fr, game):
                x0, y0, x1, y1 = box
                crop = fr[y0:y1, x0:x1]
                if crop.size == 0:
                    continue
                s = _sig(crop)
                if all(float((s * o).sum()) < SAME or t + d > t0 + life for o, t0 in taken):
                    hit = (crop, s, box)
                    break               # topmost new entry = this kill's
            if hit:
                seen = appears(video, game, t + d, hit[1])
                got[t] = (hit[0], seen)
                taken.append((hit[1], seen))
                break
    return got


# Where the stack goes on a Short: right-aligned, just under the top HUD (player icons, timer and
# score). HUD bottom as a share of the 16:9 frame's height (1080p: ~y 92, user-tuned 2026-12-11).
HUD_BOTTOM = {"counter-strike 2": 0.085, "valorant": 0.085}
GAP = 6            # px between rows (output pixels)
RIGHT_MARGIN = 36  # px from the right edge (output pixels)
FADE_IN = 0.08     # a row fades in this fast, from the frame its entry appears in the game


def stack(video, game, kills, W, H, scale, png):
    """Build the stacked kill feed for one clip of a Short (W x H output, 4:5 crop of the
    frame scaled to W, centred). kills = [(video time, item time)]. Writes one transparent
    PNG holding every row (W wide) and returns (top y, [(row y in png, row h, show time)]),
    or None when no entry was found."""
    # two kills logged at the same moment (one shot, two players) must stay two rows
    uniq, used = [], set()
    for v, it in sorted(kills):
        while round(v, 3) in used:
            v, it = v + 0.001, it + 0.001
        used.add(round(v, 3))
        uniq.append((v, it))
    kills = uniq
    rows = rows_for(video, game, [v for v, _ in kills])
    if not rows:
        return None
    sigs = [(t, _sig(r)) for t, (r, _) in sorted(rows.items())]
    for i, (ta, sa) in enumerate(sigs):
        for tb, sb in sigs[i + 1:]:
            if float((sa * sb).sum()) >= SAME and tb - ta < LIFE.get(game, 10.0):
                print(f"  WARNING kill feed: rows at {ta:.2f} and {tb:.2f} look the same ({Path(video).name})", flush=True)
    item_t = dict(kills)
    # the video's frame height: rows are cut at native size; the 4:5 crop of that frame fills W
    fh = probe_h(video)
    g = W / (fh * 4 / 5) * scale
    imgs, y, out = [], 0, []
    for t in sorted(rows):
        r, seen = rows[t]
        w, h = round(r.shape[1] * g) // 2 * 2, round(r.shape[0] * g) // 2 * 2
        imgs.append((cv2.resize(r, (w, h), interpolation=cv2.INTER_AREA), y))
        # at the kill itself (the shot), or earlier if the game drew the entry earlier: the
        # game's own entry often lags the shot by 0.2-0.6 s, which reads as a delay
        out.append((y, h, round(item_t[t] + min(0.0, seen - 0.1 - t), 3)))   # 0.1: the outline is found once fully drawn
        y += h + GAP
    canvas = np.zeros((max(2, y - GAP) // 2 * 2 + 2, W, 4), np.uint8)
    for img, y0 in imgs:
        x0 = W - RIGHT_MARGIN - img.shape[1]          # right-aligned, like the game's feed
        canvas[y0:y0 + img.shape[0], x0:x0 + img.shape[1], :3] = img
        canvas[y0:y0 + img.shape[0], x0:x0 + img.shape[1], 3] = 255
    cv2.imwrite(str(png), canvas)
    band = (H - W * 5 // 4) // 2                 # blurred band above the 4:5 crop
    top = band + round(HUD_BOTTOM.get(game, 0.09) * W * 5 / 4) + 10
    return top, out


def probe_h(video):
    r = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=height", "-of", "csv=p=0", str(video)], capture_output=True, text=True)
    try:
        return int(r.stdout.split()[0])
    except (ValueError, IndexError):
        return 1080


def overlay_chain(base, inp, top, rows, tag, shown=None):
    """ffmpeg filter lines laying the stack image [inp] over [base], one row at a time.
    shown: [(t0, t1)] when the rows may be visible (only while the Short shows the normal
    4:5 crop, and a cut Short's rows end with their clip); None = always.
    returns (lines, output label)."""
    n = len(rows)
    f = [f"[{inp}]format=rgba,split={n}" + "".join(f"[{tag}r{j}]" for j in range(n))]
    cur = base
    for j, (y, h, t) in enumerate(rows):
        f.append(f"[{tag}r{j}]crop=iw:{h}:0:{y},fade=t=in:st={t:.3f}:d={FADE_IN}:alpha=1[{tag}q{j}]")
        nxt = f"{tag}o{j}"
        en = (":enable='" + "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in shown) + "'"
              if shown is not None else "")
        f.append(f"[{cur}][{tag}q{j}]overlay=0:{top + y}:eof_action=repeat{en}[{nxt}]")
        cur = nxt
    return f, cur


if __name__ == "__main__":
    a = sys.argv[1:]
    out = Path(a[a.index("--out") + 1]); a = a[:a.index("--out")]
    video, game, ts = a[0], a[1], [float(x) for x in a[2:]]
    out.mkdir(parents=True, exist_ok=True)
    for t, (img, seen) in rows_for(video, game, ts).items():
        cv2.imwrite(str(out / f"row_{t:07.2f}.png"), img)
        print(f"kill {t:.2f}  entry appears {seen:.2f} ({seen - t:+.2f})", img.shape)
