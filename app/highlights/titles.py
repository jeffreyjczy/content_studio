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

from .common import PIPE, game_name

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


# Mood titles that fit any video. {g} is the game's short name. Short-only / long-only lists add to it.
MOOD = [
    "When Every Shot Just Lands", "They Never Had a Chance to React", "My Aim Was Possessed Tonight",
    "Pure {g} Reflexes", "{g} but Every Fight Goes My Way", "Too Clean to Be Real",
    "Don't Blink", "Wait for It", "Did That Just Happen?", "I Wasn't Supposed to Win That",
    "The Lobby Wasn't Ready", "Nobody Saw This Coming", "This Is Why I Play {g}",
    "Locked In", "Fully Locked In", "Crosshair on Autopilot", "Instant Reactions Only",
    "Calm Hands, Loud Results", "Sorry, Not Sorry", "One Look Was Enough", "They Peeked the Wrong Guy",
    "Wrong Angle, Wrong Day", "Peek at Your Own Risk", "The Enemy Team Needs a Break",
    "No Time to Think", "Reaction Time: Yes", "Aim Diff", "Wait, Where Did They Go?",
    "Every Peek Was a Mistake", "Quiet Footsteps, Loud Rounds", "That Was Way Too Fast",
    "Just Another Day in {g}", "I Felt Unstoppable", "Main Character Energy",
    "Built Different Tonight", "Nothing but Headshots", "Don't Let Them Know Your Next Move",
    "Rewind That", "Run It Back", "Watch Till the End", "This Felt Illegal",
    "I Should Not Have Survived That", "Zero Hesitation", "Hands Were Warm Tonight",
    "Every Fight, Same Result", "They Tried. They Really Tried.", "Clean. Every. Time.",
    "Unbothered", "Smooth Like Butter", "The Comeback Nobody Asked For",
    "Speedrunning the Enemy Team", "Somebody Check My Monitor", "Can't Miss Today",
    "Too Fast for the Killfeed", "My Teammates Just Watched", "Their Whole Team Got Deleted",
]
MOOD_SHORT = ["{g} Moment", "POV: You Peeked Me", "Blink and You Miss It", "Watch the Crosshair",
              "This Is Not Luck", "They Had No Idea", "How Did That Work?", "Sound On"]
MOOD_LONG = ["Satisfying {g} Highlights", "Clean {g} Clips to Relax To", "A Session of Clean Aim | {g}",
             "My Best {g} Plays This Week", "{g} Highlights That Hit Different", "No Wasted Bullets | {g} Highlights",
             "Just Vibes and Headshots | {g}", "Sit Back and Watch the Aim | {g}", "{g} Montage: Locked In",
             "Pure Aim, No Talking | {g} Highlights"]


def _norm(t):
    """Lower-case title without a trailing ' | Game' (so 'X | CS2' and 'X' count as the same title)."""
    return re.sub(r"\s*\|[^|]*$", "", t).strip().lower()


def _used_titles(merged):
    """Titles already given to OTHER merged videos (saved thumbnails and YouTube uploads)."""
    used, me = set(), Path(merged).stem.lower() + "."
    folder = Path(merged).parent
    for f in list(folder.glob("*.thumb.json")) + list(folder.glob("*.youtube.json")):
        if f.name.lower().startswith(me) and f.name.lower().count(".") == me.count(".") + 1:
            continue   # this video's own title
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for x in d if isinstance(d, list) else [d]:
            t = isinstance(x, dict) and x.get("title")
            if t:
                used.add(_norm(t))
    return used


