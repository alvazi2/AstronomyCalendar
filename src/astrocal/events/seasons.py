"""Equinoxes, solstices, perihelion and aphelion (SPEC §4.7)."""

from __future__ import annotations

from skyfield import almanac
from skyfield.searchlib import find_maxima, find_minima

from ..ephem import Sky
from ..fmt import local_dhm
from ..model import Event

SEASON_NAMES = ["March Equinox", "June Solstice", "September Equinox", "December Solstice"]


def season_events(sky: Sky, t0, t1) -> list[Event]:
    events = []
    times, idx = almanac.find_discrete(t0, t1, almanac.seasons(sky.eph))
    for t, i in zip(times, idx):
        dt = t.utc_datetime().replace(microsecond=0)
        name = SEASON_NAMES[i]
        events.append(Event(
            uid=f"season-{name.split()[0].lower()}-{name.split()[1].lower()}-{dt:%Y%m%d}",
            summary=f"☀️ {name}",
            start=dt, end=dt,
            description=f"{name}: {local_dhm(dt, sky.site.tz)} local time.",
            categories=["Season"],
        ))

    earth, sun = sky.earth, sky.sun

    def dist(t):
        return earth.at(t).observe(sun).distance().km
    dist.step_days = 5.0

    for finder, label in ((find_minima, "Perihelion"), (find_maxima, "Aphelion")):
        ts_, vals = finder(t0, t1, dist)
        for t, d in zip(ts_, vals):
            dt = t.utc_datetime().replace(microsecond=0)
            events.append(Event(
                uid=f"earth-{label.lower()}-{dt:%Y%m%d}",
                summary=f"🌍 Earth at {label.lower()}",
                start=dt, end=dt,
                description=f"Sun–Earth distance {d:,.0f} km ({d / 149_597_870.7:.5f} au).",
                categories=["Season"],
            ))
    return events
