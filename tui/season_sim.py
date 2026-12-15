"""Season simulation: finish the whole season in one go and report a full summary.

Used by the TUI dashboard's Simulate Season button. Fixtures are
played with the quick mode of the new match engine (Poisson scorelines
sampled from ``match_engine.predict_match`` xG lambdas, via
``mm._career_sim_fixture``), so season outcomes are statistically
consistent with detailed matches.
"""

from __future__ import annotations

from typing import Any, Callable

import manager_mode_career_3 as mm
from match_engine import pick_scorers

from .helpers import strip_ansi


def _competition_summary(state: dict[str, Any], competition: str, limit: int = 5) -> list[str]:
    """Best-effort summary of a competition's fixtures so far."""
    fixtures = [f for f in state["fixtures"] if f["competition"] == competition and f["status"] == "played"]
    lines: list[str] = []
    if not fixtures:
        return lines
    # Most recent matches, newest first.
    recent = sorted(fixtures, key=lambda f: f["date"], reverse=True)[:limit]
    lines.append(f"  {competition} - {len(fixtures)} matches played:")
    for f in recent:
        lines.append(f"    {f['date']}  {f['home']} {f['home_goals']} - {f['away_goals']} {f['away']}")
    return lines


def simulate_full_season(career_data: dict[str, Any], progress: Callable[[str], None] | None = None) -> dict[str, Any]:
    """Simulate every remaining fixture, apply growth and roll into the next season.

    Returns a summary dict with the old/new season states, table snapshots,
    player-growth messages, and per-competition result lines.
    """
    state = career_data["career_state"]
    managed = state["managed_team"]
    league = state["league"]

    # Snapshot the table before simulating so placements/results can be compared.
    table_before = {club: dict(stats) for club, stats in state["table"].items()}

    # Simulate every remaining fixture, in date order. Knockout rounds append new
    # fixtures as earlier rounds finish, so sweep until nothing scheduled is left.
    # Track the managed club's fixtures as they are played (the summary's
    # results must be built after simulating, not snapshotted before).
    simulated = 0
    managed_fixtures: list[dict[str, Any]] = []
    for _sweep in range(20):
        pending = [f for f in state["fixtures"] if f["status"] == "scheduled"]
        if not pending:
            break
        pending.sort(key=lambda f: f["date"])
        for fixture in pending:
            if fixture["status"] != "scheduled":
                continue
            mm._career_sim_fixture(state, fixture, detailed=False)
            simulated += 1
            if managed in (fixture["home"], fixture["away"]) and fixture["status"] == "played":
                managed_fixtures.append(fixture)
            if progress and simulated % 50 == 0:
                progress(f"Simulated {simulated} fixtures...")
    # Move the calendar to the end of the last played fixture.
    played_dates = [f["date"] for f in state["fixtures"] if f["status"] == "played"]
    if played_dates:
        state["current_date"] = max(played_dates)

    # Competition results.
    comp_lines: list[str] = []
    comp_lines.extend(_competition_summary(state, league))
    comp_lines.extend(_competition_summary(state, "UEFA Champions League"))
    comp_lines.extend(_competition_summary(state, "Domestic Cup"))
    cup_winners = state.get("cup_winners", {}) or {}
    if cup_winners.get("Domestic Cup"):
        comp_lines.append(f"  🏆 Domestic Cup winner: {cup_winners['Domestic Cup']}")
    if state.get("ucl_champion"):
        comp_lines.append(f"  🏆 Champions League winner: {state['ucl_champion']}")

    # Managed club's results from this simulation, with scorers attributed
    # from the starting XI (quick sims produce scorelines, not scorer names).
    managed_squad = mm.real_squads.get(league, {}).get(managed, [])
    managed_results_detailed: list[dict[str, Any]] = []
    for f in managed_fixtures:
        if f["home"] == managed:
            gf, ga, opponent = f["home_goals"], f["away_goals"], f["away"]
        else:
            gf, ga, opponent = f["away_goals"], f["home_goals"], f["home"]
        result_letter = "W" if gf > ga else "D" if gf == ga else "L"
        managed_results_detailed.append({
            "result": result_letter,
            "score_for": gf,
            "score_against": ga,
            "opponent": opponent,
            "competition": f["competition"],
            "scorers": pick_scorers(managed_squad, gf or 0),
        })
    managed_results = []
    for d in managed_results_detailed:
        line = (f"{d['result']} {managed} {d['score_for']}-{d['score_against']} "
                f"{d['opponent']} ({d['competition']})")
        if d["scorers"]:
            scorer_text = ", ".join(
                s["name"] + " " + str(s["minute"]) + "'" for s in d["scorers"])
            line += f" — ⚽ {scorer_text}"
        managed_results.append(line)

    # Final standings + placements.
    ordered = sorted(state["table"].items(), key=lambda kv: (-kv[1]["Pts"], -(kv[1]["GF"] - kv[1]["GA"]), -kv[1]["GF"]))
    final_pos = next((pos for pos, (club, _) in enumerate(ordered, 1) if club == managed), len(ordered))
    prev_pos = None
    if table_before:
        before_order = sorted(table_before.items(), key=lambda kv: (-kv[1]["Pts"], -(kv[1]["GF"] - kv[1]["GA"]), -kv[1]["GF"]))
        prev_pos = next((pos for pos, (club, _) in enumerate(before_order, 1) if club == managed), None)
    table_lines = [f"  [{pos:>2}] {club:<26} {s['Pts']:>3} pts  ({s['W']}W {s['D']}D {s['L']}L)" for pos, (club, s) in enumerate(ordered, 1)]

    # Player growth for the whole football world; only the managed club's
    # development lines are shown in the summary.
    updates = mm.grow_all_clubs(league, managed)
    growth_lines = [strip_ansi(u) for u in updates]
    ai_transfers = mm.simulate_ai_transfers(league, managed, quiet=True)
    growth_lines += [f"Transfer market: {len(ai_transfers)} AI club moves completed"]

    # Roll the budget into next season (prize by position minus wages),
    # then start the next season (archiving this season's fixtures).
    wage_bill = mm.squad_wage_bill_m(mm.real_squads.get(league, {}).get(managed, []))
    career_data["budget"] = mm.seasonal_budget(
        career_data.get("budget", 0), final_pos, len(ordered), wage_bill)
    new_state = mm._archive_finished_season(
        state, mm._career_new_state(league, managed, state["season_year"] + 1))
    career_data["career_state"] = new_state
    new_ordered = sorted(new_state["table"].items(), key=lambda kv: (-kv[1]["Pts"], -(kv[1]["GF"] - kv[1]["GA"]), -kv[1]["GF"]))
    new_pos = next((pos for pos, (club, _) in enumerate(new_ordered, 1) if club == managed), len(new_ordered))

    return {
        "simulated": simulated,
        "managed_team": managed,
        "managed_results": managed_results[-8:],
        "managed_results_detailed": managed_results_detailed,
        "final_row": dict(state["table"].get(managed, {})),
        "competition_lines": comp_lines,
        "table_lines": table_lines,
        "final_position": final_pos,
        "previous_position": prev_pos,
        "growth_lines": growth_lines,
        "new_season": new_state["season_label"],
        "new_budget": career_data.get("budget"),
        "new_fixture_count": len(new_state["fixtures"]),
        "new_position_estimate": new_pos,
        "cup_winners": cup_winners,
        "ucl_champion": state.get("ucl_champion"),
        "final_table": ordered,
    }
