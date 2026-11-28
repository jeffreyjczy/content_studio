"""Recommended YouTube titles for a merged video, built from what is actually in it.

No Claude: the facts come from the merge's edit plan (<name>.json) and each short's clips.json
(kill events, score, title). Titles follow the channel rules the thumbnail prompt used:
about the plays and how they feel, never weapons or skins, no emoji or hashtags, numbers only
when they are exact, at most 70 characters.
"""
import json
import math
import random
import re
import sys
from pathlib import Path

from common import PIPE, game_name

sys.path.insert(0, str(PIPE))
import merge_highlights as M  # noqa: E402

MAPS = ["Ascent", "Bind", "Breeze", "Fracture", "Haven", "Icebox", "Lotus", "Pearl", "Split", "Sunset", "Abyss",
        "Corrode", "Dust II", "Mirage", "Inferno", "Nuke", "Ancient", "Anubis", "Vertigo", "Overpass", "Train"]
AGENTS = ["Jett", "Reyna", "Raze", "Phoenix", "Neon", "Yoru", "Iso", "Viper", "Sage", "Sova", "Omen", "Brimstone",
          "Killjoy", "Cypher", "Chamber", "Skye", "Breach", "KAY/O", "Fade", "Gekko", "Harbor", "Astra",
          "Deadlock", "Clove", "Vyse", "Tejo", "Waylay"]
MAX_LEN = 70


def facts(merged):
    """What the merged video contains: game, kills, multi-kills, fastest burst, maps, agents, ..."""
    side = json.loads(Path(merged).with_suffix(".json").read_text(encoding="utf-8"))
    length = float(side.get("length") or 0)
    clips, games = [], {}
    for c in side.get("clips", []):
        f = Path(c.get("file", ""))
        meta, data = M.sibling_meta(f)
        meta = meta or {}
        # kills that are still in the video after the merge trimmed the short (clip time)
        lo, hi = float(c.get("in", 0)) - 0.01, float(c.get("out", 1e9)) + 0.01
        ev = sorted(t for t in (c.get("actions") or []) if lo <= t <= hi)
        kills = len(ev)
        yt = meta.get("youtube") or {}
        text = " ".join(str(x) for x in (f.stem, yt.get("title"), meta.get("title"), meta.get("story")) if x)
        g = (data or {}).get("game") or (f.parent.parent.name if f.parent.parent.name != "Highlights" else "")
        if g:
            games[g] = games.get(g, 0) + 1
        clips.append({"kills": kills, "times": ev, "text": text, "score": meta.get("score") or 0})
    game = max(games, key=games.get) if games else "Gameplay"
    burst = None   # the most kills in the shortest time inside one short
    for c in clips:
        t = c["times"]
        for k in range(min(5, len(t)), 1, -1):
            span = min(t[i + k - 1] - t[i] for i in range(len(t) - k + 1))
            if span <= 8 and (burst is None or k > burst[0] or (k == burst[0] and span < burst[1])):
                burst = (k, span)
                break
    def share(names):
        found = {}
        for c in clips:
            for n in names:
                if re.search(r"\b" + re.escape(n) + r"\b", c["text"], re.I):
                    found[n] = found.get(n, 0) + 1
                    break
        if not found:
            return None, 0
        n = max(found, key=found.get)
        return n, found[n] / max(1, len(clips))
    low = " ".join(c["text"].lower() for c in clips)
    agent, agent_share = share(AGENTS)
    mp, map_share = share(MAPS)
    return {
        "game": game, "length": length, "short": "short" in str(side.get("out", "")).lower() or length <= 180,
        "clips": len(clips), "kills": sum(c["kills"] for c in clips),
        "multi": {k: sum(1 for c in clips if (c["kills"] >= 5 if k == 5 else c["kills"] == k)) for k in (5, 4, 3, 2)},
        "burst": burst, "agent": agent if agent_share >= 0.5 else None, "map": mp if map_share >= 0.5 else None,
        "clutch": "clutch" in low, "defuse": "defuse" in low, "tap": "one tap" in low or "one-tap" in low,
        "round_win": "round win" in low or "round-winning" in low,
    }


WORDS = ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"]


def _num(n):
    return WORDS[n] if 0 <= n < len(WORDS) else str(n)


def _plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else ("es" if word.endswith("h") else "s"))


def ideas(merged, fmt=None, seed=0, n=6):
    """Up to n recommended titles, best first; another seed gives other picks."""
    f = facts(merged)
    short = (fmt == "short") if fmt in ("short", "long") else f["short"]
    g, m = game_name(f["game"]), f["multi"]
    aces, fours, threes = m[5], m[4], m[3]
    mins = int(f["length"] // 60)
    cands = []   # (priority, title)

    def add(p, t):
        t = re.sub(r"\s+", " ", t).strip()
        if t and len(t) <= MAX_LEN and t not in [c[1] for c in cands]:
            cands.append((p, t))

    if f["burst"]:
        k, span = f["burst"]
        secs = max(1, math.ceil(span))          # "in 6 seconds" for 5.5 s: true, never rounded down
        if short:
            add(9, f"{k} Kills in {_plural(secs, 'Second')}")
        else:
            add(7, f"{k} Kills in {_plural(secs, 'Second')} | {g} Highlights")
    if aces:
        add(9, f"This {g} Ace Was Disgusting" if short else
            ("The Ace in This Video Is Unreal" if aces == 1 else f"{_num(aces)} Aces in One {g} Video"))
        add(8, "They Never Saw the Ace Coming")
    if fours:
        add(8, "This 4K Felt Unreal" if short else
            f"{_num(fours)} 4Ks and Counting | {g} Highlights" if fours > 1 else f"One Insane 4K | {g} Highlights")
    if aces and fours and not short:
        head = "An Ace" if aces == 1 else f"{_num(aces)} Aces"
        add(9, f"{head} and {_num(fours)} 4K{'s' if fours > 1 else ''} in One Session | {g}")
    if threes >= 3 and not short:
        add(6, f"Multi-Kill After Multi-Kill | {g} Highlights")
    if f["clutch"]:
        add(8, "The Clutch Nobody Expected" if short else f"Clutches, Multi-Kills and Clean Aim | {g}")
    if f["defuse"]:
        add(7, "Defused It With Zero Time Left" if short else f"Ninja Defuses and Clean Aim | {g}")
    if f["tap"]:
        add(7, "One Tap. Next.")
    if f["agent"]:
        add(7, f"{f['agent']} Diff" if short else f"{f['agent']} Diff | {g} Montage")
        add(5, f"Unstoppable {f['agent']} | {g} Highlights")
    if f["map"]:
        add(6, f"{f['map']} Was My Playground | {g}")
    if not short and mins >= 1:
        add(8, f"{_plural(mins, 'Minute')} of Satisfying {g} Clips")
    if not short and f["kills"] >= 10:
        add(7, f"{g} Highlights: {f['kills']} Kills, No Mercy")
    # mood titles that fit any video
    for p, t in ((6, "When Every Shot Just Lands"), (6, "They Never Had a Chance to React"),
                 (5, "My Aim Was Possessed Tonight"), (5, f"Pure {g} Reflexes"),
                 (5, f"{g} but Every Fight Goes My Way"), (4, "Too Clean to Be Real"),
                 (4, f"Satisfying {g} Moments" if short else f"Satisfying {g} Highlights")):
        add(p, t)
    cands.sort(key=lambda c: -c[0])
    if seed:
        rnd = random.Random(seed)
        top, rest = cands[:2], cands[2:]
        rnd.shuffle(rest)
        cands = top[:1] + rest
    return [t for _, t in cands[:n]]
