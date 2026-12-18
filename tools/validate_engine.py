"""Large-scale validation harness for the spatial engine (Validation pass).

Usage:
    python tools/validate_engine.py batch [N]     # N full 90-min matches (default 600)
    python tools/validate_engine.py attrs         # attribute-boost experiments (25-min mirror games)
    python tools/validate_engine.py tactics       # tactical archetype A/B experiments
    python tools/validate_engine.py all

Writes JSON results under validation/. Deterministic specs (seeded).
"""

from __future__ import annotations

import json
import random
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

MATCHES_FORMATIONS = None  # populated lazily in workers (avoid import cost at spawn)


def _formations():
    from tui.pitch_view import FORMATIONS
    return FORMATIONS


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


# ---------------------------------------------------------------------------
# Main batch
# ---------------------------------------------------------------------------

def make_specs(n: int, seed: int = 20261215):
    rng = random.Random(seed)
    formations = _formations()
    archetypes = list(ARCHETYPES)
    specs = []
    for i in range(n):
        home, away = rng.sample(TEAMS, 2)
        specs.append({
            "idx": i,
            "seed": 1000 + i,
            "home": home, "away": away,
            "home_form": rng.choice(formations),
            "away_form": rng.choice(formations),
            "home_tac": rng.choice(archetypes),
            "away_tac": rng.choice(archetypes),
        })
    return specs


def _run_match(spec):
    import random as _random
    import time as _time

    import manager_mode_career_3 as mm
    from spatial_engine import TacticsConfig, simulate_match_spatial

    t0 = _time.time()
    result = simulate_match_spatial(
        mm.real_squads["Premier League"][spec["home"]],
        mm.real_squads["Premier League"][spec["away"]],
        spec["home"], spec["away"],
        home_formation=spec["home_form"], away_formation=spec["away_form"],
        home_tactics=TacticsConfig(**ARCHETYPES[spec["home_tac"]]),
        away_tactics=TacticsConfig(**ARCHETYPES[spec["away_tac"]]),
        rng=_random.Random(spec["seed"]))
    hs, as_ = result.stats["home"], result.stats["away"]
    goal_minutes = []
    for e in result.events:
        if e.kind == "goal":
            try:
                goal_minutes.append(int(str(e.minute).split("+")[0]))
            except Exception:
                pass
    scorers = [[side, scorer.get("name", "")] for side, scorer, _a in result.scorer_records]
    _recs_tel = getattr(result, "reception_telemetry", [])
    _shot_min = {}
    for _s in getattr(result, "shot_telemetry", []):
        _k = (_s.get("side"), _s.get("possession_id"))
        _shot_min[_k] = min(_shot_min.get(_k, 1e9), _s.get("minute", 1e9))
    _rec_counts = {}
    _leads = 0
    for _r in _recs_tel:
        _prog = _r["progress"]
        _zone = ("0-35" if _prog < 35 else "35-55" if _prog < 55 else
                 "55-70" if _prog < 70 else "70-85" if _prog < 85 else "85+")
        _od = _r["nearest_opp_dist"]
        _odb = ("none" if _od is None else "0-2.5" if _od <= 2.5 else
                "2.5-4" if _od <= 4 else "4-7" if _od <= 7 else "7+")
        _key = f"{_zone}|{_odb}|{_r.get('next_action')}"
        _rec_counts[_key] = _rec_counts.get(_key, 0) + 1
        _sk = (_r["side"], _r["possession_id"])
        if _sk in _shot_min and _shot_min[_sk] >= _r["minute"] - 0.01:
            _leads += 1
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
        "reception_summary": _rec_counts,
        "receptions_total": len(_recs_tel),
        "receptions_leading_to_shot": _leads,
        "seconds": round(_time.time() - t0, 1),
    }


def run_batch(n: int = 600, workers: int = 10):
    out_dir = ROOT / "validation"
    out_dir.mkdir(exist_ok=True)
    specs = make_specs(n)
    records = []
    t0 = time.time()
    jsonl_path = out_dir / "match_records.jsonl"
    with open(jsonl_path, "w", encoding="utf-8") as jf, Pool(workers) as pool:
        for i, rec in enumerate(pool.imap_unordered(_run_match, specs), 1):
            records.append(rec)
            jf.write(json.dumps(rec) + "\n")
            jf.flush()  # checkpoint: partial results survive interruption
            if i % 10 == 0:
                print(f"batch {i}/{n} elapsed {time.time()-t0:.0f}s", flush=True)
    records.sort(key=lambda r: r["idx"])
    (out_dir / "match_records.json").write_text(
        json.dumps({"spec_seed": 20261215, "matches": records}, indent=1), encoding="utf-8")
    summary = summarize(records)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return records


