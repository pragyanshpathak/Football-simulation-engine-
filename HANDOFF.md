# HANDOFF — FIFA-69 (textual football manager game)

Last updated at commit `d37170c` (validation pass). Working tree clean.
Repo: https://github.com/pragyanshpathak/fifa-69

## 1. Project architecture & entry points

A manager-mode game (EA FC-like, textual) in Python + Textual. Three play
modes: **Manager Career** (season/career), **Player Career** (legacy),
**Multiplayer Auction** (local/LAN/browser). Root entry points (keep working):

```powershell
python football.py        # desktop game (career modes + auction menus, legacy console)
python tui_app.py         # Textual TUI (same modes, richer UI)
python manager_mode_career_3.py   # console Manager Career engine entry
python -m auction.web.server --port 8080   # browser auction server (localhost)
```

## 2. Important files

| File | Responsibility |
|---|---|
| `football.py` | Legacy console game, Player Career, legacy LAN (JSON-framed packets). |
| `tui_app.py`, `tui/app.py` | Textual app shell / screens registry. |
| `tui/manager_career.py` | Manager Career dashboard (squad, transfers, stadium, youth, tactics modal hooks for live matches). |
| `tui/helpers.py` | Bridge to engines: `run_detailed_match_structured(engine="classic"\|"spatial", on_snapshot, pace_fn, tactics_poll, formations)`, save/load with integrity hash, transfers, season rollovers. |
| `tui/season_sim.py` | Full-season simulation + structured summary. |
| `tui/pitch_view.py` | `FORMATIONS` (10) + `POSITIONS` coords (80×35 grid), ASCII pitch renderer. Used by engine base positions. |
| `manager_mode_career_3.py` | Career engine: seasons, fixtures, contracts, injuries, youth, saves (`~/Documents/FootballGameSaves`), console detailed matches (classic engine). |
| `match_engine.py` | **Classic** minute-based engine: team profiles, Poisson prediction, chance rolls. Used by console/tournament paths and as fallback. Returns `DetailedMatchResult`. |
| `spatial_engine.py` | **Stage-1+2 spatial engine** (see §3). Default for TUI detailed matches. |
| `tui/match_live.py` | Live match screen: streams engine events/snapshots, interpolates positions (classic fake open-play fallback + spatial snapshot mode), Tactics modal, browser mirror lifecycle. |
| `tui/live_web.py` | Localhost web server (`127.0.0.1`, ephemeral port) + self-contained HTML/JS page; polls `/state` snapshots, animates at 60fps via interpolation; POST pause/speed/skip/continue. |
| `auction/` | Auction engine (`engine.py`), finance/squads/AI, trading, tournament, authoritative TCP server (`net/server.py`), browser bridge (`web/server.py`, `web/static/index.html`). Saves in `~/Documents/FootballGameSaves/AuctionSaves`. |
| `game_data/real_squads.py` | Player database: 17,849 players, sparse fields (name/position/rating/age/potential). **Do not restructure** — saves/identities depend on it. |
| `game_data/players_fc27.csv` | Restored authentic attributes (generated, see §4). |
| `game_data/player_attrs.py` | Loader/matcher for authentic attributes. |
| `tools/build_player_attributes.py` | Regenerates `players_fc27.csv` from original `players.csv`. |
| `tools/validate_engine.py` | Validation harness: `batch [N]`, `attrs`, `tactics`, `all`. Checkpointed JSONL. |
| `tactics_presets.py` | Unlimited JSON tactical presets (save/load/delete/apply). |
| `stadium/stadiums.py` | Stadium levels/visuals/upgrades. |
| `docs/ARCHITECTURE.md`, `docs/SPATIAL_ENGINE.md`, `docs/PLAYER_DATA.md`, `docs/VALIDATION.md` | Architecture, engine design/roadmap, data restoration, validation report. |
| `tests/` | `test_match_engine`, `test_spatial_engine` (incl. Stage-2, presets, formations), `test_player_data`, `test_tui` (pilots), `test_bugfixes`, `test_smoke`, auction suites. |

## 3. Spatial engine (`spatial_engine.py`) — how it works

Tick-based (dt=0.1 match-seconds) 2D simulation on a 105×68m pitch,
renderer-independent (pure calculations; rendering consumes snapshots).

