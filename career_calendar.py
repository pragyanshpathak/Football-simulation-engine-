import datetime
import random
from colors import Colors


MONTH_NAMES = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
]


def parse_iso_date(date_str):
    return datetime.date.fromisoformat(date_str)


def format_full_date(date_obj):
    return f"{date_obj.strftime('%A')}, {date_obj.day} {MONTH_NAMES[date_obj.month]} {date_obj.year}"


def format_season_label(start_year):
    return f"{start_year}/{str(start_year + 1)[-2:]}"


def get_default_start_date(season_start_year=2026):
    # Season begins in August so matchday scheduling starts cleanly on Saturday, 15 August
    return datetime.date(season_start_year, 8, 15)


def create_empty_standing(team):
    return {
        "team": team,
        "played": 0,
        "W": 0,
        "D": 0,
        "L": 0,
        "GF": 0,
        "GA": 0,
        "pts": 0,
        "form": [],
    }


def sort_standings(standings_dict):
    return sorted(
        standings_dict.items(),
        key=lambda item: (
            -item[1]["pts"],
            -(item[1]["GF"] - item[1]["GA"]),
            -item[1]["GF"],
            item[0],
        ),
    )


def get_team_position(standings_dict, team):
    ordered = sort_standings(standings_dict)
    for idx, (t_name, _) in enumerate(ordered, 1):
        if t_name == team:
            return idx
    return None


def _stadium_for_team(team):
    return f"{team} Stadium"


