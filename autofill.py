"""Pick favorite shorts that fill a music track, for merge_highlights.py.

Usage:
  python autofill.py --music <track> (--game <game folder> | --clips <clips.json>) [options] --json <out.json>

  --clips FILE      [{"path": ..., "used": n}, ...] candidates (Highlight Studio passes these).
                    Without it: the favorites of --game, with used counts from the Studio usage history
                    for the same format only (9:16 and 16:9 are tracked separately).
  --format short|long   short: a window of the track that starts at its drop (the drop lands on
                    the opener's first kill) and ends on a phrase line, about --length seconds
                    (default 60, max 180). long: the whole track from its normal start.
  --length S        target length for short (seconds)
  --section N       short: use the N-th best drop of the track (0 = best)
  --anchor T        short: your own window; the bar line nearest T s lands on the opener's first kill
  --style NAME      the merge style (auto, punchy, clean, hype, cinematic, glitch): transition
                    lengths change the timing
  --intro NAME      the opening: none, auto, cold, riser, tease (see merge_highlights.py). A cold open
                    or teaser plays before the music, so the music part is shorter by that much
  --outro NAME      the ending: none, auto, slowfade, fade (see merge_highlights.py)
  --seed N          another seed gives another mix
  --pin PATH ...    keep these shorts, in this order (swap / remove in the Studio dialog)
  --exclude PATH ...  never use these
  --slot I          with --pin: where new shorts go (default: before the finale)
  --grouping group|mix  group (default): a Short uses one match (another --seed moves on to the
                    next-best match); a 16:9 video fills from as few matches as possible, each
                    match's shorts together and in the order they happened. mix: the best shorts
                    from any match, alternating big and smaller moments.
  --any-match       the same as --grouping mix for a Short

How it picks: only shorts nobody merged yet (in the same format); a short used in an earlier
merge is never taken again, unless it is pinned. Every candidate set is timed with
merge_highlights.plan() itself (same trims, beat snapping and transitions as the real merge),
so the result never runs past the music and ends at most about one bar early. Among sets that
fit, high scores come first (the score counts three times), then several recordings and a mix of kill counts, with not too many
clips that end on a death. Order: a strong hook opens, the best payoff closes, and the middle
builds up while alternating bigger and smaller moments.
"""
import argparse
import json
import math
import os
import random
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import merge_highlights as M  # noqa: E402
from ledger import HIGHLIGHTS_ROOT  # noqa: E402

DATA = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "HighlightStudio"
CLIP_CACHE = DATA / "autofill_clips.json"
MUSIC_CACHE = DATA / "autofill_music.json"
SHORTS_MAX = 180.0


# ---------------------------------------------------------------- caches
def _stamp(p):
    st = Path(p).stat()
    return f"{st.st_size}:{int(st.st_mtime)}"


def _load(f):
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(f, data):
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        os.replace(tmp, f)
    except OSError:
        pass


def music_map(path):
    """analyse_music + music_sections, cached per track."""
    cache = _load(MUSIC_CACHE)
    key, stamp = str(path).lower(), _stamp(path)
    hit = cache.get(key)
    if hit and hit.get("stamp") == stamp:
        return hit["m"], hit["s"]
    m = M.analyse_music(path)
    if not m:
        raise SystemExit("The track is too short to analyse.")
    s = M.music_sections(path, m)
    cache[key] = {"stamp": stamp, "m": m, "s": s}
    _save(MUSIC_CACHE, cache)
    return m, s


# ---------------------------------------------------------------- candidates
def real_path(p):
    """Favorites are stored lower-cased; clips.json matches file names exactly."""
    p = Path(p)
    if p.parent.exists():
        low = p.name.lower()
        for f in p.parent.iterdir():
            if f.name.lower() == low:
                return f
    return p


def favorites_of(game, fmt):
    """The favorites of a game, with how often each went into a merge of the same format
    (9:16 Shorts and 16:9 videos keep separate usage)."""
    fav = _load(DATA / "favorites.json") or []
    usage = (_load(DATA / "usage.json") or {}).get("clips", {})
    root = str(HIGHLIGHTS_ROOT / game).lower() + os.sep
    out = []
    for p in fav:
        if str(p).lower().startswith(root):
            f = real_path(p)
            if f.exists():
                n = sum(1 for e in usage.get(str(f).lower(), []) if e.get("fmt") in (fmt, None))
                out.append({"path": str(f), "used": n})
    return out


_KILLS = [(r"\bace\b|\b5k\b", 5), (r"quadra|\b4k\b", 4), (r"triple|\b3k\b", 3), (r"double|\b2k\b", 2)]


