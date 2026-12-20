# FIFA-69 — Football Management & Simulation Game

A football management game built around a tick-based spatial simulation engine (`spatial_engine.py`, frozen at the E-FREEZE1 baseline) and a real club/player database (49 leagues, 670 clubs, 17,849 players from `game_data/real_squads.py` with authentic FC27 attributes).

The recommended way to play is the new **graphical application**: a Vite + React + TypeScript frontend (`frontend/`) talking to a Python standard-library backend (`backend/`) over localhost — Manager Career creation/loading/saving, a live career dashboard, and full squad management (player profiles, comparison, squad depth and selection workspace) built on the existing career engine. The original terminal interfaces remain fully functional: **Player Career Mode**, **Manager Career Mode 3.0** in Textual (`tui/`), and a complete **Multiplayer Auction Mode** (local pass-and-play, LAN/online rooms, and a browser version).

**Development status:** simulation frozen and regression-tested; graphical app Phases 1–3 complete (shell + real data, Manager Career integration, squad management). Live graphical Matchday (Phase 5), interactive tactics editor (Phase 4), transfers/scouting UI (Phase 6), Player Career/Auction integration into the new shell (Phase 7) and packaging (Phase 8) are upcoming — the graphical game is in active development and not yet feature-complete.

## Features

- **Graphical application (`frontend/` + `backend/`, Phases 1–3)**:
  - Midnight Ink + Pitch Green desktop-style shell: persistent sidebar (Home, Squad, Tactics, Transfers, Competitions, Club, Matchday, Auction, Settings), contextual top bar with backend status.
  - **Manager Career**: create/link careers through a country → league → club → manager wizard, load existing saves, save from the top bar, advance days / to next match with the genuine career progression (AI fixtures simulated, your fixture stops at Match Ready for the Phase 5 live match interface).
  - **Career dashboard**: club overview, next fixture, league table, finances (budget + wage bill), recent results, inbox/news from real career events, pending-event choices.
  - **Squad management**: searchable/sortable/filterable squad table, depth by position group, player profiles with real FC27-derived attributes, two-player comparison, and a starting-selection workspace (session-scoped, ready for the Phase 4 tactics editor).
  - **Database Explorer**: browse all 49 leagues / 670 clubs / real squads without starting a career.
  - Backend is Python standard library only (`ThreadingHTTPServer`); frontend/backend communicate over localhost JSON. The frozen simulation is consumed as-is — no engine changes.
- **Spatial match engine (`spatial_engine.py`, frozen)**:
  - Tick-based (0.1s) 22-player spatial simulation: formations, roles/duties, tactical instructions, pressing/marking (incl. the approved E-LINE4 defensive-line floor), frozen-trajectory passing (E-PASS1), calibrated shooting placement (E2) with xG telemetry (E-XG1), rebounds, set pieces, substitutions and stamina.
  - Used for detailed managed-team matches in the TUI live screen, Quick Match, and the standalone 2D viewer (`viewer/`, dev tool).
- **Player Career Mode (`football.py`)**:
  - Create players across global clubs and positions (`Forward`, `Midfielder`, `Defender`).
  - Simulate seasons with training focuses, injuries, transfers, trophies, drama/fan events, and AI rivals.
  - Head-to-head showdowns and LAN multiplayer (`host.py` / `join.py`).
- **Multiplayer Auction Mode (`auction/`, `tui/auction_*.py`, `auction/web/`)**:
  - 2–8 managers (human + AI personalities: Aggressive, Bargain Hunter, Youth Specialist, Tactical, Opportunist), custom names/clubs/colours, €250M budgets and configurable positional squad requirements.
  - Weighted-random nomination from `real_squads.py` (OVR 80+ by default; potential hidden, market value shown for reference only). A randomly chosen manager makes the first bid at his own chosen amount — never an automatic price.
  - Two formats: turn-by-turn bidding, and free real-time bidding with a 60-second closing countdown that resets on every bid. Permanent withdrawal, full auction history, demand indicators.
  - Manager-to-manager **Trading Centre** (cash/player bundles, accept/reject/counteroffer, AI negotiation), stats dashboards, pitch view of any manager's squad, and a **Tournament** (league / knockout / groups+knockout) with manual formation & XI selection using the existing match engine.
  - Versioned save/resume (`~/Documents/FootballGameSaves/AuctionSaves/`, integrity-verified).
  - **Online/LAN**: authoritative TCP server with private room codes and public matchmaking; disconnects are taken over by AI and can be reclaimed with a reconnect token.
  - **Browser version**: same engine served over HTTP — friends join from any browser with just a link + room code (see below).
