"""Music library (files + music.json with credits), NCS catalogue search, link check, Downloads watcher.

Downloads from ncs.io are always made by the user in their browser: ncs.io's robots.txt
disallows /api/download/ for automated clients, so the app never requests it. The app only
reads public pages (search, track page for the credit text) and plays the preview stream."""
import html
import json
import math
import os
import re
import shutil
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime
from pathlib import Path

from . import library
from .common import DATA, downloads_dir, ledger, music_root, SETTINGS

AUDIO_EXTS = {".mp3", ".m4a", ".aac", ".wav", ".flac", ".ogg", ".opus"}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) HighlightStudio/1.0"
_lock = threading.RLock()


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


# ---------------------------------------------------------------- library
def _meta_file():
    return music_root() / "music.json"


def _load_meta():
    try:
        return json.loads(_meta_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"version": 1, "tracks": {}}


def _save_meta(meta):
    root = music_root()
    root.mkdir(parents=True, exist_ok=True)
    tmp = _meta_file().with_suffix(".tmp")
    tmp.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, _meta_file())


def _guess(stem):
    s = re.sub(r"\s*[\[(](?:NCS Release|Official.*?|Audio)[\])]\s*", "", stem, flags=re.I).strip()
    if " - " in s:
        a, t = s.split(" - ", 1)
        return t.strip(), a.strip()
    return s, ""


def credit_state(m):
    if m.get("no_credit"):
        return "none"
    return "ready" if (m.get("credit") or "").strip() else "missing"


def list_tracks():
    root = music_root()
    with _lock:
        meta = _load_meta()
        files = sorted(f for f in root.glob("*") if f.is_file() and f.suffix.lower() in AUDIO_EXTS) if root.exists() else []
        changed = False
        out = []
        for f in files:
            m = meta["tracks"].get(f.name)
            if m is None:
                title, artist = _guess(f.stem)
                m = meta["tracks"][f.name] = {"title": title, "artist": artist, "source": "Imported file",
                                              "source_url": "", "credit": "", "no_credit": False,
                                              "added": datetime.now().isoformat(timespec="minutes")}
                changed = True
            info = library.probe(f)
            try:
                mtime = f.stat().st_mtime
            except OSError:
                mtime = 0
            out.append({"id": library.file_id(f), "path": str(f), "file": f.name, "len": info["dur"],
                        "credit_state": credit_state(m), **m, "_mtime": mtime})
        if changed:
            _save_meta(meta)
    library.save_probe_cache()
    # newest download first: the time it was added to the library, then the file's own time
    out.sort(key=lambda t: (t.get("added") or "", t["_mtime"]), reverse=True)
    for t in out:
        del t["_mtime"]
    return out


def save_credit(file, title, artist, source, credit, no_credit, source_url=None):
    with _lock:
        meta = _load_meta()
        m = meta["tracks"].setdefault(file, {})
        m.update(title=title, artist=artist, source=source, credit=credit.strip(), no_credit=bool(no_credit))
        if source_url is not None:
            m["source_url"] = source_url
        _save_meta(meta)


def delete_tracks(paths):
    results = []
    with _lock:
        meta = _load_meta()
        for p in paths:
            p = Path(p)
            if p.parent.resolve() != music_root().resolve():
                results.append({"path": str(p), "ok": False, "reason": "not in the music folder"})
                continue
            ok = ledger.recycle(p) if p.exists() else False
            if ok:
                meta["tracks"].pop(p.name, None)
            results.append({"path": str(p), "ok": ok, "reason": "" if ok else "Windows did not move it"})
        _save_meta(meta)
    return results


def _free_target(name):
    root = music_root()
    root.mkdir(parents=True, exist_ok=True)
    dst, n = root / name, 2
    while dst.exists():
        dst = root / f"{Path(name).stem} ({n}){Path(name).suffix}"
        n += 1
    return dst


def import_files(paths, source="Imported file", info=None):
    """Copy (from anywhere) or move (from Downloads) audio files into the library."""
    added = []
    dl = downloads_dir().resolve()
    for p in paths:
        p = Path(p)
        if not p.is_file() or p.suffix.lower() not in AUDIO_EXTS:
            continue
        dst = _free_target(p.name)
        if p.parent.resolve() == dl:
            shutil.move(str(p), dst)
        else:
            shutil.copy2(p, dst)
        title, artist = _guess(dst.stem)
        m = {"title": title, "artist": artist, "source": source, "source_url": "", "credit": "",
             "no_credit": False, "added": datetime.now().isoformat(timespec="minutes")}
        if info:
            m.update({k: v for k, v in info.items() if v is not None})
        with _lock:
            meta = _load_meta()
            meta["tracks"][dst.name] = m
            _save_meta(meta)
        added.append({"file": dst.name, "title": m["title"], "credit_state": credit_state(m)})
    return added


