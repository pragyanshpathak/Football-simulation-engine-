"""Non-blocking adapters around football.py and manager_mode_career_3.py for Textual."""

from __future__ import annotations

import asyncio
import copy
import datetime as dt
import hashlib
import inspect
import io
import json
import os
import random
import re
from contextlib import redirect_stdout
from typing import Any

import football as fb
import manager_mode_career_3 as mm
from stadium import stadiums as st
from stadium.stadium_components import Lighting, Roof, Scoreboard, Stand

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


# ---------------------------------------------------------------------------
# Player Career Helpers
# ---------------------------------------------------------------------------

def list_player_saves() -> list[dict[str, Any]]:
    saves: list[dict[str, Any]] = []
    for fname in sorted(os.listdir()):
        if not fname.endswith(".json") or fname.endswith("_career_log.json"):
            continue
        try:
            with open(fname, "r", encoding="utf-8") as f:
                data = json.load(f)
            if "player1" in data and "player2" in data:
                meta = data.get("meta", {})
                saves.append({
                    "filename": fname,
                    "p1": meta.get("player1_name", data["player1"].get("name", "?")),
                    "age1": meta.get("age1", data["player1"].get("age", "?")),
                    "p2": meta.get("player2_name", data["player2"].get("name", "?")),
                    "age2": meta.get("age2", data["player2"].get("age", "?")),
                    "saved_on": meta.get("saved_on", "?"),
                })
        except Exception:
            continue
    return saves


def save_player_career(player1: fb.Player, player2: fb.Player, log1: list, log2: list, filename: str) -> str:
    if not filename.endswith(".json"):
        filename += ".json"
    if os.path.exists(filename):
        backup_name = filename.replace(".json", "_backup.json")
        os.replace(filename, backup_name)
    data = {
        "meta": {
            "saved_on": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "player1_name": player1.name,
            "player2_name": player2.name,
            "age1": player1.age,
            "age2": player2.age,
            "filename": filename,
        },
        "player1": player1.__dict__,
        "player2": player2.__dict__,
        "log1": log1,
        "log2": log2,
    }
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return filename


def load_player_career(filename: str) -> tuple[fb.Player, fb.Player, list, list, str]:
    with open(filename, "r", encoding="utf-8") as f:
        data = json.load(f)
    p1 = fb.Player(data["player1"]["name"])
    p1.__dict__.update(data["player1"])
    p2 = fb.Player(data["player2"]["name"])
    p2.__dict__.update(data["player2"])
    return p1, p2, data.get("log1", []), data.get("log2", []), filename


def player_overall(player: fb.Player) -> int:
    return round(
        (player.pace + player.dribbling + player.shooting + player.passing + player.defense + player.skill) / 6
    )