def generate_round_robin_fixtures(teams, league_name, season_start_year=2026, start_date=None):
    """
    Generate a double round-robin schedule (home & away) with unique fixture IDs,
    no same-day double-bookings per club, and spaced matchdays across the season.
    """
    club_list = list(teams)
    if len(club_list) < 2:
        return []

    if len(club_list) % 2 == 1:
        club_list.append("__BYE__")

    n = len(club_list)
    half_rounds = n - 1
    total_rounds = half_rounds * 2
    rotation = club_list[:]

    base_start = start_date if isinstance(start_date, datetime.date) else get_default_start_date(season_start_year)
    current_slot_date = base_start
    kickoff_slots = ["15:00", "17:30", "14:00", "20:00"]

    fixtures = []
    fixture_counter = 1

    for r_idx in range(total_rounds):
        if r_idx > 0:
            gap_days = 7
            if current_slot_date.month == 12 and current_slot_date.day >= 22:
                gap_days = 10
            current_slot_date = current_slot_date + datetime.timedelta(days=gap_days)

        used_clubs_today = set()
        round_pairings = []

        for i in range(n // 2):
            t1 = rotation[i]
            t2 = rotation[n - 1 - i]
            if t1 == "__BYE__" or t2 == "__BYE__":
                continue
            if r_idx < half_rounds:
                home, away = (t1, t2) if (r_idx + i) % 2 == 0 else (t2, t1)
            else:
                home, away = (t2, t1) if ((r_idx - half_rounds) + i) % 2 == 0 else (t1, t2)
            round_pairings.append((home, away))

        for p_idx, (home, away) in enumerate(round_pairings):
            match_date = current_slot_date
            if home in used_clubs_today or away in used_clubs_today:
                match_date = current_slot_date + datetime.timedelta(days=1)
            used_clubs_today.add(home)
            used_clubs_today.add(away)

            fixtures.append({
                "id": f"PL-{season_start_year}-{fixture_counter:03d}",
                "competition": league_name,
                "matchday": r_idx + 1,
                "date": match_date.isoformat(),
                "kickoff": kickoff_slots[(r_idx + p_idx) % len(kickoff_slots)],
                "home": home,
                "away": away,
                "venue": _stadium_for_team(home),
                "status": "scheduled",
                "home_goals": None,
                "away_goals": None,
                "played_mode": None,
            })
            fixture_counter += 1

        rotation = [rotation[0]] + [rotation[-1]] + rotation[1:-1]

    fixtures.sort(key=lambda f: (f["date"], f["kickoff"], f["id"]))
    return fixtures


def init_calendar_state(teams, league_name, managed_team, season_start_year=2026):
    start_dt = get_default_start_date(season_start_year)
    fixtures = generate_round_robin_fixtures(teams, league_name, season_start_year, start_dt)
    standings = {team: create_empty_standing(team) for team in teams}
    return {
        "current_date": start_dt.isoformat(),
        "season_start_year": season_start_year,
        "season": format_season_label(season_start_year),
        "league": league_name,
        "managed_team": managed_team,
        "fixtures": fixtures,
        "standings": standings,
        "match_history": [],
        "processed_fixture_ids": [],
    }


def migrate_calendar_state(save_data, teams, league_name, managed_team):
    """Ensure older saves or partial state migrate cleanly without losing data."""
    cal = save_data.get("calendar_state")
    if isinstance(cal, dict) and cal.get("fixtures") and cal.get("standings"):
        cal.setdefault("season_start_year", 2026)
        cal.setdefault("season", format_season_label(cal["season_start_year"]))
        cal.setdefault("league", league_name)
        cal.setdefault("managed_team", managed_team)
        cal.setdefault("match_history", [])
        cal.setdefault("processed_fixture_ids", [])
        for t in teams:
            cal["standings"].setdefault(t, create_empty_standing(t))
        return cal

    cal = init_calendar_state(teams, league_name, managed_team, season_start_year=2026)
    legacy_season = save_data.get("season_data") or {}
    legacy_table = legacy_season.get("table") or {}
    if legacy_table:
        for team, stats in legacy_table.items():
            if team in cal["standings"]:
                w = int(stats.get("W", 0))
                d = int(stats.get("D", 0))
                l = int(stats.get("L", 0))
                cal["standings"][team] = {
                    "team": team,
                    "played": w + d + l,
                    "W": w,
                    "D": d,
                    "L": l,
                    "GF": int(stats.get("GF", 0)),
                    "GA": int(stats.get("GA", 0)),
                    "pts": int(stats.get("pts", 0)),
                    "form": list(stats.get("form", []))[-5:],
                }
    return cal


def get_fixtures_on_date(calendar_state, iso_date_str):
    return [f for f in calendar_state.get("fixtures", []) if f["date"] == iso_date_str]


def get_managed_fixture_on_date(calendar_state, iso_date_str):
    team = calendar_state.get("managed_team")
    for f in get_fixtures_on_date(calendar_state, iso_date_str):
        if team in (f["home"], f["away"]):
            return f
    return None


def get_next_managed_fixture(calendar_state, include_today=True):
    team = calendar_state.get("managed_team")
    cur = calendar_state["current_date"]
    for f in calendar_state.get("fixtures", []):
        if f["status"] == "completed":
            continue
        if team not in (f["home"], f["away"]):
            continue
        if include_today and f["date"] >= cur:
            return f
        if not include_today and f["date"] > cur:
            return f
    return None


def get_next_matchday_date(calendar_state):
    cur = calendar_state["current_date"]
    upcoming_dates = sorted({
        f["date"] for f in calendar_state.get("fixtures", [])
        if f["status"] == "scheduled" and f["date"] > cur
    })
    return upcoming_dates[0] if upcoming_dates else None


def record_fixture_result(calendar_state, fixture, home_goals, away_goals, played_mode="sim"):
    """Idempotently record a fixture result and update standings & history once."""
    fid = fixture["id"]
    processed = calendar_state.setdefault("processed_fixture_ids", [])
    if fid in processed or fixture.get("status") == "completed":
        return False

    home_goals = max(0, int(home_goals))
    away_goals = max(0, int(away_goals))
    fixture["home_goals"] = home_goals
    fixture["away_goals"] = away_goals
    fixture["status"] = "completed"
    fixture["played_mode"] = played_mode
    processed.append(fid)

    standings = calendar_state["standings"]
    home = fixture["home"]
    away = fixture["away"]
    standings.setdefault(home, create_empty_standing(home))
    standings.setdefault(away, create_empty_standing(away))

    h_row = standings[home]
    a_row = standings[away]
    h_row["played"] += 1
    a_row["played"] += 1
    h_row["GF"] += home_goals
    h_row["GA"] += away_goals
    a_row["GF"] += away_goals
    a_row["GA"] += home_goals

    if home_goals > away_goals:
        h_row["pts"] += 3
        h_row["W"] += 1
        a_row["L"] += 1
        h_res, a_res = "W", "L"
    elif away_goals > home_goals:
        a_row["pts"] += 3
        a_row["W"] += 1
        h_row["L"] += 1
        h_res, a_res = "L", "W"
    else:
        h_row["pts"] += 1
        a_row["pts"] += 1
        h_row["D"] += 1
        a_row["D"] += 1
        h_res, a_res = "D", "D"

    h_row["form"] = (h_row["form"] + [h_res])[-5:]
    a_row["form"] = (a_row["form"] + [a_res])[-5:]

    calendar_state.setdefault("match_history", []).append({
        "id": fid,
        "date": fixture["date"],
        "competition": fixture["competition"],
        "matchday": fixture["matchday"],
        "home": home,
        "away": away,
        "home_goals": home_goals,
        "away_goals": away_goals,
        "venue": fixture["venue"],
        "mode": played_mode,
    })
    return True


def quick_sim_scores(home, away, strength_fn):
    h_str = float(strength_fn(home)) * 1.15
    a_str = float(strength_fn(away))
    diff = (h_str - a_str) / 85.0
    h_goals = max(0, min(5, int(round(random.gauss(1.35 + diff * 1.4, 0.95)))))
    a_goals = max(0, min(4, int(round(random.gauss(1.10 - diff * 1.4, 0.90)))))
    return h_goals, a_goals


def process_ai_fixtures_on_date(calendar_state, iso_date_str, strength_fn, quiet=False):
    managed_team = calendar_state.get("managed_team")
    completed_now = []
    for f in get_fixtures_on_date(calendar_state, iso_date_str):
        if f["status"] != "scheduled":
            continue
        if managed_team in (f["home"], f["away"]):
            continue
        hg, ag = quick_sim_scores(f["home"], f["away"], strength_fn)
        if record_fixture_result(calendar_state, f, hg, ag, played_mode="ai_sim"):
            completed_now.append(f)
            if not quiet:
                print(f"  {Colors.WHITE}{f['home']} {hg} - {ag} {f['away']}{Colors.RESET} ({f['competition']})")
    return completed_now


def display_standings_table(calendar_state, highlight_team=None):
    standings = calendar_state.get("standings", {})
    if not standings:
        print(f"{Colors.YELLOW}No standings available yet.{Colors.RESET}")
        return

    print(f"\n{Colors.BOLD}{Colors.CYAN}{'═' * 86}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.YELLOW}  {calendar_state.get('league', 'League')} — Standings ({calendar_state.get('season', '')}){Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}{'═' * 86}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.WHITE}{'Pos':>3}  {'Club':<24} {'P':>3} {'W':>3} {'D':>3} {'L':>3} {'GF':>3} {'GA':>3} {'GD':>4} {'Pts':>4}  {'Form':<5}{Colors.RESET}")
    print(f"{Colors.CYAN}{'-' * 86}{Colors.RESET}")

    for pos, (team, row) in enumerate(sort_standings(standings), 1):
        gd = row["GF"] - row["GA"]
        form_plain = "".join(row.get("form", [])[-5:]).ljust(5)
        colored_form = "".join(
            f"{Colors.GREEN}W{Colors.RESET}" if ch == "W"
            else f"{Colors.YELLOW}D{Colors.RESET}" if ch == "D"
            else f"{Colors.RED}L{Colors.RESET}"
            for ch in row.get("form", [])[-5:]
        )
        pad = len(colored_form) - len(form_plain.strip())
        club_label = f"{Colors.BRIGHT_GREEN}> {team}{Colors.RESET}" if team == highlight_team else f"{Colors.WHITE}{team}{Colors.RESET}"
        club_pad = (len(Colors.BRIGHT_GREEN) + len(Colors.RESET) + 2) if team == highlight_team else (len(Colors.WHITE) + len(Colors.RESET))
        print(
            f"{pos:>3}  {club_label:<{24 + club_pad}} "
            f"{row['played']:>3} {row['W']:>3} {row['D']:>3} {row['L']:>3} "
            f"{row['GF']:>3} {row['GA']:>3} {gd:>+4} {row['pts']:>4}  {colored_form:<{5 + pad}}"
        )


def display_fixture_history(calendar_state, team_only=False):
    team = calendar_state.get("managed_team")
    fixtures = calendar_state.get("fixtures", [])
    filtered = [
        f for f in fixtures
        if not team_only or team in (f["home"], f["away"])
    ]
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'═' * 86}{Colors.RESET}")
    title = f"Fixtures & Results — {team}" if team_only else f"All Fixtures — {calendar_state.get('league', 'League')}"
    print(f"{Colors.BOLD}{Colors.YELLOW}  {title}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}{'═' * 86}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.WHITE}{'Date':<12} {'MD':>3}  {'Home':<20} {'Result':<9} {'Away':<20} {'Status':<10}{Colors.RESET}")
    print(f"{Colors.CYAN}{'-' * 86}{Colors.RESET}")

    for f in filtered:
        if f["status"] == "completed":
            res = f"{f['home_goals']} - {f['away_goals']}"
            st = f"{Colors.GREEN}Played{Colors.RESET}"
            st_extra = len(Colors.GREEN) + len(Colors.RESET)
        else:
            res = f["kickoff"]
            st = f"{Colors.YELLOW}Scheduled{Colors.RESET}"
            st_extra = len(Colors.YELLOW) + len(Colors.RESET)
        print(f"{f['date']:<12} {f['matchday']:>3}  {f['home']:<20} {res:^9} {f['away']:<20} {st:<{10 + st_extra}}")