- **Agents**: 22 players with position/velocity/stamina, derived-or-authentic
  attributes (§4), a **role + duty** (assigned by slot/attributes, e.g.
  anchor, pressing_forward, ball_playing_defender, sweeper_keeper) and
  per-player **instructions** dict.
- **Movement**: formation base positions (from `pitch_view.POSITIONS`,
  mapped to metres, away mirrored) shifted by ball position (block slide),
  role/duty pushes, pressing assignments (nearest + screen-the-lane),
  CB goalside marking, zonal goalside marks, separation steering,
  arrive-style speed caps from pace/stamina. GK positioning on ball-goal line.
- **Ball states**: `owned` → carrier utility decisions (shoot/pass/dribble/
  cross/clear/GK distribution) → `pass` (lane interceptions, reception
  contests, control rolls) / `shot` (placement error, swept blocks, GK
  save roll by positioning+reflexes, posts, rebounds) / `loose` (friction,
  claims) / `restart` (kickoff, throw-in, goal kick, corner with box
  routines, free kick, penalty). Goals are recorded only when the ball
  physically crosses the line unresolved.
- **Defending**: tackle duels only by the nearest defender in range
  (rate depends on carrier moving vs shielding; anchor bonus; fouls scaled
  by authentic aggression + tackle instructions), interceptions in flight,
  reception contests, pre-shot blocks.
- **Match systems**: stamina drain (role-modified), substitution windows
  (50/60/70/80/85′, up to 5), fouls→cards→red (10 men), injuries,
  half/full-time, manager decision events (classic payload protocol),
  situational mentality nudges (capped when chasing).
- **Compatibility**: `simulate_match_spatial()` returns the classic
  `DetailedMatchResult` (`scorer_records`/`used_copies` carry `_source`
  copies; `prediction` via classic `predict_match`). Manager Career
  integration (`finish_detailed_fixture`, top scorers) works unchanged.
- **Live**: worker thread runs the match paced by the screen
  (`pace_fn` = speed/pause), streaming `("tick", snapshot)` + `MatchEvent`
  into `MatchLiveScreen` queue; screen interpolates snapshot positions and
  reveals events. Browser mirror polls `snapshot_dict()` at 120ms and
  interpolates at display rate. `tactics_poll` applies UI tactical changes
  into the running match (`SpatialMatch.apply_tactics`).

## 4. Authentic player attributes

Original source `players.csv` (EA FC-style, 19,789 rows) was located and
verified: its 17,849 men's rows match `real_squads.py` exactly by
name+club (99% identical ratings) — the conversion had dropped all
attribute columns (see `docs/PLAYER_DATA.md`). Restoration is additive:

- `game_data/players_fc27.csv` — matched men's attributes keyed by the
  canonical `real_squads` name/team/league (regenerate with
  `python tools/build_player_attributes.py [path-to-players.csv]`).
- `game_data/player_attrs.py` — accent-insensitive (name, club) matcher
  with unique-name/rating fallback. `real_squads.py` itself is untouched.
- `spatial_engine._derive_attrs(player, team)`: authentic values override
  derived ones (sprint speed→pace, finishing, short passing, ball control→
  technique, tackling blend, GK reflexes/positioning/handling, aggression,
  intercepting, penalties, long_shots, heading, stamina, playstyle bumps:
  Rapid→pace, Enforcer→aggression, Precision Header→heading…). Derived
  deterministic attributes (name-hash seeded by OVR+position group) remain
  the fallback for youth/regens with no source row.

## 5. Tactics, roles, instructions, presets

- `TacticsConfig` (in `spatial_engine.py`): mentality, tempo, directness,
  width, press, line, buildup + Stage-2 fields (counter_press, transition,
  focus_wing, cross_freq, shoot_bias, force_side, tackle_aggro,
  mark_player_idx opposition instruction). All fields affect behaviour
  (pass utility, shape pushes, press counts, duel fouls, shot gates…).
- **Roles/duties**: `_assign_role(slot, attrs)` heuristics + duty pushes in
  `_update_targets`; role effects in pressing priority, pass bonuses
  (playmakers, target forward), duel bonus (anchor), clearance skip
  (ball-playing defender), false-nine drop-deep, sweeper-keeper depth,
  box-to-box stamina. Roles assigned at match start & on substitution.
