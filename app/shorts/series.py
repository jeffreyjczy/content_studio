"""Series: shorts whose stories continue from one episode to the next.

A series has a name, a kind (fact or fiction), a one-line logline and a bible: a markdown file
(<output>\\<Channel>\\_series\\<slug>\\SERIES.md) with the characters, the world, the look and the episode
plan. The agent reads it before every episode and adds continuity notes (what each episode established) at
the bottom, so the next episode picks up where the last one ended. Episodes are ordinary titles with
"series" (the id) and "episode" (1, 2, …) set. Stored in %LOCALAPPDATA%\\ContentStudio\\shorts\\series.json.
"""
import threading
import time
import uuid
from pathlib import Path

from .common import DATA, channel, kind_ids, kind_of, read_json, slugify, write_json

FILE = DATA / "series.json"
_lock = threading.RLock()


def _load():
    return read_json(FILE, []) or []


def _save(items):
    write_json(FILE, items, indent=1)


def all_series(cid=None):
    with _lock:
        return [s for s in _load() if not cid or s.get("channel") == cid]


def get(sid):
    if not sid:
        return None
    with _lock:
        return next((s for s in _load() if s["id"] == sid), None)


def create(name, kind=None, logline="", bible="", episodes=None, cid=None):
    """Makes the series and its SERIES.md. episodes: [{title, hook, notes}] for the bible's episode plan."""
    name = " ".join(str(name or "").split())[:60]
    if not name:
        raise ValueError("Give the series a name.")
    ch = channel(cid)
    with _lock:
        items = _load()
        if any(s["name"].lower() == name.lower() and s.get("channel") == ch["id"] for s in items):
            raise ValueError("There is already a series with that name.")
        base = Path(ch["out"]) / "_series"
        slug, d, n = slugify(name), None, 2
        d = base / slug
        while d.exists():
            d, n = base / f"{slug}-{n}", n + 1
        d.mkdir(parents=True, exist_ok=True)
        plan = "\n".join(f"{i}. **{e.get('title', '')}**: {e.get('notes') or e.get('hook') or ''}"
                         for i, e in enumerate(episodes or [], 1))
        (d / "SERIES.md").write_text(
            f"# {name}\n\n*{kind_of(ch['id'], kind)['label']} series on {ch.get('name')}.* {logline}\n\n"
            f"{(bible or '').strip() or '## Bible\n(Characters, world, look and rules: written by the first episode.)'}\n\n"
            f"## Episode plan\n{plan or '(added as episodes are made)'}\n\n"
            "## Continuity notes\n(The agent adds what each episode established: names, facts, visuals, open threads.)\n",
            encoding="utf-8")
        s = {"id": uuid.uuid4().hex[:10], "channel": ch["id"], "name": name, "kind": kind if kind in kind_ids(ch["id"]) else kind_ids(ch["id"])[-1],
             "logline": " ".join(str(logline or "").split())[:300], "dir": str(d), "created": time.time()}
        items.append(s)
        _save(items)
        return s


def bible_file(s):
    return Path(s["dir"]) / "SERIES.md" if s else None
