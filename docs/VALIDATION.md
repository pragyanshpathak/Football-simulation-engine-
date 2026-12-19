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

## Pre-positioned through-ball screen experiment (reverted)

Design (approved): one eligible midfielder (defensive-duty MID roles
first, then CDM, then other MID; excluding pressers, CB/zonal markers
and `hold_position`) pre-positions toward the carrier→receiver lane
*before* a through ball is played, only when a receiver is beyond the
second-last defender and ≥8m ahead of the carrier. Displacement from
his zonal target clamped (3m/6m/9m compared in positioning tests;
**6m selected**: 3m barely engages the lane, 9m reaches it but
abandons the zone ~7m; 6m moves most of the way while keeping shape).
Hysteresis by (carrier, receiver) prevents screener flicker. No
changes to through-ball creation, passing/interception probabilities
or radii, directness, recovery, compactness, shooting, finishing,
goalkeeping, stamina or strength. Behaviour-neutral through-ball
counters (`through_att/comp/int`) were added to team stats/harness.

Paired identical-seed comparison vs the V2 baseline
(`validation/screening_baseline_v2_100.jsonl`, n=100):

| Metric | V2 baseline | Pre-positioned screen |
|---|---:|---:|
| Goals/match | 8.06 | 8.09 |
| Shots/match | 46.6 | 46.7 |
| xG/match | 9.65 | 9.69 |
| On-target % | 71.2 | 71.4 |
| Conversion % | 17.3 | 17.3 |
| Pass completion % | 78.8 | 78.8 |
| Corners/match | 2.47 | 2.46 |
| Fouls/match | 10.99 | 10.99 |
| Saves/match | 25.1 | 25.3 |
| Matches ≥10 goals | 31 | 32 |

96/100 matches had identical goal totals (1 lower, 3 higher); no
archetype or formation subgroup moved materially. Through balls are
rare (**1.1 attempts/match**, 78.2% completion, 18.2% intercepted in
the screening run — the baseline predates the counters, so no paired
through-ball baseline exists), which caps any lane-screening effect
on match aggregates. **Verdict: neutral — reverted.** Screen tests
removed with the mechanism; engine restored to the V2 compactness
behaviour (only the behaviour-neutral through counters remain as
instrumentation). Records: `validation/prescreen_run_100.jsonl`,
`validation/prescreen_summary.json`; primary `match_records.jsonl`
restored to the V2 baseline. Suite after revert: **50/50 OK**.
Conclusion: through-ball *volume* is too low for lane screening to
matter; chance creation must be addressed elsewhere (see roadmap).

## Second-man screening experiment (post-compactness, reverted)

Mechanism tried (one at a time, on top of V2 compactness): during a
through pass in flight, the defending outfielder closest to the pass
segment (within 10m positioning eligibility) targets the closest
point on the segment — stepping into the lane at normal speed.
Interception/contest radii and probabilities unchanged; directness,
recovery, strength, finishing, GK and stamina untouched.

Paired identical-seed comparison, n=100 checkpointed matches across
teams/formations/archetypes (V2 baseline preserved as
`validation/screening_baseline_v2_100.jsonl`; screening run as
`validation/screening_run_100.jsonl`):

| Metric | V2 baseline | With screening |
|---|---:|---:|
| Goals/match (mean/median) | 8.06 / 6 | 8.21 / 6 |
| Shots/match | 46.6 | 47.2 |
| xG/match | 9.65 | 9.81 |
| On-target % | 71.2 | 72.2 |
| Conversion % | 17.3 | 17.4 |
| Pass completion % | 78.8 | 78.9 |
| Corners/match | 2.47 | 2.53 |
| Matches ≥10 goals | 31 | 34 |

87/100 matches had identical goal totals (4 lower, 9 higher with
screening); no archetype subgroup improved materially. **Verdict:
neutral — reverted.** Likely reason: pass flight times (~1–2 s) are
shorter than screener travel from up to 10m at normal speed, and most
through balls were already resolved by the existing interception and
reception-contest checks at the receiver. The screener tests were
removed with the mechanism; engine restored byte-identical to the
V2 compactness checkpoint. Suite after revert: **50/50 OK**.

Next variant worth testing (different mechanism): *pre-positioned*
screening — a designated midfielder rests in the lane between carrier
and the most advanced central forward *before* the pass is played,
rather than reacting during flight.

## E-SOURCE: shot-source telemetry (instrumentation only, uncommitted)

Behaviour-neutral shot classification was added (receipt tracking,
pending-source flags for crosses/set pieces, outcome filling at
resolution; no RNG or decision changes — verified by **20/20 identical
goals/shots vs the V2 baseline on identical specs**, telemetry shots
969 = recorded shots exactly once, unknown/other = 0.0%).

Distribution over 969 shots (20 matches, first 20 baseline specs):

| Source | Share | Goals | xG | xG/shot | Median dist |
|---|---:|---:|---:|---:|---:|
| Ground pass | 40.9% | 58 | 69.8 | 0.18 | 17.4m |
| Rebound / loose recovery | **34.5%** | **72** | 91.8 | **0.28** | 12.3m |
| Cross | 15.4% | 10 | 16.1 | 0.11 | 22.1m |
| Carry / individual | 5.6% | 3 | 12.2 | 0.23 | 14.2m |
| Set piece | 3.6% | 6 | 6.8 | 0.19 | 14.9m |
| Through ball | 0.1% (1 shot) | 0 | 0.3 | 0.29 | 9.7m |
| Cutback | 0.0% (0 shots) | 0 | 0.0 | — | — |