- **Instructions** (per agent dict): stay_wider, sit_narrower, roam,
  hold_position, get_further_forward, move_into_channels, more/fewer_risks,
  shoot/dribble/press more-less, mark_specific (opp XI idx), tackle_harder/
  tackle_conservative. Applied via `apply_tactics(..., instructions=...)`
  keyed by XI index or player name.
- **Presets**: `tactics_presets.py` — unlimited named presets
  (formation + tactics dict + roles + instructions) in
  `~/Documents/FootballGameSaves/TacticsPresets.json`;
  `save_preset/load_presets/get_preset/delete_preset`, `preset.apply_to(match, side)`.
- **Live UI**: ⚙ Tactics button on `MatchLiveScreen` → `TacticsModal`
  (13 selects) → pending config polled into the running match. No
  per-player role/instruction editing UI yet (engine + presets ready);
  no browser tactics panel yet.

## 6. Launch & test commands

```powershell
# Game
python football.py
python tui_app.py
python -m auction.web.server --port 8080   # then cloudflared tunnel --url http://localhost:8080 for friends

# Tests (Windows/PowerShell)
python -m unittest tests.test_spatial_engine tests.test_match_engine   # ~3 min (includes a 90-min sim)
python -m unittest tests.test_player_data tests.test_bugfixes tests.test_smoke
python -m unittest tests.test_tui.TextualPilotTests.test_detailed_match_preview_decisions_and_report
python -m unittest discover -s tests     # full suite (long; pilots are slow)

# Validation (checkpointed, resumable by reading validation/match_records.jsonl)
python tools/validate_engine.py batch 600    # ~50s/match serial, ~12s/match on 10-worker pool
python tools/validate_engine.py attrs        # boosted-attribute mirror experiments
python tools/validate_engine.py tactics      # archetype A/B mirror experiments
```

Note: `test_spatial_engine` includes a full 90-minute match test (~50s).
Run tests sequentially, not parallel with a validation pool (CPU contention
caused one flaky coverage assertion; it passes standalone).

## 7. Match engine current state (read before touching calibration)

**Why goals are still excessive.** Even teams produce ~8–15 goals/match in
batch conditions (130-match batch mean 15.5 skewed by archetype exploits;
default-tactics calibration ≈4 goals/90 for Arsenal–Chelsea). Conversion
is roughly realistic (22% of shots, 78% on-target is still too clean).
The remaining gap is **chance creation frequency**: attacks reach
close-range shots too often because (a) forward passing is structurally
favoured, (b) defensive compactness between lines is weak (zonal bases +
small ball-slide), (c) receivers often control cleanly at the edge of the
box. This is a tuning/modelling problem, **not** to be solved with score
caps (explicitly forbidden by project direction).

**Update (post-`e42122d` compactness experiment):** directness secondary
effects were compressed and presser recovery/lane behaviour fixed
(`e42122d`). Then defensive line spacing was tightened one mechanism at
a time (MID defensive push −1.0→−4.0m, DEF −2.5→−3.5m): identical-seed
25-min mirror pilots fell from 11.7 shots / 2.40 goals to 6.7 shots /
1.05 goals per match with turnovers and loose recoveries *down* and
tactical identity preserved (Directness 2.0 still clearly attacking in
the same diagnostic). Extrapolated even-mirror level ≈24 shots /
≈3.8 goals per 90 — closer, still above the 2–3 goal target. Compactness
was stopped there to avoid over-suppression; see `docs/VALIDATION.md`
"Defensive compactness experiment".

**Direct/Counter exploits (found in validation, fixed, retained):**
Direct archetype averaged 87 shots/match for, Possession 5 — the
directness multiplier `(0.35 + 0.18·directness)` in `_best_pass` dominated
all other utility terms, and the counter-transition shape push (+1.5m)
fed it. Fixes retained in `c0c43cb`: multiplier compressed to
`(0.55 + 0.12·directness)` (floor raised so possession teams still
penetrate) and counter push reduced to +0.7m. Post-fix mirror check:
Direct vs Possession shots 18–9 / 19–11 per 20 min.

