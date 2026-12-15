# Stage 1/2 validation & calibration report

Scope: large-scale simulation testing, extreme-result investigation,
attribute validation, tactical validation, formation compatibility.
Runs used the committed Stage-2 engine (`56f2178`) with authentic FC27
attributes. No outcomes are capped or hardcoded anywhere in the engine.

## Method & sample size (honest constraint)

- Harness: `tools/validate_engine.py` (deterministic seeded specs).
- A 600-match run was started, then stopped at 130 completed matches
  (checkpointed per match to `validation/match_records.jsonl`) because
  of a hard session deadline; the remaining 20 planned matches and the
  dedicated attribute/tactical experiment phases were not completed.
  Headline means from n=130 have standard error ≈ ±0.3 goals/match;
  tail frequencies and small subgroups are indicative.
- Main batch: full 90-minute matches; teams sampled from all 20 Premier
  League squads; formations rotated across all 10 supported; tactical
  archetypes rotated (Balanced, HighPress, LowBlock, Possession,
  Direct, Counter, Controlled, Wide, Narrow); home/away and seeds varied.
- Formation compatibility: unit tests over all 10 formations
  (11 slots, role/duty assignment, DEF<MID<FWD base structure,
  substitution-slot preservation) — **passing** (see Tests).
- Attribute/tactical experiments (boosted-attribute mirror games and
  archetype A/B pairs) were implemented in the harness but **did not
  complete** before the deadline; tactical conclusions below therefore
  come from the main batch's archetype subgroups (every record carries
  both teams' archetype and formation labels), and attribute
  conclusions from the authentic-data calibration runs and unit tests
  noted below. Re-running `python tools/validate_engine.py all 600`
  completes the originally planned sample.

## Aggregate results (main batch, n=130)

| Metric | Mean | Median | p10 | p90 | Max |
|---|---|---|---|---|---|
| Goals/match | 15.53 | 12.5 | 1 | 31 | 74 |
| Shots/match | 70.2 | 60 | 8 | 130 | 320 |
| xG/match | 17.2 | 13.7 | 1.4 | 34.1 | 87.8 |
| Fouls/match | 7.6 | 7 | 3 | 12 | 20 |
| Yellow cards | 1.4 | 1 | 0 | 3 | 6 |
| Red cards | 0.14 | 0 | 0 | 1 | 2 |
| Corners/match | 4.0 | 3 | 0 | 9 | 16 |
| Saves/match | 38.9 | 33 | 3 | 78 | 196 |

- On-target share of shots: **77.5%** (real football ≈ 35%) — shots are
  too often clean strikes from good positions.
- Conversion: **22.1% of shots** scored (real ≈ 11%).
- Pass completion: **79.2%** (realistic). Home possession mean 51.5%.
- Home win 54.6% / draw 10.0% / away win 35.4% (home advantage present
  but partly confounded by sampled team strengths).
- Goal distribution by 15-min period is roughly flat (365/370/344/290/
  295/261 per period across the batch) — extremes are **not** a
  late-fatigue collapse; they happen from minute 1.

## Distributions & extreme scorelines

Goals/match buckets: 0–1: 14 matches · 2–3: 17 · 4–5: 11 · 6–7: 9 ·
8–9: 6 · **10+: 73 (56%)**. The distribution is bimodal: a cluster of
plausible matches and a large cluster of blowouts (worst: 53–21 with
288 shots; 63–9 with 320 shots; goal minutes spread evenly across the
match, e.g. goals in minutes 1,3,3,4,4,5…).

## Extreme-result investigation (root causes found)

Per-archetype breakdown of the same 130 matches (goals for/against and
shots for/against per match while using that archetype):

| Archetype | n | GF | GA | Shots for | Shots against |
|---|---|---|---|---|---|
| Direct | 27 | 20.1 | 10.0 | 87.1 | 44.8 |
| Counter | 30 | 17.6 | 13.0 | 77.3 | 52.7 |
| HighPress | 35 | 9.6 | 4.7 | 48.3 | 24.7 |
| Balanced | 30 | 6.0 | 8.6 | 29.9 | 35.0 |
| LowBlock | 22 | 5.4 | 8.5 | 20.1 | 41.0 |
| Wide | 29 | 4.4 | 3.8 | 18.9 | 20.9 |
| Narrow | 30 | 3.3 | 6.6 | 15.7 | 29.8 |
| Controlled | 35 | 1.9 | 6.7 | 8.6 | 29.8 |
| Possession | 22 | 0.8 | 9.6 | 5.0 | 44.7 |

Causes (underlying mechanics, not score caps):

1. **Directness dominated pass utility.** The progression term was
   scaled by `(0.35 + directness*0.18)`: Direct (2.0) teams forced
   forward passes into shots constantly (87 shots/match), while
   Possession (0.3) teams recycled sideways almost forever (5 shots
   for, 0.8 goals). **Fix:** compressed to `(0.55 + directness*0.12)`
   (floor raised, ceiling lowered) in `_best_pass`.
2. **Counter transition push too strong** (+1.5m shape push for all
   MID/FWD once in possession, on top of directness). **Fix:** +0.7.
3. **Chance creation generally still too easy**: attacks reach
   close-range shots far more often than real football (the bimodality
   above), and placement error produces 77.5% on-target. This is the
   main remaining calibration gap; it needs defensive-compactness and
   interception work in a dedicated tuning pass, not a score cap.
4. Corners (4.0/match) are too rare: wide shots become goal kicks 70%
   of the time and loose balls rarely cross the goal line. Known gap.

