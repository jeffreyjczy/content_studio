"""NASA Image and Video Library (images.nasa.gov, no key needed): find and download space images.

    python pipeline/nasa_fetch.py search "<query>" [--n 12]         list candidates (pick by nasa_id)
    python pipeline/nasa_fetch.py get <nasa_id> <assets dir> [--name crab]   download one, record its credit

NASA's own images are generally not copyrighted, but the library also holds images by others
(ESA, observatories, press agencies). `get` refuses anything whose metadata mentions a copyright
or a non-NASA owner, and writes the credit line to <assets>\\credits.json for the description.
After downloading, LOOK at the image before using it (Read the file).
"""
import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://images-api.nasa.gov"
UA = {"User-Agent": "ShortsStudio/1.0 (image fetch)"}
NOT_PD = re.compile(r"©|\(c\)|copyright|all rights reserved|getty|ap photo|reuters|afp|shutterstock|"
                    r"used with permission|courtesy of (?!nasa)", re.I)


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def meta_of(item):
    d = (item.get("data") or [{}])[0]
    return {"nasa_id": d.get("nasa_id"), "title": d.get("title", ""), "center": d.get("center", ""),
            "date": (d.get("date_created") or "")[:10], "photographer": d.get("photographer") or "",
            "secondary": d.get("secondary_creator") or "",
            "description": re.sub(r"<[^>]+>", " ", d.get("description") or "")[:600], "keywords": d.get("keywords") or []}


# Owners whose work is US-government (public domain) or covered by NASA/JPL's public image-use policy.
# Every owner an image names must be one of these; anything else (ESA, universities, observatories, named people,
# agencies, press) means someone else holds rights, so the image is refused. Strict on purpose: a shared image
# without its credit is exactly what gets a copyright claim on YouTube.
NASA_OWNER = re.compile(r"^(nasa|national aeronautics and space administration|jpl|jpl-caltech|caltech|"
                        r"jsc|gsfc|ksc|msfc|arc|lrc|grc|afrc|ssc|hq|goddard|johnson|kennedy|marshall|ames|langley|glenn|"
                        r"armstrong|stennis|nasa's [a-z ]+|(nasa )?(goddard|johnson|kennedy|marshall|ames|langley|glenn) "
                        r"(space flight|space|research)? ?center|space science institute|ssi|jhuapl|"
                        r"johns hopkins (university )?applied physics laboratory|swri|southwest research institute|"
                        r"msss|malin space science systems|usgs|noaa|stsci|space telescope science institute|"
                        r"lpi|lunar and planetary institute|nasa image|nasa photo|image|photo|credit|credits)$", re.I)


def owners(m):
    """Every owner an image names: its creator fields plus the 'Credit:' line in its description."""
    text = " / ".join(x for x in [m.get("photographer", ""), m.get("secondary", "")] if x)
    c = re.search(r"(?:Image |Photo )?Credits?:\s*([^\n]{3,200}?)(?:\s{2,}|$|\.\s)", m.get("description", ""))
    if c:
        text += " / " + c.group(1)
    parts = re.split(r"\s*(?:/|,|;|&|\band\b|\+)\s*", text)
    return [x.strip(" .()") for x in parts if x.strip(" .()")]


def public_domain(m):
    blob = " ".join([m["title"], m["description"], m["photographer"], m.get("secondary", "")])
    if NOT_PD.search(blob):
        return False
    return all(NASA_OWNER.match(o) for o in owners(m))


def search(q, n):
    url = f"{API}/search?" + urllib.parse.urlencode({"q": q, "media_type": "image", "page_size": max(n * 2, 20)})
    items = get_json(url).get("collection", {}).get("items", [])
    out = []
    for it in items:
        m = meta_of(it)
        m["public_domain"] = public_domain(m)
        m["preview"] = next((l["href"] for l in it.get("links") or [] if l.get("rel") == "preview"), "")
        out.append(m)
        if len(out) >= n:
            break
    return out


def credit_line(m):
    c = re.search(r"(?:Image )?Credits?:\s*([^\n]{3,160}?)(?:\s{2,}|$|\.\s)", m["description"])
    if c:   # the image's own credit line (e.g. "NASA, ESA, J. Hester and A. Loll"); keep it as written
        return c.group(1).strip().rstrip(".")
    if m.get("secondary"):
        return m["secondary"]
    who = "NASA" + (f"/{m['center']}" if m["center"] and m["center"] != "HQ" else "")
    if m["photographer"] and "nasa" not in m["photographer"].lower():
        who += f"/{m['photographer']}"
    return who


def get(nasa_id, assets, name=None):
    items = get_json(f"{API}/search?" + urllib.parse.urlencode({"nasa_id": nasa_id})).get("collection", {}).get("items", [])
    if not items:
        sys.exit(f"No image with nasa_id {nasa_id}.")
    m = meta_of(items[0])
    if not public_domain(m):
        sys.exit(f"Skipped {nasa_id}: not NASA's alone (owners: {', '.join(owners(m)) or 'see description'}); "
                 "it could get a copyright claim. Pick another image.")
    hrefs = [h["href"] for h in get_json(f"{API}/asset/{urllib.parse.quote(nasa_id)}").get("collection", {}).get("items", [])]
    pick = next((h for h in hrefs if "~large." in h), None) or next((h for h in hrefs if "~orig." in h and re.search(r"\.(jpe?g|png)$", h, re.I)), None) \
        or next((h for h in hrefs if re.search(r"\.(jpe?g|png)$", h, re.I)), None)
    if not pick:
        sys.exit(f"{nasa_id} has no JPG/PNG file.")
    pick = pick.replace("http://", "https://")
    assets = Path(assets)
    assets.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^\w-]+", "-", name or nasa_id).strip("-")[:50]
    dest = assets / f"{stem}{Path(urllib.parse.urlparse(pick).path).suffix.lower() or '.jpg'}"
    with urllib.request.urlopen(urllib.request.Request(pick, headers=UA), timeout=120) as r:
        dest.write_bytes(r.read())
    cf = assets / "credits.json"
    credits = json.loads(cf.read_text(encoding="utf-8-sig")) if cf.exists() else []
    credits = [c for c in credits if c.get("nasa_id") != nasa_id]
    credits.append({"file": dest.name, "nasa_id": nasa_id, "title": m["title"], "credit": credit_line(m), "date": m["date"],
                    "url": f"https://images.nasa.gov/details/{urllib.parse.quote(nasa_id)}",
                    "owners": owners(m), "license": "nasa-only"})
    cf.write_text(json.dumps(credits, indent=1, ensure_ascii=False), encoding="utf-8")
    try:
        from PIL import Image
        with Image.open(dest) as im:
            size = im.size
    except Exception:
        size = None
    print(json.dumps({"file": str(dest), "size": size, "credit": credit_line(m), "title": m["title"]}))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--n", type=int, default=12)
    g = sub.add_parser("get")
    g.add_argument("nasa_id")
    g.add_argument("assets")
    g.add_argument("--name")
    a = ap.parse_args()
    if a.cmd == "search":
        for m in search(a.query, a.n):
            flag = "" if m["public_domain"] else "  [NOT PUBLIC DOMAIN - skip]"
            print(f"{m['nasa_id']}  {m['date']}  {m['title'][:80]}{flag}\n    {m['description'][:220]}")
    else:
        get(a.nasa_id, a.assets, a.name)


if __name__ == "__main__":
    main()
