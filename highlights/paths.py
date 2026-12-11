"""Where things are: folders, ffmpeg, Python, and the video encoder this PC can use.

Every pipeline script and Highlight Studio read their folders from here, so nothing depends
on one machine's drive letters. Order for each folder:
  1. an HL_* environment variable (tests, or Studio passing its settings to a child process)
  2. the highlights settings (%LOCALAPPDATA%\\ContentStudio\\highlights\\settings.json)
  3. the old E:\\ layout, only if it exists on this PC (the original machine keeps working)
  4. a default under the user's Videos / Music folders
No third-party imports: every script imports this first.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ContentStudio" / "highlights"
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


def downloads_dir():
    return _known_folder("{374DE290-123F-4565-9164-39C4925E467B}", "Downloads")


def user_settings():
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# key -> (environment variable, legacy path on the original PC, default)
_FOLDERS = {
    "recordings_root": ("HL_RECORDINGS_ROOT", r"E:\Recordings", lambda: videos_dir() / "Recordings"),
    "highlights_root": ("HL_HIGHLIGHTS_ROOT", r"E:\Highlights", lambda: videos_dir() / "Highlights"),
    "merged_root": ("HL_MERGED_ROOT", r"E:\Merged", lambda: videos_dir() / "Merged"),
    "music_root": ("HL_MUSIC_ROOT", r"E:\Music\Highlights", lambda: music_dir() / "Highlights"),
    "work_root": ("HL_WORK_ROOT", r"C:\Work\highlight-work", lambda: DATA / "work"),
}
FOLDER_KEYS = tuple(_FOLDERS)


def folder(key, settings=None):
    """The folder for a key in FOLDER_KEYS (see the order in the module docstring)."""
    env, legacy, default = _FOLDERS[key]
    if os.environ.get(env):
        return Path(os.environ[env])
    s = user_settings() if settings is None else settings
    if s.get(key):
        return Path(s[key])
    if Path(legacy).exists():
        return Path(legacy)
    return default()


def default_folders():
    """What folder() gives with no settings: used to fill a new user's settings once."""
    return {k: str(folder(k, settings={})) for k in FOLDER_KEYS}


def folder_env(settings=None):
    """HL_* variables for a child process, so it uses exactly the folders Studio uses."""
    return {_FOLDERS[k][0]: str(folder(k, settings)) for k in FOLDER_KEYS}


RECORDINGS_ROOT = folder("recordings_root")
HIGHLIGHTS_ROOT = folder("highlights_root")
WORK_ROOT = folder("work_root")


# ---------------------------------------------------------------- tools

def _bundle_dirs():
    """Folders that may hold a bundled ffmpeg: the installed app, then the source tree."""
    out = []
    if getattr(sys, "frozen", False):
        out.append(Path(sys.executable).resolve().parent / "bin")
        if hasattr(sys, "_MEIPASS"):
            out.append(Path(sys._MEIPASS) / "bin")
    out += [HERE.parent / "bin", HERE / "bin"]   # installed app: <install>\app\bin (repo root)
    return out


def _find_ffmpeg_dir():
    if os.environ.get("HL_FFMPEG_DIR"):
        return Path(os.environ["HL_FFMPEG_DIR"])
    for d in _bundle_dirs():
        if (d / "ffmpeg.exe").exists():
            return d
    s = user_settings()
    if s.get("ffmpeg_dir") and (Path(s["ffmpeg_dir"]) / "ffmpeg.exe").exists():
        return Path(s["ffmpeg_dir"])
    on_path = shutil.which("ffmpeg")
    if on_path:
        return Path(on_path).resolve().parent
    # winget installs (Gyan.FFmpeg) don't always reach PATH for GUI apps
    pk = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    hits = sorted(pk.glob("Gyan.FFmpeg*/*/bin/ffmpeg.exe"), reverse=True) if pk.exists() else []
    return hits[0].parent if hits else None


BIN = _find_ffmpeg_dir()
FFMPEG = str(BIN / "ffmpeg.exe") if BIN else "ffmpeg"
FFPROBE = str(BIN / "ffprobe.exe") if BIN else "ffprobe"
if BIN is None:
    BIN = Path(".")  # scripts build BIN / "ffmpeg.exe"; the run then fails with a clear "not found"


def python():
    """The interpreter that runs pipeline scripts (needs numpy and opencv)."""
    if os.environ.get("HL_PYTHON"):
        return os.environ["HL_PYTHON"]
    s = user_settings()
    if s.get("python") and Path(s["python"]).exists():
        return s["python"]
    bundled = HERE.parent.parent / "python" / "python.exe"   # installed app: <install>\python next to <install>\app
    if bundled.exists():
        return str(bundled)
    return shutil.which("python") or sys.executable


# ---------------------------------------------------------------- video encoder

# Tried in this order; the first one that can encode a test frame on this PC wins.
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
    """The H.264 encoder to use here: GPU (NVIDIA, AMD, Intel) if one works, else libx264.
    The result is cached per ffmpeg build; HL_ENCODER or the setting "encoder" forces one."""
    forced = os.environ.get("HL_ENCODER") or user_settings().get("encoder")
    if forced and forced != "auto":
        return forced
    key = FFMPEG
    try:
        key += f"|{Path(FFMPEG).stat().st_mtime:.0f}"
    except OSError:
        pass
    if not refresh:
        try:
            c = json.loads(_ENC_CACHE.read_text(encoding="utf-8"))
            if c.get("key") == key and c.get("encoder"):
                return c["encoder"]
        except (OSError, ValueError):
            pass
    enc = next((e for e in ENCODERS if _encoder_works(e)), "libx264")
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        _ENC_CACHE.write_text(json.dumps({"key": key, "encoder": enc}), encoding="utf-8")
    except OSError:
        pass
    return enc


def encoder_args(mbps, encoder=None):
    """ffmpeg video-codec arguments for a high-quality encode at about `mbps` Mb/s."""
    enc = encoder or video_encoder()
    b = f"{mbps}M"
    if enc == "h264_amf":
        return ["-c:v", "h264_amf", "-quality", "quality", "-b:v", b]
    if enc == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "vbr", "-b:v", b]
    if enc == "h264_qsv":
        return ["-c:v", "h264_qsv", "-preset", "slower", "-b:v", b]
    return ["-c:v", "libx264", "-preset", "medium", "-b:v", b, "-maxrate", f"{round(mbps * 1.5)}M",
            "-bufsize", f"{mbps * 2}M"]


ENCODER_NAMES = {"h264_nvenc": "NVIDIA GPU", "h264_amf": "AMD GPU", "h264_qsv": "Intel GPU",
                 "libx264": "CPU"}


if __name__ == "__main__":
    for k in FOLDER_KEYS:
        print(f"{k:16} {folder(k)}")
    print(f"{'ffmpeg':16} {FFMPEG}")
    print(f"{'python':16} {python()}")
    e = video_encoder(refresh="--refresh" in sys.argv)
    print(f"{'encoder':16} {e} ({ENCODER_NAMES.get(e, e)})")
