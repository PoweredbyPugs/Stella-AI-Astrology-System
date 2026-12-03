#!/usr/bin/env python3
"""Ingest Ra Uru Hu's Rave I'Ching (and the Line Companion) into the knowledge graph.

The Rave I'Ching PDF prints each line's planets in a symbol font, so its raw text reads
"É p Regeneration..." where the page shows the Pluto glyph and an up triangle. Here the
glyphs become words ("Pluto exalted: ..."), and every line is one Interpretation node with
`hexagrams`, `line`, `exalted` and `detriment` set, so the graph is also the lookup table:

  MATCH (i:Interpretation {tradition: 'human_design', line_key: '28.1'}) RETURN i.exalted, i.detriment

Needs `pdftotext` (poppler). The books are not in the repo; pass their paths:

  .venv/bin/python -m graph.ingest_rave --rave /path/Rave.pdf [--companion /path/LineCompanion.epub] [--dry-run]
  .venv/bin/python -m graph.rebuild_knowledge embed && .venv/bin/python -m graph.rebuild_knowledge index
"""
from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
from pathlib import Path

# The symbol font's letters for the planets, and the letter that follows: up or down triangle.
PLANET = {"À": "Sun", "Á": "Moon", "Â": "Mercury", "Ã": "Venus", "Ä": "Mars", "Å": "Jupiter",
          "Æ": "Saturn", "Ç": "Uranus", "È": "Neptune", "É": "Pluto", "Í": "Earth"}
STATE = {"p": "exalted", "s": "detriment"}
RAVE = dict(slug="rave_iching", title="The Complete Rave I'Ching", author="Ra Uru Hu", tier=1,
            layer="reference", tradition="human_design")
COMPANION = dict(slug="rave_line_companion", title="Rave I'Ching Line Companion", author="Ra Uru Hu", tier=1,
                 layer="reference", tradition="human_design")
_WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="[\d.]+" yMax="[\d.]+">(.*?)</word>')


def _pages(pdf: Path) -> list[list[tuple[float, float, str]]]:
    out = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    return [[(float(x), float(y), html.unescape(w)) for x, y, w in _WORD.findall(p)]
            for p in re.split(r"<page ", out)[1:]]


def _join(words) -> str:
    """Words in reading order as a sentence; a word broken at a line end is put back together."""
    rows: dict[int, list] = {}
    for x, y, w in sorted(words, key=lambda t: (t[1], t[0])):
        key = next((k for k in rows if abs(k - y) <= 3), None)
        rows.setdefault(round(y) if key is None else key, []).append((x, w))
    text = " ".join(" ".join(w for _, w in sorted(r)) for _, r in sorted(rows.items()))
    return re.sub(r"(\w)- ([a-z])", r"\1\2", text).strip()


def _caps(words) -> str:
    """A small-caps heading comes out as 'T HE G ATE', each capital set a few points higher than the
    rest of its word: rejoin them, row by row. A lone small-cap 'A' sits level and stays a word."""
    rows: dict[float, list] = {}
    for x, y, w in sorted(words, key=lambda t: t[1]):
        if len(w) == 1 and ord(w) > 127:      # a sign glyph from the symbol font
            continue
        key = next((k for k in rows if abs(k - y) <= 6), None)
        rows.setdefault(y if key is None else key, []).append((x, y, w))
    out = []
    for _, row in sorted(rows.items()):
        toks = sorted(row)
        i = 0
        while i < len(toks):
            _, y, w = toks[i]
            nxt = toks[i + 1] if i + 1 < len(toks) else None
            if w.startswith("-") and out:                     # SELF -E XPRESSION
                take = bool(nxt and len(w) == 2 and nxt[2][:1].isalpha())
                out[-1] += w + (nxt[2] if take else "")
                i += 2 if take else 1
            elif len(w) == 1 and w.isalpha() and nxt and nxt[2][:1].isalpha() and nxt[1] - y > 1.5:
                out.append(w + nxt[2])
                i += 2
            else:
                out.append(w)
                i += 1
    text = re.sub(r"\s+([.,;:!?])", r"\1", " ".join(out))
    return re.sub(r"(\w)- (\w)", r"\1\2", text)


