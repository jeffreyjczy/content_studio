"""Shared paths, settings and small helpers for Content Studio's highlights side."""
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

STUDIO = Path(__file__).resolve().parent   # <repo>\app\highlights
REPO = STUDIO.parent.parent                 # <repo>
PIPE = REPO / "highlights"                  # the highlight pipeline scripts
sys.path.insert(0, str(PIPE))
import ledger  # noqa: E402  (pipeline module: scan state, classify, recycle)

import paths  # noqa: E402  (folders, ffmpeg, python, encoder: one place for the whole app)

RECORDINGS_ROOT = ledger.RECORDINGS_ROOT
HIGHLIGHTS_ROOT = ledger.HIGHLIGHTS_ROOT
DATA = paths.DATA
for sub in ("thumbs", "logs", "tmp"):
    (DATA / sub).mkdir(parents=True, exist_ok=True)

FFMPEG = paths.FFMPEG
FFPROBE = paths.FFPROBE
# Pipeline scripts need numpy and opencv (see requirements.txt).
PYTHON = paths.python()
CLAUDE = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")

NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW: no console flashes from pythonw

DEFAULTS = {
    # Folders: filled on first start from paths.default_folders() (the old E:\ layout where it
    # exists, else Videos / Music); recordings and highlights take effect after a restart.
    "jobs_at_once": 1,
    "valorant_model": "sonnet",
    "watch_downloads": True,
    "theme": "system",
    "rec_hotkey": "Ctrl+Shift+E",
    "last_page": "footage",
    "merge": {"fmt": "short", "hq": True, "style": "auto", "intro": "auto", "outro": "auto", "music": "any"},
    # YouTube naming: {title} and {game}; game names are shortened with game_names
    "yt_title_fmt": "{title} | {game}",
    "yt_desc_head": "{game} Highlights",
    "game_names": {"Counter-Strike 2": "CS2"},
    "thb_per_usd": 34,  # for showing API costs in THB (Anthropic bills in USD)
    "update_repo": "",  # "owner/name" on GitHub: Studio says when a newer release is out
}


def game_name(game):
    """The name used in YouTube titles and descriptions (Counter-Strike 2 -> CS2)."""
    return (SETTINGS.get("game_names") or {}).get(game, game) if game else game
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
        tmp = _SETTINGS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, _SETTINGS_FILE)


SETTINGS = load_settings()
if any(not SETTINGS.get(k) for k in paths.FOLDER_KEYS):  # first start: write the folders down once
    for k, v in paths.default_folders().items():
        if not SETTINGS.get(k):
            SETTINGS[k] = v
    if "setup_done" not in SETTINGS and not any((DATA / "logs").glob("*")):
        SETTINGS["setup_done"] = False  # a new install: Studio opens the Get started checklist
    try:
        save_settings(SETTINGS)
    except OSError:
        pass


def merged_root():
    return paths.folder("merged_root", SETTINGS)


def music_root():
    return paths.folder("music_root", SETTINGS)


def work_root():
    return paths.folder("work_root", SETTINGS)


def child_env(base=None):
    """Environment for pipeline child processes: Studio's folders and UTF-8 output."""
    env = dict(base if base is not None else os.environ)
    env.update(paths.folder_env(SETTINGS))
    env["PYTHONIOENCODING"] = "utf-8"
    # `python`, `ffmpeg` and `ffprobe` on PATH for the agent's commands (PROCEDURE.md uses plain names)
    front = [str(Path(PYTHON).parent), str(Path(FFMPEG).parent)]
    env["PATH"] = os.pathsep.join([d for d in front if d not in (".", "")] + [env.get("PATH", "")])
    return env


def whisper_python():
    """Python with faster-whisper: the source tree's .venv, else the main one."""
    v = REPO / ".venv" / "Scripts" / "python.exe"
    return str(v) if v.exists() else PYTHON


AGENT_TEMPLATE = REPO / "agents" / "highlight-maker.md"


def agent_file():
    """Write the highlight-maker agent for `claude --agents <file>`, with this PC's folders
    filled in. Nothing in the user's ~/.claude is needed or touched."""
    import re
    text = AGENT_TEMPLATE.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text.replace("\r\n", "\n"), re.S)
    if not m:
        raise ValueError(f"{AGENT_TEMPLATE} has no frontmatter")
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    fill = {"recordings": str(RECORDINGS_ROOT), "highlights": str(HIGHLIGHTS_ROOT), "work": str(work_root()),
            "pipeline": str(PIPE), "whisper_python": whisper_python()}
    prompt = m.group(2)
    for k, v in fill.items():
        prompt = prompt.replace("{" + k + "}", v)
    agents = {meta["name"]: {"description": meta["description"], "prompt": prompt.strip() + "\n",
                             "tools": [x.strip() for x in meta.get("tools", "").split(",") if x.strip()]}}
    out = DATA / "agent" / "agents.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(agents, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def allowed_roots():
    return [RECORDINGS_ROOT, HIGHLIGHTS_ROOT, merged_root(), music_root(), DATA / "thumbs-work"]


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


def downloads_dir():
    """The user's Downloads folder (Known Folder, so a moved folder is found too)."""
    return paths.downloads_dir()
