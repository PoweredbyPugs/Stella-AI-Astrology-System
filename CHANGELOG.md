# Stella Changelog

## 2026.12.03 — Ra Uru Hu's Rave I'Ching and Line Companion in the knowledge graph

- `graph/ingest_rave.py` (new). The Rave I'Ching PDF prints each line's planets in a symbol font, so its raw text reads "É p Regeneration" where the page shows the Pluto glyph and an up triangle. The ingest reads word positions (`pdftotext -bbox`), turns the eleven glyph letters into planet names and the triangle into "exalted" or "in detriment", and rebuilds the small-caps headings. One entry per gate (name, theme, channels, harmonic gate, centre, circuit, crosses) and one per line: 448 in all.
- Every line entry carries `hexagrams`, `line`, `line_key`, `line_name`, `exalted` and `detriment`, so the graph is the lookup table: `MATCH (i:Interpretation {tradition: 'human_design', line_key: '28.1'}) RETURN i.exalted, i.detriment`. 375 lines name both planets, eight name one (5.6, 25.4, 37.1, 47.5, 47.6, 54.5, 57.3, 58.2) and 54.4 names none, as the book has it.
- The Line Companion (Ra's lectures, 682 entries) is cut at each "HEXAGRAM n" and "n.k Line name" heading and labelled the same way.
- `knowledge_search` with `hexagram` now reaches both books; `tradition="human_design"` keeps to them.
- The books are not in the repo. Pass their paths to the script, then run `rebuild_knowledge embed`.
- `get_wheel_reading` now has three voices: Rudd, Ra and the Gnostic Book of Changes. For a hexagram, Ra's part gives the gate, its channels, centre and circuit, and the six lines with their planets; with `line`, Ra's text of that line; `companion=true` adds his lecture on it from the Line Companion.
- `get_wheel_reading(polarity=true)` adds the reading of the polarity hexagram at the same line, from the same three sources. The polarity is still named at the top of every reading.

## 2026.12.02 — sheet fixes reported from claude.ai; lords on the figure

- `place_events` returned the text of a coroutine: the tool function had the same name as the function it calls and shadowed it. The tool is now registered as `place_events_tool` under the name `place_events`, and a test calls it through the server.
- `get_day_sheet` trace dates were a day early whenever the Ki day turned after local noon. A row takes its number at noon, so a trace now names the local day whose noon falls in the landing Ki day, not the day that Ki day opens.
- Both sheets print The Gnostic Book of Changes titles (Danger, Unfinished Business, Persona), as the wheel tools do, not Wilhelm's.
- A releasing line's loosing is the moment its own sub-periods loose the bond, so it is now labelled with their level ("level 3 loosing of the bond" on a level 2 line). On the day sheet a level 4 loosing shows on the day it happens, with its time.
- New `lords_on_figure` on month rows and day rows: every time lord whose natal or prenatal hexagram is the row's figure, with why it is a time lord. On day rows the lords are the lord of the month, the lord of the day, and the rulers of and natal planets in the level 3 and 4 signs, checked against the principal and the inner figure. It is a list of matches, not a double-lit call; that rule is still year level only.

## 2026.12.02 — lords of the month and of the day

- `get_life_sheet` at month level and `get_day_sheet` name the profection lord of the month; the day sheet also names the lord of the day. The month is a twelfth of the profection year, counted from the year's sign at the birthday. The day is a twelfth of that month, about two and a half days, counted from the month's sign (Valens). Each carries the sign and when it began. On month rows the lords of the month are also listed among the time lords.

## 2026.12.02 — life and day sheets, past transits, patterns, journals (126 tools)

A life check took dozens of small calls joined by hand, and the joining was where the errors came from. These return the finished table.

- `find_transits` (115th): `_find_crossings` already took a window; only "now" was fixed in the two older tools. Any window, every pass, numbered ("2 of 3") when a retrograde repeats it. The true North Node can transit, so nodal returns and reversals are listed. With no planet named it gives the cycle dates only: Jupiter to Pluto and the node against their own natal place. Times are in the chart's birth timezone unless `tz` is given.
- `get_life_sheet` (116th, `sheets.py`): a row per Ki year or month. Double-lit, year level only: the year figure is the natal or prenatal hexagram of one of the year's time lords (profection lord, rulers of the level 2 signs from Spirit and Fortune, natal planets in those signs). Every body counts, Pluto and Chiron included. Profection is computed here (`sky._profection_at`), so a row that holds a birthday lists both lords.
- `get_day_sheet` (117th): a row per local day, read at local noon; a Ki day is one degree of the Sun, so `ki_day_changes_at` gives the time the number turns.
- `place_events` (118th): events on the year and day, and paired along the six circuit lines. A pair with one empty end is `quiet`; strong or loose is passed in `scores` and kept in the pattern log.
- `pattern_define`, `pattern_log`, `pattern_tally` (119th-121st, `patterns.py`, `data/patterns.json`).
- `rate_reflection`, `retire_reflection` (122nd, 123rd). `validate` now applies its adjustment once: confirming twice used to raise the score twice, and an unrated insight crashed it. `recall` leaves retired insights out unless `include_retired`.
- `journal_add`, `journal_get`, `journal_fetch_my_day` (124th-126th, `journals.py`, `charts/journals/`). Founders Online answers this server with a bot challenge, so there is no fetch for it; its entries go in through `journal_add`.
- `get_octave_period`: with `natal`, sources now carry the short text only; `full=true` brings the long text back.
- `generate_chart`: a saved chart is also written to `charts/`, where the name-taking tools read; new `time_source` and `rodden_rating`, kept under `meta`.
- Pinned from the four biography studies (`tests/test_life_tools.py`): natal numbers and personal great years for Darwin, Lincoln, Victoria and Roosevelt; the year numbers of their named events; the studies' double-lit years; Roosevelt's September 1901 (year 55, month 51); June 1858 as 55 for Darwin and Lincoln; Victoria's accession on a principal 5 day in a 5 year; Darwin's Spirit in Capricorn 1835 to 1862 and Roosevelt's in Gemini 1893 to 1913.
- Pinned: Darwin 1848 (22, Jupiter natal 22.6) and 1856 (47, Mars prenatal 47.2), Lincoln 1865 (47, Mars), Victoria 1861 (36, Pluto natal 36.6), and Lincoln 1848 as the control. The charts for darwin, lincoln, victoria and roosevelt are now committed.

## 2026.11.30 — dignity names in any case; solar arcs at any date

- `get_dignity_score`: the dignity service matches planet and sign names exactly, and scored anything else as zero without an error, so `mars` in Scorpio came back with no domicile. Names are now settled to `Mars` / `Scorpio` before the call, and a name that is not a planet (Sun to Pluto) or a sign is refused with the list of valid names.
- `get_solar_arcs`: new `target_date` (YYYY-MM-DD, past or future; default today). The arc is now the true solar arc, the secondary-progressed Sun less the natal Sun (`ephemeris.solar_arc`), not age × 0.9856°. For a winter birth the old mean rate ran about 0.9° ahead at age 39, nearly the whole default orb.

## 2026.11.30 — the hexagram wheel

### `wheel.py` (new), `data/gene_keys.json` (new)
The join the handoff doc "Gene Keys layer for Octave" did by hand: a longitude read as a hexagram and a line. The layout is the one Gene Keys shares with Human Design: 64 slices of 5.625° in Fu Xi circular order, six lines of 0.9375° each, hexagram 41 line 1 at 2°00' Aquarius. `pin` (a longitude or "15 Aquarius") turns the whole wheel; the default is the Gene Keys pin, and a turned wheel says its places will not match a Gene Keys profile.

- `get_hexagram_at` (110th): one point, by longitude or by sign and degree.
- `get_wheel_sky` (111th): the thirteen bodies (Sun, Earth, Moon, both nodes, Mercury to Pluto) and Chiron at any instant; Ascendant and Midheaven with a place; with a chart name, the spheres each body stands in and whether on the same line.
- `get_wheel_profile` (112th): a stored chart at birth and at the prenatal point, the Sun 88° of arc before birth, found by bisection; Rudd's eleven spheres; `birth_time_margin_minutes` on any sphere that changes line within a day of birth time.
- `get_wheel_timing` (113th): when each named body enters a hexagram, or a line with `level="line"`, inside a window, found by sampling and bisection; `retrograde` marks a body that came in backward. The Moon's phases in the window come with the hexagram and line the Moon and Sun hold at each. Default: the Sun and Moon by hexagram over one lunation from now. With a chart name, entries into its spheres are marked. More than 600 changes is refused with advice to narrow the window.
- `get_wheel_reading` (114th): the meaning, quoted from the sources and kept in two voices. Rudd: the three names, the repressive and reactive shadow forms whole, and on request one level of the chapter (`rudd="shadow" | "gift" | "siddhi" | "all"`); with `sphere`, his reading of the line in that sphere, from the line sections of the Love and Prosperity guides and the "Line N" passages inside the Genius guide's sphere chapters. Gnostic Book of Changes: judgment and image (Wilhelm/Baynes), and for the line every translation, the commentary and the notes. The editor's judgment and hexagram notes are left out unless `editor=true`. Rudd's text is read from the knowledge graph at call time (`gene_keys` label and section headings of the EPUB ingest); without the graph the Gnostic half still answers.
- Each place carries the Gnostic Book of Changes title, the trigrams ("Kun over Dui, Earth over Lake, 2 over 7"), the polarity, Rudd's shadow / gift / siddhi, and how far it sits from the line's edges. `read` gives the `get_wheel_reading` call for it and `reading_steps` ends at `reflect`, so a model is told to fetch the texts before interpreting.
- `data/gene_keys.json`: the 64 shadow, gift and siddhi names, taken from the book's chapter headings in the knowledge graph. Names only.
- Swiss Ephemeris, tropical, geocentric, true node. Earth is the Sun's opposite point, the South Node the North Node's.
- Pinned: chris's eleven spheres as the handoff table has them (24.4, 44.4, 19.6, 33.6, 1.1, 16.1, 54.1, 13.4, 14.6, 30.2, 63.5), prenatal point 2 Feb 1986 05:48 UTC, Attraction 46 minutes of birth time from a line edge; the published boundaries (25 at 28°15' Pisces, 2 at 13°15' Taurus, 1 at 13°15' Scorpio); opposite slices are polarities.

