"""Start/stop the GPU recorder (AMD Adrenalin or NVIDIA App / ShadowPlay) by pressing its
record hotkey, and read the recording state from the recordings folder.

Neither recorder has an API, so the app presses the same hotkey the user would. Whether a
recording is running is read from disk: the recorder keeps the file it records into
locked, and an MP4 still being recorded has no index yet - the recorder writes the 'moov'
box at the end only when it stops (see _finished). Growth is only a fallback for files
whose layout can't be read: a game in the background renders nothing, so the file can
stand still mid-recording. The file's creation time is when the recording started.
Which recorder: setting "recorder" ("amd" / "nvidia"), else detected (detect()).
"""
import ctypes
import subprocess
import threading
import time
import winreg
from ctypes import wintypes
from pathlib import Path

from .common import NO_WINDOW, RECORDINGS_ROOT, SETTINGS, ledger

RECENT = 24 * 3600     # only files created in the last day can be the live recording
GROW_WINDOW = 12.0     # fallback only: a file of unknown layout still this long = not recording
HANDSHAKE = 30.0       # seconds to wait for the recorder to stop: Adrenalin took 10-25 s to
                       # finish the file and move it into the game folder (30 Nov)
START_WAIT = 12.0      # seconds to wait for a new file after a start press (seen: 1-6 s)
AUDIO_EXTS = {".m4a"}  # Adrenalin's separate audio track; a game-less recording writes only this

# ---------------------------------------------------------------- hotkey
_MODS = {"ctrl": 0x11, "control": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B}
KEYEVENTF_KEYUP = 0x0002


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("ki", _KEYBDINPUT), ("pad", ctypes.c_byte * 32)]
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


def parse_hotkey(text):
    """'Ctrl+Shift+E' -> ([0x11, 0x10], 0x45). Raises ValueError if it can't be pressed."""
    parts = [p.strip().lower() for p in (text or "").split("+") if p.strip()]
    if not parts:
        raise ValueError("no hotkey set")
    mods, key = [], None
    for p in parts:
        if p in _MODS:
            mods.append(_MODS[p])
        elif len(p) == 1 and p.isalnum():
            key = ord(p.upper())
        elif p.startswith("f") and p[1:].isdigit() and 1 <= int(p[1:]) <= 24:
            key = 0x70 + int(p[1:]) - 1
        else:
            raise ValueError(f"unknown key '{p}'")
    if key is None:
        raise ValueError("the hotkey needs a letter, number or F-key")
    return mods, key


def _send_key(vk, flags):
    u32 = ctypes.windll.user32
    inp = _INPUT(type=1)  # INPUT_KEYBOARD
    # pass the scan code too: hotkey listeners that read raw input ignore vk-only events
    inp.ki = _KEYBDINPUT(vk, u32.MapVirtualKeyW(vk, 0), flags, 0, 0)
    u32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))


def press(text):
    """Press the hotkey like a person would. Adrenalin doesn't register its hotkey with Windows
    (RegisterHotKey finds Ctrl+Shift+E free), it watches the keyboard itself, and short taps
    (30 ms, then 120 ms) were often missed on 30 Nov while a manual press always worked. A
    person holds the modifiers well before and after the key, so do the same."""
    mods, key = parse_hotkey(text)
    for vk in mods:
        _send_key(vk, 0)
        time.sleep(0.08)
    time.sleep(0.15)
    _send_key(key, 0)
    time.sleep(0.35)
    _send_key(key, KEYEVENTF_KEYUP)
    time.sleep(0.15)
    for vk in reversed(mods):
        _send_key(vk, KEYEVENTF_KEYUP)
        time.sleep(0.05)


# ---------------------------------------------------------------- game focus
# Adrenalin with "Record Desktop" on records the display that holds the FOCUSED window.
# Clicking Record in Studio focuses Studio, so with Studio on a second monitor Adrenalin
# recorded that monitor instead of the game. Before starting, hand focus to the game.
_SKIP_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
                 "Windows.UI.Core.CoreWindow", "ApplicationFrameWindow"}


class _MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


