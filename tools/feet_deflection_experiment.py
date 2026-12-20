"""Feet-block deflection speed experiment (temporary, uncommitted).

Tests whether increasing feet-block deflection speed from 4.5 m/s to 9.0 m/s
reduces unrealistic attacker recovery and rebound shots.

Runs 20 matches (seeds 1000-1019) under control (4.5 m/s) and experiment
(9.0 m/s), then reverts the source change automatically.

Outputs:
  validation/feet_control_20.jsonl   - control run records
  validation/feet_experiment_20.jsonl - experiment run records
  validation/feet_experiment_report.md - comparison report
"""
from __future__ import annotations

import importlib
import json
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import manager_mode_career_3 as mm
import spatial_engine
from spatial_engine import TacticsConfig, simulate_match_spatial


def reload_engine():
    """Reload spatial_engine from disk so patched code takes effect."""
    importlib.reload(spatial_engine)
    from spatial_engine import simulate_match_spatial as _sms
    return _sms

ARCHETYPES = {
    "Balanced": {},
    "HighPress": {"mentality": 1.0, "press": 2.0, "counter_press": 2.0, "tempo": 1.3},
    "LowBlock": {"mentality": -1.5, "press": 0.4, "line": -2.5, "tempo": 0.8},
    "Possession": {"directness": 0.3, "tempo": 0.8, "press": 0.8, "buildup": "short"},
    "Direct": {"directness": 2.0, "tempo": 1.3, "buildup": "long", "mentality": 0.5},
    "Counter": {"transition": "counter", "directness": 1.6, "line": -1.5,
                "press": 0.6, "counter_press": 0.5},
    "Controlled": {"buildup": "short", "tempo": 0.8, "directness": 0.7, "transition": "hold_shape"},
    "Wide": {"width": 1.35, "focus_wing": "both", "cross_freq": 1.4},
    "Narrow": {"width": 0.75, "focus_wing": "middle", "cross_freq": 0.6},
}

TEAMS = ['AFC Bournemouth', 'Arsenal', 'Aston Villa', 'Brentford', 'Brighton',
         'Chelsea', 'Coventry City', 'Crystal Palace', 'Everton', 'Fulham',
         'Hull City', 'Ipswich', 'Leeds United', 'Liverpool', 'Man Utd',
         'Manchester City', 'Newcastle Utd', "Nott'm Forest", 'Spurs', 'Sunderland']

FORMATIONS = None  # populated lazily


def _formations():
    global FORMATIONS
    if FORMATIONS is None:
        from tui.pitch_view import FORMATIONS as F
        FORMATIONS = F
    return FORMATIONS


def make_specs(n=20, seed=20261215):
    rng = random.Random(seed)
    formations = _formations()
    archetypes = list(ARCHETYPES)
    specs = []
    for i in range(n):
        home, away = rng.sample(TEAMS, 2)
        specs.append({
            "idx": i, "seed": 1000 + i,
            "home": home, "away": away,
            "home_form": rng.choice(formations), "away_form": rng.choice(formations),
            "home_tac": rng.choice(archetypes), "away_tac": rng.choice(archetypes),
        })
    return specs