def _print_month_grid(calendar_state, year, month):
    cur_date = parse_iso_date(calendar_state["current_date"])
    team = calendar_state.get("managed_team")
    match_days = {}
    for f in calendar_state.get("fixtures", []):
        d = parse_iso_date(f["date"])
        if d.year == year and d.month == month:
            has_managed = team in (f["home"], f["away"])
            match_days[d.day] = "M" if has_managed else "m"

    print(f"\n{Colors.BOLD}{Colors.CYAN}  {MONTH_NAMES[month]} {year}{Colors.RESET}  ({Colors.BRIGHT_GREEN}[XX]{Colors.RESET} Today | {Colors.YELLOW}XX*{Colors.RESET} Your Match | {Colors.WHITE}XX.{Colors.RESET} League Match)")
    print(f"{Colors.CYAN}  Mon   Tue   Wed   Thu   Fri   Sat   Sun{Colors.RESET}")

    first_weekday = datetime.date(year, month, 1).weekday()
    if month == 12:
        days_in_month = 31
    else:
        days_in_month = (datetime.date(year, month + 1, 1) - datetime.timedelta(days=1)).day

    row_cells = ["      "] * first_weekday
    for day in range(1, days_in_month + 1):
        is_today = (cur_date.year == year and cur_date.month == month and cur_date.day == day)
        marker = match_days.get(day)
        suffix = "*" if marker == "M" else ("." if marker == "m" else " ")
        label = f"{day:2d}{suffix}"
        if is_today:
            cell = f"{Colors.BRIGHT_GREEN}[{label}]{Colors.RESET} "
        elif marker == "M":
            cell = f" {Colors.YELLOW}{label}{Colors.RESET}  "
        elif marker == "m":
            cell = f" {Colors.WHITE}{label}{Colors.RESET}  "
        else:
            cell = f" {Colors.BRIGHT_BLACK}{label}{Colors.RESET}  "
        row_cells.append(cell)
        if len(row_cells) == 7:
            print("".join(row_cells))
            row_cells = []
    if row_cells:
        print("".join(row_cells))


