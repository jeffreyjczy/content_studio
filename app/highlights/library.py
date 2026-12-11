"""Reads recordings, shorts and merged videos from disk; ffprobe metadata and thumbnail caches."""
import hashlib
import json
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from .common import DATA, FFMPEG, FFPROBE, HIGHLIGHTS_ROOT, ledger, merged_root, run  # noqa: F401

VIDEO_EXTS = {".mp4", ".mkv", ".mov"}
_probe_lock = threading.Lock()
_PROBE_FILE = DATA / "probe_cache.json"
try:
    _probe = json.loads(_PROBE_FILE.read_text(encoding="utf-8"))
except (OSError, ValueError):
    _probe = {}
_probe_dirty = False
_thumb_gate = threading.Semaphore(3)  # at most 3 ffmpeg thumbnail decodes at once


def file_id(path):
    return hashlib.sha1(str(path).lower().encode("utf-8")).hexdigest()[:12]


def _stamp(p):
    st = p.stat()
    return f"{st.st_size}:{int(st.st_mtime)}"


def probe(path):
    """{dur, w, h, fps, audio} for a media file, cached by size+mtime."""
    global _probe_dirty
    p = Path(path)
    key, stamp = str(p).lower(), _stamp(p)
    with _probe_lock:
        hit = _probe.get(key)
        if hit and hit.get("stamp") == stamp:
            return hit
    info = {"stamp": stamp, "dur": 0.0, "w": 0, "h": 0, "fps": 0, "audio": 0}
    r = run([FFPROBE, "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,avg_frame_rate",
             "-of", "json", str(p)], timeout=60)
    try:
        d = json.loads(r.stdout or "{}")
        info["dur"] = float(d.get("format", {}).get("duration") or 0)
        for s in d.get("streams", []):
            if s.get("codec_type") == "video" and not info["w"]:
                info["w"], info["h"] = s.get("width", 0), s.get("height", 0)
                num, _, den = (s.get("avg_frame_rate") or "0/1").partition("/")
                info["fps"] = round(float(num) / float(den or 1)) if float(den or 1) else 0
            elif s.get("codec_type") == "audio":
                info["audio"] += 1
    except (ValueError, ZeroDivisionError):
        pass
    with _probe_lock:
        _probe[key] = info
        _probe_dirty = True
    return info


def save_probe_cache():
    global _probe_dirty
    with _probe_lock:
        if not _probe_dirty:
            return
        tmp = _PROBE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(_probe), encoding="utf-8")
        os.replace(tmp, _PROBE_FILE)
        _probe_dirty = False


def res_label(info):
    w, h = info.get("w") or 0, info.get("h") or 0
    if not h:
        return ""
    short = min(w, h)
    return f"{short}p{info.get('fps') or ''}"


def thumb(path, frac=0.1, width=480, index=None):
    """Path to a cached JPEG frame. index (0-7) gives the hover-scrub frames."""
    p = Path(path)
    key = hashlib.sha1(f"{str(p).lower()}|{_stamp(p)}|{frac if index is None else 'i' + str(index)}|{width}"
                       .encode("utf-8")).hexdigest()
    out = DATA / "thumbs" / f"{key}.jpg"
    if out.exists():
        return out
    dur = probe(p)["dur"] or 1
    t = dur * ((index + 0.5) / 8 if index is not None else frac)
    t = max(0.0, min(t, dur - 0.5))
    tmp = out.with_suffix(".part.jpg")
    with _thumb_gate:
        if out.exists():
            return out
        run([FFMPEG, "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(p), "-frames:v", "1",
             "-vf", f"scale={width}:-2", "-q:v", "5", str(tmp)], timeout=60)
        if tmp.exists():
            os.replace(tmp, out)
    return out if out.exists() else None


