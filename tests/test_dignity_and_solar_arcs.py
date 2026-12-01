"""get_dignity_score takes names in any case; get_solar_arcs takes a date and uses the true arc.

Run: .venv/bin/python -m pytest tests/test_dignity_and_solar_arcs.py
"""
import asyncio
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ephemeris as eph
import stella_server


def _capture(monkeypatch):
    seen = []

    async def fake(endpoint, method="GET", body=None):
        seen.append(endpoint)
        return {"ok": True}
    monkeypatch.setattr(stella_server, "call_sweph", fake)
    return seen


def test_dignity_names_are_sent_in_the_case_the_service_matches(monkeypatch):
    seen = _capture(monkeypatch)
    asyncio.run(stella_server.get_dignity_score("mars", sign="scorpio"))
    asyncio.run(stella_server.get_dignity_score(" MARS ", longitude=225))
    assert seen == ["/dignity-score?planet=Mars&sign=Scorpio&degree=15",
                    "/dignity-score?planet=Mars&longitude=225"]


def test_dignity_refuses_a_name_it_does_not_know_instead_of_scoring_zero(monkeypatch):
    seen = _capture(monkeypatch)
    out = json.loads(asyncio.run(stella_server.get_dignity_score("zorg", sign="Scorpio")))
    assert "error" in out and "Mars" in out["error"]
    out = json.loads(asyncio.run(stella_server.get_dignity_score("mars", sign="Scorpius")))
    assert "error" in out and "Scorpio" in out["error"]
    assert seen == []


def test_solar_arc_is_the_progressed_sun_less_the_natal_sun():
    for date in ("2025-06-01", "2031-01-15"):
        arc = eph.solar_arc("chris", date)
        prog = eph.progressions("chris", date)
        assert abs(arc["solar_arc"] - prog["solar_arc"]) < 0.006
        assert arc["target_date"] == date


def test_solar_arcs_tool_takes_a_date():
    def arc(text):
        return float(re.search(r"Solar arc: ([\d.]+)°", text).group(1))
    a = asyncio.run(stella_server.get_solar_arcs("chris", target_date="2025-06-01"))
    b = asyncio.run(stella_server.get_solar_arcs("chris", target_date="2026-06-01"))
    assert "2025-06-01" in a
    assert abs(arc(a) - eph.solar_arc("chris", "2025-06-01")["solar_arc"]) < 0.006
    assert 0.9 < arc(b) - arc(a) < 1.1


def test_solar_arcs_tool_rejects_a_bad_date():
    out = asyncio.run(stella_server.get_solar_arcs("chris", target_date="June 2025"))
    assert "YYYY-MM-DD" in out