def summarize(records):
    import statistics as st

    def dist(values):
        values = sorted(values)
        if not values:
            return {}
        return {
            "mean": round(st.mean(values), 2),
            "median": st.median(values),
            "p10": values[int(0.10 * (len(values) - 1))],
            "p90": values[int(0.90 * (len(values) - 1))],
            "p99": values[int(0.99 * (len(values) - 1))],
            "max": values[-1],
        }

    goals = [r["total_goals"] for r in records]
    buckets = {}
    for g in goals:
        if g <= 1: k = "0-1"
        elif g <= 3: k = "2-3"
        elif g <= 5: k = "4-5"
        elif g <= 7: k = "6-7"
        elif g <= 9: k = "8-9"
        else: k = "10+"
        buckets[k] = buckets.get(k, 0) + 1
    extremes = [r for r in records if r["total_goals"] >= 10]
    home_wins = sum(1 for r in records if r["goals_h"] > r["goals_a"])
    draws = sum(1 for r in records if r["goals_h"] == r["goals_a"])
    return {
        "matches": len(records),
        "goals_per_match": dist(goals),
        "goal_buckets": buckets,
        "extreme_10plus_freq": round(len(extremes) / max(1, len(records)), 4),
        "extreme_examples": [
            {"idx": r["idx"], "seed": r["seed"], "home": r["home"], "away": r["away"],
             "score": f"{r['goals_h']}-{r['goals_a']}", "shots": r["shots_h"] + r["shots_a"]}
            for r in sorted(extremes, key=lambda r: -r["total_goals"])[:10]],
        "shots_per_match": dist([r["shots_h"] + r["shots_a"] for r in records]),
        "on_target_pct": round(100 * sum(r["onT_h"] + r["onT_a"] for r in records)
                               / max(1, sum(r["shots_h"] + r["shots_a"] for r in records)), 1),
        "conversion_pct_of_shots": round(100 * sum(goals)
                                         / max(1, sum(r["shots_h"] + r["shots_a"] for r in records)), 1),
        "xg_per_match": dist([r["xg_h"] + r["xg_a"] for r in records]),
        "possession_home_mean": round(st.mean([r["poss_h"] for r in records]), 1) if records else 0,
        "pass_completion_pct": round(100 * sum(r["passes_comp_h"] + r["passes_comp_a"] for r in records)
                                     / max(1, sum(r["passes_h"] + r["passes_a"] for r in records)), 1),
        "fouls_per_match": dist([r["fouls"] for r in records]),
        "yellows_per_match": dist([r["yellows"] for r in records]),
        "reds_per_match": dist([r["reds"] for r in records]),
        "corners_per_match": dist([r["corners"] for r in records]),
        "saves_per_match": dist([r["saves"] for r in records]),
        "home_win_pct": round(100 * home_wins / max(1, len(records)), 1),
        "draw_pct": round(100 * draws / max(1, len(records)), 1),
        "avg_seconds_per_match": round(st.mean([r["seconds"] for r in records]), 1) if records else 0,
    }


# ---------------------------------------------------------------------------
# Attribute experiments (mirror squads, one boosted attribute)
# ---------------------------------------------------------------------------

BOOSTS = {
    "finishing": ("finishing", 15, ("FWD", "MID")),
    "pace": ("pace", 15, None),
    "passing": ("passing", 15, None),
    "dribbling": ("dribbling", 15, ("MID", "FWD")),
    "tackling": ("tackling", 15, ("DEF", "MID")),
    "strength": ("strength", 15, None),
    "goalkeeping": ("gk_reflexes", 15, ("GK",)),
    "stamina": ("stamina", 15, None),
}


