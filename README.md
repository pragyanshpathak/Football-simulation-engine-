# FIFA-69 — Football Career & Manager Simulator

A terminal-based Python football simulation featuring **Player Career Mode**, **Manager Career Mode 3.0**, and a complete **Multiplayer Auction Mode** (local pass-and-play, LAN/online rooms, and a browser version) built on real club squads from `real_squads.py`.

## Features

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

- **Python 3.10+** (tested on Python 3.13)
- **Textual** (`pip install -r requirements.txt`) for the interactive TUI (falls back to classic CLI if Textual is unavailable, or run with `--cli`).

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
| `game_data/real_squads.py` | Club and player database across leagues (Python data module) |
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
```

Known pre-existing failure: `test_tui.TextualPilotTests.test_manager_career_flow`
fails at a pilot coordinate click on a hidden-tab button
(`OutOfBounds`) — present before the auction work and unrelated to it.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for branch and Pull Request guidelines.
