"""Event list → RFC 5545 VCALENDAR (SPEC §6)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from icalendar import Calendar, Event as VEvent, vDuration

from .config import CALENDAR_NAME, UID_DOMAIN
from .model import Event


def build_calendar(events: list[Event], name: str = CALENDAR_NAME, tz: str = "America/Los_Angeles",
                   stamp: datetime | None = None) -> Calendar:
    cal = Calendar()
    cal.add("prodid", "-//astrocal//Sky events//EN")
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")
    cal.add("x-wr-calname", name)
    cal.add("x-wr-timezone", tz)
    cal.add("refresh-interval", vDuration(timedelta(days=1)), parameters={"VALUE": "DURATION"})
    cal.add("x-published-ttl", "P1D")

    stamp = stamp or datetime.now(timezone.utc).replace(microsecond=0)
    for ev in sorted(events, key=lambda e: (str(e.start), e.uid)):
        v = VEvent()
        v.add("uid", f"{ev.uid}@{UID_DOMAIN}")
        v.add("dtstamp", stamp)
        v.add("summary", ev.summary)
        v.add("dtstart", ev.start)
        if ev.end is not None:
            v.add("dtend", ev.end)
        elif ev.all_day:
            v.add("dtend", ev.start + timedelta(days=1))
        if ev.description:
            v.add("description", ev.description)
        if ev.categories:
            v.add("categories", ev.categories)
        v.add("transp", "TRANSPARENT")   # don't block time as "busy"
        cal.add_component(v)
    return cal
