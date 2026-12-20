"""Verify the c0c43cb baseline is reproducible with identical specs/seeds."""
import json
import random
import sys

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import manager_mode_career_3 as mm
from spatial_engine import TacticsConfig, simulate_match_spatial
from tools.validate_engine import ARCHETYPES, TEAMS, _formations


def make_specs(n, seed=20261215):
    rng = random.Random(seed)
    formations = _formations()
    archetypes = list(ARCHETYPES)
    specs = []
    for i in range(n):
        home, away = rng.sample(TEAMS, 2)
        specs.append({
            "idx": i, "seed": 1000 + i, "home": home, "away": away,
            "home_form": rng.choice(formations), "away_form": rng.choice(formations),
            "home_tac": rng.choice(archetypes), "away_tac": rng.choice(archetypes),
        })
    return specs


def run_one(spec):
    result = simulate_match_spatial(
        mm.real_squads["Premier League"][spec["home"]],
        mm.real_squads["Premier League"][spec["away"]],
        spec["home"], spec["away"],
        home_formation=spec["home_form"], away_formation=spec["away_form"],
        home_tactics=TacticsConfig(**ARCHETYPES[spec["home_tac"]]),
        away_tactics=TacticsConfig(**ARCHETYPES[spec["away_tac"]]),
        rng=random.Random(spec["seed"]))
    hs, as_ = result.stats["home"], result.stats["away"]
    return {
        "total_goals": result.home_goals + result.away_goals,
        "goals_h": result.home_goals, "goals_a": result.away_goals,
        "shots_h": hs["shots"], "shots_a": as_["shots"],
        "onT_h": hs["on_target"], "onT_a": as_["on_target"],
        "corners": hs["corners"] + as_["corners"],
        "xg_h": round(hs["xg"], 2), "xg_a": round(as_["xg"], 2),
        "passes_h": hs["passes_att"], "passes_a": as_["passes_att"],
        "fouls": hs["fouls"] + as_["fouls"],
        "saves": hs["saves"] + as_["saves"],
    }


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 130
    specs = make_specs(n)
    baseline = {}
    with open(ROOT / "validation" / "match_records_pre_fix_130.jsonl") as f:
        for line in f:
            r = json.loads(line)
            baseline[r["idx"]] = r

    mismatches = 0
    checked = 0
    for spec in specs:
        got = run_one(spec)
        b = baseline.get(spec["idx"])
        if b is None:
            print(f"idx={spec['idx']}: NO BASELINE RECORD")
            continue
        checked += 1
        ok = (b["total_goals"] == got["total_goals"]
              and b["shots_h"] == got["shots_h"] and b["shots_a"] == got["shots_a"]
              and b["onT_h"] == got["onT_h"] and b["onT_a"] == got["onT_a"]
              and b["corners"] == got["corners"])
        if not ok:
            mismatches += 1
            print(f"MISMATCH idx={spec['idx']} seed={spec['seed']} "
                  f"{spec['home']} vs {spec['away']}")
            print(f"  baseline: goals={b['total_goals']} shots={b['shots_h']}-{b['shots_a']} "
                  f"ont={b['onT_h']}-{b['onT_a']} corners={b['corners']}")
            print(f"  got:      goals={got['total_goals']} shots={got['shots_h']}-{got['shots_a']} "
                  f"ont={got['onT_h']}-{got['onT_a']} corners={got['corners']}")
        else:
            print(f"OK idx={spec['idx']} seed={spec['seed']} "
                  f"{spec['home']} vs {spec['away']} goals={got['total_goals']} "
                  f"shots={got['shots_h']}-{got['shots_a']}")
    print(f"\nChecked {checked} records, {mismatches} mismatches.")
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
