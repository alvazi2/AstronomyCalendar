"""Meteor showers (SPEC §4.6).

Peak time: the instant the Sun's geocentric astrometric ecliptic longitude
(J2000.0) equals the IMO lambda_sun, which is the IMO convention.

Activity profile, SPEC eq. (2):
    ZHR(λ) = ZHR_max * 10^(-b |λ - λ_max|)        (b may differ before/after the peak)

Expected hourly rate, SPEC eq. (1), with ZHR(λ) from eq. (2):
    HR = ZHR(λ) * sin(h_R) * r^-(6.5 - LM)

Peak night: of the nights within ±2 days of the peak, the one whose observing
window (Sun <= -18 deg, radiant >= 20 deg) reaches the highest HR.
LM is a suburban baseline (5.0), reduced while the Moon is up:
    LM = 5.0 - 1.5 * k        (k = illuminated fraction; Moon above horizon)
This Moon term is a rough heuristic, not a sky-brightness model.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml
from skyfield import almanac
from skyfield.api import Star
from skyfield.framelib import ecliptic_J2000_frame

from ..config import SUN_ALT_DARK
from ..ephem import DATA_DIR, Sky
from ..fmt import compass, local_dhm, local_hm
from ..model import Event
from ..visibility import Grid

MIN_RADIANT_ALT = 20.0
LM_BASE = 5.0
LM_MOON_PENALTY = 1.5
WINDOW_MIN_MINUTES = 30


@dataclass
class Shower:
    code: str
    name: str
    lambda_sun: float
    zhr: float
    r: float
    ra: float
    dec: float
    b_before: float
    b_after: float
    note: str = ""

    def zhr_at(self, lam):
        """SPEC eq. (2): activity profile in solar longitude (degrees)."""
        d = ((np.asarray(lam) - self.lambda_sun + 180) % 360) - 180
        b = np.where(d < 0, self.b_before, self.b_after)
        return self.zhr * 10 ** (-b * np.abs(d))

    @property
    def radiant(self) -> Star:
        return Star(ra_hours=self.ra / 15, dec_degrees=self.dec)


def load_showers(path: Path = DATA_DIR / "meteor_showers.yaml") -> list[Shower]:
    with open(path) as f:
        rows = yaml.safe_load(f)
    out = []
    for r in rows:
        b = r.get("b")
        out.append(Shower(r["code"], r["name"], r["lambda_sun"], r["zhr"], r["r"],
                          r["radiant"]["ra"], r["radiant"]["dec"],
                          r.get("b_before", b), r.get("b_after", b), r.get("note", "")))
    return out


def sun_longitude(sky: Sky, t) -> np.ndarray:
    """Geocentric astrometric solar longitude, J2000 ecliptic, degrees."""
    return sky.earth.at(t).observe(sky.sun).frame_latlon(ecliptic_J2000_frame)[1].degrees


def peak_times(sky: Sky, lam: float, t0, t1):
    """All instants in [t0, t1] where the solar longitude equals lam."""
    ts = sky.ts
    out = []
    jd = t0.tt
    while jd <= t1.tt:
        # first guess from the mean motion, then Newton iterations
        d = ((lam - sun_longitude(sky, ts.tt_jd(jd)) + 360) % 360)
        t = jd + d / 0.98560028
        for _ in range(5):
            err = ((lam - sun_longitude(sky, ts.tt_jd(t)) + 180) % 360) - 180
            t += err / 0.98560028
        if t0.tt <= t <= t1.tt:
            out.append(ts.tt_jd(t))
        jd = t + 300   # next year
    return out


def hourly_rate(zhr, r, h_radiant_deg, lm):
    """SPEC eq. (1); zhr may be an array from eq. (2)."""
    return zhr * np.sin(np.radians(np.clip(h_radiant_deg, 0, 90))) * r ** -(6.5 - lm)


def _window_rates(sky: Sky, grid: Grid, sh: Shower, w, rad_alt, moon_alt):
    idx = np.arange(w.i_start, w.i_end + 1, 5)          # 10-min samples
    if idx[-1] != w.i_end:
        idx = np.append(idx, w.i_end)
    t = grid.t[idx]
    k = almanac.fraction_illuminated(sky.eph, "moon", t)
    lm = LM_BASE - LM_MOON_PENALTY * k * (moon_alt[idx] > 0)
    zhr = sh.zhr_at(sun_longitude(sky, t))
    return idx, k, hourly_rate(zhr, sh.r, rad_alt[idx], lm)


def meteor_events(sky: Sky, grid: Grid) -> list[Event]:
    tz = sky.site.tz
    moon_alt = grid.alt("Moon", sky.moon)
    events = []
    for sh in load_showers():
        rad_alt = grid.alt(f"radiant-{sh.code}", sh.radiant)
        rad_az = grid.az(f"radiant-{sh.code}", sh.radiant)
        for tp in peak_times(sky, sh.lambda_sun, grid.t[0], grid.t[-1]):
            best = None
            for night in grid.nights:
                if abs(grid.jd[(night.i0 + night.i1) // 2] - tp.tt) > 2.0:
                    continue
                for w in grid.windows(rad_alt, MIN_RADIANT_ALT, night, sun_limit=SUN_ALT_DARK,
                                      min_minutes=WINDOW_MIN_MINUTES):
                    idx, k, hr = _window_rates(sky, grid, sh, w, rad_alt, moon_alt)
                    if best is None or hr.max() > best[3].max():
                        best = (w, idx, k, hr)
            if best is None:
                continue
            w, idx, k, hr = best
            j = int(hr.argmax())
            i_best = int(idx[j])
            moon_up = moon_alt[idx] > 0
            moon_txt = (f"Moon {k[j] * 100:.0f}% illuminated, "
                        + ("up the whole window." if moon_up.all() else
                           "below the horizon the whole window." if not moon_up.any() else
                           f"up {moon_up.mean() * 100:.0f}% of the window."))
            hours_off = (grid.jd[i_best] - tp.tt) * 24
            lines = [
                f"Peak (λ☉ = {sh.lambda_sun}°): {local_dhm(tp.utc_datetime(), tz)} local time.",
                f"Dark-sky window with radiant above {MIN_RADIANT_ALT:.0f}°: "
                f"{local_hm(grid.utc(w.i_start), tz)}–{local_hm(grid.utc(w.i_end), tz)}.",
                f"Best around {local_hm(grid.utc(i_best), tz)} ({hours_off:+.0f} h from peak): "
                f"radiant {rad_alt[i_best]:.0f}° {compass(rad_az[i_best])}, "
                f"expected ≈ {hr[j]:.0f} meteors/h "
                f"(ZHR {sh.zhr:g} at peak, {sh.zhr_at(sun_longitude(sky, grid.t[i_best])):.0f} at that time; suburban sky).",
                moon_txt,
            ]
            if sh.note:
                lines.append(sh.note)
            events.append(Event(
                uid=f"meteors-{sh.code.lower()}-{w.night.date:%Y%m%d}",
                summary=f"☄️ {sh.name} (≈{max(1, round(hr[j]))}/h)",
                start=grid.utc(w.i_start),
                end=grid.utc(w.i_end),
                description="\n".join(lines),
                categories=["Meteors"],
            ))
    return events
