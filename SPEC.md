# Astronomy Calendar — Specification (v0.3)

*Status: v0.3, all deterministic event types except occultations implemented, 2026-12-03*

## 1. Goal

A subscribable iCalendar feed of naked-eye astronomical events, filtered to what is actually visible from San Mateo, CA. The feed shows up in Apple Calendar on all devices via an iCloud subscription.

## 2. Scope decisions

| Topic | Decision |
|---|---|
| Location | San Mateo only for now (city centre ≈ 37.563° N, 122.326° W, ~10 m). Multi-location is a later extension: one feed per location. |
| Observer | Naked eye only. No telescope-only events (Jupiter moon phenomena, faint occultations, variable stars). |
| Planets | Mercury, Venus, Mars, Jupiter, Saturn. Uranus/Neptune excluded (not naked-eye from a suburban sky). |
| Delivery | Static `.ics` feed generated daily by GitHub Actions and served via GitHub Pages. |
| Week convention | ISO 8601: weeks start Monday, labelled `YYYY-Www`. |
| Feed horizon | Today − 30 days … today + 15 months (rolling). |
| Not in the feed | ISS and other satellite passes; comets; weather/clouds; "what's up tonight". |
| Later phase | Separate nightly digest (weather + tonight's sky). |

## 3. Shared definitions

- **Dark enough (bright objects):** Sun altitude $h_\odot \le -6°$ (civil twilight over). Used for planets, the Moon and bright stars.
- **Dark sky (faint phenomena):** $h_\odot \le -18°$. Used for meteor showers.
- **Altitude threshold:** object altitude $h \ge 10°$; Mercury $h \ge 5°$. Altitudes include standard refraction.
- **Visible window:** the continuous interval in which both conditions hold. An object counts as **visible** on a night if the window is at least 30 min long.
- **Night:** local noon to the following local noon (America/Los_Angeles), so an evening and the following morning belong to the same night.
- **Topocentric** positions throughout, which matters for the Moon (parallax up to ~1°).

## 4. Event types

### 4.1 Moon
- **Phases:** instants of new moon, first quarter, full moon and last quarter. Zero-duration events.
- **Supermoon flag** (optional): full moon within 24 h of perigee, noted in the description.

### 4.2 Conjunctions and close approaches
- **Moon–planet:** minimum topocentric separation < 5°.
- **Planet–planet:** minimum separation < 3°.
- **Moon–bright star:** Aldebaran, Regulus, Spica, Antares, Pollux: separation < 2°. **Pleiades:** < 3°, because the cluster spans ~1° (per-object override `conj_threshold_deg` in `data/bright_stars.yaml`).
- An event is emitted **only if a visible window exists** for both bodies near the time of closest approach (±12 h). The event spans that window, and the description gives the separation at the best moment.

### 4.3 Lunar occultations
- Occultations of planets and of the bright stars in 4.2, with the Moon at $h \ge 5°$ and $h_\odot \le -6°$.
- Disappearance and reappearance times plus position angle (bright/dark limb).
- Caveat: contact times depend on exact observer position at the level of seconds to minutes.

### 4.4 Planet transitions
- **Opposition** (Mars, Jupiter, Saturn), with magnitude.
- **Greatest elongation** (Mercury, Venus), east = evening, west = morning.
- **Venus greatest brilliancy.**
- **Enters / leaves evening or morning sky:** derived from changes in the weekly visibility classification (§5), so the two are consistent by construction.

### 4.5 Eclipses
- **Lunar:** Skyfield `eclipselib` finds the eclipses, their type, magnitudes and shadow radii. Contacts come from the geocentric distance $d$ of the Moon from the shadow axis: P1/P4 at $d = R_{\mathrm{pen}} + r_{\mathrm{moon}}$, U1/U4 at $d = R_{\mathrm{umb}} + r_{\mathrm{moon}}$, U2/U3 at $d = R_{\mathrm{umb}} - r_{\mathrm{moon}}$. Each contact is flagged as Moon up or Moon below the horizon. Emitted if the Moon is up during U1–U4 (partial/total), or within ±30 min of greatest eclipse (penumbral, penumbral magnitude ≥ 0.7).
- **Solar:** local circumstances from topocentric positions: C1–C4, magnitude $(R + r - s)/(2R)$, obscuration (overlap area / solar disk), Sun altitude at each contact. Emitted if the Sun is up at some time between C1 and C4.
- The description includes the reminder to use certified solar filters.

### 4.6 Meteor showers
- Major showers (IMO working list): Quadrantids, Lyrids, η-Aquariids, Southern δ-Aquariids, Perseids, Orionids, Leonids, Geminids. Parameters in `data/meteor_showers.yaml`.
- **Peak time:** the instant the Sun's geocentric astrometric ecliptic longitude (J2000.0) equals the IMO $\lambda_{\max}$. Because the peak is computed each year, the data file needs no yearly update unless the IMO revises a value.
- **Expected hourly rate:**

$$
\mathrm{HR} = \mathrm{ZHR}(\lambda_\odot)\cdot \sin h_R \cdot r^{-(6.5 - \mathrm{LM})} \qquad (1)
$$

  with population index $r$. The limiting magnitude is $\mathrm{LM} = 5.0 - 1.5\,k$ while the Moon is up ($k$ = illuminated fraction), otherwise 5.0. This Moon term is a rough heuristic.
- **Activity profile** used for ZHR in eq. (1), with approximate slopes $B$ after Jenniskens (1994), possibly asymmetric:

$$
\mathrm{ZHR}(\lambda_\odot) = \mathrm{ZHR}_{\max}\cdot 10^{-B\,|\lambda_\odot - \lambda_{\max}|} \qquad (2)
$$

- **Peak night:** among the nights within ±2 days of the peak, the one whose window (Sun ≤ −18°, radiant ≥ 20°, ≥ 30 min) reaches the highest HR. The event spans that window and reports the best time, HR, and the Moon.
- Consequence for San Mateo: the η-Aquariids never qualify, because their radiant does not reach 20° before astronomical dawn.

### 4.7 Seasons and Earth orbit
- Equinoxes, solstices, perihelion, aphelion. Zero-duration events.

## 5. Weekly planet summary

One all-day event every Monday (`DATE` value, not a timed event).

- **UID:** `planets-YYYY-Www@astrocal`
- **Title:** compact, visible planets only, ordered by distance from the Sun, e.g.
  `🪐 Ve −4.3 · Ma 0.9 · Ju −2.6 · Sa 1.1`
- **Description:** one plain-text line per planet (Apple Calendar renders no HTML or tables). Values are for Thursday of that ISO week (mid-week):

```
Venus    evening   −4.3  sets 19:05, 18° WSW at dusk   Sagittarius
Jupiter  all night −2.6  highest 00:10, 72° S          Gemini   brightening
Mercury  not visible (superior conjunction Jan 21)
```

- **Classification** for each planet from its visible windows over the 7 nights:
  - *evening*: window starts at dusk, ends before dawn
  - *morning*: window starts after dusk, ends at dawn
  - *all night*: window spans dusk to dawn
  - *not visible*: no night with a window ≥ 30 min
- **Magnitude:** Skyfield `planetary_magnitude` (Mallama & Hilton 2018, includes Saturn's ring geometry). Show the Mon→Sun range if the change exceeds 0.1 mag; add a "brightening/fading" tag.
- **Constellation:** IAU boundaries via Skyfield `load_constellation_map`.

## 6. iCalendar conventions

- RFC 5545, generated with the Python `icalendar` package. No hand-written serialisation.
- All timed events in **UTC (`…Z`)**. All-day events use `VALUE=DATE`.
- **Deterministic UIDs** from event type + bodies + date, e.g. `conj-moon-jupiter-20270115@astrocal`, so a recomputation updates events in place.
- Calendar properties: `X-WR-CALNAME:Sky over San Mateo`, `X-WR-TIMEZONE:America/Los_Angeles`, `REFRESH-INTERVAL;VALUE=DURATION:P1D`, `X-PUBLISHED-TTL:P1D`.
- `CATEGORIES` per event type (Moon, Conjunction, Occultation, Planet, Eclipse, Meteors, Season, Weekly) so they can be filtered later.
- No `VALARM` at first (Apple Calendar strips alarms from subscriptions by default).

## 7. Technical design

### 7.1 Stack
- Python ≥ 3.12, Skyfield, JPL **DE440s** ephemeris (1849–2150, ~32 MB), numpy, `icalendar`, PyYAML.
- Development in VS Code. Jupyter notebook for validation and exploration.

### 7.2 Repository layout

```
astronomy-calendar/
├── pyproject.toml
├── src/astrocal/
│   ├── config.py          # location, thresholds, horizon
│   ├── ephem.py           # loads ephemeris, observer, timescale
│   ├── visibility.py      # visible-window computation (§3)
│   ├── events/
│   │   ├── moon.py
│   │   ├── conjunctions.py
│   │   ├── occultations.py
│   │   ├── planets.py     # transitions (§4.4)
│   │   ├── eclipses.py
│   │   ├── meteors.py
│   │   └── seasons.py
│   ├── weekly.py          # planet summary (§5)
│   ├── ics.py             # Event model → VCALENDAR
│   └── main.py            # CLI: build feed → site/san-mateo.ics
├── data/
│   ├── meteor_showers.yaml
│   └── bright_stars.yaml
├── notebooks/validation.ipynb
├── tests/
└── .github/workflows/build.yml
```

### 7.3 Pipeline
- GitHub Actions workflow on `schedule` (daily, ~10:00 UTC) and `workflow_dispatch`.
- The ephemeris file is cached with `actions/cache`. In CI there is no fallback ephemeris: if DE440s can't be loaded, the build fails rather than silently degrading.
- Altitudes are computed in chunks of 20k samples. A full 15-month grid computed in one call needs > 6 GB, which is near the runner limit. A full build takes about 3 min.
- The feed is published with `actions/upload-pages-artifact` + `actions/deploy-pages`, not committed to the repo, to avoid daily commit noise.
- The feed URL becomes `https://alvazi2.github.io/AstronomyCalendar/san-mateo.ics` (repo `alvazi2/AstronomyCalendar`).
- Free GitHub Pages requires a public repo. The coordinates are the city centre, so this is not a privacy issue.

### 7.4 Subscription
In Calendar on the Mac: File → New Calendar Subscription → feed URL, with location **iCloud** (syncs to all devices) and auto-refresh daily.

## 8. Validation

- Compute one month for San Mateo in the notebook and compare against independent sources: USNO / timeanddate.com for moon phases, rise/set and seasons; published almanac values for conjunctions and elongations; NASA eclipse pages for eclipse circumstances.
- Target agreement: ≤ 1 min for instants, ≤ 0.1° for separations, ≤ 0.1 mag for planet magnitudes. The 1-min target does not apply to flat extrema (greatest elongation, opposition, perihelion), where the instant itself is ill-defined.
- Results (notebook `validation_2026-12.ipynb`): moon phases ≤ 51 s; solstice 14 s; perihelion 7 s; Quadrantid 2027 peak 1 min; lunar eclipse contacts (2027 Feb 20) ≤ 12 s; 2028 Jan 12 partial phase 55.7 min vs NASA 56 min.
- Unit tests for the visible-window logic, UID stability and ICS validity.

## 9. Decisions log

- 2026-12-03: No ISS/satellite passes. The feed stays fully deterministic, with no external data fetches.
- 2026-12-03: No comets, not even manual entries.
- 2026-12-03: Moon–bright-star list confirmed: Aldebaran, Regulus, Spica, Antares, Pollux + Pleiades.
- 2026-12-03: Nightly digest deferred to a later phase.
- 2026-12-03: ISO weeks (Monday start) for the weekly planet summary.
- 2026-12-03: Moon–Pleiades threshold raised to 3° (cluster extent ~1°). Other thresholds stay until a full year of output has been reviewed.
- 2026-12-03: Meteor rates use the activity profile eq. (2). Without it, sharp showers (Quadrantids) are overestimated badly when the peak falls in daylight.
