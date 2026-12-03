"""Patterns: rules that span lives, each with a log of where it held and a tally.

One file, data/patterns.json: {id: {rule, level, defined, log: [{name, period, outcome, note, at}]}}.
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from stella_config import STELLA_DIR

PATH = Path(os.environ.get("DATA_DIR") or STELLA_DIR / "data") / "patterns.json"
ELEMENT = {1: "Water", 2: "Earth", 3: "Wood", 4: "Wood", 5: "Earth", 6: "Metal", 7: "Metal", 8: "Earth", 9: "Fire"}


def _load() -> dict:
    return json.loads(PATH.read_text()) if PATH.exists() else {}


def _save(d: dict) -> None:
    PATH.parent.mkdir(exist_ok=True)
    tmp = PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=2))
    tmp.replace(PATH)  # a crash mid-write must not lose the log


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def define(pattern: str, rule: str, level: str = "year") -> dict:
    d = _load()
    p = d.setdefault(pattern, {"log": [], "defined": _now()})
    p.update(rule=rule, level=level)
    _save(d)
    return {"pattern": pattern, "rule": rule, "level": level, "logged": len(p["log"])}


def log(pattern: str, name: str, period: str, outcome: str, note: Optional[str] = None) -> dict:
    """One life and period per entry: logging the same one again replaces it."""
    d = _load()
    if pattern not in d:
        raise ValueError(f"unknown pattern {pattern!r}; define it first with pattern_define")
    name, period = name.lower(), str(period)
    entries = d[pattern]["log"]
    entries[:] = [e for e in entries if (e["name"], e["period"]) != (name, period)]
    entry = {"name": name, "period": period, "outcome": outcome, "at": _now()}
    if note:
        entry["note"] = note
    entries.append(entry)
    _save(d)
    return {"pattern": pattern, **entry, "logged": len(entries)}


def _natal_number(name: str) -> Optional[int]:
    try:
        import ephemeris
        import octave_engine
        return octave_engine.natal_of(ephemeris._load_chart(name)["birthData"]["date"])["year"]
    except Exception:  # a life logged without a stored chart still counts by name
        return None


def tally(pattern: Optional[str] = None) -> dict:
    d = _load()
    if pattern is None:
        return {"patterns": [{"pattern": k, "rule": v.get("rule"), "level": v.get("level"), "logged": len(v["log"])}
                             for k, v in d.items()]}
    if pattern not in d:
        raise ValueError(f"unknown pattern {pattern!r}")
    p = d[pattern]
    out = {"pattern": pattern, "rule": p.get("rule"), "level": p.get("level"), "total": {},
           "by_life": {}, "by_natal_number": {}, "by_element": {}, "log": p["log"]}
    numbers = {}
    for e in p["log"]:
        n = numbers.setdefault(e["name"], _natal_number(e["name"]))
        keys = [("total", None), ("by_life", e["name"])]
        if n:
            keys += [("by_natal_number", str(n)), ("by_element", ELEMENT[n])]
        for group, key in keys:
            bucket = out[group] if key is None else out[group].setdefault(key, {})
            bucket[e["outcome"]] = bucket.get(e["outcome"], 0) + 1
    return out


def register_patterns(mcp) -> None:
    def _j(fn, *a):
        try:
            return json.dumps(fn(*a), indent=2)
        except Exception as ex:
            return json.dumps({"error": str(ex)})

    @mcp.tool()
    async def pattern_define(pattern: str, rule: str, level: str = "year") -> str:
        """Name a rule that spans lives, so its hits and misses can be logged and tallied. Defining again updates the wording and keeps the log.

        Args:
            pattern: Short id (e.g. 'double-lit')
            rule: The rule in one or two sentences
            level: The period level it applies to (year, month, day)
        """
        return _j(define, pattern, rule, level)

    @mcp.tool()
    async def pattern_log(pattern: str, name: str, period: str, outcome: str, note: Optional[str] = None) -> str:
        """Record how a pattern turned out for one life in one period. Logging the same life and period again replaces the entry.

        Args:
            pattern: Pattern id from pattern_define
            name: Chart name
            period: The period (e.g. '1848' or '1848-07')
            outcome: Your word for the result (e.g. hit, miss, quiet, strong, loose)
            note: What happened
        """
        return _j(log, pattern, name, period, outcome, note)

    @mcp.tool()
    async def pattern_tally(pattern: Optional[str] = None) -> str:
        """Count a pattern's outcomes overall, by life, by natal year number and by that number's element. With no pattern, list the patterns.

        Args:
            pattern: Pattern id; omit to list all
        """
        return _j(tally, pattern)