- **Manager Career Mode 3.0 (`manager_mode_career_3.py`)**:
  - Manage real clubs across leagues powered by `real_squads.py`.
  - Date-based calendar with League, Domestic Cup, and UEFA Champions League competitions.
  - Squad tactics & formations, transfer market & AI transfers, contract management, youth academy & scouting, and ASCII stadium upgrades (`stadium/` package).
  - Detailed matches use the attribute-based match engine (`match_engine.py`): position-aware XI ratings (age/morale/fatigue/formation fit), calibrated xG win/draw/loss prediction shown in a pre-match preview, minute-by-minute chances, set pieces, cards, injuries, substitutions and manager decisions, with a stats-rich report.
  - Save/load career progress to `~/Documents/FootballGameSaves`.

## Requirements

- **Python 3.10+** (tested on Python 3.13) — backend and simulation use the standard library only
- **Textual** (`pip install -r requirements.txt`) for the interactive TUI (falls back to classic CLI if Textual is unavailable, or run with `--cli`)
- **Node.js 20+** (only for the graphical frontend; use `npm.cmd` on PowerShell if script execution is blocked)

## Getting Started

Install dependencies:

```bash
pip install -r requirements.txt
# or, as an installable project:
pip install -e .
```

Run the Textual UI launcher (Player Career Mode, Quick Match, and Manager Career Mode 3.0):

```bash
python football.py
# or directly:
python tui_app.py
```

### Graphical application (recommended)

Terminal 1 — backend (port 8766, Python standard library only):

```powershell
python -m backend.server
```

Terminal 2 — frontend dev server (port 5173):

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Then open http://127.0.0.1:5173/ . With no career loaded you get the entry
screen (Continue / New Career wizard / Load list / Database Explorer);
creating or loading a career turns Home into the Manager Career dashboard.
The backend owns the single active career; saves use the original JSON
save format in `~/Documents/FootballGameSaves`. Development notes and the
full API table are in `frontend/README.md`.

### Standalone 2D match viewer (development tool)

```bash
python -m viewer.server   # http://127.0.0.1:8765 — live spatial match, 1x/2x/4x speed
```

Run the classic text CLI instead:

```bash
python football.py --cli
# or Manager Mode CLI directly:
python manager_mode_career_3.py
```

### Multiplayer Auction — local (same computer)

Run the game, choose **4. Multiplayer Auction**, configure 2–8 managers
(human/AI), then bid against humans (shared keyboard, manager chooser)
and AI managers. Trading Centre and Tournament buttons appear in the
auction room.

### Multiplayer Auction — online/LAN (desktop)

From the auction setup screen choose **Online / LAN Auction**. Creating
a room on your own computer starts the embedded server automatically;
share the room code (and your IP:port) with friends, who join with it.
A dedicated server can also be run headless:

```bash
python -m auction.net.server --port 9999
```

Private rooms use 6-character codes; Quick Matchmaking queues humans
and fills remaining seats with AI. If a player disconnects, an AI
temporarily controls their team and they reclaim it by reconnecting
with their token.

### Multiplayer Auction — browser version

No installs for friends — they open a link and enter the room code:

```bash
# terminal 1 (from the project folder):
python -m auction.web.server --port 8080
# terminal 2 (free public link, requires cloudflared):
cloudflared tunnel --url http://localhost:8080
```

Send friends the printed `https://…trycloudflare.com` link plus the room
code from **Create Private Room**. On your own PC use
`http://localhost:8080`. Trading/tournament web panels continue the same
server-side state; the desktop app can also load online autosaves
(`AuctionSaves/online_<CODE>.json`) locally.

