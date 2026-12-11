"""Which coding problems a channel has already made, so ideas never repeat one.

The log lives in DATA\\done\\<channel>.json and is kept even when titles are deleted from the list.
A problem is identified by site + number ("leetcode:53"), read from the title ("LeetCode ข้อ 53: ...")
or the notes ("LeetCode 53. Maximum Subarray (Medium): ..."). Problems without a number are matched by name.
"""
import re
import threading
import time

from .common import DATA, read_json, write_json

_lock = threading.Lock()
SITES = {"leetcode": "LeetCode", "codeforces": "Codeforces", "hackerrank": "HackerRank", "atcoder": "AtCoder",
         "codechef": "CodeChef", "geeksforgeeks": "GeeksforGeeks", "interviewbit": "InterviewBit",
         "codesignal": "CodeSignal", "exercism": "Exercism", "project euler": "Project Euler", "neetcode": "NeetCode"}
_SITE = "|".join(re.escape(s) for s in sorted(SITES, key=len, reverse=True))
_NUM = re.compile(rf"(?<![A-Za-z])({_SITE})\s*(?:ข้อ(?:ที่)?|#|no\.?|problem)?\s*([0-9]+[A-Za-z]?[0-9]*)(?![0-9])", re.I)
_NAME = re.compile(rf"(?<![A-Za-z])({_SITE})\s*(?:[0-9]+[A-Za-z]?[0-9]*)?\s*[.:]?\s*([^():]+?)\s*\((?:easy|medium|hard)", re.I)


def _path(cid):
    return DATA / "done" / f"{cid}.json"


def _norm(s):
    return re.sub(r"[^a-z0-9ก-๙]+", " ", str(s or "").lower()).strip()


def identify(title="", notes=""):
    """-> {key, site, num, name} or None. The number wins; otherwise site + problem name."""
    text = f"{title}\n{notes}"
    m = _NUM.search(text)
    n = _NAME.search(notes or "") or _NAME.search(text)
    name = n.group(2).strip(" .-") if n else ""
    if m:
        site = SITES[m.group(1).lower()]
        return {"key": f"{site.lower()}:{m.group(2).lower()}", "site": site, "num": m.group(2), "name": name}
    if n and name:
        site = SITES[n.group(1).lower()]
        return {"key": f"{site.lower()}:{_norm(name)}", "site": site, "num": "", "name": name}
    return None


def all_done(cid):
    return read_json(_path(cid), []) or []


def is_done(cid, title="", notes=""):
    """The log entry if this problem (by key or by name) was made before, else None."""
    p = identify(title, notes)
    if not p:
        return None
    nm = _norm(p["name"])
    for e in all_done(cid):
        if e["key"] == p["key"] or (nm and nm in [_norm(x) for x in e.get("names", [])]):
            return e
    return None


def mark(t, status, url=None, extra_names=()):
    """Record that title t's problem was made ('made') or published ('uploaded'). Never downgrades."""
    p = identify(t.get("title", ""), t.get("notes", ""))
    if not p:
        return None
    cid = t.get("channel")
    with _lock:
        log = all_done(cid)
        e = next((x for x in log if x["key"] == p["key"]), None)
        if not e:
            e = {"key": p["key"], "site": p["site"], "num": p["num"], "names": [], "titles": [], "status": status,
                 "first_made": time.strftime("%Y-%m-%d")}
            log.append(e)
        for nm in [p["name"], *extra_names]:
            if nm and nm not in e["names"]:
                e["names"].append(nm)
        if t.get("title") and t["title"] not in e["titles"]:
            e["titles"].append(t["title"])
        if status == "uploaded" or e.get("status") != "uploaded":
            e["status"] = status
        if url:
            e["url"] = url
        e["tid"] = t.get("id")
        write_json(_path(cid), log)
        return e


def prompt_list(cid):
    """Lines for the ideas prompt."""
    out = []
    for e in all_done(cid):
        num = f" {e['num']}" if e.get("num") else ""
        out.append(f"- {e['site']}{num}. {' / '.join(e.get('names') or []) or '(no name)'} ({e.get('status')})")
    return out