def _print_selected_date_details(calendar_state, target_date):
    iso_str = target_date.isoformat()
    team = calendar_state.get("managed_team")
    day_fixtures = get_fixtures_on_date(calendar_state, iso_str)

    print(f"\n{Colors.BOLD}{Colors.CYAN}  Selected Date: {format_full_date(target_date)}{Colors.RESET}")
    if not day_fixtures:
        print(f"  {Colors.BRIGHT_BLACK}• Training & Recovery Session (No fixtures scheduled){Colors.RESET}")
        return

    for f in day_fixtures:
        is_yours = team in (f["home"], f["away"])
        opp = f["away"] if f["home"] == team else f["home"]
        side = "HOME" if f["home"] == team else "AWAY"
        if f["status"] == "completed":
            score_txt = f" — Final: {f['home']} {f['home_goals']} - {f['away_goals']} {f['away']}"
        else:
            score_txt = f" — Kickoff {f['kickoff']} @ {f['venue']}"

        if is_yours:
            print(f"  {Colors.BRIGHT_GREEN}★ [{f['competition']}] ({side} vs {opp}){score_txt}{Colors.RESET}")
        else:
            print(f"  {Colors.WHITE}• [{f['competition']}] {f['home']} vs {f['away']}{score_txt}{Colors.RESET}")


