"""Turn valorant_killfeed.py output into a render plan (plan.json for render_clip.py).

Applies the Valorant playbook's cut rules to every kill the detector found, so cuts and
scores are the same every run. Claude only adds what needs eyes: map and agent names
(from one sheet per match), the scoreboard cross-check, and a look at the titles.

Usage:
  python valorant_plan.py <recording> <kills.json> <plan.json>
         [--match "1=Breeze/Viper" --match "2=Sunset/Reyna" ...] [--tap 1753.44=1 ...] [--defuse 12 ...] [--out-dir DIR]

Without --match, titles say "in Match N" instead of agent and map. The script prints the
matches with the time windows where agent select and the end-of-match scoreboard are,
so they can be checked with one contact sheet each.

Cut rules (from games/Valorant.md):
  - one clip per life with kills; kills more than 10 s apart become separate segments
    (hard cuts), waiting in between dropped; never starts before the round goes live
  - start 6 s before the first kill (never before the round goes live), 3 s before
    later segments; segments at least 4 s long
  - the gunfight before a kill is never cut: if the user's shots (ammo counter, fire_check.py)
    start earlier than that, the segment starts PRE_FIRE s before the first shot (at most
    MAX_LEAD s before the kill); a "fire" event marks the first shot for the merger
  - end kill_tail_seconds (settings.json, default 4 s) after the last kill of each group; if the user dies within 5 s of it, end just BEFORE
    the death, so it is never shown (the detected death time minus one keyframe interval
    minus 0.2 s, since the detector sees a death up to one keyframe late); if a round-end banner comes within 5 s while the
    user is alive, the kill won the round: end 2 s after the banner
  - kills after the round-end banner (after a defuse or win) don't change how the round ended;
    the clip runs on in one piece through the defuse/banner to them (+ the kill tail)
  - 3+ kills: the last 2.5 s get "layout": "blur" (ignored by the merger since 2026-12-11: Shorts stay on the crop)
  - kills after the user's death in that round (utility) are skipped: the view is
    spectating by then
Scores: hook/action/payoff from the kill count and outcome (see score()), calibrated to
the scores given by hand on earlier recordings. Multi-kills also score by pace (PACE: the
average gap between kills): instant <= 1.5 s +1 hook +2 action, quick <= 3.5 s +1 action,
steady <= 8 s +0, spread out -1 action. Kills that took only 1-3 bullets (--tap,
checked with tap_check.py) add to the action score and get "One Tap" / "Burst Kill" titles.
Defuses (--defuse ROUND, checked with defuse_check.py on the printed candidates): a kill
clip runs on through the defuse to the round-win banner (payoff 9); a confirmed defuse in a
round without kills becomes a "Ninja Defuse" clip (63).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
from paths import BIN, HIGHLIGHTS_ROOT  # noqa: E402  (ffmpeg folder, found per PC)
from fire_check import fire_starts  # noqa: E402

JOIN_GAP = 10.0       # kills closer than this share a segment
LEAD_SINGLE, LEAD_FIRST, LEAD_LATER = 6.0, 6.0, 3.0   # 6 s: the merger's cold/riser intro keeps up to 6 s (INTRO_LEAD)
# The gunfight before a kill (the user's first shot, from the ammo counter) is kept in full,
# with PRE_FIRE s before the first shot (the peek / the moment the fight starts), user's ask.
PRE_FIRE, MAX_LEAD = 2.0, 15.0
TAIL, DEATH_NEAR = 4.0, 5.0   # TAIL: default for settings.json "kill_tail_seconds"
WIN_NEAR, WIN_TAIL = 5.0, 2.0
DEATH_GAP = 0.2       # end this long before the earliest possible moment of the user's death
# A trade (the death within TRADE_SHOW s of the last kill) shows the death instead and runs on
# DEATH_SHOW s after it, so the death animation plays out instead of cutting off on the kill.
# The detected death time can be up to one keyframe early or late, so one keyframe is added.
TRADE_SHOW, DEATH_SHOW = 3.0, 1.0
MIN_SEG, BLUR_TAIL = 4.0, 2.5
POST_SLACK = 0.5      # a kill seen this long after the round-end banner can still be the one that ended it
DEFUSE_NEAR = 30.0    # a won round whose banner comes this long after the user's last kill may be a defuse
# Multi-kill pace: the average gap between consecutive kills (first to last kill / (n - 1)).
# A double in one spray beats one with a pause in between, and so on for 3K+.
PACE = [(1.5, "instant", 1, 2), (3.5, "quick", 0, 1), (8.0, "steady", 0, 0)]   # (max gap, name, hook+, action+)
PACE_SLOW = ("spread out", 0, -1)
WORD = {1: "Kill", 2: "Double Kill", 3: "Triple Kill", 4: "Quadra Kill", 5: "ACE"}

# Per game. cs2_plan.py runs this planner with the "cs2" profile on cs2_killfeed.py output.
PROFILES = {
    "valorant": {"game": "Valorant", "playbook": "games/Valorant.md", "out_root": str(HIGHLIGHTS_ROOT / "Valorant"),
                 "tags": ["#valorant"], "short": "Valorant", "words": WORD,
                 "utility_window": None,
                 # a full defuse takes 7 s: keep that plus a moment of the approach
                 "defuse_lead": 9.0, "defuse_word": "Spike Defuse"},
    "cs2": {"game": "Counter-Strike 2", "playbook": "games/Counter-Strike 2.md",
            "out_root": str(HIGHLIGHTS_ROOT / "Counter-Strike 2"), "tags": ["#cs2", "#counterstrike2"], "short": "CS2",
            "words": {1: "Kill", 2: "Double Kill", 3: "Triple Kill", 4: "4K", 5: "ACE"},
            # a kill after the user's death is a grenade/molotov kill seen while spectating, so it
            # comes within seconds. Later "same round" kills mean a round banner was missed.
            "utility_window": 15.0,
            # a defuse takes 10 s without a kit (5 s with one)
            "defuse_lead": 12.0, "defuse_word": "Bomb Defuse"},
}
MAP_TAGS = {"dust ii": "#dust2", "dust 2": "#dust2"}


def audio_tracks(src):
    r = subprocess.run([str(BIN / "ffprobe.exe"), "-v", "error", "-select_streams", "a",
                        "-show_entries", "stream=index", "-of", "csv=p=0", src],
                       capture_output=True, text=True)
    return len([x for x in r.stdout.split() if x.strip()])


def pace(kts):
    """(name, hook bonus, action bonus, average gap in s) for a multi-kill, None for one kill."""
    if len(kts) < 2:
        return None
    gap = (max(kts) - min(kts)) / (len(kts) - 1)
    for lim, name, hb, ab in PACE:
        if gap <= lim:
            return name, hb, ab, round(gap, 1)
    return (*PACE_SLOW, round(gap, 1))


def score(n, died, won_after, taps=(), defused=False, kts=()):
    """taps: bullets fired for each kill that took only 1-3 (confirmed with tap_check.py).
    defused: the user defused after the kills (n = 0: a ninja defuse with no kills).
    kts: the kill times; a multi-kill scores higher the faster the kills come (PACE)."""
    if n == 0:
        return 63, {"hook": 5, "action": 5, "payoff": 9}
    hook = {1: 5, 2: 6}.get(n, 7)
    action = {1: 3, 2: 6, 3: 8, 4: 9}.get(n, 10)
    pc = pace(kts) if n >= 2 else None
    if pc:
        hook += pc[1]
        action = max(1, action + pc[2])
    if n == 1 and won_after:
        action = 5                                    # a kill that wins the round
    if taps:
        # single kill: a one-tap +3, a 2-3 bullet burst +2; multi-kill: +1 per tap
        bonus = (3 if min(taps) == 1 else 2) if n == 1 else len(taps)
        action += bonus
    # past the action cap, the extra goes to the hook, so a fast 4K still beats a fast 3K
    hook, action = min(10, hook + max(0, action - 10)), min(10, action)
    if died:
        payoff = 4 if n == 1 else 5
    elif defused:
        payoff = 9                                    # defused with the round on the line
    elif won_after:
        payoff = 8
    else:
        payoff = 6 if n == 1 else 7
    return round((hook + action + payoff) * 10 / 3), {"hook": hook, "action": action, "payoff": payoff}


def main(profile="valorant", doc=None):
    P = PROFILES[profile]
    ap = argparse.ArgumentParser(description=doc or __doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("kills")
    ap.add_argument("out")
    ap.add_argument("--match", action="append", default=[], help='"N=Map/Agent"')
    ap.add_argument("--out-dir")
    ap.add_argument("--tap", action="append", default=[], metavar="KILL_TIME=BULLETS",
                    help="a kill that took only 1-3 bullets (from tap_check.py), e.g. 1753.44=1")
    ap.add_argument("--defuse", action="append", default=[], type=int, metavar="ROUND",
                    help="the user defused in this round (index from the defuse candidates; check with defuse_check.py)")
    ap.add_argument("--no-fire", action="store_true",
                    help="don't read the ammo counter for the start of each gunfight (fixed leads only)")
    a = ap.parse_args()
    fire_cache = Path(a.kills).with_suffix(".fire.json")
    n_fire = 0

    d = json.loads(Path(a.kills).read_text(encoding="utf-8"))
    settings = json.loads((HERE / "settings.json").read_text(encoding="utf-8"))
    always = settings.get("always_hashtags", ["#gaming"])
    # screen time kept after a kill before a cut (between kill groups and at the end)
    tail = float(settings.get("kill_tail_seconds", TAIL))
    rounds = {r["index"]: r for r in d.get("rounds", [])}
    # The user doesn't want to see their own death. The detector sees a death up to one
    # keyframe interval after it happens, so a clip that ends on a death stops DEATH_GAP
    # before the earliest moment it could have happened. Exception: a trade (TRADE_SHOW).
    kf = float(d.get("keyframe_interval", 0.5))
    matches = {m["index"]: m for m in d.get("matches", [])}
    # the last round of each match that ended on screen (VICTORY / DEFEAT seen)
    last_round = {}
    for r in rounds.values():
        mi_ = r.get("match")
        if mi_ in matches and matches[mi_].get("result") in ("victory", "defeat"):
            last_round[mi_] = max(last_round.get(mi_, r["index"]), r["index"])

    def match_end(mi_, ri_):
        """'victory' / 'defeat' when round ri_ ended match mi_, else None."""
        return matches[mi_]["result"] if ri_ is not None and last_round.get(mi_) == ri_ else None

    info = {}
    for m in a.match:
        k, v = m.split("=", 1)
        mp, _, ag = v.partition("/")
        info[int(k)] = {"map": mp.strip() or None, "agent": ag.strip() or None}

    taps = {}
    for x in a.tap:
        k, _, b = x.partition("=")
        b = int(b or 1)
        if not 1 <= b <= 3:
            sys.exit(f"--tap {x}: only kills with 1-3 bullets count as a tap")
        taps[float(k)] = b
    used_taps = set()

    deaths_by_round = {}
    for x in d["deaths"]:
        deaths_by_round.setdefault(x["round"], x["t"])

    def alive_win(ri):
        """The round ended with a banner that isn't a loss, and the user was alive for it."""
        r = rounds.get(ri) or {}
        dt = deaths_by_round.get(ri)
        return r.get("end") is not None and r.get("result") != "lost" and (dt is None or dt > r["end"])
    defuse, used_defuse, last_kill = set(a.defuse), set(), {}

    # merge clusters of the same life: same round, no death between (the detector also
    # splits a life after a 30 s gap)
    clusters = []
    for c in d["clusters"]:
        prev = clusters[-1] if clusters else None
        if (prev and c["round"] is not None and prev["round"] == c["round"]
                and prev["died_at"] is None):
            prev["kill_times"] += c["kill_times"]
            prev["kills"] += c["kills"]
            prev["end"], prev["died_at"] = c["end"], c["died_at"]
        else:
            clusters.append(json.loads(json.dumps(c)))

    clips, skipped, title_count = [], [], {}
    for c in clusters:
        r = rounds.get(c["round"]) or {}
        death = deaths_by_round.get(c["round"])
        kts = sorted(c["kill_times"])
        after = [t for t in kts if death is not None and t > death + 0.01
                 and (P["utility_window"] is None or t - death <= P["utility_window"])]
        kts = [t for t in kts if t not in after]
        for t in after:
            skipped.append({"t": t, "why": "kill after the user's death this round (utility): view is spectating"})
        if not kts:
            continue
        n = len(kts)
        clip_taps = []
        for t in kts:
            near = [k for k in taps if abs(k - t) <= 0.6]
            if near:
                used_taps.add(near[0])
                clip_taps.append(taps[near[0]])
        rend = r.get("end")
        # Kills after the round-end banner (the losers hunted down before the restart, e.g.
        # after a defuse) don't change how the round ended: judge that on the kills before it.
        post = [t for t in kts if rend is not None and t > rend + POST_SLACK]
        pre = [t for t in kts if t not in post]
        died = c["died_at"] is not None and c["died_at"] - kts[-1] <= DEATH_NEAR
        # a death after the banner (in the post-round) doesn't undo the round win
        died_late = died and rend is not None and c["died_at"] > rend
        died_in_round = died and not died_late
        # A round-end banner right after the user's kill, with the user alive, means that
        # kill ended the round, so it was won. This also covers CLUTCH/ACE-type banners,
        # whose result the detector leaves unknown.
        won_after = (not died_in_round and bool(pre) and r.get("result") != "lost" and rend is not None
                     and 0 <= rend - pre[-1] <= WIN_NEAR)
        live = r.get("start", 0.0) or 0.0
        last_kill[c["round"]] = pre[-1] if pre else None
        defused = (c["round"] in defuse and not died_in_round and alive_win(c["round"])
                   and (not pre or rend > pre[-1]))
        if defused:
            used_defuse.add(c["round"])
        # carry: the clip runs on through the round end (defuse / win banner) to the kills after
        # it in one piece, so the cut never skips the defuse between them
        carry = bool(post) and (won_after or defused)
        died = died_in_round            # a post-round death only trims the end (below)

        segs, fires = [], []
        cut = pre if carry else kts
        groups = [[cut[0]]] if cut else []
        for t in cut[1:]:
            (groups[-1].append(t) if t - groups[-1][-1] <= JOIN_GAP else groups.append([t]))
        if not groups:
            # a defuse with no kills before it, then kills after the banner
            segs.append({"start": round(max(rend - P["defuse_lead"] - 1.0, live), 2),
                         "end": round(rend + WIN_TAIL, 2), "label": "defuse"})
        for gi, g in enumerate(groups):
            lead = LEAD_SINGLE if n == 1 else (LEAD_FIRST if gi == 0 else LEAD_LATER)
            fs = None if a.no_fire else fire_starts(a.src, [g[0]], profile, fire_cache)[g[0]]
            if fs is not None:
                fires.append(fs)
                if g[0] - (fs - PRE_FIRE) > lead:
                    lead = min(MAX_LEAD, g[0] - (fs - PRE_FIRE))
                    n_fire += 1
            s, e = g[0] - lead, g[-1] + tail
            if gi == len(groups) - 1:
                if died and c["died_at"] - g[-1] <= TRADE_SHOW:
                    # a trade: show the death and let its animation finish
                    e = c["died_at"] + kf + DEATH_SHOW
                elif died:
                    # never later than the death, never before the kill was seen
                    e = max(c["died_at"] - kf - DEATH_GAP, g[-1])
                elif won_after:
                    e = max(r["end"] + WIN_TAIL, g[-1] + tail)   # alive: the round is over, safe to linger
            s = max(s, live, segs[-1]["end"] if segs else 0.0)
            if e - s < MIN_SEG:
                s = max(e - MIN_SEG, live, segs[-1]["end"] if segs else 0.0)
            if segs and s - segs[-1]["end"] < 3.0:      # nearly touching: one segment
                segs[-1]["end"] = round(e, 2)
                segs[-1]["label"] += f" + {len(g)} kill(s)"
                continue
            segs.append({"start": round(s, 2), "end": round(e, 2),
                         "label": f"{len(g)} kill(s)" + (" + death" if died and gi == len(groups) - 1 else "")})
        if n >= 3 and not carry and segs[-1]["end"] - segs[-1]["start"] >= BLUR_TAIL + 3.5:
            last = segs[-1]
            cut = round(last["end"] - BLUR_TAIL, 2)
            segs[-1] = {"start": last["start"], "end": cut, "label": last["label"]}
            segs.append({"start": cut, "end": last["end"], "label": "multi-kill feed", "layout": "blur"})
        if defused and groups and r["end"] + WIN_TAIL > segs[-1]["end"]:
            # the defuse up to the round-win banner: cut in just before it, or carry on if close
            last, de = segs[-1], round(r["end"] + WIN_TAIL, 2)
            ds = max(r["end"] - P["defuse_lead"], last["end"], live)
            if ds - last["end"] < 3.0 and "layout" not in last:
                last["end"] = de
                last["label"] += " + defuse"
            else:
                segs.append({"start": round(last["end"] if ds - last["end"] < 3.0 else ds, 2),
                             "end": de, "label": "defuse"})
        if carry:
            # on through the kills after the round end; a post-round death is never shown
            pe = round(post[-1] + tail, 2)
            last = segs[-1]
            lab = f" + {len(post)} kill(s) after the round"
            if pe > last["end"]:
                if "layout" in last:
                    segs.append({"start": last["end"], "end": pe, "label": lab[3:]})
                else:
                    last["end"] = pe
                    last["label"] += lab
        if died_late and segs[-1]["end"] > c["died_at"] - kf - DEATH_GAP:
            # killed in the post-round: never shown, end just before it (not before the last kill)
            segs[-1]["end"] = round(max(c["died_at"] - kf - DEATH_GAP, kts[-1], segs[-1]["start"] + 1.0), 2)
        if carry and n >= 3 and segs[-1]["end"] - segs[-1]["start"] >= BLUR_TAIL + 3.5:
            # the kill feed at the very end, after the last kill
            last = segs[-1]
            bc = round(last["end"] - BLUR_TAIL, 2)
            segs[-1] = {"start": last["start"], "end": bc, "label": last["label"]}
            segs.append({"start": bc, "end": last["end"], "label": "multi-kill feed", "layout": "blur"})

        mi = r.get("match")
        mm = info.get(mi, {})
        agent, mp = mm.get("agent"), mm.get("map")
        rnd_in_match = sum(1 for x in rounds.values() if x.get("match") == mi and x["index"] <= c["round"]) \
            if c["round"] else None
        word = P["words"].get(n, "ACE")
        tapword = ("One Tap" if min(clip_taps) == 1 else "Burst Kill") if clip_taps else None
        if defused and not pre:
            base = "Defuse Then " + (tapword or word)
        elif defused:
            base = (tapword or word) + " Then Defuse"
        elif n == 1 and tapword:
            base = ("Round-Winning " + tapword) if won_after else (tapword + " Before Going Down" if died else tapword)
        elif n == 1:
            base = "Round-Winning Kill" if won_after else ("Kill Before Going Down" if died else "Clean Kill")
        else:
            base = word + (" Then Death" if died else "") + (" Round Win" if won_after else "")
        where = f"on {mp}" if mp else (f"in Match {mi}" if mi else "")
        title = " ".join(x for x in (agent, base, where) if x)
        title_count[title] = title_count.get(title, 0) + 1
        if title_count[title] > 1:
            title = f"{title} {title_count[title]}"
        sc, parts = score(n, died, won_after, clip_taps, defused, kts)
        pc = pace(kts)
        if defused and not pre:
            hook = f"DEFUSES / THEN {(tapword or word).upper()}"
        elif defused:
            hook = f"{(tapword or word).upper()} / THEN DEFUSES"
        elif n == 1 and tapword:
            hook = tapword.upper() + (" / WINS THE ROUND" if won_after else (" / THEN DOWN" if died else ""))
        elif n == 1:
            hook = "THE ROUND-WINNING KILL" if won_after else ("ONE KILL / THEN DOWN" if died else "ONE CLEAN KILL")
        else:
            hook = f"{word.upper()} / " + ("WINS THE ROUND" if won_after else ("THEN GOES DOWN" if died else "ONE ROUND"))
        if not clip_taps:
            tapnote = ""
        elif n == 1:
            tapnote = " with a one-tap" if clip_taps[0] == 1 else f" with a {clip_taps[0]}-bullet burst"
        else:
            tapnote = f" ({len(clip_taps)} of them with only 1-3 bullets)"
        who = f"Playing {agent}" if agent else "In this round"
        story = (f"{who}{' on ' + mp if mp else ''}, the user gets {n} kill{'s' if n > 1 else ''}"
                 f"{' in round ' + str(rnd_in_match) if rnd_in_match else ''}"
                 f"{tapnote}"
                 f"{', then goes down' if died else ''}"
                 f"{', then defuses to win the round' if defused else (' and the round is won' if won_after else '')}"
                 f"{(', ' + str(len(post)) + ' of them after the round is over') if carry else ''}.")
        tags = P["tags"] + [t for t in always if t not in P["tags"]]
        if clip_taps:
            tags.append("#onetap" if min(clip_taps) == 1 else "#tap")
        if defused:
            tags.append("#defuse")
        tags += [MAP_TAGS.get(x.lower(), f"#{x.lower().replace(' ', '')}") for x in (agent, mp) if x]
        events = [{"t": round(t - 0.3, 2), "type": "kill"} for t in kts]
        # first shot of each gunfight, when it's inside the clip (the merger keeps it when trimming)
        events += [{"t": round(f, 2), "type": "fire"} for f in fires
                   if any(sg["start"] <= f <= sg["end"] for sg in segs)]
        if died:
            # the clip stops just before the death (or, in a trade, just after its animation):
            # mark its last moment, so the merger keeps it to the end and fades to black after it
            events.append({"t": round(segs[-1]["end"] - 0.05, 2), "type": "death"})
        if defused:
            events.append({"t": round(r["end"] - 0.5, 2), "type": "action"})
        clips.append({
            "title": title, "type": "moment", "score": sc, "score_parts": parts,
            "hook": hook, "story": story,
            "youtube": {"title": f"{title} | {P['short']}"[:70],
                        "description": f"{word if n > 1 else 'A kill'}{' as ' + agent if agent else ''}"
                                       f"{' on ' + mp if mp else ''} in a {P['game']} match.",
                        "hashtags": tags[:6]},
            "segments": segs, "events": events,
            "why": f"Detector: {n} kill(s), {'died' if died else 'survived'}"
                   f"{', defused' if defused else ''}{', round won' if won_after else ''}"
                   f"{'; tap(s): ' + ', '.join(map(str, clip_taps)) + ' bullet(s)' if clip_taps else ''}"
                   f"{f'; pace: {pc[0]} ({pc[3]} s between kills)' if pc else ''}"
                   f"; match {mi}, round {rnd_in_match}.",
            "match": mi, "round": c["round"], "match_end": match_end(mi, c["round"]),
        })

    # ninja defuses: confirmed defuses in rounds where the user has no kill clip
    for ri in sorted(defuse - used_defuse):
        r = rounds.get(ri)
        if not r or not alive_win(ri) or ri in last_kill:
            continue
        used_defuse.add(ri)
        mi = r.get("match")
        mm = info.get(mi, {})
        agent, mp = mm.get("agent"), mm.get("map")
        rnd_in_match = sum(1 for x in rounds.values() if x.get("match") == mi and x["index"] <= ri)
        where = f"on {mp}" if mp else (f"in Match {mi}" if mi else "")
        title = " ".join(x for x in (agent, "Ninja Defuse", where) if x)
        title_count[title] = title_count.get(title, 0) + 1
        if title_count[title] > 1:
            title = f"{title} {title_count[title]}"
        sc, parts = score(0, False, True, (), True)
        tags = P["tags"] + [t for t in always if t not in P["tags"]] + ["#defuse", "#ninjadefuse"]
        tags += [MAP_TAGS.get(x.lower(), f"#{x.lower().replace(' ', '')}") for x in (agent, mp) if x]
        who = f"Playing {agent}" if agent else "In this round"
        clips.append({
            "title": title, "type": "moment", "score": sc, "score_parts": parts,
            "hook": "NINJA DEFUSE", "story": f"{who}{' on ' + mp if mp else ''}, the user defuses to win"
                                             f" round {rnd_in_match}.",
            "youtube": {"title": f"{title} | {P['short']}"[:70],
                        "description": f"A {P['defuse_word'].lower()}{' as ' + agent if agent else ''}"
                                       f"{' on ' + mp if mp else ''} in a {P['game']} match.",
                        "hashtags": tags[:6]},
            "segments": [{"start": round(max(r["end"] - P["defuse_lead"] - 1.0, r.get("start") or 0.0), 2),
                          "end": round(r["end"] + WIN_TAIL, 2), "label": "defuse"}],
            "events": [{"t": round(r["end"] - 0.5, 2), "type": "action"}],
            "why": f"Defuse confirmed with defuse_check.py; no kills; match {mi}, round {rnd_in_match}.",
            "match": mi, "round": ri, "match_end": match_end(mi, ri),
        })
    unused_defuse = sorted(defuse - used_defuse)

    # possible defuses for defuse_check.py: won rounds the user was alive for, except when a
    # kill ended the round (that clip already runs to the banner)
    candidates = []
    for ri, r in sorted(rounds.items()):
        if not alive_win(ri) or ri in defuse:
            continue
        lk = last_kill.get(ri)
        if lk is not None and r["end"] - lk <= WIN_NEAR:
            continue
        candidates.append({"round": ri, "end": r["end"], "match": r.get("match"),
                           "round_in_match": sum(1 for x in rounds.values()
                                                 if x.get("match") == r.get("match") and x["index"] <= ri),
                           "last_kill": lk,
                           "kind": "no kills" if lk is None else ("after kills" if r["end"] - lk <= DEFUSE_NEAR
                                                                   else "kills long before")})

    timeline = []
    for m in matches.values():
        mm = info.get(m["index"], {})
        label = f"match {m['index']}" + (f" ({mm.get('map')}, {mm.get('agent')})" if mm else "")
        timeline.append({"phase": label, "start": m["start"], "end": m["end"],
                         "result": m["result"], "rounds_won_lost": f"{m['won']}-{m['lost']}",
                         "detector_kd": f"{m['kills']}/{m['deaths']}"})
    # Time windows the agent checks with one sheet each (prep.py makes the sheets from
    # plan.json): the map / agent before a match and the end screens after it.
    windows, notes = [], {}
    for m in matches.values():
        rs = [r for r in d["rounds"] if r.get("match") == m["index"]]
        mi = m["index"]
        if profile == "cs2":
            if mi not in info and rs:
                windows.append({"match": mi, "kind": "map", "start": round(max(0, rs[0]["end"] - 60)),
                                "end": round(rs[0]["end"]), "every": 10,
                                "what": "minimap callouts; a Tab scoreboard says 'Competitive | <map>'"})
            if m["end"] and m["result"]:
                windows.append({"match": mi, "kind": "end", "start": round(m["end"] + 2),
                                "end": round(m["end"] + 50), "every": 3,
                                "what": "player cards with K-D-A, scoreboard"})
            continue
        first_buy = rs[0]["buy_start"] if rs else m["start"]
        if mi not in info:
            if first_buy < 30:
                notes[mi] = ("recording starts in this match: agent select isn't recorded; read the agent"
                             " from the ability icons / first sheet, or leave it unnamed")
            else:
                windows.append({"match": mi, "kind": "agent", "start": round(max(0, first_buy - 150)),
                                "end": round(first_buy), "every": 10, "what": "agent select / map card"})
        if m["end"] and m["result"]:
            windows.append({"match": mi, "kind": "end", "start": round(m["end"]), "end": round(m["end"] + 48),
                            "every": 3, "what": "MVP card, scoreboard"})

    stem = Path(a.src).stem
    plan = {"source": a.src, "game": P["game"], "playbook": P["playbook"],
            "out_dir": a.out_dir or str(Path(P["out_root"]) / stem),
            "mic_track": 1 if audio_tracks(a.src) >= 2 else None,
            "timeline": timeline, "skipped_kills": skipped, "check_windows": windows,
            "defuse_lead": P["defuse_lead"], "defuse_candidates": candidates, "clips": clips}
    Path(a.out).write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")

    print(f"{len(clips)} clips, {sum(e['type'] == 'kill' for c in clips for e in c['events'])} kills"
          f" in clips, {len(skipped)} skipped; mic track: {plan['mic_track']}; out_dir: {plan['out_dir']}")
    if not a.no_fire:
        print(f"gunfights: {n_fire} segment(s) start earlier to show the whole fight (ammo counter)")
    for m in matches.values():
        end = f"{m['end']:.0f}s" if m["end"] is not None else "? (recording ends or match left)"
        unk = m.get("unknown", m["rounds"] - m["won"] - m["lost"])
        print(f"match {m['index']}: {m['start']:.0f}s-{end} {m['result'] or m.get('result_hint') or 'no result'}"
              f", rounds won-lost {m['won']}-{m['lost']}" + (f" (+{unk} unknown)" if unk else "")
              + f", detector K/D/A {m['kills']}/{m['deaths']}" + (f"/{m['assists']}" if "assists" in m else ""))
        if m["index"] in notes:
            print("   " + notes[m["index"]])
        for w in windows:
            if w["match"] == m["index"]:
                print(f"   {w['kind']} ({w['what']}): sheet --start {w['start']} --end {w['end']} --every {w['every']}")
    for c in sorted(clips, key=lambda c: -c["score"]):
        ln = sum(s["end"] - s["start"] for s in c["segments"])
        print(f"  {c['score']:3d}  {ln:5.1f}s  {len(c['segments'])} seg  {c['title']}")
    for s in skipped:
        print(f"  skipped kill at {s['t']}: {s['why']}")
    if candidates:
        print(f"  {len(candidates)} possible defuse(s) not passed with --defuse (won rounds the user survived):"
              " " + ", ".join(f"R{c['round']}" for c in candidates)
              + f' (prep.py shows them; or python defuse_check.py "{a.src}" "{a.out}" <out_dir>)')
    for ri in unused_defuse:
        print(f"  WARNING: --defuse {ri} was not used: in that round the user died, the round wasn't won,"
              " or no round-end banner was seen")
    for k in sorted(set(taps) - used_taps):
        print(f"  WARNING: --tap {k} matches no kill in a clip (use the kill time tap_check.py printed)")


if __name__ == "__main__":
    sys.exit(main())
