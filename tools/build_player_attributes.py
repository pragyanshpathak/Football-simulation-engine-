"""Regenerate game_data/players_fc27.csv from the original players.csv.

Usage: python tools/build_player_attributes.py [path-to-players.csv]
(default: ~/Downloads/players.csv)

Matches men's CSV rows to real_squads players by normalized (name, club)
and writes the authentic attribute set keyed by the canonical
real_squads identity. Re-running is idempotent.
"""

from __future__ import annotations

import csv
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

ATTRIBUTE_COLUMNS = [
    "pace", "shooting", "passing", "dribbling", "defending", "physicality",
    "attacking_crossing", "attacking_finishing", "attacking_heading_accuracy",
    "attacking_short_passing", "attacking_volleys",
    "skill_dribbling", "skill_curve", "skill_fk_accuracy",
    "skill_long_passing", "skill_ball_control",
    "movement_acceleration", "movement_sprint_speed", "movement_agility",
    "movement_reactions", "movement_balance",
    "power_shot_power", "power_jumping", "power_stamina", "power_strength",
    "power_long_shots",
    "mentality_aggression", "mentality_interceptions", "mentality_positioning",
    "mentality_vision", "mentality_penalties", "mentality_composure",
    "defending_awareness", "defending_standing_tackle",
    "defending_sliding_tackle",
    "goalkeeping_diving", "goalkeeping_handling", "goalkeeping_kicking",
    "goalkeeping_positioning", "goalkeeping_reflexes",
]
OUTPUT_COLUMNS = [
    "player_id", "name", "common_name", "team", "league", "club",
    "position", "alternate_positions", "overall_rating",
    "preferred_foot", "skill_moves", "weak_foot", "playstyles", "nationality",
] + ATTRIBUTE_COLUMNS


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(text.lower().replace(".", " ").replace("-", " ").split())


def main(source: str) -> int:
    import manager_mode_career_3 as mm

    # Index real_squads players by every name form the CSV might use.
    by_name_club: dict[tuple[str, str], dict] = {}
    by_name: dict[str, list[dict]] = defaultdict(list)
    for league, teams in mm.real_squads.items():
        for team, players in teams.items():
            for p in players:
                rec = {"name": p.get("name", ""), "team": team, "league": league,
                       "rating": p.get("rating")}
                by_name_club[(normalize(p.get("name", "")), normalize(team))] = rec
                by_name[normalize(p.get("name", ""))].append(rec)

    with open(source, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r.get("gender") == "Men's Football"]

    out_rows = []
    unmatched = []
    for r in rows:
        full_name = f"{r.get('first_name', '')} {r.get('last_name', '')}".strip()
        keys = [normalize(full_name), normalize(r.get("common_name", ""))]
        club_key = normalize(r.get("club", ""))
        rec = None
        for key in keys:
            if key and (key, club_key) in by_name_club:
                rec = by_name_club[(key, club_key)]
                break
        if rec is None:
            for key in keys:
                cands = by_name.get(key) or []
                if len(cands) == 1:
                    rec = cands[0]
                    break
                if len(cands) > 1:
                    # Disambiguate duplicates by closest overall rating.
                    try:
                        want = int(r.get("overall_rating") or 0)
                    except ValueError:
                        want = 0
                    rec = min(cands, key=lambda c: abs(int(c.get("rating") or 0) - want))
                    break
        if rec is None:
            unmatched.append(full_name)
            continue
        out = {col: r.get(col, "") for col in OUTPUT_COLUMNS}
        out["name"] = rec["name"]
        out["team"] = rec["team"]
        out["league"] = rec["league"]
        out_rows.append(out)

    out_path = ROOT / "game_data" / "players_fc27.csv"
    # Stable order for reproducible diffs.
    out_rows.sort(key=lambda r: (r["league"], r["team"], r["name"]))
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        writer.writerows(out_rows)
    print(f"wrote {len(out_rows)} rows to {out_path}")
    print(f"unmatched men's rows: {len(unmatched)}")
    for name in unmatched[:10]:
        print("  unmatched:", name)
    return 0


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else str(Path.home() / "Downloads" / "players.csv")
    raise SystemExit(main(src))
