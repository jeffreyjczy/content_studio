"""Methods the UI calls through pywebview (window.pywebview.api.*). Each returns plain JSON data."""
import json
import os
import random
import re
import subprocess
import threading
import time
from pathlib import Path

from . import ai
from . import library
from . import music
from . import recorder
from .common import (CLAUDE, DATA, HIGHLIGHTS_ROOT, NO_WINDOW, PIPE, PYTHON, RECORDINGS_ROOT, SETTINGS,
                    is_inside, ledger, merged_root, music_root, run, save_settings, work_root)
from . import usage_guard
from .jobs import Jobs, scripted_game
from .media_server import TOKEN

STYLES = ("auto", "punchy", "clean", "hype", "cinematic", "glitch")  # merge_highlights.STYLES
INTROS = ("none", "auto", "cold", "riser", "tease")                   # merge_highlights.INTROS
OUTROS = ("none", "auto", "slowfade", "fade")                         # merge_highlights.OUTROS


def bookend_args(o):
    """--intro / --outro for merge_highlights.py and autofill.py (Studio default: auto for both)."""
    intro = o.get("intro") if o.get("intro") in INTROS else "auto"
    outro = o.get("outro") if o.get("outro") in OUTROS else "auto"
    # with auto, openings/endings used in the latest merged videos get less chance
    return ["--intro", intro, "--outro", outro, "--history", str(merged_root())]


def _safe_name(s):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", s or "").strip().rstrip(".")
    return (s or "Merged video")[:80]