# ---------------------------------------------------------------- NCS
_ncs_cache = {}


def _txt(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


_NCS_LINK = re.compile(r"^\s*(?:https?://)?(?:www\.)?ncs\.io/(?!artist/|playlist/|free-music|music-search)"
                       r"([A-Za-z0-9_\-]+)/?(?:[?#].*)?\s*$", re.I)


def ncs_slug_of(text):
    """'https://ncs.io/cc_omg' (or 'ncs.io/cc_omg') -> 'cc_omg'; anything else -> None."""
    m = _NCS_LINK.match(text or "")
    return m.group(1) if m else None


def ncs_item(slug):
    """One track as a search-result card, read from its page's schema.org data."""
    info = ncs_track(slug)
    rec = info.get("record") or {}
    artists = [a.get("name", "") for a in (rec.get("byArtist") or []) if isinstance(a, dict)]
    if not artists and " - " in info.get("page_title", ""):
        artists = [info["page_title"].split(" - ", 1)[0].strip()]
    title = rec.get("name") or ""
    if not title:
        m = re.match(r"Song:\s*.+?\s+-\s+(.+?)\s*\[", info.get("credit", ""))
        title = m.group(1) if m else slug
    kw = [k.strip() for k in (rec.get("keywords") or "").split(",") if k.strip()]
    bpm = re.search(r"(\d{2,3})\s*BPM", rec.get("description") or "")
    return {"slug": slug, "title": title, "artists": artists, "artist": ", ".join(artists),
            "genre": rec.get("genre") or "", "mood": kw[0] if kw else "", "moods": kw,
            "bpm": int(bpm.group(1)) if bpm else None, "energy": "", "len": "", "cover": rec.get("image") or ""}


def ncs_search(q=""):
    slug = ncs_slug_of(q)
    if slug:
        return [ncs_item(slug)]
    url = "https://ncs.io/music-search?" + urllib.parse.urlencode({"q": q or ""})
    page = _get(url)
    rows = re.findall(r'<div class="lrow" data-sid="[^"]+".*?(?=<div class="lrow" data-sid=|</main>|$)', page, re.S)
    out, seen = [], set()
    for r in rows:
        t = re.search(r'class="t" href="/([A-Za-z0-9_\-]+)">(.*?)</a>', r)
        if not t or t.group(1) in seen:
            continue
        seen.add(t.group(1))
        artists = [_txt(a) for a in re.findall(r'href="/artist/[^"]+">(.*?)</a>', r)]
        g = re.search(r'class="gc"[^>]*>(.*?)</span><i>(.*?)</i>', r)
        ln = re.search(r'class="lrow-len">([^<]+)', r)
        cov = re.search(r'<img src="([^"]+)"', r)
        cover = ""
        if cov:
            src = html.unescape(cov.group(1))
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(src).query)
            cover = qs.get("url", [src])[0]
            if cover.startswith("/"):
                cover = "https://ncs.io" + cover
        out.append({"slug": t.group(1), "title": _txt(t.group(2)), "artists": artists,
                    "artist": ", ".join(artists), "genre": _txt(g.group(1)) if g else "",
                    "mood": _txt(g.group(2)) if g else "", "len": _txt(ln.group(1)) if ln else "", "cover": cover})
    return out