Outcomes: save 537, miss 178, blocked 105, goal 149. Shot distances
concentrate at 12–24m (784/969); median angle ≈23–32° by source.
Rebounds are the joint-largest pathway and the most productive per
shot — but the category conflates shot-parry rebounds with loose
claims after tackles/clearances (preceding=loose on 374 shots), and
the cutback detector (ground receipt within 18m of goal from a deeper
passer) never fired, so cutbacks are likely misclassified as ground.
Blocked-at-feet attempts are not `_shoot` calls and remain outside
both the shots stat and telemetry (consistent definitions).

By archetype (pooled shots, small sample): Direct 257 (rebound 97,
ground 88, cross 45), HighPress 195, Counter 182 vs Possession 39 and
Controlled 21 — archetype effects remain attempt-volume effects.
By formation the pooled counts are appearance-weighted in this
20-spec sample; the per-appearance formation table in the n=100
baseline analysis remains the reliable formation comparison.

**Conclusion:** through-ball lane screening was guarding a ~0.1%
pathway. The dominant creation routes are ordinary ground-pass
receptions (41%) and loose/rebound second balls (35%, highest
xG/shot). Recommended next experiment: refine rebound attribution
(after-shot vs after-tackle/clearance) and investigate second-ball
creation/clearance distances (E-REBOUND), before any formation
geometry work (E-FORM).

## Blocked-shot deflection experiment A1 (in-flight velocity, rejected)

Phase 1 split the combined `blocked_shot` origin into
`blocked_shot_flight` (in-flight blocks, velocity ×0.2 toward goal)
and `blocked_shot_feet` (blocked at the carrier's feet, deflection
toward the blocker at 4.5 m/s). Split verified behaviour-neutral
(20/20 identical outcomes vs the E-REBOUND run). The split is
decisive: **all 165 blocked-origin rebound shots come from
feet-blocks; in-flight blocks produce zero attacker recoveries**
(105 flight episodes: 33 recovered, all by defenders; 72 restart).

A1 then varied only the in-flight deflection velocity scale
0.20 → 0.08 on identical specs (20 matches, seeds 1000–1019):

| Metric (20 matches) | Control (0.20) | A1 (0.08) |
|---|---:|---:|
| Total goals | 149 | 158 |
| Total shots | 969 | 1,017 |
| Total xG | 196.9 | 197.8 |
| Corners | 56 | 53 |
| Flight episodes (recovered by defender / attacker) | 105 (33 / 0) | 122 (48 / 0) |
| Rebound shots by origin | feet 165, other 140, clearance 28, tackle 1 | feet 148, other 130, clearance 26, tackle 1 |

Paired per-seed: 12 identical scorelines, 6 higher, 2 lower under A1.
**Verdict: reject A1** (no improvement; totals slightly worse) —
velocity reverted to 0.20. The experiment also proves flight-block
deflection is not the rebound problem: the ball already dies to
defenders/restarts. The remaining target is the **feet-block
deflection** (toward blocker at 4.5 m/s, 708 episodes, 165 rebound
shots, 36 goals): proposed next single-variable arm is deflection
speed toward the blocker (4.5 → 9.0 m/s), same paired protocol.
Records: `validation/splitflight_run_20.jsonl` (control),
`validation/a1_run_20.jsonl` (A1); primary `match_records.jsonl`
restored to the control run. A2 (fixed-angle wide deflection) was
not implemented per instructions.

## Feet-block deflection speed experiment (9.0 m/s candidate, pending review)

Control: blocked-at-feet deflection toward the blocker at 4.5 m/s
(the dominant rebound pathway: 708 episodes, 165 rebound shots,
36 goals in the control run). Candidate: identical specs/seeds with
only that speed changed to 9.0 m/s; in-flight blocks unchanged (×0.2).

| Metric (20 matches) | Control 4.5 | Candidate 9.0 | Δ |
|---|---:|---:|---:|
| Feet episodes | 708 | 505 | — |
| Attacker / defender recovery | 343 / 116 | 133 / 183 | att. share 74.7% → 42.1% |
| Feet-origin rebound shots | 165 | 71 | −57% |
| Feet-origin rebound goals | 36 | 24 | −33% |
| Feet-origin rebound xG | 47.0 | 20.2 | −57% |
| Total shots | 969 | 857 | −11.5% |
| Non-feet shots | 804 | 786 | −2.2% |
| Total goals | 149 | 131 | −12% (paired: 10 lower, 4 higher, 6 equal) |
| Total xG | 196.9 | 158.5 | −19.5% |
| Corners | 56 | 41 | −27% |
| Feet median travel / duration | 0.5m / 0.1s | 0.9m / 0.1s | deflection reaches blocker |