def _loud_anchor(mmap, used, length, lead=3.0):
    """A start for another Short on this track once its drops are used up: a bar line where the
    music gets louder, whose whole window is loud and overlaps the parts already used
    ([(start, end)] of the song) the least. None when the map is missing or nothing fits."""
    if not mmap or not mmap.get("bars") or not mmap.get("energy"):
        return None
    bars, E, end = mmap["bars"], mmap["energy"], mmap["length"]
    med = sorted(E)[len(E) // 2]
    best = None
    for i in range(2, len(E) - 4):
        post, pre = sum(E[i:i + 4]) / 4, (E[i - 1] + E[i - 2]) / 2
        t0 = bars[i] - lead
        t1 = t0 + length
        # the whole length must fit before the song ends (autofill would move it back otherwise),
        # it must start into a loud part, and not the same part again
        if post < med or t0 < 0 or t1 > end - 0.3 or any(abs(t0 - a) < 8 for a, _ in used):
            continue
        win = [E[j] for j in range(i, len(E)) if bars[j] < t1] or [post]
        over = sum(max(0.0, min(t1, b) - max(t0, a)) for a, b in used) / length
        score = sum(win) / len(win) + 0.5 * max(0.0, post - pre) - 2.0 * over
        if best is None or score > best[0]:
            best = (score, bars[i])
    return best[1] if best else None


class Api:
    def __init__(self, port):
        self._port = port
        self._window = None
        self._added = []  # music that the Downloads watcher brought in, for UI toasts
        self._jobs = Jobs()
        self._watcher = music.Watcher(lambda a: self._added.append(a))
        self._rec = recorder.Recorder()
        # a merge stopped by closing the app leaves "<name>.mp4.part": nothing is running now
        try:
            for f in [*merged_root().glob("*.mp4.part"), *merged_root().glob(f"{library.SHORTS_DIR}/*/*.mp4.part")]:
                f.unlink()
        except OSError:
            pass

    def _bind(self, window):
        self._window = window

    # ------------------------------------------------------------ basics
    def init(self):
        cred = Path.home() / ".claude" / ".credentials.json"
        return {"port": self._port, "token": TOKEN, "settings": SETTINGS, "disk": library.disk_usage(),
                "claude": {"path": CLAUDE, "found": Path(CLAUDE).exists(), "signed_in": cred.exists()},
                "roots": {"recordings": str(RECORDINGS_ROOT), "highlights": str(HIGHLIGHTS_ROOT),
                          "merged": str(merged_root()), "music": str(music_root()), "work": str(work_root())}}

    def disk(self, rescan=True):
        return library.disk_usage(rescan=bool(rescan))

    def footage(self):
        return library.scan_footage()

    def shorts(self):
        sets = library.scan_shorts()
        used = library.usage_by_format()  # usage history + merged videos on disk
        for s in sets:
            for c in s["clips"]:
                u = used.get(c["path"].lower()) or {}
                c["used"], c["used_short"], c["used_long"] = u.get("any", 0), u.get("short", 0), u.get("long", 0)
        return sets

    def set_favorite(self, paths, on):
        paths = [p for p in paths if is_inside(p, [HIGHLIGHTS_ROOT]) and Path(p).suffix.lower() == ".mp4"]
        return library.set_favorite(paths, bool(on))

    def set_score(self, path, parts):
        """Change a short's hook / action / payoff (0-10); parts=None restores the pipeline's score."""
        if not (is_inside(path, [HIGHLIGHTS_ROOT]) and Path(path).suffix.lower() == ".mp4"):
            return {"ok": False, "error": "Not a short."}
        try:
            return {"ok": True, **library.set_score(path, parts)}
        except (ValueError, OSError) as e:
            return {"ok": False, "error": str(e)}

    def _split(self, args, timeout):
        out = DATA / "tmp" / f"split-{int(time.time() * 1000)}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        try:
            r = run([PYTHON, str(PIPE / "split_kills.py"), *args, "--json", str(out)], timeout=timeout, cwd=str(PIPE))
            if not out.exists():
                return {"ok": False, "error": (r.stdout + r.stderr).strip()[-600:] or "Split failed"}
            return json.loads(out.read_text(encoding="utf-8"))
        finally:
            out.unlink(missing_ok=True)

    def split_plan(self, path):
        """The pieces a multi-kill short splits into (one per kill; kills close together stay together)."""
        if not (is_inside(path, [HIGHLIGHTS_ROOT]) and Path(path).suffix.lower() == ".mp4"):
            return {"ok": False, "error": "Not a short."}
        return self._split(["plan", path], 60)

    def split_make(self, path, pieces):
        """Cut the chosen pieces into ONE new short next to the original (which stays)."""
        if not (is_inside(path, [HIGHLIGHTS_ROOT]) and Path(path).suffix.lower() == ".mp4"):
            return {"ok": False, "error": "Not a short."}
        pieces = [int(i) for i in pieces or []]
        if not pieces:
            return {"ok": False, "error": "Pick at least one piece."}
        return self._split(["make", path, "--pieces", ",".join(map(str, pieces))], 900)

    # ------------------------------------------------------------ saved merge queues
    def queues(self):
        return library.saved_queues()

    def _queue_call(self, fn, *a):
        try:
            return {"ok": True, "queue": fn(*a)}
        except (ValueError, OSError) as e:
            return {"ok": False, "error": str(e)}

    def queue_save(self, o):
        """Save the merge queue as a new saved queue, or over one (o["id"])."""
        return self._queue_call(library.save_queue, o)

    def queue_rename(self, qid, title):
        return self._queue_call(library.rename_queue, qid, title)

    def queue_delete(self, qid):
        return self._queue_call(library.delete_queue, qid)

    def merged(self):
        return library.scan_merged()

    def playbooks(self):
        return library.playbooks()

    def reveal_playbook(self, file):
        p = Path(file)
        if p.parent.resolve() == (PIPE / "games").resolve() and p.exists():
            subprocess.Popen(["explorer", "/select,", str(p)], creationflags=NO_WINDOW)

    def set_fullscreen(self, on):
        """Real full screen for the video viewer: hides the window's title bar and its close button."""
        on = bool(on)
        if self._window and on != getattr(self, "_fs", False):
            self._window.toggle_fullscreen()
            self._fs = on
        return on

    def settings_set(self, patch):
        for k, v in (patch or {}).items():
            if k in ("setup_done", "merged_root", "music_root", "recordings_root", "highlights_root", "work_root", "jobs_at_once", "valorant_model", "watch_downloads",
                     "theme", "last_page", "merge", "queue", "collapsed", "window", "rec_hotkey",
                     "yt_title_fmt", "yt_desc_head", "game_names"):
                SETTINGS[k] = v
        save_settings(SETTINGS)
        return SETTINGS

    def pick_folder(self, key):
        import webview
        if key not in ("merged_root", "music_root", "recordings_root", "highlights_root", "work_root"):
            return None
        r = self._window.create_file_dialog(webview.FileDialog.FOLDER, directory=SETTINGS.get(key, ""))
        if r:
            self.settings_set({key: r[0]})
            return r[0]
        return None

    def reveal(self, path):
        p = Path(path)
        if is_inside(p) and p.exists():
            subprocess.Popen(["explorer", "/select,", str(p)], creationflags=NO_WINDOW)

    def open_folder(self, key):
        p = {"recordings": RECORDINGS_ROOT, "highlights": HIGHLIGHTS_ROOT, "merged": merged_root(),
             "music": music_root(), "logs": DATA / "logs"}.get(key)
        if p:
            p.mkdir(parents=True, exist_ok=True)
            os.startfile(str(p))

    def open_url(self, url):
        if str(url).startswith(("https://ncs.io/", "https://studio.youtube.com/", "https://www.youtube.com/",
                                "https://youtu.be/", "https://console.cloud.google.com/",
                                "https://console.anthropic.com/", "https://github.com/")):
            music.open_url(url)

    def update_check(self):
        """Newer release on GitHub? Setting update_repo = "owner/name" (no repo set: no check).
        {current, latest, url} or {current} when up to date / unknown. Never downloads anything."""
        import urllib.request
        cur_file = PIPE.parent / "VERSION"
        current = cur_file.read_text(encoding="ascii").strip() if cur_file.exists() else "dev"
        repo = SETTINGS.get("update_repo") or ""
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or current == "dev":
            return {"current": current}
        try:
            req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest",
                                         headers={"Accept": "application/vnd.github+json", "User-Agent": "HighlightStudio"})
            with urllib.request.urlopen(req, timeout=10) as r:
                rel = json.loads(r.read().decode("utf-8"))
        except Exception:
            return {"current": current}
        latest = str(rel.get("tag_name") or "").lstrip("v")

        def ver(s):
            return tuple(int(x) for x in re.findall(r"\d+", s)[:3])
        if latest and ver(latest) > ver(current):
            return {"current": current, "latest": latest, "url": rel.get("html_url")}
        return {"current": current}

    # ------------------------------------------------------------ AI (API key / Claude sign-in)
    def ai_status(self):
        return ai.status()

    def ai_auth(self, acc_id=None):
        """Login state of one sign-in account (runs `claude auth status`, about 1 s)."""
        return ai.auth_status(acc_id)

    def ai_set(self, patch):
        for k, v in (patch or {}).items():
            if k == "ai_mode" and v in ("key", "signin"):
                SETTINGS[k] = v
            elif k == "ai_account" and any(a["id"] == v for a in ai.accounts()):
                SETTINGS[k] = v
            elif k == "ai_key_fallback":
                SETTINGS[k] = bool(v)
        save_settings(SETTINGS)
        return ai.status()

    def ai_set_key(self, key):
        try:
            key = (key or "").strip()
            if key:
                t = ai.test_key(key)
                if not t["ok"]:
                    return {"ok": False, "error": t["error"]}
            info = ai.set_key(key)
            if key and not SETTINGS.get("ai_mode"):
                SETTINGS["ai_mode"] = "key"
                save_settings(SETTINGS)
            return {"ok": True, "key": info, "status": ai.status()}
        except ValueError as e:
            return {"ok": False, "error": str(e)}
        except Exception as e:
            return {"ok": False, "error": f"Couldn't save the key in Windows Credential Manager ({e})."}

    def ai_test_key(self):
        return ai.test_key()

    def ai_add_account(self, name):
        acc_id = ai.add_account(name)
        ai.login(acc_id)
        return {"id": acc_id, "status": ai.status()}

    def ai_login(self, acc_id):
        ai.login(acc_id)
        return True

    def ai_remove_account(self, acc_id):
        try:
            ai.remove_account(acc_id)
            return {"ok": True, "status": ai.status()}
        except ValueError as e:
            return {"ok": False, "error": str(e)}

    # ------------------------------------------------------------ YouTube
    def yt_status(self):
        from . import youtube
        return youtube.status()

    def yt_choose_client(self):
        import webview
        from . import youtube
        r = self._window.create_file_dialog(webview.FileDialog.OPEN, file_types=("Google OAuth client (*.json)",))
        if not r:
            return {"ok": False, "error": ""}
        try:
            youtube.set_client(r[0])
            return {"ok": True}
        except youtube.YTError as e:
            return {"ok": False, "error": str(e)}

    def yt_sign_in(self):
        from . import youtube
        try:
            return {"ok": True, **youtube.sign_in()}
        except youtube.YTError as e:
            return {"ok": False, "error": str(e)}
        except Exception as e:
            return {"ok": False, "error": f"Sign-in didn't finish ({type(e).__name__}: {e})"}

    def yt_use_app_client(self):
        from . import youtube
        youtube.use_app_client()
        return youtube.status()

    def yt_sign_out(self):
        from . import youtube
        youtube.sign_out()
        return True

    def yt_upload(self, form):
        p = Path(form.get("path", ""))
        if not is_inside(p, [merged_root()]) or not p.exists():
            return {"ok": False, "error": "Only videos in the Merged folder can be uploaded."}
        title = (form.get("title") or "").strip()
        if not title:
            return {"ok": False, "error": "Add a title."}
        if any(ch in title for ch in "<>"):
            return {"ok": False, "error": "YouTube titles can't contain < or >."}
        tags = [t.strip().lstrip("#") for t in re.split(r"[,\n]", form.get("tags") or "") if t.strip().lstrip("#")]
        description = form.get("description") or ""
        # The API can't set YouTube's "Game title"; YouTube guesses it from the text. Titles use
        # short names (CS2), so give it the full name too, or it may pick an older game (CS:GO).
        game = self._merged_game(p)
        if game:
            if game.lower() not in (t.lower() for t in tags):
                tags.insert(0, game)
            if game.lower() not in description.lower():
                description = description.rstrip() + f"\n\nGame: {game}"
        if len(",".join(tags)) > 500:
            return {"ok": False, "error": "Tags are over YouTube's 500-character limit."}
        meta = {"title": title, "description": description.replace("<", "‹").replace(">", "›"),
                "tags": tags, "privacy": form.get("privacy", "private"), "publish_at": form.get("publish_at") or "",
                "made_for_kids": bool(form.get("made_for_kids")), "notify": bool(form.get("notify", True))}
        if meta["privacy"] not in ("private", "unlisted", "public"):
            meta["privacy"] = "private"
        if form.get("thumbnail"):
            from . import thumbs
            t = thumbs.paths(p)["use"]
            meta["thumbnail"] = str(t) if t.exists() else ""
        from . import youtube
        st = youtube.status()
        if not st["signed_in"]:
            return {"ok": False, "error": st["error"] or "Not signed in to YouTube. Sign in in Settings → YouTube."}
        return {"ok": True, "id": self._jobs.add_upload(p, meta)}

    @staticmethod
    def _merged_game(p):
        """Full game name of a merged video, from the shorts listed in its edit plan."""
        try:
            side = json.loads(p.with_suffix(".json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        game = library._game_of([c.get("file") for c in side.get("clips", [])])
        return game if game and game != "Other" else None

    # ------------------------------------------------------------ jobs
    def jobs(self):
        added, self._added = self._added, []
        return {"jobs": self._jobs.snapshot(), "watch": self._watcher.status(), "music_added": added,
                "rec": self._rec.status()}

    # ------------------------------------------------------------ recording (AMD Adrenalin hotkey)
    def rec_toggle(self):
        return self._rec.toggle()

    def rec_status(self):
        return self._rec.status()

    def rec_info(self):
        return self._rec.info()

    def setup_check(self):
        """First-run checklist: [{id, ok, title, detail}] (what's ready and what to do)."""
        import paths
        from . import youtube
        out = []
        det = recorder.detect()
        b = recorder.backend()
        out.append({"id": "recorder", "ok": bool(det["suggested"]) and b.running(),
                    "title": f"Recorder: {b.label}",
                    "detail": (f"Found {', '.join(det['gpus']) or 'no graphics card info'}. "
                               + ("It's running." if b.running() else f"Open {b.app} so the Record button works."))})
        rec_out = b.output_dir()
        out.append({"id": "folders", "ok": RECORDINGS_ROOT.exists(),
                    "title": "Recordings folder",
                    "detail": f"{RECORDINGS_ROOT}" + ("" if not rec_out else
                              (" (the recorder saves here too)." if Path(rec_out).resolve() == RECORDINGS_ROOT.resolve()
                               else f". Your recorder saves to {rec_out}: use that folder below."))})
        st = ai.status()
        if st["mode"] == "key":
            ok, detail = st["key"]["set"], ("API key saved." if st["key"]["set"] else "Paste your Anthropic API key below.")
        else:
            a = ai.auth_status()
            ok = a.get("logged_in", False)
            detail = f"Signed in as {a.get('email')}." if ok else "Sign in with your Claude account below."
        if not st["claude_found"]:
            ok, detail = False, "Claude Code isn't installed. Run the installer again and tick 'Install Claude Code'."
        out.append({"id": "ai", "ok": ok, "title": "AI for highlight runs", "detail": detail})
        y = youtube.status()
        out.append({"id": "youtube", "ok": y.get("signed_in", False), "optional": True, "title": "YouTube (optional)",
                    "detail": f"Signed in as {y['channel']['title']}." if y.get("signed_in") else
                    ("Sign in with Google below to upload from the app." if y.get("client") else
                     "Not available in this copy of the app.")})
        try:
            ff = run([paths.FFMPEG, "-version"], timeout=20).returncode == 0
        except OSError:
            ff = False
        enc = paths.video_encoder() if ff else None
        out.append({"id": "tools", "ok": ff, "title": "Video tools",
                    "detail": f"ffmpeg works; encoding with the {paths.ENCODER_NAMES.get(enc, enc)}." if ff else
                    "ffmpeg is missing. Reinstall Content Studio."})
        return out

    def rec_set_recorder(self, rid):
        """Switch between AMD Adrenalin and the NVIDIA App. The hotkey follows when it was the
        other recorder's default."""
        if rid not in recorder.BACKENDS:
            return self._rec.info()
        old = recorder.BACKENDS.get(SETTINGS.get("recorder"))
        if not SETTINGS.get("rec_hotkey") or (old and SETTINGS.get("rec_hotkey") == old.default_hotkey):
            SETTINGS["rec_hotkey"] = recorder.BACKENDS[rid].default_hotkey
        SETTINGS["recorder"] = rid
        save_settings(SETTINGS)
        return self._rec.info()

    def rec_use_output(self):
        """Use the recorder's own save folder as the recordings folder (takes effect after a restart)."""
        out = recorder.output_dir()
        if out:
            SETTINGS["recordings_root"] = out
            save_settings(SETTINGS)
        return out

    # ------------------------------------------------------------ rerun a processed recording
    def _old_shorts(self, rec):
        r"""Folders under E:\Highlights that hold this recording's shorts: the ledger's clips
        folder and E:\Highlights\<game>\<recording name> (earlier reruns sit inside it as v2...)."""
        led = ledger.load()
        e = led["recordings"].get(ledger.key_of(rec)) or {}
        found = []
        cands = [Path(e["clips_dir"])] if e.get("clips_dir") else []
        cands += [d for d in HIGHLIGHTS_ROOT.glob(f"*/{rec.stem}") if d.is_dir()]
        for d in cands:
            if not d.exists() or not is_inside(d, [HIGHLIGHTS_ROOT]) or d.resolve() == HIGHLIGHTS_ROOT.resolve():
                continue
            if any(d.resolve() == f.resolve() or f.resolve() in d.resolve().parents for f in found):
                continue  # already covered by a parent folder
            found = [f for f in found if d.resolve() not in f.resolve().parents] + [d]
        return found

    # ------------------------------------------------------------ thumbnails
    # You pick the frame, style and title; nothing here uses Claude.
    def _merged_video(self, path):
        p = Path(path)
        if not (is_inside(p, [merged_root()]) and p.exists()):
            raise ValueError("That merged video isn't in the Merged folder.")
        if not p.with_suffix(".json").exists():
            raise ValueError("This video has no edit plan (.json), so its clips are unknown.")
        return p

    def thumb_prepare(self, path):
        """Frames to choose from (grabbed on first open, a few seconds) and the saved thumbnail."""
        from . import thumbs
        try:
            p = self._merged_video(path)
            data = thumbs.prepare(p)
        except Exception as e:
            return {"ok": False, "error": str(e)}
        saved = thumbs.info(p)
        if saved and saved.get("old"):
            saved = None
        if not data["candidates"]:
            return {"ok": False, "error": "No usable frames in the clips."}
        return {"ok": True, **data, "saved": saved}

    def title_ideas(self, path, fmt=None, seed=0):
        """Recommended YouTube titles from what the merged video contains (no Claude)."""
        from . import titles
        try:
            return {"ok": True, "ideas": titles.ideas(self._merged_video(path), fmt, int(seed or 0))}
        except Exception as e:
            return {"ok": False, "error": str(e), "ideas": []}

    def thumb_preview(self, path, pick):
        """Both styles of one frame, rendered into the work folder (about half a second)."""
        from . import thumbs
        try:
            out = thumbs.preview(self._merged_video(path), int(pick))
            return {"ok": True, **out}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def thumb_frame_at(self, path, at):
        """Add the frame at `at` seconds of the merged video as a candidate frame."""
        from . import thumbs
        try:
            return {"ok": True, "cand": thumbs.add_frame(self._merged_video(path), float(at))}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def thumb_cleanup(self, path):
        """The thumbnail dialog closed: delete the frames picked by time that weren't saved."""
        from . import thumbs
        try:
            return {"ok": True, "removed": thumbs.prune(self._merged_video(path))}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def thumb_save(self, path, pick, layout, title):
        """Make it the video's thumbnail: shown on the card and sent with the YouTube upload."""
        from . import thumbs
        try:
            thumbs.save(self._merged_video(path), int(pick), layout, title)
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}


    def rerun_info(self, path):
        rec = Path(path)
        if not (is_inside(rec, [RECORDINGS_ROOT]) and rec.exists()):
            return {"ok": False, "error": "The recording isn't in the recordings folder any more."}
        folders = self._old_shorts(rec)
        shorts = [f for d in folders for f in d.rglob("*.mp4")]
        lower = {str(f).lower() for f in shorts}
        merged = [m["name"] for m in library.scan_merged() if any(str(c).lower() in lower for c in m["clips"])]
        return {"ok": True, "folders": [str(d) for d in folders], "shorts": len(shorts),
                "size": sum(f.stat().st_size for f in shorts), "merged": merged}

    def rerun_highlights(self, path):
        rec = Path(path)
        info = self.rerun_info(path)
        if not info["ok"]:
            return info
        led = ledger.load()
        key = ledger.key_of(rec)
        status = ledger.classify(rec, led["recordings"].get(key))
        if status in ("processing", "recording"):
            return {"ok": False, "error": f"Can't rerun while the recording is {status}."}
        if any(j["kind"] == "highlight" and j["path"].lower() == str(rec).lower() and j["state"] in ("queued", "running")
               for j in self._jobs.snapshot()):
            return {"ok": False, "error": "A highlight run for this recording is already queued."}
        for d in info["folders"]:
            if not ledger.recycle(d):
                return {"ok": False, "error": f"Couldn't move {d} to the Recycle Bin. Is a file in it open?"}
        led = ledger.load()
        led["recordings"].pop(key, None)  # same as `ledger.py reset`: treated as new
        ledger.save(led)
        if not self._jobs.add_highlight(str(rec), rec.parent.name):
            return {"ok": False, "error": "The old shorts were removed, but the run couldn't be queued. Use Make highlights."}
        return {"ok": True, "removed": info["shorts"]}

    def _hl_items(self, paths):
        items = []
        for p in paths:
            pp = Path(p)
            if is_inside(pp, [RECORDINGS_ROOT]) and pp.exists():
                light = scripted_game(pp.parent.name) and SETTINGS.get("valorant_model", "sonnet") == "sonnet"
                fam = "sonnet" if light else usage_guard.default_family()
                items.append({"path": str(pp), "game": pp.parent.name, "family": fam})
        return items

    def highlight_preflight(self, paths):
        """Estimate the selected recordings against what is left, before anything starts.
        {use, label, fits, blocked, each, reason, resets, state, alt}"""
        items = self._hl_items(paths)
        use = ai.mode()
        try:
            env, info = ai.run_env(use)
        except RuntimeError as e:
            return {"ok": False, "error": str(e)}
        acc = info.get("account")
        g = usage_guard.check(items, use, acc, env)
        g.update(ok=True, label=info["label"], thb_per_usd=SETTINGS.get("thb_per_usd") or 34)
        if g["blocked"] and use == "signin" and ai.get_key():
            alt = usage_guard.check([i for i in items if i["path"] in g["blocked"]], "key")
            g["alt"] = {"use": "key", "fits": alt["fits"], "each": alt["each"], "reason": alt["reason"],
                        "auto": bool(SETTINGS.get("ai_key_fallback"))}
        return g

    def make_highlights(self, paths, opts=None):
        """opts: {use: "key"|"signin", hold: [paths to queue until the limit resets], until}"""
        opts = opts or {}
        hold = {str(x).lower() for x in opts.get("hold") or []}
        n = 0
        for it in self._hl_items(paths):
            jid = self._jobs.add_highlight(it["path"], it["game"], ai_use=opts.get("use"))
            if jid:
                n += 1
                if it["path"].lower() in hold:
                    self._jobs.hold(jid, opts.get("reason") or "Waiting for your usage limit to reset", opts.get("until"))
        return n

    def release_job(self, jid, use=None):
        return self._jobs.release(jid, use)

    def usage_now(self):
        """For the top bar: the sign-in's last known 5-hour / weekly use, or this month's API spend.
        Never makes a call (no refresh)."""
        use = ai.mode()
        if use == "key":
            return {"use": "key", "spent_usd": usage_guard.month_spend(usage_guard.history(refresh=False)),
                    "budget_thb": SETTINGS.get("guard_budget_thb") or 0, "thb_per_usd": SETTINGS.get("thb_per_usd") or 34}
        cur = usage_guard.current(ai.account()["id"], allow_refresh=False)
        return {"use": "signin", "now": cur}

    def guard_set(self, patch):
        """Usage guard settings: monthly budget (THB), credit left (USD, or None), refresh calls."""
        for k, v in (patch or {}).items():
            if k == "guard_budget_thb":
                SETTINGS[k] = max(0, int(v or 0))
            elif k == "guard_credit_usd":
                SETTINGS[k] = None if v in (None, "") else max(0.0, float(v))
            elif k in ("guard_refresh",):
                SETTINGS[k] = bool(v)
        save_settings(SETTINGS)
        return {k: SETTINGS.get(k) for k in ("guard_budget_thb", "guard_credit_usd", "guard_refresh")}

    def cancel_job(self, jid):
        return self._jobs.cancel(jid)

    def retry_job(self, jid):
        """Run a failed merge or upload again with the same settings."""
        nid = self._jobs.retry(jid)
        return {"ok": bool(nid), "id": nid,
                "error": None if nid else "This job can't be retried (it was started by an older app version)."}

    def clear_jobs(self):
        self._jobs.clear_finished()

    def running_jobs(self):
        return sum(1 for j in self._jobs.snapshot() if j["state"] in ("queued", "running"))

    def stop_all(self):
        for j in self._jobs.snapshot():
            if j["state"] in ("queued", "running"):
                self._jobs.cancel(j["id"])
        if not self._jobs.wait_idle(15):  # cleanup didn't finish: free the recordings directly
            for j in self._jobs.snapshot():
                if j["state"] == "running" and j["kind"] == "highlight":
                    self._jobs._release(j["path"], "Stopped because Content Studio was closed")
        self._jobs._save()

    # ------------------------------------------------------------ delete (Recycle Bin)
    def trash(self, kind, paths):
        results = []
        if kind == "footage":
            ok_paths = [p for p in paths if is_inside(p, [RECORDINGS_ROOT])]
            results = ledger.trash_files(ok_paths)
        elif kind in ("shorts", "merged"):
            root = HIGHLIGHTS_ROOT if kind == "shorts" else merged_root()
            side = ".txt" if kind == "shorts" else ".json"
            for p in paths:
                p = Path(p)
                if not is_inside(p, [root]) or p.suffix.lower() != ".mp4":
                    results.append({"path": str(p), "ok": False, "reason": "outside its folder", "size": 0})
                    continue
                size = p.stat().st_size if p.exists() else 0
                ok = ledger.recycle(p) if p.exists() else False
                if ok and p.with_suffix(side).exists():
                    ledger.recycle(p.with_suffix(side))
                if ok and kind == "merged":  # its thumbnail files go with it
                    from . import thumbs
                    for f in thumbs.files(p):
                        if f.exists():
                            ledger.recycle(f)
                results.append({"path": str(p), "ok": ok, "reason": "" if ok else "Windows did not move it",
                                "size": size})
        elif kind == "music":
            results = music.delete_tracks(paths)
        return results

    # ------------------------------------------------------------ merge
    def _merge_args(self, o, out, plan_json=None):
        clips = [c for c in o.get("clips", []) if is_inside(c, [HIGHLIGHTS_ROOT]) and Path(c).exists()]
        # an Arena Breakout raid clip (abi_plan.py) is a whole video on its own: merged alone in
        # the story style (long 16:9, calm cuts, music out of the fights, chapters)
        raid = len(clips) == 1 and library.clip_type(clips[0]) == "raid"
        if len(clips) < 2 and not raid:
            raise ValueError("Add at least 2 shorts to the queue (or one Arena Breakout raid).")
        if raid:
            args = [str(out), *clips, "--format", "long", "--style", "story"]
        else:
            args = [str(out), *clips, "--order", "given", "--format", o.get("fmt", "short"),
                    "--style", o.get("style") if o.get("style") in STYLES else "auto", *bookend_args(o)]
            # Shorts: the 4:5 crop cuts the kill feed off, so lay it over the top band around
            # each kill (CS2 and Valorant; other games are left as they are)
            if o.get("fmt", "short") == "short" and o.get("killfeed", True):
                args.append("--killfeed")
        if o.get("hq"):
            args.append("--hq")
        # sound mix presets. The music level is set relative to the gameplay's measured
        # loudness (merge_highlights.py --music-level), because NCS tracks are mastered very
        # differently (one measured -3.6 LUFS vs ~-13 for clips). mvol 100% = as loud as
        # the game, 50% = half the amplitude (-6 dB).
        import math
        rel = str(round(20 * math.log10(max(5, min(200, float(o.get("mvol") or 50))) / 100), 1))
        if raid:   # a quiet bed: the slider's 50% = 20 dB under the game (14 dB lower than montages)
            rel = str(round(float(rel) - 14, 1))
        mix = {"music": ["--music-level", rel, "--game-volume", "1.0", "--no-duck"],
               "musiconly": ["--music-volume", "-2", "--game-volume", "0", "--no-duck"],
               "balanced": ["--music-level", rel]}.get(o.get("mix", "music"), [])
        args += mix
        # overall loudness of the finished video. 100% = -14 LUFS (YouTube's reference level),
        # 50% = half the amplitude = -20 LUFS. YouTube turns loud uploads down but never turns
        # quiet ones up, so a quieter master also plays quieter there.
        ovol = max(25, min(100, float(o.get("ovol") or 50)))
        args += ["--lufs", str(round(-14 + 20 * math.log10(ovol / 100), 1))]
        track = self._pick_music(o.get("music", "any"))
        if track:
            args += ["--music", track]
            ms = o.get("music_start")
            # an auto-fill window (the drop) only belongs to the track it was made for
            if isinstance(ms, (int, float)) and ms >= 0 and o.get("music") not in (None, "any"):
                args += ["--music-start", f"{float(ms):.3f}"]
        if plan_json:
            args += ["--dry-run", "--plan-json", str(plan_json), "--seed", "7"]
        return args, clips, track

    def _pick_music(self, choice):
        tracks = [t for t in music.list_tracks() if t["credit_state"] != "missing"]
        if choice and choice != "any":
            t = next((t for t in tracks if t["path"] == choice), None)
            if not t:
                raise ValueError("That track needs a credit line first (Music page).")
            return t["path"]
        if not tracks:
            raise ValueError("Add at least one track with a credit line on the Music page first.")
        return random.choice(tracks)["path"]

    def merge(self, o):
        try:
            name = _safe_name(o.get("name"))
            out = merged_root() / f"{name}.mp4"
            args, clips, track = self._merge_args(o, out)
            merged_root().mkdir(parents=True, exist_ok=True)
            jid = self._jobs.add_merge(out, clips, args, name, track)
            return {"ok": True, "id": jid}
        except ValueError as e:
            return {"ok": False, "error": str(e)}

    def preview(self, o):
        try:
            plan = DATA / "tmp" / f"plan-{int(time.time() * 1000)}.json"
            args, clips, track = self._merge_args(o, DATA / "tmp" / "preview.mp4", plan)
            if o.get("fit") and "--order" in args:   # reorder the shorts to the music (not a raid)
                args += ["--fit-music"] + (["--keep-ends"] if o.get("keep_ends") else [])
            r = run([PYTHON, str(PIPE / "merge_highlights.py"), *args], timeout=600, cwd=str(PIPE))
            if not plan.exists():
                return {"ok": False, "error": (r.stdout + r.stderr).strip()[-600:] or "Preview failed"}
            data = json.loads(plan.read_text(encoding="utf-8"))
            plan.unlink(missing_ok=True)
            data["ok"] = True
            data["log"] = [l for l in r.stdout.splitlines() if l.strip().startswith("over ")]
            return data
        except ValueError as e:
            return {"ok": False, "error": str(e)}

    # ------------------------------------------------------------ auto-fill
    def autofill_info(self):
        """Games that have favorites (with unused counts per format: 9:16 Shorts and 16:9 are
        tracked separately) and the tracks auto-fill can use."""
        used = library.usage_by_format()
        games = {}
        for s in library.scan_shorts():
            for c in s["clips"]:
                if c["fav"]:
                    g = games.setdefault(s["game"], {"game": s["game"], "fav": 0, "unused_short": 0, "unused_long": 0,
                                                             "fav_len": 0.0, "unused_short_len": 0.0, "unused_long_len": 0.0})
                    n = float(c.get("len") or 0)
                    g["fav"] += 1
                    g["fav_len"] += n
                    u = used.get(c["path"].lower()) or {}
                    if not u.get("short"):
                        g["unused_short"] += 1
                        g["unused_short_len"] += n
                    if not u.get("long"):
                        g["unused_long"] += 1
                        g["unused_long_len"] += n
        def mtime(p):
            try:
                return Path(p).stat().st_mtime
            except OSError:
                return 0
        # most recently added first (music.json "added", then the file time for ties)
        usable = sorted((t for t in music.list_tracks() if t["credit_state"] != "missing"),
                        key=lambda t: (t.get("added") or "", mtime(t["path"])), reverse=True)
        tracks = [{"path": t["path"], "title": t.get("title") or t["file"], "artist": t.get("artist") or "",
                   "len": t["len"], "added": t.get("added")} for t in usable]
        self._with_usage(tracks)
        return {"games": sorted(games.values(), key=lambda g: g["game"].lower()), "tracks": tracks}

    def autofill_map(self, track):
        """A track's energy per bar and its drops (for the strip in the auto-fill dialog)."""
        if not is_inside(track, [music_root()]) or not Path(track).exists():
            return {"ok": False, "error": "Track not found."}
        out = DATA / "tmp" / f"af-map-{int(time.time() * 1000)}.json"
        try:
            r = run([PYTHON, str(PIPE / "autofill.py"), "--map-only", "--music", track, "--json", str(out)],
                    timeout=300, cwd=str(PIPE))
            if not out.exists():
                return {"ok": False, "error": (r.stdout + r.stderr).strip()[-400:] or "Couldn't read the track"}
            return json.loads(out.read_text(encoding="utf-8"))
        finally:
            out.unlink(missing_ok=True)

    def autofill(self, o):
        """Run autofill.py: favorites of one game that fill the track. o = {game, music, fmt,
        length, style, seed, section, pin, exclude, slot}."""
        game = o.get("game") or ""
        track = o.get("music") or ""
        t = next((t for t in music.list_tracks() if t["path"] == track), None)
        if not t:
            return {"ok": False, "error": "Pick a track first."}
        if t["credit_state"] == "missing":
            return {"ok": False, "error": "That track needs a credit line first (Music page)."}
        fmt = "long" if o.get("fmt") == "long" else "short"
        used = library.usage_counts(fmt)   # only merges of the same format count as used
        rows = [{"path": c["path"], "used": used.get(c["path"].lower(), 0)}
                for s in library.scan_shorts() if s["game"] == game for c in s["clips"] if c["fav"]]
        if len(rows) < 2:
            return {"ok": False, "error": f"Star at least 2 {game} shorts as favorites first."}
        stamp = int(time.time() * 1000)
        cj, out = DATA / "tmp" / f"af-in-{stamp}.json", DATA / "tmp" / f"af-out-{stamp}.json"
        cj.write_text(json.dumps(rows), encoding="utf-8")
        args = [PYTHON, str(PIPE / "autofill.py"), "--clips", str(cj), "--music", track,
                "--format", "long" if o.get("fmt") == "long" else "short",
                "--style", o.get("style") if o.get("style") in STYLES else "auto", *bookend_args(o),
                "--length", str(float(o.get("length") or 60)), "--seed", str(int(o.get("seed") or 1)),
                "--section", str(int(o.get("section") or 0)),
                "--grouping", "mix" if o.get("grouping") == "mix" else "group", "--json", str(out)]
        if o.get("anchor") is not None and o.get("fmt") != "long":
            args += ["--anchor", str(max(0.0, float(o["anchor"])))]
        pin = [p for p in o.get("pin") or [] if is_inside(p, [HIGHLIGHTS_ROOT])]
        excl = [p for p in o.get("exclude") or [] if is_inside(p, [HIGHLIGHTS_ROOT])]
        if pin:
            args += ["--pin", *pin]
            if o.get("slot") is not None:
                args += ["--slot", str(int(o["slot"]))]
        if excl:
            args += ["--exclude", *excl]
        try:
            r = run(args, timeout=600, cwd=str(PIPE))
            if not out.exists():
                return {"ok": False, "error": (r.stdout + r.stderr).strip()[-600:] or "Auto-fill failed"}
            data = json.loads(out.read_text(encoding="utf-8"))
            data["game"] = game
            return data
        finally:
            cj.unlink(missing_ok=True)
            out.unlink(missing_ok=True)

    # ------------------------------------------------------------ vertical shorts from a merged video
    # Make shorts (Merged page): a few 9:16 Shorts from one merged 16:9 video. Each one is an
    # auto-fill of that video's own shorts (best scores first, in any order) on another part of
    # the song, then an ordinary merge job. Nothing here calls Claude.
    def _merged_by_id(self, mid):
        return next((m for m in library.scan_merged() if m["id"] == mid and not m.get("parent")), None)

    def _mshorts_tracks(self, m, choice, count):
        """One track per Short: the video's own track ('same'), a track you picked, or a shuffle
        (different tracks while there are enough)."""
        tracks = [t["path"] for t in music.list_tracks() if t["credit_state"] != "missing"]
        if not tracks:
            raise ValueError("Add at least one track with a credit line on the Music page first.")
        if choice in (None, "", "same"):
            own = next((t for t in tracks if m.get("music") and t.lower() == str(Path(m["music"])).lower()), None)
            if not own:
                raise ValueError("This video's track isn't in your music library with a credit line any more. "
                                 "Pick another track.")
            return [own] * count
        if choice == "any":
            pool = random.sample(tracks, len(tracks))
            return [pool[k % len(pool)] for k in range(count)]
        if choice not in tracks:
            raise ValueError("That track needs a credit line first (Music page).")
        return [choice] * count

    def _autofill_run(self, rows, track, o, length, seed, section, exclude=(), anchor=None):
        """autofill.py on these rows as a 9:16 Short, from any match, best shorts first."""
        stamp = f"{int(time.time() * 1000)}-{random.randrange(10 ** 6)}"
        cj, out = DATA / "tmp" / f"ms-in-{stamp}.json", DATA / "tmp" / f"ms-out-{stamp}.json"
        cj.parent.mkdir(parents=True, exist_ok=True)
        cj.write_text(json.dumps(rows), encoding="utf-8")
        args = [PYTHON, str(PIPE / "autofill.py"), "--clips", str(cj), "--music", track, "--format", "short",
                "--style", o.get("style") if o.get("style") in STYLES else "auto", *bookend_args(o),
                "--length", str(length), "--seed", str(seed), "--section", str(section),
                "--any-match", "--grouping", "mix", "--json", str(out)]
        if exclude:
            args += ["--exclude", *exclude]
        if anchor is not None:
            args += ["--anchor", f"{float(anchor):.3f}"]
        try:
            r = run(args, timeout=600, cwd=str(PIPE))
            if not out.exists():
                return {"ok": False, "error": (r.stdout + r.stderr).strip()[-600:] or "Auto-fill failed"}
            res = json.loads(out.read_text(encoding="utf-8"))
            res["anchor"] = anchor
            return res
        finally:
            cj.unlink(missing_ok=True)
            out.unlink(missing_ok=True)

    def _mshort_one(self, clips, track, o, length, k, others, section, anchor=None):
        """Short number k: its own part of the song (the k-th best drop of the track) and, when the
        video has enough shorts, none of the shorts the other Shorts use. With too few left, shorts
        may repeat, but never the same set and preferably not the same opener."""
        rows = [{"path": c, "used": 0} for c in clips]   # a merged video's shorts are all fair game
        seed = int(o.get("seed") or 1) + 31 * k
        taken = {c["path"].lower() for p in others for c in p["clips"]}
        sets = [frozenset(c["path"].lower() for c in p["clips"]) for p in others]
        openers = {p["clips"][0]["path"].lower() for p in others if p.get("clips")}
        tries = []
        free = [c for c in clips if c.lower() not in taken]
        if taken and len(free) >= 2:
            tries.append((seed, [c for c in clips if c.lower() in taken]))
        tries += [(seed + 7 * i, []) for i in range(4)]
        best = None
        for sd, excl in tries:
            res = self._autofill_run(rows, track, o, length, sd, section, excl, anchor)
            if not res.get("ok"):
                if best is None:
                    best = res
                continue
            key = frozenset(c["path"].lower() for c in res["clips"])
            # rank: a set no other Short has, fits the length, its own opener
            rank = (key not in sets, bool(res.get("fits")), res["clips"][0]["path"].lower() not in openers)
            if best is None or not best.get("ok") or rank > best["_rank"]:
                best = {**res, "_rank": rank}
            if all(rank):
                break
        if best and best.get("ok"):
            best.pop("_rank", None)
            best["index"] = k
        return best

    def mshorts_plan(self, o):
        """Plan vertical Shorts from a merged 16:9 video. o = {id, length, count, music
        ('same' | 'any' | track path), style, intro, outro, seed}; with `redo` (an index) and
        `plans` (the current plans), only that Short is planned again (Another mix)."""
        try:
            m = self._merged_by_id(o.get("id"))
            if not m:
                return {"ok": False, "error": "That merged video is gone. Refresh the Merged page."}
            clips = [c for c in m["clips"] if c and is_inside(c, [HIGHLIGHTS_ROOT]) and Path(c).exists()]
            if len(clips) < 2:
                return {"ok": False, "error": f"Only {len(clips)} of this video's {len(m['clips'])} shorts still "
                                              "exist, and a Short needs at least 2."}
            length = max(15.0, min(60.0, float(o.get("length") or 60)))
            redo = o.get("redo")
            if redo is not None:
                plans = list(o.get("plans") or [])
                k = int(redo)
                if not 0 <= k < len(plans):
                    return {"ok": False, "error": "That Short isn't in the plan any more."}
                track = plans[k]["music"]
                res = self._mshort_one(clips, track, o, length, k, [p for i, p in enumerate(plans) if i != k],
                                       int(plans[k].get("section") or 0), plans[k].get("anchor"))
                if not res or not res.get("ok"):
                    return res or {"ok": False, "error": "Auto-fill failed"}
                plans[k] = res
            else:
                count = max(1, min(5, int(o.get("count") or 3)))
                tracks = self._mshorts_tracks(m, o.get("music"), count)
                plans = []
                for k in range(count):
                    # each Short on a track gets its next-best drop; when the drops run out, the
                    # loud part of the song the earlier Shorts overlap least
                    same = [p for p in plans if p["music"] == tracks[k]]
                    n_sec = max(1, int(same[0].get("sections") or 1)) if same else 1
                    anchor = None
                    if len(same) >= n_sec:
                        anchor = _loud_anchor(same[0].get("music_map"),
                                              [(p["music_start"], p["music_end"]) for p in same], length)
                    res = self._mshort_one(clips, tracks[k], o, length, k, plans, len(same) % n_sec, anchor)
                    if not res or not res.get("ok"):
                        err = (res or {}).get("error") or "Auto-fill failed"
                        return {"ok": False, "error": f"Short {k + 1}: {err}", "plans": plans}
                    plans.append(res)
            return {"ok": True, "plans": plans, "shorts": len(clips), "missing": len(m["clips"]) - len(clips),
                    "name": m["name"]}
        except ValueError as e:
            return {"ok": False, "error": str(e)}

    def mshorts_make(self, o):
        """Queue one 9:16 merge per planned Short, into <merged root>/Shorts/<video name>/.
        o = {id, plans: [{clips: [path], music, music_start}], hq, style, intro, outro, mix, mvol, ovol}."""
        m = self._merged_by_id(o.get("id"))
        if not m:
            return {"ok": False, "error": "That merged video is gone. Refresh the Merged page."}
        folder = library.merged_shorts_dir(m["path"])
        folder.mkdir(parents=True, exist_ok=True)
        base_name = _safe_name(m["name"])[:60].rstrip()
        pat = re.compile(re.escape(base_name) + r" - Short (\d+)", re.I)
        used_n = [int(x.group(1)) for f in [*folder.glob("*.mp4"), *(Path(j.get("path") or "") for j in self._jobs.jobs)]
                  if Path(f).parent == folder and (x := pat.fullmatch(Path(f).stem))]
        n = max(used_n, default=0)
        ids = []
        try:
            for p in o.get("plans") or []:
                n += 1
                name = f"{base_name} - Short {n}"
                out = folder / f"{name}.mp4"
                mo = {**o, "clips": [c["path"] if isinstance(c, dict) else c for c in p.get("clips") or []],
                      "fmt": "short", "music": p.get("music"), "music_start": p.get("music_start")}
                args, clips, track = self._merge_args(mo, out)
                ids.append(self._jobs.add_merge(out, clips, args, name, track))
        except ValueError as e:
            return {"ok": False, "error": str(e), "ids": ids}
        if not ids:
            return {"ok": False, "error": "Nothing to make."}
        return {"ok": True, "ids": ids, "folder": str(folder)}

    # ------------------------------------------------------------ music
    def _with_usage(self, tracks):
        try:
            used = library.music_usage(music_root())
        except Exception:  # usage is a hint only; never block the music list on it
            used = {}
        for t in tracks:
            t["used"] = used.get(str(Path(t["path"])).lower()) or {"short": 0, "long": 0}
        return tracks

    def music_list(self):
        return self._with_usage(music.list_tracks())

    def music_save(self, file, title, artist, source, credit, no_credit):
        music.save_credit(file, title, artist, source, credit, no_credit)
        return True

    def music_import(self):
        import webview
        r = self._window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=True,
                                            file_types=("Music files (*.mp3;*.m4a;*.aac;*.wav;*.flac;*.ogg;*.opus)",))
        return music.import_files(r or [])

    def ncs_search(self, q, rank=False):
        """NCS search. rank: sorted by how much each result is like your library (match %)."""
        try:
            items = music.ncs_search_rich(q)
            if rank and items:
                prof = self._taste_profile()
                if prof:
                    for c in items:
                        c.update(music.score(c, prof))
                    items.sort(key=lambda c: -c["match"])
            return {"ok": True, "items": items}
        except Exception as e:
            return {"ok": False, "error": f"Couldn't reach ncs.io ({type(e).__name__}). Check the internet connection."}

    def _library_with_use(self):
        tracks = self._with_usage(music.list_tracks())
        for t in tracks:
            u = t.get("used") or {}
            t["used"] = (u.get("short", 0) + u.get("long", 0)) if isinstance(u, dict) else int(u or 0)
        return tracks

    def _taste_profile(self):
        if getattr(self, "_taste", None) is None:
            self.ncs_for_you()
        return (getattr(self, "_taste", None) or {}).get("_prof")

    def ncs_playlists(self):
        try:
            return {"ok": True, "items": music.ncs_playlists()}
        except Exception as e:
            return {"ok": False, "error": f"Couldn't reach ncs.io ({type(e).__name__}). Check the internet connection."}

    def ncs_playlist(self, slug, rank=False):
        """A playlist's tracks; every track gets a match % against your library, and rank sorts by it."""
        try:
            pl = music.ncs_playlist(slug)
            items = [dict(c) for c in pl["items"]]
            prof = self._taste_profile()
            if prof:
                for c in items:
                    c.update(music.score(c, prof))
                if rank:
                    items.sort(key=lambda c: -c["match"])
            return {"ok": True, "slug": pl["slug"], "title": pl["title"], "total": pl["total"], "items": items}
        except ValueError as e:
            return {"ok": False, "error": str(e)}
        except Exception as e:
            return {"ok": False, "error": f"Couldn't reach ncs.io ({type(e).__name__}). Check the internet connection."}

    def ncs_for_you(self):
        """Suggestions like the tracks in your library (NCS "More like this" shelves, ranked)."""
        try:
            r = music.taste(self._library_with_use())
            self._taste = r
            if not r["profile"]:
                return {"ok": False, "error": "No NCS tracks in your library yet. Get a few, then come back."}
            return {"ok": True, "items": r["items"], "profile": r["profile"]}
        except Exception as e:
            return {"ok": False, "error": f"Couldn't reach ncs.io ({type(e).__name__}). Check the internet connection."}

    def ncs_track(self, slug):
        try:
            return {"ok": True, **music.ncs_track(slug)}
        except Exception as e:
            return {"ok": False, "error": f"Couldn't load the track page ({type(e).__name__})."}

    def ncs_get(self, item):
        info = self.ncs_track(item["slug"])
        credit = info.get("credit") if info.get("ok") else ""
        if not credit:
            credit = f"Song: {item['artist']} - {item['title']}\nMusic provided by NoCopyrightSounds\n" \
                     f"Free Download/Stream: https://ncs.io/{item['slug']}"
        self._watcher.expect_ncs({"slug": item["slug"], "title": item["title"], "artist": item["artist"],
                                  "credit": credit, "url": f"https://ncs.io/{item['slug']}"})
        music.open_url(f"https://ncs.io/{item['slug']}")
        return True

    def ncs_cancel(self, slug):
        self._watcher.cancel(slug)
        return True

    def open_ytal(self):
        self._watcher.expect_ytal()
        music.open_url("https://studio.youtube.com/channel/UC/music")
        return True

    def check_link(self, url):
        try:
            return {"ok": True, **music.check_link(url)}
        except ValueError as e:
            return {"ok": False, "error": str(e)}
        except Exception as e:
            return {"ok": False, "error": f"Couldn't read that page ({type(e).__name__})."}
