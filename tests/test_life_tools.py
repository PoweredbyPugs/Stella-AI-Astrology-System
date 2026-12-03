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


# ── Values from the four biography studies (as of 2 Dec 2026), reproduced by the sheets ──

STUDY = {
    # life: (first year, last year, natal triple, personal great years as {number: first Ki year})
    "darwin": (1809, 1882, (2, 2, 5), {8: 1830, 9: 1842, 1: 1854, 2: 1866, 3: 1878}),
    "lincoln": (1809, 1865, (2, 2, 5), {8: 1830, 9: 1842, 1: 1854}),
    "victoria": (1819, 1901, (1, 5, 1), {7: 1830, 8: 1842, 9: 1854, 1: 1866, 2: 1878, 3: 1890}),
    "roosevelt": (1858, 1919, (7, 9, 3), {7: 1866, 8: 1878, 9: 1890, 1: 1902, 2: 1914}),
}
_sheets = {}


def _life(name):
    if name not in _sheets:
        first, last = STUDY[name][:2]
        _sheets[name] = sheets.life_sheet(name, str(first), str(last))
    return _sheets[name]


def _numbers(name):
    return {r["period"]: r["number"] for r in _life(name)["rows"]}


@pytest.mark.parametrize("name", list(STUDY))
def test_study_natal_numbers_and_great_years(name):
    import ki
    _first, _last, triple, great = STUDY[name]
    sheet = _life(name)
    y, m, d = (int(x) for x in ephemeris._load_chart(name)["birthData"]["date"].split("-"))
    assert ki.calculate_ki_all(y, m, d) == triple
    assert sheet["natal"] == {"principal": triple[0], "inner": triple[1]}
    opens = {}
    for r in sheet["rows"]:
        opens.setdefault(r["great_year"], r["period"])
    assert {n: opens[n] for n in great} == great


@pytest.mark.parametrize("name,number,years", [
    ("darwin", 4, [1835, 1844, 1853, 1862, 1871, 1880]),   # Galápagos, Essay, Royal Medal, Orchids, Descent, Movement in Plants
    ("darwin", 9, [1831, 1858, 1867]),                     # Beagle, Wallace, Variation
    ("lincoln", 9, [1840, 1849, 1858]),
    ("lincoln", 3, [1834, 1861]),                          # first win; inauguration and Fort Sumter
    ("lincoln", 5, [1854, 1863]), ("lincoln", 7, [1856, 1865]), ("lincoln", 8, [1857]),   # 5-to-7 twice; Dred Scott to Gettysburg
    ("victoria", 5, [1837]), ("victoria", 1, [1851, 1887]),   # accession; Great Exhibition and Golden Jubilee
    ("victoria", 2, [1861]), ("victoria", 8, [1867]),         # the 2-to-8 trace
    ("roosevelt", 3, [1901]), ("roosevelt", 6, [1886, 1895, 1904, 1913]),
    ("roosevelt", 8, [1897]), ("roosevelt", 5, [1903]),       # Navy post to Panama
])
def test_study_year_numbers(name, number, years):
    numbers = _numbers(name)
    assert [numbers[y] for y in years] == [number] * len(years)


@pytest.mark.parametrize("name,year,fig,trigrams,planet", [
    ("lincoln", 1847, 49, "7 over 9", "Sun"),
    ("victoria", 1840, 41, "8 over 7", "Jupiter"), ("victoria", 1857, 49, "7 over 9", "Moon"),
    ("victoria", 1900, 51, "3 over 3", "Mars"),
    ("roosevelt", 1878, 31, "7 over 8", "Saturn"), ("roosevelt", 1884, 53, "4 over 8", "Moon"),
    ("roosevelt", 1886, 33, "6 over 8", "Saturn"),
])
def test_study_double_lit_years(name, year, fig, trigrams, planet):
    row = next(r for r in _life(name)["rows"] if r["period"] == year)
    assert (row["figure"]["n"], row["figure"]["trigrams"]) == (fig, trigrams)
    assert planet in [d["planet"] for d in row["double_lit"]]


def test_study_months_and_days():
    year = next(r for r in _life("roosevelt")["rows"] if r["period"] == 1901)
    assert (year["figure"]["n"], year["figure"]["trigrams"]) == (55, "3 over 9")
    sept = sheets.life_sheet("roosevelt", "1901-09-14", "1901-09-14", "month")["rows"][0]   # sworn in
    assert (sept["figure"]["n"], sept["figure"]["trigrams"]) == (51, "3 over 3")
    for name in ("darwin", "lincoln"):   # June 1858, two days apart: the 9 year's 3 month
        june = sheets.life_sheet(name, "1858-06-20", "1858-06-20", "month")["rows"][0]
        assert (june["year"], june["number"], june["figure"]["n"], june["figure"]["trigrams"]) == (9, 3, 55, "3 over 9")
    accession = sheets.day_sheet("victoria", "1837-06-20", "1837-06-20")["rows"][0]
    assert accession["principal"]["number"] == 5 and _numbers("victoria")[1837] == 5


