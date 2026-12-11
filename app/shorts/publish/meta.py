"""Meta (Facebook Page + linked Instagram account) through the Graph API, shared by facebook.py and instagram.py.

- The user's own Meta app: App ID in publish\\meta\\app.json, App Secret in Windows Credential Manager
  (keyring "ShortsStudio" / "meta_app_secret"), never in a file or a log.
- One sign-in per channel connects both platforms: Facebook Login in the browser (redirect to
  http://localhost:8723/meta/callback), code -> user token -> long-lived user token -> the Page's token,
  which doesn't expire. Stored in publish\\meta\\<channel id>\\token.json with the Page and the Instagram
  professional account linked to it.
- Fallback when the browser sign-in can't be used: paste a user token from Graph API Explorer.
"""
import json
import secrets
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlparse

from ..common import DATA, read_json, write_json

from .base import PublishError

GRAPH_VERSION = "v24.0"
GRAPH = f"https://graph.facebook.com/{GRAPH_VERSION}"
PORT = 8723
REDIRECT = f"http://localhost:{PORT}/meta/callback"
SCOPES = ["pages_show_list", "pages_read_engagement", "pages_manage_posts", "read_insights",
          "business_management", "instagram_basic", "instagram_content_publish", "instagram_manage_insights"]
KEYRING_SERVICE = "ShortsStudio"
SECRET_USER = "meta_app_secret"

META_DIR = DATA / "publish" / "meta"
META_DIR.mkdir(parents=True, exist_ok=True)
APP_FILE = META_DIR / "app.json"
_lock = threading.Lock()


# ---------------------------------------------------------------- the user's Meta app

def _keyring():
    import keyring
    return keyring


def app_secret():
    try:
        return _keyring().get_password(KEYRING_SERVICE, SECRET_USER) or ""
    except Exception:
        return ""


def app_info():
    a = read_json(APP_FILE, {}) or {}
    return {"app_id": a.get("app_id", ""), "config_id": a.get("config_id", ""), "secret_set": bool(app_secret()),
            "redirect": REDIRECT}


def app_ready():
    a = app_info()
    return bool(a["app_id"] and a["secret_set"])


def set_app(app_id, secret=None, config_id=""):
    app_id = "".join(str(app_id or "").split())
    if app_id and not app_id.isdigit():
        raise PublishError("The App ID is a number (Meta for Developers → your app → App settings → Basic).")
    config_id = "".join(str(config_id or "").split())
    if config_id and not config_id.isdigit():
        raise PublishError("The configuration ID is a number (Facebook Login for Business → Configurations).")
    write_json(APP_FILE, {"app_id": app_id, "config_id": config_id})
    if secret is not None:
        secret = "".join(str(secret).split())
        if secret and not all(c in "0123456789abcdef" for c in secret.lower()):
            raise PublishError("That doesn't look like an App Secret (32 letters and numbers, from App settings → Basic → Show).")
        kr = _keyring()
        if secret:
            kr.set_password(KEYRING_SERVICE, SECRET_USER, secret)
        else:
            try:
                kr.delete_password(KEYRING_SERVICE, SECRET_USER)
            except Exception:
                pass
    return app_info()


# ---------------------------------------------------------------- Graph API calls

def _friendly(data, status=0):
    err = (data or {}).get("error") or {}
    code, sub = err.get("code"), err.get("error_subcode")
    msg = err.get("error_user_msg") or err.get("message") or f"HTTP {status}"
    if code == 190:
        return "The Meta sign-in expired or was revoked. Connect Facebook / Instagram again on the Publish page."
    if code in (10, 200) or (code == 100 and "permission" in msg.lower()):
        return f"Meta refused a permission: {msg} Check the app's use cases and permissions, then connect again."
    if code in (4, 17, 32, 613):
        return "Meta's rate limit for this app is reached. Try again in an hour."
    if code == 9 and sub == 2207042:
        return "Instagram's limit of posts per day through the API is reached. Try again tomorrow."
    return msg


