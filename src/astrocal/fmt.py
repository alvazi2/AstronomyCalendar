"""Formatting helpers for event text."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

_DIRS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
         "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


def compass(az_deg: float) -> str:
    return _DIRS[int((az_deg % 360) / 22.5 + 0.5) % 16]


def local_hm(dt_utc: datetime, tz: str) -> str:
    return dt_utc.astimezone(ZoneInfo(tz)).strftime("%H:%M")


def local_dhm(dt_utc: datetime, tz: str) -> str:
    return dt_utc.astimezone(ZoneInfo(tz)).strftime("%a %b %d %H:%M")


def mag(m: float) -> str:
    """Magnitude with a typographic minus, e.g. −2.6 / 0.9."""
    s = f"{m:.1f}"
    return s.replace("-", "−")
