"""Job queue: highlight runs (one `claude -p --agent highlight-maker` process per recording)
and merges (merge_highlights.py). Runs in background threads; the UI polls snapshot()."""
import json
import os
import re
import subprocess
import threading
import time
import uuid
from pathlib import Path

from . import ai
from . import library
from . import usage_guard
from .common import CLAUDE, DATA, NO_WINDOW, PIPE, PYTHON, SETTINGS, agent_file, child_env, ledger, paths

HISTORY = DATA / "jobs.json"   # finished jobs are kept here so they show again after a restart
HISTORY_MAX = 300   # finished jobs kept; the Jobs panel shows them a day at a time
KEEP_DAYS = 14      # finished jobs and log files this old or older are removed when the app opens

AGENT_TOOLS = "PowerShell,Bash,Read,Write,Edit,Glob,Grep"  # the highlight-maker's own tool list
HL_STEPS = ["Claim", "Probe", "Analyze", "Plan clips", "Render", "Check", "Finish"]
MERGE_STEPS = ["Read clips", "Beat-sync", "Plan cuts", "Encode", "Finish"]
LOGIN_HINT = "The Claude sign-in for this run isn't logged in. Sign in under Settings → AI, then try again."


def scripted_game(game):
    """True if the game's playbook is marked **Scripted: yes.** (scripts do the detection,
    cutting and scoring, so a lighter model is enough). Read on every job, so a playbook
    edit applies to the next run."""
    pb = PIPE / "games" / f"{game}.md"
    try:
        head = pb.read_text(encoding="utf-8")[:1500]
    except OSError:
        return False
    return re.search(r"^\*\*Scripted:\s*yes", head, re.I | re.M) is not None


def _child_env():
    env = child_env()
    env.pop("ANTHROPIC_API_KEY", None)  # always use the logged-in Claude account, never API billing
    return env


def _held(j):
    """A queued highlight run held back by the usage guard. A hold with a reset time ends by
    itself 30 s after that time (the run is then checked again before it starts)."""
    h = j.get("hold")
    if not h:
        return False
    if h.get("until") and time.time() >= h["until"] + 30:
        j.pop("hold", None)
        return False
    return True


def _guard_item(j):
    return {"path": j["path"], "game": j.get("game"),
            "family": "sonnet" if j.get("model") == "sonnet" else usage_guard.default_family()}


def _hl_step(tool, inp, cur):
    """Map an agent tool call to a PROCEDURE.md / run card step (only ever moves forward)."""
    text = json.dumps(inp, ensure_ascii=False).lower() if isinstance(inp, dict) else str(inp).lower()
    rules = [(6, ("ledger.py complete",)), (4, ("render_clip.py",)),
             (3, ("valorant_plan.py", "cs2_plan.py", "plan.json", "timeline.json")),
             (2, ("prep.py", "astats", "transcribe.py", "sheets.py", "valorant_killfeed.py", "cs2_killfeed.py",
                  "ebur128", "silencedetect")),
             (1, ("ffprobe",)), (0, ("ledger.py scan", "ledger.py claim"))]
    for step, keys in rules:
        if any(k in text for k in keys):
            return max(cur, step)
    if cur >= 4 and tool == "Read" and re.search(r"\.(jpg|png)", text):
        return max(cur, 5)
    return cur