> Reachability notes: a room code only identifies a room *inside one
> server* — friends also need a reachable address (same Wi-Fi IP, a
> Tailscale IP such as `100.x.x.x`, a forwarded port, or the tunnel
> link). `127.0.0.1`/`localhost` only ever reaches the host's own PC.

### Legacy Player Career LAN

```bash
python legacy/host.py   # host machine
python legacy/join.py   # joining machine (same local network)
```

> Note: these legacy standalone scripts predate the auction online mode.
> They now transport state as length-framed JSON packets (no pickle) and
> the host broadcasts UDP discovery while waiting for a connection, but
> the protocol has no authentication — trusted LAN only. Prefer the
> auction online mode above for multiplayer.

## Project Structure

| File | Description |
| --- | --- |
| `football.py` | Main launcher (launches Textual TUI by default; `--cli` for classic mode), Player Career Mode, and multiplayer helpers |
| `tui_app.py` / `tui/` | Textual terminal UI (`app.py`, `player_career.py`, `manager_career.py`, `helpers.py`, `styles.tcss`, `pitch_view.py`, `auction_setup.py`, `auction_room.py`, `auction_trade.py`, `auction_tournament.py`, `auction_online.py`) |
| `auction/` | Multiplayer Auction engine: `models`, `pool` (weighted nomination), `engine`, `ai`, `finance`, `squad`, `stats`, `trading`, `tournament`, `savegame` |
| `auction/net/` | Authoritative online server (`server.py`), wire protocol/snapshots (`protocol.py`), client (`client.py`) |
| `auction/web/` | Browser version: stdlib HTTP bridge (`server.py`) + single-page frontend (`static/index.html`) |
| `manager_mode_career_3.py` | Manager Career Mode 3.0 engine |
| `spatial_engine.py` | Frozen tick-based spatial match simulation (passes, shooting, marking, E-LINE4 floor, E-PASS1 trajectories) |
| `match_engine.py` | Classic minute-based match engine (AI fixtures, predictions, quick simulation) |
| `backend/` | Graphical-app backend: stdlib HTTP API (`server.py`) + services (`data_service.py`, `career_service.py` over `tui/helpers.py`) |
| `frontend/` | Graphical application: Vite + React + TypeScript (shell, career dashboard, squad management, database explorer) |
| `viewer/` | Standalone 2D live-match viewer (development tool; superseded by the frontend Matchday screen in Phase 5) |
| `game_data/real_squads.py` | Club and player database across leagues (Python data module) |
| `game_data/players_fc27.csv` | Authentic FC27 player attributes matched onto squad players at runtime |
| `stadium/` | Stadium visuals/upgrades (`stadiums.py`), components (`stadium_components.py`), ANSI `colors.py` |
| `legacy/host.py` / `legacy/join.py` | Legacy standalone LAN entrypoints (unmaintained, see note above) |
| `docs/ARCHITECTURE.md` | Module map and layering notes |
| `assets/` | Game logo and icon assets |
| `tests/` | Smoke tests, Textual pilot tests, and auction tests (pool/engine/AI/trading/tournament/save/network/web) |

## Running Tests

```bash
python -m unittest discover -s tests -v
# auction suites only (fast, ~seconds):
python -m unittest tests.test_auction_pool tests.test_auction_engine \
  tests.test_auction_finance_stats tests.test_auction_ai \
  tests.test_auction_savegame tests.test_auction_trading \
  tests.test_auction_tournament tests.test_auction_net tests.test_smoke
# graphical backend suites:
python -m unittest tests.test_backend tests.test_career_service
# frontend (Vitest):
cd frontend && npm.cmd test && npm.cmd run build
```

The full suite is green at the simulation freeze (240 tests, engine blob
`561bc8d…`); graphical-app phases added backend/frontend coverage on top
without touching the frozen simulation. The corrected final 20-match
simulation reference dataset lives in `validation/final_baseline_20.jsonl`.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for branch and Pull Request guidelines.
