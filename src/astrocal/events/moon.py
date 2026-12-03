"""Moon phases and supermoon flag (SPEC §4.1)."""

from __future__ import annotations

from skyfield import almanac
from skyfield.searchlib import find_minima

from ..ephem import Sky
from ..fmt import local_dhm
from ..model import Event

PHASE_NAMES = ["New Moon", "First Quarter", "Full Moon", "Last Quarter"]
PHASE_SYMBOLS = ["🌑", "🌓", "🌕", "🌗"]
SUPERMOON_HOURS = 24


def perigees(sky: Sky, t0, t1):
    """Times and geocentric distances (km) of lunar perigees."""
    earth, moon = sky.earth, sky.moon

    def dist(t):
        return earth.at(t).observe(moon).distance().km
    dist.step_days = 1.0
    times, values = find_minima(t0, t1, dist)
    return times, values


def moon_phase_events(sky: Sky, t0, t1) -> list[Event]:
    times, phases = almanac.find_discrete(t0, t1, almanac.moon_phases(sky.eph))
    p_times, p_dist = perigees(sky, t0 - 2, t1 + 2)
    events = []
    for t, p in zip(times, phases):
        dt = t.utc_datetime().replace(microsecond=0)
        name = PHASE_NAMES[p]
        desc = [f"{name}: {local_dhm(dt, sky.site.tz)} local time."]
        summary = f"{PHASE_SYMBOLS[p]} {name}"
        if p == 2 and len(p_times):
            dh = abs(p_times.tt - t.tt) * 24
            k = int(dh.argmin())
            if dh[k] <= SUPERMOON_HOURS:
                summary += " (supermoon)"
                desc.append(f"Perigee {dh[k]:.0f} h from full moon, distance {p_dist[k]:,.0f} km.")
        events.append(Event(
            uid=f"moon-{name.lower().replace(' ', '')}-{dt:%Y%m%d}",
            summary=summary,
            start=dt,
            end=dt,
            description="\n".join(desc),
            categories=["Moon"],
        ))
    return events