def ncs_track(slug):
    """Credit text and preview stream for one track (from its public page)."""
    if slug in _ncs_cache:
        return _ncs_cache[slug]
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", slug):
        raise ValueError("bad track id")
    page = _get(f"https://ncs.io/{slug}")
    credit = ""
    for m in re.findall(r"<code[^>]*>(.*?)</code>", page, re.S):
        if "Music provided by" in m or "NoCopyrightSounds" in m:
            credit = _txt(re.sub(r"<br\s*/?>", "\n", m))
            break
    prev = re.search(r"https?://audio\.ncs\.io/" + re.escape(slug) + r"/[A-Za-z0-9_\-]+\.(?:mp3|m4a)", page) \
        or re.search(r"audio\.ncs\.io/" + re.escape(slug) + r"/[A-Za-z0-9_\-]+\.(?:mp3|m4a)", page)
    preview = prev.group(0) if prev else ""
    if preview and not preview.startswith("http"):
        preview = "https://" + preview
    title = re.search(r"<title>(.*?)</title>", page, re.S)
    record = {}
    for block in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        for node in (data.get("@graph") or [data]) if isinstance(data, dict) else []:
            if isinstance(node, dict) and node.get("@type") == "MusicRecording":
                record = node
                break
        if record:
            break
    if not preview:
        preview = ((record.get("audio") or {}).get("contentUrl") or "") if isinstance(record.get("audio"), dict) else ""
    res = {"slug": slug, "credit": credit, "preview": preview, "url": f"https://ncs.io/{slug}",
           "page_title": _txt(title.group(1)) if title else "", "record": record}
    _ncs_cache[slug] = res
    return res


# ---------------------------------------------------------------- like my library
# ncs.io pages carry structured track data (genre, all moods, BPM, energy, vocals), and every
# track page has NCS's own "More like this" shelf. Suggestions = those shelves for the tracks in
# your library (tracks you merged with more often count more), ranked by how close each one is
# to your library's genres, moods, BPM and energy. Only public pages are read, never downloads.
_PUSH = re.compile(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)')
PAGE_CACHE = DATA / "ncs_pages.json"
PAGE_TTL = 7 * 24 * 3600            # a track's "More like this" shelf is refreshed after a week
_page_lock = threading.Lock()


def _flight_tracks(page):
    """Track objects from a page's embedded data, as cards (deduped by slug)."""
    try:
        txt = "".join(json.loads('"' + c + '"') for c in _PUSH.findall(page))
    except ValueError:
        return []
    out, seen, dec = [], set(), json.JSONDecoder()
    for m in re.finditer(r'\{"id":', txt):
        try:
            o, _ = dec.raw_decode(txt, m.start())
        except ValueError:
            continue
        if not (isinstance(o, dict) and o.get("title") and "genre" in o and isinstance(o.get("moods"), list)):
            continue                     # repeats of a track are references ("$79"), not objects
        card = _card(o)
        if card["slug"] and card["slug"] not in seen:
            seen.add(card["slug"])
            out.append(card)
    return out


def _card(o):
    slug = (o.get("path") or o.get("slug") or "").strip("/").lower()
    artists = [a.get("name", "") for a in (o.get("artistLinks") or []) if isinstance(a, dict)] \
        or [x.strip() for x in (o.get("artist") or "").split(",") if x.strip()]
    ln = o.get("len")
    moods = [m for m in o.get("moods") or [] if isinstance(m, str)]
    return {"slug": slug, "title": o.get("title") or slug, "artists": artists, "artist": ", ".join(artists),
            "genre": o.get("genre") or "", "mood": moods[0] if moods else (o.get("mood") or ""), "moods": moods,
            "bpm": o.get("bpm"), "bpm_alt": o.get("bpmAlt"), "energy": o.get("energy") or "",
            "vocals": o.get("vocals") or "", "len": f"{ln // 60}:{ln % 60:02d}" if isinstance(ln, int) else "",
            "cover": o.get("art") or ""}