def call(method, path, token=None, params=None, data=None, timeout=60):
    import requests
    url = path if path.startswith("http") else f"{GRAPH}/{path.lstrip('/')}"
    params = dict(params or {})
    if token:
        params["access_token"] = token
    try:
        r = requests.request(method, url, params=params, data=data, timeout=timeout)
    except requests.RequestException as e:
        raise PublishError(f"Couldn't reach Meta ({type(e).__name__}). Check the internet connection.")
    try:
        body = r.json()
    except ValueError:
        body = {}
    if r.status_code >= 400 or (isinstance(body, dict) and "error" in body):
        raise PublishError(_friendly(body, r.status_code))
    return body


class FileReader:
    """A file object for requests that reports progress and stops on cancel. With __len__, requests sends a
    Content-Length and streams the file instead of reading it into memory."""

    def __init__(self, path, progress, cancelled, prefix=b"", suffix=b""):
        import io
        self.f = open(path, "rb")
        self.size = path.stat().st_size
        self.parts = [io.BytesIO(prefix), self.f, io.BytesIO(suffix)]
        self.total = len(prefix) + self.size + len(suffix)
        self.sent = 0
        self.progress, self.cancelled = progress, cancelled

    def __len__(self):
        return self.total

    def read(self, n=-1):
        if self.cancelled():
            raise PublishError("Cancelled")
        n = 1024 * 1024 if n is None or n < 0 else n
        out = b""
        while len(out) < n and self.parts:
            chunk = self.parts[0].read(n - len(out))
            if chunk:
                out += chunk
            else:
                self.parts.pop(0)
        self.sent += len(out)
        self.progress(min(self.sent / max(self.total, 1), 0.99))
        return out

    def close(self):
        self.f.close()


def cover_jpeg(image):
    """The short's thumbnail as a JPEG under 8 MB (Instagram covers must be JPEG), or None."""
    from pathlib import Path
    if not image or not Path(image).exists():
        return None
    from PIL import Image
    out = DATA / "tmp" / f"cover-{secrets.token_hex(6)}.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(image).convert("RGB")
    if im.width > 1080:
        im = im.resize((1080, round(im.height * 1080 / im.width)), Image.LANCZOS)
    im.save(out, "JPEG", quality=90, optimize=True)
    return out


def rupload(url, token, path, progress, cancelled, extra_headers=None):
    """Meta's resumable upload host (rupload.facebook.com): the whole file in one streamed request from offset 0."""
    import requests
    reader = FileReader(path, progress, cancelled)
    headers = {"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(reader.size),
               "Content-Type": "application/octet-stream", **(extra_headers or {})}
    try:
        for attempt in range(3):
            try:
                r = requests.post(url, headers=headers, data=reader, timeout=(30, 600))
                break
            except (requests.ConnectionError, requests.Timeout) as e:
                if attempt == 2:
                    raise PublishError(f"The connection dropped during the upload ({type(e).__name__}).")
                reader.close()
                reader = FileReader(path, progress, cancelled)
    finally:
        reader.close()
    try:
        body = r.json()
    except ValueError:
        body = {}
    if r.status_code >= 400 or (isinstance(body, dict) and ("error" in body or body.get("success") is False)):
        raise PublishError(_friendly(body, r.status_code) if "error" in body else (body.get("debug_info") or {}).get("message") or f"Upload refused (HTTP {r.status_code}).")
    return body


# ---------------------------------------------------------------- per-channel sign-in

def _token_file(cid):
    d = META_DIR / cid
    d.mkdir(parents=True, exist_ok=True)
    return d / "token.json"


def account(cid):
    """{page_id, page_name, page_token, ig_id, ig_username} or None."""
    return read_json(_token_file(cid), None)


def disconnect(cid):
    _token_file(cid).unlink(missing_ok=True)


