"""Loader for the restored authentic player attributes.

Reads ``game_data/players_fc27.csv`` (generated from the original
``players.csv`` by ``tools/build_player_attributes.py``) and resolves
attributes for a ``real_squads`` player dict by normalized (name, team),
falling back to a unique name-only match. Returns typed values.
"""

from __future__ import annotations

import csv
import functools
import unicodedata
from pathlib import Path

_DATA_FILE = Path(__file__).with_name("players_fc27.csv")

_INT_COLUMNS = [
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
    "overall_rating", "skill_moves", "weak_foot", "player_id",
]


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(text.lower().replace(".", " ").replace("-", " ").split())


def _typed(row: dict) -> dict:
    out = {}
    for col, value in row.items():
        if col in _INT_COLUMNS:
            try:
                out[col] = int(value)
            except (TypeError, ValueError):
                out[col] = None
        elif col == "playstyles":
            out[col] = [s.strip() for s in (value or "").split(",") if s.strip()]
        else:
            out[col] = value
    return out


@functools.lru_cache(maxsize=1)
def _index() -> tuple[dict, dict]:
    by_name_team: dict[tuple[str, str], dict] = {}
    by_name: dict[str, list[dict]] = {}
    if not _DATA_FILE.exists():
        return by_name_team, by_name
    with open(_DATA_FILE, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            typed = _typed(row)
            by_name_team[(normalize(typed.get("name", "")), normalize(typed.get("team", "")))] = typed
            by_name.setdefault(normalize(typed.get("name", "")), []).append(typed)
    return by_name_team, by_name


def attrs_for(player: dict, team: str | None = None) -> dict | None:
    """Authentic attributes for a real_squads player dict, or None."""
    if not player:
        return None
    name_key = normalize(player.get("name", ""))
    if not name_key:
        return None
    by_name_team, by_name = _index()
    if team:
        rec = by_name_team.get((name_key, normalize(team)))
        if rec is not None:
            return rec
    candidates = by_name.get(name_key) or []
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        try:
            want = int(player.get("rating") or 0)
        except (TypeError, ValueError):
            want = 0
        return min(candidates, key=lambda c: abs(int(c.get("overall_rating") or 0) - want))
    return None


def coverage() -> int:
    by_name_team, _by_name = _index()
    return len(by_name_team)
