"""The life sheet, day sheet, event placing, past transits, patterns, journals and memory corrections.

Run: .venv/bin/python -m pytest tests/test_life_tools.py
Charts used (darwin, lincoln, victoria) are public figures and are committed.
"""
import asyncio
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ephemeris  # noqa: E402
import journals  # noqa: E402
import patterns  # noqa: E402
import sheets  # noqa: E402
import stella_server  # noqa: E402

run = asyncio.run


def _year(name, year):
    return sheets.life_sheet(name, str(year), str(year))["rows"][0]


# The worked double-lit cases: (life, year, figure, planet, hexagram, why it is a time lord)
@pytest.mark.parametrize("name,year,fig,planet,hexagram,role", [
    ("darwin", 1848, 22, "Jupiter", "natal 22.6", "profection lord"),
    ("darwin", 1856, 47, "Mars", "prenatal 47.2", "profection lord"),
    ("lincoln", 1865, 47, "Mars", "prenatal 47.2", "rules Spirit level 2 Aries"),
    ("victoria", 1861, 36, "Pluto", "natal 36.6", "in Fortune level 2 Pisces"),
])
def test_double_lit_cases(name, year, fig, planet, hexagram, role):
    row = _year(name, year)
    assert row["figure"]["n"] == fig
    hit = [d for d in row["double_lit"] if d["planet"] == planet and d["hexagram"] == hexagram]
    assert hit and any(r.startswith(role) for r in hit[0]["as"])


def test_same_figure_is_not_double_lit_without_the_time_lord():
    row = _year("lincoln", 1848)   # Darwin's figure that year, but Jupiter is not Lincoln's time lord
    assert row["figure"]["n"] == 22 and row["double_lit"] == []


def test_life_sheet_rows_and_a_borrowed_five():
    sheet = sheets.life_sheet("darwin", "1809", "1882")
    rows = sheet["rows"]
    assert [r["period"] for r in rows] == list(range(1809, 1883))
    assert sheet["natal"] == {"principal": 2, "inner": 2}
    first = rows[0]   # a 5 year: the upper trigram comes from the great year
    assert first["number"] == 5 and first["figure"]["five_borrowed_from"] == {"upper": "great_year"}
    y1848 = rows[39]
    assert [p["lord"] for p in y1848["profection"]] == ["Saturn", "Jupiter"] and y1848["profection"][1]["from"] == "1848-02-12"
    assert any(s.startswith("spirit L1 Capricorn (Saturn)") and s.endswith("Major Peak") for s in y1848["releasing"])


def test_life_sheet_months_and_limits():
    m = sheets.life_sheet("darwin", "1848-02-10", "1848-12-30", "month")
    assert len(m["rows"]) == 11 and "double_lit" not in m["rows"][0]
    with pytest.raises(ValueError):
        sheets.life_sheet("darwin", "1700", "1900")
    with pytest.raises(ValueError):
        sheets.life_sheet("darwin", "1850", "1840")


def test_day_sheet():
    d = sheets.day_sheet("darwin", "1848-11-01", "1848-11-20")
    rows = d["rows"]
    assert len(rows) == 20 and rows[0]["date"] == "1848-11-01"
    r = rows[12]
    assert r["date"] == "1848-11-13" and r["principal"]["number"] == 5
    assert r["trace"]["to"] == {"number": 7, "kind": "interval", "date": "1848-11-15"}
    assert r["moon"]["sign"] == "Gemini" and len(r["releasing"]) == 4
    assert any("Sun Trine Jupiter" in t for t in rows[13]["transits"])
    with pytest.raises(ValueError):
        sheets.day_sheet("darwin", "1848-01-01", "1850-01-01")


def test_place_events_pairs_and_scores(tmp_path, monkeypatch):
    monkeypatch.setattr(patterns, "PATH", tmp_path / "patterns.json")
    events = [{"date": "1848-11-13", "label": "father dies"}, {"date": "1856-05-14", "label": "big book"},
              {"date": "1859-11-24", "label": "Origin"}]
    out = sheets.place_events("darwin", events, [{"line": "7→1", "start_period": 1856, "score": "strong", "note": "book"}])
    assert out["events"][0]["year"]["double_lit"][0]["planet"] == "Jupiter"
    pair = out["trace_pairs"]["7->1"]["pairs"][0]
    assert pair["start"]["ki_year"] == 1856 and pair["landing"]["ki_year"] == 1859 and pair["score"] == "strong"
    assert out["trace_pairs"]["8->5"]["pairs"][0]["score"] == "quiet"
    assert patterns.tally("trace 7->1")["by_life"] == {"darwin": {"strong": 1}}


def test_find_transits_returns_and_nodes():
    r = ephemeris.find_transits("victoria", "1819-05-25", "1901-01-22")
    assert r["timezone"] == "Europe/London" and r["scope"].startswith("each slow body")
    returns = [p for p in r["passes"] if p["transit"] == "Saturn" and p.get("kind") == "return"]
    assert [p["date"][:10] for p in returns[-3:]] == ["1878-05-01", "1878-10-02", "1879-01-23"]
    assert [p["pass"] for p in returns[-3:]] == ["1 of 3", "2 of 3", "3 of 3"] and returns[-2]["retrograde"]
    nodal = [p["date"][:7] for p in r["passes"] if p.get("kind") == "nodal return"]
    assert nodal[0] == "1837-12"   # age 18.6
    assert any(p.get("kind") == "nodal reversal" for p in r["passes"])
    with pytest.raises(ValueError):
        ephemeris.find_transits("victoria", "1850-01-01", "1840-01-01")


