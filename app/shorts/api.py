"""The bridge the UI calls (window.pywebview.api.<method>)."""
import os
import re
import subprocess
import time
from pathlib import Path

from . import ai
from .common import paths
from . import publish
from . import series as series_mod
from . import problems
from . import titles
from .common import (CHANNELS, CLAUDE, DATA, NO_WINDOW, PIPELINE, PYTHON, RENDER, ROOT, SETTINGS, channel,
                    channel_ids, create_channel, kind_ids, child_env, is_inside, music_root, output_root, read_json, run, save_channel,
                    save_settings, work_root, write_json)
from .jobs import Jobs
from .media_server import TOKEN
from .publish.base import PublishError

VOICES = [  # Gemini TTS prebuilt voices (name, style); the channel picks one
    ("Charon", "Informative"), ("Sadaltager", "Knowledgeable"), ("Gacrux", "Mature"), ("Iapetus", "Clear"),
    ("Enceladus", "Breathy"), ("Algenib", "Gravelly"), ("Rasalgethi", "Informative"), ("Schedar", "Even"),
    ("Orus", "Firm"), ("Alnilam", "Firm"), ("Kore", "Firm"), ("Fenrir", "Excitable"), ("Puck", "Upbeat"),
    ("Zephyr", "Bright"), ("Aoede", "Breezy"), ("Achernar", "Soft"), ("Sulafat", "Warm"),
    ("Vindemiatrix", "Gentle"), ("Despina", "Smooth"), ("Algieba", "Smooth"), ("Erinome", "Clear"),
    ("Umbriel", "Easy-going"), ("Callirrhoe", "Easy-going"), ("Leda", "Youthful"), ("Autonoe", "Bright"),
    ("Laomedeia", "Upbeat"), ("Pulcherrima", "Forward"), ("Achird", "Friendly"), ("Zubenelgenubi", "Casual"),
    ("Sadachbia", "Lively")]