def simulate_player_season_step(
    player: fb.Player,
    training_choice: str,
    accept_transfer_fn=None,
) -> dict[str, Any]:
    """Run one player season without blocking on stdin/time.sleep and return structured events."""
    events: list[str] = []
    season_number = player.age - 15
    events.append(f"[bold cyan]Season {season_number}[/] — {player.name} ({player.position}, {player.club})")

    # Random showcase match (no delay_print sleep)
    opponent = random.choice(fb.clubs)
    importance = random.choices(["Friendly", "League", "Cup", "Derby", "Final"], weights=[1, 4, 2, 2, 1], k=1)[0]
    opp_goals = random.randint(0, 4)
    base_chance = (player.skill + player.shooting + player.pace + player.dribbling) / 400
    if player.position == "Forward":
        base_chance *= 1.3
    elif player.position == "Midfielder":
        base_chance *= 1.1
    elif player.position == "Defender":
        base_chance *= 0.6
    if importance == "Final":
        base_chance *= 1.2
    elif importance == "Friendly":
        base_chance *= 0.9

    p_goals = sum(1 for _ in range(random.randint(3, 6)) if random.random() < base_chance)
    assist_chance = (player.passing + player.skill) / 300
    p_assists = sum(1 for _ in range(random.randint(1, 4)) if random.random() < assist_chance)
    res = "Win" if p_goals > opp_goals else ("Loss" if p_goals < opp_goals else "Draw")
    player.matches += 1
    player.goals += p_goals
    player.assists += p_assists
    if p_goals >= 3:
        player.fame += 3
        player.skill += 1
    elif p_goals >= 2:
        player.fame += 2
    elif p_goals > 0:
        player.fame += 1
    if p_assists >= 2:
        player.skill += 1
    if importance == "Final" and res == "Win":
        player.fame += 5
        player.skill += 2
    elif importance == "Derby" and res == "Win":
        player.fame += 2
    if res == "Win":
        player.skill += 1
    events.append(f"Showcase Match vs {opponent} ({importance}): {p_goals}-{opp_goals} ({res})")

    # Training focus
    skill_gain, fame_gain = player.improve_stats(training_choice)
    focus_label = "Technical" if training_choice == "1" else ("Public Image" if training_choice == "2" else "Balanced")
    events.append(f"Training ({focus_label}): Skill +{skill_gain}, Fame +{fame_gain}")

    # Injury
    injured, loss = player.suffer_injury()
    if injured:
        events.append(f"[red]Injury:[/] lost {loss} skill points.")

    # Transfer offer
    offer = player.check_for_transfer()
    if offer and accept_transfer_fn and accept_transfer_fn(player, offer):
        player.club = offer
        events.append(f"[green]Transferred[/] to {offer}!")
    elif offer:
        events.append(f"Declined transfer offer from {offer}.")

    # Season matches
    matches, goals, assists = player.simulate_match()
    events.append(f"Season Tally: {matches} matches, {goals} goals, {assists} assists")

    if goals > 0 and not player.milestones["first_goal"]:
        player.milestones["first_goal"] = True
        player.achievements.append(f"First goal scored at age {player.age}")
        events.append(f"[yellow]Milestone:[/] First professional goal!")
    if assists > 0 and not player.milestones["first_assist"]:
        player.milestones["first_assist"] = True
        player.achievements.append(f"First assist made at age {player.age}")
        events.append(f"[yellow]Milestone:[/] First professional assist!")

    # Trophy chance (capture stdout from delay_print only? Avoid sleep by using fast logic)
    buf = io.StringIO()
    orig_sleep = fb.time.sleep
    fb.time.sleep = lambda *_a, **_kw: None
    try:
        with redirect_stdout(buf):
            trophy = player.attempt_trophy_win(goals, assists)
    finally:
        fb.time.sleep = orig_sleep
    if trophy:
        events.append(f"[bold yellow]Trophy Won:[/] {trophy}!")

    # Drama event
    if random.random() < 0.25:
        drama = random.choice(fb.drama_events)
        fame_change = random.randint(-4, 6)
        skill_change = random.choice([0, -2, 1])
        player.fame += fame_change
        player.skill += skill_change
        events.append(f"Drama: {drama} (Skill {skill_change:+}, Fame {fame_change:+})")

    player.update_ratings()
    player.age += 1
    return {"events": events, "trophy": trophy, "goals": goals, "assists": assists, "matches": matches}


