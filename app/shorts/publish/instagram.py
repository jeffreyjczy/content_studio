"""Instagram Reels through the Instagram Graph API with Facebook Login (sign-in and helpers in meta.py).

The account must be an Instagram professional (Creator or Business) account linked to the channel's Facebook
Page; the Page's token publishes for it. Instagram's direct upload (rupload.facebook.com) refuses every file through
a Page (tested 2026-12-11: any token, length or header), so the video goes through the user's private Cloudflare R2
bucket (r2.py): upload -> presigned link -> /{ig-user-id}/media (REELS, video_url) -> wait for FINISHED ->
/{ig-user-id}/media_publish -> delete the file from R2.
The API publishes at once: Instagram has no private, unlisted or scheduled posts through it.
"""
import time
from datetime import datetime

from . import meta, r2
from .base import PublishError, Publisher


def _caption(m):
    title, desc = m.get("title", "").strip(), m.get("description", "").strip()
    return (f"{title}\n\n{desc}".strip() if desc and not desc.startswith(title) else (desc or title))[:2200]


class Instagram(Publisher):
    ID = "instagram"
    NAME = "Instagram Reels"
    READY = True
    PUBLIC_ONLY = True
    LIMITS = {"caption": 2200, "max_seconds": 900}

    def status(self, cid):
        out = super().status(cid)
        out["app"] = meta.app_ready()
        if not out["app"]:
            out["error"] = "Set up your Meta app first (Meta app button below)."
            return out
        try:
            acc = meta.check(cid)
        except PublishError as e:
            out["error"] = str(e)
            return out
        if acc and not acc.get("ig_id"):
            out["error"] = (f"No Instagram professional account is linked to the Page {acc['page_name']}. Link it "
                            "(Page settings → Linked accounts → Instagram), then connect again.")
        elif acc:
            out.update(connected=True, account={"id": acc["ig_id"], "title": "@" + (acc.get("ig_username") or acc["ig_id"])})
            out["r2"] = r2.ready()
            if not out["r2"]:
                out["error"] = "Connected, but uploads need Cloudflare R2: press Storage (R2) below."
        return out

    def connect(self, cid):
        from ..common import channel
        meta.connect(cid, channel(cid).get("name", ""))
        return self.status(cid)

    def disconnect(self, cid):
        meta.disconnect(cid)

    def upload(self, cid, path, m, progress, cancelled):
        acc = meta.account(cid)
        if not acc or not acc.get("ig_id"):
            raise PublishError("Instagram isn't connected for this channel. Connect it on the Publish page.")
        if m.get("publish_at") or m.get("privacy") != "public":
            raise PublishError("Instagram can only post publicly and right away through the API. Choose Public.")
        if not r2.ready():
            raise PublishError("Instagram needs Cloudflare R2 to pass the video along. Set it up: Publish → Instagram → Storage (R2).")
        keys, cover, note = [], None, ""
        try:
            key, link = r2.put(path, lambda f: progress(f * 0.6, f"Sending the video to Instagram, {f * 100:.0f}%"), cancelled)
            keys.append(key)
            if m.get("thumbnail"):
                jpg = meta.cover_jpeg(m["thumbnail"])
                if jpg:
                    try:
                        ckey, cover = r2.put(jpg, lambda f: None, cancelled, "image/jpeg")
                        keys.append(ckey)
                    except PublishError as e:
                        note = f"not set: {e}"
                    finally:
                        jpg.unlink(missing_ok=True)
            res = self._publish(acc, link, m, progress, cancelled, cover)
            if m.get("thumbnail"):
                res["thumbnail"] = note or ("set" if cover else "not set: no thumbnail image")
            return res
        finally:
            for k in keys:
                r2.delete(k)

    def _publish(self, acc, link, m, progress, cancelled, cover=None):
        ig, tok = acc["ig_id"], acc["page_token"]
        data = {"media_type": "REELS", "video_url": link, "caption": _caption(m), "share_to_feed": "true"}
        if cover:
            data["cover_url"] = cover
        cont = meta.call("POST", f"{ig}/media", tok, data=data)["id"]
        t0 = time.time()
        end = t0 + 900
        while True:
            if cancelled():
                raise PublishError("Cancelled")
            st = meta.call("GET", cont, tok, {"fields": "status_code,status"})
            code = st.get("status_code")
            if code == "FINISHED":
                break
            if code in ("ERROR", "EXPIRED"):
                raise PublishError(f"Instagram couldn't process the video: {st.get('status') or code}")
            if time.time() > end:
                raise PublishError("Instagram is still processing the video after 15 minutes. Try again later.")
            # Instagram's own processing (usually 1-2 min, whatever the upload route): asked about every 2 s
            el = time.time() - t0
            progress(min(0.95, 0.6 + 0.35 * el / (el + 60)), f"Instagram is processing the video ({el:.0f} s; usually 1-2 min)")
            time.sleep(2)
        mid = meta.call("POST", f"{ig}/media_publish", tok, data={"creation_id": cont})["id"]
        progress(1.0)
        try:
            url = meta.call("GET", mid, tok, {"fields": "permalink"}).get("permalink") or ""
        except PublishError:
            url = ""
        url = url or f"https://www.instagram.com/{acc.get('ig_username', '')}/reels/"
        return {"id": mid, "url": url, "manage_url": url, "privacy_requested": "public", "privacy": "public",
                "uploaded_at": datetime.now().isoformat(timespec="seconds"), "title": m.get("title", "")}

    def stats(self, cid, ids):
        acc = meta.account(cid)
        if not acc:
            return {}
        out = {}
        for mid in [i for i in ids if i]:
            try:
                r = meta.call("GET", mid, acc["page_token"], {"fields": "like_count,comments_count"})
            except PublishError:
                continue
            s = {"views": 0, "likes": int(r.get("like_count") or 0), "comments": int(r.get("comments_count") or 0)}
            try:
                ins = meta.call("GET", f"{mid}/insights", acc["page_token"], {"metric": "views"}).get("data") or []
                if ins:
                    s["views"] = int(((ins[0].get("values") or [{}])[0]).get("value") or 0)
            except PublishError:
                pass
            out[mid] = s
        return out