def _wait_for_code(state, url):
    got = {}

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            q = parse_qs(urlparse(self.path).query)
            if urlparse(self.path).path != "/meta/callback":
                self.send_response(404)
                self.end_headers()
                return
            got.update({k: v[0] for k, v in q.items()})
            ok = "code" in got and got.get("state") == state
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            msg = "Connected. You can close this tab and go back to Content Studio." if ok else \
                "Sign-in didn't finish. Go back to Content Studio and try again."
            self.wfile.write(f"<html><body style='font:16px sans-serif;padding:40px'>{msg}</body></html>".encode())

        def log_message(self, *a):
            pass

    try:
        srv = HTTPServer(("127.0.0.1", PORT), H)
    except OSError:
        raise PublishError(f"Port {PORT} is busy, so the sign-in can't come back to the app. Close other sign-ins and try again.")
    srv.timeout = 1
    webbrowser.open(url)
    end = time.time() + 300
    try:
        while not got and time.time() < end:
            srv.handle_request()
    finally:
        srv.server_close()
    if not got:
        raise PublishError("The sign-in took longer than 5 minutes. Try again.")
    if got.get("error"):
        raise PublishError(got.get("error_description") or got.get("error_reason") or "You cancelled the sign-in.")
    if got.get("state") != state or "code" not in got:
        raise PublishError("The sign-in answer didn't match. Try again.")
    return got["code"]


def connect(cid, channel_name=""):
    a = app_info()
    if not app_ready():
        raise PublishError("Set up your Meta app first (Publish page → Meta app).")
    with _lock:
        state = secrets.token_urlsafe(16)
        q = {"client_id": a["app_id"], "redirect_uri": REDIRECT, "state": state, "response_type": "code"}
        if a["config_id"]:
            q["config_id"] = a["config_id"]
        else:
            q["scope"] = ",".join(SCOPES)
        code = _wait_for_code(state, f"https://www.facebook.com/{GRAPH_VERSION}/dialog/oauth?{urlencode(q)}")
        tok = call("GET", "oauth/access_token", params={"client_id": a["app_id"], "client_secret": app_secret(),
                                                         "redirect_uri": REDIRECT, "code": code})["access_token"]
        return _finish(cid, tok, channel_name)


def connect_with_token(cid, user_token, channel_name=""):
    """For a user token pasted from Graph API Explorer."""
    user_token = "".join(str(user_token or "").split())
    if len(user_token) < 50:
        raise PublishError("Paste the whole access token from Graph API Explorer (a long piece of text starting with EAA).")
    if not app_ready():
        raise PublishError("Set up your Meta app first (App ID and App Secret).")
    with _lock:
        return _finish(cid, user_token, channel_name)


def _finish(cid, user_token, channel_name):
    a = app_info()
    # long-lived user token, so the Page token we get from it never expires
    try:
        long = call("GET", "oauth/access_token", params={
            "grant_type": "fb_exchange_token", "client_id": a["app_id"], "client_secret": app_secret(),
            "fb_exchange_token": user_token})
        user_token = long["access_token"]
    except PublishError as e:
        raise PublishError(f"Meta didn't accept the token for this app: {e}")
    pages = call("GET", "me/accounts", user_token, {
        "fields": "id,name,access_token,instagram_business_account{id,username}", "limit": 100}).get("data") or []
    if not pages:
        raise PublishError("No Facebook Page came back. At the sign-in, choose 'Edit access' / 'Opt in to current Pages' "
                           "and tick your channel's Page.")
    norm = lambda s: "".join(str(s).lower().split())
    page = next((p for p in pages if norm(p["name"]) == norm(channel_name)), None) or \
        next((p for p in pages if p.get("instagram_business_account")), None) or pages[0]
    ig = page.get("instagram_business_account") or {}
    rec = {"page_id": page["id"], "page_name": page["name"], "page_token": page["access_token"],
           "ig_id": ig.get("id", ""), "ig_username": ig.get("username", ""),
           "other_pages": [p["name"] for p in pages if p["id"] != page["id"]],
           "connected_at": time.strftime("%Y-%m-%d %H:%M"),
           # Instagram's upload host (rupload) refuses the Page token; it takes the user token, which lasts ~60 days
           "user_token": user_token,
           "user_token_expires": int(time.time()) + int(long.get("expires_in") or 60 * 86400)}
    write_json(_token_file(cid), rec)
    return rec


def check(cid):
    """The stored account, after a cheap call that proves the Page token still works (cached for 10 minutes)."""
    acc = account(cid)
    if not acc:
        return None
    now = time.time()
    if now - _checked.get(cid, 0) > 600:
        call("GET", acc["page_id"], acc["page_token"], {"fields": "id"})
        _checked[cid] = now
    return acc


_checked = {}


def forget_check(cid):
    _checked.pop(cid, None)
