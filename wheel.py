"""The 64-hexagram wheel: any ecliptic longitude read as a hexagram and a line.

The layout is the one Gene Keys shares with Human Design. The tropical zodiac
is cut into 64 equal slices of 5.625°, one hexagram each, and each slice into
six lines of 0.9375°, line 1 first. The hexagrams run in the Fu Xi circular
order, so the slice opposite any hexagram holds its polarity. The circle is
pinned where hexagram 41 begins: 2°00' Aquarius. The pin is a parameter, so
the same wheel can be turned to another anchor without touching the order.

Where things stand:
  place(longitude)      one point
  sky(instant)          the planets at a moment, past, present or future
  profile(chart name)   a stored chart at birth and at the prenatal point,
                        the Sun 88° of arc before birth, with Rudd's spheres
  timing(start, end)    when each body enters a hexagram or a line, and the
                        Moon's phases with the hexagrams they fall in

What a place means:
  reading(hexagram, line)   Rudd's Gene Key beside the same hexagram and line
                            in The Gnostic Book of Changes, from the sources

Positions are Swiss Ephemeris, tropical, geocentric, true node. The hexagram
titles are The Gnostic Book of Changes' (data/gnostic.json). The shadow, gift
and siddhi names are Rudd's chapter headings (data/gene_keys.json).
"""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Union

import swisseph as swe

from ephemeris import FLAGS, PLANET_IDS, SIGN_NAMES, _bisect_root, _load_chart, _signed_diff
from hub_inheritance import TRIGRAM_IMAGE, TRIGRAM_PINYIN
from octave import _blocks, load_gnostic
from octave_engine import hex_from_lines, lines_of
from sky import LUNATIONS, _birth_dt, _changes, _dt_to_jd, iso_utc, parse_instant

STELLA_DIR = Path(__file__).resolve().parent

# Fu Xi circular order, starting from the pin.
ORDER = (41, 19, 13, 49, 30, 55, 37, 63, 22, 36, 25, 17, 21, 51, 42, 3,
         27, 24, 2, 23, 8, 20, 16, 35, 45, 12, 15, 52, 39, 53, 62, 56,
         31, 33, 7, 4, 29, 59, 40, 64, 47, 6, 46, 18, 48, 57, 32, 50,
         28, 44, 1, 43, 14, 34, 9, 5, 26, 11, 10, 58, 38, 54, 61, 60)
SLICE = 360 / 64          # 5.625°, one hexagram
LINE = SLICE / 6          # 0.9375°, one line
PIN = 302.0               # 2°00' Aquarius, where hexagram 41 line 1 begins
PRENATAL_ARC = 88.0       # degrees of the Sun before birth

# The thirteen bodies of the wheel, in the order the charts list them.
BODIES = ("Sun", "Earth", "Moon", "North Node", "South Node", "Mercury", "Venus", "Mars",
          "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto")

# Rudd's eleven spheres: (sphere, which moment, which body, his sequence, the owner's name for it).
SPHERES = (
    ("Life's Work", "natal", "Sun", "Activation", "personal"),
    ("Evolution", "natal", "Earth", "Activation", "personal"),
    ("Radiance", "prenatal", "Sun", "Activation", "personal"),
    ("Purpose", "prenatal", "Earth", "Activation", "personal"),
    ("Attraction", "prenatal", "Moon", "Venus", "relationship"),
    ("IQ", "natal", "Venus", "Venus", "relationship"),
    ("EQ", "natal", "Mars", "Venus", "relationship"),
    ("SQ", "prenatal", "Venus", "Venus", "relationship"),
    ("Core", "prenatal", "Mars", "Venus and Pearl", "relationship"),
    ("Culture", "prenatal", "Jupiter", "Pearl", "pearl"),
    ("Pearl", "natal", "Jupiter", "Pearl", "pearl"),
)

READING_STEPS = (
    "Each place names a hexagram and a line. To read it, fetch the sources; do not answer from memory.",
    "get_wheel_reading(hexagram=N, line=L) gives Rudd's Gene Key and the Gnostic Book of Changes for that hexagram and line together; add sphere='<sphere>' for Rudd's reading of the line in that sphere.",
    "For more of Rudd: get_wheel_reading(N, rudd='shadow' | 'gift' | 'siddhi'), or knowledge_search(query, hexagram=N, author='Rudd').",
    "The polarity is the hexagram opposite on the wheel; get_polarity_figure(N) and get_mirrored_figure(N) read the other two turns.",
    "What lands goes to reflect(name, content, placements='<sphere or body> N.L', techniques='hexagram_wheel'); test it later with validate.",
)


# ── tables ───────────────────────────────────────────────────────────────────

def _load(name: str):
    return json.loads((STELLA_DIR / "data" / name).read_text())


_TITLES: dict[int, str] = {}
_RUDD: dict[int, dict] = {}
_FIGURES: dict[int, dict] = {}


def _figure(n: int) -> dict:
    """Title, trigrams, polarity and Rudd's three names for hexagram ``n``; built once."""
    if not _FIGURES:
        try:
            _TITLES.update({h["number"]: h["title"] for h in _load("gnostic.json")})
        except (OSError, ValueError, KeyError):
            pass
        try:
            _RUDD.update({int(k): v for k, v in _load("gene_keys.json")["keys"].items()})
        except (OSError, ValueError, KeyError):
            pass
        for h in range(1, 65):
            f = hex_from_lines(lines_of(h))
            up, lo = f.up.ki, f.lo.ki
            out = {
                "title": _TITLES.get(h) or f.gnostic or f.name,
                "trigrams": (f"{TRIGRAM_PINYIN[up]} over {TRIGRAM_PINYIN[lo]}, "
                             f"{TRIGRAM_IMAGE[up]} over {TRIGRAM_IMAGE[lo]}, {up} over {lo}"),
                "polarity": hex_from_lines(tuple(1 - x for x in f.lines)).n,
            }
            r = _RUDD.get(h)
            if r:
                out["rudd"] = f"{r['shadow']} / {r['gift']} / {r['siddhi']}"
            _FIGURES[h] = out
    return _FIGURES[n]


