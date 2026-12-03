"""The 64-hexagram wheel: a longitude to its hexagram and line, a moment's sky, a chart's profile.

Run: .venv/bin/python -m pytest tests/test_wheel.py
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import wheel
from octave_engine import lines_of


# ── the wheel itself ─────────────────────────────────────────────────────────

def test_the_order_holds_every_hexagram_once():
    assert sorted(wheel.ORDER) == list(range(1, 65))
    assert wheel.ORDER[0] == 41 and wheel.ORDER[-1] == 60


def test_opposite_slices_are_polarities():
    for i, n in enumerate(wheel.ORDER):
        across = wheel.ORDER[(i + 32) % 64]
        assert tuple(1 - x for x in lines_of(n)) == lines_of(across), (n, across)


@pytest.mark.parametrize("lon, hexagram, line", [
    (302.0, 41, 1),            # 2°00' Aquarius: the pin
    (301.9999, 60, 6),         # the last line before it
    (302.9375, 41, 2),
    (307.625, 19, 1),          # 7°37'30" Aquarius
    (358.25, 25, 1),           # 28°15' Pisces
    (3.875, 17, 1),            # 3°52'30" Aries
    (43.25, 2, 1),             # 13°15' Taurus
    (223.25, 1, 1),            # 13°15' Scorpio
    (268.25, 10, 1),           # 28°15' Sagittarius
    (296.375, 60, 1),          # 26°22'30" Capricorn
    (0.0, 25, 2),
    (360.0, 25, 2),
])
def test_known_boundaries(lon, hexagram, line):
    p = wheel.place(lon)
    assert (p["hexagram"], p["line"]) == (hexagram, line)


def test_every_line_is_fifteen_sixteenths_of_a_degree():
    seen = set()
    for step in range(384):
        p = wheel.place(302.0 + step * 0.9375 + 0.4)
        seen.add((p["hexagram"], p["line"]))
        assert p["line"] == step % 6 + 1 and p["hexagram"] == wheel.ORDER[step // 6]
    assert len(seen) == 384


def test_the_pin_moves_the_whole_wheel():
    assert wheel.place(315.0, pin=315.0)["key"] == "41.1"
    assert wheel.place(315.0, pin="15 Aquarius")["key"] == "41.1"
    assert wheel.place(302.0, pin=315.0)["key"] == "54.5"      # 13° before the pin
    assert wheel.place(314.9, pin=315.0)["key"] == "60.6"
    assert wheel.parse_pin(None) == 302.0
    assert wheel.parse_pin("2°00' Aquarius") == 302.0
    assert wheel.parse_pin("aquarius 15") == 315.0
    with pytest.raises(ValueError):
        wheel.parse_pin("fifteen of somewhere")


def test_a_place_names_the_figure_in_the_owners_words():
    p = wheel.place(313.08)      # 13.08 Aquarius
    assert p["key"] == "19.6" and p["title"] == "Approach"
    assert p["trigrams"] == "Kun over Dui, Earth over Lake, 2 over 7"
    assert p["polarity"] == 33
    assert p["rudd"] == "Co-dependence / Sensitivity / Sacrifice"
    assert p["sign"] == "Aquarius" and p["degree"] == 13.08


def test_a_place_says_how_close_the_line_edges_are():
    p = wheel.place(302.0 + 0.25)
    assert p["into_line"] == 0.25 and p["to_next_line"] == 0.6875


# ── a chart's profile ────────────────────────────────────────────────────────

# The handoff doc's table for chris (1 May 1986, 14:35, Orlando), "Buckley's profile".
CHRIS = {
    "Life's Work": "24.4", "Evolution": "44.4", "Radiance": "19.6", "Purpose": "33.6",
    "Attraction": "1.1", "IQ": "16.1", "EQ": "54.1", "SQ": "13.4",
    "Core": "14.6", "Culture": "30.2", "Pearl": "63.5",
}


def test_chris_profile_matches_the_handoff_table():
    prof = wheel.profile("chris")
    got = {s["sphere"]: s["key"] for s in prof["spheres"]}
    assert got == CHRIS
    assert [s["sphere"] for s in prof["spheres"]] == list(CHRIS)


def test_the_prenatal_point_is_the_sun_eighty_eight_degrees_earlier():
    prof = wheel.profile("chris")
    assert prof["prenatal"]["instant"].startswith("1986-02-02T05:4")
    natal_sun = next(b for b in prof["natal"] if b["body"] == "Sun")["longitude"]
    pre_sun = next(b for b in prof["prenatal"]["bodies"] if b["body"] == "Sun")["longitude"]
    assert abs((natal_sun - pre_sun) % 360 - 88.0) < 1e-3


def test_earth_and_the_south_node_stand_opposite():
    prof = wheel.profile("chris")
    by = {b["body"]: b for b in prof["natal"]}
    assert abs((by["Earth"]["longitude"] - by["Sun"]["longitude"]) % 360 - 180) < 1e-6
    assert abs((by["South Node"]["longitude"] - by["North Node"]["longitude"]) % 360 - 180) < 1e-6
    assert by["Earth"]["hexagram"] == by["Sun"]["polarity"] and by["Earth"]["line"] == by["Sun"]["line"]


def test_a_sphere_near_a_line_edge_says_how_much_birth_time_it_has():
    prof = wheel.profile("chris")
    attraction = next(s for s in prof["spheres"] if s["sphere"] == "Attraction")
    assert attraction["from"] == "prenatal Moon"
    assert 30 < attraction["birth_time_margin_minutes"] < 60      # the doc: about 45 minutes
    assert attraction["read"] == {"get_wheel_reading": {"hexagram": 1, "line": 1, "sphere": "Attraction"}}


def test_unknown_chart_is_an_error_not_a_guess():
    with pytest.raises(FileNotFoundError):
        wheel.profile("nobody-by-this-name")


# ── a moment's sky ───────────────────────────────────────────────────────────

def test_the_sky_at_a_moment_carries_thirteen_bodies():
    sky = wheel.sky("2026-11-30T12:00:00Z")
    names = [b["body"] for b in sky["bodies"]]
    assert names[:13] == ["Sun", "Earth", "Moon", "North Node", "South Node", "Mercury", "Venus", "Mars",
                          "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"]
    sun = sky["bodies"][0]
    assert sun["sign"] == "Sagittarius" and sun["hexagram"] in (9, 5)   # 8.4 Sagittarius
    assert sky["instant"] == "2026-11-30T12:00:00Z" and sky["wheel"]["pin"] == 302.0


def test_a_body_standing_in_a_natal_sphere_is_marked():
    sky = wheel.sky("1986-05-01T18:35:00Z", name="chris")
    sun = sky["bodies"][0]
    assert sun["key"] == "24.4"
    assert {"sphere": "Life's Work", "same_line": True} in sun["spheres"]
    assert any("Life's Work (same line)" in s for s in sky["live_spheres"])
    later = wheel.sky("2030-05-01T18:00:00Z", name="chris")["bodies"][0]     # the Sun a line on, same hexagram
    assert later["hexagram"] == 24 and later["spheres"] == [{"sphere": "Life's Work", "same_line": False}]


def test_angles_come_with_a_place():
    sky = wheel.sky("2026-11-30T12:00:00Z", lat=28.5383, lon=-81.3792)
    assert [b["body"] for b in sky["bodies"][-2:]] == ["Ascendant", "Midheaven"]
    assert "Ascendant" not in [b["body"] for b in wheel.sky("2026-11-30T12:00:00Z")["bodies"]]


# ── the tools ────────────────────────────────────────────────────────────────

def test_tools_answer_in_json_and_never_raise():
    import asyncio
    out = json.loads(asyncio.run(wheel.get_hexagram_at(sign="Taurus", degree=11.08)))
    assert out["key"] == "24.4" and out["read"] == {"get_wheel_reading": {"hexagram": 24, "line": 4}}
    assert json.loads(asyncio.run(wheel.get_hexagram_at(longitude=41.08)))["key"] == "24.4"
    assert "error" in json.loads(asyncio.run(wheel.get_hexagram_at()))
    assert "error" in json.loads(asyncio.run(wheel.get_wheel_profile("nobody-by-this-name")))
    assert "error" in json.loads(asyncio.run(wheel.get_wheel_sky(datetime="not a date")))
    assert json.loads(asyncio.run(wheel.get_wheel_profile("chris")))["spheres"][0]["key"] == "24.4"


# ── timing ───────────────────────────────────────────────────────────────────

def test_the_sun_enters_return_and_walks_its_six_lines():
    t = wheel.timing("1986-04-25T00:00:00Z", "1986-05-05T00:00:00Z", bodies="Sun", level="line")
    keys = [c["enters"] for c in t["changes"]]
    assert keys[keys.index("24.1"):][:6] == ["24.1", "24.2", "24.3", "24.4", "24.5", "24.6"]
    # Each instant is the edge itself: just before it the Sun is still in the line before.
    for c in t["changes"]:
        before = wheel.sky(c["at"])["bodies"][0]
        gap = min(before["into_line"], before["to_next_line"])
        assert gap < 1e-3, (c, before["key"])
    # chris was born with the Sun in 24.4, between those two edges.
    i = keys.index("24.4")
    assert t["changes"][i]["at"] < "1986-05-01T18:35:00Z" < t["changes"][i + 1]["at"]


def test_hexagram_level_lists_only_hexagram_changes():
    t = wheel.timing("2026-11-30T00:00:00Z", "2026-12-30T00:00:00Z", bodies="Sun")
    assert t["level"] == "hexagram"
    assert [c["enters"] for c in t["changes"]] == ["5", "26", "11", "10", "58"]
    assert all("line" in c and c["line"] == 1 for c in t["changes"])
    assert t["at_start"][0]["body"] == "Sun" and t["at_start"][0]["hexagram"] == 9


def test_the_default_window_is_one_lunation_with_its_four_phases():
    t = wheel.timing("2026-11-30T00:00:00Z")
    assert sorted(p["phase"] for p in t["phases"]) == ["first_quarter", "full", "last_quarter", "new"]
    new = next(p for p in t["phases"] if p["phase"] == "new")
    assert new["moon"]["hexagram"] == new["sun"]["hexagram"]          # conjunct: one place
    full = next(p for p in t["phases"] if p["phase"] == "full")
    assert wheel._figure(full["sun"]["hexagram"])["polarity"] == full["moon"]["hexagram"]   # opposite: the polarity
    assert {c["body"] for c in t["changes"]} == {"Sun", "Moon"}
    # 64 hexagrams in 27.3 days, so about 69 in a 29.5 day lunation.
    assert 67 <= sum(1 for c in t["changes"] if c["body"] == "Moon") <= 71


def test_a_retrograde_planet_comes_in_backward():
    t = wheel.timing("2026-01-01T00:00:00Z", "2027-01-01T00:00:00Z", bodies="Mercury")
    back = [c for c in t["changes"] if c.get("retrograde")]
    assert back and all(c["line"] == 6 for c in back)
    assert all(c["line"] == 1 for c in t["changes"] if not c.get("retrograde"))


def test_entries_into_a_charts_spheres_are_marked():
    t = wheel.timing("2026-04-20T00:00:00Z", "2026-05-10T00:00:00Z", bodies="Sun", name="chris")
    hit = next(c for c in t["changes"] if c["enters"] == "24")
    assert hit["spheres"] == [{"sphere": "Life's Work", "line": 4}]
    by_line = wheel.timing("2026-04-20T00:00:00Z", "2026-05-10T00:00:00Z", bodies="Sun", level="line", name="chris")
    assert [c["enters"] for c in by_line["changes"] if c.get("spheres")] == ["24.4"]


def test_timing_refuses_what_it_cannot_answer():
    with pytest.raises(ValueError):
        wheel.timing("2026-01-01", "2025-01-01")
    with pytest.raises(ValueError):
        wheel.timing("2026-01-01", "2026-02-01", bodies="Vulcan")
    with pytest.raises(ValueError):
        wheel.timing("2026-01-01", "2026-02-01", level="tone")
    with pytest.raises(ValueError, match="more than"):
        wheel.timing("2026-01-01", "2027-01-01", bodies="Moon", level="line")


# ── the reading ──────────────────────────────────────────────────────────────

class Graph:
    """A stand-in for the knowledge graph: Gene Key 33, and line passages in two guides."""

    def __call__(self, cypher, **params):
        if "$n IN" in cypher:
            if params["n"] != 33:
                return []
            sec = "Gene Key 33: Forgetting, Mindfulness, Revelation › "
            return [
                {"section": sec + "Shadow", "text": "THE 33RD SHADOW – FORGETTING\n\nShadow part one. The overlap sentence sits here for joining.", "x": 1},
                {"section": sec + "Shadow", "text": "The overlap sentence sits here for joining. Shadow part two.", "x": 2},
                {"section": sec + "Repressive", "text": "REPRESSIVE NATURE – RESERVED\n\nThese are extremely hidden people.", "x": 3},
                {"section": sec + "Reactive", "text": "REACTIVE NATURE – CENSORIOUS\n\nRooted in anger.", "x": 4},
                {"section": sec + "Gift", "text": "THE 33RD GIFT – MINDFULNESS\n\nGift text.", "x": 5},
                {"section": sec + "Siddhi", "text": "THE 33RD SIDDHI – REVELATION\n\nSiddhi text.", "x": 6},
            ]
        if params.get("guide") == "Love" and "purpose" in params["marker"]:
            base = "3. The Sphere of your Purpose › The 6 Lines of your Purpose in Relationships › "
            return [{"title": "Love: A Guide to Your Venus Sequence", "section": base + "Line 5: The Victim / Leader", "text": "Line 5 text.", "x": 1},
                    {"title": "Love: A Guide to Your Venus Sequence", "section": base + "Line 6: The Judge / Visionary", "text": "The Judge text.", "x": 2},
                    {"title": "Love: A Guide to Your Venus Sequence", "section": "3. The Sphere of your Purpose › The 6 Racial Wounds › Line 6: Indifference", "text": "wound", "x": 3}]
        if params.get("guide") == "Genius" and "purpose" in params["marker"]:
            return [{"title": "Genius: A Guide to Your Activation Sequence", "section": "The Sphere Of Your Purpose",
                     "text": "Line 5 – Voice (frequency)\n\nVoice text.\n\nLine 6 – Intent (cells)\n\nPresence does the talking.", "x": 1}]
        return []


def test_reading_sets_rudd_beside_the_gnostic_line():
    out = wheel.reading(33, 6, run=Graph())
    assert out.startswith("# Hexagram 33, Retreat, line 6")
    assert "Qian over Gen, Heaven over Mountain, 6 over 8. Polarity: hexagram 19, Approach." in out
    assert "Shadow: Forgetting (repressive: Reserved; reactive: Censorious). Gift: Mindfulness. Siddhi: Revelation." in out
    assert "### Repressive nature: Reserved\nThese are extremely hidden people." in out
    assert "### Reactive nature: Censorious\nRooted in anger." in out
    assert "Gift text." not in out and "rudd='shadow'" in out
    assert out.index("## Rudd") < out.index("## The Gnostic Book of Changes: 33, Retreat")
    assert "Wilhelm/Baynes: Cheerful retreat. Everything serves to further." in out
    assert "Legge:" in out and "Siu" in out and "Wing" in out
    assert "Editor's judgment" not in out and "editor=true" in out


def test_reading_levels_and_the_editor_are_asked_for():
    out = wheel.reading(33, 6, rudd="shadow", editor=True, run=Graph())
    assert "Shadow part one. The overlap sentence sits here for joining. Shadow part two." in out      # overlap removed
    assert out.count("The overlap sentence") == 1 and "Editor's judgment:" in out
    assert "Gift text." in wheel.reading(33, rudd="all", run=Graph())
    assert "Repressive nature" not in wheel.reading(33, 6, rudd="names", run=Graph())


def test_reading_a_sphere_brings_rudds_line_for_it():
    out = wheel.reading(33, 6, sphere="purpose", run=Graph())
    assert "Line 6 – Intent (cells)" in out and "Presence does the talking." in out and "Voice text." not in out
    assert "Line 6: The Judge / Visionary" in out and "The Judge text." in out
    assert "wound" not in out and "Line 5 text." not in out
    assert "No line 6 passage for the sphere of IQ" in wheel.reading(33, 6, sphere="IQ", run=Graph())


def test_reading_without_the_graph_still_gives_the_gnostic_line():
    wheel._RUN = None
    out = wheel.reading(24, 4)
    assert "not connected" in out and "Shadow: Addiction. Gift: Invention. Siddhi: Silence." in out
    assert "Walking in the midst of others, one returns alone." in out

    def broken(cypher, **params):
        raise RuntimeError("bolt down")
    assert "could not be read" in wheel.reading(24, 4, run=broken)


def test_reading_refuses_bad_arguments():
    for kwargs in ({"hexagram": 65}, {"hexagram": 3, "line": 7}, {"hexagram": 3, "rudd": "everything"},
                   {"hexagram": 3, "line": 2, "sphere": "Destiny"}):
        with pytest.raises(ValueError):
            wheel.reading(run=Graph(), **kwargs)


def test_reading_adds_the_polarity_at_the_same_line_only_when_asked():
    wheel._RUN = None
    plain = wheel.reading(24, 4)
    assert "Polarity: hexagram 44" in plain and "polarity=true adds its reading" in plain
    assert "# Hexagram 44" not in plain
    both = wheel.reading(24, 4, polarity=True)
    assert "# Hexagram 44, " in both and ", line 4" in both.split("# Hexagram 44, ")[1].splitlines()[0]
    assert both.count("The polarity, read the same way") == 1