def _load_pages():
    try:
        return json.loads(PAGE_CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def ncs_page(slug, cache):
    """A track's own tags and its "More like this" shelf, from its page (cached for PAGE_TTL)."""
    hit = cache.get(slug)
    if hit and time.time() - hit.get("at", 0) < PAGE_TTL:
        return hit
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", slug):
        return None
    page = _get(f"https://ncs.io/{slug}")
    rec = {}
    for block in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        rec = next((n for n in ((data.get("@graph") or [data]) if isinstance(data, dict) else [])
                    if isinstance(n, dict) and n.get("@type") == "MusicRecording"), {})
        if rec:
            break
    bpm = re.search(r"(\d{2,3})\s*BPM", rec.get("description") or "")
    like = [c for c in _flight_tracks(page) if c["slug"] != slug.lower()]
    res = {"at": time.time(), "genre": rec.get("genre") or "",
           "moods": [k.strip() for k in (rec.get("keywords") or "").split(",") if k.strip()],
           "bpm": int(bpm.group(1)) if bpm else None, "like": like}
    cache[slug] = res
    return res


def _slug_of_track(t):
    return ncs_slug_of(t.get("source_url") or "") if (t.get("source") or "") == "NCS" else None


def _bpm_close(b, refs):
    """0..1: how close a BPM is to the nearest library BPM, counting half and double time."""
    if not b or not refs:
        return 0.5
    d = min(abs(b * f - r) for r in refs for f in (0.5, 1.0, 2.0))
    return math.exp(-(d / 10.0) ** 2)


def taste(tracks):
    """Profile of the library (weighted by use) plus suggestions. tracks = list_tracks() rows with
    a "used" count each. Returns {profile, items}."""
    from concurrent.futures import ThreadPoolExecutor
    mine = [(t, _slug_of_track(t)) for t in tracks]
    mine = [(t, s.lower()) for t, s in mine if s]
    if not mine:
        return {"profile": None, "items": []}
    with _page_lock:
        cache = _load_pages()
    fresh = {}

    def fetch(slug):
        try:
            return slug, ncs_page(slug, dict(cache))
        except Exception:  # one unreachable page only drops that track
            return slug, cache.get(slug)
    with ThreadPoolExecutor(4) as ex:
        for slug, res in ex.map(fetch, [s for _, s in mine]):
            if res:
                fresh[slug] = res
    with _page_lock:
        cache = _load_pages()
        cache.update(fresh)
        PAGE_CACHE.parent.mkdir(parents=True, exist_ok=True)
        PAGE_CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")

    genres, moods, energy, bpms, total = {}, {}, {}, [], 0.0
    votes, why = {}, {}
    have = {s for _, s in mine}
    have_titles = {re.sub(r"[^a-z0-9]", "", (t.get("title") or "").lower()) for t in tracks}
    cards = {}
    for t, slug in mine:
        pg = fresh.get(slug)
        if not pg:
            continue
        w = 1.0 + 0.5 * min(3.0, float(t.get("used") or 0))     # used tracks count more, but not overwhelmingly
        total += w
        if pg["genre"]:
            genres[pg["genre"]] = genres.get(pg["genre"], 0) + w
        for m in pg["moods"]:
            moods[m] = moods.get(m, 0) + w
        if pg["bpm"]:
            bpms.append(pg["bpm"])
        for c in pg["like"]:
            if c["slug"] in have or re.sub(r"[^a-z0-9]", "", c["title"].lower()) in have_titles:
                continue
            cards.setdefault(c["slug"], c)
            votes[c["slug"]] = votes.get(c["slug"], 0) + w
            why.setdefault(c["slug"], []).append(t.get("title") or t["file"])
            if c["energy"]:
                energy[c["energy"]] = energy.get(c["energy"], 0) + w
    if not total:
        return {"profile": None, "items": []}
    prof = {"genres": genres, "moods": moods, "energy": energy, "bpms": bpms, "total": total, "tracks": len(fresh)}
    top_v = max(votes.values()) if votes else 1.0
    items = []
    for slug, c in cards.items():
        c = dict(c, **score(c, prof))
        c["match"] = round(0.65 * c["match"] + 35 * votes[slug] / top_v)
        c["why"] = "Like " + ", ".join(why[slug][:2]) + (f" +{len(why[slug]) - 2}" if len(why[slug]) > 2 else "")
        items.append(c)
    items.sort(key=lambda c: -c["match"])
    # spread: every extra pick suggested by the same library track ranks a bit lower, so one
    # track's shelf doesn't fill the page
    picked, per = [], {}
    pool = items[:]
    while pool and len(picked) < 48:
        best = max(pool, key=lambda c: c["match"] - 6 * per.get(why[c["slug"]][0], 0))
        pool.remove(best)
        per[why[best["slug"]][0]] = per.get(why[best["slug"]][0], 0) + 1
        picked.append(best)
    return {"profile": profile_summary(prof), "items": picked, "_prof": prof}


def score(c, prof):
    """{match 0-100, reasons}: one track against the library profile."""
    g = prof["genres"]
    gs = g.get(c.get("genre"), 0) / max(g.values()) if g else 0.0
    m = prof["moods"]
    top = sorted(m.values(), reverse=True)
    cm = c.get("moods") or ([c["mood"]] if c.get("mood") else [])
    ms = (sum(m.get(x, 0) for x in cm) / max(1e-9, sum(top[:max(1, len(cm))]))) if m and cm else 0.0
    bs = _bpm_close(c.get("bpm"), prof["bpms"])
    e = prof["energy"]
    es = (e.get(c.get("energy"), 0) / max(e.values())) if e and c.get("energy") else 0.5
    match = 100 * (0.35 * gs + 0.25 * min(1.0, ms) + 0.25 * bs + 0.15 * es)
    return {"match": round(match), "match_parts": {"genre": round(gs, 2), "mood": round(min(1.0, ms), 2),
                                                   "bpm": round(bs, 2), "energy": round(es, 2)}}


def profile_summary(prof):
    top = lambda d, n: [k for k, _ in sorted(d.items(), key=lambda kv: -kv[1])[:n]]
    b = sorted(prof["bpms"])
    return {"tracks": prof["tracks"], "genres": top(prof["genres"], 3), "moods": top(prof["moods"], 3),
            "bpm": [b[0], b[-1]] if b else None}


_pl_cache = {}
PL_TTL = 6 * 3600


def _flight_text(page):
    try:
        return "".join(json.loads('"' + c + '"') for c in _PUSH.findall(page))
    except ValueError:
        return ""


def ncs_playlists():
    """NCS's playlists (ncs.io/playlists): [{slug, title, followers, cover}]."""
    hit = _pl_cache.get("__all__")
    if hit and time.time() - hit[0] < PL_TTL:
        return hit[1]
    txt = _flight_text(_get("https://ncs.io/playlists"))
    out, seen = [], set()
    for m in re.finditer(r'"href":"/playlist/([A-Za-z0-9_\-]+)"', txt):
        slug = m.group(1)
        if slug in seen:
            continue
        win = txt[m.end():m.end() + 1500]
        title = re.search(r'\["\$","b",null,\{"children":"((?:[^"\\]|\\.)*)"', win)
        if not title:
            continue                     # a plain link, not a playlist card
        seen.add(slug)
        cover = re.search(r'"src":"(https://[^"]+)"', win)
        fol = re.search(r'\["\$","i",null,\{"children":"((?:[^"\\]|\\.)*)"', win)
        out.append({"slug": slug, "title": json.loads('"' + title.group(1) + '"'),
                    "followers": json.loads('"' + fol.group(1) + '"') if fol else "",
                    "cover": cover.group(1) if cover else ""})
    _pl_cache["__all__"] = (time.time(), out)
    return out


def ncs_playlist(slug):
    """One playlist's tracks (as cards), its title and how many tracks it has in total
    (the page lists up to 200)."""
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", slug or ""):
        raise ValueError("bad playlist id")
    hit = _pl_cache.get(slug)
    if hit and time.time() - hit[0] < PL_TTL:
        return hit[1]
    page = _get(f"https://ncs.io/playlist/{slug}")
    txt = _flight_text(page)
    tot = re.search(r'"total":(\d+)', txt)
    t = re.search(r"<title>(.*?)</title>", page, re.S)
    title = _txt(t.group(1)) if t else slug
    title = re.sub(r":\s*NCS playlist.*$", "", title).strip()
    items = _flight_tracks(page)
    res = {"slug": slug, "title": title, "total": int(tot.group(1)) if tot else len(items), "items": items}
    _pl_cache[slug] = (time.time(), res)
    return res


def ncs_search_rich(q=""):
    """ncs_search with the full tags (moods, BPM, energy) from the page's embedded data, when present."""
    slug = ncs_slug_of(q)
    if slug:
        return [ncs_item(slug)]
    page = _get("https://ncs.io/music-search?" + urllib.parse.urlencode({"q": q or ""}))
    rich = _flight_tracks(page)
    return rich or ncs_search(q)


# ---------------------------------------------------------------- link check
def check_link(url):
    slug = ncs_slug_of(url)
    if slug:
        it = ncs_item(slug)
        return {"title": f"{it['artist']} - {it['title']}".strip(" -"), "channel": "NCS (ncs.io)",
                "found": {"artist": it["artist"], "track": it["title"], "label": "NCS Release"},
                "ncs_slug": slug, "ncs_url": f"https://ncs.io/{slug}", "is_ncs": True, "links": [], "excerpt": ""}
    u = urllib.parse.urlparse(url.strip())
    host = (u.netloc or "").lower()
    vid = None
    if host.endswith("youtu.be"):
        vid = u.path.strip("/").split("/")[0]
    elif "youtube.com" in host:
        vid = urllib.parse.parse_qs(u.query).get("v", [None])[0]
        if not vid and u.path.startswith(("/shorts/", "/live/")):
            vid = u.path.split("/")[2]
    if not vid or not re.fullmatch(r"[A-Za-z0-9_\-]{6,20}", vid):
        raise ValueError("Paste a YouTube video link (youtube.com/watch?v=… or youtu.be/…) or an ncs.io track link.")
    page = _get(f"https://www.youtube.com/watch?v={vid}&hl=en")

    def jstr(key):
        m = re.search(r'"' + key + r'":"((?:[^"\\]|\\.)*)"', page)
        return json.loads('"' + m.group(1) + '"') if m else ""
    title, channel, desc = jstr("title"), jstr("ownerChannelName") or jstr("author"), jstr("shortDescription")
    found = None
    for line in [title] + desc.splitlines():
        line = line.strip()
        m = re.match(r"(?:song|track|music)\s*[:\-–]\s*(.+?)\s+[-–]\s+(.+?)(?:\s*\[(.+?)\])?\s*$", line, re.I) \
            or re.match(r"(.+?)\s+[-–]\s+(.+?)\s*\[((?:NCS|Monstercat|[^\]]*) Release)\]", line, re.I)
        if m:
            found = {"artist": m.group(1).strip(), "track": m.group(2).strip(), "label": (m.group(3) or "").strip()}
            break
    slug = re.search(r"(?:https?://)?(?:www\.)?ncs\.io/(?!artist/|playlist/)([A-Za-z0-9_]+)", desc)
    links = re.findall(r"https?://[^\s)]+", desc)[:8]
    is_ncs = bool(slug) or bool(found and "ncs" in found["label"].lower()) or "NoCopyrightSounds" in desc
    return {"title": title, "channel": channel, "found": found, "ncs_slug": slug.group(1) if slug else None,
            "is_ncs": is_ncs, "links": links, "excerpt": desc[:700]}


# ---------------------------------------------------------------- Downloads watcher
class Watcher:
    """Moves music that arrives in Downloads into the library, but only after the user chose
    'Get track' (NCS) or 'Open Audio Library', so unrelated downloads are left alone."""

    def __init__(self, on_added):
        self.on_added = on_added
        self.pending = []          # [{slug, title, artist, credit, url, since}]
        self.ytal_until = 0.0
        self.seen = {}
        self._snap()
        threading.Thread(target=self._loop, daemon=True).start()

    def _snap(self):
        d = downloads_dir()
        self.seen = {f.name: f.stat().st_size for f in d.glob("*") if f.is_file()} if d.exists() else {}

    def expect_ncs(self, track):
        if not self.active():
            self._snap()
        self.pending.append({**track, "since": time.time()})

    def expect_ytal(self, minutes=30):
        if not self.active():
            self._snap()
        self.ytal_until = time.time() + minutes * 60

    def cancel(self, slug):
        self.pending = [p for p in self.pending if p["slug"] != slug]

    def active(self):
        now = time.time()
        self.pending = [p for p in self.pending if now - p["since"] < 10 * 60]  # give up after 10 min
        return bool(self.pending) or now < self.ytal_until

    def status(self):
        return {"waiting": [p["slug"] for p in self.pending], "ytal": time.time() < self.ytal_until}

    def _loop(self):
        sizes = {}
        while True:
            time.sleep(2)
            if not SETTINGS.get("watch_downloads", True) or not self.active():
                sizes.clear()
                continue
            d = downloads_dir()
            try:
                files = [f for f in d.glob("*") if f.is_file() and f.suffix.lower() in AUDIO_EXTS]
            except OSError:
                continue
            for f in files:
                try:
                    sz = f.stat().st_size
                except OSError:
                    continue
                if self.seen.get(f.name) == sz:
                    continue
                if sizes.get(f.name) != sz:  # still growing: check again next round
                    sizes[f.name] = sz
                    continue
                self.seen[f.name] = sz
                sizes.pop(f.name, None)
                self._take(f)

    def _take(self, f):
        norm = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())
        match = next((p for p in self.pending if norm(p["title"]) and norm(p["title"]) in norm(f.stem)), None)
        if not match and len(self.pending) == 1 and time.time() >= self.ytal_until:
            match = self.pending[0]
        try:
            if match:
                self.pending.remove(match)
                info = {"title": match["title"], "artist": match["artist"], "source": "NCS",
                        "source_url": match.get("url", ""), "credit": match.get("credit", "")}
                added = import_files([f], "NCS", info)
            elif time.time() < self.ytal_until:
                added = import_files([f], "YouTube Audio Library")
            else:
                return
        except OSError:
            return
        for a in added:
            self.on_added(a)


def open_url(url):
    webbrowser.open(url)
