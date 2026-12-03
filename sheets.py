"""Sheets: a life or a season as one finished table, joined here and not by the reader.

life_sheet   one row per Ki year or month: number, figure, profection (and the lord of the month), releasing 1-2, time lords, double-lit
day_sheet    one row per local day: principal and inner, lords of the month and day, releasing 3-4, Moon, Sun on natal lines, transits, traces
place_events dated events laid on both, and grouped along the six lines of the circuit
"""
import json
from datetime import datetime, timedelta
from typing import Optional, Union

import ephemeris as eph
import octave_engine as E
import ki_solar
import patterns
import sky
import wheel
import zr
from ki_levels import personal_stack

# The six lines of the circuit (octave.py): interval traces stay inside one run of nine, octave traces leave it.
TRACE = {1: (4, "interval"), 4: (2, "octave"), 2: (8, "interval"), 8: (5, "octave"), 5: (7, "interval"), 7: (1, "octave")}
TRACE_FROM = {to: (frm, kind) for frm, (to, kind) in TRACE.items()}
MAX_ROWS = {"year": 150, "month": 240}
MAX_DAYS = 400
DAY_BODIES = ("Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "North Node")


class _Life:
    def __init__(self, name: str, tz: Optional[str] = None):
        self.name = name.lower()
        self.chart = eph._load_chart(self.name)
        self.zone = eph.chart_tz(self.chart, tz)
        self.natal = E.natal_of(self.chart["birthData"]["date"])
        birth = wheel._chart_jd(self.chart)
        self.keys = {  # every body's hexagram.line at birth and at the prenatal moment (Sun 88° before)
            "natal": {r["body"]: r["key"] for r in wheel._bodies(birth, None)},
            "prenatal": {r["body"]: r["key"] for r in wheel._bodies(wheel.prenatal_jd(birth), None)},
        }
        self.signs = {}
        for p in self.chart["planets"]:
            self.signs.setdefault(p.get("sign"), []).append(p["name"])

    def jd(self, s: str) -> float:
        s = str(s).strip()
        return eph.parse_local(s + "-07-01" if len(s) == 4 and s.isdigit() else s, self.zone)

    def local(self, dt: datetime) -> datetime:
        return dt.astimezone(self.zone)

    def naive(self, dt: datetime) -> datetime:
        """Releasing runs on the birth place's wall clock, without a zone."""
        return self.local(dt).replace(tzinfo=None)

    def head(self) -> dict:
        return {"name": self.name, "timezone": str(self.zone),
                "natal": {"principal": self.natal["year"], "inner": self.natal["month"]}}


def _fig(f) -> Optional[dict]:
    if f is None:
        return None
    # The Gnostic Book of Changes title, as the wheel tools give it; not Wilhelm's.
    out = {"n": f.n, "name": wheel._figure(f.n)["title"], "trigrams": f"{f.up.source} over {f.lo.source}"}
    borrowed = {side: r.inherited for side, r in (("upper", f.up), ("lower", f.lo)) if r.inherited}
    if borrowed:
        out["five_borrowed_from"] = borrowed
    return out


def _zr(life: _Life, start: datetime, end: datetime, levels) -> list:
    """Releasing periods of both lots overlapping [start, end), flat and in time order per lot and level."""
    out = []
    for lot in ("spirit", "fortune"):
        got = zr.zr_periods_for_chart(life.chart, life.naive(start), life.naive(end), lot, levels)
        for periods in got.values():
            for q in periods:
                row = {"lot": lot, "level": q.level, "sign": q.sign, "ruler": q.ruler,
                       "from": q.start, "to": q.end}
                if q.peak_type:
                    row["peak"] = q.peak_type
                if q.is_loosing_of_bond:
                    row["loosing"] = True
                if q.loosing_at:
                    row["loosing_at"] = q.loosing_at
                out.append(row)
    return out


def _overlapping(periods: list, a: datetime, b: datetime) -> list:
    return [q for q in periods if q["from"] < b and (q["to"] is None or q["to"] > a)]


def _lines(periods: list, a: datetime, b: datetime, when: int = 10) -> list:
    """Releasing periods as one line each, which is a third the size of a record per period.
    A period's loosing is the moment its own sub-periods loose the bond, so it is named by their level."""
    out = []
    for q in periods:
        s = f"{q['lot']} L{q['level']} {q['sign']} ({q['ruler']}) {str(q['from'])[:10]} to {str(q['to'])[:10] if q['to'] else '?'}"
        if q.get("peak"):
            s += f", {q['peak']}"
        if q.get("loosing"):
            s += ", loosed"
        if q.get("loosing_at") and a <= q["loosing_at"] < b:
            s += f", level {q['level'] + 1} loosing of the bond {str(q['loosing_at'])[:when]}"
        out.append(s)
    return out


def _profections(life: _Life, start: datetime, end: datetime) -> list:
    """The profection years a period touches: one, or two with the birthday that divides them."""
    first = sky._profection_at(ki_solar.dt_to_jd(start), life.chart)
    last = sky._profection_at(ki_solar.dt_to_jd(end - timedelta(minutes=1)), life.chart)
    out = [{"age": first["age"], "sign": first["sign"], "lord": first["lord_of_year"]}]
    if last["age"] != first["age"]:
        birth = sky._birth_dt(life.chart)
        out.append({"age": last["age"], "sign": last["sign"], "lord": last["lord_of_year"],
                    "from": _birthday_in(life, end, birth)})
    return out


def _birthday_in(life: _Life, end: datetime, birth: datetime) -> str:
    """The birthday inside the period, as a date."""
    e = life.local(end)
    y = e.year if (e.month, e.day) > (birth.month, birth.day) else e.year - 1
    return f"{y:04d}-{birth.month:02d}-{birth.day:02d}"


def _anniversary(birth: datetime, year: int) -> datetime:
    try:
        return birth.replace(year=year)
    except ValueError:   # born 29 February
        return birth.replace(year=year, month=3, day=1)


def _lords(life: _Life, dt: datetime) -> dict:
    """Profection lords of the month and of the day at an instant. The month is a twelfth of the
    profection year, counted from the year's sign at the birthday; the day is a twelfth of that
    month (about two and a half days), counted from the month's sign (Valens)."""
    birth = sky._birth_dt(life.chart)
    dt = dt.astimezone(birth.tzinfo)
    start = _anniversary(birth, dt.year)
    if start > dt:
        start = _anniversary(birth, dt.year - 1)
    end = _anniversary(birth, start.year + 1)
    year_sign = sky.SIGN_NAMES.index(sky._profection_at(ki_solar.dt_to_jd(dt), life.chart)["sign"])
    step = (end - start) / 12
    m = min(int((dt - start) / step), 11)
    m0 = start + m * step
    d = min(int((dt - m0) / (step / 12)), 11)
    d0 = m0 + d * (step / 12)
    out = {}
    for key, idx, a, b in (("month", year_sign + m, m0, m0 + step), ("day", year_sign + m + d, d0, d0 + step / 12)):
        sign = sky.SIGN_NAMES[idx % 12]
        out[key] = {"sign": sign, "lord": zr.get_ruler(sign), "_from": a, "_to": b}
    return out


def _lord_line(life: _Life, lord: dict, fmt: str) -> str:
    return f"{lord['lord']} ({lord['sign']}, from {life.local(lord['_from']).strftime(fmt)})"


def _time_lords(life: _Life, profs: list, releasing: list, levels=(2,)) -> dict:
    """planet -> why it is a time lord in this period."""
    lords: dict[str, list] = {}

    def add(planet, role):
        if role not in lords.setdefault(planet, []):
            lords[planet].append(role)

    for p in profs:
        add(p["lord"], f"profection lord (age {p['age']}, {p['sign']})")
    for q in releasing:
        if q["level"] not in levels:
            continue
        lot = q["lot"].capitalize()
        add(q["ruler"], f"rules {lot} level {q['level']} {q['sign']}")
        for planet in life.signs.get(q["sign"], []):
            add(planet, f"in {lot} level {q['level']} {q['sign']}")
    return lords


def _double_lit(life: _Life, fig, lords: dict) -> list:
    """Time lords whose natal or prenatal hexagram is the year figure."""
    out = []
    for planet, roles in lords.items():
        for moment in ("natal", "prenatal"):
            key = life.keys[moment].get(planet)
            if key and fig is not None and int(key.split(".")[0]) == fig.n:
                out.append({"planet": planet, "hexagram": f"{moment} {key}", "as": roles})
    return out


def life_sheet(name: str, start: str, end: str, level: str = "year", tz: Optional[str] = None) -> dict:
    if level not in MAX_ROWS:
        raise ValueError("level must be year or month")
    life = _Life(name, tz)
    i0, i1 = (ki_solar.period_index(life.jd(s), level) for s in (start, end))
    if i1 < i0:
        raise ValueError("end must be after start")
    if i1 - i0 + 1 > MAX_ROWS[level]:
        raise ValueError(f"at most {MAX_ROWS[level]} {level}s per call")
    periods = [E.period(level, i, life.natal["year"]) for i in range(i0, i1 + 1)]
    releasing = _zr(life, periods[0].start, periods[-1].end, (1, 2))
    rows = []
    for p in periods:
        a, b = life.naive(p.start), life.naive(p.end)
        rel = _overlapping(releasing, a, b)
        profs = _profections(life, p.start, p.end)
        lords = _time_lords(life, profs, rel)
        row = {"period": p.idx if level == "year" else life.local(p.start).strftime("%Y-%m"),
               "from": str(a)[:10], "to": str(b)[:10], "number": p.number, "global": p.global_number}
        if level == "year":
            row["great_year"] = p.pstack["great_year"]
        else:
            row["year"] = p.pstack["year"]
            months, at = [], p.start
            while at < p.end:   # one or two profection months touch a Ki month
                lord = _lords(life, at)["month"]
                months.append(lord)
                lords.setdefault(lord["lord"], []).append(f"lord of the month ({lord['sign']})")
                at = lord["_to"]
            row["lord_of_month"] = [_lord_line(life, m, "%Y-%m-%d") for m in months]
            row["lords_on_figure"] = _double_lit(life, p.fig, lords)   # the matches, not a double-lit call
        row.update(figure=_fig(p.fig), profection=profs, releasing=_lines(rel, a, b), time_lords=lords)
        if level == "year":
            row["double_lit"] = _double_lit(life, p.fig, lords)
        rows.append(row)
    return {**life.head(), "level": level, "hexagrams": life.keys,
            "note": "figure is the level's trigram over its container's; double_lit is year level only; "
                    "lords_on_figure lists matches at month level and is not a double-lit call",
            "rows": rows}


# ── The day sheet ──

def _day_periods(life: _Life, i0: int, i1: int) -> dict:
    return {i: E.period("day", i, life.natal["year"]) for i in range(i0, i1 + 1)}


def _inner(life: _Life, p) -> dict:
    stack = personal_stack(life.natal["month"], p.gstack)
    return {"number": stack["day"], "figure": _fig(E.figure(stack, "day"))}


def _trace(row_date: dict, days: dict, idx: int) -> Optional[dict]:
    """Where the day's two lines land and come from: the nearest day carrying the other end's number,
    dated as the row that carries it (the local day whose noon falls in that Ki day)."""
    n = days[idx].number
    out = {}
    for label, table, step in (("to", TRACE, 1), ("from", TRACE_FROM, -1)):
        if n not in table:
            continue
        other, kind = table[n]
        for off in range(1, 10):
            q = days.get(idx + step * off)
            if q is not None and q.number == other and q.idx in row_date:
                out[label] = {"number": other, "kind": kind, "date": row_date[q.idx]}
                break
    return out or None


def day_sheet(name: str, start: str, end: str, tz: Optional[str] = None) -> dict:
    life = _Life(name, tz)
    d0 = datetime.fromisoformat(str(start).strip()[:10]).replace(tzinfo=life.zone)
    d1 = datetime.fromisoformat(str(end).strip()[:10]).replace(tzinfo=life.zone)
    n = (d1 - d0).days + 1
    if n < 1:
        raise ValueError("end must not be before start")
    if n > MAX_DAYS:
        raise ValueError(f"at most {MAX_DAYS} days per call")
    noons = [d0 + timedelta(days=i, hours=12) for i in range(n)]
    idx = [ki_solar.period_index(ki_solar.dt_to_jd(t), "day") for t in noons]
    days = _day_periods(life, idx[0] - 9, idx[-1] + 9)   # nine either side, for the traces
    row_date = {}
    for k in range(-11, n + 11):
        t = d0 + timedelta(days=k, hours=12)
        row_date.setdefault(ki_solar.period_index(ki_solar.dt_to_jd(t), "day"), t.strftime("%Y-%m-%d"))
    releasing = _zr(life, d0, d1 + timedelta(days=1), (3, 4))
    transits: dict[str, list] = {}
    stop = (d1 + timedelta(days=1)).strftime("%Y-%m-%d")
    for body in DAY_BODIES:
        for t in eph.find_transits(life.name, d0.strftime("%Y-%m-%d"), stop, transit_planet=body, tz=str(life.zone))["passes"]:
            transits.setdefault(t["date"][:10], []).append(
                f"{t['date'][11:]} {t['transit']} {t['aspect']} {t['natal']}" + (" (retrograde)" if t.get("retrograde") else ""))
    lines = {}
    for moment, keys in life.keys.items():
        for body, key in keys.items():
            lines.setdefault(key, []).append(f"{moment} {body}")
    rows = []
    for noon, i in zip(noons, idx):
        p = days[i]
        a, b = noon - timedelta(hours=12), noon + timedelta(hours=12)
        jd = ki_solar.dt_to_jd(noon)
        row = {"date": noon.strftime("%Y-%m-%d"),
               "principal": {"number": p.number, "figure": _fig(p.fig)}, "inner": _inner(life, p)}
        for edge in (p.start, p.end):
            if edge is not None and a < edge < b:
                row["ki_day_changes_at"] = life.local(edge).strftime("%H:%M")
        at = life.naive(noon)
        at_noon = _overlapping(releasing, at, at + timedelta(seconds=1))
        row["releasing"] = _lines(at_noon, life.naive(a), life.naive(b), 16)
        now = _lords(life, noon)
        row["lord_of_month"] = _lord_line(life, now["month"], "%Y-%m-%d")
        row["lord_of_day"] = _lord_line(life, now["day"], "%Y-%m-%d %H:%M")
        lords = _time_lords(life, [], at_noon, (3, 4))
        for key in ("month", "day"):
            lords.setdefault(now[key]["lord"], []).append(f"lord of the {key} ({now[key]['sign']})")
        on = {"principal": _double_lit(life, p.fig, lords),
              "inner": _double_lit(life, E.figure(personal_stack(life.natal["month"], p.gstack), "day"), lords)}
        if any(on.values()):
            row["lords_on_figure"] = {k: v for k, v in on.items() if v}
        moon = sky._moon_at(jd)
        row["moon"] = {"sign": moon["sign"], "phase": moon["phase"],
                       "hexagram": wheel.place(eph._get_lon(jd, eph.PLANET_IDS["Moon"]))["key"]}
        sun = [wheel.place(eph._get_lon(ki_solar.dt_to_jd(t), eph.PLANET_IDS["Sun"]))["key"] for t in (a, noon, b)]
        row["sun"] = sun[1]
        on = {k: lines[k] for k in dict.fromkeys(sun) if k in lines}
        if on:
            row["sun_on_natal_line"] = on
        if row["date"] in transits:
            row["transits"] = transits[row["date"]]
        trace = _trace(row_date, days, i)
        if trace:
            row["trace"] = trace
        rows.append(row)
    return {**life.head(), "note": "numbers, Moon and releasing are read at local noon; the Moon is left out of transits",
            "rows": rows}


# ── Events ──

def _listed(v) -> list:
    return json.loads(v) if isinstance(v, str) else list(v or [])


def place_events(name: str, events, scores=None, tz: Optional[str] = None) -> dict:
    events, scores = _listed(events), _listed(scores)
    if not events:
        raise ValueError("events is empty")
    life = _Life(name, tz)
    placed, by_year = [], {}
    for ev in sorted(events, key=lambda e: e["date"]):
        jd = life.jd(ev["date"])
        year = E.period("year", ki_solar.period_index(jd, "year"), life.natal["year"])
        out = {"date": ev["date"], "label": ev.get("label", ""), "ki_year": year.idx,
               "year": {"number": year.number, "figure": _fig(year.fig)}}
        if len(str(ev["date"]).strip()) > 7:   # a year or a month alone has no day to read
            day = E.period("day", ki_solar.period_index(jd + 0.5, "day"), life.natal["year"])
            out["day"] = {"principal": {"number": day.number, "figure": _fig(day.fig)}, "inner": _inner(life, day)}
        placed.append(out)
        by_year.setdefault(year.idx, []).append(f"{ev['date']} {ev.get('label', '')}".strip())

    given = {(str(s["line"]).replace("→", "->").replace(" ", ""), str(s["start_period"])): s for s in scores}
    pairs = {f"{a}->{b}": {"kind": kind, "pairs": []} for a, (b, kind) in TRACE.items()}
    first, last = min(by_year), max(by_year)
    numbers = {i: E.period("year", i, life.natal["year"]).number for i in range(first - 9, last + 10)}
    for i in range(first - 9, last + 1):
        if numbers[i] not in TRACE:
            continue
        to, _kind = TRACE[numbers[i]]
        land = next((j for j in range(i + 1, i + 10) if numbers.get(j) == to), None)
        if land is None or not (by_year.get(i) or by_year.get(land)):
            continue
        line = f"{numbers[i]}->{to}"
        pair = {"start": {"ki_year": i, "events": by_year.get(i, [])},
                "landing": {"ki_year": land, "events": by_year.get(land, [])}}
        s = given.get((line, str(i)))
        if s:
            pair["score"] = s["score"]
            if s.get("note"):
                pair["note"] = s["note"]
            pid = f"trace {line}"
            patterns.define(pid, f"The {numbers[i]} year and the {to} year it lands on answer each other.", "year")
            patterns.log(pid, life.name, str(i), s["score"], s.get("note"))
        elif not (by_year.get(i) and by_year.get(land)):
            pair["score"] = "quiet"
        pairs[line]["pairs"].append(pair)
    sheet = life_sheet(name, str(first), str(last), "year", tz)
    lit = {r["period"]: r["double_lit"] for r in sheet["rows"] if r["double_lit"]}
    for out in placed:
        if out["ki_year"] in lit:
            out["year"]["double_lit"] = lit[out["ki_year"]]
    return {**life.head(), "events": placed, "trace_pairs": pairs,
            "note": "a pair with an event at one end only is quiet; strong or loose is the reader's call, passed in scores"}


def register_sheets(mcp) -> None:
    def _j(fn, *a):
        try:
            return json.dumps(fn(*a), separators=(",", ":"), default=str)  # sheets are long; no indent
        except Exception as ex:
            return json.dumps({"error": str(ex)})

    @mcp.tool()
    async def get_life_sheet(name: str, start: str, end: str, level: str = "year", tz: Optional[str] = None) -> str:
        """A life as one table: a row per Ki year (or month) with the personal number, the figure and whether a 5 borrowed, the profection lord (and at month level the lord of the month), zodiacal releasing levels 1-2 for both lots with peaks and loosings, the time lords, and the double-lit flag.

        Double-lit (year level only): the year figure is the natal or prenatal hexagram of one of that
        year's time lords (the profection lord, the rulers of the level 2 signs from Spirit and Fortune,
        and natal planets in those signs). Every body's natal and prenatal hexagram is listed once, under "hexagrams".

        Args:
            name: Chart name (e.g. 'darwin')
            start: First year or date (e.g. '1840' or '1840-03-01')
            end: Last year or date
            level: year (default, up to 150 rows) or month (up to 240 rows)
            tz: Timezone for dates (default: the chart's birth timezone)
        """
        return _j(life_sheet, name, start, end, level, tz)

    @mcp.tool()
    async def get_day_sheet(name: str, start: str, end: str, tz: Optional[str] = None) -> str:
        """A season as one table: a row per local day with the principal and inner day numbers and figures, the profection lords of the month and of the day (a twelfth of the year, and a twelfth of that, about two and a half days), zodiacal releasing levels 3-4, the Moon's sign, phase and hexagram, natal lines the Sun stands on, exact transits, and the dates the day's traces land on and come from.

        Args:
            name: Chart name
            start: First local date (YYYY-MM-DD)
            end: Last local date; at most 400 days
            tz: Timezone for the days (default: the chart's birth timezone)
        """
        return _j(day_sheet, name, start, end, tz)

    @mcp.tool(name="place_events")   # named apart: an inner place_events would shadow the function it calls
    async def place_events_tool(name: str, events: Union[list, str], scores: Union[list, str, None] = None,
                           tz: Optional[str] = None) -> str:
        """Lay dated events on a life: each event's year and day numbers and figures (and double-lit time lords), and the events grouped along the six lines of the circuit (1->4, 4->2, 2->8, 8->5, 5->7, 7->1) as what happened at the start against what happened where it lands.

        A pair with an event at one end only is marked quiet. Strong or loose is your call: pass it in
        scores and it is returned in the table and kept in the pattern log (pattern 'trace 1->4' and so on).

        Args:
            name: Chart name
            events: List of {"date": "YYYY-MM-DD" (or YYYY-MM, or YYYY), "label": "..."}
            scores: Optional list of {"line": "5->7", "start_period": 1848, "score": "strong", "note": "..."}
            tz: Timezone for dates (default: the chart's birth timezone)
        """
        return _j(place_events, name, events, scores, tz)