def test_study_releasing():
    capricorn = [s for r in _life("darwin")["rows"] for s in r["releasing"] if s.startswith("spirit L1 Capricorn")][0]
    assert "1835-09-24 to 1862-05-05" in capricorn   # three octaves, from a 4 year to a 4 year
    assert (_numbers("darwin")[1835], _numbers("darwin")[1862]) == (4, 4)
    gemini = [s for r in _life("roosevelt")["rows"] for s in r["releasing"] if s.startswith("spirit L1 Gemini")][0]
    assert "1893-04-26 to 1913-01-12" in gemini      # the whole rise
    cancer = [s for r in _life("victoria")["rows"] for s in r["releasing"] if s.startswith("spirit L1 Cancer")][0]
    assert cancer.startswith("spirit L1 Cancer (Moon) 1819-05-24")


def test_lords_of_the_month_and_day():
    # Darwin turns 39 on 12 Feb 1848: the year is Pisces, so the first month and its first day are Pisces.
    days = {r["date"]: r for r in sheets.day_sheet("darwin", "1848-02-10", "1848-02-20")["rows"]}
    assert days["1848-02-11"]["lord_of_month"] == "Saturn (Capricorn, from 1848-01-12)"   # twelfth month of the Aquarius year
    assert days["1848-02-11"]["lord_of_day"].startswith("Jupiter (Sagittarius")            # its twelfth day-sign
    assert days["1848-02-12"]["lord_of_month"] == "Jupiter (Pisces, from 1848-02-12)"
    assert days["1848-02-12"]["lord_of_day"] == "Jupiter (Pisces, from 1848-02-12 03:00)"
    assert days["1848-02-15"]["lord_of_day"] == "Mars (Aries, from 1848-02-14 16:00)"      # one sign every two and a half days
    assert days["1848-02-20"]["lord_of_day"].startswith("Mercury (Gemini")
    months = {r["period"]: r for r in sheets.life_sheet("darwin", "1848-02-10", "1848-04-20", "month")["rows"]}
    assert months["1848-03"]["lord_of_month"] == ["Jupiter (Pisces, from 1848-02-12)", "Mars (Aries, from 1848-03-13)"]
    assert "lord of the month (Aries)" in months["1848-03"]["time_lords"]["Mars"]
    assert "lord_of_month" not in sheets.life_sheet("darwin", "1848", "1848")["rows"][0]


# ── Bugs reported from claude.ai, 2 Dec 2026 ──

def test_place_events_tool_returns_the_table():
    out = run(stella_server.mcp.call_tool("place_events", {"name": "darwin", "events": [{"date": "1848-11-13", "label": "father dies"}]}))
    text = (out[0] if isinstance(out, tuple) else out)[0].text
    assert json.loads(text)["events"][0]["ki_year"] == 1848   # was the text of an un-awaited coroutine


def test_trace_dates_name_the_row_that_carries_the_number():
    rows = sheets.day_sheet("victoria", "1837-05-20", "1837-07-20")["rows"]
    assert any(r.get("ki_day_changes_at", "00:00") > "12:00" for r in rows)   # the case that was a day early
    number = {r["date"]: r["principal"]["number"] for r in rows}
    checked = 0
    for r in rows:
        for end in (r.get("trace") or {}).values():
            if end["date"] in number:
                assert number[end["date"]] == end["number"], (r["date"], end)
                checked += 1
    assert checked > 40


def test_sheets_use_gnostic_titles():
    row = sheets.life_sheet("darwin", "1854", "1854")["rows"][0]
    assert row["figure"] == {"n": 29, "name": "Danger", "trigrams": "1 over 1", "five_borrowed_from": {"upper": "great_year"}}
    assert _year("darwin", 1848)["figure"]["name"] == "Persona"


def test_loosing_is_named_by_level_and_shown_on_its_own_day():
    year = sheets.life_sheet("darwin", "1854", "1854")["rows"][0]
    assert any(s.startswith("spirit L2 Cancer") and "level 3 loosing of the bond 1854-07-03" in s for s in year["releasing"])
    rows = sheets.day_sheet("victoria", "1837-05-20", "1837-07-20")["rows"]
    marks = [(r["date"], s) for r in rows for s in r["releasing"] if " L3 " in s and "level 4 loosing of the bond" in s]
    assert marks
    for date, s in marks:   # the level 4 loosing is on the day it happens, with its time
        assert s.split("loosing of the bond ")[1][:10] == date and len(s.split("loosing of the bond ")[1]) == 16


def test_lords_on_figure_is_a_neutral_list():
    months = sheets.life_sheet("victoria", "1837-01-10", "1838-01-10", "month")["rows"]
    assert all(isinstance(r["lords_on_figure"], list) and "double_lit" not in r for r in months)
    days = sheets.day_sheet("victoria", "1837-05-20", "1837-07-20")["rows"]
    hits = [r["lords_on_figure"] for r in days if "lords_on_figure" in r]
    assert hits and all(set(h) <= {"principal", "inner"} for h in hits)
    one = next(iter(hits[0].values()))[0]
    assert set(one) == {"planet", "hexagram", "as"}
