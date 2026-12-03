"""Meteor and eclipse tests.

References: IMO 2027 calendar (Quadrantid peak 2027-01-04 03:25 UTC);
Espenak / Wikipedia contacts for the penumbral lunar eclipse of 2027 Feb 20
(P1 21:12:20, P4 01:13:19 UTC); NASA LEdecade: 2028 Jan 12 partial, 56 min.
"""

from datetime import date, datetime, timezone

import pytest

from astrocal.ephem import Sky
from astrocal.events.eclipses import (_disk_overlap_fraction, _lunar_contacts,
                                      lunar_eclipse_events, solar_eclipse_events)
from astrocal.events.meteors import load_showers, peak_times
from skyfield import eclipselib


@pytest.fixture(scope="module")
def sky():
    return Sky()


def _utc(*a):
    return datetime(*a, tzinfo=timezone.utc)


def test_quadrantid_peak_time(sky):
    qua = [s for s in load_showers() if s.code == "QUA"][0]
    ts = sky.ts
    (tp,) = peak_times(sky, qua.lambda_sun, ts.utc(2026, 12, 1), ts.utc(2027, 2, 1))
    assert abs((tp.utc_datetime() - _utc(2027, 1, 4, 3, 25)).total_seconds()) <= 180


def test_activity_profile(sky):
    gem = [s for s in load_showers() if s.code == "GEM"][0]
    assert gem.zhr_at(gem.lambda_sun) == pytest.approx(gem.zhr)
    # asymmetric: falls faster after the peak
    assert gem.zhr_at(gem.lambda_sun + 1) < gem.zhr_at(gem.lambda_sun - 1)


def test_lunar_contacts_feb_2027(sky):
    ts = sky.ts
    t, y, det = eclipselib.lunar_eclipses(ts.utc(2027, 2, 15), ts.utc(2027, 2, 25), sky.eph)
    c = _lunar_contacts(sky, t[0], det, 0)
    assert abs((c["P1"].utc_datetime() - _utc(2027, 2, 20, 21, 12, 20)).total_seconds()) <= 30
    assert abs((c["P4"].utc_datetime() - _utc(2027, 2, 21, 1, 13, 19)).total_seconds()) <= 30


def test_lunar_event_visibility(sky):
    ts = sky.ts
    evs = {e.uid: e for e in lunar_eclipse_events(sky, ts.utc(2027, 1, 1), ts.utc(2028, 3, 1))}
    # 2027 Feb 20: over before moonrise in California -> no event
    assert not any(u.startswith("eclipse-lunar-202702") for u in evs)
    # 2028 Jan 12 partial: visible, partial phase ≈ 56 min
    e = evs["eclipse-lunar-20280112"]
    minutes = (e.end - e.start).total_seconds() / 60
    assert 54 <= minutes <= 58


def test_overlap_fraction_limits():
    assert _disk_overlap_fraction(1.0, 1.0, 2.5) == 0.0
    assert _disk_overlap_fraction(1.0, 1.05, 0.0) == 1.0
    assert _disk_overlap_fraction(1.0, 0.9, 0.0) == pytest.approx(0.81)
    assert 0 < _disk_overlap_fraction(1.0, 1.0, 1.0) < 0.5


def test_solar_eclipse_2029(sky):
    ts = sky.ts
    evs = solar_eclipse_events(sky, ts.utc(2029, 1, 1), ts.utc(2029, 2, 1))
    assert len(evs) == 1 and "Partial" in evs[0].summary