# ── the wheel ────────────────────────────────────────────────────────────────

_SIGN_RE = re.compile(r"[a-z]+")
_NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def to_longitude(sign: str, degree: float = 0.0) -> float:
    """A sign and the degrees into it, as an ecliptic longitude."""
    key = str(sign).strip().lower()
    for i, s in enumerate(SIGN_NAMES):
        if s.lower() == key or (len(key) >= 3 and s.lower().startswith(key)):
            if not 0 <= float(degree) < 30:
                raise ValueError(f"a degree in a sign runs from 0 up to 30, not {degree}")
            return i * 30 + float(degree)
    raise ValueError(f"no sign called {sign!r}")


def parse_pin(pin: Union[None, float, int, str]) -> float:
    """Where hexagram 41 begins. None is 2° Aquarius; a number is a longitude; text is "15 Aquarius" or "2°00' Aquarius"."""
    if pin is None or (isinstance(pin, str) and not pin.strip()):
        return PIN
    if isinstance(pin, (int, float)):
        return float(pin) % 360
    text = str(pin).strip().lower()
    try:
        return float(text) % 360
    except ValueError:
        pass
    words, nums = _SIGN_RE.findall(text), _NUM_RE.findall(text)
    if len(words) != 1 or not 1 <= len(nums) <= 2:
        raise ValueError(f'pin must be a longitude or a degree and a sign such as "15 Aquarius", not {pin!r}')
    degree = float(nums[0]) + (float(nums[1]) / 60 if len(nums) == 2 else 0.0)
    return to_longitude(words[0], degree)


def _dms(lon: float) -> str:
    lon %= 360
    total = round((lon % 30) * 3600)
    return f"{total // 3600}°{total % 3600 // 60:02d}'{total % 60:02d}\" {SIGN_NAMES[int(lon // 30) % 12]}"