def _fullscreen_windows():
    """Visible top-level windows of other processes that cover a whole monitor
    (fullscreen or borderless games), topmost first. -> [(hwnd, title)]"""
    u32, dwm = ctypes.windll.user32, ctypes.windll.dwmapi
    me, found = ctypes.windll.kernel32.GetCurrentProcessId(), []

    def visit(hwnd, _):
        if not u32.IsWindowVisible(hwnd) or u32.IsIconic(hwnd):
            return True
        pid = wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == me:
            return True
        if u32.GetWindowLongW(hwnd, -20) & 0x80:  # GWL_EXSTYLE / WS_EX_TOOLWINDOW
            return True
        cloaked = wintypes.DWORD()
        if dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4) == 0 and cloaked.value:
            return True  # DWMWA_CLOAKED: on another virtual desktop / hidden UWP
        cls = ctypes.create_unicode_buffer(256)
        u32.GetClassNameW(hwnd, cls, 256)
        if cls.value in _SKIP_CLASSES:
            return True
        r = wintypes.RECT()
        u32.GetWindowRect(hwnd, ctypes.byref(r))
        mon = u32.MonitorFromWindow(hwnd, 0)
        mi = _MONITORINFO(cbSize=ctypes.sizeof(_MONITORINFO))
        if not mon or not u32.GetMonitorInfoW(mon, ctypes.byref(mi)):
            return True
        m = mi.rcMonitor
        if r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom:
            title = ctypes.create_unicode_buffer(256)
            u32.GetWindowTextW(hwnd, title, 256)
            found.append((hwnd, title.value))
        return True

    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(visit)
    u32.EnumWindows(proc, 0)  # EnumWindows walks in Z-order, topmost first
    return found


def _game_title():
    try:
        wins = _fullscreen_windows()
        return wins[0][1].strip() if wins else ""
    except Exception:
        return ""


def focus_game():
    """Give focus to the topmost fullscreen window of another app (the game).
    Returns its title, or None if there was none / it couldn't be focused."""
    u32 = ctypes.windll.user32
    wins = _fullscreen_windows()
    if not wins:
        _log("no fullscreen game window found")
        return None
    hwnd, title = wins[0]
    if u32.GetForegroundWindow() == hwnd:
        _log(f"'{title}' already focused")
        return title

    def landed():
        for _ in range(10):  # wait up to ~0.5 s for the switch to land
            if u32.GetForegroundWindow() == hwnd:
                return True
            time.sleep(0.05)
        return False

    for attempt in range(3):
        if attempt == 1:
            # Windows refuses SetForegroundWindow unless this process sent the last input.
            # The click went to the WebView2 child process, so send a lone Alt tap ourselves:
            # it unlocks the switch (the standard workaround) and does nothing in Studio.
            for flags in (0, KEYEVENTF_KEYUP):
                inp = _INPUT(type=1)
                inp.ki = _KEYBDINPUT(0x12, 0, flags, 0, 0)
                u32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))
        fg = u32.GetForegroundWindow()
        me_t = ctypes.windll.kernel32.GetCurrentThreadId()
        fg_t = u32.GetWindowThreadProcessId(fg, None) if fg else 0
        attached = bool(fg_t and fg_t != me_t and u32.AttachThreadInput(me_t, fg_t, True))
        try:
            if attempt == 2:
                u32.SwitchToThisWindow(hwnd, True)
            u32.BringWindowToTop(hwnd)
            u32.SetForegroundWindow(hwnd)
        finally:
            if attached:
                u32.AttachThreadInput(me_t, fg_t, False)
        if landed():
            _log(f"focused '{title}' on attempt {attempt + 1}")
            # A fullscreen game needs a moment to take its display back after the switch;
            # presses 0.2 s after it were ignored by Adrenalin (29-30 Nov). Give it 0.8 s.
            time.sleep(0.8)
            return title
    _log(f"could not focus '{title}' (foreground stayed {u32.GetForegroundWindow()})")
    return None


def _log(msg):
    try:
        from .common import DATA
        p = DATA / "logs" / "recorder.txt"
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception:
        pass


# ---------------------------------------------------------------- recorders
_proc_cache = [0.0, ""]


def _tasklist():
    """Lower-cased tasklist output, cached 10 s ("" if it can't be read)."""
    if time.time() - _proc_cache[0] < 10:
        return _proc_cache[1]
    try:
        out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True,
                             creationflags=NO_WINDOW, timeout=10).stdout.lower()
    except Exception:
        out = ""
    _proc_cache[:] = [time.time(), out]
    return out


def _reg(path, name):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


