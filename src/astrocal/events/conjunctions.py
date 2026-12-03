"""Conjunctions and close approaches (SPEC §4.2).

For each pair, minima of the topocentric separation are found with Skyfield's
find_minima. A minimum below the pair's threshold becomes an event only if, on a
night overlapping closest approach ± CONJ_SEARCH_HOURS, both bodies are visible
together for at least MIN_WINDOW_MINUTES. The event spans that joint window; the
description reports the smallest separation reached inside the window.
"""

from __future__ import annotations

from itertools import combinations

import numpy as np
from skyfield import almanac
from skyfield.magnitudelib import planetary_magnitude
from skyfield.searchlib import find_minima

from ..config import (CONJ_MOON_PLANET_DEG, CONJ_MOON_STAR_DEG, CONJ_PLANET_PLANET_DEG,
                      CONJ_SEARCH_HOURS, MIN_ALT, MIN_ALT_MERCURY, PLANETS)
from ..ephem import Sky
from ..fmt import compass, local_dhm, local_hm, mag
from ..model import Event
from ..visibility import Grid, Window

SAMPLE_EVERY = 5   # grid steps between separation samples inside a window (10 min)
OCCULTATION_HINT_DEG = 0.3


def _min_alt(name: str) -> float:
    return MIN_ALT_MERCURY if name == "Mercury" else MIN_ALT


def _separation(sky: Sky, a, b, t):
    o = sky.observer.at(t)
    return o.observe(a).apparent().separation_from(o.observe(b).apparent()).degrees


def _pairs(sky: Sky):
    """(name_a, body_a, name_b, body_b, threshold_deg, step_days, category)."""
    moon = sky.moon
    for p in PLANETS:
        yield "Moon", moon, p, sky.planet(p), CONJ_MOON_PLANET_DEG, 0.25
    for p, q in combinations(PLANETS, 2):
        yield p, sky.planet(p), q, sky.planet(q), CONJ_PLANET_PLANET_DEG, 0.5
    for s, (star, _, thr) in sky.stars.items():
        yield "Moon", moon, s, star, thr or CONJ_MOON_STAR_DEG, 0.25


def _joint_windows(grid: Grid, sky: Sky, na, a, nb, b, jd_min) -> list[Window]:
    alt_a = grid.alt(na, a)
    alt_b = grid.alt(nb, b)
    lo, hi = jd_min - CONJ_SEARCH_HOURS / 24, jd_min + CONJ_SEARCH_HOURS / 24
    out = []
    for night in grid.nights:
        if grid.jd[night.i1 - 1] < lo or grid.jd[night.i0] > hi:
            continue
        extra = alt_b >= _min_alt(nb)
        for w in grid.windows(alt_a, _min_alt(na), night, extra_mask=extra):
            # keep windows that intersect the search interval
            if grid.jd[w.i_end] >= lo and grid.jd[w.i_start] <= hi:
                out.append(w)
    return out


def _describe(sky: Sky, grid: Grid, na, a, nb, b, w: Window, i_best: int, sep: float) -> str:
    tz = sky.site.tz
    t = grid.t[i_best]
    lines = [
        f"Closest in the visible window: {sep:.1f}° at {local_hm(grid.utc(i_best), tz)}.",
        f"Visible together {local_hm(grid.utc(w.i_start), tz)}–{local_hm(grid.utc(w.i_end), tz)} "
        f"(Sun below −6°, both above the altitude limit).",
    ]
    for name, body in ((na, a), (nb, b)):
        alt, az = grid.alt(name, body)[i_best], grid.az(name, body)[i_best]
        extra = ""
        if name in PLANETS:
            m = planetary_magnitude(sky.earth.at(t).observe(body))
            extra = f", mag {mag(m)}"
        elif name == "Moon":
            f = almanac.fraction_illuminated(sky.eph, "moon", t)
            extra = f", {f * 100:.0f}% illuminated"
        elif name in sky.stars:
            extra = f", mag {mag(sky.stars[name][1])}"
        lines.append(f"{name}: {alt:.0f}° {compass(az)}{extra}.")
    if sep < OCCULTATION_HINT_DEG and na == "Moon":
        lines.append("Very close approach: an occultation may occur (occultation events not yet implemented).")
    return "\n".join(lines)


def conjunction_events(sky: Sky, grid: Grid) -> list[Event]:
    t0, t1 = grid.t[0], grid.t[-1]
    events = []
    for na, a, nb, b, thresh, step in _pairs(sky):
        def f(t, a=a, b=b):
            return _separation(sky, a, b, t)
        f.step_days = step
        times, seps = find_minima(t0, t1, f)
        for tm, sm in zip(times, seps):
            if sm >= thresh:
                continue
            best = None
            for w in _joint_windows(grid, sky, na, a, nb, b, tm.tt):
                idx = np.arange(w.i_start, w.i_end + 1, SAMPLE_EVERY)
                if idx[-1] != w.i_end:
                    idx = np.append(idx, w.i_end)
                s = _separation(sky, a, b, grid.t[idx])
                k = int(s.argmin())
                if best is None or s[k] < best[2]:
                    best = (w, int(idx[k]), float(s[k]))
            if best is None or best[2] >= thresh:
                continue
            w, i_best, sep = best
            night = w.night.date
            symbol = "☾ " if na == "Moon" else "✦ "
            events.append(Event(
                uid=f"conj-{na.lower()}-{nb.lower()}-{night:%Y%m%d}",
                summary=f"{symbol}{na} {sep:.1f}° from {nb}",
                start=grid.utc(w.i_start),
                end=grid.utc(w.i_end),
                description=_describe(sky, grid, na, a, nb, b, w, i_best, sep)
                + f"\nGeometric minimum {sm:.2f}° at {local_dhm(tm.utc_datetime(), sky.site.tz)}.",
                categories=["Conjunction"],
            ))
    return events