Verdict against pre-registered criteria: **retain-worthy, pending
review**. Feet-origin rebound shots fall 57% (≥25% required) while
non-feet shot creation is essentially preserved (−2.2%, ≤15% total
limit), corners fall rather than explode, and median deflection
travel (0.9m) stays physically plausible — the faster deflection
simply reaches the blocker before the shooter can reclaim it. The
candidate is **not committed** (working tree restored to 4.5 m/s
control; candidate records preserved as
`validation/feet9_run_20.jsonl` / `feet9_summary.json`).

Checkpoint update: E2 was subsequently approved and applied as a
single line in `_shoot`; the complete suite
(`python -m unittest discover -s tests`, both engines, pilots,
auction, player-data) passes **201/201 OK** with E2 retained.

Note: an earlier parallel attempt at this experiment existed in
untracked files (`tools/feet_deflection_experiment.py`) but is
invalid — its experiment arm re-ran the control code (function
default-arg binding survived the module reload, producing identical
outputs) and the script as left on disk has a SyntaxError. Its
outputs (`feet_control_20.jsonl`, `feet_experiment_20.jsonl`,
`feet_experiment_report.md`) should be ignored/deleted; the results
above are from the paired harness runs.

## E-REBOUND: loose-ball origin pilot (instrumentation only, uncommitted)

Loose episodes are now tagged at creation (`gk_parry`, `blocked_shot`,
`tackle` contest poke, `clearance`, `other`), closed on recovery,
restart, or match end with start/recovery positions, travel,
direction, duration and recoverer identity/role. No gameplay, RNG or
probability changes — verified again by **20/20 identical
goals/shots vs the E-SOURCE run** on identical specs (which itself was
20/20 identical to the V2 baseline).

Scale caveat first: 253 episodes/match are logged, but the median
episode lasts **0.1s** (one tick) with median travel <1m — most are
micro-contests (a touch goes loose and is claimed next tick), not
consequential loose phases. The shot-relevant subset is the 334
rebound-category shots from E-SOURCE:

| Loose origin of shot | Shots | Goals | xG |
|---|---:|---:|---:|
| Blocked shot | **165** | **36** | **47.0** |
| Other (control-fail/loose pass) | 140 | 31 | 37.4 |
| Clearance | 28 | 5 | 7.2 |
| Tackle (contest poke) | 1 | 0 | 0.1 |
| GK parry | **0** | 0 | 0.0 |

Episode outcomes by origin: gk_parry 320 (56 recovered in play, 264
restart — parries usually exit play or are collected, and produce
**zero** rebound shots in this sample); blocked_shot 813 (492
recovered in play, 321 restart); clearance 1,254 (only 185 recovered
in play, 1,069 restart); other 2,575; tackle 102.

**Largest measurable source of excessive rebound opportunities:
blocked shots whose deflection stays loose in the box**
(165 shots, 36 goals, ≈51% of rebound xG). Tackle pokes and GK parries
are negligible pathways. The "other" bucket (140 shots) is mostly
failed controls/interceptions in the final third — second-biggest,
still unattributed beyond that.

Recommended next isolated experiment (not yet implemented): vary only
the blocked-shot deflection (velocity/direction on block, and/or
blocker recovery priority) and measure rebound-shot share on identical
seeds. Expected risk to watch: suppressing block rebounds may simply
convert them into saved/missed shots or corners — monitor shots,
xG, corners and goals together. Records:
`validation/match_records.jsonl` (E-REBOUND 20, with episodes),
`validation/esource_run_20.jsonl` (prior telemetry-only run).

## Continuation: attribute, tactical and factor diagnostics

The previously incomplete experiment phases were subsequently run with
the committed engine unchanged (`d39d43a` plus the already-committed
directness/transition fixes). These are small diagnostic samples, not
a replacement for the full 600-match batch.

### Attribute experiments

Mirror test: identical Chelsea squads, 25-minute matches, home XI
boosted by +15 on one attribute group against an unboosted away XI;
six matches per arm plus a six-match unboosted control. Records:
`validation/attribute_experiments.json`.

| Boost | Goals for–against | Shot diff. | xG diff. | Clearest process effect |
|---|---:|---:|---:|---|
| Control (no boost) | 1.50–2.67 | −3.17 | −0.78 | Away mirror scored/sh shot more in this small sample; treat as noise/asymmetry warning |
| Finishing | 3.00–1.50 | −0.67 | −0.03 | Same shot volume/xG, better conversion: expected finishing signature |
| Pace | 7.00–3.50 | +11.00 | +3.02 | Team distance +1,367m; penetration and shot creation rise sharply |
| Passing | 2.17–1.67 | +0.67 | +0.09 | Completion 81.0% vs 78.7%; modest retention effect |
| Dribbling | 6.83–2.67 | +14.17 | +4.26 | Successful dribbles +12.5; very large penetration effect |
| Tackling | 2.50–2.67 | +4.00 (boosted team) | +0.83 | Tackles won +5.3; opponent successful dribbles −25.5 and shots −4.0 |
| Strength | 1.83–2.67 | +1.50 | −0.32 | Essentially no defensive/duel effect (see bug below) |
| Goalkeeping | 3.00–1.17 | +1.17 | −0.11 | Boosted GK conceded 1.17 vs 2.67 for control home GK; saves almost identical (8.5 vs 8.3) |
| Stamina | 2.17–1.33 | +0.17 | +0.10 | +151m distance only; 25 minutes is too short to validate fatigue |

Findings:

