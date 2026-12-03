# Stella — Astrology and Divination MCP Server

**Repo:** [PoweredbyPugs/Stella-AI-Astrology-System](https://github.com/PoweredbyPugs/Stella-AI-Astrology-System) · **Version:** 2026.12.02 · [Changelog](CHANGELOG.md) · [All 126 tools](TOOLS.md)

Stella is one Python MCP server that gives an AI assistant a working astrological
practice. Its **126 tools** cover ephemeris computation, Hellenistic and Vedic timing,
cosmobiology, 9 Star Ki read from the Sun, the I Ching and the hexagram wheel, BaZi, a
Neo4j knowledge graph of source texts, a chart-reading generator, and a memory that
records what each reading got right.

Two ideas run through it:

- **Stella computes; the model reads.** Every number, date and figure comes from a tool.
  The tools that return whole tables (a life, a season) exist so the model never joins
  dozens of small results by hand, which is where errors come from.
- **Every tool takes a date.** Past, present or future, in the chart's own timezone where
  a chart is named.

## Contents

- [Architecture](#architecture) · [Quick start](#quick-start) · [Working with Stella](#working-with-stella)
- [Tool domains](#tool-domains-126-tools)
- [Life and season sheets](#life-and-season-sheets) · [The timing stack](#the-timing-stack) · [The Ki family](#the-ki-family) · [The hexagram wheel](#the-hexagram-wheel)
- [Chart readings](#chart-readings) · [Memory](#memory-what-each-reading-teaches) · [Cosmobiology](#cosmobiology) · [Knowledge graph](#knowledge-graph)
- [Serving](#serving) · [Files](#files) · [Configuration](#configuration) · [Tests](#tests) · [Roadmap](#roadmap)

---

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│  STELLA (this repo) — Python MCP server, stdio transport     │
│                                                              │
│  Sheets: a life or a season as one table                     │
│  Timing: ZR · profections · dasha · transits, any window     │
│  Ki: solar stack · Octave · Ki Changes · hexagram wheel      │
│  Cosmobiology: midpoints · solar arcs · 90° dial             │
│  Synthesis: chart_reading · memory · patterns · journals     │
└───────┬──────────────────┬──────────────────┬────────────────┘
        │ REST             │ Bolt             │ in-process
        ▼                  ▼                  ▼
┌───────────────┐  ┌───────────────┐  ┌────────────────────┐
│ HELIOS        │  │ NEO4J         │  │ pyswisseph         │
│ Swiss Ephem.  │  │ knowledge     │  │ local Swiss        │
│ REST API      │  │ graph         │  │ Ephemeris          │
│ (port 3000)   │  │ (bolt :7687)  │  │                    │
└───────────────┘  └───────────────┘  └────────────────────┘
```

- **pyswisseph** does most of the work in-process: transits, returns, progressions,
  eclipses, elections, zodiacal releasing, the whole Ki stack, the wheel, BaZi and the sheets.
- **[Helios](https://github.com/PoweredbyPugs/Helios)** (private) is a Node/Express
  wrapper of the Swiss Ephemeris. Stella needs it to generate a natal chart and for a
  few current-sky tools. Once a chart is saved, most tools no longer need Helios.
- **Neo4j** (optional) holds the source texts. Without it Stella runs minus the
  knowledge and graph tools.

**Where charts live.** `generate_chart` saves to `charts/<name>.json`, and that folder is
what every name-taking tool reads. Helios keeps its own copy. `store_chart` writes the
same folder by hand.

## Quick start

```bash
git clone https://github.com/PoweredbyPugs/Stella-AI-Astrology-System.git stella
cd stella
bash setup.sh
```

`setup.sh` creates the venv, installs dependencies, optionally starts Neo4j
(`docker compose up -d`) and prints an MCP client config. Run
`./.venv/bin/python stella_doctor.py` to health-check Helios, Neo4j and API keys.
[SETUP.md](SETUP.md) has the manual path and troubleshooting. Requires Python 3.11+.

---

## Working with Stella

The shortest correct path for each kind of job.

| Job | Calls, in order |
|---|---|
| **Add a person** | `generate_chart` (give `time_source` and `rodden_rating` when known). The chart is then readable by name everywhere. |
| **Write a reading** | `recall` (what is already known) → `chart_reading` → `reflect` what lands → `validate` when life confirms it. |
| **Find what is active now** | `discover` (ranked findings and the degrees where techniques pile up), then `get_timing_stack`. |
| **Check a whole life** | `get_life_sheet` for the years → `find_transits` for the cycle dates → `place_events` with the biography's dates. |
| **Read a season or a diary** | `journal_get` (or `journal_add` first) → `get_day_sheet` for the same dates. |
| **Read one period closely** | `get_octave_period` with `natal`; add `full=true` only when you want the long book text. |
| **Read a hexagram or line** | `get_wheel_reading`, or `get_octave_reading` for the Gnostic Book of Changes alone. |
| **Keep a rule across lives** | `pattern_define` once → `pattern_log` per life and period → `pattern_tally`. |
| **Correct the record** | `rate_reflection` to change a rating, `retire_reflection` for an insight that was wrong. Do not store it again. |

Principles for a reading: dignity drives narrative weight · whole sign houses · no
cookbook delineations · shadow named directly · the astrology is scaffolding, the
portrait is what shows.

---

## Tool domains (126 tools)

Per-tool descriptions are in [TOOLS.md](TOOLS.md).

| Domain | Tools | What it covers |
|--------|-------|----------------|
| **Life and season sheets** | 12 | `find_transits`, `get_life_sheet`, `get_day_sheet`, `place_events`; patterns across lives; rating and retiring insights; journals |
| **Helios Bridge** | 8 | Current sky, natal chart generation, charts held on Helios |
| **pyswisseph Native** | 10 | Transit timing and search, lunar and solar returns, progressions, elections, eclipses, ingresses, planetary hours, void-of-course Moons |
| **Timing Techniques** | 11 | Profections, zodiacal releasing (levels 1–5, windows, reports), the sky over a window, transits, dignity scoring |
| **Dasha & Timing Stack** | 3 | Vimshottari dasha, nakshatra transit, and `get_timing_stack` |
| **9 Star Ki & I Ching** | 6 | Natal Ki, cycles, narrative readings, hexagram casting, wisdom-text search |
| **Octave** | 12 | Periods at seven levels with figure, condition, native figure, shi, palace, point and line; mirrored and polarity figures; written forecasts and statements |
| **Convergence Ki** | 3 | The Ki stack read from the Sun, and the 15° gates |
| **Ki Changes** | 7 | Ki transitions as hexagrams with changing lines, hour to great age |
| **BaZi** | 3 | Four Pillars: natal chart, luck pillars, time pillars ([reference](docs/BAZI_REFERENCE.md)) |
| **Midpoints & Cosmobiology** | 4 | Ebertin's 90° dial: pictures, COSI interpretations, midpoint transits, solar arcs |
| **Hexagram Wheel** | 5 | A longitude, a sky or a chart as hexagram and line; the prenatal point and Rudd's eleven spheres; entries over a window; the reading |
| **Chart Reading** | 1 | `chart_reading`, the three-axis generator |
| **Knowledge Graph** | 5 | Hybrid search over the source texts, whole passages, placement interpretation |
| **Graph Traversal** | 14 | Depositor chains, receptions, aspect networks, rulership webs, synastry, raw Cypher |
| **Chart Storage** | 4 | `store_chart`, `load_chart`, `list_stored_charts`, `delete_chart` on `charts/` |
| **Memory** | 5 | `discover`, `reflect`, `recall`, `validate`, `chart_memory_stats` |
| **Autopoietic** | 4 | Self-creating reading sessions (diverge and converge) |
| **Sweph Passthroughs** | 9 | Direct Helios endpoints: retrogrades, stations, ingresses, daily transits, Moon for a date |

---

## Life and season sheets

A life check used to take dozens of calls joined by hand. These return the finished table.

- **`get_life_sheet(name, start, end, level)`** — one row per Ki year (or month): the
  personal number, the figure and whether a 5 borrowed its trigram, the profection lord
  (both lords, when a birthday falls inside the row), zodiacal releasing levels 1–2 for
  Spirit and Fortune with peaks and loosings, and the year's time lords. Every body's
  natal and prenatal hexagram is listed once at the top.
- **Double-lit** (year level only) — the year figure is the natal or prenatal hexagram
  of one of that year's time lords: the profection lord, the rulers of the level 2 signs
  from Spirit and Fortune, or a natal planet in those signs. Two independent clocks name
  the same hexagram. A matching hexagram alone does not count; the planet must also be a
  time lord that year.
- **`get_day_sheet(name, start, end)`** — one row per local day, read at local noon:
  principal and inner day numbers with their figures, the profection lords of the month
  and of the day (a twelfth of the year, and a twelfth of that), releasing levels 3–4, the Moon's
  sign, phase and hexagram, natal lines the Sun stands on, exact transits, and the dates
  the day's traces land on and come from. A Ki day is one degree of the Sun, so the row
  gives the time the number turns.
- **`find_transits(name, start, end, ...)`** — every exact pass in any window, in the
  chart's local time. A retrograde repeat is numbered ("2 of 3"). Returns, nodal returns
  and nodal reversals are marked; the node is the true node. With no planet named it gives
  the cycle dates only: Jupiter to Pluto and the node against their own natal place.
- **`place_events(name, events, scores)`** — dated events on their year and day, and
  paired along the six lines of the circuit: interval traces 1→4, 2→8, 5→7 (inside one
  run of nine) and octave traces 4→2, 8→5, 7→1 (into the next). A pair with an event at
  one end only is `quiet`. Strong or loose is the reader's judgement, passed in `scores`
  and kept in the pattern log.
- **Patterns** — `pattern_define`, `pattern_log`, `pattern_tally` hold a rule that spans
  lives and count its outcomes by life, natal number and element.
- **Journals** — `journal_add` and `journal_get` keep dated diary entries per chart,
  with each source's date offset recorded once, so a pass can resume in another chat.
  `journal_fetch_my_day` reads Eleanor Roosevelt's My Day columns from the GWU edition.

Pinned in the tests: Darwin 1848 (figure 22, Jupiter natal 22.6) and 1856 (47, Mars
prenatal 47.2), Lincoln 1865 (47, Mars), Victoria 1861 (36, Pluto natal 36.6), and
Lincoln 1848 as the control that must not flag.

---

## The timing stack

`get_timing_stack` layers four independent systems over one moment and reports where
the same planetary signature surfaces in more than one:

1. **Vimshottari dasha** — five levels from the natal Moon's nakshatra
2. **Zodiacal releasing** — Spirit and Fortune, levels 1–5, peaks and loosing of the bond
3. **Nakshatra transit** — the Moon's nakshatra, lord and pada
4. **9 Star Ki** — the current Ki cascade

For a span of time use `get_zr_periods` (releasing over a window), `get_sky_window`
(lunations, ingresses, stations, eclipses and transits over a window) or the sheets
above. References: [docs/ZR_REFERENCE.md](docs/ZR_REFERENCE.md),
[docs/KI_REFERENCE.md](docs/KI_REFERENCE.md).

---

## The Ki family

- **9 Star Ki** (`get_ki`, `get_ki_cycle`, `get_ki_reading`, `get_daily_ki`) — the Lo Shu
  numbers. The natal three are the principal (year), the inner (month) and the third.
  `get_daily_ki` shows all seven levels for any instant.
- **The Octave** (`get_octave`, `get_octave_period` and ten more) — nine consecutive
  periods at any level, starting from a 1, read on the enneagram. Each period is an
  I Ching figure, the level's trigram over its container's, read through the Gnostic
  Book of Changes. [docs/OCTAVE_REFERENCE.md](docs/OCTAVE_REFERENCE.md).
- **Ki Changes** (`get_ki_changes`, the `ki_change_*` family) — the transition between
  two Ki states as a hexagram with changing lines and a Wu Xing relation.
- **Convergence Ki** (`get_convergence_ki_now`, `get_synodic_gate_now`,
  `get_natal_gates`) — experimental: real bodies crossing the 15° mid-sign gates.

### The timekeeping stack

One hand on the clock: the Sun. Every level is how far it has moved past the Lichun gate
(15° Aquarius). A year is 360°, a month 30°, a day 1° (a degree-day, about 24 hours, longer
in summer), an hour 5′ (about two hours). Nothing turns at midnight. Twelve of anything is
its parent and nine of anything is one cycle of its numbers; 12 mod 9 = 3 and 30 mod 9 = 3,
so every level opens on an Earth number (2, 5, 8) and the running count is the lock. Global
anchors live in `ki_levels.py` (years and above) and `ki_solar.py` (day and hour):

| Level | Length | Global anchor |
|---|---|---|
| hour | 5′ of the Sun, 12 per day | opening = 3·day + 8 (day 8 opens hour 5) |
| day | 1° of the Sun, 30 per month | every Lichun opens day 8 |
| month | Sun at 15° of each sign | Feb 2026 = 8 |
| year | Lichun to Lichun | 2026 = 1 |
| great year | 12 years | Lichun 2010 opens 2 (2022 opens 1) |
| Ki Age | 144 years | Lichun 2010 opens 5 |
| great age | 1,728 years, 24° of precession | Lichun 2010 opens 8 |

The great age is one fifteenth of the 25,920-year precession cycle. The vernal point reached
24° past the Lahiri sidereal zero in 2010, and the gate is the Lichun before that crossing, so
Lichun 2010 opened the great age, the Ki Age and the great year together: 8 · 5 · 2 · 8 · 2 ·
8 · 5, each level three below the one above. A level is Earth at its own seam only when its
parent turns too, which is why the 2022 great year is 1.

Personal numbers at every level are the natal year read against the matching global
level: `personal = ((natal − global + 4) mod 9) + 1`.

### The 5 rule

Ki 5 is the centre of the Lo Shu and has no trigram. Two different uses, kept apart:

- **Reading** (the three-number natal triple and the `get_ki*` reading tools): no
  hierarchy, just the numbers. A 5 in the middle takes on the other numbers' character.
- **Timekeeping** (the octave, Ki Changes, the daily stack): a 5 inherits the trigram of
  the nearest level above it that is not 5, walking up as far as needed. A 5 over 5 is the
  parent's trigram doubled. A personal 5 inherits up the personal chain only. Every figure
  that inherited says so (`"inherited": [{"level": "day", "from": "month"}]`).

Rule and resolver in `hub_inheritance.py`; the full account in
[docs/KI_REFERENCE.md](docs/KI_REFERENCE.md).

---

## The hexagram wheel

`wheel.py` reads a longitude as a hexagram and a line: 64 slices of 5.625° in Fu Xi
order, six lines of 0.9375° each, hexagram 41 line 1 at 2° Aquarius (the layout Gene
Keys shares with Human Design; `pin` turns it).

- `get_hexagram_at` — one point. `get_wheel_sky` — every body at an instant.
- `get_wheel_profile` — a stored chart at birth and at the **prenatal moment**, when the
  Sun stood 88° before its natal place. Every planet has a natal and a prenatal hexagram.
- `get_wheel_timing` — when each body enters a hexagram or line over a window.
- `get_wheel_reading` — the text, in two voices: Rudd's Gene Key and the Gnostic Book of Changes.

---

## Chart readings

`chart_reading` places a reading in a three-axis space, **Type × Framework × Size**,
and runs the full computation for every combination. Guide: [CHART_WORKFLOW.md](CHART_WORKFLOW.md).

- **Type:** `technical` · `narrative` · `poem` · `ki` · `cosmobiogram` · `autopoietic`
- **Framework:** `psychological` · `deterministic` · `hellenistic` · `stoic` ·
  `mythological` · `cosmobiological` · `ki` (mixable)
- **Size:** `xs` (a few sentences) to `xl` (many pages), with a temperature dial
- **Add-ons:** `+Midpoints`, `+Solar Arcs`, `+Sabian`, `+ZR`, `+Transits`, `+Ki`

Each reading computes the natal chart with lots, depositors and sect, whole sign houses,
essential dignities, derivative houses, profections, releasing, transits and grounding
from the knowledge graph. The strongest planet by dignity leads the narrative.

The `autopoietic` type runs several biographically blind passes through distant
frameworks, then keeps only the claims that recur independently. Protocol:
[AUTOPOIETIC.md](AUTOPOIETIC.md).

---

## Memory: what each reading teaches

```
discover() → surfaces signal → reading
     ↓                            ↓
  reflect() ← stores what landed ← feedback
     ↓
  recall() → informs the next reading
     ↓
  validate() → adjusts technique weights
```

- **`discover(name)`** — runs midpoint transits, solar arcs and tight transits together
  and ranks them, with the degrees where several techniques converge.
- **`reflect`** — stores an insight, prediction or life event with its techniques,
  placements and a 1–5 rating.
- **`recall`** — searches a chart's insights by type, technique, tag, rating or text.
  Retired insights are left out unless `include_retired`.
- **`validate`** — confirms or denies an insight and adjusts its techniques' weights,
  once per insight however often it is called.
- **`rate_reflection`**, **`retire_reflection`** — change a rating, or retire an insight
  that was wrong, without storing a duplicate.
- **`chart_memory_stats`** — technique rankings, validation rates, most-referenced placements.

Memory is one file per chart in `charts/memory/` and is not committed.

---

## Cosmobiology

Ebertin's 90° dial: `get_midpoint_pictures`, `get_midpoint_interpretation` (COSI
delineations for 78 pairs), `get_midpoint_transits`, and `get_solar_arcs` (the true
solar arc at any date). The `cosmobiogram` reading type builds a midpoint-centred
analysis. Details: [COSMOBIOLOGY.md](COSMOBIOLOGY.md).

---

## Knowledge graph

Source texts in Neo4j, built by `build_graph.py` and the `graph/` scripts
(`docker compose up -d` starts a local instance). Five layers: technical (Brennan,
Lehman, Hand, Ebertin), psychological (Sasportas, Pelletier, Greene), archetypal
(Tarnas, Hillman, Moore, Coppock), hermetic (Agrippa, Crowley's 777) and divinatory
(Gnostic Book of Changes, Gene Keys, Waite, Tao Te Ching), plus Ra Uru Hu's Rave I'Ching and Line
Companion, where every hexagram line names the planet that exalts it and the one in detriment
(`graph/ingest_rave.py`).

`knowledge_search` is hybrid: a local embedding model (Ollama, `qwen3-embedding:4b`)
finds passages by meaning, Lucene finds exact names, and the rankings are fused. Without
Ollama it falls back to full text. A result shows the first 800 characters and an id;
`full=true` returns whole passages and `knowledge_passage` reads on from an id.
`hexagram` (1–64) keeps a search inside one chapter; `section` matches heading words.
Rebuild with `python -m graph.rebuild_knowledge`.

The 14 `graph_*` tools traverse chart structure: depositor chains, receptions, rulership
webs, synastry, raw Cypher.

---

## Serving

One stdio server, `stella_server.py`, with three ways in:

| Front | Used by | How |
|---|---|---|
| stdio | Local MCP clients | The client spawns `stella_server.py` under `.venv` |
| `stella_http.py`, port 8811 | claude.ai | Streamable HTTP, GitHub OAuth, Tailscale Funnel on 443 |
| `stella_ws.py`, port 8812 | Obsidian Bulbasaur Chat | WebSocket to stdio, tailnet only, token in the URL |

After a code change, restart the HTTP service so new tools appear:
`launchctl kickstart -k gui/$(id -u)/com.poweredbypugs.stella-http`. The WebSocket
bridge starts a fresh server per connection. A client that was already connected keeps
its old tool list until it reconnects.

### Obsidian from any device (`stella_ws.py`)

The Bulbasaur Chat plugin's "http" transport is a bare WebSocket carrying stdio-style
JSON-RPC frames: no headers, no OAuth. So it cannot use the claude.ai endpoint, and
spawning `ssh` from inside Obsidian needed Remote Login on the mini. `stella_ws.py`
bridges instead: each WebSocket connection gets its own `stella_server.py` child,
frame ↔ line, and the child dies with the socket.

```
Obsidian ──WSS :8812──▶ tailscale serve (tailnet only, TLS) ──▶ 127.0.0.1:8812  stella_ws.py
                                                              │ one stdio child per socket
                                                              ▼
                                                       stella_server.py
```

- **Auth.** The plugin cannot send headers, so the secret rides as `?token=` in the
  URL and is compared constant-time. The port is published tailnet-only, never Funnel,
  so the tailnet is the outer wall and the token the inner one. Wrong or missing token
  gets HTTP 401 before any child is spawned.
- **Service.** `deploy/com.poweredbypugs.stella-ws.plist` → `scripts/run-stella-ws.sh`
  (loads `.env`, runs under `.venv-http`). Logs in `~/Library/Logs/stella-ws*.log`.
- **Publish once:** `tailscale serve --bg --https=8812 http://127.0.0.1:8812`.
- **Plugin entry** (same on every computer, including the mini): transport `http`,
  endpoint `wss://<magicdns>.ts.net:8812/mcp?token=<STELLA_WS_TOKEN>`.
- Tests: `tests/test_stella_ws.py` (runs under `.venv-http`).

### claude.ai from any device (`stella_http.py`)

Stella's tools are also served over Streamable HTTP so claude.ai can use them as a
custom connector without the desktop app.

```
claude.ai ──HTTPS :443──▶ Tailscale Funnel (path mounts) ──▶ 127.0.0.1:8811  stella_http.py (fastmcp proxy, GitHub OAuth)
                                                        │ stdio, persistent child
                                                        ▼
                                                 stella_server.py  (unchanged; Hermes still spawns it directly)
```

- **Single source of truth.** `stella_http.py` is a *proxy*: it spawns `stella_server.py`
  and discovers its tools at runtime, so new tools appear automatically after a restart
  of the service. The stdio server and the Hermes/omi path are untouched.
- **Two venvs on purpose.** `stella_server.py` pins the official SDK (`mcp` 1.x) in
  `.venv`; the proxy needs `fastmcp` 4.x (`mcp` 2.x) and lives in `.venv-http`
  (`requirements-http.txt`). The proxy pins the backend to the classic handshake.
- **Auth.** `GitHubProvider` handles OAuth 2.1 + dynamic client registration (what
  claude.ai speaks); `stella_http_policy.LoginAllowlist` then admits only the GitHub
  logins in `STELLA_ALLOWED_GH_LOGINS`. The service refuses to start if any auth setting
  is missing. `STELLA_HTTP_DENY_TOOLS` (comma list, empty by default) hides/blocks named
  tools if you ever want fewer than all of them exposed.
- **Identity check.** Every `get_convergence_ki_now` payload carries a `build` block
  (git sha, code path, `loaded_at`); if a client ever shows stale behaviour, that block
  says which process answered.

Setup (once):
1. GitHub → Settings → Developer settings → OAuth Apps → New. Homepage
   `https://<magicdns>.ts.net`, callback `https://<magicdns>.ts.net/auth/callback`.
   Paste the client id/secret into `.env` (see `.env.example`).
2. `python3.14 -m venv .venv-http && .venv-http/bin/pip install -r requirements-http.txt`
3. Publish on **port 443** — claude.ai's connector fetcher never connected to a
   non-standard port (10000 was tried first and got "No server responded"). Port 443 can
   be shared with another site: mount only Stella's paths, each with the same path on the
   backend URL so Tailscale forwards it unstripped. Use `tailscale funnel`, not
   `tailscale serve` — `serve` on a Funnel port silently turns Funnel *off* for that port.
   ```
   for p in /mcp /.well-known/oauth-authorization-server /.well-known/oauth-protected-resource \
            /authorize /consent /register /token /auth/callback; do
     tailscale funnel --bg --https=443 --set-path $p http://127.0.0.1:8811$p
   done
   tailscale funnel status   # the 443 block must say "(Funnel on)"
   ```
   Persists across reboots. Remove one mount with `tailscale funnel --https=443 --set-path <path> off`.
4. `cp deploy/com.poweredbypugs.stella-http.plist ~/Library/LaunchAgents/ &&
   launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.poweredbypugs.stella-http.plist`
   Logs: `~/Library/Logs/stella-http.{log,err.log}`.
5. claude.ai → Settings → Connectors → Add custom connector → `https://<magicdns>.ts.net/mcp`.
   claude.ai seems to cache a failed probe per URL, so if a first attempt failed, change
   the URL rather than retrying it.

Operations: restart with `launchctl kickstart -k gui/$(id -u)/com.poweredbypugs.stella-http`
(also how new tools become visible). Rotate the GitHub secret by regenerating it in the
OAuth App, updating `.env`, and restarting. Tests: `.venv-http/bin/python -m pytest tests/test_stella_http.py`.

Local path note: the canonical checkout is `/Volumes/Shirahoshi/HermesNode/clawd/stella`;
`~/Documents/Projects/stella` is a symlink to it.

---

## Files

```
stella/
├── stella_server.py        # MCP server: tool registration (FastMCP, stdio)
├── sheets.py               # Life sheet, day sheet, event placing, double-lit
├── patterns.py             # Rules that span lives: define, log, tally
├── journals.py             # Dated diary entries per chart; My Day fetch
├── ephemeris.py            # pyswisseph: transits over any window, returns, progressions, eclipses
├── sky.py                  # The sky at an instant and over a window
├── zr.py / zr_report.py    # Zodiacal releasing and reports
├── dasha.py                # Vimshottari dasha, nakshatra transit, timing stack
├── ki.py / ki_reading.py   # 9 Star Ki and the three-number readings
├── ki_levels.py            # Lo Shu arithmetic; great year, Ki Age and great age anchors
├── ki_solar.py             # The stack read from the Sun: degree-days, degree-hours, boundaries
├── hub_inheritance.py      # The 5 rule
├── ki_changes.py           # Ki transitions as hexagrams
├── octave*.py              # Octave engine, packet, ledger, tools and written forecasts
├── skyki.py                # The Ki hour with the sky
├── wheel.py                # The hexagram wheel and the prenatal moment
├── convergence_ki.py       # Experimental astronomical Ki (15° gates)
├── midpoints.py / voc.py   # 90° dial; void-of-course Moon
├── stella_http.py / stella_ws.py   # Remote fronts (see Serving)
├── stella_config.py / stella_doctor.py   # Config resolution; health checks
├── build_graph.py, graph/  # Knowledge graph build, ingestion, traversal
├── api_bridge/             # REST bridge on port 3010
├── tests/                  # pytest suites
├── charts/                 # Chart JSON, memory, journals (private; four historical charts are committed)
├── data/                   # Gnostic Book of Changes, Gene Keys names, 777, patterns
├── docs/                   # KI, ZR, OCTAVE and BAZI references; specs and plans
└── setup.sh, docker-compose.yml
```

Docs: [SETUP.md](SETUP.md) · [TOOLS.md](TOOLS.md) · [CHART_WORKFLOW.md](CHART_WORKFLOW.md) ·
[AUTOPOIETIC.md](AUTOPOIETIC.md) · [COSMOBIOLOGY.md](COSMOBIOLOGY.md) · [CHANGELOG.md](CHANGELOG.md)

## Configuration

Set these in `.env` at the repo root (see `.env.example`); `stella_config.py` loads it at startup.

| Variable | Needed for | Default |
|----------|-----------|---------|
| `SWEPH_API_BASE` | Chart generation, current-sky tools | `http://baratie:3000` |
| `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASS` | Knowledge graph (optional) | `bolt://localhost:7687`, `neo4j`, see `.env.example` |
| `STELLA_EMBED_URL`, `STELLA_EMBED_MODEL` | Search by meaning | `http://127.0.0.1:11434`, `qwen3-embedding:4b` |
| `SWEPH_EPHE_PATH` | Ephemeris files | Found automatically |
| `DATA_DIR` | Octave cache and `patterns.json` | `data/` |
| `OPENROUTER_API_KEY`, `TYPESAFE_API_KEY`, `FORECAST_MODEL` | The three Octave tools that write | none |
| `STELLA_WS_TOKEN`, `STELLA_WS_PORT` | `stella_ws.py` | none, `8812` |
| GitHub OAuth settings, `STELLA_ALLOWED_GH_LOGINS` | `stella_http.py` | none; the service refuses to start without them |

## Tests

```bash
.venv/bin/python -m pytest tests            # everything but the HTTP front
.venv-http/bin/python -m pytest tests/test_stella_http.py tests/test_stella_ws.py
```

`tests/test_tool_registry.py` pins the tool count; change it when a tool is added, with
the numbered row in [TOOLS.md](TOOLS.md) and an entry in the changelog. The sheet tests
use the four committed charts (darwin, lincoln, victoria, roosevelt). Older tests read
private charts (`chris`, `lisa`) and need those files present locally.

## Known issues

- **Founders Online** answers this server with a bot challenge, so there is no fetch
  tool for it. Its entries go in through `journal_add`.
- **Two test files skip on a fresh clone.** `tests/test_skyki.py` and `tests/test_dignity.py` check against a living person's reading, kept locally and not committed.
- **Names with spaces** are saved as different filenames by Helios and by `charts/`.
  Use one-word chart names.
- **ChromaDB on Python 3.14** is broken (pydantic v1). The `.ingest-venv` (3.13) works
  for ingestion; runtime queries go through Neo4j.

## Roadmap

- [ ] Timeline picture from the life sheet: one lane each for great year, year number, releasing, time lords and events
- [ ] Double-lit at month and day level (still being worked out)
- [ ] Rule testing against chance, sealed calls and decoys (deferred)
- [ ] Journal lookup by date for My Day; other diaries
- [ ] `discover` reads chart memory to weight findings
- [ ] 777 correspondence lookup (reverse lookups by planet, tarot, colour)
- [ ] Evolutionary Astrology framework; framework auto-detection from chart signatures
- [ ] Geomancy casting; Seven Strings seed moment calculator
- [ ] Natal Ki by birth instant in the older `ki_calendar` path (the solar stack already cuts by instant)
