"""Planet transitions: oppositions and greatest elongations (SPEC §4.4).

Still to do: Venus greatest brilliancy; entering/leaving the evening and morning
sky (to be derived from the weekly classification).
"""

from __future__ import annotations

from skyfield import almanac
from skyfield.framelib import ecliptic_frame
from skyfield.magnitudelib import planetary_magnitude
from skyfield.searchlib import find_maxima

from ..ephem import Sky
from ..fmt import local_dhm, mag
from ..model import Event


def opposition_events(sky: Sky, t0, t1) -> list[Event]:
    events = []
    for name in ("Mars", "Jupiter", "Saturn"):
        body = sky.planet(name)
        f = almanac.oppositions_conjunctions(sky.eph, body)
        times, kinds = almanac.find_discrete(t0, t1, f)
        for t, k in zip(times, kinds):
            if k != 1:
                continue
            dt = t.utc_datetime().replace(microsecond=0)
            pos = sky.earth.at(t).observe(body)
            events.append(Event(
                uid=f"opp-{name.lower()}-{dt:%Y%m%d}",
                summary=f"🪐 {name} at opposition (mag {mag(planetary_magnitude(pos))})",
                start=dt, end=dt,
                description=(f"{name} opposite the Sun: {local_dhm(dt, sky.site.tz)} local time. "
                             f"Visible all night. Distance {pos.distance().au:.3f} au."),
                categories=["Planet"],
            ))
    return events


def elongation_events(sky: Sky, t0, t1) -> list[Event]:
    events = []
    earth, sun = sky.earth, sky.sun
    for name in ("Mercury", "Venus"):
        body = sky.planet(name)

        def elong(t, body=body):
            e = earth.at(t)
            return e.observe(body).apparent().separation_from(e.observe(sun).apparent()).degrees
        elong.step_days = 2.0

        times, vals = find_maxima(t0, t1, elong)
        for t, v in zip(times, vals):
            e = earth.at(t)
            lp = e.observe(body).apparent().frame_latlon(ecliptic_frame)[1].degrees
            ls = e.observe(sun).apparent().frame_latlon(ecliptic_frame)[1].degrees
            east = (lp - ls) % 360 < 180
            side = "evening sky (east)" if east else "morning sky (west)"
            dt = t.utc_datetime().replace(microsecond=0)
            m = planetary_magnitude(e.observe(body))
            events.append(Event(
                uid=f"elong-{name.lower()}-{'e' if east else 'w'}-{dt:%Y%m%d}",
                summary=f"🪐 {name} at greatest elongation, {v:.1f}° {'E' if east else 'W'}",
                start=dt, end=dt,
                description=(f"{name} {v:.1f}° from the Sun in the {side}, mag {mag(m)}. "
                             f"{local_dhm(dt, sky.site.tz)} local time."),
                categories=["Planet"],
            ))
    return events