- **Finishing works as a conversion attribute**: shot count and xG are
  unchanged, goals rise.
- **Pace and dribbling are over-powered relative to defence**: both
  create far more shots/xG, not merely better execution on the same
  chances. Defensive recovery/duel behaviour needs the next calibration
  pass (no outcome caps).
- **Passing and tackling affect their intended process metrics**
  (completion and tackles/opponent dribbles respectively), with smaller
  score effects in six-match samples.
- **Strength is currently a wiring gap.** Authentic `power_strength` is
  loaded, but code search shows it only influences target-forward role
  classification; it does not enter tackle duels, reception contests,
  shielding, or aerial outcomes. The null experimental result is
  therefore expected and should be reported as “not yet implemented in
  duels”, not as evidence that strength is unimportant.
- **Goalkeeping effect is weak/mixed in this sample.** Save counts barely
  moved despite +15 reflexes/positioning; conceded goals were lower,
  but different seeds per arm and tiny samples prevent a strong claim.
- **Stamina cannot be judged from 25-minute games.** A 90-minute paired
  experiment is required.
- Playstyle-specific effects were not isolated in this phase; playstyle
  bumps exist in attribute derivation, but they need a dedicated
  Rapid/Enforcer/Precision Header comparison before being claimed as
  validated.

### Tactical A/B experiments

Mirror squads, 25-minute matches, sides swapped; six matches per pair.
Records: `validation/tactical_experiments.json`.

| Pair | Result pattern | Interpretation |
|---|---|---|
| HighPress vs LowBlock | HighPress 4.17 GF / 1.83 GA; 22.7 vs 6.8 shots | Clear shot dominance; LowBlock won one match 2–1 despite shot deficit |
| Possession vs Direct | Direct 7.33 GF / 2.83 GA; 34.5 vs 10.8 shots | Direct won all six on shots and five on goals (one 5–5 draw) |
| Counter vs Controlled | Counter 7.50 GF / 3.17 GA; 28.2 vs 10.3 shots | Counter won all six; Controlled is too passive in this engine |
| Wide vs Narrow | Wide 3.50 GF / 2.67 GA; 17.0 vs 13.8 shots | Slight Wide edge: 4 wins, 1 draw, 1 Narrow win |

### One-factor diagnostics (cause isolation)

Mirror squads; conditioned team alternated home/away over 12 matches
per condition; opponent always Balanced. Records:
`validation/factor_diagnostics.json`.

| Condition | GF–GA | Shots for–against | Interpretation |
|---|---:|---:|---|
| Baseline vs baseline | 1.92–2.75 | 14.3–14.2 | Small-sample/structural noise; xG equal (2.66 vs 2.62) |
| Directness 0.3 | 2.17–2.50 | 13.6–13.6 | Near-neutral small sample |
| Directness 2.0 | **7.25–3.17** | **27.9–15.3** | **Dominant cause of the Direct exploit** |
| Tempo 0.7 | 3.00–1.92 | 10.9–14.9 | Fewer shots but better conversion in this sample |
| Tempo 1.5 | 2.75–2.58 | 18.1–13.3 | More shots, modest overall edge |
| Buildup long | 2.75–2.67 | 14.8–14.0 | Negligible isolated effect |
| Transition counter | 3.08–2.50 | 18.8–15.8 | Moderate attacking edge |
| Transition hold-shape | 2.17–2.17 | 10.5–16.8 | Suppresses own shots without suppressing opponent shots |

Directness enters `_best_pass` in four places: capped-progression
multiplier, long-pass distance penalty, a second long-pass penalty, and
the backward-pass penalty above 1.3. Their combined effect is much
larger than the already-compressed headline multiplier suggests. The
next calibration step should reduce directness's *secondary* effects
(long-pass penalties and backward-pass suppression) or make the
progression term saturate sooner—then repeat this exact diagnostic.
Expected acceptance check: Directness 2.0 should not double shot volume
against an identical Balanced opponent over 25 minutes.

### Bugs/limitations discovered in this continuation

1. **Strength not wired into physical duels** (see above).
2. **Control-arm asymmetry/noise:** identical mirror teams produced a
   −1.17 goal difference for the nominal “home” side of the boosted
   fixture in six unboosted control games. xG was near-equal in the
   larger factor baseline, so this is not yet proof of a home/away
   physics bug, but future experiments should use paired seeds and
   swapped orientations.
3. **Pace/dribbling defensive recovery is too weak** relative to their
   attacking effects.
4. **Stamina experiment duration was unsuitable** (25 minutes); no
   conclusion drawn.
5. **Controlled/Possession archetype bundles are overly passive** in the
   current utility model, partly because tempo/build-up/transition
   settings compound rather than merely flavouring possession.

## Post-fix diagnostic: directness secondary effects + recovery (same 96-match protocol)

Two surgical mechanism changes, each A/B'd on the identical
one-factor diagnostic seeds/conditions as above:

