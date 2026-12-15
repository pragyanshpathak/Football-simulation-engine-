# Architecture map

How the project is organised after the cleanup + folder-grouping pass.
Entry points stay at the root (so `python football.py` etc. keep
working), while loose modules are grouped into packages: `stadium/`
(visuals/colours), `game_data/` (squad database), `legacy/` (old LAN
scripts), alongside `tui/`, `auction/`, `tests/`, `docs/`, `assets/`.
A full `src/`-layout migration was considered and deliberately
deferred: it would churn every import in the game and tests for no
functional gain.

## Layers (bottom to top)

| Layer | Where | Notes |
|---|---|---|
| Data | `game_data/real_squads.py` | 49 leagues / 670 clubs / 17,849 players. Read-only source of truth; **not** converted to JSON (auction pool deep-copies from it and strips `potential`). |
| Engine (legacy cores) | `football.py` (Player Career + legacy LAN helpers), `manager_mode_career_3.py` (Manager Career 3.0, incl. the live date-based `_career_*` system), `stadium/` (`stadiums.py`, `stadium_components.py`, `colors.py`) | Print/input-coupled CLIs. The dead legacy season/cups cluster was removed in the cleanup pass. |
| Match engine | `match_engine.py` | Pure, attribute-based detailed-match core (XI effective ratings, Poisson-xG prediction, minute loop with chances/cards/subs/decisions). `manager_mode_career_3.simulate_detailed_match` is a thin printing adapter over it; TUI helpers call it structured. |
| TUI shell | `tui/` | Textual app: `app.py` (root + menu, command palette disabled), `manager_career.py` (Manager dashboard), `player_career.py`, `helpers.py` (anti-corruption bridge to the CLIs — monkeypatches stdout/sleep/input instead of refactoring them), `pitch_view.py` (shared pitch renderer), `styles.tcss`. |
| Auction core | `auction/` | Pure logic, no UI/I/O: `pool` (weighted nomination), `engine` (turn/free lots, custom first bid), `ai` (5 personalities), `finance`/`squad`/`stats`, `trading`, `tournament`, `savegame` (v3 JSON). |
| Online | `auction/net/` | Authoritative TCP/JSON server (`server.py`), snapshots (`protocol.py`), client (`client.py`). Rooms (codes), matchmaking, AI takeover + token reconnect, autosave per closed lot. |
| Browser | `auction/web/` | Stdlib HTTP bridge + single-page frontend. Each browser session is bridged 1:1 to an internal `AuctionClient`, so web/desktop-online share one engine and ruleset. |
| Legacy | `legacy/host.py`, `legacy/join.py` | Original Player Career LAN scripts. **Unmaintained**: handshake helpers live in `football.py` (`host_game`/`join_game`/`discover_hosts`); transport is length-framed JSON packets (no pickle) and the host broadcasts UDP discovery while waiting — still unauthenticated, trusted LAN only. Prefer auction online mode. |

## Entry points

| Command | What it runs |
|---|---|
| `python football.py` | TUI launcher (add `--cli` for console mode) |
| `python tui_app.py` | TUI launcher directly |
| `python manager_mode_career_3.py` | Manager Career console menu |
| `python football.py --cli` → option 4 | Manager Career via Player Career launcher |
| `python -m auction.net.server --port 9999` | Dedicated online auction server |
| `python -m auction.web.server --port 8080` | Browser auction server (share via tunnel/VPS) |
| `python legacy/host.py` / `python legacy/join.py` | Legacy Player Career LAN (see above) |

## State & saves

- Manager Career saves: `~/Documents/FootballGameSaves/*.json`
  (embeds the full mutated `real_squads`; legacy format, hash unverified).
- Player Career saves: CWD `*.json` (raw `Player.__dict__`).
- Auction saves: `~/Documents/FootballGameSaves/AuctionSaves/*.json`
  (versioned v3, atomic write, SHA-256 **verified** on load; includes
  trades + tournament; online rooms autosave as `online_<CODE>.json`).

## Known large files (future splits, not done here)

- `manager_mode_career_3.py` (~4.1k lines after cleanup) still mixes
  youth/scouting, formations, contracts, transfers (console), match
  engines, the `_career_*` system and the console shell. Splitting it
  is the natural next refactor but must be done behind the auction/TUI
  test suites, one subsystem at a time.
- `tui/manager_career.py` dashboard screen is ~1.9k lines (modals +
  44-method dashboard). Extract modals per-file when next touched.
- The TUI bridge (`tui/helpers.py`) monkeypatches `time.sleep`/`input`
  and captures stdout to reuse print-driven CLI engines; eliminating
  that requires print-free engine APIs (the auction engine is already
  built that way — new code should follow it).
