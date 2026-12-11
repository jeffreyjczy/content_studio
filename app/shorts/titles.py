"""The title list: every short starts as a title (typed by the user or suggested by Claude).

Stored in %LOCALAPPDATA%\\ContentStudio\\shorts\\titles.json. A title's folder (once made) holds everything
the agent produced: script.md, voice.wav, final\\<name>.mp4, thumbnail.png, meta.json, report.md.
Status: idea -> (queued / making: shown from the job) -> ready -> uploaded; or failed.
"""
import threading
import time
import uuid
from pathlib import Path

from . import problems
from .common import DATA, channel, kind_ids, read_json, slugify, write_json

FILE = DATA / "titles.json"
_lock = threading.RLock()


def _load():
    return read_json(FILE, []) or []


def _save(items):
    write_json(FILE, items, indent=1)


def short_files(folder):
    """What a made short has on disk: {video, thumbnail, meta, script, sources, report}."""
    f = Path(folder) if folder else None
    if not f or not f.exists():
        return {}
    vids = sorted((f / "final").glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True) if (f / "final").exists() else []
    out = {"video": str(vids[0]) if vids else None}
    for k, name in (("thumbnail", "thumbnail.png"), ("meta", "meta.json"), ("script", "script.md"),
                    ("sources", "sources.md"), ("report", "report.md"), ("voice", "voice.wav")):
        out[k] = str(f / name) if (f / name).exists() else None
    return out


def _view(t):
    """A title with what's on disk filled in (for the UI)."""
    d = dict(t)
    files = short_files(t.get("folder"))
    d["files"] = files
    if files.get("meta"):
        d["meta"] = read_json(files["meta"], {}) or {}
    if t.get("folder") and (Path(t["folder"]) / "check.json").exists():
        d["check"] = read_json(Path(t["folder"]) / "check.json", {}) or {}
    if files.get("video"):
        try:
            d["video_size"] = Path(files["video"]).stat().st_size
            d["video_mtime"] = Path(files["video"]).stat().st_mtime
        except OSError:
            pass
    if files.get("thumbnail"):
        try:   # the card image is cached by this stamp: a re-rendered cover must show at once
            d["thumb_mtime"] = Path(files["thumbnail"]).stat().st_mtime
        except OSError:
            pass
    if d.get("status") in ("ready", "uploaded") and not files.get("video"):
        d["status"] = "missing"
    return d


def all_titles(cid=None):
    with _lock:
        return [_view(t) for t in _load() if not cid or t.get("channel") == cid]


def get(tid):
    with _lock:
        t = next((x for x in _load() if x["id"] == tid), None)
        return _view(t) if t else None


def _clean(text, n):
    return " ".join(str(text or "").split())[:n]


def add(title, kind="fact", notes="", source="user", hook="", cid=None, series=None, episode=None, top=True, inspiration=None):
    title = _clean(title, 100)
    if not title:
        raise ValueError("Type a title first.")
    if "<" in title or ">" in title:
        raise ValueError("YouTube doesn't allow < or > in titles.")
    with _lock:
        items = _load()
        ch = cid or channel()["id"]
        kinds = kind_ids(ch)
        if any(x["title"].lower() == title.lower() and x.get("channel") == ch for x in items):
            raise ValueError("That title is already on the list.")
        t = {"id": uuid.uuid4().hex[:10], "channel": ch, "title": title,
             "kind": kind if kind in kinds else kinds[0], "notes": str(notes or "")[:2000], "hook": _clean(hook, 300),
             "source": source, "status": "idea", "folder": None, "created": time.time(), "platforms": {}}
        if series:
            t["series"], t["episode"] = series, int(episode or 1)
        if isinstance(inspiration, dict) and str(inspiration.get("url") or "").startswith(("http://", "https://")):
            t["inspiration"] = {"url": str(inspiration["url"])[:500], "title": _clean(inspiration.get("title"), 200),
                                "site": _clean(inspiration.get("site"), 80)}
        if top:
            items.insert(0, t)
        else:
            items.append(t)
        _save(items)
        return t


def update(tid, patch):
    with _lock:
        items = _load()
        t = next((x for x in items if x["id"] == tid), None)
        if not t:
            raise ValueError("That title no longer exists.")
        for k, v in (patch or {}).items():
            if k == "title":
                v = _clean(v, 100)
                if not v:
                    raise ValueError("The title can't be empty.")
                if "<" in v or ">" in v:
                    raise ValueError("YouTube doesn't allow < or > in titles.")
            if k == "kind" and v not in kind_ids(t.get("channel")):
                continue
            if k in ("title", "kind", "notes", "hook", "status", "folder", "error", "made_at", "platforms", "job", "series", "episode"):
                t[k] = v
        _save(items)
        return t


def set_platform(tid, platform, record):
    with _lock:
        items = _load()
        t = next((x for x in items if x["id"] == tid), None)
        if not t:
            return
        t.setdefault("platforms", {})[platform] = record
        if platform == "youtube" and record.get("id"):
            t["status"] = "uploaded"
        _save(items)
    if record.get("id"):
        problems.mark(t, "uploaded", record.get("url"))   # remember the problem is done (survives deleting the title)


def delete(tids):
    """Removes titles from the list. Made shorts stay on disk (the user deletes folders themselves)."""
    ids = set(tids)
    with _lock:
        items = _load()
        keep = [x for x in items if x["id"] not in ids]
        _save(keep)
        return len(items) - len(keep)


def move(tid, delta):
    with _lock:
        items = _load()
        i = next((n for n, x in enumerate(items) if x["id"] == tid), None)
        if i is None:
            return
        j = max(0, min(len(items) - 1, i + int(delta)))
        items.insert(j, items.pop(i))
        _save(items)


def folder_for(t):
    """Where a title's short is made: <output>\\<Channel name>\\<slug> (a new one never reuses
    another title's folder)."""
    if t.get("folder"):
        return Path(t["folder"])
    base = Path(channel(t.get("channel"))["out"])
    slug = slugify(t["title"])
    p, n = base / slug, 2
    used = {str(x.get("folder") or "").lower() for x in _load()}
    while p.exists() or str(p).lower() in used:
        p, n = base / f"{slug}-{n}", n + 1
    return p


def episodes(sid):
    """A series' episodes in order (raw records, not views)."""
    with _lock:
        return sorted((x for x in _load() if x.get("series") == sid), key=lambda x: x.get("episode") or 0)
