"""Kyiv wall-clock time for texts written by the server (everything stored stays UTC)."""

from datetime import datetime
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo("Europe/Kyiv")


def format_local(moment: datetime) -> str:
    """An aware datetime as "16.01.2027 18:00 EET" in Kyiv ("EEST" in summer)."""
    return f"{moment.astimezone(LOCAL_TZ):%d.%m.%Y %H:%M %Z}"
