# Spatial Match Engine — architecture and roadmap

## Existing system (before this work)

- `match_engine.py`: minute-by-minute probabilistic engine. Team profiles
  (attack/midfield/defence/GK) from effective ratings; possession duels and
  chance creation are rolled per minute; shots are resolved from chance-type
  xG tables. No spatial state exists — there is no ball position, no player
  coordinates, and no pass/attack sequences.
- Player data in `game_data/real_squads.py` is sparse: `name`, `position`,
  `rating` (OVR), `age`, `potential`. Runtime copies gain `morale`,
  contract/injury fields. There are no per-attribute values (pace, passing,
  finishing…), so sub-attributes in the new engine are **derived
  deterministically** from name hash + position group + OVR.
- Integrations that must keep working: `DetailedMatchResult`
  (`home_goals`, `away_goals`, `events`, `stats`, `prediction`,
  `scorer_records`, `used_copies` with `_source` copies), the decision
  payload protocol (`MATCH_EVENT_CHOICES` templates), and
  `tui/helpers.finish_detailed_fixture`.

## New engine (`spatial_engine.py`, Stage 1 — this change)

Tick-based (dt = 0.25 match-seconds), fully spatial, renderer-independent:

- 105×68m pitch; every agent has continuous position/velocity, stamina,
  derived attributes (pace, passing, vision, dribbling, finishing,
  tackling, positioning, reactions, strength, composure).
- Movement: formation base positions (from `tui/pitch_view.POSITIONS`)
  shifted by ball position, team shape, role duties (full-back overlaps,
  CDM protection, striker runs, pressing assignments, CB goalside
  marking), separation steering, arrive-style speed caps from pace/stamina.
- Ball: owned / pass (with lane-interception checks per opponent) / shot
  (placement error, blocks, GK positioning + reaction saves, posts) /
  loose (friction, claims) physics. xG is computed from shot geometry at
  the moment of the shot; goals are recorded from the ball crossing the
  line, never rolled independently.
- Carrier decisions by utility scoring every ~0.5–1.5s: shoot / pass
  (progress, receiver space, lane openness, through-ball bonus) / dribble
  (space-sampled direction, duel vs tackler) / cross / clearance / GK
  distribution. Tackles are duels between the tackler's
  tackling+positioning and the carrier's dribbling+composure, scaled by
  stamina and pressing intensity.
- Restarts (basic Stage-1 routines): kick-offs, throw-ins (nearest player
  of the non-touching team), goal kicks, corners (attackers to box zones,
  defenders goalside, delivery + header/clearance), penalties from box
  fouls, free kicks from fouls. Fouls produce yellows/reds; fatigue
  substitutions at windows; situational mentality nudges late in matches.
- Statistics are accumulated from actual actions (passes attempted/
  completed, key passes, shots/on-target/xG, tackles, interceptions,
  saves, distance covered, per-player lines), and emitted in the result.
- Live integration: the simulation emits per-tick snapshots
  (ball + all agent positions in metres). `MatchLiveScreen` interpolates
  real snapshot positions when present (falling back to the previous
  open-play model for the classic engine), and the browser mirror renders
  the same snapshots at display rate. Manager Career detailed matches run
  the spatial engine paced to the screen's speed/pause state; console and
  tournament detailed matches keep the classic engine.

## Roadmap (later stages, deliberately staged)

- **Stage 2 — interactive tactics**: in-match TUI/browser tactical panel
  (mentality, tempo, pressing, defensive line, width, focus wings,
  per-player instructions) wired into `TacticsConfig`, plus role/duty
  system (AP, BWM, BBM, IF, WB, BPD, pressing forward…) modifying
  utility weights and shape targets.
- **Stage 3 — set-piece routines**: corner delivery variants (near/far/
  short), free-kick walls and routines, throw-in routines, second-ball
  structures; offside detection on through balls.
- **Stage 4 — presentation depth**: player labels on the browser pitch,
  momentum/xG-from-simulation graphs, tactical-cam zoom, substitution
  and tactic-change commentary.

Calibration (headless batches, current constants): top-vs-mid Premier
League fixtures average ≈ 9 goals and ≈ 35 shots per 90 minutes with
~82% pass completion — a high-scoring, FM-arcade level rather than a
real-world 2.7 goals/match. The stronger XI (by OVR profile) wins
clearly more often; reverse fixtures confirm this is team strength in
the data, not home bias. Early iterations produced 40+ goals/match
(pinball turnovers, free dribbles, no tackle range); the constants were
tuned down over ~15 measured rounds (tackle commitment rates, pass
utility shape, reception contests, shot gating, stamina drain).
Bringing the level to ~3 goals/match is Stage-2 work, alongside live
tactical controls. Stats are internally consistent by construction
(goals are recorded when the ball crosses the line after the save
roll; passes/shots/tackles accumulate at the moment of the action).