## 2026.11.28 — knowledge search: whole passages, hexagram and section filters

### `stella_server.py`, `graph/hybrid_search.py`
From the owner's doc "Handoff: Gene Keys layer for Octave", section "Stella changes to make".

- `knowledge_search` cut every passage at 800 characters with a bare ellipsis, while chunks average about 2,200 (Rudd's about 2,800), so 12,577 of 14,643 passages could not be read to the end. It now takes `full=true` for whole passages; without it a cut passage says how long it is and names its id, and every result carries its id in brackets.
- `knowledge_passage` (109th): one passage whole by that id, with `before` and `after` neighbouring chunks of the same book in reading order, since a passage often runs on into the next chunk. Neighbours need `chunk_index`, which the textprep ingests record (4,162 chunks, Rudd's among them); older ingests come back alone and say so.
- `hexagram` (1-64) on `knowledge_search` and `knowledge_search_json`: reads the labels already on the nodes, `gene_keys` on Rudd's chapters and `hexagrams` on the Gnostic Book of Changes, so a phrase all 64 chapters share stays in the chapter asked for. `section` matches words of a heading, any case. Both narrow the full-text and the vector retriever alike.
- Checked on the live graph: "repressive nature" with `hexagram` 1, 2 and 33 returns Depressive and Frenetic, Lost and Regimented, Reserved and Censorious, where 1, 2 and 33 had given only Regimented and Censorious.
- Not changed: Gene Key chunks are filed under "Shadow" where the PDF's Gift and Siddhi headings broke, and 34 chunks of the book's front and end matter carry no hexagram. That is the PDF ingest, to be replaced from an EPUB.

## 2026.11.23 — the ji against the container, mirrored and polarity

### `octave_engine.py`, `octave_packet.py`, `octave_tools.py`
From the owner's doc "Ji — the native figure read against its container (23 Nov 2026)", mirroring the Octave Calendar page (`src/engine.js` `ji`, `jiReading`, `mirrored`, `polarity`).

- `get_native_figure`: at the day and the hour the native figure (principal number over inner number) is read against its container's ba (a day against the month's, month over year; an hour against the day's), so all six lines can move; from the month up against the period's own, as before. A ba that is a 5 is read by the figure above it. The reply gains `against` (the figure, the level whose ba it is, `container`), `read` (what is read by the count of moving lines, Zhu Xi's rule: one or two, those lines in the ba; three, both figures whole; four or five, the lines that hold still, in the native figure; six, the native figure whole; none, the ba whole; `governs`, the line that leads), `mirrored` and `polarity`; `text` is that reading. Engine: `ji`, `ji_reading`, `read_figure`; `ji_lines` follows.
- `get_mirrored_figure` (107th) and `get_polarity_figure` (108th): a hexagram turned upside down (50 and 49) and with every line changed (50 and 3), each with the book's reading. The owner's words; never "inverse". Engine: `mirrored`, `polarity`, `hex_from_lines`, `lines_of`.
- The packet carries `jiOf`, `jiRead`, `mirrored`, `polarity`; `sources.ji` is the text read by the rule. `octave_forecast.py`: prompt v5, statement s3, explain x2, so cached pieces are written again.
- Pinned: natal 5.9, 23 Nov 2026 native 50 against 36, lines 1, 2, 4, 6, read at 50 lines 3 and 5; 24 Nov native 5, lines 2, 5; the nine pairings.

## 2026.11.14 — skyki_inner_hour

### `skyki.py`
The `skyki_inner_hour` tool (106th): the same hour reading as `skyki_hour`, with the personal Ki read from the native's second (month) number instead of the first (principal year) number. The reply is identical except the `ki` block, which reports `natal_month` and personal hour and day numbers derived from it. Both tools share one function behind a `number` switch (`principal` or `inner`), so they cannot drift apart.

## 2026.11.13 — skyki_hour and local dignity scoring

### `dignity.py` (new)
Essential dignity scored locally at any longitude and sect from Lilly's points (domicile 5, exaltation 4, triplicity 3, term 2, face 1, detriment -5, fall -4), Dorothean triplicities (the participating ruler counted in both sects), Egyptian terms and Chaldean faces. It reproduces the chart store's API scores and condition words, checked against chris's natal planets. Sect helpers (day or night chart, sect status of a planet) sit beside it.

### `skyki.py` (new)
The `skyki_hour` tool (105th): one Ki double-hour read against the sky and a stored chart in one call. It joins the Ki hour (global and personal, with numbers, trigrams and elements), the chart of the moment, the seven planets with dignity, sect and houses, the Moon's phase and void state, planetary hours, the rising sign read against the natal chart, releasing L4 and L5 for Spirit and Fortune with natal joins, and the time-ordered changes inside the hour. It matches the acceptance fixture for chris. Nothing existing changed. Open points decided: Ceres is out, the Moon's contacts are out, and Ki is given as numbers, trigrams and elements only.

## 2026.11.12 — The Octave system: lenses, elements, palace, ledger, written readings

### `octave_engine.py`, `octave_ledger.py`, `octave_packet.py`, `octave_models.py`, `octave_forecast.py`, `octave_tools.py` (new)
- `octave_engine.py` ports the Octave Calendar page's engine onto Stella's clock: resolve, the ba figure, shi (moving lines into the next period), the native figure and ji lines, the circuit's line figures, the Tri-force, the element relation, the Lo Shu palace. The 5 rule: a 5 inherits the trigram of the nearest level above it that is not 5, and a stack that is 5 all the way up has no figure. The ephemeris edge is the solar-degree stack in `ki_solar.py`; the great-year index counts from 2010, so it is the page's index plus one.
- `octave_ledger.py` reads `data/octave_ledger.json`, dumped verbatim from the page by `scripts/export_octave_ledger.sh` (the nine points, the 25 condition readings, houses, stars, the six lines, tending), and ports STATEMENT, TRAD and TRAD_KEY. Served whole as the `octave://ledger` resource.
- `octave_packet.py` builds the deterministic packet for a period and a native: ba, native, ji and shi, condition and flow, house, point and the six sources.
- `octave_models.py` and `octave_forecast.py` hold the three pipelines, each packet, Jev decides, the writer phrases, Jev grades, one rewrite, cached by version: forecast (v4), statement (s2) and explain (x1). Jev decides and grades and never writes; without a Jev key the writer runs unbriefed.
- `octave_tools.py` registers ten tools: `get_octave_period`, `get_octave_condition`, `get_native_figure`, `get_octave_shi`, `get_palace`, `get_octave_point`, `get_octave_line`, `write_octave_forecast`, `write_octave_statement`, `explain_octave_statement`.
- The framework is now 2.0.0: the three lenses, elements, the palace, the ledger, the reading order and the seven standing rules; the Hermes skill is regenerated at version 2.0.0; the `octave_period_reading` prompt reads one period in the page's order.
- Checked against the page: stacks agree for 2026-11-11 12:22 natal 1986-05-01, global 8.5.1.1.8.4.8, personal 2.5.9.9.2.6.2; month of 2026-11-09 ba 36, native 11, ji line 2. Tests: `tests/test_octave_*.py`.
- Cross-checked at every level for 2026-11-11 12:22, natal 1986-05-01: number, global, ba, native, ji, shi and the condition and flow relations all equal the page's packet; period boundaries agree within 5 s. The great age's end is None in Stella (past the ephemeris window) where the page extrapolates 3738; Stella's great-year index is the page's plus one (gate levels count from 2010). The page's own suite, `node --test` at commit 216693f with the sky weave uncommitted, passed 62 of 62.

### Fixed
- `get_synodic_gate_now` docstring now follows `ki_levels`: the 2022 great year opened 1, not gate 8.

### Tools
(104 tools). Reference: `docs/OCTAVE_REFERENCE.md`.

## 2026.11.12 — The sky over a window (Octave's sky layer)

### `sky.py` (new), `get_sky_window` (94 tools)
- One call for everything Octave's Sky layer needs for a period: at the start the planets with speed, the Moon's phase and age, the ascendant for a place with when it rose and when it sets, transits to a stored chart with per-body orbs (orb, orb_max, applying, exact, exact_at, strength) and the annual profection; inside the window lunations, ingresses, the Moon's 15° gates, stations, eclipses (with natal contacts), void of course, exact transits (self-aspects included), and the four turnings; releasing periods for both lots at chosen levels on the fixed `zr.py`, with the frame one level up.
- UTC ISO with `Z` in and out (naive = New York); every part that fails is named in `absent` rather than raised; windows over 13 years are refused. Runs in a thread so the shared session is not held. A CLI (`python sky.py START END ...`) prints the same JSON for fixtures. Tests: `tests/test_sky.py` (pinned against the 2026 equinox, lunations, an eclipse, a Moon ingress and void span, the Orlando ascendant, Saturn trine Saturn, the owner's Fortune L2, Mercury's stations).
- Later the same day: with a chart and no `zr_levels`, `releasing` was `null` with nothing in `absent` (found by the owner pulling the tool raw for a month). It now defaults to the level the window's length is read at (`default_zr_levels`: a few hours L5, a day L4, a month L3, a year L2, longer L1), the frame one level up with it; Octave always asks explicitly, so its packets are unchanged.

## 2026.11.12 — Zodiacal releasing: the loosing of the bond

### `zr.py`
- The loosing of the bond is now applied at every level. Sub-periods run the twelve signs from the parent's sign (211 units); a longer parent (Gemini, Cancer, Leo, Virgo, Capricorn, Aquarius at L1, and the same signs one level down) then jumps to the sign opposite the parent and continues in order. Before this the sequence restarted at the parent's own sign, so every L2 under a long L1 was wrong after month 211, and every L3–L5 with it. The last sub-period is now cut at the parent's end.
- Checked against Brennan's published tables (Cancer Spirit example: ten L2 dates reproduce exactly; Virgo looses to Pisces, Aquarius to Leo, Capricorn to Cancer).
- Each period now carries `house_from_fortune`, `angularity` (angular/succedent/cadent) and `phase` (preparatory/peak/completion, the angular triads), `loosing_at` (when its own sub-periods loose), `is_loosing_of_bond` (in the loosed portion of its parent) and `is_pre_loosing` (last sub-period before the jump). The snapshot's `is_loosing_of_bond` now means the L2 jump has happened; it used to mean "L2 angular, L1 not", which is a different thing.
- Spirit in Fortune's sign releases from the next sign (Valens via Brennan); `release_sign` is reported beside `lot_sign`.
- `zr_periods` / `zr_periods_for_chart`: every period overlapping a window at chosen levels.
- The `__main__` block takes a chart file and date instead of hard-coded birth data.

### `zr_report.py`
- Releases the requested lot (was Spirit only) and passes Fortune to the calculator (peaks were computed from the released lot and only corrected at display time). `format="json"` returns the worksheet data. Current periods show phase, house from Fortune, LB markers and the next loosing.

### Tools
- `get_zr_periods` (new, 93 tools); `get_zr_report` gains `lot` and `format`; `get_zodiacal_releasing` and `get_timing_stack` expose the new period fields. Tests: `tests/test_zr.py`, `tests/test_zr_tools.py`.


## 2026.11.11 — BaZi: traditional Four Pillars on Stella

### `bazi.py`, `bazi_tables.py`, `bazi_render.py` (new)
- Zi Ping Four Pillars computed locally: year at the exact Lichun, months at the twelve jie (shared with the Ki calendar, and that is all that is shared), day by sexagenary count, hour by double-hour. Five Tigers and Five Rats rules for the month and hour stems.
- True solar time by default: the birth clock is corrected for longitude and the equation of time before the day boundary and hour are read, as Chinese calculators do. Day boundary 23:00 by default, midnight (early/late Zi) as the alternative. Both are parameters and both are printed with every result.
- Reading data in traditional vocabulary: hidden stems, Ten Gods for every visible and hidden stem, Nayin, twelve life stages (classical yin-backward table), void, Day Master strength as season + roots + support with the method printed, structure by Ziping Zhenquan with special structures flagged as candidates, element tallies and climate, every combination/clash/harm/punishment/destruction located by pillar, and a core set of symbolic stars that name the pillar they were cast from.
- Luck pillars with exact start age (days to the jie at three days per year) and direction by gender and year polarity; time pillars at any instant read against a natal chart and its current luck pillar.
- Both stored-chart shapes load; a chart without gender omits the luck pillars and says why; a chart without coordinates falls back to clock time with a warning on the first line.
- Validated against buyiju.com for three charts (pillars, Ten God rows, Nayin) and against published day anchors (1900-01-01 甲戌, 2000-01-01 戊午, Mao Zedong's chart). Tests: `tests/test_bazi_*.py`.

### Tools
- `get_bazi`, `get_bazi_luck_pillars`, `get_bazi_time_pillars` (92 tools). Reference: `docs/BAZI_REFERENCE.md`.

## 2026.10.25 — The stack reads the Sun: degree-days, degree-hours, precession-anchored great age

### `ki_solar.py` (new)
- Day and hour are no longer clock units. A day is one degree of the Sun past Lichun (30 per month, 23.5–25.2 hours long), an hour is five arcminutes (12 per day). Every level is now twelve (or thirty) of the one above with remainder 3, so every level opens on an Earth number and the running count is the lock. Nothing turns at midnight.
- Anchors: every Lichun opens day 8 (month 2 opened day 8; 360 ≡ 0), and the hour opening is `3·day + 8` so day 8 opens hour 5. Continuity forces the slope; the constant is doctrine.
- `solar_stack(jd)` gives all seven numbers, where the Sun is, and when the current degree-day and degree-hour began and end; `next_change_jd` and `stack_after` give the exact instants of coming changes at any level.

### Anchors above the year (`ki_levels.py`)
- A great age is 12 Ki Ages, 1,728 years, one fifteenth of the 25,920-year precession cycle, i.e. 24° of the vernal point against the stars. Nine Ki Ages were one cycle of the numbers, not the parent period.
- The seam is astronomical: the vernal point reached 24° past the Lahiri sidereal zero (285 CE) in 2010, and the gate is the Lichun before the crossing, as a great year's gate is the Lichun before Jupiter's perihelion. Lichun 2010 opened great age 8, Ki Age 5 and great year 2 together (year 8 there): the full staircase 8 · 5 · 2 · 8 · 2 · 8 · 5.
- Consequence: the great year that opened at Lichun 2022 is 1, not 8 (2034 opens 9). The old 2022 anchors had assumed all three seams coincided there.

### Fixed
- `get_daily_ki`, `ki_change_hour` and the other change tools never received the time of day: the cascade was built at midnight and the change tools truncated the timestamp to a date, so the hour Ki was always the day's first block. All tools now take an ISO datetime; a bare date is read at local noon.
- `convergence_ki` used a literal "day − 3" for the hour opening, which matched the table only when the day Ki was 5, and used Chinese zodiac double-hours starting at 23:00. Both removed.
- `get_synodic_gate` read the Ki year by calendar date; it now turns at the instant of Lichun like everything else.
- `get_ki_change_schedule` stepped hours by a fixed two clock hours and days by calendar date; it now steps to the Sun's next boundary.

### Tests
- `tests/test_ki_solar.py` (new): the Lichun 2010 staircase, Lichun 2022, today's reading, twelve hours descending by one through a degree-day, midnight not a boundary, the day count flowing through a month seam and through Lichun, next-change instants, the great-year numbers after the 2010 seam.
- Fixture tests updated to the new anchors; boundary-day rows now carry explicit times because the stack turns at the instant. The octave app's `lib/ki/kimonths.ts` still carries the old great-year anchor and will disagree with Stella on great years until it is updated.

## 2026.10.21 — WebSocket bridge for Obsidian

### `stella_ws.py` (new)
- Bulbasaur Chat's "http" transport is a bare WebSocket of stdio-style JSON-RPC frames, with no headers and no OAuth, so it could reach Stella only by spawning `ssh` to the mini. That broke when Remote Login was switched off.
- The bridge spawns one `stella_server.py` child per WebSocket connection, maps frames to stdin lines and back, and terminates the child when the socket closes. Line limit raised to 16 MiB: a `tools/list` reply already passes asyncio's 64 KiB default.
- Auth is a shared `STELLA_WS_TOKEN` carried as `?token=` (the plugin cannot send headers), compared constant-time, 401 before any child starts. Bound to loopback; `tailscale serve --https=8812` publishes it tailnet-only, never Funnel.
- launchd `com.poweredbypugs.stella-ws` via `scripts/run-stella-ws.sh`, under `.venv-http`. Eight tests in `tests/test_stella_ws.py` against a fake stdio child.
- The claude.ai endpoint (`stella_http.py`) and the Hermes stdio path are untouched.

## 2026.10.20 — Hub inheritance, Ki Age and great age, octave in Stella

### The 5 rule (`hub_inheritance.py`, new)
- Ki 5 has no trigram. In the timekeeping stack it inherits the trigram of the nearest level above it that is not 5, walking up as far as needed (hour → day → month → year → great year → Ki Age → great age). If the whole chain is 5, `HubUnresolvable` is raised instead of guessing.
- The old mapping 5 → ☷ Kun in `ki_changes.py` is removed. It was the great year 2 leaking into the hub.
- A 5 over 5 is the parent's trigram doubled. Every figure that inherited carries `"inherited": [{"level": …, "from": …}]` and the trigram name reads `☵ Kan (inherited from month)`.
- Moving lines are always the line-by-line difference between two six-line figures. No fixed tables anywhere. 1↔4 and 2↔8 stay line 6 under any parent; 5↔7 varies with the parent (lines 4–5 under Kun, nothing under Dui).
- The three-number reading path (`ki_reading.py`, `get_ki`, `get_ki_cycle`, `get_ki_reading`, `get_ki_transition`) is unchanged: a reading has no hierarchy, so a 5 there keeps taking the other numbers' character.

### Levels above the great year (`ki_levels.py`, new)
- Ki Age = 12 great years = 144 years; great age = 9 Ki Ages = 1,296 years. Each descends 1 per period.
- Anchors: Lichun 2022 opens great year 8, Ki Age 2, great age 5. Read upward at that instant the stack is 5 · 2 · 8 · 5 · 2, each level the next Earth number in the cycle 2 → 5 → 8 → 2. The two other lattices the arithmetic allows (Ki Age opening 1914 or 1950) are documented beside the constants.
- One module now holds the arithmetic for every level; `convergence_ki.py`'s synodic functions delegate to it.

### Ki Changes (`ki_changes.py`, rewritten formation)
- Every figure is formed from the full stack, personal figures from the personal stack only. Personal numbers rise by one where global numbers fall by one.
- Single-level changing lines compare the resolved trigram now against the resolved trigram after the change. When a parent turns at or before the child (month and year together at Lichun, the day at midnight before the 01:00 hour, a gate on that Lichun), the parent is advanced too.
- `get_ki_changes` output gains `ki_age` and `great_age` in the stack, and `lines`, `transformed`, `changing` and `inherited` on every hexagram. Returns `{"error": …}` instead of raising.
- `get_ki_change_schedule` reads its parents from the calendar at each step; a 5 along the way shows what it inherits.
- `get_daily_ki` shows all seven levels and names what a 5 inherits.

### Octave (`octave_math.py`, new; `octave.py`)
- The Nine-Year Spiral library is ported to Python. `get_octave` computes in Stella; no HTTP call to the app. Same JSON shape, plus `inherited` on every figure. A 5 year or month forms over the level above it, so there is no "no figure (5 over 5)" case.
- `get_octave_reading` reads The Gnostic Book of Changes from `data/gnostic.json` (`GNOSTIC_JSON` overrides the path). The API container copies it in.

### Tests
- New: `tests/test_hub_inheritance.py`, `test_ki_levels.py`, `test_ki_changes_hub.py`, `test_ki_change_tools.py`, `test_daily_ki_hub.py`, `test_octave_math.py`. `tests/test_octave.py` runs without the app. 155 tests pass.

### Docs
- `docs/KI_REFERENCE.md` gains the timekeeping stack and the 5 rule. Spec and plan under `docs/superpowers/`.

---

## 2026-03-27 — Ki Changes (Mercury's Reading)

### New Module: `ki_changes.py`
- **Ki transitions as I Ching hexagrams** — every Ki level change produces changing lines (trigram transitions), and every pair of adjacent levels forms a hexagram (lower=stable, upper=changing)
- Ki numbers mapped to Later Heaven trigrams: 1=Kan☵, 2=Kun☷, 3=Zhen☳, 4=Xun☴, 5=Kun☷, 6=Qian☰, 7=Dui☱, 8=Gen☶, 9=Li☲
- Wu Xing phase relationships computed for each transition
- Gnostic Book of Changes lookup from Neo4j for hexagram interpretations
- Core insight: 64 hexagrams = Mercury's 8×8 magic square. Mercury reads the delta.

### New Tools (7)
- `get_ki_changes(target_date?, birth_date?, include_gnostic?)` — Full Ki changes at all 5 levels with hexagrams
- `get_ki_change_schedule(birth_date?, level?, count?)` — Next N changes at a specific level
- `ki_change_hour(birth_date?, include_gnostic?)` — Hour-level changes (~2h cycle)
- `ki_change_day(birth_date?, include_gnostic?)` — Day-level changes (midnight)
- `ki_change_month(birth_date?, include_gnostic?)` — Month-level changes (Sun crosses 30° boundary)
- `ki_change_year(birth_date?, include_gnostic?)` — Year-level changes (Lichun ~Feb 4)
- `ki_change_global(birth_date?, include_gnostic?)` — Synodic-level changes (~12yr Jupiter cycle)

### Research Context
- Mercury's magic square: 8×8, 64 cells, constant 260 (Tiriel), total 2080 (Taphthartharath)
- 81 - 64 = 17 = Mercury's Vimshottari dasha period
- Agrippa: Mercury's square "conduceth to memory, understanding, and divination, and to the understanding of occult things by dreams"
- Book of Thoth: The Magus (Atu I), Intelligence of Transparency, the ape that distorts the Word
- Total tool count: 89

---

## 2026-03-26 — Dasha & Timing Stack + Ki Fixes

### New Module: `dasha.py`
- **Vimshottari Dasha** — 5-level computation (maha→prana) from natal Moon nakshatra
- **Correct lord sequence:** Ke, Ve, Su, Mo, Ma, Ra, Ju, Sa, Me (NOT Ke, Su, Mo, Ma, Ra, Ju, Sa, Me, Ve)
- **Nakshatra transit** — live Moon position with lord, pada (Dharma/Artha/Kama/Moksha), entry/exit times
- **Planetary glyphs:** ☋♀☉☽♂☊♃♄☿ on all dasha output

### New Tools (3)
- `get_timing_stack(name)` — Full stack: Dasha (5) + ZR Spirit/Fortune (L1-L5) + Nakshatra transit + Ki (5) + resonance detection
- `get_dasha_periods(name)` — Dasha only (5 levels with dates)
- `get_nakshatra_transit()` — Live Moon nakshatra/pada

### Bug Fixes in `convergence_ki.py`
- **FIXED: Month start groups were rotated.** Was `{1:5, 2:8, 3:2}`, should be `{1:8, 2:5, 3:2}`. Caused personal month to compute wrong (e.g., 6 instead of 3).
- **FIXED: Day Ki used Moon socket crossings.** Replaced with solar day cascade (-3 from month, descends 1/day from Lichun). Moon dropped as structural per March 6 definitive architecture.
- **FIXED: Hour Ki used ascendant gates.** Replaced with -3 cascade from day Ki, 12 double-hours/day.
- **ADDED: Synodic Ki (Great Year)** as 5th level above Year. Jupiter perihelion cycle (~11.86yr), pulled from `get_synodic_gate()`.
- **FIXED: Variable name collision** — `mki` was used for both month Ki and minute Ki, causing month to be overwritten.
- **Removed:** Moon socket crossing code for day Ki, ascendant gate scanning for hour Ki, minute Ki subdivision (not a primary level).

### Ki Architecture (5 levels, definitive)
```
Synodic  — Jupiter perihelion gate (~11.86yr), 9 gates = ~108 years
Year     — Sun orbit, Lichun to Lichun (~365 days)
Month    — Sun crosses 15° of each sign (~30 days)
Day      — Solar day, descends 1/day, 365 mod 9 = 5
Hour     — Double-hour (shíchén), 12/day, shifts 3/day
```

---

## 2026-02-02 — The Three-Axis Report System

### Major Features

**3-Axis Chart Reading System**
The `chart_reading` tool now operates on three independent axes:
- **Type** (the medium): `technical` | `narrative` | `poem`
- **Framework** (the lens): `psychological` | `deterministic` | `hellenistic` | `stoic` | `mythological`
- **Size** (the depth): `xs` | `s` | `m` | `l` | `xl`

75 possible combinations from a single chart. Each axis is independently configurable.

**Derivative Houses (Pelletier System)**
- `compute_derivative_houses(chart_data)` computes house-to-house relationships for every planet
- Formula: `(origin - target) % 12 + 1` (clockwise/Pelletier method)
- Asymmetric pairs always sum to 14
- Grouped by aspect geometry (conjunction, semisextile, sextile, square, trine, quincunx, opposition)
- Key connections identified: dignified planets to angular houses
- Pelletier's interpretations queried from ChromaDB for each key connection
- Integrated into `full_chart_computation()` and `_gather_knowledge_for_chart()`

**Dignity-Weighted Narrative Priority**
- Automatically analyzes chart ruler condition vs. strongest planets by dignity score
- Generates priority instructions injected into every reading
- Weak/peregrine chart ruler → ASC archetype treated as CONDITIONAL
- Strongest planet by dignity score gets most narrative weight
- Debilitated planets' shadows named directly (not softened)
- Central narrative tension = gap between ASC mask and dominant planet's reality

**Legacy Chart Format Normalization**
- `_normalize_legacy_chart()` converts old format (dict-keyed planets, string angles) to Helios format
- Handles charts imported before Helios integration
- Infers sect from Sun house position when not present

### New Constants
- `REPORT_TYPES` — 3 report types with full LLM instructions
- `FRAMEWORKS` — 5 interpretive frameworks (expanded from 2 `PERSPECTIVES`)
- `DERIVATIVE_HOUSES` — meanings for all 12 derivative positions
- `ASPECT_GEOMETRY` — 7 geometric relationship types
- `ANGULAR_HOUSES` — {1, 4, 7, 10}
- `PERSPECTIVES` maintained as legacy alias → `FRAMEWORKS`

### New Files
- `elections/2026-elections-brennan-schaim.pdf` — Brennan & Schaim electional report
- `elections/2026-elections-chart-data.pdf` — Chart data for elections
- `elections/2026-elections-summary.md` — Quick reference: all 24 elections + planetary events
- `reports/robin-natal-reading.md` — Robin's natal chart (first reading from new system)
- `reports/lisa-natal-reading.md` — Lisa's natal (narrative, psychological, M)
- `reports/lisa-natal-reading-v2.md` — Lisa's natal (calibrated dignity weighting)
- `reports/lisa-xl-technical.md` — Lisa's natal (technical, psychological, XL)

### Calibration Lessons
- Dignity score should drive narrative weight more than ASC archetype
- A peregrine/debilitated chart ruler delivers its sign's qualities CONDITIONALLY
- Leo ASC + peregrine Sun + Moon domicile 12H = warmth only when emotionally settled or externally recognized
- Mercury detriment = "jumps to conclusions," not "broad thinking" — name shadows directly
- Feedback from real people who know the chart subject is the ultimate calibration tool

### Future Roadmap (parked)
- **Evolutionary Astrology framework** — Pluto polarity point, nodal story, skipped steps
- **Archetypal Astrology framework** — Tarnas, outer planet cycle tracking
- **Framework-specific computation adjuncts** — extra data computed per framework
- **"What the chart wants" auto-detection** — scoring function recommends framework from chart signatures
- **Interactive Telegram flow** — inline buttons for chart selection → type → framework → size
- **Transit query language** — deeper drilling into specific transit periods
- **Full transit cycle tracking** — complete planetary return cycles