def _run_boost(spec):
    import random as _random

    import manager_mode_career_3 as mm
    from spatial_engine import SpatialMatch

    squad = mm.real_squads["Premier League"]["Chelsea"]
    match = SpatialMatch(squad, squad, "Boost FC", "Base FC",
                         rng=_random.Random(spec["seed"]), duration_minutes=25)
    match._kickoff("home", delay=0.25)
    attr, delta, groups = BOOSTS[spec["boost"]]
    if spec.get("control"):
        pass  # control arm: no boost applied
    elif spec["boost"] == "goalkeeping":
        for a in match.teams["home"].on_pitch():
            if a.slot == "GK":
                for key in ("gk_reflexes", "reactions", "gk_positioning", "positioning"):
                    a.attrs[key] = min(99.0, float(a.attrs.get(key, 70)) + delta)
    elif groups:
        for a in match.teams["home"].on_pitch():
            if a.group in groups:
                a.attrs[attr] = min(99.0, float(a.attrs.get(attr, 70)) + delta)
    else:
        for a in match.teams["home"].on_pitch():
            a.attrs[attr] = min(99.0, float(a.attrs.get(attr, 70)) + delta)
    guard = 0
    while not match.done and guard < 60000:
        match.step()
        guard += 1
    hs, as_ = match.teams["home"].stats, match.teams["away"].stats
    pstats = match.player_stats()
    home_pstats = [s for (side, _n), s in pstats.items() if side == "home"]
    away_pstats = [s for (side, _n), s in pstats.items() if side == "away"]
    return {
        "boost": "control" if spec.get("control") else spec["boost"], "seed": spec["seed"],
        "goals_h": match.teams["home"].goals, "goals_a": match.teams["away"].goals,
        "shots_h": hs["shots"], "shots_a": as_["shots"],
        "xg_h": round(hs["xg"], 2), "xg_a": round(as_["xg"], 2),
        "passes_h": hs["passes_att"], "passes_comp_h": hs["passes_comp"],
        "passes_a": as_["passes_att"], "passes_comp_a": as_["passes_comp"],
        "dribbles_h": sum(s["dribbles_succ"] for s in home_pstats),
        "dribbles_a": sum(s["dribbles_succ"] for s in away_pstats),
        "tackles_h": hs["tackles_won"], "tackles_a": as_["tackles_won"],
        "saves_h": hs["saves"], "saves_a": as_["saves"],
        "distance_h": round(sum(s["distance"] for s in home_pstats)),
        "distance_a": round(sum(s["distance"] for s in away_pstats)),
    }


def run_attrs(workers: int = 10, per_boost: int = 6):
    specs = []
    seed = 5000
    # Control: boost=None acts as no-op via a zero-delta synthetic entry.
    for boost in list(BOOSTS) + ["control"]:
        for _ in range(per_boost):
            specs.append({"boost": boost if boost != "control" else "pace",
                          "seed": seed, "control": boost == "control"})
            seed += 1

    out_dir = ROOT / "validation"
    out_dir.mkdir(exist_ok=True)
    with Pool(workers) as pool:
        records = list(pool.imap_unordered(_run_boost, specs))
    (out_dir / "attribute_experiments.json").write_text(
        json.dumps(records, indent=1), encoding="utf-8")
    _print_attribute_summary(records)
    return records


def _run_boost_control(spec):
    import random as _random

    import manager_mode_career_3 as mm
    from spatial_engine import SpatialMatch

    squad = mm.real_squads["Premier League"]["Chelsea"]
    match = SpatialMatch(squad, squad, "Boost FC", "Base FC",
                         rng=_random.Random(spec["seed"]), duration_minutes=25)
    match._kickoff("home", delay=0.25)
    guard = 0
    while not match.done and guard < 60000:
        match.step()
        guard += 1
    hs, as_ = match.teams["home"].stats, match.teams["away"].stats
    pstats = match.player_stats()
    home_pstats = [s for (side, _n), s in pstats.items() if side == "home"]
    away_pstats = [s for (side, _n), s in pstats.items() if side == "away"]
    return {
        "boost": "control", "seed": spec["seed"],
        "goals_h": match.teams["home"].goals, "goals_a": match.teams["away"].goals,
        "shots_h": hs["shots"], "shots_a": as_["shots"],
        "xg_h": round(hs["xg"], 2), "xg_a": round(as_["xg"], 2),
        "passes_h": hs["passes_att"], "passes_comp_h": hs["passes_comp"],
        "passes_a": as_["passes_att"], "passes_comp_a": as_["passes_comp"],
        "dribbles_h": sum(s["dribbles_succ"] for s in home_pstats),
        "dribbles_a": sum(s["dribbles_succ"] for s in away_pstats),
        "tackles_h": hs["tackles_won"], "tackles_a": as_["tackles_won"],
        "saves_h": hs["saves"], "saves_a": as_["saves"],
        "distance_h": round(sum(s["distance"] for s in home_pstats)),
        "distance_a": round(sum(s["distance"] for s in away_pstats)),
    }


def _print_attribute_summary(records):
    from collections import defaultdict

    import statistics as st

    by_boost = defaultdict(list)
    for r in records:
        by_boost[r["boost"]].append(r)
    print("ATTRIBUTE EXPERIMENTS (25-min mirror games, boosted home vs base away)")
    for boost, recs in sorted(by_boost.items()):
        def avg(key):
            return round(st.mean([r[key] for r in recs]), 2)
        gd = round(st.mean([r["goals_h"] - r["goals_a"] for r in recs]), 2)
        print(f"  {boost:12s} n={len(recs)} goals {avg('goals_h')}v{avg('goals_a')} (diff {gd:+.2f}) "
              f"shots {avg('shots_h')}v{avg('shots_a')} xG {avg('xg_h')}v{avg('xg_a')} "
              f"passComp {avg('passes_comp_h')}v{avg('passes_comp_a')} dribbles {avg('dribbles_h')}v{avg('dribbles_a')} "
              f"tackles {avg('tackles_h')}v{avg('tackles_a')} saves {avg('saves_h')}v{avg('saves_a')} "
              f"dist {avg('distance_h')}v{avg('distance_a')}")


