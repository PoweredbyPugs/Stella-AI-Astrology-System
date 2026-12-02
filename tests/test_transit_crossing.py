"""An "exact" transit is a crossing: the transiting body stands on the aspect point.

The old scan accepted the edge of its search window whenever that edge was within 0.5°,
so it reported the orb at a sampled hour as the perfection (exact_orb 0.0965 and the like).

Run: .venv/bin/python -m pytest tests/test_transit_crossing.py
"""
import sys
from pathlib import Path

import pytest
import swisseph as swe

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ephemeris as eph  # noqa: E402

JD_2026_11_24 = swe.julday(2026, 11, 24, 5.0)
TOLERANCE = 1e-6  # degrees


def residual(jd, body, target):
    return abs(eph._signed_diff(eph._get_lon(jd, body), target))


@pytest.mark.parametrize("offset", [0.0965, -0.0965, 5.0, -5.0])
def test_crossing_lands_on_the_target(offset):
    """Retrograde Saturn a tenth of a degree off the point is not yet exact."""
    target = (eph._get_lon(JD_2026_11_24, swe.SATURN) + offset) % 360
    found = eph._find_crossings(swe.SATURN, [target], JD_2026_11_24, JD_2026_11_24 + 11000, 1.0,
                                first_only=True)
    assert len(found) == 1
    jd, hit = found[0]
    assert hit == target
    assert jd > JD_2026_11_24
    assert residual(jd, swe.SATURN, target) < TOLERANCE


def test_crossings_come_in_time_order_and_all_land():
    target = 100.0
    found = eph._find_crossings(swe.MOON, [target, 280.0], JD_2026_11_24, JD_2026_11_24 + 60, 0.5)
    assert len(found) >= 4  # two points, two lunar months
    assert [jd for jd, _ in found] == sorted(jd for jd, _ in found)
    for jd, hit in found:
        assert residual(jd, swe.MOON, hit) < TOLERANCE


def test_both_crossings_around_a_station_inside_one_step():
    """A planet that turns within a step crosses the point twice; neither may be lost."""
    # Find a Mercury station after the start date.
    jd = JD_2026_11_24
    prev = eph._get_lon_speed(jd, swe.MERCURY)[1]
    while True:
        jd += 0.25
        speed = eph._get_lon_speed(jd, swe.MERCURY)[1]
        if (prev > 0) != (speed > 0):
            break
        prev = speed
    lo, hi = jd - 0.25, jd
    for _ in range(50):
        mid = (lo + hi) / 2
        if (eph._get_lon_speed(mid, swe.MERCURY)[1] > 0) == (prev > 0):
            lo = mid
        else:
            hi = mid
    station = (lo + hi) / 2
    target = eph._get_lon(station - 0.2, swe.MERCURY)

    found = eph._find_crossings(swe.MERCURY, [target], station - 0.5, station + 0.5, 1.0)
    assert len(found) == 2
    assert found[0][0] < station < found[1][0]
    for jd, hit in found:
        assert residual(jd, swe.MERCURY, hit) < TOLERANCE


def _chart():
    lons = {"Sun": 41.3, "Moon": 203.9, "Mercury": 25.1, "Venus": 87.6,
            "Mars": 311.2, "Jupiter": 149.5, "Saturn": 248.2794}
    return {"planets": [{"name": n, "longitude": lon} for n, lon in lons.items()]}


@pytest.mark.parametrize("transit_planet", ["Moon", "Sun", "Mercury", "Mars", "Saturn"])
@pytest.mark.parametrize("aspect", list(eph.ASPECTS))
def test_transit_timing_exact_is_a_crossing(monkeypatch, transit_planet, aspect):
    monkeypatch.setattr(eph, "_load_chart", lambda name: _chart())
    for natal_planet in ("Sun", "Moon", "Saturn"):
        r = eph.transit_timing("x", transit_planet, natal_planet, aspect)
        assert "error" not in r, r
        assert r["exact_orb"] < 1e-4, r
        assert r["enter_orb"] < r["exact"] < r["leave_orb"]


def test_search_next_transit_reports_only_crossings(monkeypatch):
    monkeypatch.setattr(eph, "_load_chart", lambda name: _chart())
    results = eph.search_next_transit("x", days=45)
    assert results
    assert [r["exact_date"] for r in results] == sorted(r["exact_date"] for r in results)
    for r in results:
        assert r["orb"] < 1e-4, r
    keys = [(r["transit_planet"], r["natal_planet"], r["aspect"], r["exact_date"]) for r in results]
    assert len(keys) == len(set(keys))


def test_transit_names_are_case_insensitive(monkeypatch):
    """The tool docs give aspects in lowercase; the tables are capitalized."""
    monkeypatch.setattr(eph, "_load_chart", lambda name: _chart())
    want = eph.transit_timing("x", "Mars", "Sun", "Square")
    got = eph.transit_timing("x", "mars", "sun", "square")
    assert got["exact"] == want["exact"]
    found = eph.search_next_transit("x", "moon", "sun", "square", days=30)
    assert found and len(found) == len(eph.search_next_transit("x", "Moon", "Sun", "Square", days=30))
    with pytest.raises(ValueError, match="unknown aspect"):
        eph.transit_timing("x", "Mars", "Sun", "quintile")
