"""Thumbnails for merged videos: frames from make_thumbnail.py, picked by the user.

Text-free, stylised thumbnails (HUD cropped away, punchy colour, glow, zoom blur), plus the
YouTube title the upload form starts with. Files next to the merged video <name>.mp4:
  <name>.thumb.jpg          the thumbnail that is used (card, YouTube upload)
  <name>.thumb.json         {pick, layout, title, by}
  (<name>.thumb-clean.jpg and .thumb-mirror.jpg come from older versions)
The frame candidates and the style previews (preview-<n>-<style>.jpg) live in %LOCALAPPDATA%\\ContentStudio\\highlights\\thumbs-work\\<name>.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .common import DATA, NO_WINDOW, PIPE

WORK = DATA / "thumbs-work"
# make_thumbnail.py needs Pillow, which is installed in the app's .venv (not the system Python)
PYTHON = str(Path(sys.executable).with_name("python.exe"))
LAYOUTS = ("clean", "mirror", "focus", "neon", "cinematic", "glitch", "speed", "trio")  # make_thumbnail.TEXT_FREE



def paths(merged):
    m = Path(merged)
    return {"use": m.with_suffix(".thumb.jpg"), "clean": m.with_suffix(".thumb-clean.jpg"),
            "mirror": m.with_suffix(".thumb-mirror.jpg"), "meta": m.with_suffix(".thumb.json"),
            "work": WORK / m.stem}


def files(merged):
    """Every thumbnail file of a merged video (for deleting it together with the video)."""
    p = paths(merged)
    old = [Path(merged).with_suffix(e) for e in (".thumb-hero.jpg", ".thumb-badge.jpg")]
    return [p["use"], p["clean"], p["mirror"], p["meta"]] + old



def _length(merged):
    try:
        return float(json.loads(Path(merged).with_suffix(".json").read_text(encoding="utf-8")).get("length") or 0)
    except (OSError, ValueError):
        return 0.0


def candidates(merged, log):
    p = paths(merged)
    if p["work"].exists():
        shutil.rmtree(p["work"], ignore_errors=True)
    r = subprocess.run([PYTHON, str(PIPE / "make_thumbnail.py"), "candidates", str(merged), str(p["work"])],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    log(r.stdout + r.stderr)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip()[-400:] or "couldn't grab frames")
    info = json.loads((p["work"] / "candidates.json").read_text(encoding="utf-8"))
    info["length"] = _length(merged)
    return info


def _mins(sec):
    return max(1, round(sec / 60))


def fallback(info):
    """Starting point: the best-scored frame, clean style, a stock title."""
    game = info.get("game") or "Gameplay"
    length = info.get("length") or 0
    title = f"{_mins(length)} Minutes of Satisfying {game} Clips" if length >= 90 else f"Satisfying {game} Moments"
    return {"pick": info["candidates"][0]["n"], "layout": "clean", "title": title,
            "why": "", "by": "script"}



def prepare(merged, log=lambda s: None):
    """The frame candidates of a merged video (grabbed once) and a starting title."""
    p = paths(merged)
    cj = p["work"] / "candidates.json"
    if not cj.exists():
        candidates(merged, log)
    data = json.loads(cj.read_text(encoding="utf-8"))
    data["length"] = _length(merged)
    return {"candidates": data["candidates"], "default_title": fallback(data)["title"], "length": data["length"]}


def add_frame(merged, at, log=lambda s: None):
    """Add the frame at `at` seconds of the merged video to the candidates; returns that candidate."""
    p = paths(merged)
    if not (p["work"] / "candidates.json").exists():
        candidates(merged, log)
    r = subprocess.run([PYTHON, str(PIPE / "make_thumbnail.py"), "add-frame", str(merged), str(p["work"]),
                        "--at", f"{float(at):.3f}"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    log(r.stdout + r.stderr)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip().splitlines()[-1][-300:] if (r.stderr or r.stdout).strip()
                           else "couldn't grab that frame")
    return json.loads(r.stdout.strip().splitlines()[-1])


def is_vertical(merged):
    """A 9:16 video (a Short) gets a 1080x1920 thumbnail."""
    from . import library
    try:
        i = library.probe(Path(merged))
        return bool(i.get("h") and i.get("w") and i["h"] > i["w"])
    except Exception:
        return False


def preview(merged, pick, log=lambda s: None):
    """Render every style of frame `pick` into the work folder (not saved yet), in one go.
    A 9:16 video gets 1080x1920 previews (preview-v<n>-<style>.jpg)."""
    p = paths(merged)
    vert = is_vertical(merged)
    tag = f"v{int(pick)}" if vert else f"{int(pick)}"
    out = {lay: p["work"] / f"preview-{tag}-{lay}.jpg" for lay in LAYOUTS}
    if not all(f.exists() for f in out.values()):
        tmp = p["work"] / f"render-{tag}"
        tmp.mkdir(parents=True, exist_ok=True)
        r = subprocess.run([PYTHON, str(PIPE / "make_thumbnail.py"), "render-all", str(p["work"]),
                            "--pick", str(int(pick)), "--layouts", ",".join(LAYOUTS), "--out-dir", str(tmp),
                            *(["--vertical"] if vert else [])],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
        log(r.stdout + r.stderr)
        for lay in LAYOUTS:   # make_thumbnail names them preview-<n>-<style>.jpg
            f = tmp / f"preview-{int(pick)}-{lay}.jpg"
            if f.exists():
                f.replace(out[lay])
        shutil.rmtree(tmp, ignore_errors=True)
        if r.returncode or not all(f.exists() for f in out.values()):
            raise RuntimeError((r.stderr or r.stdout).strip()[-400:] or "render failed")
    return {k: str(v) for k, v in out.items()}


def save(merged, pick, layout, title):
    """Make frame `pick` in style `layout` the thumbnail (used by the YouTube upload)."""
    if layout not in LAYOUTS:
        raise ValueError("unknown style")
    p = paths(merged)
    prev = preview(merged, pick)
    shutil.copyfile(prev[layout], p["use"])
    meta = {"pick": int(pick), "layout": layout, "title": re.sub(r"[<>]", "", title or "")[:100].strip(),
            "by": "you", "vertical": is_vertical(merged)}
    p["meta"].write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    prune(merged)
    return meta


def prune(merged):
    """Drop the frames added by time (add_frame) that aren't the saved thumbnail: their entry in
    candidates.json, the grabbed frame and its style previews. The 12 kill-moment frames stay."""
    p = paths(merged)
    cj = p["work"] / "candidates.json"
    try:
        data = json.loads(cj.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    keep = None
    try:
        keep = int(json.loads(p["meta"].read_text(encoding="utf-8")).get("pick"))
    except (OSError, ValueError, TypeError):
        pass
    drop = [c for c in data["candidates"] if c.get("at") is not None and c["n"] != keep]
    if not drop:
        return 0
    for c in drop:
        for f in [Path(c["file"])] + list(p["work"].glob(f"preview-{int(c['n'])}-*.jpg")) + list(p["work"].glob(f"preview-v{int(c['n'])}-*.jpg")):
            try:
                if f.parent == p["work"]:
                    f.unlink()
            except OSError:
                pass
    data["candidates"] = [c for c in data["candidates"] if c not in drop]
    cj.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return len(drop)


def info(merged):
    p = paths(merged)
    if not p["meta"].exists() or not p["use"].exists():
        return None
    try:
        meta = json.loads(p["meta"].read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if meta.get("layout") not in LAYOUTS:
        meta["old"] = True  # made by the earlier text styles: make a new one
    meta["can_edit"] = (p["work"] / "candidates.json").exists()
    return meta
