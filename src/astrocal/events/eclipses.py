"""Lunar and solar eclipses for the site (SPEC §4.5).

Lunar eclipses
--------------
Skyfield's eclipselib finds the eclipses, their type, magnitudes and shadow radii
at greatest eclipse. Contact times come from the geocentric angular distance d(t)
of the Moon from the shadow axis (the antisolar direction):

    P1, P4:  d = R_pen + r_moon        U1, U4:  d = R_umb + r_moon
    U2, U3:  d = R_umb - r_moon

The radii are held at their values at greatest eclipse; they change by well under
1" over an eclipse. An event is emitted if the Moon is up at the site
  - during U1..U4 (partial and total eclipses), or
  - within ±30 min of greatest eclipse (penumbral, penumbral magnitude >= 0.7).

Solar eclipses
--------------
Computed from topocentric apparent positions at the site. With s(t) the
Sun-Moon centre distance and R, r the apparent radii of Sun and Moon:

    C1, C4:  s = R + r          C2, C3:  s = |R - r|   (central eclipses only)
    magnitude    m = (R + r - s) / (2R)
    obscuration  = overlap area of the two disks / disk area of the Sun

An event is emitted if the Sun is above the horizon at some time between C1 and C4.
"""

from __future__ import annotations

import numpy as np
from skyfield import almanac, eclipselib

from ..ephem import Sky
from ..fmt import local_dhm, local_hm
from ..model import Event

R_SUN_KM = 696_000.0
R_MOON_KM = 1_737.4
PENUMBRAL_MIN_MAG = 0.7
STEP_MIN = 0.5           # sampling step for contact root finding (minutes)
SAFETY = "Never look at the Sun without certified solar filters (ISO 12312-2)."
LUNAR_TYPES = ["Penumbral", "Partial", "Total"]


# ---------------------------------------------------------------------------
# helpers
def _angle(u, v):
    """Angle in radians between (3, N) position arrays."""
    cos = np.sum(u * v, axis=0) / (np.linalg.norm(u, axis=0) * np.linalg.norm(v, axis=0))
    return np.arccos(np.clip(cos, -1, 1))


def _crossings(jd, f):
    """Linear-interpolated roots of the sampled function f(jd)."""
    s = np.sign(f)
    idx = np.nonzero(s[:-1] * s[1:] < 0)[0]
    return [jd[i] - f[i] * (jd[i + 1] - jd[i]) / (f[i + 1] - f[i]) for i in idx]


def _disk_overlap_fraction(R, r, s):
    """Fraction of the Sun's disk (radius R) covered by the Moon (radius r) at centre distance s."""
    if s >= R + r:
        return 0.0
    if s <= abs(R - r):
        return min(1.0, (r / R) ** 2)
    a = r * r * np.arccos((s * s + r * r - R * R) / (2 * s * r))
    b = R * R * np.arccos((s * s + R * R - r * r) / (2 * s * R))
    c = 0.5 * np.sqrt((-s + r + R) * (s + r - R) * (s - r + R) * (s + r + R))
    return float((a + b - c) / (np.pi * R * R))


# ---------------------------------------------------------------------------
# lunar
def _lunar_contacts(sky: Sky, t_max, det, k):
    ts = sky.ts
    jd = t_max.tt + np.arange(-300, 300 + STEP_MIN, STEP_MIN) / 1440
    t = ts.tt_jd(jd)
    e = sky.earth.at(t)
    sun = e.observe(sky.sun).apparent().position.au
    moon = e.observe(sky.moon).apparent().position.au
    d = _angle(moon, -sun)
    rm = det["moon_radius_radians"][k]
    rp = det["penumbra_radius_radians"][k]
    ru = det["umbra_radius_radians"][k]
    contacts = {}
    for (a, b), radius in ((("P1", "P4"), rp + rm), (("U1", "U4"), ru + rm), (("U2", "U3"), ru - rm)):
        roots = _crossings(jd, d - radius)
        if len(roots) == 2:
            contacts[a], contacts[b] = ts.tt_jd(roots[0]), ts.tt_jd(roots[1])
    return contacts