def run_one(spec, simulate_fn=simulate_match_spatial):
    t0 = time.time()
    result = simulate_fn(
        mm.real_squads["Premier League"][spec["home"]],
        mm.real_squads["Premier League"][spec["away"]],
        spec["home"], spec["away"],
        home_formation=spec["home_form"], away_formation=spec["away_form"],
        home_tactics=TacticsConfig(**ARCHETYPES[spec["home_tac"]]),
        away_tactics=TacticsConfig(**ARCHETYPES[spec["away_tac"]]),
        rng=random.Random(spec["seed"]))
    hs, as_ = result.stats["home"], result.stats["away"]
    goal_minutes = []
    for e in result.events:
        if e.kind == "goal":
            try:
                goal_minutes.append(int(str(e.minute).split("+")[0]))
            except Exception:
                pass
    scorers = [[side, scorer.get("name", "")] for side, scorer, _a in result.scorer_records]
    return {
        **spec,
        "goals_h": result.home_goals, "goals_a": result.away_goals,
        "total_goals": result.home_goals + result.away_goals,
        "shots_h": hs["shots"], "shots_a": as_["shots"],
        "onT_h": hs["on_target"], "onT_a": as_["on_target"],
        "xg_h": round(hs["xg"], 2), "xg_a": round(as_["xg"], 2),
        "poss_h": hs["possession"],
        "passes_h": hs["passes_att"], "passes_comp_h": hs["passes_comp"],
        "passes_a": as_["passes_att"], "passes_comp_a": as_["passes_comp"],
        "through_att": hs.get("through_att", 0) + as_.get("through_att", 0),
        "through_comp": hs.get("through_comp", 0) + as_.get("through_comp", 0),
        "through_int": hs.get("through_int", 0) + as_.get("through_int", 0),
        "fouls": hs["fouls"] + as_["fouls"],
        "yellows": hs["yellow_cards"] + as_["yellow_cards"],
        "reds": hs["red_cards"] + as_["red_cards"],
        "corners": hs["corners"] + as_["corners"],
        "saves": hs["saves"] + as_["saves"],
        "goal_minutes": goal_minutes,
        "scorers": scorers,
        "shots_detail": getattr(result, "shot_telemetry", []),
        "loose_episodes": getattr(result, "loose_episodes", []),
        "seconds": round(time.time() - t0, 1),
    }


def analyze(records):
    """Aggregate experiment-relevant metrics from a list of match records."""
    total_feet_episodes = 0
    feet_recovered_by_attacker = 0
    feet_recovered_by_defender = 0
    feet_restart = 0
    feet_rebound_shots = 0
    feet_rebound_goals = 0
    feet_rebound_xg = 0.0
    feet_deflection_distances = []
    feet_recovery_times = []

    total_goals = 0
    total_shots = 0
    total_onT = 0
    total_xg = 0.0
    total_corners = 0

    for r in records:
        total_goals += r["total_goals"]
        total_shots += r["shots_h"] + r["shots_a"]
        total_onT += r["onT_h"] + r["onT_a"]
        total_xg += r["xg_h"] + r["xg_a"]
        total_corners += r["corners"]

        for ep in r.get("loose_episodes", []):
            if ep.get("origin") == "blocked_shot_feet":
                total_feet_episodes += 1
                # deflection distance (speed * duration, but duration is 0.1s tick;
                # use travel field as proxy for distance)
                feet_deflection_distances.append(ep.get("travel", 0.0))
                feet_recovery_times.append(ep.get("duration", 0.0))
                rec_side = ep.get("recoverer_side")
                touch_side = ep.get("last_touch_side")
                if rec_side is None:
                    feet_restart += 1
                elif rec_side == touch_side:
                    feet_recovered_by_attacker += 1
                else:
                    feet_recovered_by_defender += 1

        for shot in r.get("shots_detail", []):
            if shot.get("loose_origin") == "blocked_shot_feet" and shot.get("source") == "rebound":
                feet_rebound_shots += 1
                if shot.get("outcome") == "goal":
                    feet_rebound_goals += 1
                feet_rebound_xg += shot.get("xg", 0.0)

    n = len(records)
    return {
        "matches": n,
        "total_goals": total_goals,
        "avg_goals": round(total_goals / n, 2),
        "total_shots": total_shots,
        "avg_shots": round(total_shots / n, 2),
        "total_onT": total_onT,
        "onT_pct": round(100 * total_onT / max(1, total_shots), 1),
        "total_xg": round(total_xg, 2),
        "avg_xg": round(total_xg / n, 2),
        "total_corners": total_corners,
        "avg_corners": round(total_corners / n, 2),
        "feet_episodes": total_feet_episodes,
        "feet_recovered_by_attacker": feet_recovered_by_attacker,
        "feet_recovered_by_defender": feet_recovered_by_defender,
        "feet_restart": feet_restart,
        "feet_attacker_share_pct": round(
            100 * feet_recovered_by_attacker / max(1, feet_recovered_by_attacker + feet_recovered_by_defender), 1),
        "feet_rebound_shots": feet_rebound_shots,
        "feet_rebound_goals": feet_rebound_goals,
        "feet_rebound_xg": round(feet_rebound_xg, 2),
        "feet_avg_deflection_distance": round(
            sum(feet_deflection_distances) / max(1, len(feet_deflection_distances)), 3),
        "feet_avg_recovery_time": round(
            sum(feet_recovery_times) / max(1, len(feet_recovery_times)), 3),
        "conversion_pct_of_shots": round(100 * total_goals / max(1, total_shots), 1),
    }


