"""Publishing to video platforms. Each platform is a Publisher (base.py); the app lists them,
the upload job calls the chosen ones. YouTube, Facebook and Instagram are implemented; TikTok is not yet."""
from . import facebook, instagram, tiktok, youtube

PLATFORMS = {p.ID: p for p in (youtube.YouTube(), facebook.Facebook(), instagram.Instagram(), tiktok.TikTok())}


def get(pid):
    return PLATFORMS.get(pid)


def overview(channel_id):
    return [p.status(channel_id) for p in PLATFORMS.values()]