def open_calendar_view(calendar_state, on_advance_day):
    cur = parse_iso_date(calendar_state["current_date"])
    view_year, view_month = cur.year, cur.month
    selected_date = cur

    while True:
        cur = parse_iso_date(calendar_state["current_date"])
        print(f"\n{Colors.BOLD}{Colors.CYAN}{'═' * 76}{Colors.RESET}")
        print(f"{Colors.BOLD}{Colors.YELLOW}  CAREER CALENDAR — Current Date: {format_full_date(cur)}{Colors.RESET}")
        print(f"{Colors.BOLD}{Colors.CYAN}{'═' * 76}{Colors.RESET}")

        _print_month_grid(calendar_state, view_year, view_month)
        _print_selected_date_details(calendar_state, selected_date)

        print(f"\n{Colors.BOLD}{Colors.CYAN}  Upcoming 7-Day Agenda:{Colors.RESET}")
        agenda_count = 0
        for offset in range(7):
            d = cur + datetime.timedelta(days=offset)
            for f in get_fixtures_on_date(calendar_state, d.isoformat()):
                agenda_count += 1
                tag = "YOUR MATCH" if calendar_state.get("managed_team") in (f["home"], f["away"]) else "League"
                print(f"    {d.isoformat()} ({f['kickoff']}) [{tag}] {f['home']} vs {f['away']} ({f['status']})")
        if agenda_count == 0:
            print(f"    No matches scheduled in the next 7 days.")

        print(f"\n{Colors.CYAN}{'-' * 76}{Colors.RESET}")
        print("[1] Prev Month   [2] Next Month     [3] Jump to Today   [4] Pick Date")
        print("[5] Advance 1 Day  [6] Next Matchday  [7] Fixture List  [0] Back")
        choice = input("Select: ").strip()

        if choice == "1":
            if view_month == 1:
                view_month, view_year = 12, view_year - 1
            else:
                view_month -= 1
            selected_date = datetime.date(view_year, view_month, 1)
        elif choice == "2":
            if view_month == 12:
                view_month, view_year = 1, view_year + 1
            else:
                view_month += 1
            selected_date = datetime.date(view_year, view_month, 1)
        elif choice == "3":
            view_year, view_month = cur.year, cur.month
            selected_date = cur
        elif choice == "4":
            raw = input("Enter date (YYYY-MM-DD): ").strip()
            try:
                selected_date = parse_iso_date(raw)
                view_year, view_month = selected_date.year, selected_date.month
            except ValueError:
                print(f"{Colors.RED}Invalid date format. Use YYYY-MM-DD.{Colors.RESET}")
        elif choice == "5":
            on_advance_day(1)
            cur = parse_iso_date(calendar_state["current_date"])
            view_year, view_month, selected_date = cur.year, cur.month, cur
        elif choice == "6":
            nxt_md = get_next_matchday_date(calendar_state)
            if not nxt_md:
                print(f"{Colors.YELLOW}No upcoming scheduled matchdays remaining this season.{Colors.RESET}")
            else:
                days_needed = (parse_iso_date(nxt_md) - cur).days
                if days_needed > 0:
                    on_advance_day(days_needed)
                cur = parse_iso_date(calendar_state["current_date"])
                view_year, view_month, selected_date = cur.year, cur.month, cur
        elif choice == "7":
            display_fixture_history(calendar_state, team_only=False)
            input("Press Enter to continue...")
        elif choice == "0":
            return
        else:
            print(f"{Colors.RED}Invalid option.{Colors.RESET}")