def patch_speed(new_speed):
    """Change line 1906's 4.5 to new_speed. Returns the original text."""
    path = ROOT / "spatial_engine.py"
    text = path.read_text(encoding="utf-8")
    old = 'self._make_loose(dx / dd * 4.5, dy / dd * 4.5, side, origin="blocked_shot_feet")'
    new = f'self._make_loose(dx / dd * {new_speed}, dy / dd * {new_speed}, side, origin="blocked_shot_feet")'
    if old not in text:
        raise RuntimeError("Could not find feet-block deflection line to patch")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    return old


def revert_speed(original_text):
    """Restore the original feet-block deflection line."""
    path = ROOT / "spatial_engine.py"
    text = path.read_text(encoding="utf-8")
    new = f'self._make_loose(dx / dd * 9.0, dy / dd * 9.0, side, origin="blocked_shot_feet")'
    if new not in text:
        # Already reverted or never patched
        return
    path.write_text(text.replace(new, original_text, 1), encoding="utf-8")


def write_jsonl(records, path):
    with open(path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")


def main():
    out_dir = ROOT / "validation"
    out_dir.mkdir(exist_ok=True)

    specs = make_specs(20)

    # ---- CONTROL (4.5 m/s) ----
    print("=== CONTROL: feet-block deflection at 4.5 m/s ===")
    control_records = []
    for i, spec in enumerate(specs):
        rec = run_one(spec)
        control_records.append(rec)
        print(f"  [{i+1}/20] seed={spec['seed']} {spec['home']} vs {spec['away']} "
              f"goals={rec['total_goals']} shots={rec['shots_h']+rec['shots_a']}")
    write_jsonl(control_records, out_dir / "feet_control_20.jsonl")
    control_stats = analyze(control_records)

    # ---- PATCH to 9.0 m/s ----
    original_text = patch_speed(9.0)
    global simulate_match_spatial
    simulate_match_spatial = reload_engine()
    print("\nPatched feet-block deflection speed to 9.0 m/s (module reloaded)")

    try:
        # ---- EXPERIMENT (9.0 m/s) ----
        print("\n=== EXPERIMENT: feet-block deflection at 9.0 m/s ===")
        experiment_records = []
        for i, spec in enumerate(specs):
            rec = run_one(spec)
            experiment_records.append(rec)
            print(f"  [{i+1}/20] seed={spec['seed']} {spec['home']} vs {spec['away']} "
                  f"goals={rec['total_goals']} shots={rec['shots_h']+rec['shots_a']}")
        write_jsonl(experiment_records, out_dir / "feet_experiment_20.jsonl")
        experiment_stats = analyze(experiment_records)
    finally:
        # ---- REVERT ----
        revert_speed(original_text)
        global simulate_match_spatial
        simulate_match_spatial = reload_engine()
        print("\nReverted spatial_engine.py to original 4.5 m/s (module reloaded)")

    # ---- REPORT ----
    print("\n" + "=" * 70)
    print("FEET-BLOCK DEFLECTION EXPERIMENT REPORT")
    print("=" * 70)
    print(f"{'Metric':<38} {'Control (4.5)':>14} {'Experiment (9.0)':>16} {'Delta':>10}")
    print("-" * 70)

    def row(name, c, e, fmt="{}"):
        delta = e - c
        print(f"{name:<38} {fmt.format(c):>14} {fmt.format(e):>16} {fmt.format(delta):>10}")

    row("Total goals", control_stats["total_goals"], experiment_stats["total_goals"])
    row("Avg goals/match", control_stats["avg_goals"], experiment_stats["avg_goals"], "{:.2f}")
    row("Total shots", control_stats["total_shots"], experiment_stats["total_shots"])
    row("Avg shots/match", control_stats["avg_shots"], experiment_stats["avg_shots"], "{:.2f}")
    row("On-target %", control_stats["onT_pct"], experiment_stats["onT_pct"], "{}%")
    row("Total xG", control_stats["total_xg"], experiment_stats["total_xg"], "{:.2f}")
    row("Avg xG/match", control_stats["avg_xg"], experiment_stats["avg_xg"], "{:.2f}")
    row("Total corners", control_stats["total_corners"], experiment_stats["total_corners"])
    row("Avg corners/match", control_stats["avg_corners"], experiment_stats["avg_corners"], "{:.2f}")
    row("Conversion % of shots", control_stats["conversion_pct_of_shots"],
        experiment_stats["conversion_pct_of_shots"], "{}%")
    print("-" * 70)
    row("Feet-block episodes", control_stats["feet_episodes"], experiment_stats["feet_episodes"])
    row("Recovered by attacker", control_stats["feet_recovered_by_attacker"],
        experiment_stats["feet_recovered_by_attacker"])
    row("Recovered by defender", control_stats["feet_recovered_by_defender"],
        experiment_stats["feet_recovered_by_defender"])
    row("Restart (no recovery)", control_stats["feet_restart"], experiment_stats["feet_restart"])
    row("Attacker recovery share %", control_stats["feet_attacker_share_pct"],
        experiment_stats["feet_attacker_share_pct"], "{}%")
    row("Feet-origin rebound shots", control_stats["feet_rebound_shots"],
        experiment_stats["feet_rebound_shots"])
    row("Feet-origin rebound goals", control_stats["feet_rebound_goals"],
        experiment_stats["feet_rebound_goals"])
    row("Feet-origin rebound xG", control_stats["feet_rebound_xg"],
        experiment_stats["feet_rebound_xg"], "{:.2f}")
    row("Avg deflection distance (m)", control_stats["feet_avg_deflection_distance"],
        experiment_stats["feet_avg_deflection_distance"], "{:.3f}")
    row("Avg recovery time (s)", control_stats["feet_avg_recovery_time"],
        experiment_stats["feet_avg_recovery_time"], "{:.3f}")
    print("=" * 70)

    # Verdict
    c = control_stats
    e = experiment_stats
    verdict = "INCONCLUSIVE"
    reasons = []

    # Check if attacker recovery share dropped significantly (good)
    attacker_drop = c["feet_attacker_share_pct"] - e["feet_attacker_share_pct"]
    # Check if total goals dropped (good - less chaos)
    goal_drop = c["avg_goals"] - e["avg_goals"]
    # Check if shots dropped (good - less chaos)
    shot_drop = c["avg_shots"] - e["avg_shots"]

    if attacker_drop >= 10 and goal_drop >= 0.3:
        verdict = "ACCEPT"
        reasons.append(f"Attacker recovery share dropped {attacker_drop:.1f}pp")
        reasons.append(f"Avg goals/match dropped {goal_drop:.2f}")
    elif attacker_drop <= -10 or goal_drop <= -0.5:
        verdict = "REJECT"
        reasons.append(f"Attacker recovery share increased {-attacker_drop:.1f}pp")
        reasons.append(f"Avg goals/match changed by {goal_drop:+.2f}")
    else:
        verdict = "INCONCLUSIVE"
        reasons.append(f"Attacker recovery share change: {attacker_drop:+.1f}pp")
        reasons.append(f"Avg goals/match change: {goal_drop:+.2f}")

    print(f"\nVERDICT: {verdict}")
    for r in reasons:
        print(f"  - {r}")

    # Write report markdown
    report_path = out_dir / "feet_experiment_report.md"
    lines = [
        "# Feet-Block Deflection Experiment Report",
        "",
        f"**Baseline commit:** `9a8dc76` (current HEAD)",
        f"**Change:** feet-block deflection speed 4.5 m/s → 9.0 m/s",
        f"**In-flight block velocity:** unchanged at 0.20",
        f"**Matches:** 20 (seeds 1000–1019, same specs for control and experiment)",
        f"**Status:** Source reverted after experiment — no gameplay changes committed",
        "",
        "## Results",
        "",
        "| Metric | Control (4.5 m/s) | Experiment (9.0 m/s) | Delta |",
        "|--------|-------------------|----------------------|-------|",
    ]
    metrics = [
        ("Total goals", f"{c['total_goals']}", f"{e['total_goals']}", f"{e['total_goals']-c['total_goals']:+d}"),
        ("Avg goals/match", f"{c['avg_goals']:.2f}", f"{e['avg_goals']:.2f}", f"{e['avg_goals']-c['avg_goals']:+.2f}"),
        ("Total shots", f"{c['total_shots']}", f"{e['total_shots']}", f"{e['total_shots']-c['total_shots']:+d}"),
        ("Avg shots/match", f"{c['avg_shots']:.2f}", f"{e['avg_shots']:.2f}", f"{e['avg_shots']-c['avg_shots']:+.2f}"),
        ("On-target %", f"{c['onT_pct']}%", f"{e['onT_pct']}%", f"{e['onT_pct']-c['onT_pct']:+.1f}pp"),
        ("Total xG", f"{c['total_xg']:.2f}", f"{e['total_xg']:.2f}", f"{e['total_xg']-c['total_xg']:+.2f}"),
        ("Avg xG/match", f"{c['avg_xg']:.2f}", f"{e['avg_xg']:.2f}", f"{e['avg_xg']-c['avg_xg']:+.2f}"),
        ("Total corners", f"{c['total_corners']}", f"{e['total_corners']}", f"{e['total_corners']-c['total_corners']:+d}"),
        ("Avg corners/match", f"{c['avg_corners']:.2f}", f"{e['avg_corners']:.2f}", f"{e['avg_corners']-c['avg_corners']:+.2f}"),
        ("Conversion % of shots", f"{c['conversion_pct_of_shots']}%", f"{e['conversion_pct_of_shots']}%",
         f"{e['conversion_pct_of_shots']-c['conversion_pct_of_shots']:+.1f}pp"),
        ("Feet-block episodes", f"{c['feet_episodes']}", f"{e['feet_episodes']}",
         f"{e['feet_episodes']-c['feet_episodes']:+d}"),
        ("Recovered by attacker", f"{c['feet_recovered_by_attacker']}", f"{e['feet_recovered_by_attacker']}",
         f"{e['feet_recovered_by_attacker']-c['feet_recovered_by_attacker']:+d}"),
        ("Recovered by defender", f"{c['feet_recovered_by_defender']}", f"{e['feet_recovered_by_defender']}",
         f"{e['feet_recovered_by_defender']-c['feet_recovered_by_defender']:+d}"),
        ("Restart (no recovery)", f"{c['feet_restart']}", f"{e['feet_restart']}",
         f"{e['feet_restart']-c['feet_restart']:+d}"),
        ("Attacker recovery share %", f"{c['feet_attacker_share_pct']}%", f"{e['feet_attacker_share_pct']}%",
         f"{e['feet_attacker_share_pct']-c['feet_attacker_share_pct']:+.1f}pp"),
        ("Feet-origin rebound shots", f"{c['feet_rebound_shots']}", f"{e['feet_rebound_shots']}",
         f"{e['feet_rebound_shots']-c['feet_rebound_shots']:+d}"),
        ("Feet-origin rebound goals", f"{c['feet_rebound_goals']}", f"{e['feet_rebound_goals']}",
         f"{e['feet_rebound_goals']-c['feet_rebound_goals']:+d}"),
        ("Feet-origin rebound xG", f"{c['feet_rebound_xg']:.2f}", f"{e['feet_rebound_xg']:.2f}",
         f"{e['feet_rebound_xg']-c['feet_rebound_xg']:+.2f}"),
        ("Avg deflection distance (m)", f"{c['feet_avg_deflection_distance']:.3f}",
         f"{e['feet_avg_deflection_distance']:.3f}", f"{e['feet_avg_deflection_distance']-c['feet_avg_deflection_distance']:+.3f}"),
        ("Avg recovery time (s)", f"{c['feet_avg_recovery_time']:.3f}",
         f"{e['feet_avg_recovery_time']:.3f}", f"{e['feet_avg_recovery_time']-c['feet_avg_recovery_time']:+.3f}"),
    ]
    for name, cv, ev, dv in metrics:
        lines.append(f"| {name} | {cv} | {ev} | {dv} |")

    lines += [
        "",
        f"## Verdict: **{verdict}**",
        "",
    ]
    for r in reasons:
        lines.append(f"- {r}")
    lines.append("")
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nReport written to {report_path}")


if __name__ == "__main__":
    main()