def place(longitude: float, pin: Union[None, float, str] = None) -> dict:
    """The hexagram and line at an ecliptic longitude."""
    lon = float(longitude) % 360
    offset = (lon - parse_pin(pin)) % 360
    step = min(int(offset // LINE), 383)
    n, line = ORDER[step // 6], step % 6 + 1
    into = offset - step * LINE
    fig = _figure(n)
    out = {
        "longitude": round(lon, 4),
        "sign": SIGN_NAMES[int(lon // 30) % 12],
        "degree": round(lon % 30, 2),
        "hexagram": n,
        "line": line,
        "key": f"{n}.{line}",
        "title": fig["title"],
        "trigrams": fig["trigrams"],
        "polarity": fig["polarity"],
    }
    if "rudd" in fig:
        out["rudd"] = fig["rudd"]
    out["into_line"] = round(into, 4)
    out["to_next_line"] = round(LINE - into, 4)
    return out


def _read(p: dict, sphere: Optional[str] = None) -> dict:
    """The call that fetches this place's sources."""
    args = {"hexagram": p["hexagram"], "line": p["line"]}
    if sphere:
        args["sphere"] = sphere
    return {"get_wheel_reading": args}


def wheel_info(pin: Union[None, float, str] = None) -> dict:
    at = parse_pin(pin)
    out = {"pin": round(at, 4), "pin_at": _dms(at), "hexagram_span": SLICE, "line_span": LINE,
           "layout": "64 hexagrams in Fu Xi circular order from hexagram 41 at the pin; six lines each, line 1 first"}
    if at != PIN:
        out["note"] = f"Turned from the Gene Keys pin at {_dms(PIN)}; these places will not match a Gene Keys profile."
    return out


# ── the sky ──────────────────────────────────────────────────────────────────

def _lon_speed(jd: float, body: int) -> tuple[float, float]:
    r = swe.calc_ut(jd, body, FLAGS)[0]
    return r[0] % 360, r[3]


def positions(jd: float, lat: Optional[float] = None, lon: Optional[float] = None) -> list[tuple[str, float, float]]:
    """(body, longitude, degrees a day) for the thirteen bodies and Chiron; Ascendant and Midheaven with a place."""
    got: dict[str, tuple[float, float]] = {name: _lon_speed(jd, pid) for name, pid in PLANET_IDS.items()}
    sun, sun_speed = got["Sun"]
    got["Earth"] = ((sun + 180) % 360, sun_speed)
    node, node_speed = _lon_speed(jd, swe.TRUE_NODE)
    got["North Node"] = (node, node_speed)
    got["South Node"] = ((node + 180) % 360, node_speed)
    out = [(name, *got[name]) for name in BODIES]
    try:
        out.append(("Chiron", *_lon_speed(jd, swe.CHIRON)))
    except Exception:  # the asteroid file is not installed
        pass
    if lat is not None and lon is not None:
        _, ascmc = swe.houses(jd, float(lat), float(lon), b"P")
        # Angles turn with the Earth: about a degree every four minutes.
        out.append(("Ascendant", ascmc[0] % 360, 360.0))
        out.append(("Midheaven", ascmc[1] % 360, 360.0))
    return out


def _bodies(jd: float, pin, lat=None, lon=None) -> list[dict]:
    rows = []
    for name, lng, speed in positions(jd, lat, lon):
        row = {"body": name, **place(lng, pin)}
        if name not in ("Ascendant", "Midheaven"):
            row["retrograde"] = speed < 0
        row["_speed"] = speed
        rows.append(row)
    return rows


def _public(row: dict) -> dict:
    return {k: v for k, v in row.items() if not k.startswith("_")}


def prenatal_jd(birth_jd: float) -> float:
    """The instant the Sun stood 88° of arc before its place at birth (about 88 days earlier)."""
    target = (_lon_speed(birth_jd, swe.SUN)[0] - PRENATAL_ARC) % 360
    return _bisect_root(lambda jd: _signed_diff(_lon_speed(jd, swe.SUN)[0], target),
                        birth_jd - 96.0, birth_jd - 82.0)


def _chart_jd(chart: dict) -> float:
    return _dt_to_jd(_birth_dt(chart))


def _chart_place(chart: dict) -> tuple[Optional[float], Optional[float]]:
    loc = (chart.get("birthData") or {}).get("location") or {}
    try:
        return float(loc["latitude"]), float(loc["longitude"])
    except (KeyError, TypeError, ValueError):
        return None, None


def _spheres(natal: list[dict], prenatal: list[dict]) -> list[dict]:
    by = {"natal": {r["body"]: r for r in natal}, "prenatal": {r["body"]: r for r in prenatal}}
    out = []
    for sphere, moment, body, rudd_sequence, sequence in SPHERES:
        row = by[moment][body]
        entry = {"sphere": sphere, "sequence": sequence, "rudd_sequence": rudd_sequence,
                 "from": f"{moment} {body}", **{k: v for k, v in _public(row).items() if k != "body"}}
        speed = abs(row["_speed"])
        if speed:
            # How far the birth time can be off before this sphere changes line.
            margin = min(row["into_line"], row["to_next_line"]) / speed * 1440
            if margin < 24 * 60:
                entry["birth_time_margin_minutes"] = round(margin)
        entry["read"] = _read(row, sphere)
        out.append(entry)
    return out


def profile(name: str, pin: Union[None, float, str] = None) -> dict:
    """A stored chart on the wheel: every body at birth and at the prenatal point, and Rudd's eleven spheres."""
    chart = _load_chart(name)
    birth = _chart_jd(chart)
    before = prenatal_jd(birth)
    lat, lon = _chart_place(chart)
    natal = _bodies(birth, pin, lat, lon)
    prenatal = _bodies(before, pin)
    return {
        "name": name,
        "wheel": wheel_info(pin),
        "birth": iso_utc(birth),
        "spheres": _spheres(natal, prenatal),
        "natal": [_public(r) for r in natal],
        "prenatal": {
            "instant": iso_utc(before),
            "rule": "the Sun 88° of arc before its place at birth; Rudd and Human Design call it the design point",
            "bodies": [_public(r) for r in prenatal],
        },
        "notes": [
            "The spheres are Rudd's Hologenetic Profile. Core is also Vocation; Brand is Life's Work again.",
            "A sphere with birth_time_margin_minutes changes line if the birth time is off by that much.",
            "Positions are computed here from the chart's birth instant, tropical, true node.",
        ],
        "reading_steps": list(READING_STEPS),
    }


def sky(when: Optional[str] = None, name: Optional[str] = None, lat: Optional[float] = None,
        lon: Optional[float] = None, pin: Union[None, float, str] = None) -> dict:
    """The bodies on the wheel at one instant; with a chart name, each says which of that chart's spheres it stands in."""
    jd = parse_instant(when) if when else _dt_to_jd(datetime.now(timezone.utc))
    if (lat is None) != (lon is None):
        raise ValueError("lat and lon come together")
    rows = _bodies(jd, pin, lat, lon)
    out = {"instant": iso_utc(jd), "wheel": wheel_info(pin)}
    live = []
    if name:
        chart = _load_chart(name)
        birth = _chart_jd(chart)
        spheres = _spheres(_bodies(birth, pin), _bodies(prenatal_jd(birth), pin))
        for r in rows:
            hits = [{"sphere": s["sphere"], "same_line": s["line"] == r["line"]}
                    for s in spheres if s["hexagram"] == r["hexagram"]]
            if hits:
                r["spheres"] = hits
                live.append(f"{r['body']} at {r['key']} stands in {name}'s "
                            + ", ".join(h["sphere"] + (" (same line)" if h["same_line"] else "") for h in hits))
        out["name"] = name
        out["live_spheres"] = live
    out["bodies"] = [_public(r) for r in rows]
    out["reading_steps"] = list(READING_STEPS)
    return out


# ── timing ───────────────────────────────────────────────────────────────────

MAX_YEARS = 13
MAX_CHANGES = 600
TIMED = BODIES + ("Chiron",)
_SWE_ID = {**PLANET_IDS, "North Node": swe.TRUE_NODE, "South Node": swe.TRUE_NODE,
           "Earth": swe.SUN, "Chiron": swe.CHIRON}
_OPPOSITE = ("Earth", "South Node")
# Sampling step in days: a third of the quickest line crossing or less.
_STEP = {"Moon": 0.02}
_STEP_DEFAULT = 0.25


def _body_lon(name: str, jd: float) -> float:
    lon = _lon_speed(jd, _SWE_ID[name])[0]
    return (lon + 180) % 360 if name in _OPPOSITE else lon


def _pick_bodies(bodies) -> list[str]:
    if bodies is None or (isinstance(bodies, str) and not bodies.strip()):
        return ["Sun", "Moon"]
    wanted = bodies if isinstance(bodies, (list, tuple)) else str(bodies).split(",")
    if len(wanted) == 1 and str(wanted[0]).strip().lower() == "all":
        return list(TIMED)
    by = {b.lower(): b for b in TIMED}
    out = []
    for w in wanted:
        key = str(w).strip().lower()
        if key not in by:
            raise ValueError(f"no body called {w!r}; choose from {', '.join(TIMED)}, or 'all'")
        if by[key] not in out:
            out.append(by[key])
    return out


def _brief(lon: float, pin) -> dict:
    p = place(lon, pin)
    return {"key": p["key"], "hexagram": p["hexagram"], "line": p["line"], "title": p["title"]}


def timing(start: Optional[str] = None, end: Optional[str] = None, bodies=None, level: str = "hexagram",
           name: Optional[str] = None, pin: Union[None, float, str] = None) -> dict:
    """When each body enters a hexagram (or a line) inside [start, end), and the Moon's phases with their hexagrams."""
    level = str(level or "hexagram").strip().lower()
    if level not in ("hexagram", "line"):
        raise ValueError('level is "hexagram" or "line"')
    jd0 = parse_instant(start) if start else _dt_to_jd(datetime.now(timezone.utc))
    jd1 = parse_instant(end) if end else jd0 + 29.530589        # one lunation
    if jd1 <= jd0:
        raise ValueError("end must be after start")
    if jd1 - jd0 > MAX_YEARS * 365.25:
        raise ValueError(f"a window is at most {MAX_YEARS} years")
    names = _pick_bodies(bodies)
    at = parse_pin(pin)
    per = 6 if level == "hexagram" else 1

    spheres = []
    if name:
        chart = _load_chart(name)
        birth = _chart_jd(chart)
        spheres = _spheres(_bodies(birth, pin), _bodies(prenatal_jd(birth), pin))

    def marks(row: dict) -> None:
        # By hexagram: the sphere and the line it sits on. By line: only the sphere's own line.
        hits = [{"sphere": s["sphere"], "line": s["line"]}
                for s in spheres if s["hexagram"] == row["hexagram"]
                and (level == "hexagram" or s["line"] == row["line"])]
        if hits:
            row["spheres"] = hits

    changes = []
    for body in names:
        def key(jd, body=body):
            return int(((_body_lon(body, jd) - at) % 360) // LINE) // per
        for jd, before, after in _changes(key, jd0, jd1, _STEP.get(body, _STEP_DEFAULT)):
            total = 384 // per
            backward = (before - after) % total == 1
            # Read the place a moment inside the new span, clear of the boundary.
            row = {"at": iso_utc(jd), "_jd": jd, "body": body, "enters": None,
                   **_brief(_body_lon(body, jd + 1e-4), pin)}
            row["enters"] = row.pop("key") if level == "line" else str(row["hexagram"])
            if level == "hexagram":
                row.pop("key", None)
            if backward:
                row["retrograde"] = True
            marks(row)
            changes.append(row)
            if len(changes) > MAX_CHANGES:
                raise ValueError(f"more than {MAX_CHANGES} changes in this window; "
                                 "shorten it, name fewer bodies, or use level='hexagram'")
    changes.sort(key=lambda r: r["_jd"])

    def moon_phase(jd):
        return int(((_lon_speed(jd, swe.MOON)[0] - _lon_speed(jd, swe.SUN)[0]) % 360) // 90)
    phases = []
    for jd, _before, after in _changes(moon_phase, jd0, jd1, 0.25):
        row = {"phase": LUNATIONS[after], "at": iso_utc(jd),
               "moon": _brief(_lon_speed(jd, swe.MOON)[0], pin), "sun": _brief(_lon_speed(jd, swe.SUN)[0], pin)}
        if spheres:
            for who in ("moon", "sun"):
                hits = [{"sphere": s["sphere"], "same_line": s["line"] == row[who]["line"]}
                        for s in spheres if s["hexagram"] == row[who]["hexagram"]]
                if hits:
                    row[who]["spheres"] = hits
        phases.append(row)

    at_start = []
    for body in names:
        row = {"body": body, **_brief(_body_lon(body, jd0), pin)}
        if spheres:
            hits = [{"sphere": s["sphere"], "same_line": s["line"] == row["line"]}
                    for s in spheres if s["hexagram"] == row["hexagram"]]
            if hits:
                row["spheres"] = hits
        at_start.append(row)

    out = {"start": iso_utc(jd0), "end": iso_utc(jd1), "level": level, "wheel": wheel_info(pin)}
    if name:
        out["name"] = name
    out.update({
        "at_start": at_start,
        "phases": phases,
        "changes": [{k: v for k, v in r.items() if not k.startswith("_")} for r in changes],
        "notes": ["Every instant is UTC. `enters` is the hexagram (or hexagram.line) the body is in from that instant.",
                  "retrograde: the body came into it backward, from the hexagram or line after it.",
                  "The true node wobbles, so it can cross the same edge more than once."],
        "reading_steps": list(READING_STEPS),
    })
    return out


# ── the reading: Rudd beside the Gnostic Book of Changes ─────────────────────

_RUN = None     # Cypher runner, set by register_wheel: run(cypher, **params) -> list[dict]

RUDD_LEVELS = ("shadow", "gift", "siddhi")
RUDD_MODES = ("forms", "names", "all") + RUDD_LEVELS

# Rudd's reading of a line depends on the sphere. Sphere -> [(guide title starts with, chapter heading contains)].
SPHERE_GUIDES = {
    "life's work": [("Genius", "sphere of your life")],
    "evolution": [("Genius", "sphere of your evolution")],
    "radiance": [("Genius", "sphere of your radiance")],
    "purpose": [("Genius", "sphere of your purpose"), ("Love", "sphere of your purpose")],
    "attraction": [("Love", "sphere of attraction")],
    "iq": [("Love", "sphere of your iq")],
    "eq": [("Love", "sphere of your eq")],
    "sq": [("Love", "sphere of your sq")],
    "core": [("Love", "sphere of your core")],
    "vocation": [("Prosperity", "sphere of vocation")],
    "culture": [("Prosperity", "sphere of culture")],
    "brand": [("Prosperity", "sphere of your brand")],
    "pearl": [("Prosperity", "sphere of the pearl")],
}
_SPHERE_NAMES = {"life's work": "Life's Work", "iq": "IQ", "eq": "EQ", "sq": "SQ"}


def _sphere_key(sphere: str) -> str:
    key = str(sphere).strip().lower().replace("’", "'").replace("lifes work", "life's work")
    if key not in SPHERE_GUIDES:
        raise ValueError(f"no sphere called {sphere!r}; choose from "
                         + ", ".join(_SPHERE_NAMES.get(k, k.title()) for k in SPHERE_GUIDES))
    return key


def _join(texts: list[str]) -> str:
    """Chunks of one passage in reading order, with the overlap between neighbours taken out."""
    out = ""
    for t in texts:
        t = (t or "").strip()
        if not out:
            out = t
            continue
        cut = 0
        for size in range(min(len(out), len(t), 800), 20, -1):
            if out.endswith(t[:size]):
                cut = size
                break
        out += ("" if cut else "\n\n") + t[cut:]
    return out


_FORM_HEAD = re.compile(r"^\s*(?:REPRESSIVE|REACTIVE) NATURE\s*[–—-]\s*([^\n]+)\n+", re.I)


def _rudd_chapter(run, n: int) -> dict:
    """Rudd's chapter for Gene Key ``n`` from the graph, by level: {level: text}."""
    rows = run("""MATCH (i:Interpretation)
                  WHERE i.tradition = 'gene_keys' AND $n IN coalesce(i.gene_keys, [])
                  RETURN i.section AS section, i.text AS text, i.chunk_index AS x
                  ORDER BY i.chunk_index""", n=n)
    levels: dict[str, list[str]] = {}
    for r in rows:
        level = (r.get("section") or "").split("›")[-1].strip().lower()
        levels.setdefault(level, []).append(r.get("text") or "")
    return {k: _join(v) for k, v in levels.items()}


def _rudd_line(run, sphere_key: str, line: int) -> list[dict]:
    """Rudd's reading of ``line`` in a sphere, from his guides: [{guide, heading, text}]."""
    out = []
    for guide, marker in SPHERE_GUIDES[sphere_key]:
        rows = run("""MATCH (i:Interpretation)
                      WHERE i.tradition = 'gene_keys' AND i.source_title STARTS WITH $guide
                        AND toLower(replace(i.section, '’', "'")) CONTAINS $marker
                      RETURN i.source_title AS title, i.section AS section, i.text AS text, i.chunk_index AS x
                      ORDER BY i.chunk_index""", guide=guide, marker=marker)
        if not rows:
            continue
        title = rows[0].get("title") or guide
        head = re.compile(rf"^Line {line}\b")
        # The Love and Prosperity guides give each line its own section.
        own: dict[str, list[str]] = {}
        for r in rows:
            parts = [p.strip() for p in (r.get("section") or "").split("›")]
            if head.match(parts[-1]) and "wound" not in " ".join(parts[:-1]).lower():
                own.setdefault(parts[-1], []).append(r.get("text") or "")
        if own:
            for heading, texts in own.items():
                out.append({"guide": title, "heading": heading, "text": _join(texts)})
            continue
        # The Genius guide runs its six lines inside the sphere's chapter under "Line N – Name".
        start = re.compile(rf"(?m)^Line {line}\s*[–—-]\s*([^\n]+)$")
        nxt = re.compile(r"(?m)^Line [1-6]\s*[–—-]\s*[^\n]+$")
        best = None
        for r in rows:
            text = r.get("text") or ""
            m = start.search(text)
            if not m:
                continue
            after = nxt.search(text, m.end())
            body = text[m.end():after.start() if after else len(text)].strip()
            cand = (bool(after), len(body), m.group(1).strip(), body)
            if best is None or cand[:2] > best[:2]:
                best = cand
        if best:
            entry = {"guide": title, "heading": f"Line {line} – {best[2]}", "text": best[3]}
            if not best[0]:
                entry["note"] = "This passage ran to the end of its chunk and may continue."
            out.append(entry)
    return out


def _clip_head(text: str) -> tuple[Optional[str], str]:
    """("Reserved", body) from "REPRESSIVE NATURE – RESERVED\\n\\nbody"."""
    m = _FORM_HEAD.match(text or "")
    if not m:
        return None, (text or "").strip()
    return m.group(1).strip().title(), text[m.end():].strip()


RAVE_TITLE = "The Complete Rave I'Ching"
COMPANION_TITLE = "Rave I'Ching Line Companion"


def _ra(run, n: int, line: Optional[int], companion: bool) -> list[str]:
    """Ra Uru Hu's gate and line from the knowledge graph (graph/ingest_rave.py), planets as words."""
    rows = run("""MATCH (i:Interpretation {source_title: $t}) WHERE $n IN i.hexagrams
                  RETURN i.line AS line, i.line_name AS name, i.exalted AS exalted, i.detriment AS detriment,
                         i.text AS text ORDER BY i.chunk_index""", t=RAVE_TITLE, n=n)
    if not rows:
        return [f"[Gate {n} of the Rave I'Ching is not in the knowledge graph.]"]
    gate = next((r for r in rows if r["line"] is None), None)
    lines = {r["line"]: r for r in rows if r["line"]}
    parts = []
    if gate:
        text = gate["text"]
        parts.append(text if line is None else "\n".join(text.split("\n")[:3]))
    if line is None:
        def planets(r):
            got = [f"{r[k]} {w}" for k, w in (("exalted", "exalted"), ("detriment", "in detriment")) if r.get(k)]
            return ", ".join(got) or "no planet named"
        parts.append("Lines: " + "; ".join(f"{k} {lines[k]['name']} ({planets(lines[k])})" for k in sorted(lines)))
        parts.append("[Give line=1..6 for Ra's text of the line; companion=true adds his lecture on it.]")
        return parts
    if line in lines:
        parts.append(f"### Ra: line {line}, {lines[line]['name']}\n" + "\n".join(lines[line]["text"].split("\n")[1:]))
    if companion:
        talk = run("""MATCH (i:Interpretation {source_title: $t, line_key: $k})
                      RETURN i.text AS text ORDER BY i.chunk_index""", t=COMPANION_TITLE, k=f"{n}.{line}")
        parts.append(f"### Ra's lecture on the line (Line Companion)\n" + "\n\n".join(r["text"] for r in talk)
                     if talk else f"[No Line Companion passage for {n}.{line} is in the knowledge graph.]")
    else:
        parts.append("[Ra's lecture on this line is left out; companion=true adds it.]")
    return parts


def reading(hexagram: int, line: Optional[int] = None, sphere: Optional[str] = None, rudd: str = "forms",
            editor: bool = False, run=None, companion: bool = False, polarity: bool = False) -> str:
    """Rudd's Gene Key, Ra Uru Hu's gate and The Gnostic Book of Changes for one hexagram and line, as text.

    rudd: "forms" (the names and the two shadow forms), "names", "shadow", "gift", "siddhi" or "all".
    editor: add the Gnostic editor's judgment and notes on the hexagram.
    companion: add Ra's lecture on the line from the Line Companion.
    polarity: add the default reading of the polarity hexagram at the same line.
    """
    n = int(hexagram)
    if not 1 <= n <= 64:
        raise ValueError(f"hexagram must be a number from 1 to 64, not {hexagram!r}")
    if line is not None and not 1 <= int(line) <= 6:
        raise ValueError(f"line must be a number from 1 to 6, not {line!r}")
    line = int(line) if line is not None else None
    mode = str(rudd or "forms").strip().lower()
    if mode not in RUDD_MODES:
        raise ValueError(f"rudd is one of: {', '.join(RUDD_MODES)}")
    sphere_key = _sphere_key(sphere) if sphere else None
    run = run or _RUN
    fig = _figure(n)
    pol = fig["polarity"]

    head = f"# Hexagram {n}, {fig['title']}" + (f", line {line}" if line else "")
    parts = [head, f"{fig['trigrams']}. Polarity: hexagram {pol}, {_figure(pol)['title']}."]

    # ── Rudd ──
    names = _RUDD.get(n) or {}
    parts.append(f"## Rudd: Gene Key {n}")
    chapter: dict = {}
    problem = None
    if mode != "names" or sphere_key:
        if run is None:
            problem = "The knowledge graph is not connected here, so Rudd's text is not included."
        else:
            try:
                if mode != "names":
                    chapter = _rudd_chapter(run, n)
            except Exception as ex:
                problem = f"Rudd's text could not be read from the knowledge graph ({ex})."
    rep_name, rep_text = _clip_head(chapter.get("repressive", ""))
    rea_name, rea_text = _clip_head(chapter.get("reactive", ""))
    if names:
        shadow = f"Shadow: {names['shadow']}"
        if rep_name and rea_name:
            shadow += f" (repressive: {rep_name}; reactive: {rea_name})"
        parts.append(f"{shadow}. Gift: {names['gift']}. Siddhi: {names['siddhi']}.")
    if problem:
        parts.append(f"[{problem}]")
    if mode in ("forms", "shadow", "all"):
        if mode != "forms" and chapter.get("shadow"):
            parts.append(f"### The shadow\n{chapter['shadow']}")
        if rep_text:
            parts.append(f"### Repressive nature: {rep_name or ''}\n{rep_text}")
        if rea_text:
            parts.append(f"### Reactive nature: {rea_name or ''}\n{rea_text}")
    for level in ("gift", "siddhi"):
        if mode in (level, "all") and chapter.get(level):
            parts.append(f"### The {level}\n{chapter[level]}")
    if mode != "names" and not problem:
        held = [lv for lv in RUDD_LEVELS if chapter.get(lv) and mode not in (lv, "all")]
        if held:
            sizes = ", ".join(f"{lv} {len(chapter[lv]):,}" for lv in held)
            parts.append(f"[Rudd's chapter has more, in characters: {sizes}. "
                         f"get_wheel_reading({n}, rudd='{held[0]}') returns one level whole; 'all' returns the chapter.]")
        elif not chapter:
            parts.append(f"[No chapter for Gene Key {n} was found in the knowledge graph.]")

    if sphere_key:
        label = _SPHERE_NAMES.get(sphere_key, sphere_key.title())
        if line is None:
            parts.append(f"[Rudd reads a sphere by its line: give line=1..6 with sphere='{label}'.]")
        elif run is not None:
            try:
                found = _rudd_line(run, sphere_key, line)
            except Exception as ex:
                found = []
                parts.append(f"[Rudd's line reading could not be read from the knowledge graph ({ex}).]")
            for f in found:
                note = f"\n[{f['note']}]" if f.get("note") else ""
                parts.append(f"### Rudd: line {line} in the sphere of {label}\n"
                             f"{f['guide']}: {f['heading']}\n\n{f['text']}{note}")
            if not found:
                parts.append(f"[No line {line} passage for the sphere of {label} was found in Rudd's guides in the graph.]")

    # ── Ra Uru Hu ──
    parts.append(f"## Ra Uru Hu: gate {n} (Rave I'Ching)")
    if run is None:
        parts.append("[The knowledge graph is not connected here, so Ra's text is not included.]")
    else:
        try:
            parts += _ra(run, n, line, companion)
        except Exception as ex:
            parts.append(f"[Ra's text could not be read from the knowledge graph ({ex}).]")

    # ── The Gnostic Book of Changes ──
    h = load_gnostic().get(n)
    if h is None:
        parts.append(f"[Hexagram {n} is not in The Gnostic Book of Changes data.]")
        return "\n\n".join(parts).replace(" -- ", " — ")
    parts.append(f"## The Gnostic Book of Changes: {n}, {h['title']}")

    def wb(items):
        return next((t["text"] for t in items or [] if t.get("source") == "Wilhelm/Baynes"),
                    (items or [{}])[0].get("text", ""))
    if h.get("judgment"):
        parts.append(f"Judgment (Wilhelm/Baynes): {wb(h['judgment'])}")
    if h.get("image"):
        parts.append(f"Image (Wilhelm/Baynes): {wb(h['image'])}")
    if line:
        l = h["lines"][line - 1]
        parts.append(f"### Line {line}\n" + "\n".join(f"{t['source']}: {t['text']}" for t in l.get("translations", [])))
        if l.get("commentary"):
            parts.append("Commentary\n\n" + _blocks(l["commentary"]))
        if l.get("notes"):
            parts.append("Notes on the line\n\n" + _blocks(l["notes"]))
    else:
        parts.append("[Give line=1..6 for the line's text, commentary and notes.]")
    if editor:
        parts.append(f"### The editor on the hexagram\nEditor's judgment: {h.get('editorJudgment', '')}\n\n{h.get('superiorMan', '')}")
        if h.get("notes"):
            parts.append(_blocks(h["notes"]))
    else:
        parts.append("[The editor's judgment and notes on the hexagram are left out; editor=true adds them.]")
    if polarity:
        # The polarity sits opposite on the wheel, so a planet's opposite point falls on the same line of it.
        parts.append("---\n\nThe polarity, read the same way:\n\n" + reading(pol, line, run=run))
    else:
        parts.append(f"[The polarity, hexagram {pol}, is named above but not read; polarity=true adds its reading.]")
    return "\n\n".join(p for p in parts if p).replace(" -- ", " — ")


# ── tools ────────────────────────────────────────────────────────────────────

def _err(ex: Exception) -> str:
    return json.dumps({"error": str(ex)})


async def get_hexagram_at(longitude: Optional[float] = None, sign: Optional[str] = None,
                          degree: Optional[float] = None, pin: Optional[str] = None) -> str:
    """Any point of the zodiac as a hexagram and a line, on the 64-hexagram wheel Gene Keys shares with Human Design: 64 slices of 5.625° from hexagram 41 at 2°00' Aquarius, six lines of 0.9375° each. Use it for any point you already have a longitude for (a lot, a midpoint, an angle, a progressed or directed planet). The reply names the hexagram by its Gnostic Book of Changes title with its trigrams, polarity and Rudd's shadow / gift / siddhi, and `read` gives the calls that fetch the texts: read them before interpreting.

    Args:
        longitude: Ecliptic longitude, 0 to 360 (tropical). Or give sign and degree
        sign: Zodiac sign, e.g. "Taurus"
        degree: Degrees into the sign, 0 up to 30, decimal (11°05' is 11.08)
        pin: Where hexagram 41 begins. Default 2° Aquarius, the Gene Keys layout. A longitude or "15 Aquarius" turns the wheel
    """
    try:
        if longitude is None:
            if sign is None:
                raise ValueError("give a longitude, or a sign and a degree")
            longitude = to_longitude(sign, degree or 0.0)
        p = place(longitude, pin)
        return json.dumps({**p, "read": _read(p), "wheel": wheel_info(pin), "reading_steps": list(READING_STEPS)})
    except Exception as ex:
        return _err(ex)


async def get_wheel_sky(datetime: Optional[str] = None, name: Optional[str] = None, lat: Optional[float] = None,
                        lon: Optional[float] = None, pin: Optional[str] = None) -> str:
    """The sky on the 64-hexagram wheel at any moment, past, present or future: Sun, Earth, Moon, the nodes, Mercury to Pluto and Chiron, each with its hexagram and line (Gene Keys layout, hexagram 41 at 2°00' Aquarius). With a stored chart name, each body says which of that chart's spheres it is standing in, and `live_spheres` lists them. With lat and lon, the Ascendant and Midheaven are added. Follow `reading_steps`: fetch Rudd and the Gnostic Book of Changes for a hexagram before interpreting it, and reflect what lands.

    Args:
        datetime: The instant, ISO 8601 (offset or Z honored; naive = America/New_York). Default now
        name: Stored chart name, to mark the bodies standing in that chart's spheres
        lat: Latitude in degrees, with lon, for the Ascendant and Midheaven
        lon: Longitude in degrees, east positive
        pin: Where hexagram 41 begins. Default 2° Aquarius. A longitude or "15 Aquarius" turns the wheel
    """
    try:
        return json.dumps(await asyncio.to_thread(sky, datetime, name, lat, lon, pin))
    except Exception as ex:
        return _err(ex)


async def get_wheel_profile(name: str, pin: Optional[str] = None) -> str:
    """A stored chart on the 64-hexagram wheel, as Gene Keys lays it out: every body at birth and at the prenatal point (the Sun 88° of arc before birth), each with its hexagram and line, and Rudd's eleven spheres (Life's Work, Evolution, Radiance, Purpose, Attraction, IQ, EQ, SQ, Core, Culture, Pearl) drawn from them. A sphere close to a line edge says how many minutes of birth time it can bear. Each sphere's `read` gives the calls that fetch Rudd and the Gnostic Book of Changes for it: read them before interpreting, and reflect what lands.

    Args:
        name: Stored chart name (e.g. 'chris')
        pin: Where hexagram 41 begins. Default 2° Aquarius, the Gene Keys layout. A longitude or "15 Aquarius" turns the wheel
    """
    try:
        return json.dumps(await asyncio.to_thread(profile, name, pin))
    except Exception as ex:
        return _err(ex)


async def get_wheel_timing(start: Optional[str] = None, end: Optional[str] = None, bodies: Optional[str] = None,
                           level: str = "hexagram", name: Optional[str] = None, pin: Optional[str] = None) -> str:
    """When the Moon, the Sun or any planet enters each hexagram (or each line) of the 64-hexagram wheel over a window of time, with the Moon's phases in that window and the hexagram and line the Moon and Sun hold at each. With no arguments: the Sun and Moon by hexagram for the next lunation. With a stored chart name, every entry into one of that chart's spheres is marked. The Moon takes about 10 hours a hexagram and 1.7 hours a line; the Sun about 5.7 days and 23 hours. Read a hexagram with get_wheel_reading before interpreting it.

    Args:
        start: Window start, ISO 8601 (offset or Z honored; naive = America/New_York). Default now
        end: Window end, exclusive. Default one lunation (29.53 days) after start
        bodies: Comma separated, from Sun, Earth, Moon, North Node, South Node, Mercury, Venus, Mars, Jupiter, Saturn, Uranus, Neptune, Pluto, Chiron, or "all". Default "Sun,Moon"
        level: "hexagram" (default) or "line"
        name: Stored chart name, to mark entries into that chart's spheres
        pin: Where hexagram 41 begins. Default 2° Aquarius. A longitude or "15 Aquarius" turns the wheel
    """
    try:
        return json.dumps(await asyncio.to_thread(timing, start, end, bodies, level, name, pin))
    except Exception as ex:
        return _err(ex)


async def get_wheel_reading(hexagram: int, line: Optional[int] = None, sphere: Optional[str] = None,
                            rudd: str = "forms", editor: bool = False, companion: bool = False,
                            polarity: bool = False) -> str:
    """What a hexagram and line of the wheel mean, from the sources: Rudd's Gene Key, Ra Uru Hu's gate (Rave I'Ching: channel, centre, circuit, and for each line the planet that exalts it and the planet in detriment) and the same hexagram and line in The Gnostic Book of Changes, side by side. Rudd: the shadow, gift and siddhi names and the two shadow forms (repressive and reactive nature) in his words; with `sphere`, his reading of that line in that sphere from the Genius, Love and Prosperity guides, since in Rudd a line's theme depends on the sphere. Gnostic: the judgment and image, and for the line every translation, the commentary and the notes (Siu, Wing, the editor, the lettered readings). The texts are quoted, not interpreted: keep the two voices apart when reading them to the person.

    Args:
        hexagram: King Wen number, 1 to 64
        line: 1 to 6. Without it the Gnostic part gives the hexagram only
        sphere: Life's Work, Evolution, Radiance, Purpose, Attraction, IQ, EQ, SQ, Core, Vocation, Culture, Brand or Pearl; adds Rudd's reading of the line in that sphere
        rudd: How much of Rudd's chapter: "forms" (default: names and the two shadow forms), "names", "shadow", "gift", "siddhi" (one level whole, long) or "all"
        editor: Add the Gnostic editor's judgment and notes on the hexagram (default false)
        companion: Add Ra Uru Hu's lecture on the line from the Line Companion (long; default false)
        polarity: Add the reading of the polarity hexagram (the one opposite on the wheel, always named at the top) at the same line, from the same three sources (doubles the length; default false)
    """
    try:
        return await asyncio.to_thread(reading, hexagram, line, sphere, rudd, editor, None, companion, polarity)
    except Exception as ex:
        return _err(ex)


TOOLS = (get_hexagram_at, get_wheel_sky, get_wheel_profile, get_wheel_timing, get_wheel_reading)


def register_wheel(mcp, run=None) -> None:
    """Add the wheel tools; ``run(cypher, **params)`` reads Rudd's text from the knowledge graph."""
    global _RUN
    if run is not None:
        _RUN = run
    for fn in TOOLS:
        mcp.tool()(fn)


if __name__ == "__main__":
    import sys

    arg = sys.argv[1] if len(sys.argv) > 1 else None
    try:
        result = place(float(arg))
    except (TypeError, ValueError):
        result = profile(arg) if arg else sky()
    print(json.dumps(result, indent=1))