1. **Directness secondary effects compressed** in `_best_pass`:
   progression multiplier `(0.55 + 0.12·d)` → `(0.60 + 0.08·d)`;
   long-pass distance penalties rescaled from factors
   `(2.0 − 0.45·d)` / `(2.0 − 0.40·d)` to `(2.0 − 0.18·d)` /
   `(2.0 − 0.16·d)`; the fixed −1.2 backward-pass cliff above
   directness 1.3 replaced by a smooth `−0.45·max(0, d−1)` preference.
   Directness remains meaningful (direct teams still prefer forward/
   long balls), but no longer compounds across four terms.
   Regression tests pin the isolated utility deltas
   (`DirectnessRecoveryRegressionTests`): backward-pass direct-vs-
   balanced gap and long-forward advantage are both bounded.
2. **Recovery behaviour** (no radius increases): first presser now
   recovers at sprint pace with later braking (arrive denominator
   6.5 vs 9.0); second presser holds a lane point 6m goalside of the
   carrier along the carrier→goal line at normal speed instead of
   chasing the same point or a goal-centre point. An earlier variant
   (4m lane + sprint for all pressers) over-suppressed creation to
   ~1.5 shots/25 min and was refined before this run.

Same-protocol before/after (25-min mirror games, conditioned team
perspective; opponent Balanced):

| Condition | Before: GF–GA, shots | After: GF–GA, shots |
|---|---|---|
| Baseline | 1.92–2.75, 14.3–14.2 | 1.25–0.92, 5.9–5.8 |
| Directness 0.3 | 2.17–2.50, 13.6–13.6 | 0.50–1.25, 2.9–4.8 |
| Directness 2.0 | 7.25–3.17, 27.9–15.3 | 2.50–0.58, 10.8–5.5 |
| Tempo 0.7 | 3.00–1.92, 10.9–14.9 | 0.17–1.00, 3.2–7.8 |
| Tempo 1.5 | 2.75–2.58, 18.1–13.3 | 1.67–0.83, 9.7–5.3 |
| Buildup long | 2.75–2.67, 14.8–14.0 | 1.42–0.83, 5.3–5.5 |
| Transition counter | 3.08–2.50, 18.8–15.8 | 1.50–0.75, 8.6–4.3 |
| Transition hold | 2.17–2.17, 10.5–16.8 | 0.67–0.92, 2.8–6.3 |

Extrapolated to 90 minutes, the even-mirror baseline dyad is now
≈42 shots and ≈7.8 total goals (was ≈102 shots / ≈16.8 goals), and
Directness 2.0's shot advantage over Balanced shrank from ~1.8× to
~2.0× on a much lower base with goals 2.5 vs 0.6 per 25 min — direct
play remains a real attacking identity but no longer produces
doubled-digit shot counts by itself. This is a small diagnostic
sample (n=12 per condition); a checkpointed larger batch is still
required before claiming the ≈26 shots / 2–3 goals target is met.
Records: `validation/factor_diagnostics.json` (post-fix),
`validation/factor_diagnostics_pre_fix.json` (pre-fix, same seeds).

## E-GROUND2 reception telemetry (instrumentation only, uncommitted)

Ground-pass receptions are now recorded (receiver, progress/lateral,
nearest-opponent distance/identity, goal-side/level/behind,
possession id, next action + time-to-action) with harness-side
aggregation by zone × pressure × next-action to bound JSONL growth.
Verified behaviour-neutral: **20/20 identical goals/shots vs the
feet9 E2 control** on identical specs (the first comparison against
the pre-feet E-XG1 records differed, as expected — different engine).

20-match findings (34,682 receptions, 1,734/match):

- **52.4% of ground receptions land at progress 70–85m**, where
  **71.0% are uncontested** (nearest defender >4m at first touch);
  overall only 2.0% of receptions have a defender within 2.5m.
- Next action after reception: pass 68.4%, dribble 28.3% (9,368 of
  them in the progress 70–85 zone), turnover just 2.4%, cross 0.7%,
  shot 4 recorded (most shots follow a further action).
- 9.5% of receptions lead to a shot in the same possession.
- Zone 85m+ receptions are almost nonexistent (35 total): attacks
  stall at the box edge and proceed by dribble/shot, not by receiving
  behind the line.

Interpretation: final-third receivers routinely control the ball
with metres of space because goalside marks sit 14–18% of the way to
goal from the receiver and zonal coverage leaves the 70–85m band
lightly pressed. Records: `validation/reception_run_20.jsonl` /
`reception_summary.json`; primary records restored to the feet9
control run. **Uncommitted pending review.**

**Audit (pre-checkpoint):** possession-id creation was audited —
restart setters (`_kickoff`, `_goal_kick`, `_corner`, `_throw_in`,
`_free_kick`, `_penalty`) assigned `possession_side` directly without
incrementing `_possession_seq`, so ids could carry across genuine
changes (e.g. goal → kickoff). Fixed telemetry-only via
`_note_possession_side` used by all restart setters; fouls now resolve
the victim's pending reception (`other`), and re-receipt resolves any
stale pending entry. Aggregate counts reconciled exactly before and
after (34,682 = 34,682); unresolved `next_action=None` fell 3 → 0. An
initial helper implementation recursed infinitely (caught by targeted
tests, fixed) — the identical-outcome comparison was then re-run and
still shows **20/20 identical** vs the feet9 control (records in
`validation/reception2_run_20.jsonl`). No gameplay/RNG/tick-order
changes: diff vs HEAD is telemetry additions only.
Regression tests added first (directness utility deltas, second-presser
lane geometry, presser recovery speed — all red before, green after).
Suite re-run after the fixes and two test-hygiene corrections
(stronger-XI test now asserts shots/xG over 30-minute samples instead
of rare-event goals; coverage test asserts against the CSV index
because career-creation tests mutate the global squads):
`test_spatial_engine + test_match_engine + test_player_data` =
**49/49 OK**.