def run_head_to_head_nonblocking(player1: fb.Player, player2: fb.Player) -> dict[str, Any]:
    p1_goals = random.randint(0, max(1, player1.skill // 20))
    p2_goals = random.randint(0, max(1, player2.skill // 20))
    p1_assists = random.randint(0, max(1, player1.skill // 25))
    p2_assists = random.randint(0, max(1, player2.skill // 25))
    if p1_goals > p2_goals:
        verdict = f"{player1.name} wins the showdown!"
        player1.fame += 2
        player1.skill += 1
    elif p2_goals > p1_goals:
        verdict = f"{player2.name} wins the showdown!"
        player2.fame += 2
        player2.skill += 1
    else:
        verdict = "It's a draw! Respect earned."
        player1.fame += 1
        player2.fame += 1
    return {
        "p1_goals": p1_goals,
        "p2_goals": p2_goals,
        "p1_assists": p1_assists,
        "p2_assists": p2_assists,
        "verdict": verdict,
    }


# ---------------------------------------------------------------------------
# Manager Career 3.0 Helpers
# ---------------------------------------------------------------------------

def reset_manager_world() -> None:
    mm.real_squads.clear()
    mm.real_squads.update(copy.deepcopy(mm.ORIGINAL_REAL_SQUADS))
    mm.initialize_all_squads_potential()
    mm.initialize_contracts_for_all_teams()


def get_available_countries() -> list[str]:
    available_leagues = set(mm.real_squads.keys())
    return [c for c, ls in mm.country_to_leagues.items() if any(x in available_leagues for x in ls)]


def get_leagues_for_country(country: str) -> list[str]:
    return [x for x in mm.country_to_leagues.get(country, []) if x in mm.real_squads]


def get_starting_budget(league: str, team: str) -> int:
    return int(mm.effective_team_budget(league, team))


def create_new_manager_career(league: str, managed_team: str) -> dict[str, Any]:
    reset_manager_world()
    budget = get_starting_budget(league, managed_team)
    squad = mm.real_squads[league][managed_team]
    for player in squad:
        player.setdefault("potential", mm.generate_player_potential(player))
    mm.initialize_formation(squad, "4-3-3", user_control=False)
    career_state = mm._career_new_state(league, managed_team)
    return {
        "managed_team": managed_team,
        "budget": budget,
        "league": league,
        "season_data": None,
        "formation": "4-3-3",
        "career_state": career_state,
    }


def list_manager_saves() -> list[dict[str, Any]]:
    save_dir = mm.get_default_save_dir()
    try:
        if not os.path.exists(save_dir):
            return []
        filenames = sorted(os.listdir(save_dir))
    except OSError:
        return []
    entries: list[dict[str, Any]] = []
    for fname in filenames:
        if not fname.endswith(".json"):
            continue
        path = os.path.join(save_dir, fname)
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            meta = data.get("metadata", {})
            entries.append({
                "filename": fname,
                "club": data.get("managed_team", "?"),
                "league": data.get("league", "?"),
                "budget": data.get("budget", 0),
                "timestamp": meta.get("timestamp", "Unknown"),
                "note": meta.get("user_note", ""),
            })
        except Exception:
            entries.append({
                "filename": fname,
                "club": "Corrupted",
                "league": "-",
                "budget": 0,
                "timestamp": "-",
                "note": "",
            })
    return entries


def load_manager_save_file(filename: str) -> dict[str, Any]:
    save_dir = mm.get_default_save_dir()
    save_path = os.path.join(save_dir, filename)
    with open(save_path, "r", encoding="utf-8") as f:
        save_data = json.load(f)
    if not mm._verify_save_integrity(save_data):
        raise ValueError("Save failed its integrity check (tampered or corrupt) — not loaded.")
    if "real_squads" in save_data:
        mm.real_squads.clear()
        mm.real_squads.update(save_data["real_squads"])
    if "youth_academies" in save_data:
        mm.youth_academies.clear()
        mm.youth_academies.update(save_data["youth_academies"])
    if "team_scouts" in save_data:
        mm.team_scouts.clear()
        mm.team_scouts.update(save_data["team_scouts"])
    mm.free_agents.clear()
    mm.free_agents.extend(save_data.get("free_agents", []))
    mm.youth_players.clear()
    if isinstance(save_data.get("youth_players"), dict):
        mm.youth_players.update(save_data["youth_players"])
    else:
        for academy_key, academy_data in mm.youth_academies.items():
            if isinstance(academy_data, dict):
                mm.youth_players[academy_key] = academy_data.setdefault("players", [])
    mm.initialize_contracts_for_all_teams()
    if not save_data.get("career_state"):
        save_data["career_state"] = mm._career_new_state(save_data["league"], save_data["managed_team"])
    save_data.setdefault("formation", "4-3-3")
    return save_data


def save_manager_save_file(payload: dict[str, Any], save_name: str | None, user_note: str = "") -> str:
    save_dir = mm.get_default_save_dir()
    os.makedirs(save_dir, exist_ok=True)
    if not save_name:
        save_name = f"save_{dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    elif not save_name.endswith(".json"):
        save_name += ".json"
    save_path = os.path.join(save_dir, save_name)
    if os.path.exists(save_path):
        os.replace(save_path, save_path + ".bak")
    data = dict(payload)
    data["real_squads"] = mm.real_squads
    data["youth_academies"] = mm.youth_academies
    data["team_scouts"] = mm.team_scouts
    data["free_agents"] = mm.free_agents
    data["youth_players"] = mm.youth_players
    data["metadata"] = {
        "timestamp": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "game_version": mm.GAME_VERSION,
        "user_note": user_note,
    }
    copy_for_hash = dict(data)
    copy_for_hash.pop("integrity_hash", None)
    data["integrity_hash"] = hashlib.sha256(json.dumps(copy_for_hash, sort_keys=True).encode("utf-8")).hexdigest()
    with open(save_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)
    return save_path


def run_detailed_match_structured(home: str, away: str, choice_handler=None,
                                  is_final: bool = False, managed_team: str | None = None,
                                  on_event=None, engine: str = "classic",
                                  home_formation: str = "4-3-3", away_formation: str = "4-3-3",
                                  on_snapshot=None, pace_fn=None, tactics_poll=None):
    """Run a detailed match engine; return DetailedMatchResult.

    ``engine="classic"`` is the minute-based probabilistic engine;
    ``engine="spatial"`` is the tick-based 2D simulation (see
    ``spatial_engine.py``) which additionally streams per-tick snapshots
    via ``on_snapshot`` and can be paced in real time via ``pace_fn``
    (returns a speed multiplier, 0 = hold) for live viewing.
    ``choice_handler(event)`` may be sync or async and returns the
    1-based option index (or None).
    """
    from match_engine import find_squad, simulate_match_detailed

    def bridge(event):
        if choice_handler is None:
            return None
        result = choice_handler(event)
        if inspect.isawaitable(result):
            return asyncio.run(result)
        return result

    home_squad = find_squad(mm.real_squads, home)
    away_squad = find_squad(mm.real_squads, away)
    if engine == "spatial":
        from spatial_engine import simulate_match_spatial

        return simulate_match_spatial(
            home_squad, away_squad, home, away,
            home_formation=home_formation, away_formation=away_formation,
            managed_team=managed_team or home,
            choice_callback=bridge if choice_handler is not None else None,
            decision_templates=mm.MATCH_EVENT_CHOICES,
            on_event=on_event, on_snapshot=on_snapshot, pace_fn=pace_fn,
            tactics_poll=tactics_poll,
        )
    return simulate_match_detailed(
        home_squad, away_squad,
        home, away, home_formation=home_formation, away_formation=away_formation,
        managed_team=managed_team or home,
        choice_callback=bridge if choice_handler is not None else None,
        decision_templates=mm.MATCH_EVENT_CHOICES,
        on_event=on_event,
        is_final=is_final,
    )


def run_detailed_match_nonblocking(home: str, away: str, is_final: bool = False,
                                   managed_team: str | None = None) -> tuple[int, int, list[str]]:
    """Backward-compatible wrapper: (home_goals, away_goals, commentary_lines)."""
    result = run_detailed_match_structured(home, away, None, is_final, managed_team)
    return int(result.home_goals), int(result.away_goals), result.lines


def run_detailed_match_with_choices(home: str, away: str, choice_handler=None,
                                    is_final: bool = False,
                                    managed_team: str | None = None) -> tuple[int, int, list[str]]:
    """Backward-compatible wrapper letting decision events call choice_handler(event)."""
    result = run_detailed_match_structured(home, away, choice_handler, is_final, managed_team)
    return int(result.home_goals), int(result.away_goals), result.lines


def finish_detailed_fixture(state: dict[str, Any], fixture: dict[str, Any], hg: int, ag: int, lines: list[str]) -> dict[str, Any]:
    """Record a detailed match result into the career state (table, cup/UCL, history)."""
    if fixture.get("knockout") and hg == ag:
        if random.random() < 0.5:
            hg += 1
        else:
            ag += 1
        lines.append(f"After Extra Time / Penalties: {fixture['home']} {hg} - {ag} {fixture['away']}")
    fixture["home_goals"], fixture["away_goals"] = hg, ag
    fixture["status"] = "played"
    fixture["played_at"] = state["current_date"]
    mm._career_update_table(state, fixture)
    if fixture["competition"] == "UEFA Champions League":
        mm._career_advance_ucl(state)
    state["match_history"].append({
        "date": state["current_date"],
        "competition": fixture["competition"],
        "home": fixture["home"],
        "away": fixture["away"],
        "score": f"{hg}-{ag}",
    })
    if fixture["competition"] == "Domestic Cup":
        mm._career_advance_cup_round(state)
    return {"hg": hg, "ag": ag, "lines": lines}


def career_step_day(state: dict[str, Any], quiet: bool = False) -> dict[str, Any]:
    """Advance calendar by 1 day, simulating AI fixtures and returning any managed fixture due today."""
    cur = dt.date.fromisoformat(state["current_date"])
    state["current_date"] = (cur + dt.timedelta(days=1)).isoformat()
    today = state["current_date"]
    todays = [f for f in state["fixtures"] if f["date"] == today and f["status"] == "scheduled"]
    managed = [f for f in todays if state["managed_team"] in (f["home"], f["away"])]
    ai_results: list[str] = []
    for f in todays:
        if f in managed:
            continue
        mm._career_sim_fixture(state, f, detailed=False)
        ai_results.append(f"[{f['competition']}] {f['home']} {f['home_goals']} - {f['away_goals']} {f['away']}")
    if not managed:
        if today not in state["processed_days"]:
            state["processed_days"].append(today)
    events: list[str] = []
    recovered = mm.process_injury_recovery(state)
    events.extend(recovered)
    event = None
    if not quiet and not managed:
        event = mm.roll_career_event(state)
        injury = mm.roll_random_injury(state)
        if injury:
            events.append(injury)
    return {"date": today, "managed_fixtures": managed, "ai_results": ai_results,
            "events": events, "event": event}


def career_resolve_fixture(state: dict[str, Any], fixture: dict[str, Any], detailed: bool = False) -> dict[str, Any]:
    if fixture.get("status") == "played":
        return {"hg": fixture["home_goals"], "ag": fixture["away_goals"], "lines": []}
    lines: list[str] = []
    if detailed:
        hg, ag, lines = run_detailed_match_nonblocking(fixture["home"], fixture["away"])
        return finish_detailed_fixture(state, fixture, hg, ag, lines)
    else:
        mm._career_sim_fixture(state, fixture, detailed=False)
        hg, ag = int(fixture["home_goals"]), int(fixture["away_goals"])
        lines.append(f"Simulated Result ({fixture['competition']}): {fixture['home']} {hg} - {ag} {fixture['away']}")
    return {"hg": hg, "ag": ag, "lines": lines}


def check_and_rollover_season(career_data: dict[str, Any]) -> list[str] | None:
    state = career_data["career_state"]
    if not all(f["status"] == "played" for f in state["fixtures"]):
        return None
    managed_team = career_data["managed_team"]
    league = career_data["league"]
    updates = mm.grow_all_clubs(league, managed_team)
    ai_transfers = mm.simulate_ai_transfers(league, managed_team, quiet=True)
    ordered_before = sorted(state["table"].items(),
                            key=lambda kv: (-kv[1]["Pts"], -(kv[1]["GF"] - kv[1]["GA"]), -kv[1]["GF"]))
    final_pos = next((i for i, (c, _s) in enumerate(ordered_before, 1)
                      if c == managed_team), len(ordered_before) or 1)
    wage_bill = mm.squad_wage_bill_m(mm.real_squads.get(league, {}).get(managed_team, []))
    career_data["budget"] = mm.seasonal_budget(
        career_data.get("budget", 0), final_pos, len(ordered_before), wage_bill)
    new_state = mm._archive_finished_season(
        state, mm._career_new_state(league, managed_team, state["season_year"] + 1))
    career_data["career_state"] = new_state
    return ([strip_ansi(u) for u in updates]
            + [f"AI transfer market: {len(ai_transfers)} club moves completed"]
            + [f"New season budget: ${career_data['budget']:.2f}M "
               f"(finished {final_pos}, incl. prize money minus wages)"]
            + [f"New season started: {new_state['season_label']}"])


def get_ordered_standings(table: dict[str, dict[str, Any]]) -> list[tuple[int, str, dict[str, Any]]]:
    ordered = sorted(
        table.items(),
        key=lambda kv: (-kv[1]["Pts"], -(kv[1]["GF"] - kv[1]["GA"]), -kv[1]["GF"], kv[0]),
    )
    return [(pos, club, stats) for pos, (club, stats) in enumerate(ordered, 1)]


def build_transfer_market_pool(managed_team: str) -> list[dict[str, Any]]:
    pool: list[dict[str, Any]] = []
    for league_name_iter, teams_in_league in mm.real_squads.items():
        for team, players_list in teams_in_league.items():
            if team == managed_team:
                continue
            for p in players_list:
                p.setdefault("age", random.randint(19, 28))
                p.setdefault("potential", mm.generate_player_potential(p))
                pool.append({
                    "name": p["name"],
                    "position": p["position"],
                    "rating": p["rating"],
                    "age": p["age"],
                    "potential": p["potential"],
                    "team": team,
                    "league": league_name_iter,
                    "value": mm.calculate_player_value(p),
                    "_ref": p,
                })
    pool.sort(key=lambda x: x["rating"], reverse=True)
    return pool


def attempt_buy_player(
    squad: list[dict[str, Any]],
    budget: float,
    managed_team: str,
    target: dict[str, Any],
    offer_millions: float,
    years: int,
    weekly_wage: int,
    agent_fee_pct: float = 0.0,
    sell_on_pct: float = 0.0,
    release_clause_m: float = 0.0,
    payment_structure: str = "upfront",
    pre_accepted: bool = False,
) -> tuple[bool, float, str]:
    # pre_accepted: the negotiation modal already rolled club + personal
    # acceptance; skip re-rolling here (budget/minimum checks still run).
    base_value = target["value"]
    offer_dollars = offer_millions * 1_000_000
    agent_fee_m = round(offer_millions * max(0.0, agent_fee_pct) / 100.0, 2)
    cash_now = offer_millions + agent_fee_m
    if cash_now > budget:
        return False, budget, f"Insufficient budget (${budget:.2f}M available; ${cash_now:.2f}M needed incl. agent fee)."
    if offer_dollars < base_value * 0.7:
        return False, budget, f"Offer too low! Minimum ~${(base_value * 0.7)/1e6:.2f}M expected."

    if not pre_accepted:
        acceptance = (offer_dollars / max(1, base_value)) * 100
        if random.random() * 100 >= acceptance:
            counter = max(base_value * 0.9, offer_dollars * 1.1)
            return False, budget, f"{target['team']} rejected ${offer_millions:.2f}M (asking ~${counter/1e6:.2f}M)."

        # Contract check
        expected_wage = mm.estimate_weekly_wage(target)
        ratio = weekly_wage / max(1, expected_wage)
        wage_prob = 0.15 if ratio < 0.70 else (0.45 if ratio < 0.85 else (0.72 if ratio < 1.0 else min(0.98, 0.85 + (ratio - 1.0) * 0.15)))
        if random.random() > wage_prob:
            return False, budget, f"{target['name']} rejected personal terms (${weekly_wage:,}/wk; expected ~${expected_wage:,}/wk)."

    incoming = {
        "name": target["name"],
        "position": target["position"],
        "rating": target["rating"],
        "age": target["age"],
        "potential": target["potential"],
        "contract_years": years,
        "weekly_wage": weekly_wage,
        "contract_club": managed_team,
        "contract_status": "Active",
        "agent_fee_pct": round(max(0.0, agent_fee_pct), 2),
        "sell_on_pct": round(max(0.0, sell_on_pct), 2),
        "release_clause_m": round(max(0.0, release_clause_m), 2),
        "payment_structure": payment_structure,
        "agent_fee_usd": round(agent_fee_m * 1_000_000, 2),
        "transfer_fee_m": round(offer_millions, 2),
        "signed_on": dt.date.today().isoformat(),
    }
    squad.append(incoming)
    orig_team = target["team"]
    orig_league = target["league"]
    mm.real_squads[orig_league][orig_team] = [
        p for p in mm.real_squads[orig_league][orig_team] if p["name"] != target["name"]
    ]
    new_budget = round(budget - cash_now, 2)
    structure_txt = "upfront" if payment_structure == "upfront" else "3-year instalments"
    sell_on_txt = f", {sell_on_pct:.0f}% sell-on" if sell_on_pct else ""
    clause_txt = f", ${release_clause_m:.2f}M release clause" if release_clause_m else ""
    return True, new_budget, (
        f"Signed {target['name']} from {orig_team} for ${offer_millions:.2f}M ({years}y @ ${weekly_wage:,}/wk, "
        f"{structure_txt}{sell_on_txt}{clause_txt})!"
    )


def sell_squad_player(
    squad: list[dict[str, Any]],
    budget: float,
    managed_team: str,
    league: str,
    player_name: str,
) -> tuple[bool, float, str]:
    idx = next((i for i, p in enumerate(squad) if p["name"] == player_name), None)
    if idx is None:
        return False, budget, "Player not found in squad."
    if len(squad) <= 11:
        return False, budget, "Cannot sell below 11 squad players."
    sold = squad.pop(idx)
    fee = mm.calculate_player_value(sold) * random.uniform(0.85, 1.15)
    others = [t for t in mm.real_squads[league].keys() if t != managed_team]
    buyer = random.choice(others) if others else managed_team
    if buyer != managed_team:
        mm.real_squads[league][buyer].append(sold)
    new_budget = round(budget + fee / 1_000_000, 2)
    return True, new_budget, f"Sold {sold['name']} to {buyer} for ${fee/1e6:.2f}M!"


def capture_stadium_visual(team: str) -> str:
    buf = io.StringIO()
    with redirect_stdout(buf):
        st.display_stadium_visual(team)
    return strip_ansi(buf.getvalue())


def ensure_stadium_components(team: str) -> list[Any]:
    stadium = st.get_or_create_stadium(team)
    if "components" not in stadium:
        stadium["components"] = [
            Stand("Main Stand", level=int(stadium.get("level", 1)), capacity=int(stadium.get("capacity", 10000)), shape=str(stadium.get("stand_shape", "Bowl"))),
            Roof("Main Roof", level=int(stadium.get("roof", 1)), style="Standard"),
            Lighting("Floodlights", level=int(stadium.get("lighting", 1)), brightness="High"),
            Scoreboard("Big Screen", level=int(stadium.get("screens", 1)), size="Large"),
        ]
    return stadium["components"]
