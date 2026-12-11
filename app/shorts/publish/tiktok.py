"""TikTok: not built yet. Needs a TikTok developer app with the Content Posting API (video.publish). Until TikTok audits the app, posts can only be private (SELF_ONLY)."""
from .base import Publisher


class TikTok(Publisher):
    ID = "tiktok"
    NAME = "TikTok"
    READY = False
    NOTE = "Needs a TikTok developer app with the Content Posting API (video.publish). Until TikTok audits the app, posts can only be private (SELF_ONLY)."
