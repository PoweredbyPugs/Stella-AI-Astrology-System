"""The Octave page's engine on Stella's clock: periods, resolve, figures, line figures, element relation.

Run: .venv/bin/python -m pytest tests/test_octave_engine.py
"""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import octave_engine as E  # noqa: E402

NATAL = "1986-05-01"
AT = datetime(2026, 11, 11, 12, 22)      # America/New_York


def test_stack_matches_the_page():
    p = E.period_at("hour", AT, E.natal_of(NATAL)["year"])
    assert [p.gstack[L] for L in E.LEVELS] == [8, 5, 1, 1, 8, 4, 8]
    assert [p.pstack[L] for L in E.LEVELS] == [2, 5, 9, 9, 2, 6, 2]


def test_natal_triple():
    n = E.natal_of(NATAL)
    assert (n["year"], n["month"], n["pm"]) == (5, 9, 1)   # 1986 → 5 (ki(2027 − 1986)); the spec's "1986 → 6" is a slip, the stack 2.5.9.9.2.6.2 only holds with 5


def test_resolve_five_inherits_and_all_five_is_no_figure():
    r = E.resolve({"great_age": 8, "ki_age": 5, "great_year": 5}, "great_year")
    assert (r.source, r.inherited, r.element) == (8, "great_age", "Earth")
    r5 = E.resolve({"great_age": 5, "ki_age": 5}, "ki_age")
    assert r5.lines is None and E.figure({"great_age": 5, "ki_age": 5}, "ki_age") is None


def test_month_figure_9_nov_2026():
    # natal 5 (the brief's 6 is the same "1986 → 6" slip; natal 6 gives Zhen over Kan = 40)
    p = E.period_at("month", datetime(2026, 11, 9, 12), E.natal_of(NATAL)["year"])
    assert p.fig.n == 36 and p.fig.name == "Darkening of the Light"


def test_line_figures_fixed_where_no_five():
    R = lambda k: E.resolve({"year": k}, "year")  # noqa: E731
    assert E.line_figure(R(1), R(4))["fig"].n == 59
    assert E.line_figure(R(4), R(2))["fig"].n == 46
    assert E.line_figure(R(2), R(8))["fig"].n == 23
    assert E.line_figure(R(7), R(1))["fig"].n == 60
    assert E.line_figure(R(8), R(1))["moving"] == [5, 6]       # Gen → Kan: 39 against 52


def test_triforce():
    assert (E.triforce(3).n, E.triforce(6).n, E.triforce(9).n, E.triforce(4)) == (51, 1, 30, None)


def test_relation_cycles():
    assert E.relation("Water", "Water") == "resonates"
    assert E.relation("Water", "Wood") == "feeds"
    assert E.relation("Water", "Metal") == "fed_by"
    assert E.relation("Water", "Fire") == "controls"
    assert E.relation("Water", "Earth") == "controlled_by"
    assert E.relation("Earth", "Fire") == "fed_by" and E.relation("Wood", "Earth") == "controls"
    assert E.relation(None, "Earth") is None


def test_period_outside_ephemeris_raises():
    with pytest.raises(ValueError, match="outside the ephemeris") as ei:
        E.period("year", -3000, None)
    assert "year -3000" in str(ei.value)


def test_great_age_period_has_no_end_inside_the_ephemeris():
    p = E.period_at("great_age", AT, 5)
    assert p.number == 2 and p.start.year == 2010
    assert p.end is None and p.fig is None


def test_native_figure_and_ji_9_nov_2026():
    n = E.natal_of("1986-05-01")
    m = E.period_at("month", datetime(2026, 11, 9, 12), n["year"])
    nat = E.native_figure(m, n["month"])
    assert (m.fig.n, nat.n, E.ji_lines(m, n["month"])) == (36, 11, [2])
    d = E.period_at("day", datetime(2026, 11, 9, 12), n["year"])
    # the day is read against the month's ba, 36 (23 Nov 2026), not its own 20
    assert (d.fig.n, E.native_figure(d, n["month"]).n, E.ji_lines(d, n["month"])) == (20, 53, [1, 5, 6])


def _ji(day, level="day", hour=12):
    n = E.natal_of("1986-05-01")
    p = E.period_at(level, datetime(2026, 11, day, hour), n["year"])
    return p, E.ji(p, n["month"])