# ---------------------------------------------------------------- footage
def scan_footage():
    led = ledger.load()
    rows = []
    paths = list(ledger.iter_recordings())
    with ThreadPoolExecutor(6) as ex:
        infos = list(ex.map(lambda p: probe(p), paths))
    for p, info in zip(paths, infos):
        e = led["recordings"].get(ledger.key_of(p))
        try:
            status = ledger.classify(p, e)
            st = p.stat()
        except OSError:
            continue
        rows.append({
            "id": file_id(p), "path": str(p), "file": p.name, "game": p.parent.name, "status": status,
            "size": st.st_size, "ts": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="minutes"),
            "recorded": recorded_at(p.name) or datetime.fromtimestamp(st.st_mtime).isoformat(timespec="minutes"),
            "dur": info["dur"], "res": res_label(info), "w": info["w"], "h": info["h"], "fps": info["fps"],
            "audio": info["audio"],
            "clips": (e or {}).get("clip_count"), "clips_dir": (e or {}).get("clips_dir"),
            "reason": (e or {}).get("reason"), "completed_at": (e or {}).get("completed_at"),
            "failed_at": (e or {}).get("failed_at"),
        })
    save_probe_cache()
    return rows


_NV = re.compile(r"(\d{4})\.(\d{2})\.(\d{2}) - (\d{2})\.(\d{2})")
_AMD = re.compile(r"(\d{4})\.(\d{2})\.(\d{2})-(\d{2})\.(\d{2})")


def recorded_at(name):
    m = _NV.search(name) or _AMD.search(name)
    if not m:
        return None
    y, mo, d, h, mi = m.groups()
    return f"{y}-{mo}-{d}T{h}:{mi}"


# ---------------------------------------------------------------- shorts
_SECTION = re.compile(r"^(TITLE|DESCRIPTION|HASHTAGS|STORY|HOOK IDEA)[^:\n]*:\s*$", re.M)


def parse_txt(path):
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except OSError:
        return {}
    out, parts = {}, _SECTION.split(text)
    for i in range(1, len(parts) - 1, 2):
        out[parts[i].lower()] = parts[i + 1].strip()
    return out


_FAV_FILE = DATA / "favorites.json"
_fav_lock = threading.Lock()


