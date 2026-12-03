"""The Rave I'Ching parser: symbol-font glyphs become planet words, small caps become words.

Run: .venv/bin/python -m pytest tests/test_ingest_rave.py
The book is not in the repo, so the page here is made up in the PDF's layout.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from graph import ingest_rave as R  # noqa: E402


def _row(y, *pairs):
    return [(x, y, w) for x, w in pairs]


def _page():
    words = _row(63, (150, "T"), (175, "T")) + _row(68, (158, "HE"), (183, "EST"))
    words += _row(129, (150, "A"), (160, "THEME"), (200, "OF"), (215, "TEST-"))   # a small-cap "a" sits level
    words += _row(139, (150, "ING."))
    for i, n in enumerate((6, 5, 4, 3, 2, 1)):
        y = 160 + i * 60
        words += _row(y, (32, str(n)))
        words += _row(y + 5, (46, "Name"), (72, str(n)), (150, "The"), (170, "line's"), (200, "own"), (220, "sentence."))
        words += _row(y + 15, (136, "É"), (150, "p"), (164, "Renewal"), (200, "at"), (212, "any"), (230, "hope-"))
        words += _row(y + 16, (46, "02°"), (59, "00'"), (70, '00"'), (82, "-"), (87, "02°"), (100, "56'"), (111, '15"'))
        words += _row(y + 25, (164, "lessness"), (200, "cost."))
        if n != 4:      # line 4 has one planet only
            words += _row(y + 35, (164, "Planning"), (200, "without"), (240, "use."))
            words += _row(y + 36, (137, "Ã"), (150, "s"))
    return words + _row(590, (414, "28"))      # the footer's gate number must not join line 1


def test_lines_page_turns_glyphs_into_planets():
    page = R._lines_page(_page(), 28)
    assert page["name"] == "THE TEST" and page["theme"] == "A THEME OF TESTING"
    one = page["lines"][1]
    assert one["name"] == "Name 1" and one["text"] == "The line's own sentence."
    assert one["planets"] == [
        {"planet": "Pluto", "state": "exalted", "text": "Renewal at any hopelessness cost."},
        {"planet": "Venus", "state": "detriment", "text": "Planning without use."}]   # its glyph sits a row below its text
    assert [p["planet"] for p in page["lines"][4]["planets"]] == ["Pluto"]


def test_chunks_carry_the_lookup_fields_and_no_glyphs():
    lines = R._lines_page(_page(), 28)
    gate = {"gate": 28, "title": "THE GATE OF THE TEST", "channel": "28-38 Struggle (Q) (A design)", "design": "",
            "harmonic_gate": "38 Opposition", "center": "Spleen", "circuit": "Knowing", "text": "About the gate.",
            "crosses": ["THE RIGHT ANGLE CROSS OF TESTS"], **lines}
    chunks = R.rave_chunks([gate])
    assert len(chunks) == 7 and chunks[0]["props"] == {"hexagrams": [28]}
    assert "Channel 28-38 Struggle (A design)." in chunks[0]["text"]
    one = chunks[1]
    assert one["props"] == {"hexagrams": [28], "line": 1, "line_key": "28.1", "line_name": "Name 1",
                            "exalted": "Pluto", "detriment": "Venus"}
    assert "Pluto exalted: Renewal" in one["text"] and "Venus in detriment: Planning" in one["text"]
    assert not any(ch in c["text"] for c in chunks for ch in R.PLANET)
    assert "detriment" not in chunks[4]["props"]


def test_small_caps_headings():
    words = _row(38, (125, "T"), (150, "G"), (224, "S")) + _row(41, (133, "HE"), (160, "ATE"), (183, "OF"), (233, "ELF"),
                                                              (250, "-E"), (262, "XPRESSION"), (300, "A"), (310, "TEST"))
    assert R._caps(words) == "THE GATE OF SELF-EXPRESSION A TEST"