def _lines_page(words, gate: int) -> dict:
    foot = max(y for _, y, _ in words)
    words = [t for t in words if not (t[1] > foot - 3 and t[2].isdigit())]      # the page's footer number
    nums = sorted((y, int(w)) for x, y, w in words if x < 40 and w in list("123456"))
    if sorted(n for _, n in nums) != [1, 2, 3, 4, 5, 6]:
        raise ValueError(f"gate {gate}: expected six line numbers, found {[n for _, n in nums]}")
    top = [t for t in words if t[1] < nums[0][0] - 8 and t[1] > 40]
    split = sorted({round(t[1]) for t in top})
    cut = next((b for a, b in zip(split, split[1:]) if b - a > 20), None)
    page = {"name": _caps([t for t in top if cut is None or t[1] < cut - 5]),
            "theme": _caps([t for t in top if cut is not None and t[1] >= cut - 5]).rstrip("."), "lines": {}}
    for k, (y0, n) in enumerate(nums):
        y1 = nums[k + 1][0] if k + 1 < len(nums) else 1e9
        block = [t for t in words if y0 - 6 <= t[1] < y1 - 6 and t[0] >= 40]
        syms = sorted((y, w[0], x) for x, y, w in block if 125 < x < 145 and w[:1] in PLANET)
        marks = [(y, w) for x, y, w in block if 147 < x < 153 and w in STATE]
        name = _join([t for t in block if t[0] < 125 and not re.search(r"[°'\"]|^-$", t[2])])
        body = [t for t in block if t[0] >= 147 and not (t[0] < 153 and t[2] in STATE)]
        rows: dict[int, list] = {}
        for t in sorted(body, key=lambda t: t[1]):
            key = next((r for r in rows if abs(r - t[1]) <= 3), None)
            rows.setdefault(round(t[1]) if key is None else key, []).append(t)
        desc, parts = [], [[] for _ in syms]
        for y, row in sorted(rows.items()):
            if min(t[0] for t in row) < 158 or not syms:      # the line's own sentence starts further left
                desc += row
                continue
            i = max((j for j, (sy, _, _) in enumerate(syms) if sy - 4 <= y), default=0)
            parts[i] += row
        planets = []
        for (sy, ch, _), part in zip(syms, parts):
            mark = next((m for my, m in marks if abs(my - sy) <= 4), None)
            planets.append({"planet": PLANET[ch], "state": STATE.get(mark), "text": _join(part)})
        page["lines"][n] = {"name": name, "text": _join(desc), "planets": planets}
    return page


def _header_page(words, gate: int) -> dict:
    def value(label):
        ys = [y for x, y, w in words if w == label and 140 < x < 200]
        return _join([t for t in words if ys and abs(t[1] - ys[0]) <= 3 and t[0] > 215 and ord(t[2][0]) < 128]) if ys else ""
    harm_y = next((y for x, y, w in words if w == "Harmonic"), 1e9)
    channels, rows = [], {}
    for t in words:      # one to three channels sit above the harmonic gate, each with its design under it
        if 215 < t[0] and 46 < t[1] < harm_y - 4 and ord(t[2][0]) < 128:
            key = next((k for k in rows if abs(k - t[1]) <= 3), None)
            rows.setdefault(t[1] if key is None else key, []).append(t)
    for _, row in sorted(rows.items()):
        text = re.sub(r"^[B-Z] (?=[A-Z])", "", _join(row))      # a stray symbol-font letter before the design
        if re.match(r"\d+-\d+", text):
            channels.append(text)
        elif channels and text:
            channels[-1] += f" ({text})"
    astro_y = max((y for x, y, w in words if w in ("Astrologic", "Circuit")), default=130)
    cross_y = min((y for x, y, w in words if w.endswith("ROSS") and y > astro_y), default=1e9)
    crosses = []
    for lo, hi in ((0, 170), (170, 335), (335, 1e9)):
        name = _caps([t for t in words if cross_y - 8 <= t[1] < cross_y + 28 and lo <= t[0] < hi])
        if name:
            crosses.append(name)
    title_rows = [t for t in words if 30 < t[1] < 46 and t[0] > 100]
    return {"gate": gate, "title": _caps(title_rows), "channel": "; ".join(channels), "design": "",
            "harmonic_gate": value("Harmonic"), "center": value("Center"), "circuit": value("Circuit"),
            "text": _join([t for t in words if astro_y + 8 < t[1] < cross_y - 8 and t[2] != "ˆ"]),
            "crosses": crosses}


def parse_rave(pdf: Path) -> list[dict]:
    pages = _pages(pdf)
    gates = []
    for gate in range(1, 65):
        head = _header_page(pages[3 + 2 * gate], gate)    # gate n: header on page 4+2n, lines on 5+2n
        head.update(_lines_page(pages[4 + 2 * gate], gate))
        gates.append(head)
    return gates


