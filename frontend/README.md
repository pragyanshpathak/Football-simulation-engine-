# FIFA-69 Frontend (Phase 1–2)

Graphical shell for FIFA-69: Vite + React + TypeScript frontend talking to a
Python standard-library backend (`../backend/`) over localhost HTTP.
The frozen simulation engine is untouched — the backend delegates career
logic to the existing `tui/helpers.py` surface and reads the real
club/player database directly.

## Requirements

- Python 3.10+ (backend; standard library only, no pip installs)
- Node.js 20+ and npm (frontend)

On Windows PowerShell, if `npm` is blocked by the script execution policy,
use `npm.cmd` instead of `npm`.

## Run (development)

Terminal 1 — backend (port 8766):

```powershell
python -m backend.server
```

Terminal 2 — frontend dev server (port 5173):

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Then open http://127.0.0.1:5173/ .

- With **no career active**, Home shows the entry screen: Continue (latest
  save), New Career wizard, Load Career list, and Database Explorer.
- After creating/loading a career, Home becomes the Manager Career
  dashboard. Use **Continue** (top bar) to advance one day and
  **Next Match** to advance to your next fixture. When a managed fixture
  is due the career stops at Match Ready (live match presentation is
  Phase 5) instead of simulating your match for you.
- **Save** (top bar) writes the active career through the original save
  system (JSON + integrity hash, `Documents/FootballGameSaves`).
- The Phase 1 database explorer remains at http://127.0.0.1:5173/database
  and does not start a career.

Production build (type-check + bundle):

```powershell
cd frontend
npm.cmd run build
```

## API (backend, port 8766)

Base URL: `http://127.0.0.1:8766` (override with `VITE_API_BASE`).

| Endpoint | Description |
|---|---|
| `GET /api/health` | `{status, api_version, service}` |
| `GET /api/leagues` | All leagues with club counts |
| `GET /api/clubs?league=...` | Clubs in a league (400 missing param, 404 unknown league) |
| `GET /api/squad?club=...&league=...` | Squad players (public fields only) |
| `GET /api/career/status` | Active career summary or `{active: false}` |
| `GET /api/career/options?country=&league=` | Wizard choices (countries/leagues, clubs with budgets) |
| `GET /api/career/saves` | Save list with club/league/timestamp (corrupt files flagged) |
| `GET /api/career/dashboard` | Full dashboard state (409 when no career active) |
| `POST /api/career/new` | `{league, club, manager_name?}` create career |
| `POST /api/career/load` | `{filename}` load career (400 corrupt, 404 missing) |
| `POST /api/career/save` | `{name?, note?}` save active career |
| `POST /api/career/advance` | `{days}` or `{to_next_match: true}`; stops at managed fixtures (409 while busy) |
| `POST /api/career/event` | `{choice_index}` resolve oldest pending career event |

Errors are JSON: `{"error": "..."}`. CORS is restricted to the Vite dev
origins (`http://127.0.0.1:5173`, `http://localhost:5173`).

## Structure

```
frontend/src/
  app/          AppShell (club + career contexts), Sidebar, TopBar, navigation
  components/   Card, PageHeader, DataTable, StatusBadge, LeagueTable,
                FixtureCard, NewsList, loading/error states
  features/
    dashboard/    entry view + career dashboard (Home route)
    database/     Phase 1 club explorer (/database)
    newcareer/    New Career wizard (/new-career)
    squad/ tactics/ transfers/ competitions/ club/ matchday/
    auction/ settings/   Phase placeholders
  services/     typed API client (api.ts, types.ts)
  styles/       design tokens (Midnight Ink + Pitch Green), globals, components
backend/
  server.py           stdlib ThreadingHTTPServer, /api/* routes
  services/data_service.py    read-only database access
  services/career_service.py  single active career, locked mutations,
                              delegates to tui/helpers.py + core functions
tests/test_backend.py, tests/test_career_service.py   backend tests (temp saves only)
```

## Tests

```powershell
python -m unittest tests.test_backend tests.test_career_service   # backend (19)
cd frontend; npm.cmd test                                          # frontend (Vitest, 4)
```

Career tests patch the save directory to a temporary folder — real user
saves are never touched by tests.

## Troubleshooting

- **Dashboard stuck on loading / "Cannot reach backend"**: start
  `python -m backend.server` first (terminal 1) and retry.
- **Port already in use**: backend `--port 8767` and set
  `VITE_API_BASE=http://127.0.0.1:8767` before `npm.cmd run dev`; or free 8766/5173.
- **npm.ps1 blocked**: use `npm.cmd` in PowerShell.
- **409 on Continue**: a managed fixture is due today (Match Ready) — the
  career intentionally will not advance past it until Phase 5.
