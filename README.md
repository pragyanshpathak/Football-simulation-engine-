# FIFA-69 — Football Career & Manager Simulator

A terminal-based Python football simulation featuring **Player Career Mode** (including LAN multiplayer) and **Manager Career Mode 3.0** with real club squads, date-based season calendars, transfers, youth academies, contracts, and stadium management.

## Features

- **Player Career Mode (`football.py`)**:
  - Create players across global clubs and positions (`Forward`, `Midfielder`, `Defender`).
  - Simulate seasons with training focuses, injuries, transfers, trophies, drama/fan events, and AI rivals.
  - Head-to-head showdowns and LAN multiplayer (`host.py` / `join.py`).
- **Manager Career Mode 3.0 (`manager_mode_career_3.py`)**:
  - Manage real clubs across leagues powered by `real_squads.py`.
  - Date-based calendar with League, Domestic Cup, and UEFA Champions League competitions.
  - Squad tactics & formations, transfer market & AI transfers, contract management, youth academy & scouting, and ASCII stadium upgrades (`stadiums.py`, `stadium_components.py`).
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

### LAN Multiplayer

On the host machine:
```bash
python host.py
```

On the joining machine (same local network):
```bash
python join.py
```

## Project Structure

| File | Description |
| --- | --- |
| `football.py` | Main launcher (launches Textual TUI by default; `--cli` for classic mode), Player Career Mode, and multiplayer helpers |
| `tui_app.py` / `tui/` | Textual terminal UI (`app.py`, `player_career.py`, `manager_career.py`, `helpers.py`, `styles.tcss`) |
| `manager_mode_career_3.py` | Manager Career Mode 3.0 engine |
| `real_squads.py` | Club and player database across leagues |
| `stadiums.py` | Stadium visuals, upgrades, and customization |
| `stadium_components.py` | Modular `Stand`, `Roof`, `Lighting`, and `Scoreboard` classes |
| `colors.py` | ANSI terminal color constants |
| `host.py` / `join.py` | Standalone LAN multiplayer entrypoints |
| `career_calendar.py` | Standalone calendar/standings utilities |
| `stage1_manager_patch.py` | Legacy patch reference snippet for calendar integration |
| `assets/` | Game logo and icon assets |
| `tests/` | Automated smoke tests |

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for branch and Pull Request guidelines.