def test_ji_against_the_container_23_and_24_nov_2026():
    _, j = _ji(23)                       # principal 9 over inner 4: 50 against the month's 36
    assert (j["native"].n, j["against"].n, j["of"], j["from"], j["container"], j["lines"]) == (50, 36, "month", "month", True, [1, 2, 4, 6])
    _, k = _ji(24)                       # principal 1 over inner 5, which takes the inner month 6: 5
    assert (k["native"].n, k["native"].lo.source, k["against"].n, k["lines"]) == (5, 6, 36, [2, 5])
    m = E.period_at("month", datetime(2026, 11, 9, 12), 5)
    jm = E.ji(m, 9)                      # the month keeps its own ba
    assert (jm["container"], jm["of"], jm["native"].n, jm["against"].n, jm["lines"]) == (False, "month", 11, 36, [2])


def test_nine_pairings_and_what_is_read_by_the_count():
    by = {}
    for day in range(19, 28):
        p, j = _ji(day)
        by[p.number] = (j, E.ji_reading(j))
    assert {k: v[0]["native"].n for k, v in by.items()} == {1: 5, 2: 11, 3: 54, 4: 53, 5: 36, 6: 6, 7: 45, 8: 27, 9: 50}
    assert {k: v[1]["count"] for k, v in by.items()} == {1: 2, 2: 1, 3: 3, 4: 3, 5: 0, 6: 6, 7: 4, 8: 2, 9: 4}
    shape = lambda r: [(pt["which"], pt["fig"].n, pt["lines"], pt["whole"]) for pt in r["parts"]]
    assert shape(by[9][1]) == [("native", 50, [3, 5], False)] and by[9][1]["governs"] == 3
    assert shape(by[1][1]) == [("against", 36, [2, 5], False)] and by[1][1]["governs"] == 5
    assert shape(by[5][1]) == [("against", 36, [], True)]
    assert shape(by[3][1]) == [("against", 36, [], True), ("native", 54, [], True)]
    assert shape(by[6][1]) == [("native", 6, [], True)]
    assert E.ji_reading(None) is None


def test_the_hour_reads_against_the_days_ba():
    _, j = _ji(23, "hour")
    assert (j["of"], j["from"], j["against"].n) == ("day", "day", 35)


def test_mirrored_and_polarity():
    f = E.hex_of(9, 4)
    assert (f.n, E.mirrored(f).n, E.polarity(f).n) == (50, 49, 3)
    assert E.hex_from_lines(E.lines_of(36)).n == 36
    for n in range(1, 65):
        g = E.hex_from_lines(E.lines_of(n))
        assert E.mirrored(E.mirrored(g)).n == n and E.polarity(E.polarity(g)).n == n


def test_native_figure_global_profile_has_no_ji():
    m = E.period_at("month", datetime(2026, 11, 9, 12), None)
    assert E.native_figure(m, 9) is None
    assert E.ji_lines(m, 9) == []


def test_shi_is_the_next_period():
    n = E.natal_of("1986-05-01")
    m = E.period_at("month", datetime(2026, 11, 9, 12), n["year"])
    nxt = E.period("month", m.idx + 1, n["year"])
    s = E.shi(m)
    assert s["to"] == nxt.number and s["fig"] == nxt.fig
    assert s["lines"] == E.moving(m.fig.lines, nxt.fig.lines)
    assert s["start"] == nxt.start and s["end"] == nxt.end


def test_palace_2026_global_1():
    pal = E.palace(1, 9)
    assert pal["five_yellow"] == 9 and pal["broken"] == 1
    assert pal["own"] == 9 and pal["opposite"] == 1 and pal["coincides"] is True
    assert [c["n"] for c in pal["cells"]] == [9, 5, 7, 8, 1, 3, 4, 6, 2]
    assert pal["cells"][4]["star"] == "White Water" and pal["cells"][4]["dir"] == "center"


def test_palace_month_global_8_and_center_five():
    pal = E.palace(8, 2)
    assert pal["five_yellow"] == 2 and pal["broken"] == 8 and pal["coincides"] is True
    assert all(c["n"] == E.ki(c["home"] + 3) for c in pal["cells"])
    assert E.palace(1, None)["own"] is None
    c = E.palace(5, None); assert c["five_yellow"] == 5 and c["broken"] is None


def test_shi_past_the_ephemeris_keeps_the_next_number():
    p = E.period_at("great_age", AT, 5)
    s = E.shi(p)
    assert s["to"] == 3 and s["fig"] is None and s["lines"] == [] and s["start"] == p.end and s["end"] is None
