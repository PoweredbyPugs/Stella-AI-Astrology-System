"""Journals: dated diary entries kept per chart, so a pass can resume in another chat.

charts/journals/<name>.json: {sources: {source: {date_offset_days, note}}, entries: [{date, source, text, written}]}.
``date`` is the day the entry is about; ``written`` is the date printed on it. A diary that is dated the day
after the day it describes has date_offset_days = -1, recorded once for the source.
"""
import html
import json
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional, Union

from stella_config import STELLA_DIR

DIR = STELLA_DIR / "charts" / "journals"


def _path(name: str) -> Path:
    return DIR / f"{name.lower()}.json"


def _load(name: str) -> dict:
    p = _path(name)
    return json.loads(p.read_text()) if p.exists() else {"sources": {}, "entries": []}


def add(name: str, entries, source: str, date_offset_days: Optional[int] = None, note: Optional[str] = None) -> dict:
    entries = json.loads(entries) if isinstance(entries, str) else list(entries or [])
    j = _load(name)
    src = j["sources"].setdefault(source, {"date_offset_days": 0})
    if date_offset_days is not None:
        src["date_offset_days"] = int(date_offset_days)
    if note:
        src["note"] = note
    off = timedelta(days=src["date_offset_days"])
    new = {}
    for e in entries:
        written = date.fromisoformat(str(e["date"])[:10])
        if not str(e.get("text", "")).strip():
            raise ValueError(f"entry {e['date']} has no text")
        new[str(written + off)] = {"date": str(written + off), "source": source, "text": e["text"],
                                   "written": str(written)}
    # the same day from the same source is the same entry: the later text replaces it
    j["entries"] = [e for e in j["entries"] if not (e["source"] == source and e["date"] in new)] + list(new.values())
    j["entries"].sort(key=lambda e: (e["date"], e["source"]))
    DIR.mkdir(parents=True, exist_ok=True)
    tmp = _path(name).with_suffix(".tmp")
    tmp.write_text(json.dumps(j, indent=2))
    tmp.replace(_path(name))
    return {"name": name.lower(), "source": source, "date_offset_days": src["date_offset_days"],
            "stored": len(new), "total": len(j["entries"])}


def get(name: str, start: Optional[str] = None, end: Optional[str] = None, source: Optional[str] = None,
        dates_only: bool = False) -> dict:
    j = _load(name)
    rows = [e for e in j["entries"]
            if (not start or e["date"] >= start[:10]) and (not end or e["date"] <= end[:10])
            and (not source or e["source"] == source)]
    out = {"name": name.lower(), "sources": j["sources"], "count": len(rows)}
    if dates_only:
        out["dates"] = [f"{e['date']} {e['source']}" for e in rows]
    else:
        out["entries"] = rows
    return out

MY_DAY = "https://www2.gwu.edu/~erpapers/myday/"


def _my_day_page(page: str) -> tuple:
    """(printed date, text, next column's link or None) from one My Day column page."""
    head = re.search(r'class="release-date">([^<]+)<', page)
    ma = re.search(r'(?:id|class)="column-instance-content"', page)
    mb = re.search(r'(?:id|class)="(?:closer|textBack)"', page)
    a, b = (ma.start() if ma else -1), (mb.start() if mb else -1)
    if not head or a < 0 or b < a:
        raise ValueError("not a My Day column page")
    written = datetime.strptime(head.group(1).strip().title(), "%B %d, %Y").date()
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page[page.find(">", a) + 1:page.rfind("<", a, b)]))).strip()
    nxt = re.search(r'href="(displaydoc\.cfm\?[^"]+)" title="Next My Day Column"', page)
    return written, text, html.unescape(nxt.group(1)) if nxt else None


def fetch_my_day(name: str, url: str, count: int = 20, date_offset_days: Optional[int] = None) -> dict:
    """Read ``count`` My Day columns starting at ``url`` and following each page's link to the next."""
    import httpx
    if not url.startswith(MY_DAY + "displaydoc.cfm?"):   # this tool fetches one site only
        raise ValueError(f"url must be a My Day column: {MY_DAY}displaydoc.cfm?...")
    count = max(1, min(int(count), 60))
    entries, nxt = [], url
    with httpx.Client(timeout=30, headers={"User-Agent": "Mozilla/5.0"}) as client:
        for i in range(count):
            r = client.get(nxt)
            r.raise_for_status()
            written, text, link = _my_day_page(r.text)
            entries.append({"date": str(written), "text": text})
            if not link:
                nxt = None
                break
            nxt = MY_DAY + link
            time.sleep(0.3)   # one reader's pace
    out = add(name, entries, "My Day", date_offset_days)
    out.update(first=entries[0]["date"], last=entries[-1]["date"], next_url=nxt)
    return out


def register_journals(mcp) -> None:
    def _j(fn, *a):
        try:
            return json.dumps(fn(*a), indent=2)
        except Exception as ex:
            return json.dumps({"error": str(ex)})

    @mcp.tool()
    async def journal_add(name: str, entries: Union[list, str], source: str,
                          date_offset_days: Optional[int] = None, note: Optional[str] = None) -> str:
        """Keep dated diary or letter entries for a chart, so a reading pass can resume in another chat. The same day from the same source replaces the earlier text.

        Args:
            name: Chart name
            entries: List of {"date": "YYYY-MM-DD" as printed on the entry, "text": "..."}
            source: Where they come from (e.g. 'My Day', 'Founders Online')
            date_offset_days: Days to add to the printed date to get the day described (e.g. -1 for a column dated the day after); set once per source and remembered
            note: Anything to remember about this source
        """
        return _j(add, name, entries, source, date_offset_days, note)

    @mcp.tool()
    async def journal_get(name: str, start: Optional[str] = None, end: Optional[str] = None,
                          source: Optional[str] = None, dates_only: bool = False) -> str:
        """Read the diary entries kept for a chart between two dates (the day described, after each source's offset).

        Args:
            name: Chart name
            start: First date (YYYY-MM-DD); omit for the beginning
            end: Last date; omit for the end
            source: Only this source
            dates_only: List which days are held, without the text
        """
        return _j(get, name, start, end, source, dates_only)

    @mcp.tool()
    async def journal_fetch_my_day(name: str, url: str, count: int = 20, date_offset_days: Optional[int] = None) -> str:
        """Fetch Eleanor Roosevelt's My Day columns from the GWU digital edition into a chart's journal, starting at one column and following the site's next-column links. Returns next_url to continue from.

        Args:
            name: Chart name
            url: A column page, https://www2.gwu.edu/~erpapers/myday/displaydoc.cfm?_y=YEAR&_f=ID
            count: How many columns to read (at most 60 per call)
            date_offset_days: Days to add to the printed date to get the day described; remembered for the source
        """
        import asyncio
        try:
            return json.dumps(await asyncio.to_thread(fetch_my_day, name, url, count, date_offset_days), indent=2)
        except Exception as ex:
            return json.dumps({"error": str(ex)})