class Adrenalin:
    id, label, app = "amd", "AMD Adrenalin", "AMD Software"
    default_hotkey = "Ctrl+Shift+E"
    hotkey_help = "Must match AMD Software → Settings → Hotkeys → Record video."
    procs = ("radeonsoftware.exe", "amdrsserv.exe")

    @classmethod
    def running(cls):
        out = _tasklist()
        return True if not out else any(p in out for p in cls.procs)  # can't tell: don't block the button

    @staticmethod
    def output_dir():
        return _reg(r"Software\AMD\DVR", "CaptureFileOutput")


class Nvidia:
    id, label, app = "nvidia", "NVIDIA App", "the NVIDIA App"
    default_hotkey = "Alt+F9"
    hotkey_help = "Must match the NVIDIA overlay (Alt+Z) → Settings → Keyboard shortcuts → Start/stop recording."
    # The NVIDIA App records in "NVIDIA Overlay.exe"; GeForce Experience used "NVIDIA Share.exe".
    procs = ("nvidia overlay.exe", "nvidia share.exe", "nvidia app.exe")

    @classmethod
    def running(cls):
        out = _tasklist()
        return True if not out else any(p in out for p in cls.procs)

    @staticmethod
    def output_dir():
        """ShadowPlay / NVIDIA App keep the save folder as UTF-16 bytes in DefaultPathW
        (not yet checked on a real NVIDIA PC; the setup step lets the user confirm it)."""
        raw = _reg(r"Software\NVIDIA Corporation\Global\ShadowPlay\NVSPCAPS", "DefaultPathW")
        if isinstance(raw, bytes):
            try:
                return raw.decode("utf-16-le").rstrip("\x00") or None
            except UnicodeDecodeError:
                return None
        return raw or None


BACKENDS = {"amd": Adrenalin, "nvidia": Nvidia}
_gpu_cache = []


def gpus():
    """Names of the PC's graphics adapters (WMI, read once)."""
    if not _gpu_cache:
        try:
            out = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_VideoController).Name"],
                                 capture_output=True, text=True, creationflags=NO_WINDOW, timeout=20).stdout
            _gpu_cache.append([x.strip() for x in out.splitlines() if x.strip()])
        except Exception:
            _gpu_cache.append([])
    return _gpu_cache[0]


def detect():
    """Which recorder fits this PC: {suggested, gpus, gpu: {amd, nvidia}, running, installed}"""
    names = " ".join(gpus()).lower()
    out = _tasklist()
    running = {k: bool(out) and any(p in out for p in b.procs) for k, b in BACKENDS.items()}
    has = {"amd": "radeon" in names or "amd" in names, "nvidia": "nvidia" in names or "geforce" in names}
    pf = Path(r"C:\Program Files")
    installed = {"amd": (pf / "AMD" / "CNext" / "CNext" / "RadeonSoftware.exe").exists(),
                 "nvidia": (pf / "NVIDIA Corporation" / "NVIDIA app").exists()
                 or (pf / "NVIDIA Corporation" / "NVIDIA GeForce Experience").exists()}
    order = ("nvidia", "amd")
    suggested = (next((k for k in order if running[k]), None)
                 or next((k for k in order if has[k] and installed[k]), None)
                 or next((k for k in order if has[k]), None))
    return {"suggested": suggested, "gpus": gpus(), "gpu": has, "running": running, "installed": installed}


def backend():
    b = SETTINGS.get("recorder")
    if b not in BACKENDS:
        b = detect()["suggested"] or "amd"
        SETTINGS["recorder"] = b
        if not SETTINGS.get("rec_hotkey"):
            SETTINGS["rec_hotkey"] = BACKENDS[b].default_hotkey
    return BACKENDS[b]


def hotkey():
    return SETTINGS.get("rec_hotkey") or backend().default_hotkey


def adrenalin_running():  # older name, kept for callers
    return backend().running()


def output_dir():
    return backend().output_dir()


# ---------------------------------------------------------------- state
def _finished(path, size):
    """Read the MP4's top-level boxes. True: a finished file (it has its 'moov' index, which
    the recorder writes when it stops). False: still being recorded (ftyp + an open mdat,
    no moov yet). None: not an MP4 we can read - fall back to the growth check."""
    try:
        with open(path, "rb") as f:
            pos, first = 0, True
            for _ in range(16):
                if pos + 8 > size:
                    break
                f.seek(pos)
                h = f.read(16)
                if len(h) < 8:
                    break
                n, typ = int.from_bytes(h[:4], "big"), h[4:8]
                if first and typ != b"ftyp":
                    return None
                first = False
                if typ == b"moov":
                    return True
                if n == 1 and len(h) >= 16:
                    n = int.from_bytes(h[8:16], "big")
                if n == 0:
                    return False  # box runs to end of file: the mdat is still open
                if n < 8 or pos + n > size:
                    break  # placeholder size / data being written
                pos += n
            return None if first else False
    except OSError:
        return None


