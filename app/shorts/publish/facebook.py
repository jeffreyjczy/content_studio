"""Facebook Page videos through the Graph API (sign-in and the shared helpers are in meta.py).

- 90 s or shorter: a Reel (/{page-id}/video_reels: start, upload to rupload.facebook.com, finish).
- Longer: a normal Page video (multipart upload to graph-video.facebook.com/{page-id}/videos). The Reels API
  only takes 3-90 s; Facebook still shows vertical Page videos in the Reels feed.
- Visibility: Public = published now. Private/Unlisted = a draft (Reel) or unpublished video, to publish
  later in Meta Business Suite. Scheduled = published by Facebook at that time.
"""
import time
import uuid
from datetime import datetime

from . import meta
from .base import PublishError, Publisher

REEL_MAX_S = 90


def _caption(m):
    title, desc = m.get("title", "").strip(), m.get("description", "").strip()
    return f"{title}\n\n{desc}".strip() if desc and not desc.startswith(title) else (desc or title)


def _unix(iso):
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp())


class Facebook(Publisher):
    ID = "facebook"
    NAME = "Facebook Page"
    READY = True
    LIMITS = {"description": 5000, "max_seconds": 1200, "reel_seconds": REEL_MAX_S}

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
        if acc:
            out.update(connected=True, account={"id": acc["page_id"], "title": acc["page_name"]})
        return out

    def connect(self, cid):
        from ..common import channel
        meta.connect(cid, channel(cid).get("name", ""))
        return self.status(cid)

    def disconnect(self, cid):
        meta.disconnect(cid)

    # ------------------------------------------------------------ upload
    def upload(self, cid, path, m, progress, cancelled):
        acc = meta.account(cid)
        if not acc:
            raise PublishError("Facebook isn't connected for this channel. Connect it on the Publish page.")
        dur = float(m.get("duration") or 0)
        reel = 3 <= dur <= REEL_MAX_S
        res = self._reel(acc, path, m, progress, cancelled) if reel else self._video(acc, path, m, progress, cancelled)
        if m.get("thumbnail"):
            res["thumbnail"] = self.set_thumbnail(acc, res["id"], m["thumbnail"])
        try:  # Facebook's own link (often /reel/<id>/, also for Page videos) beats the one we build
            link = meta.call("GET", res["id"], acc["page_token"], {"fields": "permalink_url"}).get("permalink_url") or ""
            if link:
                res["url"] = link if link.startswith("http") else "https://www.facebook.com" + link
        except PublishError:
            pass
        progress(1.0)
        privacy = m.get("privacy", "private")
        res.update(privacy_requested="scheduled" if m.get("publish_at") else privacy,
                   privacy="scheduled" if m.get("publish_at") else ("public" if privacy == "public" else "draft"),
                   publish_at=m.get("publish_at") or None, uploaded_at=datetime.now().isoformat(timespec="seconds"),
                   title=m.get("title", ""), format="reel" if reel else "video", manage_url=res["url"])
        return res

    def set_thumbnail(self, acc, vid, image):
        """POST /{video-id}/thumbnails with the cover as the preferred one. Never fails the upload."""
        import requests
        jpg = meta.cover_jpeg(image)
        if not jpg:
            return "not set: no thumbnail image"
        try:
            with open(jpg, "rb") as f:
                r = requests.post(f"{meta.GRAPH}/{vid}/thumbnails", timeout=120,
                                  data={"access_token": acc["page_token"], "is_preferred": "true"},
                                  files={"source": ("cover.jpg", f, "image/jpeg")})
            body = r.json() if r.content else {}
            if r.status_code >= 400 or "error" in body:
                return f"not set: {meta._friendly(body, r.status_code)}"
            return "set"
        except Exception as e:
            return f"not set: {type(e).__name__}"
        finally:
            jpg.unlink(missing_ok=True)

    def _reel(self, acc, path, m, progress, cancelled):
        pid, tok = acc["page_id"], acc["page_token"]
        start = meta.call("POST", f"{pid}/video_reels", tok, data={"upload_phase": "start"})
        vid = start["video_id"]
        meta.rupload(start.get("upload_url") or f"https://rupload.facebook.com/video-upload/{meta.GRAPH_VERSION}/{vid}",
                     tok, path, lambda f: progress(f * 0.9), cancelled)
        data = {"upload_phase": "finish", "video_id": vid, "description": _caption(m)[:5000]}
        if m.get("publish_at"):
            data.update(video_state="SCHEDULED", scheduled_publish_time=_unix(m["publish_at"]))
        else:
            data["video_state"] = "PUBLISHED" if m.get("privacy") == "public" else "DRAFT"
        meta.call("POST", f"{pid}/video_reels", tok, data=data)
        self._wait(vid, tok, cancelled)
        return {"id": vid, "url": f"https://www.facebook.com/reel/{vid}"}

    def _wait(self, vid, tok, cancelled):
        """Facebook processes the Reel after 'finish'. Wait up to 5 minutes to report errors (not to block on success)."""
        end = time.time() + 300
        while time.time() < end and not cancelled():
            st = (meta.call("GET", vid, tok, {"fields": "status"}).get("status") or {})
            if st.get("video_status") == "error":
                for phase in ("uploading_phase", "processing_phase", "publishing_phase"):
                    err = (st.get(phase) or {}).get("errors") or (st.get(phase) or {}).get("error")
                    if err:
                        raise PublishError(f"Facebook couldn't process the video: {err}")
                raise PublishError("Facebook couldn't process the video.")
            pub = (st.get("publishing_phase") or {}).get("status")
            if st.get("video_status") in ("ready", "upload_complete") or pub == "complete":
                return
            time.sleep(5)

    def _video(self, acc, path, m, progress, cancelled):
        import requests
        pid, tok = acc["page_id"], acc["page_token"]
        fields = {"access_token": tok, "title": m.get("title", "")[:255], "description": _caption(m)[:5000]}
        if m.get("publish_at"):
            fields.update(published="false", scheduled_publish_time=str(_unix(m["publish_at"])))
        elif m.get("privacy") != "public":
            fields["published"] = "false"
        b = uuid.uuid4().hex
        pre = "".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k, v in fields.items())
        pre += f'--{b}\r\nContent-Disposition: form-data; name="source"; filename="{path.name}"\r\nContent-Type: video/mp4\r\n\r\n'
        reader = meta.FileReader(path, progress, cancelled, pre.encode("utf-8"), f"\r\n--{b}--\r\n".encode())
        try:
            r = requests.post(f"https://graph-video.facebook.com/{meta.GRAPH_VERSION}/{pid}/videos", data=reader,
                              headers={"Content-Type": f"multipart/form-data; boundary={b}"}, timeout=(30, 1200))
        except requests.RequestException as e:
            raise PublishError(f"The connection dropped during the upload ({type(e).__name__}).")
        finally:
            reader.close()
        try:
            body = r.json()
        except ValueError:
            body = {}
        if r.status_code >= 400 or "error" in body:
            raise PublishError(meta._friendly(body, r.status_code))
        vid = body["id"]
        return {"id": vid, "url": f"https://www.facebook.com/{pid}/videos/{vid}"}

    # ------------------------------------------------------------ stats
    def stats(self, cid, ids):
        acc = meta.account(cid)
        if not acc:
            return {}
        out = {}
        for vid in [i for i in ids if i]:
            s = {"views": 0, "likes": 0, "comments": 0}
            try:
                r = meta.call("GET", vid, acc["page_token"], {
                    "fields": "likes.summary(true).limit(0),comments.summary(true).limit(0)"})
                s["likes"] = int(((r.get("likes") or {}).get("summary") or {}).get("total_count", 0))
                s["comments"] = int(((r.get("comments") or {}).get("summary") or {}).get("total_count", 0))
            except PublishError:
                continue
            for metric in ("fb_reels_total_plays", "total_video_views"):
                try:
                    ins = meta.call("GET", f"{vid}/video_insights", acc["page_token"], {"metric": metric}).get("data") or []
                    vals = (ins[0].get("values") or [{}]) if ins else [{}]
                    if ins:
                        s["views"] = int(vals[0].get("value") or 0)
                        break
                except PublishError:
                    pass
            out[vid] = s
        return out
