"""Build the feed: `astrocal [--start YYYY-MM-DD] [--end YYYY-MM-DD] [--out PATH]`."""

from __future__ import annotations

import argparse
import time
from datetime import date, timedelta
from pathlib import Path

from .config import FEED_DAYS_BACK, FEED_MONTHS_AHEAD, SAN_MATEO
from .ephem import REPO_ROOT, Sky
from .events.conjunctions import conjunction_events
from .events.eclipses import lunar_eclipse_events, solar_eclipse_events
from .events.meteors import meteor_events
from .events.moon import moon_phase_events
from .events.planets import elongation_events, opposition_events
from .events.seasons import season_events
from .ics import build_calendar
from .model import Event
from .visibility import Grid
from .weekly import iso_mondays, weekly_summary


def build_events(sky: Sky, first_night: date, last_night: date, verbose: bool = False) -> list[Event]:
    def log(msg):
        if verbose:
            print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

    log(f"grid {first_night} … {last_night}")
    grid = Grid(sky, first_night, last_night)
    t0, t1 = grid.t[0], grid.t[-1]

    events: list[Event] = []
    log("moon phases"); events += moon_phase_events(sky, t0, t1)
    log("seasons"); events += season_events(sky, t0, t1)
    log("planet transitions"); events += opposition_events(sky, t0, t1) + elongation_events(sky, t0, t1)
    log("conjunctions"); events += conjunction_events(sky, grid)
    log("meteor showers"); events += meteor_events(sky, grid)
    log("eclipses"); events += lunar_eclipse_events(sky, t0, t1) + solar_eclipse_events(sky, t0, t1)
    log("weekly summaries")
    for monday in iso_mondays(first_night, last_night):
        res = weekly_summary(sky, grid, monday)
        if res:
            events.append(res[0])
    log(f"{len(events)} events")
    return events


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    today = date.today()
    ap.add_argument("--start", type=date.fromisoformat, default=today - timedelta(days=FEED_DAYS_BACK))
    ap.add_argument("--end", type=date.fromisoformat,
                    default=today + timedelta(days=int(FEED_MONTHS_AHEAD * 30.44)))
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "site" / f"{SAN_MATEO.slug}.ics")
    ap.add_argument("-q", "--quiet", action="store_true")
    args = ap.parse_args(argv)

    sky = Sky(SAN_MATEO)
    events = build_events(sky, args.start, args.end, verbose=not args.quiet)
    cal = build_calendar(events, tz=sky.site.tz)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(cal.to_ical())
    print(f"wrote {args.out} ({len(events)} events)")


if __name__ == "__main__":
    main()
