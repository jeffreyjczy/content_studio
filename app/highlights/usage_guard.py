"""Usage guard: estimate what a highlight run will use BEFORE it starts, and refuse to start
one that wouldn't fit in what is left.

Where the numbers come from
- History: every finished highlight run's log (logs/*.jsonl, Claude Code stream-json) has
  `total_cost_usd` in its result, and `rate_limit_event` lines with the sign-in's 5-hour and
  weekly utilization (0..1). One row per run: game, model family, footage minutes, cost, and
  the utilization change over the run. Cached in usage_history.json by log name.
- Estimate for a recording: cost per footage minute for that game and model family (falling
  back to the model family, then built-in defaults), at the 90th percentile so the guard errs
  on the safe side. For the sign-in, cost is turned into utilization with this account's own
  ratio (utilization change per dollar), learned from its runs.
- What is left:
  * sign-in: the last rate_limit_event seen for the account (a window whose resetsAt has
    passed counts as empty). If that is older than STALE_S, a tiny refresh call (Haiku, one
    reply) gets a fresh one; the user can turn that off (setting guard_refresh).
  * API key: Anthropic doesn't let a normal key read the credit balance, so the app counts its
    own spend this month against the user's monthly budget in THB (guard_budget_thb), and an
    optional "credit left" the user typed (guard_credit_usd, decreased by each run's cost).
"""
import json
import math
import re
import statistics
import subprocess
import threading
import time
from pathlib import Path

from .common import CLAUDE, DATA, FFPROBE, NO_WINDOW, SETTINGS, run, save_settings

LOGS = DATA / "logs"
HIST = DATA / "usage_history.json"
LIMITS = DATA / "usage_limits.json"
PROBES = DATA / "probe_cache.json"
STALE_S = 600                 # refresh the sign-in's usage when the last reading is older
HEADROOM = 0.05               # keep 5 % of a window free
BUDGET_HEADROOM = 0.10        # keep 10 % of the money budget free
P = 0.9                       # estimate percentile
# Built-in defaults until a PC has 3 runs (USD fixed part, USD per footage minute), from the
# developer's first runs on Sonnet: 0.23-0.60 USD for 28-270 min recordings.
DEFAULT_RATE = {"sonnet": (0.22, 0.0012), "opus": (0.60, 0.004), "haiku": (0.03, 0.001), "other": (0.60, 0.004)}
DEFAULT_UTIL_PER_USD = {"five_hour": 0.09, "seven_day": 0.012}   # Team/Pro-like plan, first runs
_lock = threading.Lock()


def default_family():
    """Model family of runs that use Claude Code's default model (non-scripted games). Opus
    unless set otherwise: the safe (more expensive) assumption."""
    return SETTINGS.get("guard_default_family") or "opus"


def _family(model):
    m = (model or "").lower()
    return next((f for f in ("haiku", "sonnet", "opus") if f in m), "other")


def _load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


# ---------------------------------------------------------------- footage length

def footage_minutes(path):
    """Length of a recording in minutes (probe cache, else ffprobe)."""
    key = str(path).lower()
    hit = _load(PROBES, {}).get(key)
    if hit and hit.get("dur"):
        return hit["dur"] / 60
    try:
        r = run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1",
                 str(path)], timeout=30)
        return float(r.stdout.strip()) / 60
    except (ValueError, OSError, subprocess.SubprocessError):
        return None


# ---------------------------------------------------------------- reading run logs