class Api:
    def __init__(self, port):
        self._port = port
        self._window = None
        self._jobs = Jobs()

    def _bind(self, window):
        self._window = window

    # ------------------------------------------------------------ basics
    def init(self):
        return {"port": self._port, "token": TOKEN, "settings": SETTINGS, "channel": channel(),
                "channels": [channel(c) for c in channel_ids()], "voices": VOICES,
                "claude": {"path": CLAUDE, "found": Path(CLAUDE).exists()},
                "roots": {"output": str(output_root()), "music": str(music_root()), "work": str(work_root())}}

    def set_fullscreen(self, on):
        on = bool(on)
        if self._window and on != getattr(self, "_fs", False):
            self._window.toggle_fullscreen()
            self._fs = on
        return on

    def settings_set(self, patch):
        for k, v in (patch or {}).items():
            if k in ("setup_done", "output_root", "music_root", "work_root", "jobs_at_once", "theme", "last_page",
                     "window", "channel", "short_model", "ideas_model", "upload_privacy"):
                SETTINGS[k] = v
        save_settings(SETTINGS)
        return SETTINGS

    def pick_folder(self, key):
        import webview
        if key not in ("output_root", "music_root", "work_root"):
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

    def open_path(self, path):
        p = Path(path)
        if (is_inside(p) or is_inside(p, [CHANNELS])) and p.exists():
            os.startfile(str(p))

    def open_folder(self, key):
        p = {"output": output_root(), "music": music_root(), "logs": DATA / "logs",
             "channel": Path(channel()["dir"])}.get(key)
        if p:
            p.mkdir(parents=True, exist_ok=True)
            os.startfile(str(p))

    def open_url(self, url):
        if str(url).startswith(("https://studio.youtube.com/", "https://www.youtube.com/", "https://youtube.com/",
                                "https://youtu.be/", "https://console.cloud.google.com/", "https://aistudio.google.com/",
                                "https://console.anthropic.com/", "https://github.com/", "https://images.nasa.gov/",
                                "https://www.facebook.com/", "https://business.facebook.com/", "https://www.instagram.com/",
                                "https://developers.facebook.com/")):
            import webbrowser
            webbrowser.open(url)

    def open_inspiration(self, tid):
        """Opens the post a web idea came from (only the address stored on that title, http/https)."""
        t = titles.get(tid)
        url = ((t or {}).get("inspiration") or {}).get("url", "")
        if url.startswith(("https://", "http://")):
            import webbrowser
            webbrowser.open(url)

    # ------------------------------------------------------------ AI (Claude)
    def ai_status(self):
        return ai.status()

    def ai_auth(self, acc_id=None):
        return ai.auth_status(acc_id)

    def ai_set(self, patch):
        for k, v in (patch or {}).items():
            if k == "ai_mode" and v in ("key", "signin"):
                SETTINGS[k] = v
            elif k == "ai_account" and any(a["id"] == v for a in ai.accounts()):
                SETTINGS[k] = v
        save_settings(SETTINGS)
        return ai.status()

    def ai_set_key(self, key):
        try:
            key = (key or "").strip()
            if key:
                t = ai.test_key(key)
                if not t["ok"]:
                    return {"ok": False, "error": t["error"]}
            ai.set_key(key)
            return {"ok": True, "status": ai.status()}
        except ValueError as e:
            return {"ok": False, "error": str(e)}
        except Exception as e:
            return {"ok": False, "error": f"Couldn't save the key in Windows Credential Manager ({e})."}

    def ai_test_key(self):
        return ai.test_key()

    def ai_login(self, acc_id):
        ai.login(acc_id)
        return True

    # ------------------------------------------------------------ Gemini (voice-over)
    def gemini_status(self):
        return ai.gemini_info()

    def gemini_set_key(self, key):
        try:
            return {"ok": True, "key": ai.set_gemini_key(key)}
        except ValueError as e:
            return {"ok": False, "error": str(e)}
        except Exception as e:
            return {"ok": False, "error": f"Couldn't save the key in Windows Credential Manager ({e})."}

    def tts_test(self, voice=None, text=None):
        """Says a test line with a Gemini voice. {ok, path, error}; the UI plays the file."""
        ch = channel()
        voice = voice or ch.get("voice") or "Charon"
        if not re.fullmatch(r"[A-Za-z]+", voice):
            return {"ok": False, "error": "Unknown voice."}
        text = (text or ch.get("sample_line") or (
                "ลองนึกภาพว่าคุณมี array อยู่หนึ่งชุด แล้วต้องหาเลขสองตัวที่บวกกันได้เก้า <short pause> "
                "เคล็ดลับคือใช้ Hash Map แค่วน loop รอบเดียวก็เจอคำตอบ" if ch.get("language") == "th" else
                "Somewhere out there, a star is collapsing right now. <short pause> "
                "And its light won't reach us for another thousand years."))[:400]
        src = DATA / "tmp" / "voice-test.txt"
        out = DATA / "tmp" / f"voice-test-{voice}-{int(time.time())}.wav"
        src.write_text(text, encoding="utf-8")
        for old in (DATA / "tmp").glob("voice-test-*.wav"):
            old.unlink(missing_ok=True)
        env = child_env()
        g = ai.get_gemini_key()
        if not g:
            return {"ok": False, "error": "Save your Gemini API key first."}
        env["GEMINI_API_KEY"] = g
        r = run([PYTHON, str(PIPELINE / "tts_gemini.py"), str(src), str(out), "--voice", voice,
                 "--model", ch.get("tts_model") or "gemini-3.8-flash-tts", "--style", ch.get("voice_style") or ""],
                timeout=180, env=env, cwd=str(ROOT))
        if r.returncode != 0 or not out.exists():
            lines = (r.stderr or r.stdout or "").strip().splitlines()
            return {"ok": False, "error": lines[-1] if lines else "The voice test failed."}
        return {"ok": True, "path": str(out)}

    # ------------------------------------------------------------ channels
    def channel_get(self, cid=None):
        return channel(cid)

    def channel_switch(self, cid):
        """Make another channel the current one; the UI then reloads everything (titles, series, YouTube)."""
        if cid not in channel_ids():
            return {"ok": False, "error": "That channel doesn't exist."}
        SETTINGS["channel"] = cid
        save_settings(SETTINGS)
        return {"ok": True, **self.init()}

    def channel_templates(self):
        out = []
        for d in sorted((CHANNELS / "_templates").iterdir()) if (CHANNELS / "_templates").is_dir() else []:
            c = read_json(d / "channel.json", {}) or {}
            out.append({"id": d.name, "label": c.get("template_label", d.name), "about": c.get("template_about", ""),
                        "voice": c.get("voice"), "voice_style": c.get("voice_style", ""), "accent": c.get("accent")})
        return out

    def channel_create(self, form):
        try:
            c = create_channel(form.get("name"), form.get("template") or "space", form.get("voice") or "",
                               str(form.get("voice_style") or "")[:300],
                               [t for t in str(form.get("hashtags") or "").replace(",", " ").split() if t][:10],
                               str(form.get("tagline") or "")[:300], form.get("accent") or "")
        except ValueError as e:
            return {"ok": False, "error": str(e)}
        return self.channel_switch(c["id"])

    def channel_save(self, patch):
        return save_channel(channel()["id"], patch)

    def channel_text(self, name):
        """PLAYBOOK.md or LESSONS.md of the current channel (read-only view in the app)."""
        if name not in ("PLAYBOOK.md", "LESSONS.md"):
            return ""
        f = Path(channel()["dir"]) / name
        return f.read_text(encoding="utf-8") if f.exists() else ""

    def open_channel_file(self, name):
        if name in ("PLAYBOOK.md", "LESSONS.md", "channel.json", "stats.json"):
            f = Path(channel()["dir"]) / name
            if f.exists():
                os.startfile(str(f))

    # ------------------------------------------------------------ titles
    def titles(self):
        cid = channel()["id"]
        out = titles.all_titles(cid)
        sers = {x["id"]: x for x in series_mod.all_series(cid)}
        total = {}
        for t in out:
            if t.get("series"):
                total[t["series"]] = max(total.get(t["series"], 0), t.get("episode") or 0)
        for t in out:
            sr = sers.get(t.get("series"))
            if sr:
                t["series_name"], t["series_of"] = sr["name"], total.get(sr["id"])
            j = self._jobs.active_for(t["id"])
            if j:
                t["job"] = {"id": j["id"], "state": j["state"], "step": j["step"], "steps": j["steps"],
                            "activity": j.get("activity")}
                t["status"] = "making" if j["state"] == "running" else "queued"
            elif t["status"] in ("queued", "making"):  # no job any more (e.g. the app crashed)
                t["status"] = "failed"
        return out

    def title_add(self, form):
        try:
            sid, ep, kind = form.get("series") or None, None, form.get("kind", "")
            if sid:
                sr = series_mod.get(sid)
                if not sr:
                    return {"ok": False, "error": "That series no longer exists."}
                ep, kind = max([x.get("episode") or 0 for x in titles.episodes(sid)] + [0]) + 1, sr["kind"]
            t = titles.add(form.get("title"), kind, form.get("notes", ""), "user", form.get("hook", ""),
                           series=sid, episode=ep, top=not sid)
            d = problems.is_done(t["channel"], t["title"], t.get("notes", ""))
            warn = (f"Heads up: {d['site']} {d.get('num') or ''} was already made ({d.get('status')}, "
                    f"{d.get('first_made')}). Added anyway.") if d else ""
            return {"ok": True, "id": t["id"], "warn": warn}
        except ValueError as e:
            return {"ok": False, "error": str(e)}

    def title_update(self, tid, patch):
        try:
            titles.update(tid, {k: v for k, v in (patch or {}).items() if k in ("title", "kind", "notes", "hook")})
            return {"ok": True}
        except ValueError as e:
            return {"ok": False, "error": str(e)}

    def title_delete(self, tids):
        busy = [t for t in tids if self._jobs.active_for(t)]
        n = titles.delete([t for t in tids if t not in busy])
        return {"ok": True, "removed": n, "busy": len(busy)}

    def title_move(self, tid, delta):
        titles.move(tid, delta)
        return True

    def make(self, tids, opts=None):
        """Queue one shorts-maker run per title. Returns how many were queued."""
        if not Path(CLAUDE).exists():
            return {"ok": False, "error": "Claude Code isn't installed."}
        if not ai.get_gemini_key():
            return {"ok": False, "error": "Save your Gemini API key in Settings first (it makes the voice-over)."}
        if not (RENDER / "node_modules").exists():
            return {"ok": False, "error": "The renderer isn't installed yet. Run setup.ps1 (or: cd render; npm install)."}
        use = (opts or {}).get("use")
        # episodes of a series go into the queue in order (the scheduler also holds each one until the earlier ones end)
        order = {t["id"]: (t.get("series") or "", t.get("episode") or 0) for t in titles.all_titles()}
        tids = sorted(tids, key=lambda i: order.get(i, ("", 0)))
        n = sum(1 for tid in tids if self._jobs.add_short(tid, use))
        return {"ok": True, "queued": n}

    def ideas(self, count=6, mix="both", theme="", mode="ideas", name="", sites=""):
        """Title ideas, or (mode "series") a whole series: a name, a bible and `count` episodes."""
        if not Path(CLAUDE).exists():
            return {"ok": False, "error": "Claude Code isn't installed."}
        if mode == "series":
            count = max(2, min(10, int(count or 5)))
            mix = mix if mix in kind_ids() else kind_ids()[-1]
        else:
            mode = "web" if mode == "web" else "ideas"
            count = max(1, min(12 if mode == "web" else 20, int(count or 6)))
            mix = mix if mix in kind_ids() else "both"
        jid = self._jobs.add_ideas(channel()["id"], count, mix, str(theme or "")[:300], mode, " ".join(str(name or "").split())[:40],
                                   " ".join(str(sites or "").split())[:400] if mode == "web" else "")
        return {"ok": True, "id": jid}

    def series_list(self):
        cid = channel()["id"]
        out = []
        for s in series_mod.all_series(cid):
            eps = titles.episodes(s["id"])
            out.append({**s, "episodes": len(eps), "made": sum(1 for x in eps if x.get("status") in ("ready", "uploaded"))})
        return out

    def series_open(self, sid):
        f = series_mod.bible_file(series_mod.get(sid))
        if f and f.exists():
            os.startfile(str(f))

    def short_detail(self, tid):
        """Texts of a made short for the detail panel."""
        t = titles.get(tid)
        if not t:
            return None
        f = t.get("files") or {}

        def txt(k, n=20000):
            try:
                return Path(f[k]).read_text(encoding="utf-8")[:n] if f.get(k) else ""
            except OSError:
                return ""
        credits = read_json(Path(t["folder"]) / "assets" / "credits.json", []) if t.get("folder") else []
        return {**t, "script": txt("script"), "sources": txt("sources"), "report": txt("report"),
                "credits": credits or [], "uploads": read_json(Path(t["folder"]) / "uploads.json", []) if t.get("folder") else []}

    def meta_save(self, tid, meta):
        t = titles.get(tid)
        if not t or not t.get("folder"):
            return {"ok": False, "error": "This short hasn't been made yet."}
        title = " ".join(str(meta.get("title", "")).split())[:100]
        if not title or "<" in title or ">" in title:
            return {"ok": False, "error": "The title can't be empty or contain < or >."}
        cur = read_json(Path(t["folder"]) / "meta.json", {}) or {}
        cur.update(title=title, description=str(meta.get("description", ""))[:5000],
                   tags=[x.strip().lstrip("#") for x in re.split(r"[,\n]", str(meta.get("tags", ""))) if x.strip()][:30])
        write_json(Path(t["folder"]) / "meta.json", cur)
        return {"ok": True}

    # ------------------------------------------------------------ publishing
    def publish_status(self):
        return publish.overview(channel()["id"])

    def publish_connect(self, pid):
        p = publish.get(pid)
        try:
            return {"ok": True, **p.connect(channel()["id"])}
        except PublishError as e:
            return {"ok": False, "error": str(e)}
        except Exception as e:
            return {"ok": False, "error": f"Sign-in didn't finish ({type(e).__name__}: {e})"}

    def publish_disconnect(self, pid):
        publish.get(pid).disconnect(channel()["id"])
        return True

    def yt_choose_client(self):
        import webview
        from .publish import youtube
        r = self._window.create_file_dialog(webview.FileDialog.OPEN, file_types=("Google OAuth client (*.json)",))
        if not r:
            return {"ok": False, "error": ""}
        try:
            youtube.set_client(r[0])
            return {"ok": True}
        except PublishError as e:
            return {"ok": False, "error": str(e)}

    def meta_app(self):
        from .publish import meta
        return meta.app_info()

    def meta_app_set(self, form):
        """form: app_id, secret (None = keep the saved one), config_id"""
        from .publish import meta
        try:
            meta.set_app(form.get("app_id"), form.get("secret") or None, form.get("config_id") or "")
            return {"ok": True, **meta.app_info()}
        except PublishError as e:
            return {"ok": False, "error": str(e)}

    def meta_connect_token(self, token):
        from .publish import meta
        try:
            acc = meta.connect_with_token(channel()["id"], token, channel().get("name", ""))
            return {"ok": True, "page": acc["page_name"], "instagram": acc.get("ig_username", "")}
        except PublishError as e:
            return {"ok": False, "error": str(e)}

    def r2_info(self):
        from .publish import r2
        return r2.info()

    def r2_set(self, form):
        """form: account_id, bucket, key_id, secret (empty = keep the saved one); then a write/read/delete test"""
        from .publish import r2
        try:
            r2.set_config(form.get("account_id"), form.get("bucket"), form.get("key_id"), form.get("secret") or None)
            if not r2.ready():
                return {"ok": False, "error": "Fill in all four: Account ID, bucket, Access Key ID and Secret Access Key."}
            r2.test()
            return {"ok": True, **r2.info()}
        except PublishError as e:
            return {"ok": False, "error": str(e)}

    def upload(self, form):
        """form: tid, platforms[], title, description, tags, privacy, publish_at, made_for_kids, notify, thumbnail"""
        t = titles.get(form.get("tid"))
        if not t or not (t.get("files") or {}).get("video"):
            return {"ok": False, "error": "This short has no finished video yet."}
        title = " ".join(str(form.get("title", "")).split())
        if not title:
            return {"ok": False, "error": "Give it a title."}
        if "<" in title or ">" in title:
            return {"ok": False, "error": "YouTube doesn't allow < or > in titles."}
        tags = [x.strip().lstrip("#") for x in re.split(r"[,\n]", str(form.get("tags", ""))) if x.strip()]
        if sum(len(x) + 1 for x in tags) > 480:
            return {"ok": False, "error": "Too many tags (YouTube allows about 500 characters in total)."}
        ch = channel()
        meta = {"channel": ch["id"], "title": title[:100], "description": str(form.get("description", ""))[:5000],
                "tags": tags, "privacy": form.get("privacy") if form.get("privacy") in ("private", "unlisted", "public") else "private",
                "publish_at": form.get("publish_at") or "", "made_for_kids": bool(form.get("made_for_kids")),
                "notify": bool(form.get("notify", True)), "category": ch.get("category") or "28", "synthetic": bool(form.get("synthetic", False)),
                "thumbnail": (t["files"] or {}).get("thumbnail") if form.get("thumbnail") else None,
                "duration": (t.get("check") or {}).get("duration") or 0}
        plats = [p for p in (form.get("platforms") or ["youtube"]) if publish.get(p) and publish.get(p).READY]
        if not plats:
            return {"ok": False, "error": "Pick a platform."}
        for p in plats:
            if getattr(publish.get(p), "PUBLIC_ONLY", False) and (meta["privacy"] != "public" or meta["publish_at"]):
                return {"ok": False, "error": f"{publish.get(p).NAME} can only post publicly and right away. "
                                              "Choose Public, or untick it and post there later."}
            st = publish.get(p).status(ch["id"])
            if not st["connected"]:
                return {"ok": False, "error": f"{st['name']} isn't connected. Connect it on the Publish page."}
        ids = [self._jobs.add_upload(t["id"], p, t["files"]["video"], meta) for p in plats]
        return {"ok": True, "ids": ids}

    def stats_refresh(self):
        """Views/likes of every uploaded short, on every platform, into channels\\<id>\\stats.json (read by
        the agent and the ideas job: what worked). One entry per short; views are the total over platforms."""
        ch = channel()
        items = [t for t in titles.all_titles(ch["id"]) if any((r or {}).get("id") for r in (t.get("platforms") or {}).values())]
        if not items:
            return {"ok": False, "error": "Nothing uploaded yet."}
        got, errors = {}, []
        for pid in {p for t in items for p, r in (t.get("platforms") or {}).items() if (r or {}).get("id")}:
            pub = publish.get(pid)
            if not pub or not pub.READY:
                continue
            ids = [t["platforms"][pid]["id"] for t in items if (t["platforms"].get(pid) or {}).get("id")]
            try:
                got[pid] = pub.stats(ch["id"], ids)
            except PublishError as e:
                errors.append(f"{pub.NAME}: {e}")
            except Exception as e:
                errors.append(f"{pub.NAME}: {type(e).__name__}: {e}")
        if not got:
            return {"ok": False, "error": " ".join(errors) or "No platform answered."}
        old = (read_json(Path(ch["dir"]) / "stats.json", {}) or {}).get("videos") or {}
        videos = {}
        for t in items:
            total, per = {"views": 0, "likes": 0, "comments": 0}, {}
            for pid, rec in t["platforms"].items():
                s = (got.get(pid) or {}).get((rec or {}).get("id"))
                if not s:
                    continue
                per[pid] = s
                for k in total:
                    total[k] += int(s.get(k) or 0)
                titles.set_platform(t["id"], pid, {**rec, "stats": s})
            if not per:
                continue
            first = min((r.get("uploaded_at") or "" for r in t["platforms"].values() if r), default="")
            videos[t["id"]] = {"title": t["title"], "kind": t["kind"], "hook": t.get("hook", ""), "uploaded_at": first,
                               **total, "platforms": per}
        # keep shorts a platform didn't answer for this time (old entries were keyed by YouTube id)
        for k, v in old.items():
            if k not in videos and not any(k == (r or {}).get("id") for t in items for r in t["platforms"].values()):
                videos[k] = v
        write_json(Path(ch["dir"]) / "stats.json", {"updated": time.strftime("%Y-%m-%d %H:%M"), "videos": videos})
        return {"ok": True, "count": len(videos), "warning": " ".join(errors)}

    # ------------------------------------------------------------ jobs
    def jobs(self):
        return {"jobs": self._jobs.snapshot()}

    def cancel_job(self, jid):
        return self._jobs.cancel(jid)

    def retry_job(self, jid):
        nid = self._jobs.retry(jid)
        return {"ok": bool(nid), "id": nid, "error": None if nid else "This job can't be retried."}

    def clear_jobs(self):
        self._jobs.clear_finished()

    def running_jobs(self):
        return sum(1 for j in self._jobs.snapshot() if j["state"] in ("queued", "running"))

    def stop_all(self):
        for j in self._jobs.snapshot():
            if j["state"] in ("queued", "running"):
                self._jobs.cancel(j["id"])
        self._jobs.wait_idle(15)
        self._jobs._save()

    # ------------------------------------------------------------ first-run checklist
    def setup_check(self):
        out = []
        st = ai.status()
        if not st["claude_found"]:
            ok, detail = False, "Claude Code isn't installed (it runs the shorts-maker agent)."
        elif st["mode"] == "key":
            ok, detail = st["key"]["set"], "Anthropic API key saved." if st["key"]["set"] else "Paste your Anthropic API key below."
        else:
            a = ai.auth_status()
            ok = a.get("logged_in", False)
            detail = f"Signed in as {a.get('email')}." if ok else "Sign in with your Claude account below."
        out.append({"id": "ai", "ok": ok, "title": "Claude (makes the shorts)", "detail": detail})
        g = ai.gemini_info()
        out.append({"id": "gemini", "ok": g["set"], "title": "Gemini API key (voice-over)",
                    "detail": "Saved." if g["set"] else "Get one at aistudio.google.com → Get API key, then paste it below."})
        skills = Path.home() / ".claude" / "skills"
        have = [s for s in ("cartoon-3d-short", "captions") if (skills / s / "SKILL.md").exists()]
        out.append({"id": "skills", "ok": len(have) == 2, "title": "Shorts skills (fahniazz/claude-shorts-skills)",
                    "detail": "Installed." if len(have) == 2 else "Run setup.ps1 to install them into ~/.claude/skills."})
        node = Path(paths.node()).exists()
        rnd = (RENDER / "node_modules" / "remotion").exists()
        out.append({"id": "render", "ok": node and rnd, "title": "Renderer (Node + Remotion)",
                    "detail": "Ready." if node and rnd else ("Install Node.js 20+ first." if not node else
                                                             "Run setup.ps1 (or: cd render; npm install).")})
        try:
            ff = run([paths.FFMPEG, "-version"], timeout=20).returncode == 0
        except OSError:
            ff = False
        out.append({"id": "ffmpeg", "ok": ff, "title": "ffmpeg", "detail": "Works." if ff else "Install ffmpeg (winget install Gyan.FFmpeg)."})
        y = publish.get("youtube").status(channel()["id"])
        out.append({"id": "youtube", "ok": y["connected"], "optional": True, "title": "YouTube (optional)",
                    "detail": f"Connected to {y['account']['title']}." if y["connected"] else
                    (y.get("error") or "Connect it on the Publish page to upload from the app.")})
        return out
