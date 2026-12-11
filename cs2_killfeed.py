"""Find the user's kills and deaths, and the rounds and matches, in a Counter-Strike 2 recording.

One pass over the recording's keyframes reads three things:

Kill feed (top right). CS2 draws a RED OUTLINE around every entry the local player is part
of: as the killer ("<user> [weapon] victim", also "<user> + <assister> ...") or as the
assister ("<teammate> + <user> ..."). The user's own death entry has no outline, and the
kills of a teammate you spectate have none either. So:
  - outlined entry whose FIRST name is the user  -> a kill
  - outlined entry whose first name is someone else -> an assist (listed, never clipped)
The user's name isn't configured: it is learned per recording as the name that appears in
every outlined entry (the most common first name that also occurs in the other entries),
taking the most typical rendering of it, since some entries draw it thin or broken.

Deaths: the user's name at the right end (victim side) of an entry without an outline.
That entry has a dark red fill or sits on the red death tint, which darkens and erodes the
letters, so the search uses victim_mask (also dark CT-blue / T-gold text) and several
renderings of the name (thin to bold). A hit needs 2 renderings to agree or one to score
VICTIM_SURE; a weak hit on the keyframe before dates the death. Repeats within 30 s are one.

Round banner (top centre): "ROUND WON" (gold) / "ROUND LOST" (red) end a round. Lobbies with
team names (seen 2026-11-29/30) show "<TEAM> WINS THE ROUND" instead, in pale text on a dark
box: matched on "WINS THE" (templates/cs2/wins.png), and the text colour gives the result:
red = the other team won; gold (T) or light blue (CT) = the user's team won.
"VICTORY" (green band, with the final score) ends a match. DEFEAT hasn't been seen in
footage yet: a match without VICTORY gets result null, with its last round's result as a hint.

CS2 has no buy-phase banner, so a round's "start" is an estimate: the previous round's
banner + 20 s (7 s restart delay + freeze time). The first round of a match has start null.

Only keyframes are decoded (AMD Adrenalin: one every 1 s; an outlined entry stays up for
about 8 s), so a 40-minute 1440p recording takes about a minute.

Usage:
  python cs2_killfeed.py <recording> <out.json> [--start s] [--end s] [--debug-dir dir]

Output JSON (same shape as valorant_killfeed.py, so the planner reads both):
  "kills":    [{"t": 244.1, "row_y": 112, "round": 3}]
  "assists":  [{"t": 250.0, "round": 3}]
  "deaths":   [{"t": 255.6, "round": 3}]
  "clusters": [{"start", "end", "kills", "kill_times", "died_at", "round"}]
  "rounds":   [{"index", "match", "start", "end", "result"}]   result won | lost | null
  "matches":  [{"index", "start", "end", "result", "rounds", "won", "lost", "unknown",
                "kills", "deaths", "assists"}]
  "user_name_match": how many outlined entries contain the learned name (should be all)

--debug-dir writes killfeed_NN.jpg (one strip per outlined entry, labelled K = kill or
A = assist, 24 per image) and deaths_NN.jpg (a small frame per detected death, 12 per image).

Validated against the end screens:
  "Counter-Strike 2_2026.11.25-17.30" (Dust II, 13-6): 23 K / 12 D / 6 A and the 1 team kill,
    exactly the scoreboard; 19/19 round results.
  "Counter-Strike 2_2026.11.25-15.25": match 1 (Mirage) DEFEAT 10-13, all 23 rounds (no
    end scoreboard to check K/D); match 2 (Dust II) VICTORY: 12 K / 13 D / 4 A against the
    card's 12-14-4, and 19 of 21 round banners (the misses and the missed death fall in a
    stretch where the game was minimised: black frames and the ESC menu).
Assumes the default HUD scale and positions. Templates: templates/cs2/*.png.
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
from paths import BIN  # noqa: E402  (ffmpeg folder, found per PC)
TPL_DIR = HERE / "templates" / "cs2"

# Regions in 1920x1080 coordinates (frames are scaled to 1920 wide first).
X0, Y0, W, H = 1400, 60, 520, 300           # kill feed
BX, BY, BW, BH = 740, 140, 440, 140         # banner band: ROUND WON/LOST, VICTORY
SW, SH = 240, 135                           # whole frame, tiny (screen colour)
FRAME_H = H + BH + SH

PHASE_MIN = {"won": 0.60, "lost": 0.60, "victory": 0.55, "defeat": 0.55}
TEAM_MIN = 0.60         # "<TEAM> WINS THE ROUND": 0.65-1.0 on hits (the wrap moves with the name), < 0.6 elsewhere
FLASH_WHITE = 0.25      # share of near-white feed pixels: a flashbang hides the feed (flashed 0.29-1.0, normal <= 0.14)
WASHED_INK = 0.6        # an entry still fading from a flash reads as nearly all ink (0.97; normal 0.16-0.24)
POST_ROUND = 7.0        # kills/deaths this long after a banner still belong to that round (restart delay)
DEATH_MIN = 0.45        # share of pink-red pixels on the whole frame
CLUSTER_GAP = 30.0
PRINT_MIN = 0.6
NAME_MIN = 0.72         # learned name vs the text of an entry
VICTIM_SURE = 0.78      # a victim-side match found by only one name rendering needs this
ROUND_GAP = 20.0        # banner -> next round live (estimate)
MIN_ROUND = 20.0        # round-end banners closer than this are one banner
VICTIM_BUSY = 0.25      # ink share left of a weak victim-side hit that marks it as scenery noise
VX = 160               # the victim-side name search covers the feed from this x
VICTIM_MIN_X = 470      # a name ending right of this (feed x) is the victim's
MATCH_GAP = 300.0       # longer without a round end = a new match
ROUND_SPAN = 180.0      # the most a kill can come before its round's banner (casual: 2:15 + bomb 40 s)
FIRST_ROUND_SPAN = 160.0  # same for a match's first round, which has no earlier banner to bound
                          # it: freeze time ends, then at most 1:55 + bomb 40 s. In 12.10-16.26 a
                          # black screen started a new "match" and a missed banner joined round 3's
                          # kills (175 s before the banner) to round 4: a fake ACE.
DEATH_REPEAT = 30.0     # a second victim-side sighting sooner than this is the same death


def load_tpl(name):
    t = cv2.imread(str(TPL_DIR / f"{name}.png"), cv2.IMREAD_GRAYSCALE)
    if t is None:
        sys.exit(f"missing template {TPL_DIR / name}.png")
    return cv2.GaussianBlur(t.astype(np.float32), (3, 3), 0)


def best(img, tpl):
    if img.shape[0] < tpl.shape[0] or img.shape[1] < tpl.shape[1]:
        return 0.0
    return float(cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED).max())


def defeat_mask(bgr):
    """DEFEAT: pale red letters on a saturated red band, so the band itself would pass
    sat_mask. Keep only the brightest red."""
    b = bgr.astype(np.int16)
    m = (b[..., 2] > 215) & (b[..., 2] - b[..., 1] > 90)
    return cv2.GaussianBlur((m * 255).astype(np.float32), (3, 3), 0)


def sat_mask(bgr):
    """Bright saturated pixels: the gold / red / green banner text."""
    b = bgr.astype(np.int16)
    mx, mn = b.max(axis=2), b.min(axis=2)
    return cv2.GaussianBlur((((mx > 150) & (mx - mn > 80)) * 255).astype(np.float32), (3, 3), 0)


def bright_mask(bgr):
    """Pale banner text ("<TEAM> WINS THE ROUND") on its dark box."""
    return cv2.GaussianBlur(((bgr.max(axis=2) > 140) * 255).astype(np.float32), (3, 3), 0)


def team_banner(band, tpl):
    """(score, won) for a "<TEAM> WINS THE ROUND" banner. The winner's colour: red text is
    the other team (a lost round); gold (T) and light blue (CT) are the user's team."""
    m = bright_mask(band)
    if m.shape[0] < tpl.shape[0] or m.shape[1] < tpl.shape[1]:
        return 0.0, None
    _, v, _, (x, y) = cv2.minMaxLoc(cv2.matchTemplate(m, tpl, cv2.TM_CCOEFF_NORMED))
    if v < TEAM_MIN:
        return float(v), None
    reg = band[y:y + tpl.shape[0], x:x + tpl.shape[1]].reshape(-1, 3).astype(np.int16)
    txt = reg[reg.max(axis=1) > 140]
    if len(txt) < 20:
        return float(v), None
    b, g, r = np.median(txt, axis=0)
    return float(v), not (r - g > 80 and r - b > 80)


