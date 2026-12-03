"""Calendar-independent event model."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass
class Event:
    uid: str                         # stable, without domain; ics.py appends @UID_DOMAIN
    summary: str
    start: datetime | date           # aware UTC datetime, or date for all-day
    end: datetime | date | None = None
    description: str = ""
    categories: list[str] = field(default_factory=list)

    @property
    def all_day(self) -> bool:
        return not isinstance(self.start, datetime)
