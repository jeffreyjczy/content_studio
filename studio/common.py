"""Shared paths, settings, channels and small helpers for Shorts Studio."""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import unicodedata
from pathlib import Path

STUDIO = Path(__file__).resolve().parent
ROOT = STUDIO.parent                     # C:\Work\shorts-studio
sys.path.insert(0, str(ROOT))
import paths  # noqa: E402

DATA = paths.DATA
for sub in ("logs", "tmp", "agent", "publish"):
    (DATA / sub).mkdir(parents=True, exist_ok=True)

FFMPEG = paths.FFMPEG
FFPROBE = paths.FFPROBE
PYTHON = paths.python()
CLAUDE = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
PIPELINE = ROOT / "pipeline"
RENDER = ROOT / "render"
CHANNELS = ROOT / "channels"
NO_WINDOW = 0x08000000

DEFAULTS = {
    "jobs_at_once": 1,
    "theme": "dark",
    "last_page": "titles",
    "channel": "universe-heart",
    "short_model": "default",      # model for the shorts-maker agent ("default" = Claude Code's default)
    "ideas_model": "sonnet",
    "thb_per_usd": 34,
    "upload_privacy": "private",
}

_lock = threading.Lock()
_SETTINGS_FILE = DATA / "settings.json"


def load_settings():
    s = json.loads(json.dumps(DEFAULTS))
    try:
        s.update(json.loads(_SETTINGS_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return s


def save_settings(s):
    with _lock:
        write_json(_SETTINGS_FILE, s)


def write_json(path, data, indent=2):
    """Atomic JSON write (.tmp, then replace), so a crash never leaves half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=indent, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


SETTINGS = load_settings()
if any(not SETTINGS.get(k) for k in paths.FOLDER_KEYS):
    for k, v in paths.default_folders().items():
        if not SETTINGS.get(k):
            SETTINGS[k] = v
    if "setup_done" not in SETTINGS:
        SETTINGS["setup_done"] = False
    try:
        save_settings(SETTINGS)
    except OSError:
        pass


def output_root():
    return paths.folder("output_root", SETTINGS)


def music_root():
    return paths.folder("music_root", SETTINGS)


def work_root():
    return paths.folder("work_root", SETTINGS)


# ---------------------------------------------------------------- channels
# A channel is a folder in channels\<id>\: channel.json (profile), PLAYBOOK.md (the channel
# bible the agent follows) and LESSONS.md (what the agent learned, added to after every run).

def channel_ids():
    return sorted(p.name for p in CHANNELS.iterdir() if (p / "channel.json").exists())


# What kinds of short a channel makes. Each kind: id, label (pill), hint (add-title dialog), ideas (how the
# ideas prompt describes it), web (what to read on the web for it), series (how a series of it is told);
# flags checked by pipeline/check.py: sources (needs sources.md), fiction (description says so), tested
# (code\test_solution.py must pass).
# A channel.json may define its own "kinds"; this is the default (Universe Heart's).
DEFAULT_KINDS = [
    {"id": "fact", "label": "Fact", "hint": "Fact: real, with sources", "ideas": "real, sourced facts", "sources": True,
     "web": "space-science news and blogs (NASA, ESA, JPL, NOIRLab, ESO, university press releases, astronomy "
            "magazines): new discoveries and strange findings from the last few months",
     "series": "ONE connected journey of real, sourced facts: each episode builds on the one before (a tour outward, a "
               "timeline, a mystery solved step by step), ends with a tease of the next, and the last one ties it together."},
    {"id": "fiction", "label": "Fiction", "hint": "Fiction: an imagined story", "ideas": "fiction (clearly framed as imagined)",
     "fiction": True,
     "web": "science-fiction blogs, short-fiction magazines and writing/worldbuilding sites (stories, prompts, "
            "speculative ideas, 'what if' essays about space)",
     "series": "ONE continuous story told across the episodes: the same characters and world; each episode moves the "
               "story on and ends on a hook into the next one; the last episode resolves it. Clearly framed as fiction; "
               "real science inside it must be correct."},
]


def channel(cid=None):
    cid = cid or SETTINGS.get("channel") or "universe-heart"
    if not (CHANNELS / cid / "channel.json").exists() and (CHANNELS / "universe-heart" / "channel.json").exists():
        cid = "universe-heart"
    c = read_json(CHANNELS / cid / "channel.json", {}) or {}
    if not isinstance(c.get("kinds"), list) or not c["kinds"]:
        c["kinds"] = DEFAULT_KINDS
    c.setdefault("template", "space")
    c["id"] = cid
    c["dir"] = str(CHANNELS / cid)
    c["out"] = str(output_root() / c.get("name", cid))
    return c


def save_channel(cid, patch):
    f = CHANNELS / cid / "channel.json"
    c = read_json(f, {}) or {}
    for k, v in (patch or {}).items():
        if k in ("name", "voice", "tts_model", "voice_style", "hashtags", "accent", "tagline", "music",
                 "upload_privacy", "category", "caption_accent"):
            c[k] = v
    write_json(f, c)
    return channel(cid)


def kind_ids(cid=None):
    return [k["id"] for k in channel(cid)["kinds"]]


def kind_of(cid, kid):
    return next((k for k in channel(cid)["kinds"] if k["id"] == kid), channel(cid)["kinds"][0])


TEMPLATES = ROOT / "channels" / "_templates"


def create_channel(name, template="space", voice="Algieba", voice_style="", hashtags=None, tagline="", accent=""):
    """A new channel folder from a template (channels/_templates/<template>/): channel.json, PLAYBOOK.md,
    LESSONS.md, with the name filled in."""
    name = " ".join(str(name or "").split())[:60]
    if not name:
        raise ValueError("Give the channel a name.")
    if any(channel(c).get("name", "").lower() == name.lower() for c in channel_ids()):
        raise ValueError("There is already a channel with that name.")
    tdir = TEMPLATES / (template if (TEMPLATES / str(template)).is_dir() else "space")
    base = slugify(name, 40)
    if not base.isascii() or base == "short":   # e.g. a Thai name: the folder id stays plain ASCII
        base = tdir.name
    cid, n = base, 2
    while (CHANNELS / cid).exists():
        cid, n = f"{base}-{n}", n + 1
    d = CHANNELS / cid
    d.mkdir(parents=True)
    tag = "#" + "".join(ch for ch in name if unicodedata.category(ch)[0] in "LMN")   # keeps Thai vowel/tone marks
    for f in ("PLAYBOOK.md", "LESSONS.md"):
        if (tdir / f).exists():
            (d / f).write_text((tdir / f).read_text(encoding="utf-8").replace("{CHANNEL}", name).replace("{TAG}", tag),
                               encoding="utf-8")
    c = read_json(tdir / "channel.json", {}) or {}
    c["name"] = name
    if voice:
        c["voice"] = voice
    if voice_style:
        c["voice_style"] = voice_style
    tags = [t if t.startswith("#") else "#" + t for t in (hashtags or []) if t]
    c["hashtags"] = tags or [tag] + [t for t in c.get("hashtags", []) if t.lower() != tag.lower()]
    if tagline:
        c["tagline"] = tagline
    else:
        c["tagline"] = str(c.get("tagline", "")).replace("{CHANNEL}", name)
    if re.fullmatch(r"#[0-9a-fA-F]{6}", str(accent or "")):
        c["accent"] = accent
    write_json(d / "channel.json", c)
    return channel(cid)


def slugify(s, n=60):
    s = re.sub(r"[^\w\s\u0e00-\u0e7f-]", "", str(s), flags=re.U).strip().lower()   # keeps Thai vowel and tone marks
    s = re.sub(r"[\s_-]+", "-", s)
    return s[:n].strip("-") or "short"


# ---------------------------------------------------------------- processes

def child_env(base=None):
    """Environment for pipeline child processes: Studio's folders, UTF-8, and the tools on PATH."""
    env = dict(base if base is not None else os.environ)
    env.update(paths.folder_env(SETTINGS))
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    front = [str(Path(PYTHON).parent), str(Path(FFMPEG).parent), str(Path(paths.node()).parent)]
    env["PATH"] = os.pathsep.join([d for d in front if d not in (".", "")] + [env.get("PATH", "")])
    return env


AGENT_TEMPLATE = ROOT / "agent" / "shorts-maker.md"


def agent_file():
    """Write the shorts-maker agent for `claude --agents <file>`, with this PC's folders
    filled in. Nothing in the user's ~/.claude is needed or touched."""
    text = AGENT_TEMPLATE.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text.replace("\r\n", "\n"), re.S)
    if not m:
        raise ValueError(f"{AGENT_TEMPLATE} has no frontmatter")
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    fill = {"root": str(ROOT), "pipeline": str(PIPELINE), "render": str(RENDER), "channels": str(CHANNELS),
            "python": PYTHON, "skills": str(Path.home() / ".claude" / "skills")}
    prompt = m.group(2)
    for k, v in fill.items():
        prompt = prompt.replace("{" + k + "}", v)
    agents = {meta["name"]: {"description": meta["description"], "prompt": prompt.strip() + "\n",
                             "tools": [x.strip() for x in meta.get("tools", "").split(",") if x.strip()]}}
    out = DATA / "agent" / "agents.json"
    write_json(out, agents)
    return out


def allowed_roots():
    return [output_root(), music_root(), DATA / "tmp"]


def is_inside(path, roots=None):
    try:
        p = Path(path).resolve()
    except OSError:
        return False
    for r in roots or allowed_roots():
        try:
            p.relative_to(Path(r).resolve())
            return True
        except ValueError:
            continue
    return False


def run(cmd, timeout=None, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, creationflags=NO_WINDOW, **kw)