def red_mask(bgr):
    b = bgr.astype(np.int16)
    B, G, R = b[..., 0], b[..., 1], b[..., 2]
    return (R > 140) & (R - G > 80) & (R - B > 80)


def text_mask(bgr):
    """Names and icons inside an entry: bright pixels that aren't the red outline."""
    return ((bgr.max(axis=2) > 150) & ~red_mask(bgr)).astype(np.float32) * 255


def name_mask(bgr):
    """Player names: team-coloured text (CT light blue, T gold). White weapon icons and the
    pale sky behind the feed drop out; the red outline too."""
    b = bgr.astype(np.int16)
    mx, mn = b.max(axis=2), b.min(axis=2)
    return (((mx > 140) & (mx - mn > 70)) & ~red_mask(bgr)).astype(np.uint8)


def victim_mask(bgr):
    """name_mask plus darker text that is clearly CT blue or T gold. The user's own death
    entry has a dark red fill (and the screen may be tinted red), which darkens the
    anti-aliased letters below name_mask's brightness test and broke the name up."""
    b = bgr.astype(np.int16)
    B, G, R = b[..., 0], b[..., 1], b[..., 2]
    blue = (B > 95) & (B - R > 50) & (B - G > 35)
    gold = (G > 60) & (R >= G) & (G - B > 30) & (G * 20 > R * 9)
    return (name_mask(bgr).astype(bool) | ((blue | gold) & ~red_mask(bgr))).astype(np.uint8)