def kill_count(it):
    ev = (it.get("meta") or {}).get("events") or []
    k = sum(1 for e in ev if e.get("type") == "kill")
    if k:
        return k
    name = it["file"].stem.lower()
    for pat, n in _KILLS:
        if re.search(pat, name):
            return n
    return 1


_DATE = re.compile(r"(\d{4})[.-](\d{2})[.-](\d{2})")
_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _pretty_match(phase):
    """'match 1 (Breeze, Reyna)' -> 'Match 1, Breeze, Reyna'; 'match 2 - Sunset (Reyna)' ->
    'Match 2, Sunset (Reyna)'; 'match: Pearl (2nd)' -> 'Pearl (2nd)'."""
    t = re.sub(r",?\s*None", "", str(phase)).strip()
    t = re.sub(r"\s*-\s*map/agent not confirmed.*$", "", t)
    t = re.sub(r"^match:\s*", "", t, flags=re.I)
    m = re.match(r"match\s*(\d+)\s*(.*)$", t, re.I)
    if not m:
        return t[:1].upper() + t[1:]
    rest = m.group(2).strip()
    if rest.startswith("-"):
        rest = rest[1:].strip()
    elif rest.startswith("(") and rest.endswith(")"):
        rest = rest[1:-1].strip()
    return f"Match {m.group(1)}" + (f", {rest}" if rest else "")


def match_of(f, meta, data):
    """(key, label) of the match a short comes from. Newer runs store the match number per
    short; older ones only have the recording's timeline, so the short's start time is looked
    up in it. Without either, the whole recording counts as one match."""
    meta, data = meta or {}, data or {}
    folder = str(f.parent).lower()
    m = _DATE.search(f.parent.name)
    day = f"{int(m.group(3))} {_MONTHS[int(m.group(2)) - 1]}" if m else ""
    phases = [t for t in data.get("timeline") or [] if re.match(r"\s*match\b", str(t.get("phase", "")), re.I)
              and not re.search(r"result|scoreboard|lobby", str(t.get("phase", "")), re.I)]
    mi = meta.get("match")
    if mi is not None:
        name = next((t["phase"] for t in phases if re.match(rf"\s*match\s*{mi}\b", t["phase"], re.I)), f"match {mi}")
        return (folder, f"m{mi}"), ", ".join(x for x in (_pretty_match(name), day) if x)
    segs = meta.get("segments") or []
    t0 = segs[0].get("start") if segs else meta.get("start")
    if t0 is not None:
        for t in phases:
            if t.get("start") is not None and t.get("end") is not None and t["start"] - 5 <= t0 <= t["end"] + 5:
                return (folder, t["phase"]), ", ".join(x for x in (_pretty_match(t["phase"]), day) if x)
    if len(phases) == 1:   # a recording with one match: every short is from it
        return (folder, phases[0]["phase"]), ", ".join(x for x in (_pretty_match(phases[0]["phase"]), day) if x)
    return (folder, "*"), ", ".join(x for x in ("One recording", day) if x)


END_WINDOW = 90.0   # older shorts: ends this close to the match's end screen (and is its match's last)


def _result_word(x):
    m = re.search(r"\b(victory|defeat)\b", str(x or ""), re.I)
    return m.group(1).lower() if m else None


def _src_end(meta):
    segs = (meta or {}).get("segments") or []
    ends = [s.get("end") for s in segs if isinstance(s.get("end"), (int, float))]
    return max(ends) if ends else None


def mark_match_ends(items):
    """it["match_end"] = 'victory' / 'defeat' for a short from the final round of a match.
    Newer runs store it per short. Older ones: the latest short of its match that ends within
    END_WINDOW seconds of the match's end (the end screen), when the match has a result."""
    latest = {}
    for it in items:
        meta = it["meta"] or {}
        if "match_end" in meta:
            it["match_end"] = meta["match_end"]
            continue
        it["match_end"] = None
        e = _src_end(meta)
        if e is not None and (it["match"] not in latest or e > latest[it["match"]][0]):
            latest[it["match"]] = (e, it)
    for e, it in latest.values():
        if "match_end" in (it["meta"] or {}):
            continue
        phase = it.get("_phase") or {}
        res, end = _result_word(phase.get("result")), phase.get("end")
        if res and isinstance(end, (int, float)) and end - END_WINDOW <= e <= end + 15:
            it["match_end"] = res