# ---------------------------------------------------------------------------
# Tactical experiments
# ---------------------------------------------------------------------------

PAIRS = [("HighPress", "LowBlock"), ("Possession", "Direct"),
         ("Counter", "Controlled"), ("Wide", "Narrow")]


def _run_tactical(spec):
    import random as _random

    import manager_mode_career_3 as mm
    from spatial_engine import TacticsConfig, simulate_match_spatial

    squad = mm.real_squads["Premier League"]["Chelsea"]
    home_name, away_name = spec["home_label"], spec["away_label"]
    result = simulate_match_spatial(
        squad, squad, home_name, away_name,
        home_tactics=TacticsConfig(**ARCHETYPES[spec["home_label"]]),
        away_tactics=TacticsConfig(**ARCHETYPES[spec["away_label"]]),
        rng=_random.Random(spec["seed"]), duration_minutes=25)
    hs, as_ = result.stats["home"], result.stats["away"]
    return {
        "pair": spec["pair"], "home_label": spec["home_label"], "away_label": spec["away_label"],
        "seed": spec["seed"], "goals_h": result.home_goals, "goals_a": result.away_goals,
        "shots_h": hs["shots"], "shots_a": as_["shots"],
        "xg_h": round(hs["xg"], 2), "xg_a": round(as_["xg"], 2),
        "poss_h": hs["possession"],
        "passes_h": hs["passes_att"], "passes_comp_h": hs["passes_comp"],
        "passes_a": as_["passes_att"], "passes_comp_a": as_["passes_comp"],
        "fouls_h": hs["fouls"], "fouls_a": as_["fouls"],
        "tackles_h": hs["tackles_won"], "tackles_a": as_["tackles_won"],
    }


def run_tactics(workers: int = 10, per_pair: int = 6):
    specs = []
    seed = 9000
    for a_label, b_label in PAIRS:
        for i in range(per_pair):
            if i % 2 == 0:
                hl, al = a_label, b_label
            else:
                hl, al = b_label, a_label
            specs.append({"pair": f"{a_label} vs {b_label}", "home_label": hl,
                          "away_label": al, "seed": seed})
            seed += 1
    out_dir = ROOT / "validation"
    out_dir.mkdir(exist_ok=True)
    with Pool(workers) as pool:
        records = list(pool.imap_unordered(_run_tactical, specs))
    (out_dir / "tactical_experiments.json").write_text(
        json.dumps(records, indent=1), encoding="utf-8")
    from collections import defaultdict

    import statistics as st

    print("TACTICAL EXPERIMENTS (25-min mirror games, sides swapped)")
    agg = defaultdict(lambda: defaultdict(list))
    for r in records:
        for label, prefix in ((r["home_label"], "h"), (r["away_label"], "a")):
            opp = (r["away_label"], r["home_label"])[prefix == "h"]
            agg[label]["gf"].append(r[f"goals_{prefix}"])
            agg[label]["ga"].append(r[f"goals_{'a' if prefix == 'h' else 'h'}"])
            agg[label]["shots_f"].append(r[f"shots_{prefix}"])
            agg[label]["shots_a"].append(r[f"shots_{'a' if prefix == 'h' else 'h'}"])
            agg[label]["xg_f"].append(r[f"xg_{prefix}"])
            agg[label]["xg_a"].append(r[f"xg_{'a' if prefix == 'h' else 'h'}"])
            agg[label]["passes"].append(r[f"passes_{prefix}"])
            agg[label]["comp"].append(r[f"passes_comp_{prefix}"])
            agg[label]["fouls"].append(r[f"fouls_{prefix}"])
            agg[label]["tackles"].append(r[f"tackles_{prefix}"])
            agg[label]["poss"].append(r["poss_h"] if prefix == "h" else 100 - r["poss_h"])
    for label in sorted(agg):
        d = agg[label]
        def avg(k):
            return round(st.mean(d[k]), 2)
        print(f"  {label:12s} goals {avg('gf')}v{avg('ga')} shots {avg('shots_f')}v{avg('shots_a')} "
              f"xG {avg('xg_f')}v{avg('xg_a')} poss {avg('poss')}% passes {avg('passes')} "
              f"({round(100*sum(d['comp'])/max(1,sum(d['passes'])))}%) fouls {avg('fouls')} tackles {avg('tackles')}")
    return records


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "batch"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 600
    if mode in ("batch", "all"):
        run_batch(n)
    if mode in ("attrs", "all"):
        run_attrs()
    if mode in ("tactics", "all"):
        run_tactics()
