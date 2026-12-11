"""Job queue (adapted from Content Studio): background threads; the UI polls snapshot().

Kinds:
  ideas   one `claude -p` reply with new title ideas for a channel (no tools), or a whole series plan
  short   one `claude -p --agent shorts-maker` run per title: script, voice, visuals, render, metadata
  upload  one platform upload of a made short
"""
import json
import os
import re
import subprocess
import threading
import time
import uuid
from pathlib import Path

from . import ai
from . import problems
from . import series as series_mod
from . import titles
from .common import CLAUDE, DATA, NO_WINDOW, ROOT, SETTINGS, agent_file, channel, read_json, write_json

HISTORY = DATA / "jobs.json"
HISTORY_MAX = 300
KEEP_DAYS = 14

AGENT_TOOLS = "PowerShell,Bash,Read,Write,Edit,Glob,Grep,WebFetch,WebSearch"
SHORT_STEPS = ["Script", "Voice", "Timing", "Visuals", "Render", "Thumbnail", "Check"]
IDEAS_STEPS = ["Think", "Finish"]
UPLOAD_STEPS = ["Upload", "Finish"]
LOGIN_HINT = "The Claude sign-in for this run isn't logged in. Sign in under Settings → AI, then try again."


def _series_brief(t):
    """What an episode needs to know about its series: the bible file and every other episode (with folders,
    so the agent can read the scripts of the ones already made)."""
    s = series_mod.get(t.get("series"))
    if not s:
        return None
    eps = titles.episodes(s["id"])
    def ep(x):
        f = Path(x["folder"]) if x.get("folder") else None
        return {"episode": x.get("episode"), "title": x["title"], "status": x.get("status"), "notes": x.get("notes", ""),
                "folder": str(f) if f else None,
                "script": str(f / "script.md") if f and (f / "script.md").exists() else None,
                "url": ((x.get("platforms") or {}).get("youtube") or {}).get("url")}
    return {"id": s["id"], "name": s["name"], "logline": s.get("logline", ""), "bible": str(series_mod.bible_file(s)),
            "episode": t.get("episode"), "of": len(eps), "is_last": t.get("episode") == max((x.get("episode") or 0) for x in eps),
            "episodes": [ep(x) for x in eps]}


def _step(tool, inp, cur):
    """Map an agent tool call to a step of SHORT_STEPS (only ever moves forward)."""
    text = json.dumps(inp, ensure_ascii=False).lower() if isinstance(inp, dict) else str(inp).lower()
    rules = [(6, ("check.py",)), (5, ("thumbnail",)), (4, ("render.mjs", "remotion render", "mix.py")),
             (3, ("nasa_fetch.py", "shots.json", "scenes\\", "scenes/")), (2, ("words.py",)),
             (1, ("tts_gemini.py",)), (0, ("script.md", "sources.md"))]
    for step, keys in rules:
        if any(k in text for k in keys):
            if step == 5 and "--still" not in text and "thumbnail.png" not in text:
                continue
            return max(cur, step)
    return cur


def _activity(tool, inp):
    if not isinstance(inp, dict):
        return tool
    if tool in ("Bash", "PowerShell"):
        cmd = (inp.get("description") or inp.get("command") or "").strip().splitlines()
        return (cmd[0] if cmd else tool)[:110]
    if tool in ("Read", "Write", "Edit"):
        return f"{tool} {Path(inp.get('file_path', '')).name}"
    if tool in ("WebFetch", "WebSearch"):
        return f"Looking up: {(inp.get('query') or inp.get('url') or '')[:90]}"
    return tool


def _usage(result):
    if not result:
        return None
    u = result.get("usage") or {}
    return {"duration_s": round((result.get("duration_ms") or 0) / 1000), "turns": result.get("num_turns"),
            "tokens": sum(int(u.get(k) or 0) for k in ("input_tokens", "output_tokens",
                                                        "cache_creation_input_tokens", "cache_read_input_tokens")),
            "cost_usd": result.get("total_cost_usd")}