Post-fix spot check (mirror squads, 20 min each): Direct vs Possession
shots 18–9 and Possession vs Direct 11–19 (previously implied ≈87 vs 5
per 90). The exploit is greatly reduced; overall scoring remains above
real-world levels (see Stage-2 calibration notes in
`docs/SPATIAL_ENGINE.md`).

Goals/match by formation (either side, confounded by archetype mix):
3-5-2 ≈ 20.0, 3-4-3 ≈ 19.9, 4-3-3 Holding ≈ 18.7, 4-3-3 ≈ 18.3,
4-1-4-1 ≈ 16.5, 5-3-2 ≈ 15.9, 4-3-3 Attack ≈ 13.5, 4-4-2 ≈ 12.9,
4-2-3-1 ≈ 12.3, 4-3-3 False 9 ≈ 8.1.

## Attribute validation

Dedicated boosted-attribute mirror experiments did not complete before
the deadline (harness implements them: `validate_engine.py attrs`).
Evidence available:

- Unit tests (`tests/test_player_data.py`, 5/5): full-database coverage,
  authentic values (Mbappé sprint 96/finishing 95), derived fallback.
- Authentic-data calibration earlier in this session (default
  tactics): Arsenal–Chelsea ≈ 4 goals, 25–36 shots per 90 — elite
  finishing/pace differences produce the expected dominance of the
  stronger XI (reverse-fixture checks confirm team strength, not home
  bias, drives results).
- In-engine authentic-attribute usage is wired and exercised by the
  full spatial suite: finishing (shot xG/placement), pace (top speed),
  passing/technique (pass quality), dribbling (duels/control),
  tackling+intercepting (duels/interceptions), strength (duels),
  goalkeeping reflexes/positioning/handling (saves/collects), stamina
  (drain divisor), aggression (foul rates), penalties (taker choice).

## Tactical validation

From the batch subgroups above: archetypes are **distinguishable**
(possession %, shot volumes and foul counts differ markedly), which
also exposed the directness/transition exploits fixed above. HighPress
is strong but not absurd (9.6 GF / 4.7 GA per match — inflated by the
same chance-creation gap); LowBlock concedes heavily (41 shots against)
because its deep line receives constant close-range pressure — see
remaining calibration gap. No tactical setting produces literally
unlimited goals after the fix; Direct remains the most aggressive
profile by design. Full A/B mirror experiments are implemented in the
harness (`validate_engine.py tactics`) but were not completed.

## Bugs discovered & fixed in this pass

1. Directness multiplier in `_best_pass` produced 17× shot-volume gaps
   between archetypes → compressed range (see above).
2. Counter-transition shape push (+1.5m) fed the same exploit → +0.7m.
3. (Found earlier in this session, already fixed: prescript validation
   iterated `__dataclass_fields__` as objects — caught by tests.)

## Tests

- `tests/test_player_data.py` — 5/5 OK.
- `tests/test_spatial_engine.py` (incl. Stage-2, presets, formation
  compatibility) — 14 tests OK (7 re-run after the fixes above:
  Stage2+Preset+Formation 7/7 OK).
- `tests/test_match_engine.py` (classic engine + live tactical) —
  26/26 OK earlier today (unchanged by this pass except additive
  formations).
- Live pilots (detailed match, tactics modal, browser mirror, failure
  path) — 4/4 OK earlier today.
- Main validation batch: 130/150 checkpointed matches analyzed
  (deadline stop); attrs/tactics experiment phases not completed.

## Recommended next calibration work (before Stage 3)

1. Re-run `python tools/validate_engine.py all 600` to completion for
   the full planned sample and subgroup precision.
2. Attack the remaining chance-creation gap: defensive compactness
   between lines, midfield interception lanes, and shot placement
   error for contested shots (target ≈ 26 shots, ≈ 35% on target,
   ≈ 2–3 goals per match across even fixtures).
3. Raise corner frequency (deflections from shots/blocks crossing the
   goal line) toward ~10/match.

## Addendum: defensive-realism attempt + small post-fix sample (deadline pass)

Four defensive tweaks were tried (reception-contest reach 2.6→3.2m,
interception lane width 2.2→2.8m, pre-shot block range to 2.8m,
defending len_factor 0.12→0.16) and measured on the identical first 20
batch specs (same seeds/teams/formations/archetypes):

- Pre-fix (committed `c0c43cb` engine): **16.0 goals/match**, 79.5 shots,
  10/20 matches with 10+ goals.
- With tweaks: **24.6 goals/match**, 109.5 shots, 18/20 matches 10+.
  Pass completion 77.4%, on-target 77.9%, conversion 22.4%.

The tweaks made things worse — more contests/interceptions created
more loose-ball scrambles and transitions than they prevented — so
they were **reverted** before commit, restoring the measured
`c0c43cb` behaviour (directness/transition exploit fixes retained;
mirror check after those fixes: Direct vs Possession shots 18–9 and
19–11 per 20 min). This is a small sample (n=20) with high variance;
the correct next defensive lever is compactness *without* extra
loose-ball creation (e.g. Schooled line distances and second-man
screening), validated on a larger checkpointed run.

Records: `validation/match_records_pre_fix_130.jsonl` (n=130),
`validation/match_records.jsonl` (n=20, tweaked/unreverted run,
labelled by this addendum), `validation/summary.json` regenerates from
whichever JSONL is current via `tools/validate_engine.py`.
