"""What every platform offers the app. A new platform = a new module with a Publisher subclass,
added to PLATFORMS in __init__.py; the UI shows it automatically."""


class PublishError(Exception):
    """An error with a message meant for the user."""


class Publisher:
    ID = ""
    NAME = ""
    READY = False      # False: shown as "coming soon", can't be connected yet
    NOTE = ""          # what it takes to add this platform
    LIMITS = {}        # e.g. {"title": 100, "description": 5000, "max_seconds": 180}

    def status(self, channel_id):
        """{id, name, ready, connected, account, error, note, limits}"""
        return {"id": self.ID, "name": self.NAME, "ready": self.READY, "connected": False, "account": None,
                "error": "", "note": self.NOTE, "limits": self.LIMITS}

    def connect(self, channel_id):
        raise PublishError(f"{self.NAME} isn't supported yet.")

    def disconnect(self, channel_id):
        pass

    def upload(self, channel_id, path, meta, progress, cancelled):
        """Publish one video. meta: title, description, tags[], privacy, publish_at, thumbnail.
        progress(fraction) per chunk; cancelled() checked between chunks.
        Returns {id, url, manage_url, privacy, uploaded_at, ...}."""
        raise PublishError(f"{self.NAME} isn't supported yet.")

    def stats(self, channel_id, ids):
        """{id: {views, likes, comments}} for videos uploaded earlier (for the learning loop)."""
        return {}