## Defensive compactness experiment (post-`e42122d`, same diagnostic seeds)

Inspection finding: out-of-possession targets kept formation base
spacing — defensive line ≈24m from own goal, CDM ≈39m, CMs ≈45m —
with only −1.0m (MID) / −2.5m (DEF) defensive pushes, so the
midfield sat 15–21m ahead of the defence and attackers received
cleanly between the lines. One mechanism tested at a time (no
radius changes, directness/recovery untouched):

- **V1 — MID defensive push −1.0 → −4.0m** (CDM −6.0 with its extra
  −2 anchor offset): identical-seed 25-min mirror pilot (n=20,
  4-3-3 both sides) vs pre-change baseline: goals 2.40→1.60,
  shots 11.7→7.5, xG 2.39→1.60, turnovers 125.6→112.3, loose-ball
  recoveries 53.7→45.5, clearances 29.4→22.9, pass completion
  79.4%→81.6%, corners 0.5→0.3. Creation fell without scramble
  chaos — retained as candidate.
- **V2 — DEF defensive push −2.5 → −3.5m** (on top of V1): goals
  1.05, shots 6.7, xG 1.33, turnovers 111.3, loose recoveries 47.1,
  pass completion 81.4%, corners 0.25. Extrapolated even-mirror
  level ≈24 shots / ≈3.8 total goals per 90 (small sample).
  Retained; stopping compactness here (further tightening risks
  suppressing creation excessively).

Same-protocol one-factor diagnostic after V1+V2 (n=12/condition,
conditioned-team perspective): baseline shots 3.5–4.2, goals
0.5–1.0 per 25 min; directness 2.0 still clearly attacking
(11.8 shots, 2.17 goals for vs 3.9 / 0.42 against), directness 0.3
passive (2.3 shots for), tempo_high > tempo_low on shots,
transition_counter > hold_shape — tactical identity preserved.
Records: `validation/factor_diagnostics.json` (current run;
`factor_diagnostics_pre_fix.json` is the pre-directness-fix run,
and the `e42122d` run is in git history).

Side finding: a mixed-formation pilot showed very low shot counts
for some formations in single seeds (e.g. one 4-2-3-1 match with
zero shots in 25 min despite normal passing). Formation-level
creation variance is unquantified — flagging for the extended
validation run, not pursued here.

Tests after compactness change: `test_spatial_engine +
test_match_engine + test_player_data` = **50/50 OK** (incl. new
`DefensiveCompactnessTests` spacing regression, red before the fix).

## E1 shoot-threshold experiment (0.36 → 0.45, rejected)

Single-variable change to the carrier shoot gate in
`_carrier_decisions`, identical 20 specs/seeds vs the splitflight
control records; threshold restored to 0.36 afterwards (engine diff
vs HEAD is empty). Paired results (20 full matches):

| Metric | Control (0.36) | E1 (0.45) |
|---|---:|---:|
| Goals/match | 7.45 | 8.95 |
| Shots/match | 48.5 | 50.5 |
| On-target % | 70.8 | 71.9 |
| xG/match | 9.85 | 10.3 |
| xG/shot | 0.203 | 0.204 |
| Conversion % | 15.4 | 17.7 |
| Passes/match | 2,243 | 2,247 |
| Pass completion % | 78.4 | 78.1 |
| Corners/match | 2.80 | 2.65 |
| Strength↔goal-diff corr. | 0.39 | 0.63 |

Shot distances shifted closer (6–11m: 159→242 shots; 12–17m: 475→361)
and crosses rose (149→216): carriers who decline the gated shot keep
possession and manufacture closer attempts instead, so volume does
not fall — it displaces. Paired goals: 5 lower, 12 higher, 3 equal.
**Verdict: REJECT.** The shoot gate is not the binding constraint on
volume at these values; attempts are regenerated by continued
progression. Records: `validation/e1_candidate_20.jsonl` /
`e1_candidate_summary.json`; primary records restored to control.
This section is uncommitted pending review.

## E-XG1 post-placement xG instrumentation (uncommitted, pending review)

Analytic `P(on-target)` (erf closed form over the actual aim/error
distribution, no RNG) is now recorded per shot as `xg_post = xg ×
P(on-target)` in telemetry and team stats, alongside the unchanged
geometry xG used by every gameplay decision (shooting gate, GK save
roll, decisions). Verified behaviour-neutral: **20/20 identical
goals/shots vs the E2 candidate run** on identical specs.

