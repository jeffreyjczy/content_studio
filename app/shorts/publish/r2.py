"""Cloudflare R2: a short stop for videos on their way to Instagram.

Instagram's direct upload (rupload.facebook.com) refuses our files through a Facebook Page, while fetching from a
link works. So for each Instagram upload the app puts the video in the user's private R2 bucket, gives Instagram a
presigned link that works for one hour, and deletes the file once Instagram has it.

- Settings: publish\\r2.json (account id, bucket, access key id); the secret access key is in Windows Credential
  Manager (keyring "ShortsStudio" / "r2_secret").
- R2 speaks the S3 API at https://<account id>.r2.cloudflarestorage.com (boto3, region "auto").
"""
import re
import uuid

from ..common import DATA, read_json, write_json

from .base import PublishError

R2_FILE = DATA / "publish" / "r2.json"
KEYRING_SERVICE = "ShortsStudio"
SECRET_USER = "r2_secret"
LINK_SECONDS = 3600


def _keyring():
    import keyring
    return keyring


def _secret():
    try:
        return _keyring().get_password(KEYRING_SERVICE, SECRET_USER) or ""
    except Exception:
        return ""


def info():
    c = read_json(R2_FILE, {}) or {}
    return {"account_id": c.get("account_id", ""), "bucket": c.get("bucket", ""), "key_id": c.get("key_id", ""),
            "secret_set": bool(_secret())}


def ready():
    c = info()
    return bool(c["account_id"] and c["bucket"] and c["key_id"] and c["secret_set"])


def set_config(account_id, bucket, key_id, secret=None):
    clean = lambda s: "".join(str(s or "").split())
    account_id, bucket, key_id = clean(account_id), clean(bucket).lower(), clean(key_id)
    if account_id and not re.fullmatch(r"[0-9a-f]{32}", account_id.lower()):
        raise PublishError("The Account ID is 32 letters and numbers (R2 overview page, right side, or the dashboard URL).")
    if bucket and not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", bucket):
        raise PublishError("Bucket names are 3-63 lowercase letters, numbers and dashes.")
    if key_id and not re.fullmatch(r"[A-Za-z0-9]{16,128}", key_id):
        raise PublishError("The Access Key ID is 32 letters and numbers (shown when you create the R2 API token).")
    write_json(R2_FILE, {"account_id": account_id.lower(), "bucket": bucket, "key_id": key_id})
    if secret is not None:
        secret = clean(secret)
        if secret and not re.fullmatch(r"[A-Za-z0-9+/=_-]{20,256}", secret):
            raise PublishError("The Secret Access Key is 64 letters and numbers (shown once when you create the R2 API token).")
        kr = _keyring()
        if secret:
            kr.set_password(KEYRING_SERVICE, SECRET_USER, secret)
        else:
            try:
                kr.delete_password(KEYRING_SERVICE, SECRET_USER)
            except Exception:
                pass
    return info()


def _client():
    if not ready():
        raise PublishError("Set up Cloudflare R2 first (Publish → Instagram → Storage (R2)).")
    import boto3
    from botocore.config import Config
    c = info()
    return boto3.client("s3", endpoint_url=f"https://{c['account_id']}.r2.cloudflarestorage.com",
                        aws_access_key_id=c["key_id"], aws_secret_access_key=_secret(), region_name="auto",
                        config=Config(signature_version="s3v4", retries={"max_attempts": 5, "mode": "standard"}))


def _friendly(e):
    text = str(e)
    for code, msg in (("InvalidAccessKeyId", "R2 doesn't know that Access Key ID."),
                      ("SignatureDoesNotMatch", "The R2 Secret Access Key is wrong."),
                      ("NoSuchBucket", "That R2 bucket doesn't exist (check the name)."),
                      ("AccessDenied", "The R2 token can't write to that bucket. Give it Object Read & Write on this bucket."),
                      ("Unauthorized", "R2 refused the keys. Check the Access Key ID and Secret Access Key.")):
        if code in text:
            return msg
    if "Could not connect" in text or "EndpointConnectionError" in text:
        return "Couldn't reach Cloudflare R2. Check the Account ID and the internet connection."
    return f"R2: {text}"


def put(path, progress, cancelled, content_type="video/mp4"):
    """Upload a file (the video, or its cover image); returns (key, a GET link that works for an hour)."""
    from boto3.s3.transfer import TransferConfig
    cl = _client()
    bucket = info()["bucket"]
    key = f"instagram/{uuid.uuid4().hex}{path.suffix.lower()}"
    size = max(path.stat().st_size, 1)
    sent = [0]

    def cb(n):
        if cancelled():
            raise PublishError("Cancelled")
        sent[0] += n
        progress(min(sent[0] / size, 1.0))
    try:
        cl.upload_file(str(path), bucket, key, ExtraArgs={"ContentType": content_type}, Callback=cb,
                       Config=TransferConfig(multipart_threshold=64 * 1024 * 1024, use_threads=False))
    except PublishError:
        delete(key)
        raise
    except Exception as e:
        delete(key)
        raise PublishError(_friendly(e))
    url = cl.generate_presigned_url("get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=LINK_SECONDS)
    return key, url


def delete(key):
    try:
        _client().delete_object(Bucket=info()["bucket"], Key=key)
    except Exception:
        pass   # the bucket's lifecycle rule (if set) removes leftovers


def test():
    """Write, read back through a presigned link, and delete a tiny file."""
    import requests
    cl = _client()
    bucket = info()["bucket"]
    key = f"instagram/test-{uuid.uuid4().hex}.txt"
    try:
        cl.put_object(Bucket=bucket, Key=key, Body=b"shorts studio test", ContentType="text/plain")
        url = cl.generate_presigned_url("get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=300)
        r = requests.get(url, timeout=30)
        if r.status_code != 200 or r.content != b"shorts studio test":
            raise PublishError(f"R2 stored the file but the temporary link didn't work (HTTP {r.status_code}).")
    except PublishError:
        raise
    except Exception as e:
        raise PublishError(_friendly(e))
    finally:
        delete(key)
    return True