def name_hue(bgr, m):
    """'ct' (blue) or 't' (gold) for the masked text pixels, None if too few."""
    px = bgr[m > 0].astype(np.int16)
    if len(px) < 15:
        return None
    return "ct" if (px[:, 0] - px[:, 2]).mean() > 0 else "t"


def pink_share(small):
    b = small.astype(np.int16)
    B, G, R = b[..., 0], b[..., 1], b[..., 2]
    return float(((R - G > 40) & (R - B > 40) & (np.abs(G - B) < 40)).mean())


def find_boxes(feed):
    """Red outlined entries: (top, bottom, left, right) in feed coordinates. An entry is
    about 31 px tall, right-aligned at x=509, with a solid red top and bottom edge and red
    sides."""
    m = red_mask(feed)
    rows = m.sum(1)
    groups = []
    for y in np.nonzero(rows > 80)[0]:
        if groups and y - groups[-1][-1] <= 1:
            groups[-1].append(int(y))
        else:
            groups.append([int(y)])
    groups = [g for g in groups if len(g) <= 4]        # a full red screen is not an edge
    out = []
    for i, g in enumerate(groups):
        for h in groups[i + 1:]:
            d = h[0] - g[0]
            if d < 26:
                continue
            if d > 33:
                break
            top, bot = m[g[0]:g[-1] + 1].any(0), m[h[0]:h[-1] + 1].any(0)
            xt, xb = np.nonzero(top)[0], np.nonzero(bot)[0]
            x0, x1 = max(xt.min(), xb.min()), min(xt.max(), xb.max())
            if x1 - x0 < 80:
                continue
            mid = m[g[-1] + 1:h[0]]
            if (mid[:, max(0, x0 - 2):x0 + 4].any(1).mean() < 0.7 or
                    mid[:, max(0, x1 - 3):x1 + 3].any(1).mean() < 0.7):
                continue
            if (top[x0:x1 + 1].mean() + bot[x0:x1 + 1].mean()) / 2 < 0.85:
                continue
            out.append((g[0], h[-1], int(x0), int(x1)))
    # The same entry can pair up with a neighbour's edge too (45-79 next to the real 49-79):
    # keep the tighter box. A real entry is about 31 px tall.
    keep = []
    for b in sorted(out, key=lambda b: b[1] - b[0]):
        if not any(abs(k[1] - b[1]) < 12 and abs(k[2] - b[2]) <= 6 or abs(k[0] - b[0]) < 12
                   and abs(k[2] - b[2]) <= 6 for k in keep):
            keep.append(b)
    return sorted(keep)


def interior(feed, box):
    y0, y1, x0, x1 = box
    return text_mask(feed[y0 + 5:y1 - 3, x0 + 5:x1 - 4])