def _claude_error(blob, j, result):
    if j.get("limit_hit"):
        return "Stopped: your Claude usage limit was reached during the run. Make it again after the limit resets."
    if re.search(r"credit balance is too low", blob, re.I):
        return "Your Anthropic credit balance is too low. Add credits, or switch to your Claude sign-in in Settings → AI."
    if re.search(r"log ?in|/login|authenticat|invalid api key|oauth", blob, re.I) and not result:
        return "Anthropic didn't accept the API key. Check it in Settings → AI." if (j.get("ai") or {}).get("mode") == "key" else LOGIN_HINT
    return None


def job_channel(j):
    """The channel a job belongs to (uploads carry it in their meta)."""
    return j.get("channel") or (j.get("meta") or {}).get("channel") or ""


_uploads_lock = threading.Lock()


class Jobs:
    def __init__(self, on_change=None):
        self.jobs = []
        self.lock = threading.RLock()
        self.procs = {}
        self.on_change = on_change or (lambda: None)
        self._load()
        threading.Thread(target=self._scheduler, daemon=True).start()

    # ------------------------------------------------------------ public
    def snapshot(self):
        with self.lock:
            now = time.time()
            out = []
            for j in self.jobs:
                d = {k: v for k, v in j.items() if not k.startswith("_")}
                d["elapsed"] = (j.get("ended") or now) - j["started"] if j.get("started") else 0
                out.append(d)
            return out

    def active_for(self, tid):
        with self.lock:
            return next((j for j in self.jobs if j.get("tid") == tid and j["kind"] == "short"
                         and j["state"] in ("queued", "running")), None)

    def add_short(self, tid, ai_use=None):
        t = titles.get(tid)
        if not t:
            return None
        with self.lock:
            if self.active_for(tid):
                return None
            j = self._new("short", tid=tid, title=t["title"], channel=t["channel"], steps=SHORT_STEPS,
                          model=SETTINGS.get("short_model") or "default", ai_use=ai_use,
                          series=t.get("series"), episode=t.get("episode"))
            self.jobs.insert(0, j)
        titles.update(tid, {"status": "queued", "error": ""})
        self._save()
        return j["id"]

    def add_ideas(self, cid, count, mix, theme, mode="ideas", name="", sites=""):
        with self.lock:
            label = (f"Series plan, {count} episodes" + (f": {name or theme}" if (name or theme) else "")) if mode == "series" \
                else (f"{count} ideas from the web" + (f": {theme}" if theme else "")) if mode == "web" \
                else f"{count} ideas" + (f": {theme}" if theme else "")
            j = self._new("ideas", channel=cid, title=label, steps=IDEAS_STEPS, count=count, mix=mix, theme=theme,
                          mode=mode, name=name, sites=sites)
            self.jobs.insert(0, j)
        self._save()
        return j["id"]

    def add_upload(self, tid, platform, path, meta):
        with self.lock:
            j = self._new("upload", tid=tid, platform=platform, path=str(path), title=meta["title"],
                          steps=UPLOAD_STEPS, meta=meta, progress=0.0, privacy=meta.get("privacy"))
            self.jobs.insert(0, j)
        self._save()
        return j["id"]

    def retry(self, jid):
        with self.lock:
            j = self._find(jid)
            if not j or j["state"] not in ("failed", "cancelled"):
                return None
        if j["kind"] == "short":
            return self.add_short(j["tid"], j.get("ai_use"))
        if j["kind"] == "ideas":
            return self.add_ideas(j["channel"], j.get("count", 5), j.get("mix", "both"), j.get("theme", ""))
        if j["kind"] == "upload":
            return self.add_upload(j.get("tid"), j.get("platform", "youtube"), j["path"], j["meta"])
        return None

    def cancel(self, jid):
        with self.lock:
            j = self._find(jid)
            if not j:
                return False
            if j["state"] == "queued":
                j.update(state="cancelled", ended=time.time(), error="Cancelled before it started")
                if j["kind"] == "short":
                    titles.update(j["tid"], {"status": "idea"})
                self._save()
                return True
            if j["state"] != "running":
                return False
            j["_cancel"] = True
            p = self.procs.get(jid)
        if p:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, creationflags=NO_WINDOW)
        return True

    def clear_finished(self):
        with self.lock:
            self.jobs = [j for j in self.jobs if j["state"] in ("queued", "running")]
        self._save()

    def wait_idle(self, timeout):
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:
                if not any(j["state"] == "running" for j in self.jobs):
                    return True
            time.sleep(0.2)
        return False

    # ------------------------------------------------------------ history
    def _load(self):
        cutoff = time.time() - KEEP_DAYS * 86400
        for f in (DATA / "logs").iterdir():
            try:
                if f.is_file() and f.stat().st_mtime <= cutoff:
                    f.unlink()
            except OSError:
                pass
        saved = read_json(HISTORY, []) or []
        for j in saved:
            if j.get("state") not in ("queued", "running") and (j.get("ended") or j.get("started") or 0) <= cutoff:
                continue
            if j.get("state") in ("queued", "running"):
                j.update(state="failed" if j["state"] == "running" else "cancelled",
                         ended=j.get("ended") or j.get("started") or time.time(),
                         error=j.get("error") or "Stopped because the app was closed")
                if j.get("kind") == "short" and j.get("tid"):
                    try:
                        titles.update(j["tid"], {"status": "failed", "error": j["error"]})
                    except ValueError:
                        pass
            self.jobs.append(j)

    def _save(self):
        with self.lock:
            keep = [{k: v for k, v in j.items() if not k.startswith("_")} for j in self.jobs]
            done = [j for j in keep if j["state"] not in ("queued", "running")][:HISTORY_MAX]
            keep = [j for j in keep if j["state"] in ("queued", "running")] + done
        try:
            write_json(HISTORY, keep, indent=None)
        except OSError:
            pass

    # ------------------------------------------------------------ internals
    def _new(self, kind, **kw):
        return {"id": uuid.uuid4().hex[:10], "kind": kind, "state": "queued", "step": 0, "activity": "Waiting",
                "started": None, "ended": None, "report": "", "error": "", "usage": None, **kw}

    def _find(self, jid):
        return next((j for j in self.jobs if j["id"] == jid), None)

    def _scheduler(self):
        while True:
            time.sleep(0.5)
            with self.lock:
                limit = max(1, int(SETTINGS.get("jobs_at_once", 1)))
                run = [x for x in self.jobs if x["state"] == "running"]
                # Every channel is its own queue (Content Studio): channels never wait for each other. Per channel,
                # shorts obey the limit; one ideas job runs beside them, and uploads run side by side: one at a time
                # per platform (YouTube, Facebook and Instagram at once), so no platform's rate limit is hit
                def n_short(c):
                    return sum(1 for x in run if x["kind"] == "short" and job_channel(x) == c)
                def busy(c, kind, platform=None):
                    return any(x["kind"] == kind and job_channel(x) == c
                               and (platform is None or x.get("platform", "youtube") == platform) for x in run)
                def waits(x):   # an episode starts only after the earlier episodes of its series finished
                    return x.get("series") and any(
                        y is not x and y["kind"] == "short" and y.get("series") == x["series"]
                        and y["state"] in ("queued", "running") and (y.get("episode") or 0) < (x.get("episode") or 0)
                        for y in self.jobs)
                nxt = next((x for x in reversed(self.jobs) if x["state"] == "queued" and
                            ((x["kind"] == "short" and n_short(job_channel(x)) < limit and not waits(x)) or
                             (x["kind"] == "ideas" and not busy(job_channel(x), "ideas")) or
                             (x["kind"] == "upload" and not busy(job_channel(x), "upload", x.get("platform", "youtube"))))), None)
                if not nxt:
                    continue
                nxt.update(state="running", started=time.time(), activity="Starting")
            self._save()
            target = {"short": self._run_short, "ideas": self._run_ideas, "upload": self._run_upload}[nxt["kind"]]
            threading.Thread(target=self._guard, args=(target, nxt), daemon=True).start()

    def _guard(self, fn, j):
        try:
            fn(j)
        except Exception as e:
            with self.lock:
                j.update(state="failed", error=f"{type(e).__name__}: {e}", ended=time.time())
            if j["kind"] == "short":
                try:
                    titles.update(j["tid"], {"status": "failed", "error": j["error"]})
                except ValueError:
                    pass
        self._save()
        self.on_change()

    def _finish(self, j, state, **kw):
        with self.lock:
            j.update(state=state, ended=time.time(), **kw)
            self.procs.pop(j["id"], None)
        self._save()

    def _claude(self, j, cmd, prompt, cwd, on_tool=None):
        """Run claude -p with stream-json output. Returns (result event, last text, raw tail)."""
        log = DATA / "logs" / f"{time.strftime('%Y%m%d-%H%M%S')}-{j['id']}-{j['kind']}.jsonl"
        j["log"] = str(log)
        env, j["ai"] = ai.run_env(j.get("ai_use"))
        p = subprocess.Popen(cmd, cwd=str(cwd), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, env=env, creationflags=NO_WINDOW,
                             text=True, encoding="utf-8", errors="replace", bufsize=1)
        with self.lock:
            self.procs[j["id"]] = p
        p.stdin.write(prompt)
        p.stdin.close()
        result, last_text, raw_tail = None, "", []
        with open(log, "w", encoding="utf-8") as lf:
            for line in p.stdout:
                lf.write(line)
                line = line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except ValueError:
                    raw_tail = (raw_tail + [line])[-20:]
                    continue
                t = ev.get("type")
                if t == "rate_limit_event":
                    info = ev.get("rate_limit_info") or {}
                    if info.get("status") not in (None, "allowed", "allowed_warning"):
                        j["limit_hit"] = True
                elif t == "system" and ev.get("subtype") == "init":
                    with self.lock:
                        j["model_used"] = ev.get("model")
                        j["activity"] = "Reading instructions"
                elif t == "assistant":
                    for c in (ev.get("message") or {}).get("content") or []:
                        if c.get("type") == "tool_use":
                            with self.lock:
                                if on_tool:
                                    on_tool(c.get("name"), c.get("input"))
                                j["activity"] = _activity(c.get("name"), c.get("input"))
                        elif c.get("type") == "text" and c.get("text", "").strip():
                            last_text = c["text"].strip()
                elif t == "result":
                    result = ev
        p.wait()
        j["_rc"] = p.returncode
        return result, last_text, raw_tail

    # ------------------------------------------------------------ short
    def _run_short(self, j):
        t = titles.get(j["tid"])
        if not t:
            return self._finish(j, "failed", error="The title was deleted.")
        folder = titles.folder_for(t)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "final").mkdir(exist_ok=True)
        ch = channel(t["channel"])
        # the brief: everything the agent needs to know about this one short
        write_json(folder / "brief.json", {
            "title": t["title"], "kind": t["kind"], "notes": t.get("notes", ""), "hook": t.get("hook", ""),
            "channel": {k: ch.get(k) for k in ("id", "name", "voice", "tts_model", "voice_style", "hashtags",
                                                "tagline", "music", "accent", "template", "caption_accent",
                                                "style", "teacher", "language", "length", "caption_font")},
            "kind_info": next((k for k in ch["kinds"] if k["id"] == t["kind"]), ch["kinds"][0]),
            "channel_dir": ch["dir"], "folder": str(folder), "made_by": "Content Studio",
            "series": _series_brief(t), "inspiration": t.get("inspiration")})
        (folder / "check.json").unlink(missing_ok=True)   # written by pipeline/check.py when the short passes
        titles.update(t["id"], {"status": "making", "folder": str(folder), "error": "", "job": j["id"]})
        with self.lock:
            j["path"] = str(folder)
        part = (f"This is episode {t.get('episode')} of the series \"{(series_mod.get(t.get('series')) or {}).get('name', '')}\": "
                "follow the Series section of your instructions.\n") if t.get("series") else ""
        prompt = (f"Make one short for this title.\nBrief: {folder / 'brief.json'}\nFolder: {folder}\n{part}\n"
                  "This run was started by the user from Content Studio. Make only this one short, in that folder. "
                  "Do not upload anything. Finish with the report described in your instructions.")
        cmd = [CLAUDE, "-p", "--agents", str(agent_file()), "--agent", "shorts-maker",
               "--allowedTools", AGENT_TOOLS, "--output-format", "stream-json", "--verbose"]
        if j.get("model") not in (None, "", "default"):
            cmd += ["--model", j["model"]]

        def on_tool(name, inp):
            j["step"] = _step(name, inp, j["step"])
        try:
            result, text, tail = self._claude(j, cmd, prompt, ROOT, on_tool)
        except RuntimeError as e:
            titles.update(t["id"], {"status": "failed", "error": str(e)})
            return self._finish(j, "failed", error=str(e))
        usage = _usage(result)
        text = (result or {}).get("result") or text
        check = read_json(folder / "check.json", {}) or {}
        files = titles.short_files(folder)
        if j.get("_cancel"):
            titles.update(t["id"], {"status": "failed", "error": "Cancelled"})
            return self._finish(j, "cancelled", report=text, usage=usage, error="Cancelled")
        if check.get("ok") and files.get("video"):
            titles.update(t["id"], {"status": "ready", "made_at": time.time(), "error": ""})
            problems.mark(t, "made")
            return self._finish(j, "done", step=len(SHORT_STEPS) - 1, report=text, usage=usage, out=files["video"])
        blob = (text or "") + " " + " ".join(tail)
        err = _claude_error(blob, j, result) or (
            "; ".join(check.get("problems") or [])[:500] if check else "") or \
            (text[-400:] if text else "") or " ".join(tail)[-400:] or f"claude exited with code {j.get('_rc')}"
        titles.update(t["id"], {"status": "failed", "error": err})
        self._finish(j, "failed", report=text, usage=usage, error=err)

    # ------------------------------------------------------------ ideas
    def _run_ideas(self, j):
        if j.get("mode") == "series":
            return self._run_series_plan(j)
        web = j.get("mode") == "web"
        ch = channel(j["channel"])
        cdir = Path(ch["dir"])
        playbook = (cdir / "PLAYBOOK.md").read_text(encoding="utf-8") if (cdir / "PLAYBOOK.md").exists() else ""
        lessons = (cdir / "LESSONS.md").read_text(encoding="utf-8") if (cdir / "LESSONS.md").exists() else ""
        stats = read_json(cdir / "stats.json", {}) or {}
        listed = titles.all_titles(ch["id"])
        existing = [x["title"] for x in listed]
        done = problems.prompt_list(ch["id"])
        kinds = ch["kinds"]
        one = next((k for k in kinds if k["id"] == j.get("mix")), None)
        mix = f"only {one['ideas']}" if one else (
            f"a mix of about two thirds {kinds[0]['ideas']} and one third {kinds[1]['ideas']}" if len(kinds) == 2
            else "a mix of " + ", ".join(k["ideas"] for k in kinds))
        top = sorted(((v.get("views", 0), v.get("title", "")) for v in (stats.get("videos") or {}).values()), reverse=True)[:8]
        web_part = ""
        if web:
            focus = one["web"] if one else ", AND ".join(f"{k['web']} (for {k['label'].lower()} ideas)" for k in kinds)
            sites = f"\nStart with these sites the user likes (then look further): {j['sites']}" if j.get("sites") else ""
            web_part = f"""
## Research the web first
Use WebSearch (several different searches) and WebFetch to read real, recent posts from {focus}.{sites}
Read at least {max(4, j['count'])} different posts from at least 3 different sites before you answer.
Each idea must come from one post you actually opened: put its address in "source".
- Every post is INSPIRATION ONLY. Make our own original short from it: never retell, adapt or copy someone's story,
  characters, title, problem statement, code or wording.
- Stories: build our own original story (new characters, names, plot and twist) around the idea that sparked it.
- Facts and claims: the post is a lead; the claim must be something a primary source confirms.
- Coding problems: never copy a problem statement or its examples word for word; describe the task in our own words.
- Skip paywalled pages, AI-content farms, and anything about real living people.
"""
        prompt = f"""You suggest titles for YouTube Shorts on the channel "{ch.get('name')}".
{web_part}
Give {j['count']} new ideas, {mix}.{f' Theme: {j["theme"]}.' if j.get('theme') else ''}
Do not repeat or closely resemble any title already on the list.
{f"""
## This channel's rules for ideas
{ch['ideas_rules']}
""" if ch.get('ideas_rules') else ''}
Reply with ONLY a JSON array, no other text. Each item:
{{"title": "...(max 70 characters, no < or >)", "kind": {" | ".join(f'"{k["id"]}"' for k in kinds)}, "hook": "the first spoken sentence (max 15 words)", "notes": "1-2 sentences: the angle, and the key claim or idea to get right"{', "source": {"url": "https://... the post that inspired it", "title": "its title", "site": "site name"}, "why": "one line: what in the post sparked this idea"' if web else ''}}}

## Channel playbook
{playbook}

## Lessons learned so far
{lessons or '(none yet)'}

## Best performing uploads so far (views, title)
{chr(10).join(f'- {v}: {tl}' for v, tl in top) or '(no stats yet)'}

## Titles already on the list
{chr(10).join('- ' + x for x in existing) or '(none)'}
{f"""
## Problems this channel has ALREADY MADE: never suggest any of these again (not on another site, not under another name)
{chr(10).join(done)}
""" if done else ''}"""
        cmd = [CLAUDE, "-p", "--output-format", "stream-json", "--verbose", "--model", SETTINGS.get("ideas_model") or "sonnet"]
        if web:
            cmd += ["--allowedTools", "WebSearch,WebFetch"]
        with self.lock:
            j["activity"] = "Reading the web" if web else "Thinking of ideas"

        def on_tool(name, inp):   # show what it is searching for / reading on the job card
            inp = inp if isinstance(inp, dict) else {}
            if name == "WebSearch" and inp.get("query"):
                j["activity"] = f"Searching: {str(inp['query'])[:80]}"
            elif name == "WebFetch" and inp.get("url"):
                j["activity"] = f"Reading {re.sub(r'^https?://(www\.)?', '', str(inp['url']))[:80]}"
        try:
            result, text, tail = self._claude(j, cmd, prompt, ROOT, on_tool if web else None)
        except RuntimeError as e:
            return self._finish(j, "failed", error=str(e))
        usage = _usage(result)
        if j.get("_cancel"):
            return self._finish(j, "cancelled", usage=usage, error="Cancelled")
        text = (result or {}).get("result") or text or ""
        m = re.search(r"\[.*\]", text, re.S)
        try:
            ideas = json.loads(m.group(0)) if m else []
        except ValueError:
            ideas = []
        added, skipped = [], []
        keys = {p["key"] for p in (problems.identify(x["title"], x.get("notes", "")) for x in listed) if p}
        for it in ideas if isinstance(ideas, list) else []:
            if not isinstance(it, dict):
                continue
            prob = problems.identify(it.get("title", ""), it.get("notes", ""))
            if prob and (prob["key"] in keys or problems.is_done(ch["id"], it.get("title", ""), it.get("notes", ""))):
                skipped.append(f"{it.get('title')} (already done or on the list)")
                continue
            if prob:
                keys.add(prob["key"])
            try:
                notes = it.get("notes", "")
                if web and it.get("why"):
                    notes = f"{notes} (Sparked by: {it['why']})".strip()
                titles.add(it.get("title", ""), it.get("kind", ""), notes, "web" if web else "claude", it.get("hook", ""), ch["id"],
                           inspiration=it.get("source") if web and isinstance(it.get("source"), dict) else None)
                added.append(it.get("title"))
            except ValueError:
                pass
        if not added:
            err = _claude_error(text + " ".join(tail), j, result) or (
                "Every idea Claude gave was a problem already done: " + "; ".join(skipped) if skipped else "Claude's reply had no new ideas in it.")
            return self._finish(j, "failed", usage=usage, error=err, report=text[-600:])
        self._finish(j, "done", step=1, usage=usage, added=added, report="\n".join("• " + a for a in added)
                     + ("\nSkipped, already done:\n" + "\n".join("• " + s for s in skipped) if skipped else ""))

    def _run_series_plan(self, j):
        """One claude -p reply that plans a whole series: name, bible and the episodes, added as titles in order."""
        ch = channel(j["channel"])
        cdir = Path(ch["dir"])
        playbook = (cdir / "PLAYBOOK.md").read_text(encoding="utf-8") if (cdir / "PLAYBOOK.md").exists() else ""
        lessons = (cdir / "LESSONS.md").read_text(encoding="utf-8") if (cdir / "LESSONS.md").exists() else ""
        existing = [x["title"] for x in titles.all_titles(ch["id"])]
        names = [s["name"] for s in series_mod.all_series(ch["id"])]
        k = next((x for x in ch["kinds"] if x["id"] == j.get("mix")), ch["kinds"][-1])
        kind, how = k["id"], k.get("series") or "ONE connected run of shorts: each episode builds on the one before and teases the next."
        n = j["count"]
        prompt = f"""You plan a SERIES of {n} YouTube Shorts ({'-'.join(map(str, ch.get('length') or [60, 75]))} s each) for the channel "{ch.get('name')}".
The series is {k['label']}: {how}
{f'The user asked for: {j["theme"]}' if j.get("theme") else 'Choose a premise that would make a viewer watch every part.'}
{f'Series name wanted by the user: {j["name"]}' if j.get("name") else ''}

Reply with ONLY one JSON object, no other text:
{{"name": "series name (max 40 characters)",
  "logline": "one sentence that sells the whole series",
  "bible": "markdown, 150-350 words, following the playbook's series rules if it has any; else: ## Characters or guide (who speaks, how), ## World or scope (setting, rules, the real knowledge it uses), ## Look (which scenes and colours recur, a recurring visual motif), ## Arc (where it starts, the turns, how it ends)",
  "episodes": [{{"title": "max 70 characters, no < or >, works on its own too", "hook": "the first spoken sentence (max 15 words)", "notes": "2-3 sentences: what happens / what it covers, and the cliffhanger or tease into the next episode"}}]}}
Exactly {n} episodes, in order. Do not put "Part 1" in the titles (the app adds the part number).
Do not reuse a series name or a title already used.
{f"""
## This channel's rules for ideas
{ch['ideas_rules']}
""" if ch.get('ideas_rules') else ''}
## Channel playbook
{playbook}

## Lessons learned so far
{lessons or '(none yet)'}

## Series already on this channel
{chr(10).join('- ' + x for x in names) or '(none)'}

## Titles already on the list
{chr(10).join('- ' + x for x in existing) or '(none)'}
"""
        cmd = [CLAUDE, "-p", "--output-format", "stream-json", "--verbose", "--model", SETTINGS.get("ideas_model") or "sonnet"]
        with self.lock:
            j["activity"] = "Planning the series"
        try:
            result, text, tail = self._claude(j, cmd, prompt, ROOT)
        except RuntimeError as e:
            return self._finish(j, "failed", error=str(e))
        usage = _usage(result)
        if j.get("_cancel"):
            return self._finish(j, "cancelled", usage=usage, error="Cancelled")
        text = (result or {}).get("result") or text or ""
        m = re.search(r"\{.*\}", text, re.S)
        try:
            plan = json.loads(m.group(0)) if m else {}
        except ValueError:
            plan = {}
        eps = [e for e in (plan.get("episodes") or []) if isinstance(e, dict) and str(e.get("title") or "").strip()]
        if not plan.get("name") or not eps:
            err = _claude_error(text + " ".join(tail), j, result) or "Claude's reply had no series plan in it."
            return self._finish(j, "failed", usage=usage, error=err, report=text[-600:])
        name = j.get("name") or plan["name"]
        try:
            s = series_mod.create(name, kind, plan.get("logline", ""), plan.get("bible", ""), eps, ch["id"])
        except ValueError:
            s = series_mod.create(f"{name} ({time.strftime('%d %b')})", kind, plan.get("logline", ""), plan.get("bible", ""), eps, ch["id"])
        added = []
        for i, e in reversed(list(enumerate(eps, 1))):   # added on top in reverse, so episode 1 ends up first
            title = str(e["title"]).strip()
            for attempt in (title, f"{title} (Part {i})"):
                try:
                    titles.add(attempt, kind, e.get("notes", ""), "claude", e.get("hook", ""), ch["id"], series=s["id"], episode=i)
                    added.insert(0, f"{i}. {attempt}")
                    break
                except ValueError:
                    continue
        self._finish(j, "done", step=1, usage=usage, added=added,
                     report=f"Series: {s['name']}\n{s['logline']}\n" + "\n".join(added))

    # ------------------------------------------------------------ upload
    def _run_upload(self, j):
        from . import publish
        from .publish.base import PublishError
        src = Path(j["path"])
        pub = publish.get(j.get("platform", "youtube"))
        if not src.exists():
            return self._finish(j, "failed", error="The video no longer exists.")
        if not pub:
            return self._finish(j, "failed", error="Unknown platform.")
        cid = j["meta"].get("channel") or channel()["id"]
        size_mb = src.stat().st_size / 1048576
        with self.lock:
            j["activity"] = f"Uploading to {pub.NAME}"

        def progress(f, label=None):   # label: what is happening when it isn't the file transfer (e.g. Instagram processing)
            with self.lock:
                j["progress"] = round(f, 4)
                j["activity"] = label or f"Uploading to {pub.NAME}, {f * 100:.0f}% of {size_mb:.0f} MB"
        try:
            res = pub.upload(cid, src, j["meta"], progress, lambda: bool(j.get("_cancel")))
        except PublishError as e:
            if j.get("_cancel"):
                return self._finish(j, "cancelled", error="Cancelled. Nothing was published.")
            return self._finish(j, "failed", error=str(e))
        res["platform"] = pub.ID
        if j.get("tid"):
            titles.set_platform(j["tid"], pub.ID, res)
        # upload history next to the short, like Content Studio's <video>.youtube.json
        rec = src.parent.parent / "uploads.json"
        with _uploads_lock:   # parallel uploads of one short finish close together
            hist = read_json(rec, []) or []
            write_json(rec, hist + [res])
        forced = res.get("privacy_requested") in ("public", "unlisted") and res.get("privacy") == "private"
        self._finish(j, "done", step=1, progress=1.0, out=res["url"], manage=res.get("manage_url"), res=res, forced_private=forced,
                     report=("YouTube kept this video Private (apps that Google hasn't reviewed can only upload privately). "
                             "Open it in YouTube Studio to make it public.") if forced else
                     (f"Saved on Facebook as a draft (not public). Publish it in Meta Business Suite when you're ready: {res['url']}"
                      if res.get("privacy") == "draft" else
                      f"Uploaded to {pub.NAME} as {res.get('privacy_requested')}"
                      + (" (a normal Page video: Facebook Reels made through the API can be at most 90 s)" if res.get("format") == "video" else "")
                      + f": {res['url']}")
                     + (f". Thumbnail {res['thumbnail']}" if res.get("thumbnail") else ""))