def test_find_transits_tool_lowercases_and_reports_errors():
    ok = json.loads(run(stella_server.find_transits(name="Victoria", start="1840-01-01", end="1842-01-01", transit_planet="saturn")))
    assert ok["count"] and all(p["transit"] == "Saturn" for p in ok["passes"])
    assert "error" in json.loads(run(stella_server.find_transits(name="nobody", start="1840-01-01", end="1841-01-01")))


def test_octave_period_is_lean_unless_asked():
    args = dict(level="month", datetime="2026-11-09T12:00", natal="1986-05-01")
    lean = json.loads(run(stella_server.get_octave_period(**args)))
    full = json.loads(run(stella_server.get_octave_period(**args, full=True)))
    assert "full" not in lean["sources"]["ba"] and lean["sources"]["ba"]["short"]
    assert "full" in full["sources"]["ba"]


def test_patterns(tmp_path, monkeypatch):
    monkeypatch.setattr(patterns, "PATH", tmp_path / "patterns.json")
    with pytest.raises(ValueError):
        patterns.log("double-lit", "darwin", "1848", "hit")
    patterns.define("double-lit", "The year figure is a time lord's hexagram.")
    patterns.log("double-lit", "darwin", "1848", "miss")
    patterns.log("double-lit", "Darwin", "1848", "hit", "father dies")   # same life and period: replaced
    patterns.log("double-lit", "victoria", "1861", "hit")
    t = patterns.tally("double-lit")
    assert t["total"] == {"hit": 2} and t["by_life"]["darwin"] == {"hit": 1}
    assert t["by_natal_number"] == {"2": {"hit": 1}, "1": {"hit": 1}} and t["by_element"] == {"Earth": {"hit": 1}, "Water": {"hit": 1}}
    assert patterns.tally()["patterns"][0]["logged"] == 2


def test_journals(tmp_path, monkeypatch):
    monkeypatch.setattr(journals, "DIR", tmp_path)
    journals.add("eleanor", [{"date": "1936-01-03", "text": "first"}], "My Day", -1)
    out = journals.add("eleanor", [{"date": "1936-01-03", "text": "second"}, {"date": "1936-01-04", "text": "next"}], "My Day")
    assert out["date_offset_days"] == -1 and out["total"] == 2   # offset remembered, same day replaced
    got = journals.get("eleanor", "1936-01-02", "1936-01-02")
    assert got["entries"] == [{"date": "1936-01-02", "source": "My Day", "text": "second", "written": "1936-01-03"}]
    assert journals.get("eleanor", dates_only=True)["dates"] == ["1936-01-02 My Day", "1936-01-03 My Day"]
    with pytest.raises(ValueError):
        journals.fetch_my_day("eleanor", "https://example.com/displaydoc.cfm?x")


def test_my_day_page_parse():
    page = ('<h2 class="release-date">JANUARY 3, 1936</h2><div class="column-instance-content"><p>One &amp; two.</p>'
            '</div><div id="textBack"></div><a href="displaydoc.cfm?_y=1936&amp;_f=md054224" title="Next My Day Column">')
    written, text, nxt = journals._my_day_page(page)
    assert str(written) == "1936-01-03" and text == "One & two." and nxt == "displaydoc.cfm?_y=1936&_f=md054224"


def test_memory_rate_retire_and_validate_once(tmp_path, monkeypatch):
    monkeypatch.setattr(stella_server, "MEMORY_DIR", tmp_path)
    score = lambda: json.loads(stella_server.recall("t", include_retired=True))["technique_scores"]
    a = json.loads(stella_server.reflect("t", "one", techniques="zr", rating=4))["id"]
    stella_server.validate("t", a, True)
    stella_server.validate("t", a, True)   # a second confirmation must not count again
    assert score()["zr"] == {"hits": 1, "resonance_sum": 6.0}
    stella_server.validate("t", a, False)
    assert score()["zr"]["resonance_sum"] == 2.0
    b = json.loads(stella_server.reflect("t", "two", techniques="zr"))["id"]   # unrated
    stella_server.validate("t", b, True)   # used to crash on the missing rating
    before = score()
    stella_server.rate_reflection("t", b, 5)
    assert score()["zr"] == {"hits": 2, "resonance_sum": 9.5}
    stella_server.retire_reflection("t", b, "wrong chart", superseded_by=a)
    stella_server.retire_reflection("t", b, "wrong chart")
    assert score() == before
    assert [i["id"] for i in json.loads(stella_server.recall("t"))["insights"]] == [a]
    assert "error" in json.loads(stella_server.rate_reflection("t", "nope", 3))
    assert "error" in json.loads(stella_server.rate_reflection("t", a, 9))