def parse_log(log_path):
    """One finished run's numbers, or None (merge logs, unfinished runs)."""
    model, cost, rec, account, mode = None, None, None, None, None
    first, last = {}, {}
    try:
        with open(log_path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if '"type":"system"' in line and '"model"' in line and not model:
                    m = re.search(r'"model":"([^"]+)"', line)
                    model = m.group(1) if m else None
                    if '"apiKeySource":"ANTHROPIC_API_KEY"' in line:
                        mode = "key"
                elif '"rate_limit_event"' in line:
                    try:
                        info = json.loads(line).get("rate_limit_info") or {}
                    except ValueError:
                        continue
                    for w, d in (info.get("unifiedWindows") or {}).items():
                        if "utilization" in d:
                            first.setdefault(w, (d["utilization"], d.get("resetsAt")))
                            last[w] = (d["utilization"], d.get("resetsAt"))
                elif '"type":"result"' in line:
                    try:
                        cost = json.loads(line).get("total_cost_usd")
                    except ValueError:
                        pass
                if not rec and "mp4" in line:
                    m = re.search(r'([A-Za-z]:(?:\\\\[^"\\\\]+)+?\.mp4)', line)
                    if m:
                        rec = m.group(1).replace("\\\\", "\\")
    except OSError:
        return None
    if cost is None:
        return None
    du = {}
    for w in first:
        a, ra = first[w]
        b, rb = last[w]
        if ra == rb and b >= a:            # same window, no reset during the run
            du[w] = round(b - a, 4)
    return {"model": model, "family": _family(model), "cost": cost, "rec": rec, "du": du,
            "mode": mode or ("signin" if first else "key"), "account": account, "end": last}


def history(refresh=True):
    """All runs as rows, cached by log file name. Adds game/minutes/account from jobs.json."""
    with _lock:
        h = _load(HIST, {"runs": {}})
        if refresh:
            jobs = {}
            for j in _load(DATA / "jobs.json", []):
                if j.get("kind") == "highlight" and j.get("log"):
                    jobs[Path(j["log"]).name] = j
            for log in sorted(LOGS.glob("*.jsonl")):
                if log.name in h["runs"]:
                    continue
                row = parse_log(log)
                if not row:
                    if time.time() - log.stat().st_mtime > 86400:
                        h["runs"][log.name] = None   # never a highlight result: don't re-read
                    continue
                j = jobs.get(log.name) or {}
                rec = j.get("path") or row["rec"]
                row["rec"] = rec
                row["game"] = j.get("game") or (Path(rec).parent.name if rec else None)
                row["minutes"] = footage_minutes(rec) if rec else None
                ai = j.get("ai") or {}
                row["mode"] = ai.get("mode") or row["mode"]
                row["account"] = ai.get("account") or ("default" if row["mode"] == "signin" else None)
                row["at"] = log.stat().st_mtime
                row.pop("end", None)
                h["runs"][log.name] = row
            _save(HIST, h)
        return [r for r in h["runs"].values() if r]


# ---------------------------------------------------------------- estimate

def _quantile(xs, q):
    xs = sorted(xs)
    if not xs:
        return None
    i = (len(xs) - 1) * q
    lo, hi = math.floor(i), math.ceil(i)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


ELASTICITY = 0.3   # cost grows only weakly with length: a 4x longer recording costs about 1.5x


def estimate(path, game=None, model_family="sonnet", rows=None):
    """{usd, usd_p90, minutes, basis} for one recording.
    Most of a run's cost is fixed (reading the run card, planning, rendering, checking), so the
    estimate is the group's typical cost, scaled by (minutes / typical minutes) ** ELASTICITY."""
    rows = history() if rows is None else rows
    minutes = footage_minutes(path) or 60.0
    game = game or Path(path).parent.name
    fam = [r for r in rows if r["family"] == model_family and r.get("cost")]
    for basis, sel in (("game", [r for r in fam if r.get("game") == game]), ("model", fam)):
        if len(sel) < 3:
            continue
        with_min = [r for r in sel if r.get("minutes") and r["minutes"] > 1]
        ref = statistics.median([r["minutes"] for r in with_min]) if with_min else minutes
        # each run's cost normalised to the reference length, so the spread is about the run, not the length
        norm = [r["cost"] * (ref / r["minutes"]) ** ELASTICITY if r.get("minutes") and r["minutes"] > 1 else r["cost"]
                for r in sel]
        scale = (minutes / ref) ** ELASTICITY
        margin = 1.25 if len(sel) < 6 else 1.1          # few runs: wider margin
        return {"usd": statistics.median(norm) * scale, "usd_p90": _quantile(norm, P) * scale * margin,
                "minutes": minutes, "basis": f"{basis}:{len(sel)}"}
    fixed, rate = DEFAULT_RATE.get(model_family, DEFAULT_RATE["other"])
    return {"usd": fixed + rate * minutes, "usd_p90": (fixed + rate * minutes) * 1.6, "minutes": minutes,
            "basis": "default"}


def util_per_usd(account, rows=None):
    """How much of each window one dollar uses on this sign-in account (90th percentile)."""
    rows = history() if rows is None else rows
    out = {}
    for w, default in DEFAULT_UTIL_PER_USD.items():
        sel = [r for r in rows if r.get("mode") == "signin" and (r.get("account") or "default") == account
               and w in (r.get("du") or {}) and r["cost"] > 0.02]
        # readings come in 0.01 steps, so one run's ratio is noisy: use all runs together, plus 30 %
        cost = sum(r["cost"] for r in sel)
        ratio = sum(r["du"][w] for r in sel) / cost * 1.3 if len(sel) >= 3 and cost else None
        out[w] = max(ratio, default * 0.25) if ratio is not None else default
    return out


# ---------------------------------------------------------------- what is left

def _limits():
    return _load(LIMITS, {})


def note_limits(account, info, at=None):
    """Remember a rate_limit_event's windows for an account (called while a run streams)."""
    wins = (info or {}).get("unifiedWindows") or {}
    if not wins:
        return
    with _lock:
        d = _limits()
        d[account or "default"] = {"at": at or time.time(), "windows": wins,
                                   "overage": info.get("isUsingOverage") or info.get("overageStatus") == "allowed"}
        _save(LIMITS, d)


def refresh_limits(account, env):
    """A tiny call (Haiku, one reply) just to read the account's current usage."""
    try:
        p = subprocess.run([CLAUDE, "-p", "--model", "haiku", "--max-turns", "1", "--output-format", "stream-json",
                            "--verbose", "--tools", ""], input="Reply with OK.", capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=90, env=env, creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return False
    got = False
    for line in p.stdout.splitlines():
        if '"rate_limit_event"' in line:
            try:
                note_limits(account, json.loads(line).get("rate_limit_info"))
                got = True
            except ValueError:
                pass
    return got


def current(account, env=None, allow_refresh=True):
    """{five_hour: {used, resets}, seven_day: {...}, at, stale, overage} for a sign-in account."""
    d = _limits().get(account or "default")
    if (not d or time.time() - d["at"] > STALE_S) and allow_refresh and env is not None \
            and SETTINGS.get("guard_refresh", True):
        refresh_limits(account or "default", env)
        d = _limits().get(account or "default")
    if not d:
        return None
    now = time.time()
    out = {"at": d["at"], "stale": now - d["at"] > STALE_S, "overage": bool(d.get("overage"))}
    for w, v in d["windows"].items():
        resets = v.get("resetsAt")
        used = 0.0 if resets and resets < now else float(v.get("utilization") or 0)
        out[w] = {"used": used, "resets": resets}
    return out


def month_spend(rows=None):
    """USD the app spent on the API key this calendar month."""
    rows = history() if rows is None else rows
    t = time.localtime()
    start = time.mktime((t.tm_year, t.tm_mon, 1, 0, 0, 0, 0, 0, -1))
    return sum(r["cost"] for r in rows if r.get("mode") == "key" and (r.get("at") or 0) >= start)


# ---------------------------------------------------------------- the check

def check(items, use, account=None, env=None):
    """items: [{path, game, family}] in queue order. use: "key" | "signin".
    Returns {fits: [paths], blocked: [paths], each: {path: {...}}, reason, resets, state}."""
    rows = history()
    each, fits, blocked = {}, [], []
    rate = SETTINGS.get("thb_per_usd") or 34
    if use == "signin":
        acc = account or "default"
        cur = current(acc, env)
        upd = util_per_usd(acc, rows)
        used = {w: (cur or {}).get(w, {}).get("used", 0.0) for w in upd}
        state = {"windows": {w: (cur or {}).get(w) for w in upd}, "known": cur is not None,
                 "stale": bool(cur and cur["stale"]), "overage": bool(cur and cur["overage"])}
        reason, resets = None, None
        for it in items:
            est = estimate(it["path"], it.get("game"), it.get("family", "sonnet"), rows)
            need = {w: est["usd_p90"] * upd[w] for w in upd}
            ok = all(used[w] + need[w] <= 1 - HEADROOM for w in upd)
            e = {**est, "need": need, "after": {w: used[w] + need[w] for w in upd}}
            each[it["path"]] = e
            if ok or state["overage"]:
                fits.append(it["path"])
                for w in upd:
                    used[w] += need[w]
            else:
                blocked.append(it["path"])
                w_bad = next(w for w in upd if used[w] + need[w] > 1 - HEADROOM)
                if not reason:
                    win = (cur or {}).get(w_bad) or {}
                    resets = win.get("resets")
                    name = "5-hour" if w_bad == "five_hour" else "weekly"
                    now = round(((cur or {}).get(w_bad) or {}).get("used", 0) * 100)
                    after = " on top of the recordings before it" if fits else ""
                    reason = (f"Not enough of your {name} limit left: it's at {now} %, and this recording needs "
                              f"about {max(1, round(need[w_bad] * 100))} % more{after}.")
        return {"use": use, "fits": fits, "blocked": blocked, "each": each, "reason": reason, "resets": resets,
                "state": state}
    # API key: money
    spent = month_spend(rows)
    budget_thb = SETTINGS.get("guard_budget_thb") or 0
    credit = SETTINGS.get("guard_credit_usd")
    left = []
    if budget_thb:
        left.append(("budget", budget_thb / rate * (1 - BUDGET_HEADROOM) - spent))
    if credit is not None:
        left.append(("credit", float(credit) * (1 - BUDGET_HEADROOM)))
    room = min((v for _, v in left), default=None)
    reason = None
    for it in items:
        est = estimate(it["path"], it.get("game"), it.get("family", "sonnet"), rows)
        each[it["path"]] = {**est, "thb_p90": est["usd_p90"] * rate}
        if room is None or est["usd_p90"] <= room:
            fits.append(it["path"])
            if room is not None:
                room -= est["usd_p90"]
        else:
            blocked.append(it["path"])
            if not reason:
                what = min(left, key=lambda x: x[1])[0]
                reason = ("This would go over your monthly AI budget" if what == "budget"
                          else "Your Anthropic credit is too low for this recording") + \
                         f" (about THB {round(est['usd_p90'] * rate)} needed)."
    return {"use": use, "fits": fits, "blocked": blocked, "each": each, "reason": reason, "resets": None,
            "state": {"spent_usd": spent, "budget_thb": budget_thb, "credit_usd": credit}}


def after_run(cost_usd, mode):
    """Lower the typed-in credit by what a key run cost."""
    if mode == "key" and cost_usd and SETTINGS.get("guard_credit_usd") is not None:
        SETTINGS["guard_credit_usd"] = round(max(0.0, float(SETTINGS["guard_credit_usd"]) - cost_usd), 4)
        save_settings(SETTINGS)
