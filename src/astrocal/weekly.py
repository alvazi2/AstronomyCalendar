"""Weekly planet summary (SPEC §5)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from skyfield import almanac
from skyfield.api import load_constellation_names
from skyfield.magnitudelib import planetary_magnitude

from .config import MIN_ALT, MIN_ALT_MERCURY, PLANET_ABBREV, PLANETS
from .ephem import Sky
from .fmt import compass, local_hm, mag
from .model import Event
from .visibility import Grid, Night, Window

CONSTELLATION_NAMES = dict(load_constellation_names())
TREND_THRESHOLD = 0.1   # mag over the week


@dataclass
class PlanetWeek:
    planet: str
    visible: bool
    category: str            # see _classify(), or "not visible"
    nights_visible: int
    mag_mid: float
    mag_mon: float
    mag_sun: float
    constellation: str
    elongation_deg: float
    detail: str

    @property
    def trend(self) -> str:
        d = self.mag_sun - self.mag_mon
        if d <= -TREND_THRESHOLD:
            return "brightening"
        if d >= TREND_THRESHOLD:
            return "fading"
        return ""


def _classify(w: Window, night: Night, slack: int = 1) -> str:
    """Label a visible window relative to dusk, local midnight and dawn.

    all night        dusk → dawn
    evening          dusk → before midnight
    evening & night  dusk → after midnight
    night & morning  before midnight → dawn
    morning          after midnight → dawn
    late night       neither touches dusk nor dawn
    """
    at_dusk = night.dusk is not None and w.i_start - night.dusk <= slack
    at_dawn = night.dawn is not None and night.dawn - w.i_end <= slack
    if at_dusk and at_dawn:
        return "all night"
    if at_dusk:
        return "evening" if w.i_end <= night.midnight else "evening & night"
    if at_dawn:
        return "morning" if w.i_start >= night.midnight else "night & morning"
    return "late night"


def _mid_index(night: Night) -> int:
    if night.dusk is None:
        return (night.i0 + night.i1) // 2
    return (night.dusk + night.dawn) // 2


def _first_event(finder, sky: Sky, body, t0, t1):
    t, y = finder(sky.observer, body, t0, t1)
    t = t[y] if len(t) else t
    return t[0].utc_datetime() if len(t) else None


def _planet_week(sky: Sky, grid: Grid, name: str, nights: list[Night]) -> PlanetWeek:
    body = sky.planet(name)
    alt = grid.alt(name, body)
    az = grid.az(name, body)
    min_alt = MIN_ALT_MERCURY if name == "Mercury" else MIN_ALT
    tz = sky.site.tz

    per_night = [max(grid.windows(alt, min_alt, n), key=lambda w: w.i_end - w.i_start, default=None)
                 for n in nights]
    n_vis = sum(w is not None for w in per_night)

    thu = nights[3]
    i_mid = _mid_index(thu)
    t_mid = grid.t[i_mid]
    earth = sky.earth
    m = lambda n: planetary_magnitude(earth.at(grid.t[_mid_index(n)]).observe(body))
    app = earth.at(t_mid).observe(body).apparent()
    const = CONSTELLATION_NAMES[sky.constellation_at(app)]
    elong = app.separation_from(earth.at(t_mid).observe(sky.sun).apparent()).degrees

    # Reference night: Thursday if visible, otherwise the night with the longest window
    ref = 3 if per_night[3] is not None else None
    if ref is None and n_vis:
        ref = max((i for i, w in enumerate(per_night) if w is not None),
                  key=lambda i: per_night[i].i_end - per_night[i].i_start)

    if ref is None:
        category = "not visible"
        detail = f"too close to the Sun (elongation {elong:.0f}°)" if elong < 25 else "not visible"
    else:
        w, night = per_night[ref], nights[ref]
        category = _classify(w, night)
        t0, t1 = grid.t[night.i0], grid.t[night.i1 - 1]
        if category.startswith("evening"):
            st = _first_event(almanac.find_settings, sky, body, t0, t1)
            detail = (f"sets {local_hm(st, tz)}, " if st else "") + \
                     f"{alt[night.dusk]:.0f}° {compass(az[night.dusk])} at dusk"
        elif category.endswith("morning"):
            rt = _first_event(almanac.find_risings, sky, body, t0, t1)
            detail = (f"rises {local_hm(rt, tz)}, " if rt else "") + \
                     f"{alt[night.dawn]:.0f}° {compass(az[night.dawn])} at dawn"
        elif category == "all night":
            tt = almanac.find_transits(sky.observer, body, t0, t1)
            if len(tt):
                i = int(abs(grid.jd - tt[0].tt).argmin())
                detail = f"highest {local_hm(tt[0].utc_datetime(), tz)}, {alt[i]:.0f}° {compass(az[i])}"
            else:
                detail = "up all night"
        else:
            rt = _first_event(almanac.find_risings, sky, body, t0, t1)
            st = _first_event(almanac.find_settings, sky, body, t0, t1)
            detail = ", ".join(x for x in (
                f"rises {local_hm(rt, tz)}" if rt else "",
                f"sets {local_hm(st, tz)}" if st else "") if x)
        if ref != 3:
            detail += f" (visible {n_vis}/7 nights)"

    return PlanetWeek(
        planet=name, visible=ref is not None, category=category, nights_visible=n_vis,
        mag_mid=float(m(thu)), mag_mon=float(m(nights[0])), mag_sun=float(m(nights[6])),
        constellation=const, elongation_deg=float(elong), detail=detail,
    )


def iso_mondays(first: date, last: date) -> list[date]:
    d = first - timedelta(days=first.weekday())
    out = []
    while d <= last:
        out.append(d)
        d += timedelta(days=7)
    return out


def weekly_summary(sky: Sky, grid: Grid, monday: date) -> tuple[Event, list[PlanetWeek]] | None:
    assert monday.weekday() == 0
    by_date = {n.date: n for n in grid.nights}
    nights = [by_date.get(monday + timedelta(days=k)) for k in range(7)]
    if any(n is None for n in nights):
        return None   # week not fully covered by the grid
    rows = [_planet_week(sky, grid, p, nights) for p in PLANETS]

    vis = [r for r in rows if r.visible]
    title = "🪐 " + (" · ".join(f"{PLANET_ABBREV[r.planet]} {mag(r.mag_mid)}" for r in vis)
                     if vis else "no bright planets")
    lines = []
    for r in rows:
        if r.visible:
            lines.append(f"{r.planet}: {r.category}, mag {mag(r.mag_mid)}"
                         + (f" ({r.trend})" if r.trend else "")
                         + f". {r.detail[0].upper() + r.detail[1:]}. In {r.constellation}.")
        else:
            lines.append(f"{r.planet}: {r.detail}.")
    lines.append("Times and altitudes for Thursday night; magnitudes mid-week.")
    iso_year, iso_week, _ = monday.isocalendar()
    ev = Event(
        uid=f"planets-{iso_year}-W{iso_week:02d}",
        summary=title,
        start=monday,
        description="\n".join(lines),
        categories=["Weekly"],
    )
    return ev, rows
