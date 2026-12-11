"""Content Studio shell: one window over two sides.

  highlights  gameplay highlights, merges and uploads (app.highlights, UI on port 47815)
  shorts      AI-made Shorts (app.shorts, UI on port 47816)

Channels live in <repo>\\channels\\<id>\\channel.json. "type" says which side a channel uses
("highlights" or "shorts", the default). The window shows one channel at a time; switching to a channel
of the other side loads that side's page. Both sides' jobs keep running whatever is on screen.

The page talks to Python through ONE js_api object (pywebview gives a window one). Every method of the
highlights Api is exposed as h_<name>, every method of the shorts Api as s_<name>, and the shell's own
as cs_<name>. Each UI wraps that in a Proxy, so its code still calls API().jobs() and so on.
"""
import json
import os
import threading
from pathlib import Path

APP = Path(__file__).resolve().parent          # <repo>\app
REPO = APP.parent
CHANNELS = REPO / "channels"
DATA = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ContentStudio"
SETTINGS_FILE = DATA / "app.json"
_lock = threading.Lock()

# The accent the app falls back to (the Shorts Studio violet the user liked). Light mode uses a deeper
# shade, so text and buttons in the accent stay readable on white.
DEFAULT_ACCENT = {"accent": "#a593ff", "accent_light": "#6a4fd8"}


def _read(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def load_settings():
    s = {"channel": "dispointor", "theme": "dark"}
    s.update(_read(SETTINGS_FILE, {}) or {})
    return s


SETTINGS = load_settings()


def save_settings():
    with _lock:
        DATA.mkdir(parents=True, exist_ok=True)
        tmp = SETTINGS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(SETTINGS, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, SETTINGS_FILE)


def channels():
    """Every channel: id, name, type, accent (dark and light)."""
    out = []
    for d in sorted(CHANNELS.iterdir()) if CHANNELS.is_dir() else []:
        c = _read(d / "channel.json", None) if not d.name.startswith("_") else None
        if not isinstance(c, dict):
            continue
        out.append({"id": d.name, "name": c.get("name") or d.name, "type": c.get("type", "shorts"),
                    "accent": c.get("accent") or DEFAULT_ACCENT["accent"],
                    "accent_light": c.get("accent_light") or "",
                    "template": c.get("template", "")})
    # highlights channel first (the main one), then the shorts channels by name
    out.sort(key=lambda c: (c["type"] != "highlights", c["name"].lower()))
    return out


def channel_of(cid):
    return next((c for c in channels() if c["id"] == cid), None)


class Shell:
    """The shell's own calls (cs_*). `hl` and `ss` are the two sides' Api objects."""

    def __init__(self, hl, ss, ports):
        self.hl, self.ss, self.ports = hl, ss, ports

    def state(self):
        chans = channels()
        cur = SETTINGS.get("channel")
        if not channel_of(cur):
            cur = chans[0]["id"] if chans else ""
        return {"channels": chans, "channel": cur, "ports": self.ports,
                "shorts_channel": self.ss_channel(), "running": self.running_by_channel()}

    def ss_channel(self):
        from app.shorts.common import SETTINGS as SS
        return SS.get("channel")

    def switch(self, cid):
        """Remember the channel; for a shorts channel also make it the shorts side's current one.
        Returns the port of the page that shows it."""
        c = channel_of(cid)
        if not c:
            return {"ok": False, "error": "That channel doesn't exist any more."}
        SETTINGS["channel"] = cid
        save_settings()
        if c["type"] == "shorts" and self.ss_channel() != cid:
            r = self.ss.channel_switch(cid)
            if isinstance(r, dict) and r.get("ok") is False:
                return r
        return {"ok": True, "channel": c, "port": self.ports[c["type"]]}

    def all_jobs(self):
        """Both sides' jobs, newest first, each with its channel (id, name, accent) and side."""
        chans = {c["id"]: c for c in channels()}
        hl_id = next((c["id"] for c in chans.values() if c["type"] == "highlights"), "dispointor")
        from app.shorts.jobs import job_channel
        out = []
        for side, api in (("highlights", self.hl), ("shorts", self.ss)):
            try:
                jobs = api._jobs.snapshot()   # not api.jobs(): highlights' also hands out one-time events
            except Exception:
                jobs = []
            for j in jobs:
                cid = hl_id if side == "highlights" else job_channel(j)
                c = chans.get(cid) or {"id": cid, "name": cid or "?", "accent": DEFAULT_ACCENT["accent"]}
                out.append({"id": j.get("id"), "side": side, "kind": j.get("kind"), "state": j.get("state"),
                            "title": j.get("title") or j.get("name") or j.get("kind"),
                            "activity": j.get("activity") or "", "step": j.get("step"), "steps": j.get("steps"),
                            "progress": j.get("progress"), "elapsed": j.get("elapsed") or 0,
                            "started": j.get("started") or 0, "ended": j.get("ended") or 0,
                            "error": j.get("error") or "", "platform": j.get("platform") or "",
                            "channel": c["id"], "channel_name": c["name"],
                            "accent": c.get("accent")})
        out.sort(key=lambda j: -(j["started"] or j["ended"] or 0))
        return {"jobs": out}

    def running_by_channel(self):
        n = {}
        for j in self.all_jobs()["jobs"]:
            if j["state"] in ("running", "queued"):
                n[j["channel"]] = n.get(j["channel"], 0) + 1
        return n

    def cancel(self, side, jid):
        return (self.hl if side == "highlights" else self.ss).cancel_job(jid)

    def set_theme(self, theme):
        """One theme for the whole app: both sides' settings follow."""
        if theme not in ("light", "dark", "system"):
            return False
        SETTINGS["theme"] = theme
        save_settings()
        for api in (self.hl, self.ss):
            try:
                api.settings_set({"theme": theme})
            except Exception:
                pass
        return True


def bridge(hl, ss, shell):
    """The single js_api object: h_* (highlights), s_* (shorts), cs_* (shell). Methods are put on a
    class made here, so pywebview sees plain methods; names starting with _ stay private."""
    ns = {}

    def wrap(obj, name, theme_sync=False):
        def f(self, *a):
            r = getattr(obj, name)(*a)
            if theme_sync and a and isinstance(a[0], dict) and a[0].get("theme"):
                shell.set_theme(a[0]["theme"])
            return r
        f.__name__ = name
        return f

    for prefix, obj in (("h_", hl), ("s_", ss)):
        for name in dir(obj):
            if name.startswith("_") or not callable(getattr(obj, name)):
                continue
            ns[prefix + name] = wrap(obj, name, theme_sync=(name == "settings_set"))
    for name in ("state", "switch", "all_jobs", "cancel", "set_theme"):
        ns["cs_" + name] = wrap(shell, name)
    return type("ContentStudioApi", (), ns)()
