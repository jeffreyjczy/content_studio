"""YouTube through the official YouTube Data API v3 (adapted from Content Studio's youtube.py).

- OAuth client ("Desktop app"): studio\\youtube_client.json (kept out of git), or a client file the
  user picks in Settings (copied to %LOCALAPPDATA%\\ContentStudio\\shorts\\publish\\youtube\\client_secret.json).
- One sign-in per channel: publish\\youtube\\<channel id>\\token.json. At Google's consent screen the
  user picks the brand account of that channel (e.g. Universe Heart).
- Uploads are Science & Technology by default, declare altered/synthetic content only when the user ticks it,
  and start Private unless the user picks otherwise. Vertical and <= 3 min = shown as a Short.
"""
import json
import shutil
import threading
from datetime import datetime
from pathlib import Path

from ..common import DATA, STUDIO

from .base import PublishError, Publisher

YT_DIR = DATA / "publish" / "youtube"
YT_DIR.mkdir(parents=True, exist_ok=True)
CLIENT = YT_DIR / "client_secret.json"
APP_CLIENT = STUDIO / "youtube_client.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]
SCIENCE_TECH = "28"
_lock = threading.Lock()
_channels = {}   # channel id -> {"id", "title"} (cached)


def _token(cid):
    d = YT_DIR / cid
    d.mkdir(parents=True, exist_ok=True)
    return d / "token.json"


def _friendly(e):
    text = str(e)
    try:
        from googleapiclient.errors import HttpError
        if isinstance(e, HttpError):
            data = json.loads(e.content.decode("utf-8", "replace"))
            err = data.get("error", {})
            reasons = {x.get("reason") for x in err.get("errors", [])}
            if reasons & {"quotaExceeded", "rateLimitExceeded", "uploadLimitExceeded"}:
                return "YouTube's daily upload limit for this app is reached. Try again tomorrow."
            if "youtubeSignupRequired" in reasons:
                return "This Google account doesn't have a YouTube channel yet. Create one on youtube.com first."
            if e.resp.status in (401, 403) and ("insufficient" in text.lower() or "authError" in reasons):
                return "YouTube refused the sign-in. Connect YouTube again on the Publish page."
            if "accessNotConfigured" in reasons or "SERVICE_DISABLED" in text:
                return "The YouTube Data API isn't enabled in the Google Cloud project of the OAuth client."
            return err.get("message") or text
    except Exception:
        pass
    if "invalid_grant" in text or "Token has been expired or revoked" in text:
        return "The YouTube sign-in expired or was revoked. Connect YouTube again on the Publish page."
    return text


def client_file():
    if CLIENT.exists():
        return CLIENT
    return APP_CLIENT if APP_CLIENT.exists() and APP_CLIENT.stat().st_size > 50 else None


