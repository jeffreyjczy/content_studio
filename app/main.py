"""Content Studio: one desktop app for every channel (gameplay highlights and AI-made Shorts).
Start with .venv\\Scripts\\pythonw.exe app\\main.py   (flags: --channel <id>, --open page[:tab])"""
import ctypes
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import webview  # noqa: E402

from app import shell  # noqa: E402
from app.highlights import media_server as hl_media  # noqa: E402
from app.highlights.api import Api as HlApi  # noqa: E402
from app.highlights.common import SETTINGS as HL_SETTINGS, save_settings as hl_save  # noqa: E402
from app.shorts import media_server as ss_media  # noqa: E402
from app.shorts.api import Api as SsApi  # noqa: E402
from app.shorts.common import SETTINGS as SS_SETTINGS, save_settings as ss_save  # noqa: E402

TITLE = "Content Studio"
APP = Path(__file__).resolve().parent


def single_instance():
    """Only one copy may run (two would schedule jobs on the same ledger and titles). A second launch
    brings the open window to the front instead."""
    k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
    k32.CreateMutexW(None, False, "Local\\ContentStudioSingleInstance")
    if k32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        hwnd = u32.FindWindowW(None, TITLE)
        if hwnd:
            u32.ShowWindow(hwnd, 9)  # SW_RESTORE
            u32.SetForegroundWindow(hwnd)
        sys.exit(0)


def arg(name):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv[:-1] else ""


def main():
    single_instance()
    try:  # own taskbar group, so the pinned/desktop shortcut and the window share an icon
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ContentStudio.App")
    except Exception:
        pass
    ports = {"highlights": hl_media.start(), "shorts": ss_media.start()}
    hl, ss = HlApi(ports["highlights"]), SsApi(ports["shorts"])
    sh = shell.Shell(hl, ss, ports)
    api = shell.bridge(hl, ss, sh)

    # which channel opens: --channel, else the last one used
    want = arg("--channel") or shell.SETTINGS.get("channel")
    st = sh.switch(want) if shell.channel_of(want) else None
    if not st or not st.get("ok"):
        first = (shell.channels() or [{"type": "highlights"}])[0]
        st = {"port": ports[first["type"]]}
        if first.get("id"):
            sh.switch(first["id"])
    start = arg("--open")  # --open page[:tab] starts on a given page (e.g. --open music:ncs)
    url = f"http://127.0.0.1:{st['port']}/" + (f"#open={start}" if start else "")

    win_cfg = shell.SETTINGS.get("window") or HL_SETTINGS.get("window") or {}
    window = webview.create_window(
        TITLE, url, js_api=api, width=win_cfg.get("w", 1440), height=win_cfg.get("h", 900),
        min_size=(980, 640), background_color="#0d0b1a", text_select=True)
    hl._bind(window)
    ss._bind(window)

    def on_shown():
        ico = APP / "content_studio.ico"
        if ico.exists():
            try:
                from System import Action  # pythonnet (WinForms backend)
                from System.Drawing import Icon
                form = window.native
                form.Invoke(Action(lambda: setattr(form, "Icon", Icon(str(ico)))))
            except Exception as e:
                (shell.DATA / "icon_error.txt").write_text(repr(e), encoding="utf-8")

    def set_asleep(asleep):
        """Minimised (e.g. while gaming): suspend the page (no scripts, timers or painting) and
        let WebView2 trim its memory. Restored: wake it; its pollers catch up on their own.
        Jobs and recordings keep running in Python either way. A page that is playing audio
        refuses to suspend, which is fine."""
        try:
            from System import Action
            from Microsoft.Web.WebView2.Core import CoreWebView2MemoryUsageTargetLevel as Level
            form = window.native
            wv = form.browser.webview

            def go():
                core = wv.CoreWebView2
                if core is None:
                    return
                core.MemoryUsageTargetLevel = Level.Low if asleep else Level.Normal
                if asleep:
                    wv.Visible = False   # WebView2 only suspends a hidden view
                    core.TrySuspendAsync()
                else:
                    wv.Visible = True
                    if core.IsSuspended:
                        core.Resume()
            form.Invoke(Action(go))
        except Exception as e:
            (shell.DATA / "sleep_error.txt").write_text(repr(e), encoding="utf-8")

    def on_resized(w, h):
        shell.SETTINGS["window"] = {"w": w, "h": h}

    def on_closing():
        n = (hl.running_jobs() or 0) + (ss.running_jobs() or 0)
        if n:
            ok = window.create_confirmation_dialog(
                "Jobs are still running",
                "Closing Content Studio stops every channel's jobs. A stopped highlight run or short is marked "
                "failed and can be retried; a stopped merge or upload leaves nothing behind. Close anyway?")
            if not ok:
                return False
            hl.stop_all()
            ss.stop_all()
        shell.save_settings()
        hl_save(HL_SETTINGS)
        ss_save(SS_SETTINGS)
        return True

    window.events.shown += on_shown
    window.events.resized += on_resized
    window.events.minimized += lambda: set_asleep(True)
    window.events.restored += lambda: set_asleep(False)
    window.events.maximized += lambda: set_asleep(False)
    window.events.closing += on_closing
    webview.start(gui="edgechromium", private_mode=False, storage_path=str(shell.DATA / "webview"))


if __name__ == "__main__":
    main()