def entry_print(tm):
    return cv2.resize(tm, (max(8, tm.shape[1] // 3), max(4, tm.shape[0] // 3)), interpolation=cv2.INTER_AREA)


def print_sim(a, b):
    if a.shape[0] != b.shape[0]:
        return 1.0
    w = min(a.shape[1], b.shape[1])
    a, b = a[:, :w] - a[:, :w].mean(), b[:, :w] - b[:, :w].mean()
    d = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum()) / d if d else 1.0


def first_token(tm, gap=6):
    """The first word in an entry (the killer's name, up to the first wide gap)."""
    cols = tm.any(0)
    xs = np.nonzero(cols)[0]
    if not len(xs):
        return None
    c0 = c1 = int(xs[0])
    for x in xs[1:]:
        if x - c1 > gap:
            break
        c1 = int(x)
    tok = tm[:, c0:c1 + 1]
    if tok.shape[1] < 8:
        return None
    rows = np.nonzero(tok.any(1))[0]
    return tok[rows[0]:rows[-1] + 1]


def frames(src, start, end):
    """Yield (time, kill feed, banner band, tiny frame) for every keyframe."""
    times = []
    cmd = [str(BIN / "ffmpeg.exe"), "-hide_banner", "-skip_frame", "nokey"]
    if start:
        cmd += ["-ss", str(start)]
    if end:
        cmd += ["-to", str(end)]
    fc = (f"[0:v]scale=1920:1080,split=3[a][b][c];"
          f"[a]crop={W}:{H}:{X0}:{Y0}[k];"
          f"[b]crop={BW}:{BH}:{BX}:{BY},pad={W}:{BH}[bd];"
          f"[c]scale={SW}:{SH},pad={W}:{SH}[sm];"
          f"[k][bd][sm]vstack=3,showinfo[out]")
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
        t = times[i] if i < len(times) else (times[-1] + 1.0 if times else float(i))
        i += 1
        f = np.frombuffer(buf, np.uint8).reshape(FRAME_H, W, 3)
        yield t, f[:H], f[H:H + BH, :BW], f[H + BH:, :SW]
    p.wait()


def runs(points, gap):
    out = []
    for t in points:
        if out and t - out[-1][1] <= gap:
            out[-1][1] = t
        else:
            out.append([t, t])
    return out


def sheet(rows, path, cols=1):
    if not rows:
        return
    while len(rows) % cols:
        rows.append(np.zeros_like(rows[0]))
    lines = [np.hstack(rows[i:i + cols]) for i in range(0, len(rows), cols)]
    cv2.imwrite(str(path), np.vstack(lines), [cv2.IMWRITE_JPEG_QUALITY, 85])


def find_name(maskf, tok):
    """All places the learned name appears in a name-mask image: [(x, y, score)]."""
    if maskf.shape[0] < tok.shape[0] or maskf.shape[1] < tok.shape[1]:
        return []
    res = cv2.matchTemplate(maskf, tok, cv2.TM_CCOEFF_NORMED)
    hits = []
    while True:
        _, v, _, (x, y) = cv2.minMaxLoc(res)
        if v < NAME_MIN:
            break
        hits.append((x, y, float(v)))
        res[max(0, y - 12):y + 12, max(0, x - 20):x + 20] = -1
    return hits


def blurf(m):
    return cv2.GaussianBlur(m.astype(np.float32) * 255, (3, 3), 0)


def last_name(m):
    """Mask of the last word in an entry (the victim's name)."""
    cols = np.nonzero(m.any(0))[0]
    out = np.zeros_like(m)
    # The victim's name ends the entry. If the last coloured text ends well before that, the
    # name itself isn't coloured text (symbols, CJK) and what's left is the clan tag in front
    # of it, which is beige for both teams: no verdict.
    if len(cols) and cols[-1] >= m.shape[1] - 14:
        c = start = cols[-1]
        for x in cols[::-1]:
            if start - x > 6:
                break
            start = x
        out[:, start:c + 1] = m[:, start:c + 1]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--start", type=float, default=0)
    ap.add_argument("--end", type=float)
    ap.add_argument("--debug-dir")
    ap.add_argument("--features", help="write every keyframe's scores here (for tuning)")
    a = ap.parse_args()

    tpl = {k: load_tpl(k) for k in PHASE_MIN}
    tpl_team = load_tpl("wins")
    entries, feats, banners = [], [], []
    store = []          # per keyframe: (t, packed victim_mask of the feed, outlined boxes)
    active = []
    prev_t, gaps, expire = None, [], 2.6
    for t, feed, band, small in frames(a.src, a.start, a.end):
        if prev_t is not None:
            gaps.append(t - prev_t)
            if len(gaps) == 40:
                expire = max(2.6, 2.5 * float(np.median(gaps)))
        prev_t = t

        # ---- banners
        sm = sat_mask(band)
        sc = {k: best(sm, tpl[k]) for k in ("won", "lost", "victory")}
        sc["defeat"] = best(defeat_mask(band), tpl["defeat"])
        sc["team"], team_won = team_banner(band, tpl_team)
        if team_won is not None:
            k = "won" if team_won else "lost"
            sc[k] = max(sc[k], sc["team"])
        if (max(sc["won"], sc["lost"]) >= PHASE_MIN["won"] or sc["victory"] >= PHASE_MIN["victory"]
                or sc["defeat"] >= PHASE_MIN["defeat"]):
            banners.append((t, sc["won"], sc["lost"], sc["victory"], sc["defeat"]))
        if a.features:
            feats.append({"t": round(t, 2), **{k: round(v, 3) for k, v in sc.items()},
                          "pink": round(pink_share(small), 3)})

        # ---- kill feed: outlined entries
        boxes = find_boxes(feed)
        store.append((t, np.packbits(victim_mask(feed[:, VX:]), axis=1), boxes))
        # an entry still washed out by a flash can't be matched to itself: skip the frame too
        washed = [b for b in boxes if (text_mask(feed[b[0] + 5:b[1] - 3, b[2] + 5:b[3] - 4]) > 0).mean() > WASHED_INK]
        if washed or (not boxes and float((feed.min(axis=2) > 215).mean()) > FLASH_WHITE):
            # flashed: the feed is washed out, not empty. Hold the entries on screen, or the
            # same entry would come back after the flash as a second kill (15.19: two 1-kill
            # "Double Kills").
            for e in active:
                e["last"] = t
            continue
        active = [e for e in active if t - e["last"] <= expire]
        used = set()
        for box in sorted(boxes):
            y0, y1, x0, x1 = box
            inner = feed[y0 + 5:y1 - 3, x0 + 5:x1 - 4]
            tm = text_mask(inner)
            fp = entry_print(tm)
            cands = [i for i, e in enumerate(active) if i not in used and abs(e["x"] - x0) <= 4
                     and y0 <= e["y"] + 6 and print_sim(e["fp"], fp) >= PRINT_MIN]
            if cands:
                i = min(cands, key=lambda i: active[i]["y"] - y0)
                e = active[i]
                used.add(i)
                e.update(y=y0, last=t)
                if t - e["t"] <= 3:
                    # Every early sighting is kept for the user-name check. The most ink isn't
                    # always the sharpest: on a pale background a half-faded-in entry has more
                    # ink and its name fit only 0.63 (12.10-20.48 at 1628 s; 0.82 a second later).
                    e["alts"].append(inner.copy())
                if tm.sum() >= e["ink"] and t - e["t"] <= 3:     # sharpest early sighting
                    e.update(inner=inner.copy(), ink=tm.sum(), strip=feed[max(0, y0 - 2):y0 + 34].copy())
            else:
                e = {"t": t, "x": x0, "y": y0, "row_y": Y0 + y0, "last": t, "fp": fp,
                     "inner": inner.copy(), "ink": tm.sum(), "strip": feed[max(0, y0 - 2):y0 + 34].copy(),
                     "alts": [inner.copy()]}
                active.append(e)
                entries.append(e)
                used.add(len(active) - 1)
    kf = float(np.median(gaps)) if gaps else 1.0

    # ---- learn the user's name: the first name that appears in (nearly) every outlined entry
    nm = [name_mask(e["inner"]) for e in entries]
    blur = [blurf(m) for m in nm]
    # Several entries give the name; some renderings are thin or broken (faded entry, red
    # death tint). Keep the ones found in the most entries, the full width (a broken one can
    # be cut short), and of those the most typical: the best total fit to all entries. A
    # degraded token matched the user's own (also tinted) death entries too weakly (26.11).
    cands = []
    for m in nm:
        tok = first_token(m.astype(np.float32))
        if tok is None:
            continue
        tok = tok > 0
        tb = blurf(tok)
        fits = [best(b, tb) for b in blur]
        cands.append((tok, sum(1 for f in fits if f >= NAME_MIN), sum(fits)))
    best_tok, best_n = None, -1
    if cands:
        best_n = max(c[1] for c in cands)
        # A tiny token (2-3 letters of a teammate's name) fits almost any text, so it can
        # "appear" in every entry while the real name misses one oddly rendered entry: in
        # 2026.12.10-20.48 "at" (from at_z, 11 px) scored 25/25 against the user's name
        # 24/25 and every kill flipped to an assist. Counts within ~10 % tie; width decides.
        tol = max(1, round(0.1 * len(nm)))
        pool = [c for c in cands if c[1] >= best_n - tol]
        wmax = max(c[0].shape[1] for c in pool)
        pool = [c for c in pool if c[0].shape[1] >= wmax - 3]
        best_tok = max(pool, key=lambda c: c[2])[0]
        # Death entries render the name differently again (bold on a light entry, eroded on a
        # red fill or tint), so the death search uses several renderings, thin to bold.
        by_ink = sorted(pool, key=lambda c: int(c[0].sum()))
        pick = sorted({round(i * (len(by_ink) - 1) / 4) for i in range(5)})
        victim_toks = [best_tok] + [by_ink[i][0] for i in pick if by_ink[i][0] is not best_tok]
        if a.debug_dir:
            Path(a.debug_dir).mkdir(parents=True, exist_ok=True)
            for i, vt in enumerate(victim_toks):
                cv2.imwrite(str(Path(a.debug_dir) / f"victim_tok_{i}.png"), vt.astype(np.uint8) * 255)
    kills, assists, teamkills, deaths_raw = [], [], [], []
    if a.debug_dir and best_tok is not None:
        Path(a.debug_dir).mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(Path(a.debug_dir) / "name_token.png"), best_tok.astype(np.uint8) * 255)
    if best_tok is not None:
        tb = blurf(best_tok)
        tw = best_tok.shape[1]
        def lead_fit(m, b):
            # the killer's name is the entry's first text (it can start a few px in)
            ink = np.nonzero(m.any(0))[0]
            c0 = max(0, int(ink[0]) - 3) if len(ink) else 0
            return best(b[:, c0:c0 + tw + 8], tb)

        for e, m, b in zip(entries, nm, blur):
            if lead_fit(m, b) < NAME_MIN:
                # judge the entry by its clearest early sighting (see "alts")
                for alt in e["alts"]:
                    am = name_mask(alt)
                    ab = blurf(am)
                    if lead_fit(am, ab) >= NAME_MIN:
                        e["inner"], m, b = alt, am, ab
                        break
            if lead_fit(m, b) < NAME_MIN:
                if best(b, tb) >= NAME_MIN:
                    e["kind"] = "assist"
                    assists.append({"t": round(e["t"], 2)})
                else:
                    e["kind"] = "ignored"      # no user name: a faded duplicate or noise
                continue
            # the victim's name in the user's own team colour = a team kill
            me = np.zeros_like(m)
            me[:, :tw + 4] = m[:, :tw + 4]
            hu, hv = name_hue(e["inner"], me), name_hue(e["inner"], last_name(m))
            if hu and hv and hu == hv:
                e["kind"] = "teamkill"
                teamkills.append({"t": round(e["t"], 2)})
            else:
                e["kind"] = "kill"
                kills.append({"t": round(e["t"], 2), "row_y": int(e["row_y"])})

        # ---- deaths: the user's name as the VICTIM (right end of an entry without outline)
        seen = []   # tracked victim-side sightings: [x, y, last]
        weak = (None, [])   # previous keyframe: (t, [(x, y)] of all victim-side hits, weak ones too)
        for t, packed, boxes in store:
            m = np.unpackbits(packed, axis=1)[:, :W - VX]
            seen = [s for s in seen if t - s[2] <= expire]
            mb, hits = blurf(m), []      # [x, y, token width, votes, best score]
            for vt in victim_toks:
                for x, y, v in find_name(mb, blurf(vt)):
                    h = next((h for h in hits if abs(h[0] - x) <= 20 and abs(h[1] - y) <= 12), None)
                    if h:
                        h[3], h[4] = h[3] + 1, max(h[4], v)
                    else:
                        hits.append([x, y, vt.shape[1], 1, v])
            # one rendering alone barely over NAME_MIN is how other short names slip in
            cur = []
            for x, y, tw, votes, v in hits:
                if VX + x + tw < VICTIM_MIN_X:
                    continue                           # not at the right end: killer / assister
                if any(b[0] - 4 <= y <= b[1] for b in boxes):
                    continue                           # inside an outlined entry
                # A victim name sits on a plain entry with a gap (the white weapon icon) to its
                # left. Busy blue/gold scenery behind the feed (Anubis tiles, painted signs)
                # floods victim_mask and can fit the name weakly: 2026.12.03-22.40 had 4 such
                # "deaths" (left ink 0.29-0.43, score <= 0.75); one cut a triple kill off before
                # its 4th kill. Real deaths: left ink <= 0.17, and any with ink scored >= 0.81.
                if v < VICTIM_SURE and m[y:y + best_tok.shape[0], max(0, x - 60):x].mean() > VICTIM_BUSY:
                    continue
                cur.append((x, y))
                if votes < 2 and v < VICTIM_SURE:
                    continue
                old = [s for s in seen if abs(s[0] - x) <= 4 and y <= s[1] + 6]
                if old:
                    old[0][1], old[0][2] = y, t
                    continue
                seen.append([x, y, t])
                # a weak hit at the same spot one keyframe earlier was the entry appearing
                pt, pw = weak
                early = pt is not None and t - pt <= expire and any(
                    abs(px - x) <= 4 and py <= y + 6 for px, py in pw)
                deaths_raw.append(pt if early else t)
            weak = (t, cur)

    # ---- rounds and matches. A banner fades in over a frame or two, so judge each banner
    # on its clearest frames, not the first one.
    rb = [(t, w, l) for t, w, l, _, _ in banners if max(w, l) >= PHASE_MIN["won"]]
    # A banner can drop out for a few seconds (MVP panel, defuse flash) and come back: a run
    # starting within MIN_ROUND of the previous one is the same banner, not a new round
    # (no round is that short: the restart delay plus freeze time alone is about 20 s).
    brs = []
    for r0, r1 in runs([t for t, _, _ in rb], 4.0):
        if brs and r0 - brs[-1][0] < MIN_ROUND:
            brs[-1][1] = r1
        else:
            brs.append([r0, r1])
    ends = []
    for r0, r1 in brs:
        inrun = [(w, l) for t, w, l in rb if r0 <= t <= r1]
        w, l = max(x[0] for x in inrun), max(x[1] for x in inrun)
        ends.append((r0, "won" if w > l else "lost"))
    # match ends: VICTORY or DEFEAT, whichever scores higher over the screen's run
    me = [(t, v, d) for t, _, _, v, d in banners
          if v >= PHASE_MIN["victory"] or d >= PHASE_MIN["defeat"]]
    mends = []
    for r0, r1 in runs([t for t, _, _ in me], 10.0):
        inrun = [(v, d) for t, v, d in me if r0 <= t <= r1]
        v, d = max(x[0] for x in inrun), max(x[1] for x in inrun)
        mends.append((r0, "victory" if v > d else "defeat"))
    rounds, matches, cur = [], [], []

    def close(result):
        if cur:
            matches.append({"index": len(matches) + 1,
                            "start": cur[0]["start"] if cur[0]["start"] is not None else max(0.0, round(cur[0]["end"] - 115, 2)),
                            "end": cur[-1]["end"], "result": result, "rounds": len(cur)})
            for r in cur:
                r["match"] = len(matches)
        cur.clear()

    pending = list(mends)
    for t_end, res in ends:
        while pending and pending[0][0] < t_end:
            close(pending.pop(0)[1])
        if cur and t_end - cur[-1]["end"] > MATCH_GAP:
            close(None)
        r = {"index": len(rounds) + 1, "start": round(cur[-1]["end"] + ROUND_GAP, 2) if cur else None,
             "end": round(t_end, 2), "result": res}
        rounds.append(r)
        cur.append(r)
    while pending:
        close(pending.pop(0)[1])
    close(None)

    def round_of(t):
        """An event belongs to the first round that ends after it. Up to POST_ROUND s after the
        banner still counts: the losers can be hunted down (or the user killed) before the
        restart, e.g. kills after a defuse."""
        prev_end = -1e9
        for r in rounds:
            span = FIRST_ROUND_SPAN if r["start"] is None else ROUND_SPAN
            if prev_end < t <= r["end"] + POST_ROUND and r["end"] - t <= span:
                return r["index"]
            prev_end = r["end"] + POST_ROUND
        return None

    for k in kills + assists + teamkills:
        k["round"] = round_of(k["t"])
    deaths, repeats = [], []
    for d0 in deaths_raw:
        # The same death entry seen again (lost for a keyframe, or pushed to another row).
        # Not "one per round": a missed round banner merges two rounds, and the second
        # death would be lost (15.25 match 2). No round is shorter than 30 s.
        if deaths and d0 - deaths[-1]["t"] < DEATH_REPEAT:
            repeats.append(round(d0, 2))
            continue
        deaths.append({"t": round(d0, 2), "round": round_of(d0)})
    for m in matches:
        ids = {r["index"] for r in rounds if r.get("match") == m["index"]}
        m["won"] = sum(1 for r in rounds if r["index"] in ids and r["result"] == "won")
        m["lost"] = sum(1 for r in rounds if r["index"] in ids and r["result"] == "lost")
        m["unknown"] = m["rounds"] - m["won"] - m["lost"]
        m["kills"] = sum(1 for k in kills if k["round"] in ids)
        m["deaths"] = sum(1 for d in deaths if d["round"] in ids)
        m["assists"] = sum(1 for k in assists if k["round"] in ids)
        m["teamkills"] = sum(1 for k in teamkills if k["round"] in ids)
        if m["result"] is None:
            last = [r for r in rounds if r["index"] in ids][-1]
            m["result_hint"] = f"no VICTORY seen; last round {last['result']}"

    clusters, open_c = [], None
    events = sorted([(k["t"], 0, "k", k["round"]) for k in kills] +
                    [(d["t"], 1, "d", d["round"]) for d in deaths], key=lambda e: (e[0], e[1]))
    for t, _, kind, rnd in events:
        same = open_c and t - open_c["end"] <= CLUSTER_GAP and open_c["round"] == rnd
        if kind == "d":
            if same:
                open_c["died_at"] = t
            open_c = None
            continue
        if same:
            open_c["end"] = t
            open_c["kills"] += 1
            open_c["kill_times"].append(t)
        else:
            open_c = {"start": t, "end": t, "kills": 1, "kill_times": [t], "died_at": None, "round": rnd}
            clusters.append(open_c)

    if a.debug_dir:
        dd = Path(a.debug_dir)
        dd.mkdir(parents=True, exist_ok=True)
        for old in list(dd.glob("killfeed_*.jpg")) + list(dd.glob("deaths_*.jpg")):
            old.unlink()
        rows = []
        tags = {"kill": ("K", (0, 255, 255)), "assist": ("A", (180, 180, 180)), "ignored": ("-", (90, 90, 90)),
                "teamkill": ("TK", (80, 80, 255))}
        for e in entries:
            s = np.zeros((36, W, 3), np.uint8)
            s[:e["strip"].shape[0]] = e["strip"]
            lab = np.zeros((36, 130, 3), np.uint8)
            tag, col = tags.get(e.get("kind"), ("?", (255, 255, 255)))
            cv2.putText(lab, f"{e['t']:7.1f} {tag}", (4, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, col, 2)
            rows.append(np.hstack([lab, s]))
        for n in range(0, len(rows), 24):
            sheet(rows[n:n + 24], dd / f"killfeed_{n // 24 + 1:02d}.jpg")
        # deaths: the kill feed's name mask (names only) at the moment of each death
        rows = []
        for d in deaths:
            t, packed, _ = min(store, key=lambda x: abs(x[0] - d["t"]))
            m = (np.unpackbits(packed, axis=1)[:, :W - VX] * 255).astype(np.uint8)
            m = cv2.cvtColor(m[:160], cv2.COLOR_GRAY2BGR)
            lab = np.zeros((m.shape[0], 110, 3), np.uint8)
            cv2.putText(lab, f"{d['t']:.1f} D", (4, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (80, 80, 255), 2)
            rows.append(np.hstack([lab, m]))
        for n in range(0, len(rows), 8):
            sheet(rows[n:n + 8], dd / f"deaths_{n // 8 + 1:02d}.jpg", cols=2)

    result = {"source": a.src, "game": "Counter-Strike 2", "keyframe_interval": round(kf, 3),
              "user_name_match": f"{best_n}/{len(entries)}",
              "kills": kills, "assists": assists, "teamkills": teamkills, "deaths": deaths,
              "death_repeats_dropped": repeats,
              "clusters": clusters, "rounds": rounds, "matches": matches}
    Path(a.out).write_text(json.dumps(result, indent=1), encoding="utf-8")
    if a.features:
        Path(a.features).write_text(json.dumps(feats), encoding="utf-8")
    print(f"{len(kills)} kills, {len(assists)} assists, {len(teamkills)} team kills, {len(deaths)} deaths "
          f"({len(deaths_raw) - len(deaths)} repeats dropped), {len(clusters)} clusters, "
          f"{len(rounds)} rounds, {len(matches)} matches, keyframes every {kf:.2f} s; "
          f"user name found in {best_n}/{len(entries)} outlined entries")
    for m in matches:
        print(f"  match {m['index']}: {m['start']:.0f}s-{m['end']:.0f}s  {m['result'] or m.get('result_hint')}"
              f"  rounds {m['rounds']} (won {m['won']}, lost {m['lost']})"
              f"  K {m['kills']}  D {m['deaths']}  A {m['assists']}"
              + (f"  TK {m['teamkills']}" if m["teamkills"] else ""))
    for c in clusters:
        print(f"  {c['start']:7.1f}-{c['end']:7.1f}s  round {c['round']}  kills={c['kills']}  died_at={c['died_at']}")


if __name__ == "__main__":
    sys.exit(main())