def _phase_of(f, meta, data):
    """The timeline entry of the short's match (for its end time and result)."""
    phases = [t for t in (data or {}).get("timeline") or [] if re.match(r"\s*match\b", str(t.get("phase", "")), re.I)]
    mi = (meta or {}).get("match")
    if mi is not None:
        for t in phases:
            if re.match(rf"\s*match\s*{mi}\b", str(t["phase"]), re.I):
                return t
    e = _src_end(meta)
    if e is not None:
        for t in phases:
            if t.get("start") is not None and t.get("end") is not None and t["start"] - 5 <= e <= t["end"] + 15:
                return t
    return phases[0] if len(phases) == 1 else None


def load_candidates(rows, tmp):
    cache, dirty = _load(CLIP_CACHE), False
    items = []
    for r in rows:
        f = real_path(r["path"])
        if not f.exists():
            continue
        meta, data = M.sibling_meta(f)
        it = {"file": f, "meta": meta, "source": (data or {}).get("source"), "game": (data or {}).get("game"),
              "used": int(r.get("used") or 0)}
        key, stamp = str(f).lower(), _stamp(f)
        hit = cache.get(key)
        if hit and hit.get("stamp") == stamp:
            it.update({k: hit[k] for k in ("dur", "has_audio", "w", "h", "actions", "deaths", "actions_from")})
        else:
            try:
                M.prepare_item(it, tmp, detector=False)
            except Exception:  # unreadable file: skip it
                continue
            cache[key] = {"stamp": stamp, **{k: it[k] for k in ("dur", "has_audio", "w", "h", "actions", "deaths",
                                                                   "actions_from")}}
            dirty = True
        score = (meta or {}).get("score")
        if isinstance(score, (int, float)) and score <= 10:
            score = score * 10
        it["score"] = float(score) if isinstance(score, (int, float)) else 50.0
        parts = (meta or {}).get("score_parts") or {}
        it["hook"] = float(parts.get("hook", it["score"] / 10))
        it["payoff"] = float(parts.get("payoff", it["score"] / 10))
        it["kills"] = kill_count(it)
        it["rec"] = str(f.parent).lower()
        it["match"], it["match_label"] = match_of(f, meta, data)
        it["_phase"] = _phase_of(f, meta, data)
        it["death_end"] = bool(it["deaths"]) and max(it["deaths"]) >= max(it["actions"] or [0])
        items.append(it)
    if dirty:
        _save(CLIP_CACHE, cache)
    mark_match_ends(items)
    return items