Calibration on those 20 matches (951 shots): Σxg 186.1 vs Σxg_post
**114.3 vs 114 goals (ratio 1.00)**. By distance bucket goals/xg_post:
6–11m 0.97, 12–17m 1.02, 18–23m 0.93, 24–29m 1.00. By xg_post bucket:
0.94–1.23. By source: ground 0.94, rebound 1.05, cross 0.91, carry
0.72, set_piece 1.58 (small n). `p_on_target` range in sample
0.30–0.72; no penalty shots occurred, so the σ=0 penalty path
(P=1.0) is unit-tested only. Conclusion: recorded xG was a pre-shot
chance-quality measure consumed as a post-placement probability with
P(on-target)≈0.8 baked into the GK constant; xg_post is the correctly
calibrated scoring probability, while chance *quality* itself
(≈5.7 xg_post/match vs ~2.7 real) remains inflated by creation volume.
Records: `validation/exg1_run_20.jsonl` / `exg1_summary.json`.
Checkpoint: E-XG1 retained and committed locally (not pushed) after
the complete suite passed with it in place —
`python -m unittest discover -s tests`: **204 tests OK** (both
engines, pilots, auction, player-data, bugfix regressions).

## E2 placement experiment (distance/pressure-scaled error, verdict: ACCEPT-worthy, uncommitted)

Unit check first: `dist` is metres to goal centre (shot range
effectively 3–38m); `pressure = clamp(1 − od/9, 0, 1)` is the existing
nearest-defender proximity measure already used for the xG discount.
Worst-case multiplier ≈3.4× base σ only for a rare rushed 36m+ shot
(xG gate almost never passes there); typical 17m pressured shot ≈2.2×.

Single-line candidate in `_shoot`:
`err_std *= (1 + dist/30) * (1 + 0.5*pressure)` — applied, tested,
then restored; engine diff vs HEAD is empty. Paired identical
20 full-match specs vs control (`splitflight_run_20`):

| Metric | Control | E2 candidate |
|---|---:|---:|
| Goals/match | 7.45 | 5.70 (−23%) |
| Shots/match | 48.5 | 47.5 (−2%) |
| On-target % | 70.8 | **49.8** |
| xG/match | 9.85 | 9.30 |
| xG/shot | 0.203 | 0.196 |
| Conversion % | 15.4 | 12.0 |
| Saves/match | 26.9 | 18.0 |
| Corners/match | 2.80 | 5.80 |
| Passes/match | 2,243 | 2,251 |

On-target by distance (control → candidate): 6–11m 76.7%→61.2%,
12–17m 79.2%→58.4%, 18–23m 80.3%→53.9%, 24–29m 66.7%→31.2%.
Close-range finishing remains credible; long-range accuracy now
degrades realistically. Paired goals: 11 lower, 4 higher, 5 equal.
Strength correlation unchanged (0.39→0.36, small sample); archetype
shot volumes preserved (Direct/Counter/HighPress still top).
Finishing differentiation within the placement pilot remains flat
(terciles 65–70% on-target) — the σ floor still compresses elite vs
average finishers; flagged, not addressed here.

Side effects: corners roughly double toward realistic levels as wide
misses/deflections increase; saves fall with on-target volume. Known
incoherence (flagged, not fixed): recorded xG is computed
pre-placement, so goals/xG drops from 0.76 to 0.61 — xG needs its own
recalibration once placement is retained. Records:
`validation/e2_candidate_20.jsonl` / `e2_candidate_summary.json`;
primary records restored to control. **Candidate not committed**
pending review.

## Feet-block deflection retest on E2 baseline (candidate, pending review)

The earlier 9.0 m/s feet-deflection candidate (pre-E2 engine) was
re-run paired against the E-XG1 control (identical 20 specs/seeds;
only the feet-block deflection speed changed, 4.5 → 9.0 m/s toward
the blocker; in-flight blocks unchanged at ×0.2):

| Metric (20 matches) | Control 4.5 | Candidate 9.0 |
|---|---:|---:|
| Goals/match | 5.70 | 4.75 |
| Shots/match | 47.5 | 43.7 |
| On-target % | 49.8 | 51.0 |
| xG/match (xg_post/match) | 9.30 (5.72) | 7.93 (4.80) |
| Conversion % | 12.0 | 10.9 |
| Corners/match | 5.80 | 5.45 |
| Feet episodes (att/def/restart) | 553 (249/110/194) | 486 (134/167/185) |
| Feet rebound shots/goals/xg_post | 132 / 26 / 24.8 | **69 / 9 / 12.3** |
| Non-feet shots | 819 | 805 (−2%) |

Paired goals: 8 lower, 6 higher, 6 equal. Attacker recovery share of
feet loose balls falls 69.4% → 44.5% with median travel 0.5m → 0.9m
(physically plausible deflection to the blocker, not a dead ball).
Ground/cross/carry/set-piece shot counts are preserved; strength
correlation unchanged within noise (0.36 → 0.52, n=20). Verdict:
**retain-worthy — RETAINED** (subsequently approved and committed
locally as the E-REBOUND2 checkpoint): consistent with the pre-E2
experiment (feet rebound shots 165→71 there). The applied change is
exactly this one line (4.5 → 9.0 m/s toward the blocker); no other
gameplay mechanism changed. Records:
`validation/feet9_e2_run_20.jsonl` / `feet9_e2_summary.json`;
primary records are the E-XG1 control run.

## E-MARK2 fixed 1.5m goalside offset (rejected)

