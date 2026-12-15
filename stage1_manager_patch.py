# === STAGE 1 PATCH FOR manager_mode_contract_management_v1.py ===
# 1. Add these imports at the top of manager_mode_contract_management_v1.py:
import datetime as dt_module

try:
    from stadiums import view_stadium
except ImportError:
    def view_stadium(managed_team, budget):
        print(f"\n{Colors.YELLOW}Stadium module not installed; budget unchanged (${budget}M).{Colors.RESET}")
        return budget

from career_calendar import (
    format_full_date,
    get_fixtures_on_date,
    get_managed_fixture_on_date,
    get_next_managed_fixture,
    get_next_matchday_date,
    get_team_position,
    init_calendar_state,
    migrate_calendar_state,
    open_calendar_view,
    parse_iso_date,
    process_ai_fixtures_on_date,
    record_fixture_result,
    display_standings_table,
    display_fixture_history,
)

# 2. Add these helper functions right above manager_mode():
def advance_career_days(calendar_state, days=1):
    """Central date engine: step day-by-day and process scheduled AI fixtures."""
    days = max(1, int(days))
    for _ in range(days):
        cur_dt = parse_iso_date(calendar_state["current_date"]) + dt_module.timedelta(days=1)
        calendar_state["current_date"] = cur_dt.isoformat()
        process_ai_fixtures_on_date(
            calendar_state,
            calendar_state["current_date"],
            get_team_strength,
            quiet=True,
        )


def _display_match_preview_card(fixture):
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'═' * 64}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.YELLOW}  {fixture['competition'].upper()} — MATCHDAY {fixture['matchday']}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.WHITE}  {fixture['home'].upper()} vs {fixture['away'].upper()}{Colors.RESET}")
    print(f"  Date:    {format_full_date(parse_iso_date(fixture['date']))}")
    print(f"  Venue:   {fixture['venue']}")
    print(f"  Kickoff: {fixture['kickoff']}")
    print(f"{Colors.BOLD}{Colors.CYAN}{'═' * 64}{Colors.RESET}")


def handle_matchday(calendar_state):
    """Date-gated matchday: only plays/simulates when career date matches fixture date."""
    cur_iso = calendar_state["current_date"]
    fixture = get_managed_fixture_on_date(calendar_state, cur_iso)

    if not fixture:
        nxt = get_next_managed_fixture(calendar_state, include_today=False)
        print(f"\n{Colors.YELLOW}No match scheduled for your club today ({format_full_date(parse_iso_date(cur_iso))}).{Colors.RESET}")
        if nxt:
            print(f"Next scheduled match: {nxt['home']} vs {nxt['away']} on {format_full_date(parse_iso_date(nxt['date']))} ({nxt['kickoff']}).")
        else:
            print("All scheduled fixtures for this season have been completed.")
        input("Press Enter to continue...")
        return

    if fixture["status"] == "completed":
        print(f"\n{Colors.GREEN}Today's match ({fixture['home']} {fixture['home_goals']} - {fixture['away_goals']} {fixture['away']}) is already completed.{Colors.RESET}")
        input("Press Enter to continue...")
        return

    while True:
        _display_match_preview_card(fixture)
        print("[1] Play Match (Detailed)")
        print("[2] Simulate Match")
        print("[3] View Match Preview & Standings")
        print("[0] Back")
        act = input("Select: ").strip()

        if act == "3":
            display_match_squads(fixture["home"], fixture["away"])
            display_standings_table(calendar_state, highlight_team=calendar_state.get("managed_team"))
            input("Press Enter to continue...")
        elif act in ("1", "2"):
            if act == "1":
                hg, ag = simulate_detailed_match(fixture["home"], fixture["away"])
                mode = "played"
            else:
                h_str = get_team_strength(fixture["home"]) * 1.15
                a_str = get_team_strength(fixture["away"])
                diff = (h_str - a_str) / 85.0
                hg = max(0, min(5, int(round(random.gauss(1.35 + diff * 1.4, 0.95)))))
                ag = max(0, min(4, int(round(random.gauss(1.10 - diff * 1.4, 0.90)))))
                print(f"\n{Colors.BRIGHT_GREEN}Final Score: {fixture['home']} {hg} - {ag} {fixture['away']}{Colors.RESET}")
                mode = "simulated"

            record_fixture_result(calendar_state, fixture, hg, ag, played_mode=mode)

            print(f"\n{Colors.BOLD}{Colors.CYAN}Other Results on {cur_iso}:{Colors.RESET}")
            process_ai_fixtures_on_date(calendar_state, cur_iso, get_team_strength, quiet=False)
            display_standings_table(calendar_state, highlight_team=calendar_state.get("managed_team"))
            input("Press Enter to continue...")
            return
        elif act == "0":
            return
        else:
            print(f"{Colors.RED}Invalid choice.{Colors.RESET}")