def rave_chunks(gates: list[dict]) -> list[dict]:
    """One chunk for each gate and one for each line, glyphs written as words."""
    out = []
    for g in gates:
        n, title = g["gate"], g["title"].title().replace(" Of ", " of ").replace(" The ", " the ")
        section = f"Gate {n} {title}"
        theme = ". ".join(t.strip().capitalize() for t in g["theme"].split(".") if t.strip())
        channel = re.sub(r"\(([B-Z])\) ?", "", g["channel"]).replace(" ,", ",")
        parts = [f"{section}. I Ching name: {g['name'].title()}. {theme}.", f"Channel {channel}.",
                 f"Harmonic gate {g['harmonic_gate']}. Center: {g['center']}. Circuit: {g['circuit']}.", g["text"]]
        if g["crosses"]:
            parts.append("Crosses: " + "; ".join(g["crosses"]) + ".")
        out.append({"section": section, "text": "\n".join(p for p in parts if p), "props": {"hexagrams": [n]}})
        for k in range(1, 7):
            line = g["lines"][k]
            text = [f"{section}, line {k}: {line['name']}.", line["text"]]
            props = {"hexagrams": [n], "line": k, "line_key": f"{n}.{k}", "line_name": line["name"]}
            for p in line["planets"]:
                label = {"exalted": "exalted", "detriment": "in detriment"}.get(p["state"], "")
                text.append(f"{p['planet']} {label}: {p['text']}".replace("  ", " "))
                if p["state"]:
                    props[p["state"]] = p["planet"]
            out.append({"section": f"{section} / Line {k} {line['name']}", "text": "\n".join(t for t in text if t),
                        "props": props})
    return out


# ── The Line Companion ──

def _companion_text(epub: Path) -> str:
    import zipfile
    with zipfile.ZipFile(epub) as z:
        names = sorted((n for n in z.namelist() if re.search(r"page_\d+\.x?html$", n)),
                       key=lambda n: int(re.search(r"page_(\d+)", n).group(1)))
        raw = "".join(z.read(n).decode("utf-8", "ignore") for n in names)
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw)))
    return re.sub(r"(?:Page \d+ )+", "", text)       # the scan's running page numbers


def companion_chunks(epub: Path, gates: list[dict]) -> list[dict]:
    """Ra's lectures, cut at 'HEXAGRAM n' and at each 'n.k Line name' heading, which the book gives in order."""
    from graph.textprep import chunk_text
    text = _companion_text(epub)
    marks, last = [], 0
    for g in gates:
        n = g["gate"]
        title = g["title"].title().replace(" Of ", " of ").replace(" The ", " the ")
        m = re.compile(rf"HEXAGRAM {n}\b").search(text, last)
        if not m:
            raise ValueError(f"Line Companion: no 'HEXAGRAM {n}' heading")
        marks.append((m.start(), n, 0, f"Gate {n} {title}"))
        last = m.end()
        for k in range(1, 7):
            name = g["lines"][k]["name"]
            m = re.compile(re.escape(f"{n}.{k}") + r"\s+" + re.escape(name.split()[0]), re.I).search(text, last) \
                or re.compile(r"(?<![\d.])" + re.escape(f"{n}.{k}") + r"\s+(?=[A-Z])").search(text, last)
            if not m:
                raise ValueError(f"Line Companion: no heading for line {n}.{k}")
            marks.append((m.start(), n, k, f"Gate {n} {title} / Line {k} {name}"))
            last = m.end()
    out = []
    for (a, n, k, section), nxt in zip(marks, marks[1:] + [(len(text), 0, 0, "")]):
        props = {"hexagrams": [n]}
        if k:
            props.update(line=k, line_key=f"{n}.{k}", line_name=gates[n - 1]["lines"][k]["name"])
        for piece in chunk_text(text[a:nxt[0]].strip()):
            out.append({"section": section, "text": piece, "props": props})
    return out


# ── Writing ──

def write(driver, book: dict, chunks: list[dict], source_file: str) -> tuple[int, int]:
    from graph.rebuild_knowledge import _write_chunks
    with driver.session() as s:
        old = s.run("""MATCH (i:Interpretation {source_title: $t})
                       WITH collect(i) AS nodes, count(i) AS c
                       FOREACH (n IN nodes | DETACH DELETE n) RETURN c""", t=book["title"]).single()["c"]
        n = _write_chunks(s, book, [(c["section"], c["text"]) for c in chunks], source_file=source_file)
        s.run("""UNWIND $rows AS r
                 MATCH (i:Interpretation {source_title: $t, chunk_index: r.n})
                 SET i += r.props, i.frontmatter = false""",
              t=book["title"], rows=[{"n": n, "props": c["props"]} for n, c in enumerate(chunks)])
    return old, n


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rave", required=True, type=Path, help="The Complete Rave I'Ching, PDF")
    ap.add_argument("--companion", type=Path, help="Rave I'Ching Line Companion, EPUB")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    gates = parse_rave(args.rave)
    jobs = [(RAVE, rave_chunks(gates), args.rave.name)]
    if args.companion:
        jobs.append((COMPANION, companion_chunks(args.companion, gates), args.companion.name))
    if args.dry_run:
        for book, chunks, _ in jobs:
            print(f"[dry-run] {book['title']}: {len(chunks)} chunks, longest {max(len(c['text']) for c in chunks)} chars")
        return
    from stella_config import open_neo4j_driver
    driver, _ = open_neo4j_driver()
    for book, chunks, name in jobs:
        old, n = write(driver, book, chunks, name)
        print(f"{book['title']}: replaced {old} chunks with {n}")
    driver.close()
    print("next: .venv/bin/python -m graph.rebuild_knowledge embed")


if __name__ == "__main__":
    main()