**Defensive experiment reverted (do not re-apply blindly):** widening
reception contests (2.6→3.2m), interception lanes (2.2→2.8m), pre-shot
block range (to 2.8m) and defending len_factor (0.12→0.16) made things
**worse** on identical specs (24.6 vs 16.0 goals/match, n=20 each):
more contests/interceptions created loose-ball scrambles and transitions.
Reverted in `d37170c`. Next defensive lever should add compactness
*without* loose-ball creation (line distances, second-man screening,
tighter goalside distances), validated on a checkpointed sample.

**Reliability of validation results:**
- Reliable: 130-match aggregates (means ±~0.3 goals SE), per-archetype
  exploit identification (large effects), formation compatibility tests,
  attribute wiring tests, classic/spatial unit suites, live pilots.
- Limited: the n=20 post-fix A/B (high variance), tail percentiles
  (p99/max from ≤130 matches), formation×archetype cells (~15–30 each),
  and the dedicated boosted-attribute/tactical A/B experiment phases in
  the harness were **not completed** (deadline) — run
  `validate_engine.py attrs|tactics` to finish them.

## 8. Known bugs & limitations

- Scoring level still above real football (see §7); corners too rare
  (~4/match vs ~10 real — wide shots become goal kicks 70% of the time).
- No offside detection yet (through balls are judged only by lane/duel rolls).
- Set pieces are Stage-1 routines (single delivery options; no wall/short-corner variants).
- Substitutions swap roles by slot heuristics; manual sub UI is in the
  career squad screen, not live in-match.
- Legacy LAN is unauthenticated (trusted network only). Online auction
  rooms live in server memory (autosaves persist locally).
- `MatchLiveScreen` classic-mode open-play is animated (fallback only);
  spatial mode uses real simulation positions.
- Browser live-match view is localhost-only by design (ephemeral port
  shown in the TUI legend during detailed matches).

## 9. Git history (checkpoints)

- `79874ac` — Stage 1: tick-based spatial engine.
- `56f2178` — Preliminary data restoration (authentic attributes) + Stage 2 tactics/roles/presets.
- `c0c43cb` — Validation pass: 130-match batch, directness/counter exploit fixes.
- `d37170c` — Validation addendum: defensive-tweak A/B (reverted), small-sample record.
- `d39d43a` — Handoff document.
- `a21136d` — Validation continuation: attribute/tactical/directness diagnostics.
- `e42122d` — Directness secondary-effect fix + presser recovery/lane behaviour.
- `58b6c9a` — Defensive compactness (MID/DEF line spacing, A/B-verified).
- `a21136d` — Validation continuation: attribute/tactical/directness diagnostics.
- `61f4cdf` — Rejected-experiment record: pre-positioned screen reverted, through-ball counters retained.
E-SOURCE shot-telemetry instrumentation committed separately (behaviour-neutral; see `docs/VALIDATION.md` "E-SOURCE").

## 10. Prioritised roadmap