def ideas(merged, fmt=None, seed=0, n=8):
    """n recommended titles. seed 0 is the best facts first; each next seed is the next page of a
    longer list (it wraps around after the last page). Titles used on other videos come last."""
    f = facts(merged)
    short = (fmt == "short") if fmt in ("short", "long") else f["short"]
    g, m = game_name(f["game"]), f["multi"]
    aces, fours, threes, twos = m[5], m[4], m[3], m[2]
    mins = int(f["length"] // 60)
    cands = []   # (priority, title)

    def add(p, t):
        t = re.sub(r"\s+", " ", t.replace("{g}", g)).strip()
        if t and len(t) <= MAX_LEN and t not in [c[1] for c in cands]:
            cands.append((p, t))

    if f["burst"]:
        k, span = f["burst"]
        secs = max(1, math.ceil(span))          # "in 6 seconds" for 5.5 s: true, never rounded down
        add(9, f"{k} Kills in {_plural(secs, 'Second')}" if short else f"{k} Kills in {_plural(secs, 'Second')} | {g} Highlights")
        add(5, f"{_num(k)} Down in {_plural(secs, 'Second')}")
        add(4, f"{k} Kills Before They Could Blink" if secs <= 3 else f"{k} Kills, {secs} Seconds, No Panic")
    if aces:
        add(9, f"This {g} Ace Was Disgusting" if short else
            ("The Ace in This Video Is Unreal" if aces == 1 else f"{_num(aces)} Aces in One {g} Video"))
        add(8, "They Never Saw the Ace Coming")
        add(7, "Ace. Nothing Else to Say.")
        add(7, "Five Peeks, Five Mistakes")
        add(6, "The Whole Team Had to Watch")
    if fours:
        add(8, "This 4K Felt Unreal" if short else
            f"{_num(fours)} 4Ks and Counting | {g} Highlights" if fours > 1 else f"One Insane 4K | {g} Highlights")
        add(6, "One Away From the Ace")
        add(6, "So Close to the Ace")
    if aces and fours and not short:
        head = "An Ace" if aces == 1 else f"{_num(aces)} Aces"
        add(9, f"{head} and {_num(fours)} 4K{'s' if fours > 1 else ''} in One Session | {g}")
    if threes:
        add(6, "Triple Kill, No Problem" if short else f"Multi-Kill After Multi-Kill | {g} Highlights")
        if threes >= 2 and not short:
            add(6, f"{_num(threes)} Triple Kills and I'm Not Done")
    if twos >= 3 and not short:
        add(5, "Never Just One")
    if f["clutch"]:
        add(8, "The Clutch Nobody Expected" if short else f"Clutches, Multi-Kills and Clean Aim | {g}")
        add(7, "1vX and Totally Calm")
        add(6, "Last One Alive, Still Winning")
    if f["defuse"]:
        add(7, "Defused It With Zero Time Left" if short else f"Ninja Defuses and Clean Aim | {g}")
        add(6, "Tick Tock, Defused")
        add(5, "They Forgot About the Bomb")
    if f["tap"]:
        add(7, "One Tap. Next.")
        add(6, "One Bullet Was Enough")
        add(5, "Tap, Tap, Gone")
    if f["round_win"]:
        add(5, "Round Over Before It Started")
    if f["agent"]:
        a = f["agent"]
        add(7, f"{a} Diff" if short else f"{a} Diff | {g} Montage")
        add(5, f"Unstoppable {a} | {g} Highlights")
        add(5, f"This Is What {a} Is For")
        add(5, f"{a} Main Things")
        add(4, f"Never Letting Go of {a}")
    if f["map"]:
        mp = f["map"]
        add(6, f"{mp} Was My Playground | {g}")
        add(5, f"Owning {mp}")
        add(5, f"Nobody Leaves {mp} Alive")
        add(4, f"{mp} Belongs to Me")
    if not short and mins >= 1:
        add(8, f"{_plural(mins, 'Minute')} of Satisfying {g} Clips")
        add(6, f"{_plural(mins, 'Minute')} of Clean Aim | {g}")
        add(5, f"{_plural(mins, 'Minute')} of Pure {g} Chaos")
    if not short and f["clips"] >= 5:
        add(6, f"{f['clips']} Plays, Zero Mercy | {g}")
    if not short and f["kills"] >= 10:
        add(7, f"{g} Highlights: {f['kills']} Kills, No Mercy")
        add(5, f"{f['kills']} Kills and Not a Single Wasted Peek")
    add(4, f"Satisfying {g} Moments" if short else f"Satisfying {g} Highlights")
    for t in MOOD + (MOOD_SHORT if short else MOOD_LONG):
        add(3, t)

    used = _used_titles(merged)
    fresh = sorted((c for c in cands if _norm(c[1]) not in used), key=lambda c: -c[0])
    stale = [c for c in cands if _norm(c[1]) in used]
    # page 0: the best facts; after that facts and mood titles mixed, in the same order every time for this video
    first, rest = fresh[:n], fresh[n:]
    random.Random(Path(merged).stem).shuffle(rest)
    order = [t for _, t in first + rest + stale]
    if not order:
        return []
    k = (int(seed) * n) % len(order)
    return list(dict.fromkeys((order + order)[k:k + n]))