def clip_type(path):
    """The clip's "type" from its folder's clips.json ("raid", "moment", ...), or None."""
    f = Path(path)
    try:
        data = json.loads((f.parent / "clips.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return next((c.get("type") for c in data.get("clips", []) if c.get("file") == f.name), None)


def favorites():
    """Lower-cased paths of the shorts the user starred."""
    try:
        return set(json.loads(_FAV_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        return set()


def set_favorite(paths, on):
    """Star or unstar shorts. Entries for files that no longer exist are dropped."""
    with _fav_lock:
        fav = favorites()
        for p in paths:
            (fav.add if on else fav.discard)(str(Path(p)).lower())
        fav = {p for p in fav if Path(p).exists()}
        tmp = _FAV_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(sorted(fav), indent=1), encoding="utf-8")
        os.replace(tmp, _FAV_FILE)
    return sorted(fav)


_USAGE_FILE = DATA / "usage.json"
_usage_lock = threading.Lock()


FORMATS = ("short", "long")   # 9:16 YouTube Shorts and 16:9 videos keep separate usage


def _video_fmt(f):
    """short (9:16) or long (16:9) for a merged video on disk, else None."""
    try:
        info = probe(f)
    except Exception:  # missing or unreadable file
        return None
    if not info.get("w") or not info.get("h"):
        return None
    return "short" if info["h"] > info["w"] else "long"


def _merged_sidecars():
    """{merged video path: (format, [clip paths])} from the .json next to each merged video."""
    root = merged_root()
    out = {}
    if root.exists():
        for f in root.glob("*.mp4"):
            try:
                side = json.loads(f.with_suffix(".json").read_text(encoding="utf-8"))
                out[str(f)] = (_video_fmt(f), [c.get("file") for c in side.get("clips", []) if c.get("file")])
            except (OSError, ValueError, AttributeError):
                pass
    return out


def _load_usage():
    try:
        u = json.loads(_USAGE_FILE.read_text(encoding="utf-8"))
        if isinstance(u, dict) and isinstance(u.get("clips"), dict):
            return u
    except (OSError, ValueError):
        pass
    return {"clips": {}}


def _write_usage(u):
    tmp = _USAGE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(u, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, _USAGE_FILE)


_VER = re.compile(r"(\s+v\d+)+$", re.I)


def _fill_formats(u):
    """Entries written before formats were tracked: read the format from the merged video, or,
    when it was deleted, from another version of it ("Name" / "Name v2" share their format).
    Returns True when something was filled in."""
    entries = [e for lst in u["clips"].values() for e in lst]
    known = {}
    for e in entries:
        out = e.get("out", "")
        if e.get("fmt") in FORMATS:
            known[out.lower()] = e["fmt"]
        elif out and Path(out).exists():
            f = _video_fmt(out)
            if f:
                known[out.lower()] = f
    by_base = {}
    for out, f in known.items():
        by_base.setdefault(_VER.sub("", Path(out).stem).lower(), f)
    changed = False
    for e in entries:
        if e.get("fmt") in FORMATS:
            continue
        out = e.get("out", "")
        f = known.get(out.lower()) or by_base.get(_VER.sub("", Path(out).stem).lower())
        if f:
            e["fmt"] = f
            changed = True
    return changed


def record_usage(clips, out, fmt=None, music=None):
    """Remember that these shorts (and this music track) went into the merged video `out`
    (format short = 9:16 or long = 16:9). Kept even when the merged video is deleted later,
    so auto-fill keeps preferring shorts not used yet in that format."""
    fmt = fmt if fmt in FORMATS else _video_fmt(out)
    with _usage_lock:
        u = _load_usage()
        at = datetime.now().isoformat(timespec="minutes")
        for c in clips:
            lst = u["clips"].setdefault(str(Path(c)).lower(), [])
            if not any(e.get("out", "").lower() == str(out).lower() for e in lst):
                lst.append({"out": str(out), "at": at, "fmt": fmt})
        if music:
            lst = u.setdefault("music", {}).setdefault(str(Path(music)).lower(), [])
            if not any(e.get("out", "").lower() == str(out).lower() for e in lst):
                lst.append({"out": str(out), "at": at, "fmt": fmt})
        _write_usage(u)


def _music_from_logs():
    """{merged video path (lower): music file name} from the merge job logs."""
    found = {}
    for log in sorted((DATA / "logs").glob("*-merge.log")):
        try:
            text = log.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = re.search(r"^\s*music: (.+?)\s{2,}[\d.]+ BPM", text, re.M)
        o = re.search(r"^merged \d+ clips -> (.+?)\s+planned", text, re.M)
        if m and o:
            found[o.group(1).strip().lower()] = m.group(1).strip()
    return found


def music_usage(music_dir):
    """{lower-cased track path: {"short": n, "long": n}}: how many different 9:16 and 16:9
    videos used the track. Re-renders of one video ("Name", "Name v2") count once. Sources:
    the usage history, plus the sidecars of merged videos still on disk."""
    with _usage_lock:
        u = _load_usage()
        if not u.get("music_seeded"):
            # first run: merges recorded before music was tracked get their track from the
            # merged video's sidecar or, when the video is gone, from its merge log
            outs = {}
            for lst in u["clips"].values():
                for e in lst:
                    if e.get("out"):
                        outs.setdefault(e["out"].lower(), e)
            logs = _music_from_logs()
            for key, e in outs.items():
                track = None
                try:
                    side = json.loads(Path(e["out"]).with_suffix(".json").read_text(encoding="utf-8"))
                    track = side.get("music")
                except (OSError, ValueError, AttributeError):
                    if logs.get(key):
                        track = str(Path(music_dir) / logs[key])
                if track:
                    lst = u.setdefault("music", {}).setdefault(str(Path(track)).lower(), [])
                    if not any(x.get("out", "").lower() == key for x in lst):
                        lst.append({"out": e["out"], "at": e.get("at"), "fmt": e.get("fmt")})
            u["music_seeded"] = True
            _write_usage(u)
    outs = {}   # track -> {out: fmt}
    for k, lst in (u.get("music") or {}).items():
        for e in lst:
            outs.setdefault(k, {})[e.get("out", "").lower()] = e.get("fmt")
    root = merged_root()
    if root.exists():
        for f in root.glob("*.mp4"):
            try:
                side = json.loads(f.with_suffix(".json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(side, dict) and side.get("music"):
                outs.setdefault(str(Path(side["music"])).lower(), {}).setdefault(str(f).lower(), _video_fmt(f))
    res = {}
    for k, m in outs.items():
        videos = {}
        for out, f in m.items():
            videos.setdefault((_VER.sub("", Path(out).stem).lower(), f), True)
        res[k] = {f: sum(1 for (_, v) in videos if v == f or v not in FORMATS) for f in FORMATS}
    return res


def usage_by_format():
    """{lower-cased short path: {"short": n, "long": n}}: how many 9:16 and 16:9 merged videos
    each short went into (usage history plus merged videos still on disk). A merge whose
    format can't be told counts for both."""
    with _usage_lock:
        u = _load_usage()
        changed = False
        if not u.get("seeded"):  # first run: take in the merges already on disk
            for out, (fmt, clips) in _merged_sidecars().items():
                for c in clips:
                    lst = u["clips"].setdefault(str(Path(c)).lower(), [])
                    if not any(e.get("out", "").lower() == out.lower() for e in lst):
                        lst.append({"out": out, "at": None, "fmt": fmt})
            u["seeded"] = changed = True
        if any(e.get("fmt") not in FORMATS for lst in u["clips"].values() for e in lst):
            changed = _fill_formats(u) or changed
        if changed:
            _write_usage(u)
    outs = {}   # path -> {out: fmt}
    for k, lst in u["clips"].items():
        for e in lst:
            outs.setdefault(k, {})[e.get("out", "").lower()] = e.get("fmt")
    for out, (fmt, clips) in _merged_sidecars().items():
        for c in clips:
            outs.setdefault(str(Path(c)).lower(), {}).setdefault(out.lower(), fmt)
    res = {}
    for k, m in outs.items():
        res[k] = {f: sum(1 for v in m.values() if v == f or v not in FORMATS) for f in FORMATS}
        res[k]["any"] = len(m)
    return res


def usage_counts(fmt=None):
    """{lower-cased short path: merged videos it went into}, for one format or (None) both."""
    key = fmt if fmt in FORMATS else "any"
    return {k: v[key] for k, v in usage_by_format().items() if v[key]}


_score_lock = threading.Lock()
PARTS = ("hook", "action", "payoff")


def set_score(path, parts=None):
    """Your own score for a short: hook / action / payoff (0-10 each) in its clips.json, so
    auto-fill, the merge order and the cards all use it. The pipeline's score is kept as
    score_auto. parts=None puts the pipeline's score back."""
    f = Path(path)
    mj = f.parent / "clips.json"
    with _score_lock:
        try:
            data = json.loads(mj.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            raise ValueError("This short has no clips.json, so it has no score to change.")
        entry = next((c for c in data.get("clips", []) if str(c.get("file", "")).lower() == f.name.lower()), None)
        if entry is None:
            raise ValueError("This short isn't listed in its clips.json.")
        if parts is None:
            if "score_auto" in entry:
                entry["score"] = entry.pop("score_auto")
                auto_parts = entry.pop("score_parts_auto", None)
                if auto_parts:
                    entry["score_parts"] = auto_parts
                else:
                    entry.pop("score_parts", None)
                entry.pop("score_by", None)
        else:
            p = {k: max(0, min(10, int(round(float(parts.get(k, 0)))))) for k in PARTS}
            if "score_auto" not in entry:
                entry["score_auto"] = entry.get("score")
                if entry.get("score_parts"):
                    entry["score_parts_auto"] = entry["score_parts"]
            entry["score_parts"] = p
            entry["score"] = round(sum(p.values()) * 10 / 3)
            entry["score_by"] = "you"
        tmp = mj.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, mj)
    return {"score": entry.get("score"), "parts": entry.get("score_parts"), "score_auto": entry.get("score_auto"),
            "edited": "score_auto" in entry}


def _clip_sets():
    """Every folder under E:\\Highlights that holds .mp4 shorts."""
    if not HIGHLIGHTS_ROOT.exists():
        return []
    sets = {}
    for f in HIGHLIGHTS_ROOT.rglob("*.mp4"):
        sets.setdefault(f.parent, []).append(f)
    return sorted(sets.items(), key=lambda kv: str(kv[0]).lower())


def scan_shorts():
    led = ledger.load()
    by_dir = {}
    for e in led["recordings"].values():
        if e.get("clips_dir"):
            by_dir[str(Path(e["clips_dir"])).lower()] = e
    sets = []
    fav = favorites()
    all_sets = _clip_sets()
    with ThreadPoolExecutor(8) as ex:  # warm the probe cache in parallel
        list(ex.map(probe, [f for _, files in all_sets for f in files]))
    for folder, files in all_sets:
        rel = folder.relative_to(HIGHLIGHTS_ROOT).parts
        game = rel[0] if len(rel) > 1 else "Other"
        label = " / ".join(rel[1:]) if len(rel) > 1 else rel[0]
        meta, data = {}, {}
        mj = folder / "clips.json"
        if mj.exists():
            try:
                data = json.loads(mj.read_text(encoding="utf-8-sig"))
                meta = {c.get("file"): c for c in data.get("clips", [])}
            except (OSError, ValueError):
                pass
        e = by_dir.get(str(folder).lower())
        clips = []
        for f in sorted(files, key=lambda x: x.name.lower()):
            m = meta.get(f.name, {})
            txt = parse_txt(f.with_suffix(".txt"))
            yt = m.get("youtube") or {}
            num = re.match(r"(\d+)([a-z]*)\s*-\s*(.*)$", f.stem)   # 01b = 2nd piece split from 01
            title = yt.get("title") or txt.get("title") or m.get("title") or (num.group(3) if num else f.stem)
            tags = yt.get("hashtags")
            tags = " ".join(tags) if isinstance(tags, list) else (tags or txt.get("hashtags") or "")
            info = probe(f)
            score = m.get("score")
            if isinstance(score, (int, float)) and score <= 10:  # older runs scored 0-10
                score = round(score * 10)
            clips.append({
                "id": file_id(f), "path": str(f), "file": f.name, "n": int(num.group(1)) if num else None,
                "sub": num.group(2) if num else "", "name": num.group(3) if num else f.stem, "title": title, "score": score,
                "score_edited": "score_auto" in m, "score_auto": m.get("score_auto"),
                "parts": m.get("score_parts"), "hook": m.get("hook") or txt.get("hook idea") or "",
                "story": m.get("story") or txt.get("story") or m.get("why") or "",
                "desc": yt.get("description") or txt.get("description") or "", "tags": tags,
                "len": m.get("length") or info["dur"], "type": m.get("type"),
                "kills": sum(1 for e in m.get("events") or [] if e.get("type") in ("kill", "action")),
                "split_from": m.get("split_from"),
                "size": f.stat().st_size, "fav": str(f).lower() in fav,
            })
        sets.append({"id": file_id(folder), "path": str(folder), "game": game, "label": label,
                     "processed_at": data.get("processed_at"), "source": data.get("source") or (e or {}).get("path"),
                     "current": bool(e), "clips": clips})
    save_probe_cache()
    return sets


# ---------------------------------------------------------------- merged
def _thumb_info(f):
    from . import thumbs
    meta = thumbs.info(f)
    if not meta:
        return None
    p = thumbs.paths(f)
    meta.update(path=str(p["use"]), v=int(p["use"].stat().st_mtime), work=str(p["work"]))
    return meta


def _game_of(clips):
    """The game most of a merged video's shorts come from (E:\\Highlights\\<game>\\...)."""
    count = {}
    for c in clips:
        try:
            g = Path(c).relative_to(HIGHLIGHTS_ROOT).parts[0]
        except (ValueError, IndexError, TypeError):
            continue
        count[g] = count.get(g, 0) + 1
    return max(count, key=count.get) if count else None


SHORTS_DIR = "Shorts"   # vertical shorts made from a merged video: <merged root>/Shorts/<video name>/


def merged_shorts_dir(merged_path):
    """Where the vertical shorts made from this merged video go (Make shorts)."""
    return merged_root() / SHORTS_DIR / Path(merged_path).stem


def _merged_entry(f, parent=None):
    side = {}
    sj = f.with_suffix(".json")
    if sj.exists():
        try:
            side = json.loads(sj.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    info = probe(f)
    st = f.stat()
    yt = []
    yj = f.with_suffix(".youtube.json")
    if yj.exists():
        try:
            yt = json.loads(yj.read_text(encoding="utf-8"))
            yt = yt if isinstance(yt, list) else [yt]
        except (OSError, ValueError):
            yt = []
    return {
        "id": file_id(f), "path": str(f), "name": f.stem, "size": st.st_size, "youtube": yt,
        "ts": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="minutes"),
        "len": side.get("length") or info["dur"], "w": info["w"], "h": info["h"],
        "fmt": "short" if info["h"] > info["w"] else "long",
        "music": side.get("music"), "style": side.get("style"), "bpm": side.get("bpm"),
        "music_start": side.get("music_start"), "intro": side.get("intro"), "outro": side.get("outro"),
        "clips": [c.get("file") for c in side.get("clips", [])],
        "scores": [c.get("score") for c in side.get("clips", [])],   # at merge time (UI prefers current)
        "game": _game_of([c.get("file") for c in side.get("clips", [])]),
        "thumb": _thumb_info(f),
        # a vertical short made from a merged video (Make shorts): the folder is named after it
        "parent": parent,
    }


def scan_merged():
    """Merged videos, newest first, plus the vertical shorts made from them (Make shorts), which
    carry `parent` = the merged video's name (their folder under Shorts/)."""
    root = merged_root()
    out = []
    if not root.exists():
        return out
    files = [(f, None) for f in root.glob("*.mp4")]
    sd = root / SHORTS_DIR
    if sd.is_dir():
        files += [(f, f.parent.name) for f in sd.glob("*/*.mp4")]
    for f, parent in sorted(files, key=lambda x: -x[0].stat().st_mtime):
        try:
            out.append(_merged_entry(f, parent))
        except OSError:
            continue   # deleted while scanning
    save_probe_cache()
    return out


def playbooks():
    """Game playbooks rendered to HTML (read-only viewer; they're edited with Claude outside the app)."""
    from markdown_it import MarkdownIt
    from .common import PIPE, RECORDINGS_ROOT
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    gdir = PIPE / "games"
    files = sorted(gdir.glob("*.md"), key=lambda f: (f.stem.startswith("_"), f.stem.lower()))
    own = {f.stem.lower() for f in files if not f.stem.startswith("_")}
    folders = sorted({p.name for p in RECORDINGS_ROOT.iterdir() if p.is_dir()} |
                     {p.name for p in HIGHLIGHTS_ROOT.iterdir() if p.is_dir()}) if RECORDINGS_ROOT.exists() else []
    out = []
    for f in files:
        text = f.read_text(encoding="utf-8-sig")
        default = f.stem.startswith("_")
        used_by = [g for g in folders if g.lower() not in own] if default else [f.stem]
        out.append({
            "id": f.stem, "game": "Other games" if default else f.stem, "default": default, "file": str(f),
            "updated": datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="minutes"),
            "used_by": used_by, "html": md.render(text),
        })
    return out


def recording_rate():
    """How fast the current recording settings fill the disk, measured from the newest finished
    recordings: bytes per second (video + Adrenalin's .m4a mic file), with the resolution and
    frame rate of the newest one. Older recordings made at other settings are left out."""
    from .common import RECORDINGS_ROOT
    import time as _t
    now = _t.time()
    files = []
    if RECORDINGS_ROOT.exists():
        for p in RECORDINGS_ROOT.rglob("*"):
            if p.suffix.lower() in VIDEO_EXTS:
                try:
                    st = p.stat()
                except OSError:
                    continue
                if now - st.st_mtime > 90 and st.st_size > 200e6:   # skip a live or tiny recording
                    files.append((st.st_mtime, p, st.st_size))
    files.sort(key=lambda x: -x[0])
    used, setting = [], None
    for mt, p, sz in files[:12]:
        info = probe(p)
        if not info["dur"] or not info["h"]:
            continue
        key = (info["w"], info["h"], info["fps"])
        if setting is None:
            setting = key
        if key != setting:
            continue
        side = p.with_suffix(".m4a")
        extra = side.stat().st_size if side.exists() else 0
        used.append((sz + extra, info["dur"]))
        if len(used) >= 6:
            break
    save_probe_cache()
    if not used:
        return None
    rates = [b / d for b, d in used]
    return {"bps": sum(b for b, _ in used) / sum(d for _, d in used), "low": min(rates), "high": max(rates),
            "w": setting[0], "h": setting[1], "fps": setting[2], "files": len(used)}


_rate_cache = {"at": 0, "val": None}


def disk_usage(rescan=True):
    """Free space on the recordings drive, and roughly how many hours of recording fit in it
    at the current settings. The recording rate is re-measured only when rescan is set (the
    app asks on open, after a job and after a recording); otherwise the last rate is reused."""
    import shutil
    import time as _t
    from .common import RECORDINGS_ROOT
    root = RECORDINGS_ROOT if RECORDINGS_ROOT.exists() else HIGHLIGHTS_ROOT
    try:
        u = shutil.disk_usage(str(root.anchor or root))
        out = {"drive": root.drive or str(root), "free": u.free, "total": u.total}
    except OSError:
        return {"drive": root.drive or str(root), "free": 0, "total": 0}
    out["at"] = _t.time()
    if rescan or not _rate_cache["at"]:
        try:
            _rate_cache["val"] = recording_rate()
        except Exception:  # measuring is a nice-to-have; never break the disk readout
            _rate_cache["val"] = None
        _rate_cache["at"] = _t.time()
    r = _rate_cache["val"]
    if r:
        keep = 2e9   # leave a little room: Windows and the app need some free space
        out["rec"] = {**r, "secs": max(0.0, (u.free - keep) / r["bps"]),
                      "secs_low": max(0.0, (u.free - keep) / r["high"]), "secs_high": max(0.0, (u.free - keep) / r["low"])}
    return out


# ---------------------------------------------------------------- saved merge queues
# The merge queue with its settings (format, music, style, opening, ending, sound, volumes, name,
# an auto-fill music start), saved under a name to open again later. Kept in DATA/queues.json.
QUEUES = DATA / "queues.json"
_queues_lock = threading.Lock()
QUEUE_KEYS = ("fmt", "hq", "style", "intro", "outro", "music", "mix", "mvol", "ovol", "name",
              "musicStart", "musicStartFor", "musicDrop")


def _load_queues():
    try:
        return json.loads(QUEUES.read_text(encoding="utf-8")).get("queues", [])
    except (OSError, ValueError):
        return []


def _save_queues(qs):
    QUEUES.parent.mkdir(parents=True, exist_ok=True)
    tmp = QUEUES.with_suffix(".tmp")
    tmp.write_text(json.dumps({"queues": qs}, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, QUEUES)


def saved_queues():
    """Saved queues, newest change first; each says how many of its shorts are gone."""
    qs = _load_queues()
    for q in qs:
        q["missing"] = sum(1 for p in q.get("clips", []) if not Path(p).exists())
    return sorted(qs, key=lambda q: q.get("updated") or "", reverse=True)


def save_queue(o):
    """o = {id (to update; none = new), title, clips, merge}. Returns the saved entry."""
    title = re.sub(r"\s+", " ", str(o.get("title") or "")).strip()[:80]
    clips = [str(p) for p in o.get("clips") or [] if str(p).lower().endswith(".mp4")]
    if not clips:
        raise ValueError("The merge queue is empty.")
    merge = {k: v for k, v in (o.get("merge") or {}).items() if k in QUEUE_KEYS}
    now = datetime.now().isoformat(timespec="seconds")
    with _queues_lock:
        qs = _load_queues()
        q = next((x for x in qs if x["id"] == o.get("id")), None) if o.get("id") else None
        if q is None:
            if not title:
                raise ValueError("Give the queue a name.")
            q = {"id": hashlib.sha1(f"{title}|{now}|{len(qs)}".encode()).hexdigest()[:12], "created": now}
            qs.append(q)
        q.update({"title": title or q.get("title") or "Queue", "clips": clips, "merge": merge, "updated": now})
        _save_queues(qs)
    return dict(q, missing=sum(1 for p in clips if not Path(p).exists()))


def rename_queue(qid, title):
    title = re.sub(r"\s+", " ", str(title or "")).strip()[:80]
    if not title:
        raise ValueError("Give the queue a name.")
    with _queues_lock:
        qs = _load_queues()
        q = next((x for x in qs if x["id"] == qid), None)
        if q is None:
            raise ValueError("That saved queue is gone.")
        q["title"] = title
        _save_queues(qs)
    return q


def delete_queue(qid):
    with _queues_lock:
        qs = _load_queues()
        left = [x for x in qs if x["id"] != qid]
        if len(left) == len(qs):
            raise ValueError("That saved queue is gone.")
        _save_queues(left)
