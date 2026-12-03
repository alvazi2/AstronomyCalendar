"""Visible-window computation on a regular time grid (SPEC §3).

The whole feed span is sampled once at GRID_STEP_MINUTES; altitudes are computed
vectorised and cached per body. Nights run from local noon to the next local noon
and are labelled by the local date of the evening.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import numpy as np

from .config import GRID_STEP_MINUTES, MIN_WINDOW_MINUTES, SUN_ALT_BRIGHT
from .ephem import Sky


@dataclass
class Night:
    date: date          # local date of the evening
    i0: int             # first grid index (local noon)
    i1: int             # one past the last grid index (next local noon)
    dusk: int | None    # first index with Sun <= SUN_ALT_BRIGHT
    dawn: int | None    # last index with Sun <= SUN_ALT_BRIGHT
    midnight: int       # index of local midnight


@dataclass
class Window:
    i_start: int
    i_end: int          # inclusive
    night: Night

    def minutes(self, step: float) -> float:
        return (self.i_end - self.i_start) * step


@dataclass
class Grid:
    sky: Sky
    first_night: date
    last_night: date
    step_min: float = GRID_STEP_MINUTES
    _alt: dict = field(default_factory=dict, repr=False)
    _az: dict = field(default_factory=dict, repr=False)

    def __post_init__(self):
        tz = ZoneInfo(self.sky.site.tz)
        ts = self.sky.ts
        noon0 = datetime.combine(self.first_night, time(12), tz)
        noon_end = datetime.combine(self.last_night + timedelta(days=1), time(12), tz)
        t0, t1 = ts.from_datetime(noon0), ts.from_datetime(noon_end)
        n = int(np.ceil((t1.tt - t0.tt) * 1440 / self.step_min)) + 1
        self.jd = t0.tt + np.arange(n) * self.step_min / 1440
        self.t = ts.tt_jd(self.jd)
        self.sun_alt = self.alt("sun", self.sky.sun)

        # Night boundaries at each local noon (DST-safe)
        self.nights: list[Night] = []
        d = self.first_night
        while d <= self.last_night:
            a = ts.from_datetime(datetime.combine(d, time(12), tz)).tt
            b = ts.from_datetime(datetime.combine(d + timedelta(days=1), time(12), tz)).tt
            m = ts.from_datetime(datetime.combine(d + timedelta(days=1), time(0), tz)).tt
            i0, i1, im = np.searchsorted(self.jd, [a, b, m])
            dark = np.nonzero(self.sun_alt[i0:i1] <= SUN_ALT_BRIGHT)[0]
            dusk = int(i0 + dark[0]) if dark.size else None
            dawn = int(i0 + dark[-1]) if dark.size else None
            self.nights.append(Night(d, int(i0), int(i1), dusk, dawn, int(im)))
            d += timedelta(days=1)

    # -- cached altitude / azimuth arrays ---------------------------------------
    def _compute(self, key, body, chunk: int = 20_000):
        # Chunked: Skyfield's apparent() allocates many (3, N) temporaries; a full
        # 15-month grid (~350k samples) in one go needs > 6 GB.
        n = len(self.jd)
        alt, az = np.empty(n), np.empty(n)
        for a in range(0, n, chunk):
            b = min(a + chunk, n)
            alt[a:b], az[a:b] = self.sky.altaz(body, self.sky.ts.tt_jd(self.jd[a:b]))
        self._alt[key], self._az[key] = alt, az

    def alt(self, key: str, body) -> np.ndarray:
        if key not in self._alt:
            self._compute(key, body)
        return self._alt[key]

    def az(self, key: str, body) -> np.ndarray:
        if key not in self._az:
            self._compute(key, body)
        return self._az[key]

    # -- helpers --------------------------------------------------------------
    def night_of(self, jd: float) -> Night | None:
        i = int(np.searchsorted(self.jd, jd))
        for n in self.nights:
            if n.i0 <= i < n.i1:
                return n
        return None

    def windows(
        self,
        alt: np.ndarray,
        min_alt: float,
        night: Night,
        sun_limit: float = SUN_ALT_BRIGHT,
        min_minutes: float = MIN_WINDOW_MINUTES,
        extra_mask: np.ndarray | None = None,
    ) -> list[Window]:
        """Contiguous runs within a night where Sun <= sun_limit and alt >= min_alt."""
        sl = slice(night.i0, night.i1)
        mask = (self.sun_alt[sl] <= sun_limit) & (alt[sl] >= min_alt)
        if extra_mask is not None:
            mask &= extra_mask[sl]
        out = []
        if not mask.any():
            return out
        padded = np.concatenate([[False], mask, [False]]).astype(np.int8)
        edges = np.diff(padded)
        starts = np.nonzero(edges == 1)[0]
        ends = np.nonzero(edges == -1)[0] - 1
        for s, e in zip(starts, ends):
            w = Window(night.i0 + int(s), night.i0 + int(e), night)
            if w.minutes(self.step_min) >= min_minutes:
                out.append(w)
        return out

    def utc(self, i: int) -> datetime:
        return self.t[i].utc_datetime().replace(microsecond=0)