def set_client(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise PublishError("That file isn't a Google OAuth client file (JSON).")
    if "installed" not in data:
        raise PublishError("Use an OAuth client ID of type 'Desktop app' (Google Cloud → APIs & Services → Credentials).")
    shutil.copyfile(path, CLIENT)


def _creds(cid):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    tok = _token(cid)
    if not tok.exists():
        return None
    creds = Credentials.from_authorized_user_file(str(tok), SCOPES)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception as e:
                if "invalid_grant" in str(e):
                    tok.unlink(missing_ok=True)
                    _channels.pop(cid, None)
                    raise PublishError("The YouTube sign-in expired (Google does this weekly for apps in Testing). Connect again.")
                raise PublishError(_friendly(e))
            tok.write_text(creds.to_json(), encoding="utf-8")
        else:
            return None
    return creds


def _service(cid):
    from googleapiclient.discovery import build
    c = _creds(cid)
    if not c:
        raise PublishError("YouTube isn't connected for this channel. Connect it on the Publish page.")
    return build("youtube", "v3", credentials=c, cache_discovery=False)


class YouTube(Publisher):
    ID = "youtube"
    NAME = "YouTube Shorts"
    READY = True
    LIMITS = {"title": 100, "description": 5000, "tags_chars": 500, "max_seconds": 180}

    def status(self, cid):
        out = super().status(cid)
        out["client"] = bool(client_file())
        out["own_client"] = CLIENT.exists()
        if not out["client"]:
            out["error"] = "No Google OAuth client yet. Choose a client file (see docs\\SETUP.md, YouTube)."
            return out
        if not _token(cid).exists():
            return out
        try:
            if cid not in _channels:
                r = _service(cid).channels().list(part="snippet", mine=True).execute()
                items = r.get("items") or []
                if not items:
                    out["error"] = "This Google account doesn't have a YouTube channel yet."
                    return out
                _channels[cid] = {"id": items[0]["id"], "title": items[0]["snippet"]["title"]}
            out.update(connected=True, account=_channels[cid])
        except PublishError as e:
            out["error"] = str(e)
        except Exception as e:
            out["error"] = _friendly(e)
        return out

    def connect(self, cid):
        from google_auth_oauthlib.flow import InstalledAppFlow
        cf = client_file()
        if not cf:
            raise PublishError("No Google OAuth client yet. Choose a client file first.")
        with _lock:
            flow = InstalledAppFlow.from_client_secrets_file(str(cf), SCOPES)
            creds = flow.run_local_server(port=0, open_browser=True, timeout_seconds=300,
                                          authorization_prompt_message="",
                                          success_message="Connected. You can close this tab and go back to Content Studio.")
            _token(cid).write_text(creds.to_json(), encoding="utf-8")
            _channels.pop(cid, None)
        return self.status(cid)

    def disconnect(self, cid):
        _token(cid).unlink(missing_ok=True)
        _channels.pop(cid, None)

    def set_thumbnail(self, cid, video_id, image):
        from googleapiclient.errors import HttpError
        from googleapiclient.http import MediaFileUpload
        mime = "image/png" if str(image).lower().endswith(".png") else "image/jpeg"
        try:
            _service(cid).thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(image), mimetype=mime)).execute()
            return "set"
        except HttpError as e:
            if e.resp.status == 403:
                return "not set: the channel can't use custom thumbnails yet (verify it at youtube.com/verify)"
            return f"not set: {_friendly(e)}"
        except Exception as e:
            return f"not set: {type(e).__name__}"

    def upload(self, cid, path, meta, progress, cancelled):
        from googleapiclient.errors import HttpError
        from googleapiclient.http import MediaFileUpload
        yt = _service(cid)
        privacy = meta.get("privacy", "private")
        status_ = {"privacyStatus": "private" if meta.get("publish_at") else privacy,
                   "selfDeclaredMadeForKids": bool(meta.get("made_for_kids")),
                   # the voice is AI-generated and fiction shorts are invented: declare it
                   "containsSyntheticMedia": bool(meta.get("synthetic", False))}
        if meta.get("publish_at"):
            status_["publishAt"] = meta["publish_at"]
        body = {"snippet": {"title": meta["title"][:100], "description": meta.get("description", "")[:5000],
                            "tags": meta.get("tags") or [], "categoryId": meta.get("category") or SCIENCE_TECH,
                            "defaultLanguage": "en", "defaultAudioLanguage": "en"},
                "status": status_}
        media = MediaFileUpload(str(path), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
        req = yt.videos().insert(part="snippet,status", body=body, media_body=media,
                                 notifySubscribers=bool(meta.get("notify", True)))
        resp, retries = None, 0
        while resp is None:
            if cancelled():
                raise PublishError("Cancelled")
            try:
                st, resp = req.next_chunk()
                retries = 0
                if st:
                    progress(st.progress())
            except HttpError as e:
                if e.resp.status in (500, 502, 503, 504) and retries < 5:
                    retries += 1
                    continue
                raise PublishError(_friendly(e))
            except (ConnectionError, TimeoutError, OSError) as e:
                if retries < 5:
                    retries += 1
                    continue
                raise PublishError(f"The connection dropped during the upload ({type(e).__name__}).")
        progress(1.0)
        vid = resp["id"]
        applied = (resp.get("status") or {}).get("privacyStatus", status_["privacyStatus"])
        out = {"id": vid, "url": f"https://youtube.com/shorts/{vid}", "manage_url": f"https://studio.youtube.com/video/{vid}/edit",
               "privacy_requested": "scheduled" if meta.get("publish_at") else privacy, "privacy": applied,
               "publish_at": meta.get("publish_at") or None, "uploaded_at": datetime.now().isoformat(timespec="seconds"),
               "title": body["snippet"]["title"]}
        thumb = meta.get("thumbnail")
        if thumb and Path(thumb).exists():
            out["thumbnail"] = self.set_thumbnail(cid, vid, thumb)
        return out

    def stats(self, cid, ids):
        out = {}
        ids = [i for i in ids if i]
        yt = _service(cid)
        for n in range(0, len(ids), 50):
            r = yt.videos().list(part="statistics", id=",".join(ids[n:n + 50])).execute()
            for it in r.get("items") or []:
                s = it.get("statistics") or {}
                out[it["id"]] = {"views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)),
                                 "comments": int(s.get("commentCount", 0))}
        return out