def _recording_files(now):
    """Recent recorder files: video plus Adrenalin's .m4a (a game-less recording writes only that)."""
    if not RECORDINGS_ROOT.exists():
        return
    exts = ledger.VIDEO_EXTS | AUDIO_EXTS
    for p in RECORDINGS_ROOT.rglob("*"):
        if p.suffix.lower() not in exts:
            continue
        try:
            st = p.stat()
        except OSError:
            continue
        if now - st.st_ctime <= RECENT and p.is_file():
            yield p, st


class Recorder:
    def __init__(self):
        self._lock = threading.Lock()
        self._cache = (0.0, None)
        self._sizes = {}  # path -> (size, when it last changed); fallback for unknown layouts
        self._phase, self._phase_at, self._error = "", 0.0, ""
        self._press_at, self._retried, self._token = 0.0, False, 0
        self._last_live = None
        self._game = ""

    def _scan(self):
        """The live recording: a recent file the recorder keeps open that isn't finished yet
        (no moov index). Adrenalin sometimes keeps a FINISHED file open for hours, so the lock
        alone isn't proof; and a recording doesn't always grow (a game in the background
        renders nothing), so growth isn't either - on 29 Nov that made Studio think nothing
        was recording, and its 'start' press stopped the real recording. The size is read
        through a handle, because the directory entry's size lags for open files."""
        now, cands, seen = time.time(), [], {}
        for p, st in _recording_files(now):
            if not ledger.is_locked(p):
                continue
            try:
                with open(p, "rb") as f:
                    size = f.seek(0, 2)
            except OSError:
                continue
            done = _finished(p, size)
            if done:
                continue
            if done is None:  # unknown layout: the old rule, still growing
                key = str(p)
                prev = self._sizes.get(key)
                changed = prev[1] if prev and prev[0] == size else now
                if prev is None and now - st.st_ctime > 30:
                    time.sleep(1.5)
                    try:
                        with open(p, "rb") as f:
                            changed = now if f.seek(0, 2) != size else 0.0
                    except OSError:
                        changed = 0.0
                seen[key] = (size, changed)
                if now - changed > GROW_WINDOW:
                    continue
            cands.append((p, st, size))
        self._sizes = seen
        if not cands:
            return None
        # newest first; of one recording's files (same start) prefer the video over the .m4a
        newest = max(st.st_ctime for _, st, _ in cands)
        same = [c for c in cands if newest - c[1].st_ctime <= 5]
        p, st, size = min(same, key=lambda c: (c[0].suffix.lower() in AUDIO_EXTS, -c[1].st_ctime))
        audio_only = p.suffix.lower() in AUDIO_EXTS
        # Adrenalin records into the root under a date-only name and moves the file into
        # "<game>\<game>_<date>.mp4" when it stops, so name the game from what Studio focused
        game = p.parent.name if p.parent != RECORDINGS_ROOT else \
            ("No game" if audio_only else (self._game or _game_title() or p.stem))
        return {"path": str(p), "game": game, "started_at": st.st_ctime, "size": size, "audio_only": audio_only}

    def status(self):
        with self._lock:
            t, live = self._cache
            if time.time() - t > 1.0:
                live = self._scan()
                self._cache = (time.time(), live)
                was = self._last_live
                if (was and was["path"]) != (live and live["path"]):
                    _log(f"recording started: {live['path']}" if live else f"recording ended: {was['path']}")
                self._last_live = live
            # finish the start/stop handshake
            if self._phase in ("starting", "stopping"):
                now = time.time()
                done = (self._phase == "starting" and live and live["started_at"] >= self._phase_at - 5) or \
                       (self._phase == "stopping" and not live)
                # a start gets one automatic second press (_watch_start), then START_WAIT more
                limit = (START_WAIT if self._retried else 2 * START_WAIT + 3) if self._phase == "starting" else HANDSHAKE
                if done:
                    self._phase = ""
                elif now - self._press_at > limit:
                    b = backend()
                    self._error = (f"{b.label} didn't start recording. Is the game running, and does the hotkey match "
                                   "its record hotkey?") if self._phase == "starting" else \
                                  f"{b.label} didn't stop recording. Check the hotkey, or stop it in {b.app}."
                    _log(f"{self._phase} failed: {self._error}")
                    self._phase, self._phase_at = "failed", now
            elif self._phase == "failed" and time.time() - self._phase_at > 15:
                self._phase, self._error = "", ""
            return {"recording": bool(live), **(live or {}), "phase": self._phase, "error": self._error,
                    "hotkey": hotkey(), "recorder": backend().id}

    def _watch_start(self, token, hk):
        """Adrenalin sometimes ignores a start press (29-30 Nov: 7 presses, no file). Every
        start so far made its file within 1-6 s, so if nothing appeared after START_WAIT,
        focus the game again and press once more."""
        while True:
            time.sleep(1.0)
            with self._lock:
                if self._token != token:
                    return
                waited = time.time() - self._press_at
            st = self.status()
            if st["phase"] != "starting":
                return
            if waited >= START_WAIT:
                break
        if st["recording"]:  # something older is recording: a press would stop it
            _log(f"start not confirmed, but {st['path']} is live: not pressing again")
            with self._lock:
                self._retried = True
            return
        try:
            game = focus_game()
        except Exception as e:
            _log(f"focus_game failed on retry: {e!r}")
            game = None
        with self._lock:
            if self._token != token or self._phase != "starting":
                return
            self._retried = True
            if not game:
                _log("no new recording file; could not refocus the game, so not pressing again")
                return
            _log(f"no new recording file after {START_WAIT:.0f} s: pressing {hk} again")
            press(hk)
            self._press_at = time.time()
            self._cache = (0.0, self._cache[1])

    def toggle(self):
        hk, b = hotkey(), backend()
        try:
            parse_hotkey(hk)
        except ValueError as e:
            return {"ok": False, "error": f"The record hotkey isn't valid ({e}). Set it in Settings."}
        if not b.running():
            return {"ok": False, "error": f"{b.label} isn't running. Open {b.app}, then try again."}
        with self._lock:
            if self._phase in ("starting", "stopping"):
                return {"ok": False, "error": f"Still waiting for {b.label} to {'start' if self._phase == 'starting' else 'stop'}."}
            self._cache = (0.0, self._cache[1])  # re-check right away
        st = self.status()
        recording = st["recording"]
        if not recording:
            # With Record Desktop off, pressing the hotkey while the game isn't focused makes
            # Adrenalin start an empty, game-less recording and its toggle falls out of step
            # with Studio (every later press stops that phantom instead of starting). So only
            # press when the game really has focus.
            try:
                game = focus_game()
            except Exception as e:
                _log(f"focus_game failed: {e!r}")
                game = None
            if not game:
                return {"ok": False, "error": "Couldn't switch to the game window, so recording wasn't started "
                        f"({b.label} would record nothing). Make sure the game is running fullscreen or "
                        f"borderless, or click into the game and press {hk}."}
            _log(f"start: pressing {hk} in '{game}'")
            self._game = game
        else:
            # Adrenalin's hotkey handling lives with its in-game overlay: a stop pressed while
            # Studio had focus was ignored (30 Nov 11:28). Hand focus to the game first, but
            # stop anyway if there's no game window (e.g. it was closed).
            try:
                game = focus_game()
            except Exception as e:
                _log(f"focus_game failed: {e!r}")
                game = None
            _log(f"stop: pressing {hk} in '{game}' (live: {st.get('path')})")
        press(hk)
        with self._lock:
            now = time.time()
            self._phase, self._phase_at, self._press_at, self._error = ("stopping" if recording else "starting"), now, now, ""
            self._retried, self._token = False, self._token + 1
            self._cache = (0.0, self._cache[1])
            token = self._token
        if not recording:
            threading.Thread(target=self._watch_start, args=(token, hk), daemon=True).start()
        return {"ok": True, "phase": self._phase}

    def info(self):
        b = backend()
        out = b.output_dir()
        try:
            ok = out is None or Path(out).resolve() == RECORDINGS_ROOT.resolve()
        except OSError:
            ok = False
        return {"recorder": b.id, "label": b.label, "app": b.app, "running": b.running(), "output": out,
                "output_ok": ok, "recordings": str(RECORDINGS_ROOT), "hotkey": hotkey(),
                "default_hotkey": b.default_hotkey, "hotkey_help": b.hotkey_help,
                "adrenalin": b.running(),  # older UI field
                "detected": detect()}