1. **Defensive realism & chance creation** — compactness between lines
   (first step done: MID/DEF defensive pushes tightened, see §7 update;
   both reactive *and* pre-positioned through-ball lane screening were
   then tried and reverted as neutral on paired n=100 runs —
   through balls are only ~1.1 attempts/match, so lane screening cannot
   move aggregates; see `docs/VALIDATION.md`), line behaviour vs
   through balls; validate with checkpointed ≥300-match runs
   (target ≈26 shots, ≈35% on target, ≈2–3 goals per even match)
   *without* caps. Then re-run `validate_engine.py all 600` +
   attrs/tactics phases. E-FORM1 (widened back-3/5 CBs to ~39m) was
   then paired-tested and **rejected**: shots-against collapsed
   (35.7→1.1/match for 3-5-2) but own shots-for fell 57% and matches
   sterilised (one 0-shot opponent in 96 minutes) — wide CBs
   goalside-mark wingers out of the game entirely. Also quantify formation-level creation
   variance (one 4-2-3-1 seed produced zero shots in 25 min —
   uninvestigated). E-SOURCE telemetry
   (instrumentation only, behaviour-neutral, 20/20 identical outcomes)
   found rebounds/loose recoveries are 35% of shots and 48% of goals,
   ground passes 41%, through balls 0.1% — next investigation target
   is the rebound/second-ball pathway (see `docs/VALIDATION.md`
   "E-SOURCE"). E2 placement scaling (distance/pressure-scaled error)
   was approved, retained and committed (`0264d16`): paired n=20
   on-target 71%→50%, goals −23%, shots preserved, corners doubled.
   E-XG1 instrumentation (uncommitted): analytic `xg_post` recorded
   per shot; Σxg_post 114.3 vs 114 goals on identical specs
   (20/20 outcomes unchanged) — recorded xG was pre-placement chance
   quality consumed as post-placement probability. Blocked-shot split (instrumentation, identical
   outcomes) then showed all blocked-origin rebound shots come from
   *feet*-blocks (165 shots/36 goals), while in-flight blocks yield
   zero attacker recoveries; A1 tested in-flight deflection velocity
   0.20→0.08 on identical seeds and was rejected (goals 149→158,
   shots 969→1,017) and reverted. Feet-block deflection speed
   4.5→9.0 m/s was then paired-tested (n=20): feet rebound shots
   165→71, attacker recovery share 74.7%→42.1%, non-feet shots
   −2.2% — retain-worthy but **uncommitted pending review** (engine
   currently at control 4.5 m/s; candidate records in
   `validation/feet9_run_20.jsonl`). Re-tested on the E2+E-XG1 baseline
   (paired n=20): feet rebound shots 132→69, attacker share
   69.4%→44.5%, non-feet shots −2% — again retain-worthy and now
   **retained** (9.0 m/s committed locally; records in
   `validation/feet9_e2_run_20.jsonl`). E-GROUND2 reception telemetry
   (instrumentation only, uncommitted): 1,734 ground receptions/match,
   52% at progress 70–85m with 71% uncontested at first touch —
   final-third receivers are routinely free; see `docs/VALIDATION.md`.
   E-MARK3 shared marking tracker (priority→CB→zonal single assignment
   set) was paired-tested (n=20): coverage broadened but goals rose
   4.75→6.80/match and shots 43.7→53.2 — **rejected and reverted**;
   duplicate marking is apparently load-bearing against elite
   strikers here. The narrower CB-only variant (E-MARK3B) was then
   tried: CB+CB duplicates collapsed but final-third receptions got
   freer (uncontested 71%→83%), creation shifted wide (cross share
   +13pp) and goals fell only via volume — **also rejected and
   reverted**. Marking-assignment changes in any form tested so far
   redistribute rather than reduce creation. E-MARK2 then tried a fixed 1.5m goalside offset for all marks:
   reception pressure improved (uncontested 71%→18% in the final
   third) but creation redistributed (carries/rebounds up, crosses
   and HighPress volume collapsed, goals unchanged) — **rejected
   and reverted**; narrower candidate remains CB-only fixed offset
   or the duplicate-marking fix (42% double-marked).
   E-REBOUND pilot (instrumentation only, uncommitted):
   blocked-shot loose balls are the largest rebound source (165 shots,
   36 goals in 20 matches); GK parries produce zero rebound shots;
   most loose episodes are 0.1s micro-contests. Next candidate lever
   is blocked-shot deflection behaviour, to be A/B-tested in isolation.
2. **Complete tactical editing UI** — per-player role/duty/instruction
   editors and preset picker in the TUI (engine, presets storage and
   live-apply already exist); formation selection already includes
   3-4-3 / 4-1-4-1 / 5-3-2.
3. **Browser tactics integration** — tactics panel + live apply in the
   browser match view (server endpoints exist for pause/speed/skip/continue).
4. **Advanced set pieces & offside detection** — corner routines
   (near/far/short), free-kick walls, second-ball structures; offside
   checks on through balls against the defensive line.
5. **Extended statistical validation** — complete the 600-match batch,
   boosted-attribute experiments, archetype A/B mirrors; track
   per-player stat distributions and playstyle effects.

Development rules: preserve commits/history (no rewrites), test each stage
(unit + pilot + calibration sample), keep classic engine & Manager Career
compatibility, commit/push per stage, distinguish implemented vs pending
in docs. See `docs/SPATIAL_ENGINE.md` §Roadmap and `docs/VALIDATION.md` §Next.