def _activity(tool, inp):
    if not isinstance(inp, dict):
        return tool
    if tool in ("Bash", "PowerShell"):
        cmd = (inp.get("description") or inp.get("command") or "").strip().splitlines()
        return (cmd[0] if cmd else tool)[:110]
    if tool in ("Read", "Write", "Edit"):
        return f"{tool} {Path(inp.get('file_path', '')).name}"
    return tool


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

    def add_highlight(self, rec_path, game, ai_use=None, ai_account=None):
        # "valorant_model" is the setting's old key, kept so saved settings still apply
        model = SETTINGS.get("valorant_model", "sonnet") if scripted_game(game) else None
        with self.lock:
            if any(j["kind"] == "highlight" and j["path"].lower() == rec_path.lower()
                   and j["state"] in ("queued", "running") for j in self.jobs):
                return None
            j = self._new("highlight", path=rec_path, game=game, model=model or "default",
                          title=Path(rec_path).stem, steps=HL_STEPS, ai_use=ai_use, ai_account=ai_account)
            self.jobs.insert(0, j)
        self._save()
        return j["id"]

    def add_merge(self, out, clips, args, name, music):
        with self.lock:
            # args are kept in the saved history, so Retry also works after the app was restarted
            j = self._new("merge", path=str(out), title=name, steps=MERGE_STEPS, clips=clips, music=music,
                          args=list(args))
            self.jobs.insert(0, j)
        self._save()
        return j["id"]


    def add_upload(self, path, meta):
        with self.lock:
            j = self._new("upload", path=str(path), title=meta["title"], steps=["Upload", "Finish"], meta=meta,
                          progress=0.0, privacy=meta.get("privacy"))
            self.jobs.insert(0, j)
        self._save()
        return j["id"]

    def retry(self, jid):
        """Queue a failed or cancelled merge / upload again with the same settings. The new job
        takes the old card's place. Returns the new id, or None if it can't be retried."""
        with self.lock:
            j = self._find(jid)
            if not j or j["state"] not in ("failed", "cancelled"):
                return None
            if j["kind"] == "merge" and j.get("args"):
                n = self._new("merge", path=j["path"], title=j["title"], steps=MERGE_STEPS,
                              clips=j.get("clips"), music=j.get("music"), args=list(j["args"]))
            elif j["kind"] == "upload" and j.get("meta"):
                n = self._new("upload", path=j["path"], title=j["title"], steps=["Upload", "Finish"],
                              meta=j["meta"], progress=0.0, privacy=j.get("privacy"))
            else:
                return None
            self.jobs.remove(j)
            self.jobs.insert(0, n)
        self._save()
        return n["id"]

    def hold(self, jid, reason, until=None):
        """Keep a queued run from starting until `until` (epoch seconds), or until released."""
        with self.lock:
            j = self._find(jid)
            if j and j["state"] == "queued":
                j["hold"] = {"reason": reason, "until": until}
                j["activity"] = "Held: not enough usage left"
        self._save()

    def release(self, jid, use=None):
        """Start a held run now (it is checked again before it starts)."""
        with self.lock:
            j = self._find(jid)
            if not j or j["state"] != "queued":
                return False
            j.pop("hold", None)
            if use in ("key", "signin"):
                j["ai_use"] = use
            j["activity"] = "Waiting"
        self._save()
        return True

    def cancel(self, jid):
        with self.lock:
            j = self._find(jid)
            if not j:
                return False
            if j["state"] == "queued":
                j.update(state="cancelled", ended=time.time(), error="Cancelled before it started")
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

    # ------------------------------------------------------------ history (survives closing the app)
    @staticmethod
    def _prune_logs(cutoff):
        """Delete job logs (and other files in the logs folder) last written before the cutoff."""
        for f in (DATA / "logs").iterdir():
            try:
                if f.is_file() and f.stat().st_mtime <= cutoff:
                    f.unlink()
            except OSError:
                pass  # e.g. a log still open elsewhere; it goes on a later start

    def _load(self):
        cutoff = time.time() - KEEP_DAYS * 86400
        self._prune_logs(cutoff)
        try:
            saved = json.loads(HISTORY.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        pruned = False
        for j in saved:
            if j.get("state") not in ("queued", "running") and                     (j.get("ended") or j.get("started") or 0) <= cutoff:
                pruned = True
                continue
            if j.get("state") == "running" and j.get("kind") == "highlight":
                self._release(j["path"], "Stopped because Content Studio was closed")
            if j.get("state") in ("queued", "running"):  # the app was closed while it ran
                j.update(state="failed" if j["state"] == "running" else "cancelled",
                         ended=j.get("ended") or j.get("started") or time.time(),
                         error=j.get("error") or "Stopped because the app was closed")
            self.jobs.append(j)
        if pruned:
            self._save()

    @staticmethod
    def _release(path, reason):
        """Mark a recording whose run was cut off as failed, so Retry can start it again."""
        try:
            led = ledger.load()
            e = led["recordings"].get(ledger.key_of(Path(path)))
            if e and e.get("status") == "processing":
                e.update(status="failed", failed_at=ledger.now_iso(), reason=reason)
                ledger.save(led)
        except Exception:
            pass

    def wait_idle(self, timeout):
        """Wait until no job is running (used when the app closes after cancelling them)."""
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:
                if not any(j["state"] == "running" for j in self.jobs):
                    return True
            time.sleep(0.2)
        return False

    def _save(self):
        with self.lock:
            keep = [{k: v for k, v in j.items() if not k.startswith("_")} for j in self.jobs]
            done = [j for j in keep if j["state"] not in ("queued", "running")][:HISTORY_MAX]
            keep = [j for j in keep if j["state"] in ("queued", "running")] + done
        try:
            tmp = HISTORY.with_suffix(".tmp")
            tmp.write_text(json.dumps(keep, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, HISTORY)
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
                hl_running = sum(1 for x in self.jobs if x["kind"] == "highlight" and x["state"] == "running")
                busy = {x["kind"] for x in self.jobs if x["state"] == "running"}
                # highlight runs obey the limit; one merge and one upload can run beside them
                nxt = next((x for x in reversed(self.jobs) if x["state"] == "queued" and not _held(x) and
                            ((x["kind"] == "highlight" and hl_running < limit) or
                             (x["kind"] in ("merge", "upload") and x["kind"] not in busy))), None)
                if not nxt:
                    continue
                nxt.update(state="running", started=time.time(), activity="Starting")
            self._save()
            target = {"highlight": self._run_highlight, "merge": self._run_merge, "upload": self._run_upload}[nxt["kind"]]
            threading.Thread(target=self._guard, args=(target, nxt), daemon=True).start()

    def _guard(self, fn, j):
        try:
            fn(j)
        except Exception as e:  # never leave a job stuck in "running"
            with self.lock:
                j.update(state="failed", error=f"{type(e).__name__}: {e}", ended=time.time())
        self._save()
        self.on_change()

    def _finish(self, j, state, **kw):
        with self.lock:
            j.update(state=state, ended=time.time(), **kw)
            self.procs.pop(j["id"], None)
        self._save()

    # ------------------------------------------------------------ highlight
    def _run_highlight(self, j):
        rec = Path(j["path"])
        led = ledger.load()
        e = led["recordings"].get(ledger.key_of(rec))
        status = ledger.classify(rec, e) if rec.exists() else "missing"
        if status in ("failed", "stale"):
            led["recordings"].pop(ledger.key_of(rec), None)  # same as `ledger.py reset`
            ledger.save(led)
            status = "new"
        if status != "new":
            return self._finish(j, "failed", error=f"Can't start: the recording's status is '{status}'.")

        # usage guard: never start a run that wouldn't fit in what is left (checked again here,
        # right before starting, because other usage may have happened since it was queued)
        if not j.get("guard_skip"):
            with self.lock:
                j["activity"] = "Checking your usage"
            use = j.get("ai_use") or ai.mode()
            try:
                env0, _ = ai.run_env(use, j.get("ai_account"))
            except RuntimeError as e:
                return self._finish(j, "failed", error=str(e))
            g = usage_guard.check([_guard_item(j)], use, j.get("ai_account") or ai.account()["id"], env0)
            if g["blocked"] and use == "signin" and SETTINGS.get("ai_key_fallback") and ai.get_key():
                g2 = usage_guard.check([_guard_item(j)], "key")
                if not g2["blocked"]:
                    use, g = "key", g2
            if g["blocked"]:
                with self.lock:
                    j.update(state="queued", started=None, activity="Held: not enough usage left",
                             hold={"reason": g["reason"], "until": g.get("resets"), "use": use})
                self._save()
                return
            j["ai_use"] = use
            j["estimate"] = {k: v for k, v in g["each"][j["path"]].items() if k in ("usd", "usd_p90", "need", "minutes")}

        prompt = (f"Make highlights from this recording:\n{rec}\n\n"
                  "This run was started by the user from Content Studio. Process only this one recording. "
                  "Do not run cleanup or trash, and do not delete anything. "
                  "Finish with the report described in your instructions.")
        cmd = [CLAUDE, "-p", "--agents", str(agent_file()), "--agent", "highlight-maker", "--allowedTools", AGENT_TOOLS,
               "--output-format", "stream-json", "--verbose"]
        if j["model"] != "default":
            cmd += ["--model", j["model"]]
        log = DATA / "logs" / f"{time.strftime('%Y%m%d-%H%M%S')}-{j['id']}.jsonl"
        j["log"] = str(log)
        try:
            env, j["ai"] = ai.run_env(j.get("ai_use"), j.get("ai_account"))
        except RuntimeError as e:
            return self._finish(j, "failed", error=str(e))
        p = subprocess.Popen(cmd, cwd=str(PIPE), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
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
                    usage_guard.note_limits((j.get("ai") or {}).get("account"), info)
                    wins = info.get("unifiedWindows") or {}
                    near = any((w.get("utilization") or 0) >= 0.98 for w in wins.values())
                    if info.get("status") not in (None, "allowed", "allowed_warning") or near:
                        j["limit_hit"] = True
                    continue
                if t == "system" and ev.get("subtype") == "init":
                    with self.lock:
                        j["model_used"] = ev.get("model")
                        j["activity"] = "Reading instructions"
                elif t == "assistant":
                    for c in (ev.get("message") or {}).get("content") or []:
                        if c.get("type") == "tool_use":
                            with self.lock:
                                j["step"] = _hl_step(c.get("name"), c.get("input"), j["step"])
                                j["activity"] = _activity(c.get("name"), c.get("input"))
                        elif c.get("type") == "text" and c.get("text", "").strip():
                            last_text = c["text"].strip()
                elif t == "result":
                    result = ev
        p.wait()
        cancelled = j.get("_cancel")
        text = (result or {}).get("result") or last_text
        usage = None
        if result:
            u = result.get("usage") or {}
            usage = {"duration_s": round((result.get("duration_ms") or 0) / 1000),
                     "turns": result.get("num_turns"),
                     "tokens": sum(int(u.get(k) or 0) for k in ("input_tokens", "output_tokens",
                                                                 "cache_creation_input_tokens", "cache_read_input_tokens")),
                     "output_tokens": u.get("output_tokens"),
                     "cost_usd": result.get("total_cost_usd")}
        if usage:
            usage_guard.after_run(usage.get("cost_usd"), (j.get("ai") or {}).get("mode"))
        # the ledger is the truth about how it ended
        led = ledger.load()
        e = led["recordings"].get(ledger.key_of(rec)) or {}
        if e.get("status") == "processing":
            reason = "Cancelled from Content Studio" if cancelled else "Agent stopped before finishing"
            e.update(status="failed", failed_at=ledger.now_iso(), reason=reason)
            ledger.save(led)
        e_status = e.get("status")
        blob = (text or "") + " " + " ".join(raw_tail)
        if cancelled:
            return self._finish(j, "cancelled", report=text, usage=usage, error="Cancelled")
        if e_status == "done":
            return self._finish(j, "done", step=len(HL_STEPS) - 1, report=text, usage=usage,
                                clips=e.get("clip_count"), clips_dir=e.get("clips_dir"))
        auth_fail = re.search(r"log ?in|/login|authenticat|invalid api key|oauth", blob, re.I) and not result
        if j.get("limit_hit"):
            err = ("Stopped: your Claude usage limit was reached during the run (the estimate was too low). "
                   "Run it again after the limit resets; the recording is ready to retry.")
        elif re.search(r"credit balance is too low", blob, re.I):
            err = ("Your Anthropic credit balance is too low. Add credits in the Anthropic Console, "
                   "or switch to your Claude sign-in in Settings → AI.")
        elif auth_fail and (j.get("ai") or {}).get("mode") == "key":
            err = "Anthropic didn't accept the API key. Check it in Settings → AI."
        elif auth_fail:
            err = LOGIN_HINT
        else:
            err = (e.get("reason") or (text[-400:] if text else "") or " ".join(raw_tail)[-400:]
                   or f"claude exited with code {p.returncode}")
        self._finish(j, "failed", report=text, usage=usage, error=err)

    # ------------------------------------------------------------ YouTube upload
    def _run_upload(self, j):
        from . import youtube
        src = Path(j["path"])
        if not src.exists():
            return self._finish(j, "failed", error="The merged video no longer exists.")
        with self.lock:
            j["activity"] = "Uploading to YouTube"

        def progress(f):
            with self.lock:
                j["progress"] = round(f, 4)
                j["activity"] = f"Uploading to YouTube, {f * 100:.0f}% of {src.stat().st_size / 1048576:.0f} MB"
        try:
            res = youtube.upload(src, j["meta"], progress, lambda: bool(j.get("_cancel")))
            thumb = j["meta"].get("thumbnail")
            if thumb and Path(thumb).exists():
                with self.lock:
                    j["activity"] = "Setting the thumbnail"
                res["thumbnail"] = youtube.set_thumbnail(res["id"], thumb)
        except youtube.YTError as e:
            if j.get("_cancel"):
                return self._finish(j, "cancelled", error="Cancelled. Nothing was published.")
            return self._finish(j, "failed", error=str(e))
        record = src.with_suffix(".youtube.json")
        history = []
        if record.exists():
            try:
                old = json.loads(record.read_text(encoding="utf-8"))
                history = old if isinstance(old, list) else [old]
            except (OSError, ValueError):
                pass
        record.write_text(json.dumps(history + [res], indent=1, ensure_ascii=False), encoding="utf-8")
        forced = res["privacy_requested"] in ("public", "unlisted") and res["privacy"] == "private"
        self._finish(j, "done", step=1, progress=1.0, out=res["url"], studio=res["studio"], yt=res, forced_private=forced,
                     report=("YouTube kept this video Private (new API apps can only upload privately until Google "
                             "reviews them). Open it in YouTube Studio to make it public.") if forced else
                     f"Uploaded as {res['privacy_requested']}: {res['url']}"
                     + (f" Thumbnail {res['thumbnail']}" if res.get("thumbnail") else ""))


    # ------------------------------------------------------------ merge
    def _run_merge(self, j):
        cmd = [PYTHON, "-u", str(PIPE / "merge_highlights.py")] + j["args"]
        log = DATA / "logs" / f"{time.strftime('%Y%m%d-%H%M%S')}-{j['id']}-merge.log"
        j["log"] = str(log)
        p = subprocess.Popen(cmd, cwd=str(PIPE), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             env=_child_env(), creationflags=NO_WINDOW, text=True, encoding="utf-8",
                             errors="replace", bufsize=1)
        with self.lock:
            self.procs[j["id"]] = p
        out_path, tail = None, []
        with open(log, "w", encoding="utf-8") as lf:
            for line in p.stdout:
                lf.write(line)
                s = line.strip()
                tail = (tail + [s])[-30:]
                with self.lock:
                    if re.search(r"actions, \d+ deaths", s):
                        j["step"], j["activity"] = max(j["step"], 0), s.split(":")[0]
                    elif s.startswith("music:"):
                        j["step"], j["activity"] = max(j["step"], 1), s
                    elif s.startswith("plan ("):
                        j["step"], j["activity"] = 3, f"Encoding with the {paths.ENCODER_NAMES.get(paths.video_encoder(), 'GPU')}"
                    elif s.startswith("over "):
                        j["activity"] = s
                    m = re.match(r"merged \d+ clips -> (.+?)\s+planned", s)
                    if m:
                        out_path = m.group(1)
        p.wait()
        if j.get("_cancel"):
            # only one merge runs at a time, so any half-written output is this one's
            for f in Path(j["path"]).parent.glob("*.mp4.part"):   # merged root, or Shorts/<video>/
                f.unlink(missing_ok=True)
            return self._finish(j, "cancelled", error="Cancelled")
        if p.returncode == 0 and out_path:
            try:
                a = j.get("args") or []
                fmt = a[a.index("--format") + 1] if "--format" in a[:-1] else None
                library.record_usage(j.get("clips") or [], out_path, fmt, j.get("music"))
            except OSError:
                pass  # the merge itself worked; only the usage history wasn't written
            self._finish(j, "done", step=len(MERGE_STEPS) - 1, out=out_path,
                         report=next((t for t in reversed(tail) if t.startswith("merged")), ""))
            return
        self._finish(j, "failed", error="\n".join(t for t in tail if t)[-600:] or f"exit code {p.returncode}")
