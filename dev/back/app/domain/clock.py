from datetime import datetime, timezone
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")


def utc_now() -> datetime:
    """Injected as a FastAPI dependency so tests can freeze time."""
    return datetime.now(timezone.utc)
