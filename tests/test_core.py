"""Core tests. Reference values: moongiant.com (phases), RMG (solstice), EarthSky (perihelion)."""

from datetime import date, datetime, timezone

import pytest
from icalendar import Calendar

from astrocal.ephem import Sky
from astrocal.events.moon import moon_phase_events
from astrocal.events.seasons import season_events
from astrocal.ics import build_calendar
from astrocal.main import build_events
from astrocal.visibility import Grid


@pytest.fixture(scope="module")
def sky():
    return Sky()


@pytest.fixture(scope="module")
def dec_events(sky):
    return build_events(sky, date(2026, 11, 30), date(2027, 1, 3))


def _utc(*a):
    return datetime(*a, tzinfo=timezone.utc)


MOON_REF = {  # UTC, December 2026
    "moon-lastquarter-20261201": _utc(2026, 12, 1, 6, 8),
    "moon-newmoon-20261209": _utc(2026, 12, 9, 0, 51),
    "moon-firstquarter-20261217": _utc(2026, 12, 17, 5, 42),
    "moon-fullmoon-20261224": _utc(2026, 12, 24, 1, 28),
    "moon-lastquarter-20261230": _utc(2026, 12, 30, 18, 59),
}


def test_moon_phases_within_one_minute(sky):
    ts = sky.ts
    evs = {e.uid: e for e in moon_phase_events(sky, ts.utc(2026, 11, 30), ts.utc(2027, 1, 1))}
    for uid, ref in MOON_REF.items():
        assert uid in evs, uid
        assert abs((evs[uid].start - ref).total_seconds()) <= 60, (uid, evs[uid].start)


def test_solstice_and_perihelion(sky):
    ts = sky.ts
    evs = {e.uid: e for e in season_events(sky, ts.utc(2026, 12, 1), ts.utc(2027, 1, 10))}
    sol = evs["season-december-solstice-20261221"].start
    assert abs((sol - _utc(2026, 12, 21, 20, 50)).total_seconds()) <= 60
    per = evs["earth-perihelion-20270103"].start
    assert abs((per - _utc(2027, 1, 3, 2, 33)).total_seconds()) <= 120


def test_supermoon_flag(dec_events):
    full = [e for e in dec_events if e.uid == "moon-fullmoon-20261224"][0]
    assert "supermoon" in full.summary


def test_uids_unique_and_stable(sky, dec_events):
    uids = [e.uid for e in dec_events]
    assert len(uids) == len(set(uids))
    again = build_events(sky, date(2026, 11, 30), date(2027, 1, 3))
    assert sorted(uids) == sorted(e.uid for e in again)


def test_weekly_entries_are_iso_mondays(dec_events):
    weekly = [e for e in dec_events if e.uid.startswith("planets-")]
    assert weekly
    for e in weekly:
        assert e.all_day and e.start.weekday() == 0
        y, w, _ = e.start.isocalendar()
        assert e.uid == f"planets-{y}-W{w:02d}"


def test_ics_roundtrip(dec_events):
    raw = build_calendar(dec_events).to_ical()
    cal = Calendar.from_ical(raw)
    vevents = list(cal.walk("VEVENT"))
    assert len(vevents) == len(dec_events)
    for v in vevents:
        assert str(v["UID"]).endswith("@astrocal")
        start = v["DTSTART"].dt
        if isinstance(start, datetime):
            assert start.tzinfo is not None and start.utcoffset().total_seconds() == 0


def test_nights_have_dusk_and_dawn(sky):
    g = Grid(sky, date(2026, 12, 1), date(2026, 12, 3))
    for n in g.nights:
        assert n.dusk is not None and n.dawn is not None
        assert n.i0 < n.dusk < n.midnight < n.dawn < n.i1


def test_pleiades_wider_threshold(sky, dec_events):
    assert sky.stars["Pleiades"][2] == 3.0
    assert sky.stars["Regulus"][2] is None
    assert any(e.uid == "conj-moon-pleiades-20261221" for e in dec_events)