def lunar_eclipse_events(sky: Sky, t0, t1) -> list[Event]:
    tz = sky.site.tz
    times, kinds, det = eclipselib.lunar_eclipses(t0, t1, sky.eph)
    events = []
    for k, (tm, kind) in enumerate(zip(times, kinds)):
        pmag = det["penumbral_magnitude"][k]
        umag = det["umbral_magnitude"][k]
        if kind == 0 and pmag < PENUMBRAL_MIN_MAG:
            continue
        c = _lunar_contacts(sky, tm, det, k)
        alt = lambda t: float(sky.altaz(sky.moon, t)[0])

        if kind == 0:
            check = sky.ts.tt_jd(tm.tt + np.arange(-30, 31, 5) / 1440)
        else:
            n = max(2, int((c["U4"].tt - c["U1"].tt) * 1440 / 5))
            check = sky.ts.tt_jd(np.linspace(c["U1"].tt, c["U4"].tt, n))
        if not (sky.altaz(sky.moon, check)[0] > 0).any():
            continue

        order = ["P1", "U1", "U2", "MAX", "U3", "U4", "P4"]
        c["MAX"] = tm
        lines = [f"{LUNAR_TYPES[kind]} lunar eclipse. Penumbral magnitude {pmag:.3f}"
                 + (f", umbral magnitude {umag:.3f}." if kind else ".")]
        for key in order:
            if key in c:
                a = alt(c[key])
                flag = f"Moon {a:.0f}° up" if a > 0 else "Moon below horizon"
                label = "Greatest" if key == "MAX" else key
                lines.append(f"{label:8s} {local_dhm(c[key].utc_datetime(), tz)}  ({flag})")
        if kind == 0:
            lines.append("Penumbral eclipses are subtle: expect a faint shading of one limb near greatest eclipse.")
        start = c["U1"] if kind else c["P1"]
        end = c["U4"] if kind else c["P4"]
        dt = tm.utc_datetime().replace(microsecond=0)
        mag_txt = f"umbral mag {umag:.2f}" if kind else f"penumbral mag {pmag:.2f}"
        events.append(Event(
            uid=f"eclipse-lunar-{dt:%Y%m%d}",
            summary=f"🌘 {LUNAR_TYPES[kind]} lunar eclipse ({mag_txt})",
            start=start.utc_datetime().replace(microsecond=0),
            end=end.utc_datetime().replace(microsecond=0),
            description="\n".join(lines),
            categories=["Eclipse"],
        ))
    return events


# ---------------------------------------------------------------------------
# solar
def _solar_geometry(sky: Sky, t):
    o = sky.observer.at(t)
    s = o.observe(sky.sun).apparent()
    m = o.observe(sky.moon).apparent()
    sep = s.separation_from(m).radians
    R = np.arcsin(R_SUN_KM / s.distance().km)
    r = np.arcsin(R_MOON_KM / m.distance().km)
    return sep, R, r


def solar_eclipse_events(sky: Sky, t0, t1) -> list[Event]:
    tz = sky.site.tz
    ts = sky.ts
    times, phases = almanac.find_discrete(t0, t1, almanac.moon_phases(sky.eph))
    events = []
    for tn in times[phases == 0]:
        jd = tn.tt + np.arange(-360, 360 + STEP_MIN, STEP_MIN) / 1440
        t = ts.tt_jd(jd)
        sep, R, r = _solar_geometry(sky, t)
        f = sep - (R + r)
        if f.min() >= 0:
            continue
        i_max = int(sep.argmin())
        roots = _crossings(jd, f)
        if len(roots) != 2:
            continue
        c1, c4 = ts.tt_jd(roots[0]), ts.tt_jd(roots[1])
        inner = _crossings(jd, sep - np.abs(R - r))
        sun_alt = sky.altaz(sky.sun, t)[0]
        during = (jd >= c1.tt) & (jd <= c4.tt)
        if not (sun_alt[during] > 0).any():
            continue

        Rm, rm, sm = R[i_max], r[i_max], sep[i_max]
        magnitude = (Rm + rm - sm) / (2 * Rm)
        obsc = _disk_overlap_fraction(Rm, rm, sm)
        if len(inner) == 2:
            kind = "Total" if rm > Rm else "Annular"
        else:
            kind = "Partial"
        tmax = t[i_max]
        contacts = [("C1", c1)]
        if len(inner) == 2:
            contacts.append(("C2", ts.tt_jd(inner[0])))
        contacts.append(("Greatest", tmax))
        if len(inner) == 2:
            contacts.append(("C3", ts.tt_jd(inner[1])))
        contacts.append(("C4", c4))
        lines = [f"{kind} solar eclipse as seen from {sky.site.name}: magnitude {magnitude:.3f}, "
                 f"{obsc * 100:.1f}% of the Sun's disk covered."]
        for label, tc in contacts:
            a = float(sky.altaz(sky.sun, tc)[0])
            flag = f"Sun {a:.0f}° up" if a > 0 else "Sun below horizon"
            lines.append(f"{label:8s} {local_dhm(tc.utc_datetime(), tz)}  ({flag})")
        lines.append(SAFETY)
        dt = tmax.utc_datetime().replace(microsecond=0)
        events.append(Event(
            uid=f"eclipse-solar-{dt:%Y%m%d}",
            summary=f"🌒 {kind} solar eclipse ({obsc * 100:.0f}% covered)",
            start=c1.utc_datetime().replace(microsecond=0),
            end=c4.utc_datetime().replace(microsecond=0),
            description="\n".join(lines),
            categories=["Eclipse"],
        ))
    return events
