# AstronomyCalendar

An iCalendar feed of naked-eye astronomical events visible from San Mateo, CA. See [SPEC.md](SPEC.md) for the design.

## Status (v0.2)

| Implemented | Not yet |
|---|---|
| Moon phases + supermoon flag | Lunar occultations (§4.3) |
| Equinoxes, solstices, perihelion/aphelion | Venus greatest brilliancy; entering/leaving the evening and morning sky |
| Conjunctions: Moon–planet, planet–planet, Moon–bright star | |
| Oppositions, greatest elongations | |
| Meteor showers with activity profile and expected rates | |
| Lunar eclipses (contacts, local visibility); local solar eclipses | |
| Weekly planet summary (ISO weeks) | |
| GitHub Actions workflow (daily build → Pages) | |

## Setup (macOS)

Requires Python ≥ 3.10 (check with `python3 --version`).

The project folder lives in iCloud Drive (`~/Documents`). iCloud would otherwise sync the virtual environment (thousands of machine-specific files) and the 32 MB ephemeris cache to every Mac. iCloud skips anything whose name ends in `.nosync`, so both live in `.nosync` folders, with symlinks under the usual names:

```bash
cd ~/Documents/Projects/AstronomyCalendar
python3 -m venv .venv.nosync
ln -s .venv.nosync .venv
mkdir -p .cache.nosync
ln -s .cache.nosync .cache
source .venv/bin/activate
pip install -e ".[dev]"
```

Run this once **on each Mac**. The symlinks themselves sync through iCloud, but each Mac's `.nosync` folders stay local. On a Mac where the symlinks have already arrived, skip the two `ln -s` lines.

If you created a plain `.venv` folder earlier, replace it first:

```bash
deactivate 2>/dev/null; rm -rf .venv
```

then run the block above. In VS Code, select `.venv/bin/python` as the interpreter (Command Palette → *Python: Select Interpreter*) and as the notebook kernel.

On first use, Skyfield downloads the JPL ephemeris `de440s.bsp` (~32 MB) into `.cache/`. If that download is impossible, the code falls back to `de421.bsp` from the optional `skyfield-data` package (`pip install skyfield-data`). `$ASTROCAL_EPHEMERIS` can point to any `.bsp` file.

## Usage

```bash
pytest                                              # tests
astrocal                                            # rolling feed → site/san-mateo.ics
astrocal --start 2026-11-30 --end 2027-01-03 --out site/dec.ics
```

The notebook `notebooks/validation_2026-12.ipynb` compares December 2026 against published values. Open it in VS Code with the `.venv` kernel.

## Deployment (GitHub Pages)

One-time setup:

1. Repository: **https://github.com/alvazi2/AstronomyCalendar** (public; free Pages requires a public repo).
2. Push this folder to it:
   ```bash
   git init -b main
   git add .
   git commit -m "Initial commit"
   git remote add origin https://github.com/alvazi2/AstronomyCalendar.git
   git push -u origin main
   ```
3. In the repository: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
4. **Actions → Build feed → Run workflow** (or wait for the push-triggered run).

The feed is then at `https://alvazi2.github.io/AstronomyCalendar/san-mateo.ics` and is rebuilt daily at 10:17 UTC.

## Subscribing in Calendar (macOS)

The most reliable way is the `webcal://` link. Paste it into Safari's address bar:

```
webcal://alvazi2.github.io/AstronomyCalendar/san-mateo.ics
```

Safari hands it to Calendar, which opens the subscription dialog with the URL filled in. There, set:

- **Location: iCloud**, so the calendar syncs to all devices. The location can't be changed later: to change it, unsubscribe and subscribe again. If iCloud isn't offered, enable iCloud calendars under Calendar → Settings → Accounts.
- **Auto-refresh: Every day**, which matches the daily build.

Entering the `https://` URL under **File → New Calendar Subscription…** also works. Right after the first Pages deployment it can fail with "couldn't connect" for a few minutes, until the site is live.

## Layout

```
src/astrocal/
  config.py        site, thresholds
  ephem.py         ephemeris, observer, star catalogue
  visibility.py    2-min time grid, nights, visible windows
  weekly.py        weekly planet summary
  events/          moon, seasons, planets, conjunctions, meteors, eclipses
  model.py, ics.py Event model → VCALENDAR
  main.py          CLI
data/bright_stars.yaml, meteor_showers.yaml
notebooks/  tests/  .github/workflows/build.yml
```