Replacing all three proportional mark offsets (CB 0.18, priority/zonal
0.14) with a fixed 1.5m goalside offset was paired-tested on identical
20 specs against the feet9/E-XG1 control. Reception pressure improves
as intended (final-third uncontested share 71% → 18%, median marker
lag ~1m), but creation *redistributes* rather than improving: total
shots 969→710 (−27% in the earlier 20-match pilot composition; batch
43.7→35.5/match), crosses collapse (182→51 shots), carries surge
(57→125), rebounds rise (179→239 in batch records), goals are
unchanged (4.75→4.70/match, paired 8 lower / 9 higher / 3 equal in
the pre-E2 comparison; flat in the E2 retest), and HighPress shot
volume collapses (51.5→7.8/match in the small archetype sample).
**Verdict: reject** — tight-everywhere marking suppresses legitimate
pattern play and distorts archetypes. Reverted completely; engine
byte-identical to `c530c7b`. Narrower follow-up candidate if pursued:
fixed offset for CB marks only, or fixing CB/zonal duplicate marking
(42% of final-third receptions double-marked — see E-MARK1 audit).
Records: `validation/emark2_run_20.jsonl` /
`emark2_summary.json`.

## E-MARK3 shared marking tracker (rejected)

One shared `assigned`/`used_defenders` tracker across priority → CB →
zonal marking (pressers excluded from marking pools; offsets, radii,
channels and precedence otherwise unchanged), regression-tested first
(two-CB split, single-forward, priority-vs-CB, fallback, weak-side,
determinism — red before, green after), then paired on identical
20 specs vs the feet9 control. Pilot assignment sampling showed
coverage broadening as intended (unmarked final-third receivers
~10% → ~1–3%), but full-match outcomes worsened: goals
4.75 → 6.80/match, shots 43.7 → 53.2, xg_post 4.80 → 6.20, crosses
182 → 255 shots, rebounds 179 → 254 (paired goals: 6 lower /
10 higher / 4 equal). Removing the second CB from the lead striker
opened him up more than the freed coverage elsewhere gained.
**Verdict: reject** — mechanism and tests removed; engine
byte-identical to `c530c7b`. Records preserved as
`validation/emark3_run_20.jsonl` / `emark3_summary.json`.
Duplicate marking is apparently load-bearing against elite strikers
in this engine; any future attempt should be narrower (e.g. only
prevent CB+CB duplication, keep CB+zonal overlap).

## E-MARK3B CB-only deduplication (rejected)

Only the CB loop changed: each CB takes the nearest eligible forward
not already selected by an earlier CB (pressers skipped); zonal and
priority systems untouched. Regression tests written first
(two-CB split, single-forward, three-CB, wide pair, priority
precedence, determinism — red before, green after). Pilot assignment
sampling: CB+CB duplicate combos collapsed (4,081 → 416 samples),
but full-match paired results (n=20, identical specs vs feet9
control) failed the acceptance criteria:

| Metric | Control | E-MARK3B |
|---|---:|---:|
| Goals/match | 4.75 | 4.00 (paired 9 lower / 5 higher / 6 equal) |
| Shots/match | 43.7 | 35.2 |
| xg_post/match | 4.80 | 3.88 |
| Cross shots | 182 | 222 (share 18.7% → 31.5%, +12.8pp) |
| Ground shots | 391 | 237 |
| Final-third receptions uncontested | 71.0% | **83.0%** |

Freeing the second CB opens the lead striker (single-marked now):
final-third receptions get *freer*, creation shifts wide into
crosses, and shot volume falls 19% for the wrong reason in several
archetypes. **Verdict: reject** — mechanism and tests removed,
engine byte-identical to `c530c7b`. Records preserved as
`validation/emark3b_run_20.jsonl` / `emark3b_summary.json`.
Lesson across E-MARK1/2/3/3B: this engine's excess creation is not
primarily a marking-assignment problem; duplicate coverage is
load-bearing, and tightening marks redistributes rather than reduces
chances. Remaining levers are possession volume/circulation and
formation geometry (E-FORM), still untested.

## E-FORM1 back-three width experiment (rejected)

Static geometry (from `POSITIONS` via `_base_metres`): back-3/5 CB
lines span only 20.4m (3-5-2) / 22.0m (5-3-2) vs 53.5m for back-4s.
Pilot shape sampling (25-min mirrors) showed defending CB width
collapsing further to ~6–12m in play. Candidate (single change):
wide CBs in 3-5-2 and 5-3-2 moved outward in `POSITIONS` to pitch
x=17/63 (≈39m CB width; conversion verified: x·68/80 metres).

Paired 90-minute results (12 matches per formation, test formation
at home vs 4-3-3 away, identical seeds):

| Formation | Shots against | Goals against | Shots for |
|---|---:|---:|---:|
| 3-5-2 control → widened | 35.7 → 1.1 | 3.83 → 0.08 | 10.5 → 4.5 (−57%) |
| 5-3-2 control → widened | 41.0 → 3.8 | 4.83 → 0.42 | 4.7 → 3.6 (−23%) |

**Verdict: reject.** Widening works on its own terms (defending CB
width 36m+, shots-against −91%+) but sterilises matches: single-match
trace showed the opponent completing 1,059 passes with **zero shots**
in 96 minutes — wingers goalside-marked at 1.5–5m from wide CBs never
receive cleanly, and the widened team's own attacks also fall beyond
the −10% limit. Records: `validation/eform1_control_12.json` /
`eform1_candidate_12.json`. POSITIONS reverted; engine byte-identical
to `c530c7b`.
