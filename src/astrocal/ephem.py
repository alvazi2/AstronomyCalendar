"""Ephemeris, timescale, observer and star catalogue loading."""

from __future__ import annotations

import os
import warnings
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import yaml
from skyfield.api import Loader, Star, load, wgs84

from .config import PLANETS, SAN_MATEO, Site

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
CACHE_DIR = Path(os.environ.get("ASTROCAL_CACHE", REPO_ROOT / ".cache"))


def load_ephemeris():
    """Return a JPL ephemeris.

    Order of preference:
      1. $ASTROCAL_EPHEMERIS (explicit path)
      2. de440s.bsp in the cache dir (downloaded on first use if possible)
      3. de421.bsp bundled with the optional `skyfield-data` package (offline fallback)
    """
    explicit = os.environ.get("ASTROCAL_EPHEMERIS")
    if explicit:
        p = Path(explicit)
        return Loader(str(p.parent))(p.name)

    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        return Loader(str(CACHE_DIR), verbose=False)("de440s.bsp")
    except Exception as exc:  # network blocked, etc.
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                from skyfield_data import get_skyfield_data_path
                path = get_skyfield_data_path()
            warnings.warn(f"de440s.bsp unavailable ({exc!s:.80}); using bundled de421.bsp")
            return Loader(path, verbose=False)("de421.bsp")
        except ImportError:
            raise RuntimeError(
                "No ephemeris available: download de440s.bsp into "
                f"{CACHE_DIR} or `pip install skyfield-data`."
            ) from exc


def _sexa(parts):
    sign = -1 if parts[0] < 0 or str(parts[0]).startswith("-") else 1
    a, b, c = (abs(x) for x in parts)
    return sign * (a + b / 60 + c / 3600)


def load_bright_stars(path: Path = DATA_DIR / "bright_stars.yaml") -> dict[str, tuple[Star, float, float | None]]:
    """Return {name: (Star, magnitude, conjunction threshold in deg or None)}."""
    with open(path) as f:
        rows = yaml.safe_load(f)
    out = {}
    for r in rows:
        star = Star(
            ra_hours=_sexa(r["ra_hours"]),
            dec_degrees=_sexa(r["dec_degrees"]),
            ra_mas_per_year=r["pm_ra_mas_yr"],
            dec_mas_per_year=r["pm_dec_mas_yr"],
        )
        out[r["name"]] = (star, r["mag"], r.get("conj_threshold_deg"))
    return out


@dataclass
class Sky:
    """Bundle of everything needed for computations at one site."""

    site: Site = SAN_MATEO

    @cached_property
    def ts(self):
        return load.timescale(builtin=True)

    @cached_property
    def eph(self):
        return load_ephemeris()

    @property
    def earth(self):
        return self.eph["earth"]

    @property
    def sun(self):
        return self.eph["sun"]

    @property
    def moon(self):
        return self.eph["moon"]

    @cached_property
    def topos(self):
        return wgs84.latlon(self.site.lat_deg, self.site.lon_deg, elevation_m=self.site.elevation_m)

    @cached_property
    def observer(self):
        """Barycentric vector for the observer (earth + topos)."""
        return self.earth + self.topos

    def planet(self, name: str):
        return self.eph[PLANETS[name]]

    @cached_property
    def stars(self):
        return load_bright_stars()

    @cached_property
    def constellation_at(self):
        from skyfield.api import load_constellation_map
        return load_constellation_map()

    def altaz(self, body, t):
        """Apparent (alt, az) in degrees with standard refraction, from the site."""
        alt, az, _ = self.observer.at(t).observe(body).apparent().altaz("standard")
        return alt.degrees, az.degrees
