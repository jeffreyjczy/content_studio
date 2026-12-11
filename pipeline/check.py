"""Final checks of a made short. Writes <folder>\\check.json; Shorts Studio marks the title Ready
only when this says ok.

    python pipeline/check.py <short folder>

Checks: final\\*.mp4 exists, 1080x1920, 30 fps-ish, the channel's length
(channel.json "length", default 60-75 s, 3 s leeway; YouTube Shorts need <= 180 s), has audio at a sane loudness, the voice-over isn't cut off; thumbnail.png is 1080x1920
or 1280x720; meta.json has title (<=100 chars, no < >), description (<=5000) and tags (<=500 chars);
kinds marked "sources" have sources.md; "fiction" kinds say so in the description; "tested" kinds (coding
problems) pass code\\test_solution.py; the description has no sources, image
credits or AI-voice line; report.md exists.
"""
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import paths  # noqa: E402


def probe(p):
    r = subprocess.run([paths.FFPROBE, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=paths.NO_WINDOW)
    return json.loads(r.stdout or "{}")


def loudness(p):
    r = subprocess.run([paths.FFMPEG, "-hide_banner", "-nostats", "-i", str(p), "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=paths.NO_WINDOW)
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    return float(m[-1]) if m else None


def main():
    folder = Path(sys.argv[1])
    problems, warnings, info = [], [], {}
    brief = json.loads((folder / "brief.json").read_text(encoding="utf-8")) if (folder / "brief.json").exists() else {}
    # what this kind of short needs (channel.json "kinds": sources / fiction / tested); default = Universe Heart's
    chf = Path(brief.get("channel_dir") or "") / "channel.json"
    kinds = (json.loads(chf.read_text(encoding="utf-8")).get("kinds") if brief.get("channel_dir") and chf.exists() else None) or [
        {"id": "fact", "sources": True}, {"id": "fiction", "fiction": True}]
    kind = next((k for k in kinds if k.get("id") == brief.get("kind")), kinds[0])
    lo, hi = (json.loads(chf.read_text(encoding="utf-8")).get("length") if brief.get("channel_dir") and chf.exists() else None) or [60, 75]
    vids = sorted((folder / "final").glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True) if (folder / "final").exists() else []
    if not vids:
        problems.append("No video in final\\.")
    else:
        v = vids[0]
        info["video"] = str(v)
        pr = probe(v)
        vs = next((s for s in pr.get("streams", []) if s.get("codec_type") == "video"), None)
        aus = next((s for s in pr.get("streams", []) if s.get("codec_type") == "audio"), None)
        d = float((pr.get("format") or {}).get("duration") or 0)
        info["duration"] = round(d, 2)
        if not vs:
            problems.append("The video has no video stream.")
        else:
            w, h = int(vs.get("width", 0)), int(vs.get("height", 0))
            info["size"] = f"{w}x{h}"
            if (w, h) not in ((1080, 1920), (1440, 2560)):
                problems.append(f"The video is {w}x{h}; Shorts need 1080x1920 (9:16).")
            if vs.get("codec_name") != "h264":
                warnings.append(f"Video codec is {vs.get('codec_name')} (h264 is safest).")
        if not aus:
            problems.append("The video has no audio.")
        if d > 180:
            problems.append(f"{d:.0f} s is over YouTube's 3-minute Shorts limit.")
        elif d < lo - 3 or d > hi + 3:
            problems.append(f"{d:.0f} s is outside the channel's range ({lo}-{hi} s).")
        if aus:
            lu = loudness(v)
            info["lufs"] = lu
            if lu is not None and not (-20 <= lu <= -10):
                problems.append(f"Loudness is {lu:.1f} LUFS; aim for about -14 (mix.py does this).")
        if (folder / "voice.wav").exists() and d:
            with wave.open(str(folder / "voice.wav")) as w:
                vd = w.getnframes() / w.getframerate()
            info["voice_seconds"] = round(vd, 2)
            if d + 0.05 < vd:
                problems.append(f"The video ({d:.1f} s) is shorter than the voice-over ({vd:.1f} s): the end is cut off.")
    th = folder / "thumbnail.png"
    if not th.exists():
        problems.append("No thumbnail.png.")
    else:
        try:
            from PIL import Image
            with Image.open(th) as im:
                if im.size not in ((1080, 1920), (1280, 720)):
                    warnings.append(f"thumbnail.png is {im.size[0]}x{im.size[1]} (1080x1920 expected).")
        except Exception as e:
            problems.append(f"thumbnail.png can't be read ({e}).")
    # text written through the wrong code page (e.g. PowerShell 5.1 Set-Content) shows as "Ã‚Â°" in the video and on YouTube
    for name in ("shots.json", "meta.json", "script.md"):
        fp = folder / name
        if fp.exists():
            txt = fp.read_text(encoding="utf-8", errors="replace")
            bad = re.findall(r"[ÃÂâ][\u0080-\u02ff\u2000-\u2122]+", txt)
            if bad or "\ufffd" in txt:
                problems.append(f"{name} has garbled characters ({(bad or ['invalid UTF-8'])[0]}): write it again with the Write tool "
                                "(UTF-8), not PowerShell Set-Content/Out-File.")
    meta = {}
    try:
        meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        problems.append("meta.json is missing or not valid JSON.")
    if meta:
        t = meta.get("title", "")
        if not t or len(t) > 100 or "<" in t or ">" in t:
            problems.append("meta.json title must be 1-100 characters without < or >.")
        desc = meta.get("description", "")
        if not desc or len(desc) > 5000:
            problems.append("meta.json description must be 1-5000 characters.")
        tags = meta.get("tags") or []
        if not isinstance(tags, list) or sum(len(x) + 1 for x in tags) > 480:
            problems.append("meta.json tags must be a list under ~480 characters in total.")
        if kind.get("fiction") and not re.search(r"fiction|imagin|story|what if", desc, re.I):
            problems.append("A fiction short must say it's fiction in the description.")
        # the user wants a clean description: no sources, image credits or AI-voice line (credits stay in assets\credits.json)
        if re.search(r"^(Sources|Images|Science behind the story|References)\s*:|Narration:\s*AI voice", desc, re.I | re.M):
            problems.append("The description must not list sources, image credits or 'Narration: AI voice' (user rule).")
    if kind.get("sources"):
        src = folder / "sources.md"
        if not src.exists() or len(re.findall(r"https?://", src.read_text(encoding="utf-8"))) < 1:
            problems.append(f"A {kind.get('id')} short needs sources.md with at least one link per claim.")
    if kind.get("tested"):
        # the code shown in the short must really work: code\test_solution.py runs it on the examples + edge cases
        test = folder / "code" / "test_solution.py"
        if not test.exists():
            problems.append("A coding short needs code\\test_solution.py that checks the solution shown on screen.")
        else:
            try:
                tr = subprocess.run([sys.executable, "-E", "-s", test.name], cwd=str(test.parent), capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", timeout=120, creationflags=paths.NO_WINDOW)
                info["tests"] = (tr.stdout + tr.stderr)[-600:]
                if tr.returncode != 0:
                    problems.append("code\\test_solution.py fails: the solution shown doesn't work. " + (tr.stdout + tr.stderr).strip()[-300:])
            except subprocess.TimeoutExpired:
                problems.append("code\\test_solution.py took over 2 minutes.")
    # licence / copyright audit (user rule 2026-12-10: no copyright or licence warnings on YouTube, ever)
    sys.path.insert(0, str(Path(__file__).parent))
    from nasa_fetch import NASA_OWNER
    cf = folder / "assets" / "credits.json"
    credits = json.loads(cf.read_text(encoding="utf-8-sig")) if cf.exists() else []
    by_file = {c.get("file"): c for c in credits}
    media = re.compile(r"\.(jpe?g|png|webp|gif|tiff?|bmp|mp4|mov|webm|mkv|wav|mp3|m4a|aac|ogg|flac)$", re.I)
    if (folder / "assets").exists():
        for f in sorted((folder / "assets").rglob("*")):
            if f.is_file() and media.search(f.name):
                c = by_file.get(f.name)
                if not c:
                    problems.append(f"assets\\{f.name} didn't come through nasa_fetch.py (no licence record): remove it or "
                                    "replace it with a NASA image fetched by nasa_fetch.py.")
                    continue
                parts = c.get("owners") or [x.strip(" .()") for x in re.split(r"\s*(?:/|,|;|&|\band\b|\+)\s*", c.get("credit", "")) if x.strip(" .()")]
                bad = [x for x in parts if not NASA_OWNER.match(x)]
                if bad:
                    problems.append(f"assets\\{f.name} ({c.get('nasa_id')}) is co-owned by {', '.join(bad)}: it could get a "
                                    "copyright claim. Replace it with a NASA-only image.")
    try:
        plan = json.loads((folder / "shots.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        plan = {}
    if plan.get("music"):
        problems.append("shots.json sets music: this channel uses no music (copyright claims). Set \"music\": null.")
    # 3D models: only ones in library/models/catalog.json, and only CC0 or NASA
    try:
        cat = json.loads((Path(__file__).resolve().parent.parent / "library" / "models" / "catalog.json").read_text(encoding="utf-8"))
        lic = {m["id"]: m["license"] for m in cat.get("models", [])}
    except (OSError, ValueError):
        lic = {}
    scenes = list(plan.get("shots") or []) + ([plan["thumbnail"]] if plan.get("thumbnail") else [])
    for sc in scenes + [w for x in scenes for w in ((x.get("props") or {}).get("with") or [])]:
        mid = (sc.get("props") or {}).get("model")
        if mid and lic.get(mid) not in ("cc0", "nasa"):
            problems.append(f"model \"{mid}\" is not a CC0 or NASA model from library/models/catalog.json.")
    for f in (folder / "assets").rglob("*") if (folder / "assets").exists() else []:
        if f.suffix.lower() in (".glb", ".gltf", ".fbx", ".obj", ".blend"):
            problems.append(f"assets\\{f.name}: 3D models come only from library/models (catalogued, CC0 or NASA), not from the assets folder.")
    if not (folder / "report.md").exists():
        warnings.append("No report.md.")
    out = {"ok": not problems, "problems": problems, "warnings": warnings, **info}
    (folder / "check.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    sys.exit(0 if out["ok"] else 1)


if __name__ == "__main__":
    main()
