"""Location and threshold configuration (SPEC §2, §3, §4.2)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Site:
    name: str
    slug: str
    lat_deg: float
    lon_deg: float  # east positive
    elevation_m: float
    tz: str


SAN_MATEO = Site(
    name="San Mateo, CA",
    slug="san-mateo",
    lat_deg=37.5630,
    lon_deg=-122.3255,
    elevation_m=10.0,
    tz="America/Los_Angeles",
)

# --- Visibility (SPEC §3) -------------------------------------------------
SUN_ALT_BRIGHT = -6.0    # deg; planets, Moon, bright stars
SUN_ALT_DARK = -18.0     # deg; meteor showers
MIN_ALT = 10.0           # deg
MIN_ALT_MERCURY = 5.0    # deg
MIN_WINDOW_MINUTES = 30
GRID_STEP_MINUTES = 2    # sampling step for visibility windows

# --- Bodies ------------------------------------------------------------------
# Ephemeris keys. Barycentres for Mars/Jupiter/Saturn: DE440s has no planet-centre
# segments for them; the offset is far below anything visible to the eye.
PLANETS = {
    "Mercury": "mercury",
    "Venus": "venus",
    "Mars": "mars barycenter",
    "Jupiter": "jupiter barycenter",
    "Saturn": "saturn barycenter",
}
PLANET_ABBREV = {"Mercury": "Me", "Venus": "Ve", "Mars": "Ma", "Jupiter": "Ju", "Saturn": "Sa"}

# --- Conjunction thresholds (SPEC §4.2) ----------------------------------------
CONJ_MOON_PLANET_DEG = 5.0
CONJ_PLANET_PLANET_DEG = 3.0
CONJ_MOON_STAR_DEG = 2.0
CONJ_SEARCH_HOURS = 12   # look for a visible window within ± this of closest approach

# --- Feed ------------------------------------------------------------------------
FEED_DAYS_BACK = 30
FEED_MONTHS_AHEAD = 15
CALENDAR_NAME = "Sky over San Mateo"
UID_DOMAIN = "astrocal"
