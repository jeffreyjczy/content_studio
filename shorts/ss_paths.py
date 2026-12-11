"""Where things are for Content Studio's shorts side: folders, ffmpeg, Python, Node and the video encoder.

The app and every pipeline script read their folders from here. Order for each folder:
  1. an SS_* environment variable (tests, or Studio passing its settings to a child process)
  2. the shorts settings (%LOCALAPPDATA%\\ContentStudio\\shorts\\settings.json)
  3. E:\\Shorts when an E: drive exists (next to Highlight Studio's folders on the original PC)
  4. a default under the user's Videos folder
No third-party imports: every script imports this first.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ContentStudio" / "shorts"
SETTINGS_FILE = DATA / "settings.json"
NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def _known_folder(guid, fallback):
    """A Windows Known Folder (Videos, Music, Downloads), so a moved folder is found too."""
    try:
        import ctypes
        import uuid
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                        ("Data4", wintypes.BYTE * 8)]
        u = uuid.UUID(guid)
        g = GUID(u.fields[0], u.fields[1], u.fields[2], (wintypes.BYTE * 8).from_buffer_copy(u.bytes[8:]))
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(out)) == 0:
            p = Path(out.value)
            ctypes.windll.ole32.CoTaskMemFree(out)
            return p
    except Exception:
        pass
    return Path.home() / fallback


def videos_dir():
    return _known_folder("{18989B1D-99B5-455B-841C-AB7C74E4DDFC}", "Videos")


def music_dir():
    return _known_folder("{4BD8D571-6D19-48D3-BE97-422220080E43}", "Music")


def user_settings():
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# key -> (environment variable, preferred path when its drive exists, default)
_FOLDERS = {
    "output_root": ("SS_OUTPUT_ROOT", r"E:\Shorts", lambda: videos_dir() / "Shorts"),
    "music_root": ("SS_MUSIC_ROOT", None, lambda: music_dir() / "Shorts"),
    "work_root": ("SS_WORK_ROOT", None, lambda: DATA / "work"),
}
FOLDER_KEYS = tuple(_FOLDERS)


def folder(key, settings=None):
    env, preferred, default = _FOLDERS[key]
    if os.environ.get(env):
        return Path(os.environ[env])
    s = user_settings() if settings is None else settings
    if s.get(key):
        return Path(s[key])
    if preferred and Path(Path(preferred).anchor).exists():
        return Path(preferred)
    return default()


def default_folders():
    return {k: str(folder(k, settings={})) for k in FOLDER_KEYS}


def folder_env(settings=None):
    """SS_* variables for a child process, so it uses exactly the folders Studio uses."""
    return {_FOLDERS[k][0]: str(folder(k, settings)) for k in FOLDER_KEYS}


# ---------------------------------------------------------------- tools

def _find_ffmpeg_dir():
    if os.environ.get("SS_FFMPEG_DIR"):
        return Path(os.environ["SS_FFMPEG_DIR"])
    for d in (HERE.parent / "bin", HERE / "bin"):   # installed app: <install>\app\bin (repo root)
        if (d / "ffmpeg.exe").exists():
            return d
    s = user_settings()
    if s.get("ffmpeg_dir") and (Path(s["ffmpeg_dir"]) / "ffmpeg.exe").exists():
        return Path(s["ffmpeg_dir"])
    on_path = shutil.which("ffmpeg")
    if on_path:
        return Path(on_path).resolve().parent
    pk = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    hits = sorted(pk.glob("Gyan.FFmpeg*/*/bin/ffmpeg.exe"), reverse=True) if pk.exists() else []
    return hits[0].parent if hits else None


BIN = _find_ffmpeg_dir()
FFMPEG = str(BIN / "ffmpeg.exe") if BIN else "ffmpeg"
FFPROBE = str(BIN / "ffprobe.exe") if BIN else "ffprobe"


def python():
    """The interpreter for pipeline scripts: this project's .venv, else the one running now."""
    if os.environ.get("SS_PYTHON"):
        return os.environ["SS_PYTHON"]
    for v in (HERE.parent / ".venv" / "Scripts" / "python.exe", HERE / ".venv" / "Scripts" / "python.exe"):
        if v.exists():
            return str(v)
    return sys.executable if not sys.executable.lower().endswith("pythonw.exe") else \
        str(Path(sys.executable).with_name("python.exe"))


def node():
    return shutil.which("node") or r"C:\Program Files\nodejs\node.exe"


def npm():
    return shutil.which("npm.cmd") or shutil.which("npm") or r"C:\Program Files\nodejs\npm.cmd"


# ---------------------------------------------------------------- video encoder (for mix / re-encode steps)

ENCODERS = ("h264_nvenc", "h264_amf", "h264_qsv", "libx264")
_ENC_CACHE = DATA / "encoder.json"


def _encoder_works(name):
    try:
        r = subprocess.run([FFMPEG, "-v", "error", "-f", "lavfi", "-i", "color=black:s=256x256:d=0.2",
                            "-frames:v", "3", "-c:v", name, "-f", "null", "-"],
                           capture_output=True, timeout=30, creationflags=NO_WINDOW)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def video_encoder(refresh=False):
    forced = os.environ.get("SS_ENCODER") or user_settings().get("encoder")
    if forced and forced != "auto":
        return forced
    if not refresh:
        try:
            c = json.loads(_ENC_CACHE.read_text(encoding="utf-8"))
            if c.get("ffmpeg") == FFMPEG and c.get("encoder"):
                return c["encoder"]
        except (OSError, ValueError):
            pass
    enc = next((e for e in ENCODERS if _encoder_works(e)), "libx264")
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        _ENC_CACHE.write_text(json.dumps({"ffmpeg": FFMPEG, "encoder": enc}), encoding="utf-8")
    except OSError:
        pass
    return enc


ENCODER_NAMES = {"h264_nvenc": "NVIDIA GPU", "h264_amf": "AMD GPU", "h264_qsv": "Intel GPU", "libx264": "CPU"}


if __name__ == "__main__":
    for k in FOLDER_KEYS:
        print(f"{k:12} {folder(k)}")
    print(f"{'ffmpeg':12} {FFMPEG}")
    print(f"{'python':12} {python()}")
    print(f"{'node':12} {node()}")