# ---------------------------------------------------------------- timing
class Timer:
    """Times an ordered list of clips exactly like merge_highlights does."""

    def __init__(self, a, minfo, sections, fmt, length, section, anchor=None):
        self.a, self.m, self.fmt, self.sections, self.length = a, minfo, fmt, sections, length
        self.last = {"intro": "none", "mus_in": 0.0, "tease": None, "outro": "none"}
        self.period = minfo["period"]
        self._grids = {}
        if fmt == "short" and sections:
            self.windows = self._windows(sections, length)
            self.win = self.windows[min(section, len(self.windows) - 1)]
            if anchor is not None:
                self.win = self._window_at(sections, length, anchor) or self.win
        else:
            self.windows, self.win = [], None
        self.notes = []

    def _windows(self, s, length):
        """Candidate music windows: start at a drop, end on a 4-bar line near the target length."""
        bars, E, out = s["bars"], s["energy"], []
        nominal_lead = self.a.lead
        for d in s["drops"]:
            ends = [bars[j] for j in range(d["bar"] + 4, len(bars), 4)
                    if bars[j] <= s["length"] - 0.3 and bars[j] - (d["t"] - nominal_lead) <= SHORTS_MAX - 0.5]
            if not ends:
                continue
            end = min(ends, key=lambda e: abs(e - (d["t"] - nominal_lead) - length))
            j1 = bars.index(end)
            mean_e = sum(E[d["bar"]:j1]) / max(1, j1 - d["bar"])
            short_by = max(0.0, length - (end - d["t"] + nominal_lead))
            out.append({"drop": d["t"], "end": end, "strength": d["strength"],
                        "rank": d["strength"] + 0.5 * mean_e - 0.15 * short_by})
        out.sort(key=lambda w: -w["rank"])
        if not out:   # no drop leaves room: play from the track's normal start
            out = [{"drop": None, "end": None, "strength": 0, "rank": 0}]
        return out

    def _window_at(self, s, length, t):
        """A window the user placed: the bar line nearest t lands on the opener's first kill
        (like a drop does), and it ends on a 4-bar line near the target length."""
        bars, lead = s["bars"], self.a.lead
        bar = (bars[-1] - bars[0]) / max(1, len(bars) - 1)
        best = None
        # nearest bar line first; one that leaves too little song for the length is skipped,
        # so a window dragged to the end of the song stops at the end instead of shrinking
        for b in sorted(range(len(bars)), key=lambda j: abs(bars[j] - t)):
            ends = [bars[j] for j in range(b + 4, len(bars), 4)
                    if bars[j] <= s["length"] - 0.3 and bars[j] - (bars[b] - lead) <= SHORTS_MAX - 0.5]
            if not ends:
                continue
            end = min(ends, key=lambda e: abs(e - (bars[b] - lead) - length))
            win = {"drop": bars[b], "end": end, "strength": 0, "rank": 0, "custom": True}
            if end - (bars[b] - lead) >= length - 4 * bar:
                return win
            best = best or win
        return best

    def music_start(self, first, lead=None):
        """Short: the drop lands on the opener's first kill (it plays lead-in seconds into the video).
        The riser keeps more lead-in (merge_highlights.INTRO_LEAD), so its drop moves with it."""
        if not self.win or self.win["drop"] is None:
            return self.m["start"]
        acts = first["actions"]
        k = min(self.a.lead if lead is None else lead, min(acts)) if acts else 0.0
        return max(0.0, self.win["drop"] - k)

    def opening(self, items):
        """(opening, music start), resolved exactly as merge_highlights does (same shorts, same
        history of recent merges). The riser keeps more lead-in, so its drop moves with it; a cold
        open plays the song from its own beginning."""
        start = self.m["start"]
        r = M.resolve_intro(items, self.a, None, self.sections, True)
        return r, {"riser": self.music_start(items[0], M.INTRO_LEAD), "cold": start}.get(r, self.music_start(items[0]))

    def target(self, ms, mus_in=0.0, intro="none"):
        """Seconds of music the video should play (from ms, where the music comes in).
        Cold open / teaser on a Short: the music comes in later, so it stops on the 4-bar line that
        makes the whole video about --length long."""
        song_left = self.m["length"] - ms
        if self.fmt == "short" and intro in ("cold", "tease") and self.sections:
            bars = self.sections["bars"]
            base = self.win["drop"] if (intro == "tease" and self.win and self.win["drop"] is not None) else ms
            b0 = min(range(len(bars)), key=lambda j: abs(bars[j] - base))
            want = ms + self.length - mus_in
            lines = [bars[j] for j in range(b0 + 4, len(bars), 4)
                     if bars[j] <= self.m["length"] - 0.3 and mus_in + bars[j] - ms <= SHORTS_MAX - 0.5]
            if lines:
                return min(lines, key=lambda e: abs(e - want)) - ms
            return max(10.0, min(song_left, SHORTS_MAX - mus_in))
        if self.win and self.win["end"] is not None:
            return min(self.win["end"] - ms, SHORTS_MAX - mus_in)
        return min(song_left, SHORTS_MAX - mus_in) if self.fmt == "short" else song_left

    def bounds(self, ms, mus_in=0.0, intro="none"):
        """Allowed video length: the music's part plus the time before the music comes in."""
        T = mus_in + self.target(ms, mus_in, intro)
        return T - max(4 * self.period, 1.5), T + 0.05, T

    def grid(self, ms, need):
        key = (round(ms, 3), int(need // 30))
        if key not in self._grids:
            self._grids[key] = M.beat_grid(self.m, ms, (key[1] + 1) * 30 + 30)
        return self._grids[key]

    def time(self, order):
        items = [dict(it) for it in order]
        intro, ms = self.opening(items)
        self.a.intro_res = intro
        T = self.target(ms) + 30
        # the mixed styles pick transitions from the music at each cut, so they need the map
        self.a.mmap = {"s": self.sections, "start": ms} if self.sections else None
        self.a.period = self.period
        total = M.plan(items, self.a, self.grid(ms, T))
        self.last = {"intro": intro, "mus_in": self.a.mus_in, "tease": self.a.tease, "outro": self.a.outro_res,
                     "intro_odds": dict(getattr(self.a, "intro_odds", None) or {}),
                     "outro_odds": dict(getattr(self.a, "outro_odds", None) or {})}
        return total, ms, items


def est_len(it, a, last=False):
    """Rough played length of one clip (before beat snapping), for ranking moves."""
    acts, deaths = it["actions"], it["deaths"]
    if not acts:
        return it["dur"]
    lo, hi = min(acts), max(acts + deaths)
    start = max(0.0, lo - a.lead)
    end = it["dur"] if last else min(it["dur"], hi + a.tail)
    return end - start


# ---------------------------------------------------------------- choosing
def bucket(k):
    return "single" if k <= 1 else "double" if k == 2 else "triple" if k == 3 else "quad+"


GROUP = False   # "group by match": as few matches as possible, each match's shorts played together


def quality(sel):
    """Higher is better: score first (it counts three times, so a higher average beats variety),
    then variety (recordings, kill counts), few death endings. Grouped by match: fewer matches
    is better instead of more recordings. The seeded jitter (v - score) counts once."""
    n = len(sel)
    q = sum(2 * it["score"] + it["v"] for it in sel) / n
    if GROUP:
        q -= 6.0 * (len({it["match"] for it in sel}) - 1)
    else:
        q += 2.0 * min(len({it["rec"] for it in sel}), 4)
    q += 1.5 * len({bucket(it["kills"]) for it in sel})
    q -= 6.0 * max(0, sum(it["death_end"] for it in sel) - max(1, n // 3))
    return q


def _end_key(it):
    return (it.get("match_end") == "victory", it["payoff"], it["v"])


def close_on_match_end(order):
    """A short that ended a match closes the video (a victory before a defeat). Grouped by
    match, that match's whole block moves to the end (its shorts stay in time order)."""
    ends = [it for it in order if it.get("match_end")]
    if not ends or order[-1].get("match_end"):
        return order
    best = max(ends, key=_end_key)
    if GROUP:
        block = [it for it in order if it["match"] == best["match"]]
        rest = [it for it in order if it["match"] != best["match"]]
        block = [it for it in block if it is not best] + [best]
        return rest + block
    return [it for it in order if it is not best] + [best]


def arrange(sel, pins=None, slot=None):
    """Order: hook opener, best payoff as finale (a match-ending short when there is one),
    the middle builds up in a wave."""
    return close_on_match_end(_arrange(sel, pins, slot))


def _arrange(sel, pins=None, slot=None):
    if pins:
        order = list(pins)
        new = sorted([it for it in sel if it not in pins], key=lambda it: -it["v"])
        at = len(order) - 1 if slot is None else max(0, min(slot, len(order)))
        for it in new:
            order.insert(at, it)
            at += 1
        return order
    if GROUP:
        return arrange_grouped(sel)
    if len(sel) <= 2:
        return sorted(sel, key=lambda it: it["v"])
    ends = [it for it in sel if it.get("match_end")]
    finale = max(ends, key=_end_key) if ends else max(sel, key=lambda it: (not it["death_end"], it["payoff"], it["v"]))
    rest = [it for it in sel if it is not finale]
    med = sorted(it["v"] for it in rest)[len(rest) // 2]
    opener = max((it for it in rest if it["v"] >= med), key=lambda it: (it["hook"], it["v"]))
    mid = sorted((it for it in rest if it is not opener), key=lambda it: it["v"])
    h = (len(mid) + 1) // 2
    low, high = mid[:h], mid[h:]
    wave = []
    for i in range(h):
        wave.append(low[i])
        if i < len(high):
            wave.append(high[i])
    # two shorts from the same recording side by side: swap with a later one if possible
    seq = [opener] + wave + [finale]
    for i in range(1, len(seq) - 1):
        if seq[i]["rec"] == seq[i - 1]["rec"]:
            for j in range(i + 1, len(seq) - 1):
                if seq[j]["rec"] != seq[i - 1]["rec"] and (j + 1 >= len(seq) or seq[i]["rec"] != seq[j + 1]["rec"]):
                    seq[i], seq[j] = seq[j], seq[i]
                    break
    return seq


def _when(it):
    """Where a short sits in its recording (source seconds), to play a match in order."""
    meta = it.get("meta") or {}
    segs = meta.get("segments") or []
    t = segs[0].get("start") if segs else meta.get("start")
    return t if isinstance(t, (int, float)) else 0.0


def arrange_grouped(sel):
    """Each match's shorts together and in the order they happened. The second-strongest match
    opens (the hook), the others build up, and the strongest match closes the video."""
    blocks = {}
    for it in sel:
        blocks.setdefault(it["match"], []).append(it)
    ordered = sorted(blocks.values(), key=lambda b: max(x["v"] for x in b) + sum(x["v"] for x in b) / len(b))
    if len(ordered) >= 3:
        ordered = [ordered[-2]] + ordered[:-2] + [ordered[-1]]
    return [it for b in ordered for it in sorted(b, key=_when)]


class Search:
    def __init__(self, cands, timer, a, pins, slot):
        self.c, self.t, self.a, self.pins, self.slot = cands, timer, a, pins, slot
        self.memo = {}

    def key(self, sel):
        return tuple(sorted(id(it) for it in sel))

    def score(self, sel):
        """(miss in seconds, -quality), lower is better; plus timing details."""
        k = self.key(sel)
        if k in self.memo:
            return self.memo[k]
        order = arrange(sel, self.pins, self.slot)
        total, ms, items = self.t.time(order)
        info = dict(self.t.last)
        lo, hi, T = self.t.bounds(ms, info["mus_in"], info["intro"])
        miss = max(0.0, total - hi) + max(0.0, lo - total)
        res = ((round(miss, 2), -quality(sel)),
               {"order": order, "items": items, "total": total, "ms": ms, "lo": lo, "hi": hi, "T": T, **info})
        self.memo[k] = res
        return res

    def greedy(self, rnd):
        sel = list(self.pins or [])
        fresh = [it for it in self.c if it not in sel]
        if GROUP:
            # whole matches first: the best match's shorts, then the next match's, ...
            # (a little randomness in the match order so another seed gives another mix)
            # a match ranks by its best shorts (top 3), with a small plus for having more of them
            by = {}
            for it in fresh:
                by.setdefault(it["match"], []).append(it["v"])
            rank = {m: sum(sorted(v, reverse=True)[:3]) / min(3, len(v)) + 1.5 * min(len(v), 6) for m, v in by.items()}
            jitter = {m: rnd.uniform(0.95, 1.05) for m in rank}
            fresh.sort(key=lambda it: (-rank[it["match"]] * jitter[it["match"]], -it["v"]))
        while True:
            if len(sel) >= 2:
                _, d = self.score(sel)
                if d["total"] >= d["lo"]:
                    return sel
            if fresh and GROUP:
                pick = fresh.pop(0)
            elif fresh:
                top = max(it["v"] for it in fresh)
                w = [math.exp((it["v"] - top) / 8) for it in fresh]
                pick = rnd.choices(fresh, weights=w)[0]
                fresh.remove(pick)
            else:
                return sel
            sel.append(pick)

    def improve(self, sel):
        """Hill-climb over add / remove / swap. Moves are pre-ranked by estimated length and only
        the most promising ones are timed with the real planner."""
        locked = set(id(it) for it in (self.pins or []))
        best, bd = self.score(sel)
        for _ in range(40):
            out = [it for it in self.c if it not in sel]
            calib = bd["total"] - sum(est_len(it, self.a) for it in sel)
            def est(s):
                return sum(est_len(it, self.a) for it in s) + calib
            moves = []
            for it in sel:
                if id(it) not in locked and len(sel) > 2:
                    moves.append([x for x in sel if x is not it])
            free = [it for it in sel if id(it) not in locked]
            for c in out:
                moves.append(sel + [c])
                for it in free:
                    moves.append([c if x is it else x for x in sel])
                for i in range(len(free)):     # two out, one in (drops weak shorts for a stronger one)
                    for j in range(i + 1, len(free)):
                        s = [x for x in sel if x is not free[i] and x is not free[j]] + [c]
                        if len(s) >= 2:
                            moves.append(s)
            lo, hi = bd["lo"], bd["hi"]
            mid = (lo + hi) / 2
            def rough(s):
                e = est(s)
                miss = max(0.0, e - hi) + max(0.0, lo - e)
                # the estimate is a few seconds off (beat snapping), so near misses rank as fits
                return (0 if miss < 3 else round(miss), -quality(s), abs(e - mid))
            moves.sort(key=rough)
            improved = False
            for s in moves[:40]:
                sc, d = self.score(s)
                if sc < best:
                    best, bd, sel, improved = sc, d, s, True
            if not improved:
                break
        return best, bd, sel


def run(args):
    a = M.build_parser().parse_args(["out.mp4", "--style", args.style, "--intro", args.intro,
                                     "--outro", args.outro])
    a.format = args.format
    a.history = M.load_history(args.history) if args.history and "auto" in (args.intro, args.outro) else []
    tmp = tempfile.mkdtemp(prefix="autofill_")
    rows = json.loads(Path(args.clips).read_text(encoding="utf-8")) if args.clips else favorites_of(args.game, args.format)
    excl = {str(Path(p)).lower() for p in args.exclude}
    pin_keys = [str(Path(p)).lower() for p in args.pin]
    rows = [r for r in rows if str(Path(r["path"])).lower() not in excl]
    n_fav = len(rows)
    # a short that already went into a merge (of this format) is never used again, unless pinned
    rows = [r for r in rows if not int(r.get("used") or 0) or str(Path(r["path"])).lower() in pin_keys]
    cands = load_candidates(rows, tmp)
    by_key = {str(it["file"]).lower(): it for it in cands}
    pins = [by_key[k] for k in pin_keys if k in by_key] or None
    if len(cands) < 2:
        if n_fav >= 2:
            return {"ok": False, "error": f"Only {len(cands)} unused favorite{'' if len(cands) == 1 else 's'} left: "
                                          f"the others are already in merged videos. Star more shorts."}
        return {"ok": False, "error": "Star at least 2 shorts of this game as favorites first."}
    rnd = random.Random(args.seed)
    for it in cands:  # a little seeded jitter, so another seed gives another mix
        it["v"] = it["score"] + rnd.uniform(-6, 6)

    minfo, sections = music_map(args.music)
    timer = Timer(a, minfo, sections, args.format, args.length, args.section, args.anchor)

    def solve(pool, starts=3):
        search = Search(pool, timer, a, pins, args.slot)
        best = None
        for r in range(starts):   # a few starts, keep the best
            sel = search.greedy(random.Random((args.seed or 0) * 101 + r))
            if len(sel) < 2:
                sel = sorted(pool, key=lambda it: -it["v"])[:2]
            res = search.improve(sel)
            if best is None or res[0] < best[0]:
                best = res
        return best

    global GROUP
    GROUP = args.grouping == "group" and args.format == "long"
    match_info = None
    if args.format == "short" and args.grouping == "group" and not args.any_match:
        # a Short tells one match: every short in it comes from the same match. Each match with
        # at least 2 favorites is tried; the best fit wins (higher scores break ties),
        # and another seed moves on to the next-best match that fits.
        groups = {}
        for it in cands:
            groups.setdefault(it["match"], []).append(it)
        if pins:
            groups = {pins[0]["match"]: groups.get(pins[0]["match"], [])}
        tried = []
        for key, pool in groups.items():
            if len(pool) < 2:
                continue
            res = solve(pool, starts=2)
            tried.append((res, key, pool))
        if not tried:
            return {"ok": False, "error": "No match has 2 or more favorite shorts. Star more shorts from one match."}
        tried.sort(key=lambda x: x[0][0])
        fitting = [x for x in tried if x[0][0][0] == 0] or tried[:1]
        pick = fitting[((args.seed or 1) - 1) % len(fitting)]
        best, key, pool = pick
        match_info = {"label": pool[0]["match_label"], "favorites": len(pool), "matches_fitting": len(fitting),
                      "matches_tried": len(tried), "index": ((args.seed or 1) - 1) % len(fitting) + 1}
    else:
        best = solve(cands)
    _, d, sel = best
    notes = []
    if d["total"] < d["lo"] - 0.01:
        notes.append(f"Short by {d['lo'] - d['total']:.0f} s: every unused favorite "
                     f"{'of this match' if match_info else 'of this game'} is in. "
                     f"Star more shorts or pick a shorter length.")
    elif d["total"] > d["hi"]:
        notes.append(f"Runs {d['total'] - d['hi']:.1f} s past the music window.")
    order, items = d["order"], d["items"]
    mix = {}
    for it in order:
        mix[bucket(it["kills"])] = mix.get(bucket(it["kills"]), 0) + 1
    clips = []
    for k, (it, pl) in enumerate(zip(order, items)):
        clips.append({"path": str(it["file"]), "file": it["file"].name, "score": round(it["score"]),
                      "used": it["used"], "reused": bool(it["used"]), "kills": it["kills"],
                      "length": round(pl["length"], 2), "starts_at": round(pl["start"], 2),
                      "death_end": it["death_end"],
                      "role": "opener" if k == 0 and len(order) > 2 else "finale" if k == len(order) - 1 and len(order) > 2 else "",
                      "match_end": it.get("match_end")})
    win = timer.win
    smap = None
    if sections:
        smap = {"length": round(sections["length"], 2), "bars": sections["bars"], "energy": sections["energy"],
                "drops": [x["t"] for x in sections["drops"]]}
    return {
        "ok": True, "music": str(args.music), "format": args.format, "style": args.style, "seed": args.seed,
        "target": round(d["T"], 2), "planned": round(d["total"], 2), "lower": round(d["lo"], 2),
        "fits": d["lo"] - 0.01 <= d["total"] <= d["hi"],
        "music_start": round(d["ms"], 3), "music_end": round(d["ms"] + d["total"] - d["mus_in"], 2),
        "intro_odds": {k: round(v, 2) for k, v in (d.get("intro_odds") or {}).items()},
        "outro_odds": {k: round(v, 2) for k, v in (d.get("outro_odds") or {}).items()},
        "intro": d["intro"], "intro_asked": args.intro, "outro": d["outro"], "outro_asked": args.outro, "music_in": round(d["mus_in"], 2),
        "teaser": d["tease"]["item"]["file"].name if d.get("tease") else None,
        "auto_start": round(minfo["start"], 3), "bpm": round(minfo["bpm"], 1),
        "drop": win["drop"] if win and d["intro"] != "cold" else None, "section": args.section if win else 0,
        "custom": bool(win and win.get("custom")),
        "sections": len(timer.windows), "clips": clips, "new": sum(1 for c in clips if not c["reused"]),
        "reused": sum(1 for c in clips if c["reused"]),
        "avg_score": round(sum(c["score"] for c in clips) / len(clips)), "kill_mix": mix,
        "recordings": len({it["rec"] for it in order}), "candidates": len(cands),
        "unused_candidates": sum(1 for it in cands if not it["used"]), "notes": notes, "music_map": smap,
        "match": match_info, "grouping": args.grouping,
        "matches": _match_list(order),
    }


def _match_list(order):
    """The matches in the video, in playing order: [{label, shorts}]."""
    out = []
    for it in order:
        if out and out[-1]["key"] == it["match"]:
            out[-1]["shorts"] += 1
        elif any(m["key"] == it["match"] for m in out):
            next(m for m in out if m["key"] == it["match"])["shorts"] += 1
        else:
            out.append({"key": it["match"], "label": it["match_label"], "shorts": 1})
    return [{"label": m["label"], "shorts": m["shorts"]} for m in out]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--music", required=True)
    ap.add_argument("--game")
    ap.add_argument("--clips")
    ap.add_argument("--format", choices=["short", "long"], default="short")
    ap.add_argument("--length", type=float, default=60.0)
    ap.add_argument("--section", type=int, default=0)
    ap.add_argument("--anchor", type=float, help="short: place the music window yourself; the bar line "
                    "nearest this time (s) lands on the opener's first kill (overrides --section)")
    ap.add_argument("--style", choices=M.STYLES, default="auto")
    ap.add_argument("--intro", choices=M.INTROS, default="none",
                    help="the opening (see merge_highlights.py --intro); timed in, and auto resolved the same way")
    ap.add_argument("--outro", choices=M.OUTROS, default="none", help="the ending (see merge_highlights.py --outro)")
    ap.add_argument("--history", help="folder of merged videos: with auto, recently used openings/endings get "
                                      "less chance (pass the same folder as the merge)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--pin", nargs="*", default=[])
    ap.add_argument("--exclude", nargs="*", default=[])
    ap.add_argument("--slot", type=int)
    ap.add_argument("--any-match", action="store_true", help="short: allow shorts from different matches")
    ap.add_argument("--grouping", choices=["group", "mix"], default="group",
                    help="group: a Short uses one match, a 16:9 video as few matches as possible with each "
                         "match's shorts together in order; mix: best shorts from any match, alternated")
    ap.add_argument("--json")
    ap.add_argument("--map-only", action="store_true", help="only the track's energy map and drops")
    args = ap.parse_args()
    if args.map_only:
        minfo, s = music_map(args.music)
        res = {"ok": True, "bpm": round(minfo["bpm"], 1), "auto_start": round(minfo["start"], 3),
               "music_map": {"length": round(s["length"], 2), "bars": s["bars"], "energy": s["energy"],
                             "drops": [x["t"] for x in s["drops"]]} if s else None}
        text = json.dumps(res)
        Path(args.json).write_text(text, encoding="utf-8") if args.json else print(text)
        return
    if not (args.game or args.clips):
        ap.error("--game or --clips is required")
    args.length = max(15.0, min(SHORTS_MAX, args.length))
    res = run(args)
    text = json.dumps(res, indent=1, ensure_ascii=False)
    if args.json:
        Path(args.json).write_text(text, encoding="utf-8")
    else:
        print(text)
    if res.get("ok"):
        print(f"{len(res['clips'])} shorts, planned {res['planned']:.1f}s of {res['target']:.1f}s "
              f"(music {res['music_start']:.1f}-{res['music_end']:.1f}s), {res['reused']} reused, "
              f"avg score {res['avg_score']}", file=sys.stderr)
    else:
        print(res.get("error"), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
