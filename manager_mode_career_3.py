#  =================== GAME STILL IN DEVELOPMENT =======================
GAME_VERSION = "3.0.0"  # Game version for save metadata

import random
from real_squads import real_squads
import time
import json
import os
from datetime import datetime
import copy # Added for deep copy functionality
import string
from colors import Colors
from stadiums import view_stadium
import hashlib



      # Country to leagues mapping for league selection
country_to_leagues = {
    'England': [
        'Premier League', 'EFL Championship', 'EFL League One', 'EFL League Two', "FA Women's Super League", 'Barclays WSL', 'FA Women\'s Championship',
    ],
    'Spain': [
        'LALIGA EA SPORTS', 'LALIGA HYPERMOTION', 'Liga F', 'Primera División', 'Primera Federación',
    ],
    'Italy': [
        'Serie A', 'Serie BKT', 'Serie C', 'Calcio A Femminile', 'Serie A Femminile',
    ],
    'Germany': [
        'Bundesliga', 'Bundesliga 2', '2. Bundesliga', '3. Liga', 'Frauen-Bundesliga', 'Ö. Bundesliga',
    ],
    'France': [
        'Ligue 1', 'Ligue 1 McDonald\'s', 'Ligue 2 BKT', 'Championnat National', 'D1 Arkema', 'Arkema PL',
    ],
    'Netherlands': [
        'Eredivisie', 'Eerste Divisie', 'Eredivisie Vrouwen', 'Nederland Vrouwen Liga',
    ],
    'Portugal': [
        'Liga Portugal', 'Liga Portugal 2', 'Liga BPI', 'Liga Portugal Feminino',
    ],
    'USA': [
        'MLS', 'NWSL',
    ],
    'Saudi Arabia': [
        'Saudi Pro League', 'ROSHN Saudi League', 'Saudi First Division League',
    ],
    'Belgium': [
        '1A Pro League',
    ],
    'Sweden': [
        'Allsvenskan', 'Sverige Liga',
    ],
    'South Korea': [
        'K League 1',
    ],
    'Turkey': [
        'Trendyol Süper Lig',
    ],
    'Denmark': [
        '3F Superliga',
    ],
    'Australia': [
        'A-League',
    ],
    'China': [
        'CSL', 'CSSL',
    ],
    'Czech Republic': [
        'Ceska Liga Žen', 'Česká Liga',
    ],
    'Norway': [
        'Eliteserien',
    ],
    'Finland': [
        'Finnliiga',
    ],
    'Greece': [
        'Hellas Liga',
    ],
    'India': [
        'ISL',
    ],
    'Ireland': [
        'SSE Airtricity PD',
    ],
    'Poland': [
        'PKO BP Ekstraklasa',
    ],
    'Scotland': [
        'Scottish Prem', 'Scottish Women\'s League',
    ],
    'Switzerland': [
        'Schweizer Damen Liga',
    ],
    'Ukraine': [
        'Ukrayina Liha',
    ],
    'United Arab Emirates': [
        'United Emirates League',
    ],
    'Argentina': [
        'Liga', 'Libertadores', 'Sudamericana',
    ],
    'Colombia': [
        'Liga Colombia',
    ],
    'Azerbaijan': [
        'Liga Azerbaijan',
    ],
    'Croatia': [
        'Liga Hrvatska',
    ],
    'Cyprus': [
        'Liga Cyprus',
    ],
    'Hungary': [
        'Magyar Liga',
    ],
    'Romania': [
        'SUPERLIGA',
    ],
    # Leagues with unclear country or multi-country competitions:
    'Europe': [
        'GPFBL', # Generic placeholder for a European league
    ],
    # Add more as needed, and clarify country if possible
}

# ================== YOUTH ACADEMY & SCOUTING SYSTEM =====================

# Youth academy data: team -> {'rating': 1-5, 'budget': int (in millions)}
youth_academies = {
    'Ajax': {'rating': 5, 'budget': 15},
    'FC Barcelona': {'rating': 5, 'budget': 12},
    'Dortmund': {'rating': 4, 'budget': 8},
    'Chelsea': {'rating': 4, 'budget': 10},
    'Manchester City': {'rating': 4, 'budget': 10},
    'Manchester United': {'rating': 4, 'budget': 9},
    'Real Madrid': {'rating': 4, 'budget': 10},
    'Bayern München': {'rating': 4, 'budget': 9},
    'PSG': {'rating': 3, 'budget': 7},
    'Arsenal': {'rating': 4, 'budget': 8},
    'RB Leipzig': {'rating': 4, 'budget': 6},
    'SL Benfica': {'rating': 4, 'budget': 7},
    'Sporting CP': {'rating': 4, 'budget': 6},
    'Atalanta': {'rating': 4, 'budget': 5},
    'Red Bull Salzburg': {'rating': 4, 'budget': 4},
    'Athletic Club': {'rating': 4, 'budget': 5},
    'Sevilla FC': {'rating': 3, 'budget': 6},
    'Valencia CF': {'rating': 3, 'budget': 5},
    'Feyenoord': {'rating': 4, 'budget': 5},
    'River Plate': {'rating': 4, 'budget': 5},
    'Boca Juniors': {'rating': 4, 'budget': 5},
    'Flamengo': {'rating': 4, 'budget': 5},
    'Santos': {'rating': 4, 'budget': 4},
    'Club Brugge': {'rating': 3, 'budget': 3},
    'AS Monaco': {'rating': 3, 'budget': 5},
    'RSC Anderlecht': {'rating': 4, 'budget': 4},
    'Shakhtar Donetsk': {'rating': 3, 'budget': 3},
    'Dinamo Zagreb': {'rating': 4, 'budget': 4}
}

# Each team: scouts (list of dicts)
team_scouts = {
    'Ajax': [
        {'name': 'Jan de Boer', 'rating': 4, 'experience': 7, 'assignment': None, 'weeks_left': 0},
        {'name': 'Wim Jansen', 'rating': 5, 'experience': 10, 'assignment': None, 'weeks_left': 0}
    ],
    'FC Barcelona': [
        {'name': 'Jordi Roura', 'rating': 5, 'experience': 9, 'assignment': None, 'weeks_left': 0},
        {'name': 'Sergi Barjuán', 'rating': 4, 'experience': 8, 'assignment': None, 'weeks_left': 0}
    ],
    'Arsenal': [{'name': 'Steve Rowley', 'rating': 4, 'experience': 9, 'assignment': None, 'weeks_left': 0}],
    'SL Benfica': [{'name': 'José Boto', 'rating': 5, 'experience': 10, 'assignment': None, 'weeks_left': 0}],
    'AS Monaco': [{'name': 'Claude Dielna', 'rating': 3, 'experience': 6, 'assignment': None, 'weeks_left': 0}],
    'RSC Anderlecht': [{'name': 'Peter Verbeke', 'rating': 4, 'experience': 7, 'assignment': None, 'weeks_left': 0}],
    'Shakhtar Donetsk': [{'name': 'Serhiy Rebrov', 'rating': 3, 'experience': 7, 'assignment': None, 'weeks_left': 0}]
}

# Each team: youth player pool (not yet promoted)
free_agents = []  # Players whose contracts have expired

youth_players = {
    'Ajax': [
        {'name': 'Gabriel Misehouy', 'position': 'CAM', 'rating': 62, 'potential': 85, 'age': 18, 'nationality': 'Netherlands'},
        {'name': 'Silvano Vos', 'position': 'CDM', 'rating': 64, 'potential': 83, 'age': 19, 'nationality': 'Netherlands'}
    ],
    'FC Barcelona': [
        {'name': 'Marc Guiu', 'position': 'ST', 'rating': 65, 'potential': 85, 'age': 18, 'nationality': 'Spain'},
        {'name': 'Lamine Yamal', 'position': 'RW', 'rating': 74, 'potential': 91, 'age': 17, 'nationality': 'Spain'}
    ],
    'Dortmund': [
        {'name': 'Cole Campbell', 'position': 'CAM', 'rating': 60, 'potential': 80, 'age': 18, 'nationality': 'USA'},
        {'name': 'Julian Rijkhoff', 'position': 'ST', 'rating': 64, 'potential': 82, 'age': 19, 'nationality': 'Netherlands'}
    ],
    'Arsenal': [
        {'name': 'Ethan Nwaneri', 'position': 'CAM', 'rating': 62, 'potential': 84, 'age': 17, 'nationality': 'England'},
        {'name': 'Myles Lewis-Skelly', 'position': 'CM', 'rating': 61, 'potential': 80, 'age': 17, 'nationality': 'England'}
    ],
    'SL Benfica': [
        {'name': 'João Neves', 'position': 'CM', 'rating': 78, 'potential': 88, 'age': 19, 'nationality': 'Portugal'},
        {'name': 'Cher Ndour', 'position': 'CDM', 'rating': 66, 'potential': 83, 'age': 19, 'nationality': 'Italy'}
    ],
    'Sporting CP': [
        {'name': 'Dário Essugo', 'position': 'CDM', 'rating': 66, 'potential': 84, 'age': 18, 'nationality': 'Portugal'}
    ],
    'Red Bull Salzburg': [
        {'name': 'Samson Baidoo', 'position': 'CB', 'rating': 68, 'potential': 83, 'age': 19, 'nationality': 'Austria'}
    ],
    'AS Monaco': [
        {'name': 'Maghnes Akliouche', 'position': 'CAM', 'rating': 72, 'potential': 86, 'age': 21, 'nationality': 'France'}
    ],
    'RSC Anderlecht': [
        {'name': 'Julien Duranville', 'position': 'RW', 'rating': 66, 'potential': 86, 'age': 17, 'nationality': 'Belgium'}
    ],
    'Shakhtar Donetsk': [
        {'name': 'Mykhaylo Mudryk', 'position': 'LW', 'rating': 75, 'potential': 88, 'age': 22, 'nationality': 'Ukraine'}
    ],
    'Dinamo Zagreb': [
        {'name': 'Luka Stojkovic', 'position': 'CM', 'rating': 65, 'potential': 81, 'age': 20, 'nationality': 'Croatia'}
    ]
}

# Countries/regions for scouting
scouting_regions = [
    'Netherlands', 'Spain', 'Germany', 'England', 'France',
    'Brazil', 'Argentina', 'Portugal', 'Italy', 'Africa',
    'Eastern Europe', 'Scandinavia', 'Asia', 'USA', 'Rest of World'
]

# Teams that are more likely to use youth (for auto-promotion/playing)
youth_friendly_teams = [
    'Ajax', 'Barcelona', 'Dortmund', 'Arsenal', 'Atalanta',
    'RB Leipzig', 'Athletic Club', 'Benfica', 'Sporting CP',
    'Salzburg', 'Feyenoord', 'Valencia', 'River Plate', 'Flamengo',
    'Monaco', 'Anderlecht', 'Shakhtar Donetsk', 'Dinamo Zagreb'
]

# ---------------- Youth academy data helpers ----------------

def _youth_team_key(team, league=None):
    """Stable, JSON-safe key. League qualification prevents same-name collisions."""
    return f"{league}::{team}" if league else str(team)


def _get_youth_academy(team, league=None):
    """Return one consistent academy record: rating, budget and players."""
    key = _youth_team_key(team, league)
    legacy_key = normalize_team_name(team)
    academy = youth_academies.get(key)

    if academy is None:
        legacy = youth_academies.get(team, youth_academies.get(legacy_key))
        if isinstance(legacy, dict):
            academy = {
                "rating": int(legacy.get("rating", 2)),
                "budget": int(legacy.get("budget", 5)),
                "players": list(legacy.get("players", []))
            }
        elif isinstance(legacy, list):
            academy = {"rating": 2, "budget": 5, "players": list(legacy)}
        else:
            academy = {"rating": 2, "budget": 5, "players": []}

        # Move any older scouting pool into the academy without duplicating it.
        old_pool = youth_players.get(team, youth_players.get(legacy_key, []))
        known = {p.get("name") for p in academy["players"]}
        academy["players"].extend(
            p for p in old_pool if p.get("name") not in known
        )
        youth_academies[key] = academy

    # Repair data written by older versions or partially edited saves.
    if not isinstance(academy, dict):
        academy = {"rating": 2, "budget": 5,
                   "players": list(academy) if isinstance(academy, list) else []}
        youth_academies[key] = academy
    academy.setdefault("rating", 2)
    academy.setdefault("budget", 5)
    academy.setdefault("players", [])
    academy["rating"] = max(1, min(5, int(academy["rating"])))
    if not isinstance(academy["players"], list):
        academy["players"] = []

    # Keep the old pool name as a compatibility view for existing game code.
    youth_players[key] = academy["players"]
    youth_players[team] = academy["players"]
    return academy


def _get_team_scouts(team, league=None):
    key = _youth_team_key(team, league)
    if key not in team_scouts:
        legacy = team_scouts.get(team, team_scouts.get(normalize_team_name(team), []))
        team_scouts[key] = list(legacy)
    return team_scouts[key]


def _find_team_league(team, preferred_league=None):
    if preferred_league in real_squads and team in real_squads[preferred_league]:
        return preferred_league
    for league_name, teams in real_squads.items():
        if team in teams:
            return league_name
    return None


def view_youth_academy(managed_team, budget, league):
    academy = _get_youth_academy(managed_team, league)
    players = academy["players"]

    while True:
        print(f"\n{Colors.BOLD}{Colors.CYAN}{'═' * 60}")
        print(f"        Youth Academy - {managed_team}")
        print(f"{'═' * 60}{Colors.RESET}")
        print(f"Academy level: {academy['rating']}/5 | Academy fund: ${academy['budget']}M")
        print(f"Club budget: ${budget}M | Prospects: {len(players)}")

        if players:
            print(f"\n{'#':<4} {'Name':<23} {'POS':<5} {'AGE':<5} {'OVR':<5} POT")
            print("-" * 60)
            for idx, player in enumerate(players, 1):
                print(f"{idx:<4} {player.get('name', 'Unknown')[:22]:<23} "
                      f"{player.get('position', '?'):<5} {player.get('age', '?'):<5} "
                      f"{player.get('rating', '?'):<5} {player.get('potential', '?')}")
        else:
            print(f"\n{Colors.YELLOW}No prospects in the academy yet.{Colors.RESET}")

        print("\n[1] Generate intake  [2] Manage scouts  [3] Upgrade academy")
        print("[4] Promote/release prospect  [5] Return")
        choice = input("Select: ").strip()

        if choice == "1":
            created = generate_youth_players(managed_team, league)
            print(f"{len(created)} prospect(s) added to the academy.")
        elif choice == "2":
            budget = manage_scouts_menu(managed_team, budget, league)
        elif choice == "3":
            updated_budget = upgrade_youth_academy(managed_team, budget, league)
            if updated_budget is not None:
                budget = updated_budget
        elif choice == "4":
            if not players:
                print("There are no prospects to manage.")
                continue
            try:
                idx = int(input("Prospect number (0 to cancel): ")) - 1
            except ValueError:
                print("Enter a valid number.")
                continue
            if idx == -1:
                continue
            if not 0 <= idx < len(players):
                print("That prospect number is not valid.")
                continue
            player = players[idx]
            action = input(f"Promote or release {player['name']}? (p/r): ").strip().lower()
            if action == "p":
                if league not in real_squads or managed_team not in real_squads[league]:
                    print("Could not find this club's first-team squad.")
                    continue
                real_squads[league][managed_team].append(player.copy())
                players.pop(idx)
                print(f"{player['name']} promoted to the first team.")
            elif action == "r":
                players.pop(idx)
                print(f"{player['name']} released.")
        elif choice == "5":
            return budget
        else:
            print("Invalid option.")


def upgrade_youth_academy(team, budget, league=None):
    academy = _get_youth_academy(team, league)
    print(f"\n{Colors.BOLD}{Colors.CYAN}Upgrade Youth Academy{Colors.RESET}")
    print(f"Current level: {academy['rating']}/5")
    if academy["rating"] >= 5:
        print("The academy is already at maximum level.")
        return budget
    cost = 5 + academy["rating"] * 3
    print(f"Upgrade cost: ${cost}M")
    if budget is None or budget < cost:
        print(f"Not enough funds. Available: ${budget}M.")
        return budget
    if input(f"Upgrade for ${cost}M? (y/n): ").strip().lower() == "y":
        academy["rating"] += 1
        academy["budget"] += cost
        budget -= cost
        print(f"Academy upgraded to level {academy['rating']}. Club budget: ${budget}M")
    return budget


def manage_scouts_menu(managed_team, budget, league=None):
    scouts = _get_team_scouts(managed_team, league)
    while True:
        print(f"\n{Colors.BOLD}{Colors.CYAN}Scouting Department - {managed_team}{Colors.RESET}")
        print(f"Scouts: {len(scouts)}/5 | Club budget: ${budget}M")
        for i, scout in enumerate(scouts, 1):
            assignment = scout.get("assignment") or "Available"
            weeks = scout.get("weeks_left", 0)
            print(f"{i}. {scout.get('name', 'Scout')} | {scout.get('rating', 1)}★ | "
                  f"{assignment} ({weeks} week(s))")
        print("[1] Hire scout (3-7M)  [2] Release scout  [3] Assign scout")
        print("[4] Advance scouting by one week  [5] Return")
        choice = input("Select: ").strip()

        if choice == "1":
            if len(scouts) >= 5:
                print("Maximum of five scouts reached.")
                continue
            cost = random.randint(3, 7)
            if budget is None or budget < cost:
                print(f"Not enough funds. Hiring costs ${cost}M.")
                continue
            name = input("Scout name: ").strip()
            if not name:
                print("Scout name cannot be empty.")
                continue
            rating = random.randint(2, 5)
            scouts.append({"name": name, "rating": rating,
                           "experience": random.randint(1, 10),
                           "assignment": None, "weeks_left": 0})
            budget -= cost
            print(f"{name} hired ({rating}★) for ${cost}M.")
        elif choice == "2":
            available = [i for i, s in enumerate(scouts) if not s.get("assignment")]
            if not available:
                print("No unassigned scouts can be released.")
                continue
            try:
                idx = int(input("Scout number to release (0 to cancel): ")) - 1
            except ValueError:
                print("Enter a valid number.")
                continue
            if idx == -1:
                continue
            if idx in available:
                print(f"{scouts.pop(idx)['name']} released.")
            else:
                print("Invalid selection; assigned scouts cannot be released.")
        elif choice == "3":
            assign_scout_menu(managed_team, league)
        elif choice == "4":
            found = process_scouting(managed_team, league)
            print(f"Scouting week complete. {len(found)} prospect(s) discovered.")
        elif choice == "5":
            return budget
        else:
            print("Invalid option.")


def hire_scout(team, budget, league=None):
    scouts = _get_team_scouts(team, league)
    if len(scouts) >= 5:
        print(f"{Colors.YELLOW}Maximum of five scouts reached.{Colors.RESET}")
        return budget
    cost = random.randint(3, 7)
    if budget is None or budget < cost:
        print(f"Not enough funds. Hiring costs ${cost}M.")
        return budget
    name = input("Enter scout name: ").strip()
    if not name:
        return budget
    rating = random.randint(2, 5)
    scouts.append({"name": name, "rating": rating,
                   "experience": random.randint(1, 10),
                   "assignment": None, "weeks_left": 0})
    return budget - cost


def fire_scout(team, league=None):
    scouts = _get_team_scouts(team, league)
    if not scouts:
        print("No scouts to release.")
        return
    for i, scout in enumerate(scouts, 1):
        print(f"{i}. {scout['name']} - {scout['rating']}★")
    try:
        idx = int(input("Scout number (0 to cancel): ")) - 1
    except ValueError:
        print("Invalid selection.")
        return
    if 0 <= idx < len(scouts) and not scouts[idx].get("assignment"):
        scouts.pop(idx)
    elif idx != -1:
        print("Invalid selection or scout is currently assigned.")


def assign_scout_menu(team, league=None):
    scouts = _get_team_scouts(team, league)
    available = [i for i, scout in enumerate(scouts) if not scout.get("assignment")]
    if not available:
        print("No available scouts.")
        return
    for i in available:
        print(f"{i + 1}. {scouts[i]['name']} - {scouts[i]['rating']}★")
    try:
        idx = int(input("Scout number to assign: ")) - 1
        if idx not in available:
            print("Invalid scout.")
            return
        print("Available regions:")
        for j, region in enumerate(scouting_regions, 1):
            print(f"{j}. {region}")
        region_idx = int(input("Select region: ")) - 1
        if 0 <= region_idx < len(scouting_regions):
            assign_scout(team, idx, scouting_regions[region_idx], league)
        else:
            print("Invalid region.")
    except ValueError:
        print("Enter a valid number.")


def assign_scout(team, scout_idx, region, league=None):
    scouts = _get_team_scouts(team, league)
    if 0 <= scout_idx < len(scouts) and not scouts[scout_idx].get("assignment"):
        scouts[scout_idx]["assignment"] = region
        scouts[scout_idx]["weeks_left"] = random.randint(2, 6)
        print(f"{scouts[scout_idx]['name']} sent to {region} for "
              f"{scouts[scout_idx]['weeks_left']} weeks.")
    else:
        print("Invalid scout or scout is already assigned.")


def process_scouting(team, league=None):
    scouts = _get_team_scouts(team, league)
    academy = _get_youth_academy(team, league)
    found = []
    for scout in scouts:
        if scout.get("assignment"):
            scout["weeks_left"] = max(0, int(scout.get("weeks_left", 0)) - 1)
            if scout["weeks_left"] == 0:
                count = random.randint(1, max(1, int(scout.get("rating", 1))))
                for _ in range(count):
                    player = generate_youth_player(team, scout["assignment"], scout["rating"])
                    academy["players"].append(player)
                    found.append(player)
                print(f"{scout['name']} returned from {scout['assignment']} "
                      f"with {count} prospect(s).")
                scout["assignment"] = None
    return found


def generate_youth_player(team, region, scout_rating):
    first_names = ["Alex", "Chris", "Sam", "Leo", "Max", "Luis", "Jan", "Marco",
                   "Lucas", "Jordi", "Rafa", "Tom", "Ivan", "Omar", "Yusuf"]
    last_names = ["Smith", "Garcia", "Silva", "Lopez", "Fernandez", "Muller",
                  "Santos", "Kumar", "Nguyen", "Ali", "Berg", "Ivanov",
                  "Hansen", "Kim", "Singh"]
    positions = ["GK", "CB", "LB", "RB", "CDM", "CM", "CAM", "LW", "RW", "ST"]
    rating_floor = max(40, min(75, 50 + int(scout_rating) * 3))
    rating = random.randint(rating_floor, min(85, rating_floor + 7))
    potential = _randint_clamped(rating + 1, min(94, rating + 20))
    nationality = region if region != "Rest of World" else random.choice(scouting_regions)
    return {"name": f"{random.choice(first_names)} {random.choice(last_names)}",
            "position": random.choice(positions), "rating": rating,
            "potential": potential, "age": random.randint(15, 17),
            "nationality": nationality, "morale": 60, "captain": False,
            "penalty_taker": False, "free_kick_taker": False, "corner_taker": False}


def generate_youth_players(team, league=None):
    """Generate and return a new intake, adding it to the team's academy."""
    academy = _get_youth_academy(team, league)
    count = _randint_clamped(academy["rating"], min(academy["rating"] + 2, 7))
    created = [
        generate_youth_player(team, team, academy["rating"])
        for _ in range(count)
    ]
    academy["players"].extend(created)
    return created


def review_and_promote_youth(team, league=None):
    academy = _get_youth_academy(team, league)
    pool = academy["players"]
    if not pool:
        print("No youth players to review.")
        return
    for i, player in enumerate(pool, 1):
        print(f"{i}. {player['name']} | {player['position']} | Age: {player['age']} | "
              f"OVR: {player['rating']} | POT: {player['potential']}")
    while True:
        selection = input("Player number to promote (0 to exit): ").strip()
        if selection == "0":
            return
        try:
            idx = int(selection) - 1
        except ValueError:
            print("Enter a valid number.")
            continue
        if not 0 <= idx < len(pool):
            print("Invalid selection.")
            continue
        target_league = _find_team_league(team, league)
        if target_league is None:
            print("Could not locate the club's league.")
            return
        player = pool.pop(idx)
        real_squads[target_league][team].append(player.copy())
        print(f"{player['name']} promoted to the first team.")



# Team budgets based on FC 24/25 financial data (in millions)
team_budgets = {
    "Premier League": {
        "Manchester City": 450,
        "Man Utd": 400,
        "Arsenal": 350,
        "Liverpool": 350,
        "Chelsea": 300,
        "Spurs": 250,
        "Newcastle Utd": 250,
        "West Ham": 180,
        "Aston Villa": 170,
        "Brighton": 150,
        "Crystal Palace": 120,
        "Everton": 110,
        "Fulham": 100,
        "Brentford": 100,
        "Wolves": 90,
        "Nott'm Forest": 85,
        "Leicester City": 80,
        "Southampton": 75,
        "AFC Bournemouth": 70,
        "Ipswich": 50
    },
    "LALIGA EA SPORTS": {
        "Real Madrid": 400,
        "FC Barcelona": 350,
        "Atlético de Madrid": 250,
        "Athletic Club": 180,
        "Valencia CF": 150,
        "RC Celta": 130,
        "Real Sociedad": 120,
        "Villarreal CF": 110,
        "Girona FC": 100,
        "Real Betis": 90,
        "RCD Mallorca": 80,
        "Rayo Vallecano": 75,
        "Getafe CF": 70,
        "UD Las Palmas": 65,
        "Sevilla FC": 60,
        "CA Osasuna": 55,
        "CD Leganés": 50,
        "D. Alavés": 45,
        "R. Valladolid CF": 45,
        "RCD Espanyol": 45
    },
    "Bundesliga": {
        "FC Bayern München": 400,
        "Bayer Leverkusen": 250,
        "Borussia Dortmund": 230,
        "RB Leipzig": 200,
        "TSG Hoffenheim": 150,
        "SC Freiburg": 140,
        "Eintracht Frankfurt": 130,
        "VfB Stuttgart": 120,
        "VfL Wolfsburg": 110,
        "Borussia M'gladbach": 100,
        "1. FC Union Berlin": 90,
        "1. FC Köln": 85,
        "FSV Mainz 05": 80,
        "FC Augsburg": 75,
        "SV Werder Bremen": 70,
        "VfL Bochum": 65,
        "1. FC Heidenheim": 60,
        "SV Darmstadt 98": 55
    },
    "Eredivisie": {
        "Ajax": 180,
        "PSV": 150,
        "Feyenoord": 130,
        "AZ Alkmaar": 100,
        "FC Twente": 90,
        "Vitesse": 80,
        "FC Utrecht": 75,
        "SC Heerenveen": 70,
        "FC Groningen": 65,
        "Sparta Rotterdam": 60,
        "NEC Nijmegen": 55,
        "PEC Zwolle": 50,
        "Go Ahead Eagles": 45,
        "Excelsior": 45,
        "RKC Waalwijk": 40,
        "Almere City FC": 40,
        "Heracles Almelo": 40,
        "Fortuna Sittard": 40
    },
    "MLS": {
        "LA Galaxy": 150,
        "LAFC": 140,
        "Atlanta United": 130,
        "Inter Miami": 125,
        "New York City FC": 120,
        "New England Revolution": 110,
        "Seattle Sounders": 105,
        "Toronto FC": 100,
        "DC United": 95,
        "Portland Timbers": 90,
        "Philadelphia Union": 85,
        "Orlando City": 80,
        "Chicago Fire": 75,
        "Columbus Crew": 70,
        "Minnesota United": 65,
        "FC Cincinnati": 65,
        "Nashville SC": 60,
        "Austin FC": 60,
        "Vancouver Whitecaps": 55,
        "Real Salt Lake": 55,
        "Houston Dynamo": 50,
        "San Jose Earthquakes": 50,
        "Colorado Rapids": 45,
        "FC Dallas": 45,
        "Sporting Kansas City": 45,
        "Montreal Impact": 45,
        "Charlotte FC": 45,
        "St. Louis City SC": 45
    },
    "Saudi Pro League": {
        "Al Hilal": 400,
        "Al Nassr": 350,
        "Al Ittihad": 300,
        "Al Ahli": 250,
        "Al Shabab": 200,
        "Al Ettifaq": 180,
        "Al Fateh": 150,
        "Al Taawoun": 130,
        "Al Fayha": 120,
        "Al Riyadh": 110,
        "Al Khaleej": 100,
        "Al Tai": 90,
        "Al Wehda": 85,
        "Al Raed": 80,
        "Damac FC": 75,
        "Al Hazem": 70,
        "Abha Club": 65,
        "Al Akhdoud": 60
    },
    "Serie A": {
        "Lombardia FC": 280, # Changed from "Inter Milan"
        "SSC Napoli": 220,
        "AS Roma": 200,
        "Milano FC": 250,
        "Juventus": 300,
        "Latium": 180,
        "Torino": 90,
        "Bergamo Calcio": 150,
        "Como": 85,
        "Bologna": 100,
        "Lecce": 45,
        "Fiorentina": 120,
        "Monza": 75,
        "Cagliari": 65,
        "Genoa": 70,
        "Hellas Verona": 55,
        "Parma": 80,
        "Empoli": 60,
        "Udinese": 80,
        "Venezia": 50
    },
    "Ligue 1": {
        "Paris SG": 400, # Changed from "Paris Saint-Germain"
        "OL": 150,       # Changed from "Olympique Lyonnais", adjusted budget slightly
        "RC Lens": 100,
        "LOSC Lille": 130,
        "AS Monaco": 180,
        "OGC Nice": 110,
        "OM": 200,       # Changed from "Olympique de Marseille"
        "Montpellier": 90, # Changed from "Montpellier HSC"
        "Stade Brestois 29": 65, # Changed from "Stade Brestois"
        "Strasbourg": 85, # Changed from "RC Strasbourg"
        "Stade Rennais FC": 120,
        "Stade de Reims": 75,
        "Toulouse FC": 70,
        "FC Nantes": 80,
        "AS Saint-Étienne": 60, # Added new team with a default budget
        "Havre AC": 50, # Changed from "Le Havre AC"
        "AJ Auxerre": 55, # Added new team with a default budget
        "Angers SCO": 55 # Added new team with a default budget
    }
}

# Division tiers for every league in real_squads. Tier 1 is the biggest-spending
# top flight, tier 5 the smallest, so budgets never collapse to one flat default.
LEAGUE_DIVISION_TIERS = {
    "Premier League": 1, "LALIGA EA SPORTS": 1, "Bundesliga": 1,
    "Serie A Enilive": 1, "Ligue 1 McDonald's": 1, "ROSHN Saudi League": 1,
    "Eredivisie": 2, "Liga Portugal": 2, "Trendyol Süper Lig": 2,
    "MLS": 2, "Liga do Brasil": 2, "Liga BBVA MX": 2, "LPF": 2,
    "Jupiler Pro League": 2, "1A Pro League": 2, "Brack Super League": 2,
    "Ö. Bundesliga": 2, "Scottish Premiership": 2, "EFL Championship": 2,
    "LALIGA HYPERMOTION": 3, "Bundesliga 2": 3, "Serie BKT": 3, "Ligue 2 BKT": 3,
    "3. Liga": 3, "Ekstraklasa": 3, "Metropolitan Division": 3, "SUPERLIGA": 3,
    "Hellas Liga": 3, "Liga Hrvatska": 3, "Eliteserien": 3, "Allsvenskan": 3,
    "Česká Liga": 3, "Magyar Liga": 3, "Liga Bulgaria": 3, "Liga Cyprus": 3,
    "Liga Azerbaijan": 3, "Ukrayina Liha": 3, "Finnliiga": 3, "ISL": 3,
    "K League 1": 3, "CSL": 3, "Isuzu UTE A League": 3, "Thailand League": 3,
    "United Emirates League": 3, "Liga Colombia": 3, "Scottish Championship": 3,
    "SSE Airtricity Men's Premier Division": 3, "EFL League One": 4,
    "EFL League Two": 5,
    # Continental cups are not domestic divisions; use a mid-tier default.
    "CONMEBOL Libertadores": 2, "CONMEBOL Sudamericana": 3,
}

# Budget pool (millions) a division tier can spend, before squad-strength scaling.
DIVISION_TIER_BUDGETS = {1: 320, 2: 120, 3: 50, 4: 20, 5: 8}


def effective_team_budget(league, team):
    """Return a club's budget in millions, respecting its division and squad."""
    budget_league = {
        "Serie A Enilive": "Serie A",
        "Ligue 1 McDonald's": "Ligue 1",
        "ROSHN Saudi League": "Saudi Pro League",
    }.get(league, league)
    normalized_team_name = normalize_team_name(team)
    explicit_budget = team_budgets.get(budget_league, {}).get(normalized_team_name)
    if explicit_budget is not None:
        return int(explicit_budget)
    tier = LEAGUE_DIVISION_TIERS.get(league, 3)
    tier_pool = DIVISION_TIER_BUDGETS.get(tier, 50)
    try:
        strength = get_team_strength(team)
    except (ValueError, TypeError):
        strength = 70
    # Squads around 75 OVR sit at the tier average; stronger or weaker squads
    # scale the budget between roughly 55% and 165% of the tier pool.
    strength_factor = max(0.55, min(1.65, (strength - 55) / 20.0))
    return max(5, int(tier_pool * strength_factor))


# Store a deep copy of the original real_squads data
ORIGINAL_REAL_SQUADS = copy.deepcopy(real_squads)

def initialize_all_squads_potential():
    """Initializes potential for all players in all real_squads at game start."""
    for league_name, teams_in_league in real_squads.items():
        for team_name, players_list in teams_in_league.items():
            for player_data in players_list:
                # Ensure age is present before generating potential
                if 'age' not in player_data:
                    if player_data['rating'] >= 85:
                        player_data['age'] = random.randint(24, 29)
                    elif player_data['rating'] >= 80:
                        player_data['age'] = random.randint(23, 28)
                    elif player_data['rating'] >= 75:
                        player_data['age'] = random.randint(21, 26)
                    elif player_data['rating'] >= 70:
                        player_data['age'] = random.randint(19, 24)
                    else:
                        player_data['age'] = random.randint(18, 22)

                # Generate potential for all players if not already set or if it's the same as OVR
                if 'potential' not in player_data or player_data['potential'] == player_data['rating']:
                    old_potential = player_data.get('potential', player_data['rating'])
                    player_data['potential'] = generate_player_potential(player_data)

def display_formation(squad, formation):
    # Field dimensions
    WIDTH = 80
    HEIGHT = 35
    
    # Field characters
    VERTICAL_LINE = f"{Colors.BRIGHT_WHITE}│{Colors.RESET}"
    HORIZONTAL_LINE = f"{Colors.BRIGHT_WHITE}─{Colors.RESET}"
    TOP_LEFT = f"{Colors.BRIGHT_WHITE}┌{Colors.RESET}"
    TOP_RIGHT = f"{Colors.BRIGHT_WHITE}┐{Colors.RESET}"
    BOTTOM_LEFT = f"{Colors.BRIGHT_WHITE}└{Colors.RESET}"
    BOTTOM_RIGHT = f"{Colors.BRIGHT_WHITE}┘{Colors.RESET}"
    PLAYER_SYMBOL = f"{Colors.YELLOW}●{Colors.RESET}"
    GOAL_POST = f"{Colors.WHITE}█{Colors.RESET}"
    
    # Formation positions (x, y coordinates) - adjusted for better visual spacing
    positions = {
        "4-3-3": {
            "GK": [(WIDTH//2, HEIGHT-3)],
            "CB": [(WIDTH//2-10, HEIGHT-8), (WIDTH//2+10, HEIGHT-8)],
            "LB": [(8, HEIGHT-8)],
            "RB": [(WIDTH-9, HEIGHT-8)],
            "CM": [(WIDTH//2-10, HEIGHT-15), (WIDTH//2, HEIGHT-15), (WIDTH//2+10, HEIGHT-15)],
            "LW": [(12, HEIGHT-22)],
            "ST": [(WIDTH//2, HEIGHT-22)],
            "RW": [(WIDTH-13, HEIGHT-22)]
        },
        "4-3-3 Holding": {
            "GK": [(WIDTH//2, HEIGHT-3)],
            "CB": [(WIDTH//2-10, HEIGHT-8), (WIDTH//2+10, HEIGHT-8)],
            "LB": [(8, HEIGHT-8)],
            "RB": [(WIDTH-9, HEIGHT-8)],
            "CDM": [(WIDTH//2, HEIGHT-13)], # Deeper CM
            "CM": [(WIDTH//2-12, HEIGHT-18), (WIDTH//2+12, HEIGHT-18)], # Advanced CMs
            "LW": [(12, HEIGHT-22)],
            "ST": [(WIDTH//2, HEIGHT-22)],
            "RW": [(WIDTH-13, HEIGHT-22)]
        },
        "4-3-3 Attack": {
            "GK": [(WIDTH//2, HEIGHT-3)],
            "CB": [(WIDTH//2-10, HEIGHT-8), (WIDTH//2+10, HEIGHT-8)],
            "LB": [(8, HEIGHT-8)],
            "RB": [(WIDTH-9, HEIGHT-8)],
            "CM": [(WIDTH//2-10, HEIGHT-15), (WIDTH//2+10, HEIGHT-15)],
            "CAM": [(WIDTH//2, HEIGHT-18)], # Advanced CM
            "LW": [(12, HEIGHT-22)],
            "ST": [(WIDTH//2, HEIGHT-22)],
            "RW": [(WIDTH-13, HEIGHT-22)]
        },
        "4-3-3 False 9": {
            "GK": [(WIDTH//2, HEIGHT-3)],
            "CB": [(WIDTH//2-10, HEIGHT-8), (WIDTH//2+10, HEIGHT-8)],
            "LB": [(8, HEIGHT-8)],
            "RB": [(WIDTH-9, HEIGHT-8)],
            "CM": [(WIDTH//2-10, HEIGHT-15), (WIDTH//2, HEIGHT-15), (WIDTH//2+10, HEIGHT-15)],
            "LW": [(12, HEIGHT-22)],
            "CF": [(WIDTH//2, HEIGHT-20)], # Deeper ST / False 9
            "RW": [(WIDTH-13, HEIGHT-22)]
        },
        "4-4-2": {
            "GK": [(WIDTH//2, HEIGHT-3)],
            "CB": [(WIDTH//2-10, HEIGHT-8), (WIDTH//2+10, HEIGHT-8)],
            "LB": [(8, HEIGHT-8)],
            "RB": [(WIDTH-9, HEIGHT-8)],
            "LM": [(12, HEIGHT-15)],
            "CM": [(WIDTH//2-8, HEIGHT-15), (WIDTH//2+8, HEIGHT-15)],
            "RM": [(WIDTH-13, HEIGHT-15)],
            "ST": [(WIDTH//2-8, HEIGHT-22), (WIDTH//2+8, HEIGHT-22)]
        },
        "4-2-3-1": {
            "GK": [(WIDTH//2, HEIGHT-3)],
            "CB": [(WIDTH//2-10, HEIGHT-8), (WIDTH//2+10, HEIGHT-8)],
            "LB": [(8, HEIGHT-8)],
            "RB": [(WIDTH-9, HEIGHT-8)],
            "CDM": [(WIDTH//2-8, HEIGHT-13), (WIDTH//2+8, HEIGHT-13)],
            "CAM": [(WIDTH//2, HEIGHT-18)],
            "LM": [(12, HEIGHT-18)],
            "RM": [(WIDTH-13, HEIGHT-18)],
            "ST": [(WIDTH//2, HEIGHT-22)]
        },
        "3-5-2": {
            "GK": [(WIDTH//2, HEIGHT-3)],
            "CB": [(WIDTH//2-12, HEIGHT-8), (WIDTH//2, HEIGHT-8), (WIDTH//2+12, HEIGHT-8)],
            "LM": [(8, HEIGHT-15)],
            "CM": [(WIDTH//2-10, HEIGHT-15), (WIDTH//2, HEIGHT-15), (WIDTH//2+10, HEIGHT-15)],
            "RM": [(WIDTH-9, HEIGHT-15)],
            "ST": [(WIDTH//2-8, HEIGHT-22), (WIDTH//2+8, HEIGHT-22)]
        }
    }

    # Create the field
    field = [[" " for _ in range(WIDTH+1)] for _ in range(HEIGHT+1)]
    
    # Draw field outline
    # Top and bottom
    for x in range(WIDTH+1):
        field[0][x] = HORIZONTAL_LINE
        field[HEIGHT][x] = HORIZONTAL_LINE
    
    # Sides
    for y in range(HEIGHT+1):
        field[y][0] = VERTICAL_LINE
        field[y][WIDTH] = VERTICAL_LINE
    
    # Corners
    field[0][0] = TOP_LEFT
    field[0][WIDTH] = TOP_RIGHT
    field[HEIGHT][0] = BOTTOM_LEFT
    field[HEIGHT][WIDTH] = BOTTOM_RIGHT
    
    # Draw center line
    for x in range(WIDTH+1):
        field[HEIGHT//2][x] = HORIZONTAL_LINE
    
    # Draw center circle (approximation)
    circle_radius = 6
    for y in range(HEIGHT//2-circle_radius, HEIGHT//2+circle_radius+1):
        for x in range(WIDTH//2-circle_radius, WIDTH//2+circle_radius+1):
            if (x-WIDTH//2)**2 + (y-HEIGHT//2)**2 <= circle_radius**2:
                if field[y][x] == " ":
                    field[y][x] = "·"
    
    # Draw penalty areas
    # Top penalty area
    for y in range(1, 8):
        for x in range(WIDTH//2-12, WIDTH//2+13):
            if y == 1 or y == 7:
                field[y][x] = HORIZONTAL_LINE
        field[y][WIDTH//2-12] = VERTICAL_LINE
        field[y][WIDTH//2+12] = VERTICAL_LINE
    
    # Bottom penalty area
    for y in range(HEIGHT-7, HEIGHT):
        for x in range(WIDTH//2-12, WIDTH//2+13):
            if y == HEIGHT-7 or y == HEIGHT-1:
                field[y][x] = HORIZONTAL_LINE
        field[y][WIDTH//2-12] = VERTICAL_LINE
        field[y][WIDTH//2+12] = VERTICAL_LINE
    
    # Draw goals
    for x in range(WIDTH//2-5, WIDTH//2+6):
        field[0][x] = GOAL_POST
        field[HEIGHT][x] = GOAL_POST

    # Get starting XI with their formation positions
    starting_xi = [p for p in squad if p.get('is_starting', False)]
    
    # Create position counters to handle multiple players in same position
    position_counters = {}
    
    # Place players on field
    for player in starting_xi:
        pos = player.get('formation_position')
        if pos and pos in positions[formation]:
            # Get the coordinates for this position
            if pos not in position_counters:
                position_counters[pos] = 0
            
            # Get coordinates based on position counter
            coords_list = positions[formation][pos]
            if position_counters[pos] < len(coords_list):
                x, y = coords_list[position_counters[pos]]
                position_counters[pos] += 1
                
                # Place player symbol
                field[y][x] = PLAYER_SYMBOL
                
                # Place player name and rating
                name = player['name']
                rating = str(player['rating'])  # Make sure to use current rating
                
                # Center the name above the player symbol
                name_start = max(1, x - len(name)//2)
                for i, char in enumerate(name):
                    if name_start + i < WIDTH:
                        field[y-1][name_start + i] = char
                
                # Place rating below player symbol
                rating_start = max(1, x - len(rating)//2)
                for i, char in enumerate(rating):
                    if rating_start + i < WIDTH:
                        field[y+1][rating_start + i] = char

    # Print the field
    print(f"\n{Colors.BOLD}{Colors.GREEN}⚽ Formation: {formation}{Colors.RESET}")
    print(f"{Colors.GREEN}=" * (WIDTH + 2))
    
    # Print field with players
    for y in range(HEIGHT+1):
        line = "".join(field[y])
        print(f" {line}")
    
    print(f"{Colors.GREEN}=" * (WIDTH + 2))

def get_best_player_for_position(available_players, target_position):
    position_groups = {
        "GK": ["GK"],
        "CB": ["CB"],
        "LB": ["LB", "RB"],
        "RB": ["RB", "LB"],
        "CDM": ["CDM", "CM", "CAM"],
        "CM": ["CM", "CDM", "CAM"],
        "CAM": ["CAM", "CM", "CDM"],
        "LM": ["LM", "LW", "CM"],
        "RM": ["RM", "RW", "CM"],
        "LW": ["LW", "LM", "ST"],
        "RW": ["RW", "RM", "ST"],
        "ST": ["ST", "CF", "LW", "RW"]
    }
    
    compatible_positions = position_groups.get(target_position, [target_position])
    best_player = None
    best_rating = -1
    
    # First try to find players with exact position match
    for player in available_players:
        if player['position'] == target_position and player['rating'] > best_rating:
            best_player = player
            best_rating = player['rating']
    
    # If no exact match, try compatible positions
    if not best_player:
        for pos in compatible_positions:
            for player in available_players:
                if player['position'] == pos and player['rating'] > best_rating:
                    best_player = player
                    best_rating = player['rating']
    
    return best_player

def initialize_formation(squad, formation, user_control=False):
    formation_positions = {
        "4-3-3": ["GK", "LB", "CB", "CB", "RB", "CM", "CM", "CM", "LW", "ST", "RW"],
        "4-3-3 Holding": ["GK", "LB", "CB", "CB", "RB", "CDM", "CM", "CM", "LW", "ST", "RW"],
        "4-3-3 Attack": ["GK", "LB", "CB", "CB", "RB", "CM", "CM", "CAM", "LW", "ST", "RW"],
        "4-3-3 False 9": ["GK", "LB", "CB", "CB", "RB", "CM", "CM", "CM", "LW", "CF", "RW"],
        "4-4-2": ["GK", "LB", "CB", "CB", "RB", "LM", "CM", "CM", "RM", "ST", "ST"],
        "4-2-3-1": ["GK", "LB", "CB", "CB", "RB", "CDM", "CDM", "CAM", "LM", "ST", "RM"],
        "3-5-2": ["GK", "CB", "CB", "CB", "LM", "CM", "CM", "CM", "RM", "ST", "ST"]
    }
    # Reset all players' status
    for player in squad:
        player['is_starting'] = False
        player['formation_position'] = None
    if user_control:
        print(f"\n{Colors.BOLD}{Colors.CYAN}Select your Starting XI for formation: {formation}{Colors.RESET}")
        available_players = squad.copy()
        for pos in formation_positions[formation]:
            print(f"\n{Colors.BOLD}{Colors.WHITE}Select player for {pos}:{Colors.RESET}")
            candidates = [p for p in available_players if p['position'] == pos or (pos in ['CB','CM','ST'] and p['position'] in [pos, 'CDM', 'CAM', 'CF', 'LW', 'RW', 'LM', 'RM'])]
            if not candidates:
                candidates = available_players  # fallback: show all
            for i, p in enumerate(candidates, 1):
                print(f"{i}. {p['name']} ({p['position']}, {p['rating']})")
            while True:
                try:
                    sel = int(input(f"Enter number for {pos}: ")) - 1
                    if 0 <= sel < len(candidates):
                        chosen = candidates[sel]
                        chosen['formation_position'] = pos
                        chosen['is_starting'] = True
                        available_players.remove(chosen)
                        break
                    else:
                        print("Invalid selection!")
                except ValueError:
                    print("Please enter a valid number!")
    else:
        # AI/auto: pick best OVR for each position, skipping injured players
        available_players = [{
            'name': p['name'],
            'position': p['position'],
            'rating': p['rating'],
            'age': p.get('age', 25),
            'potential': p.get('potential', p['rating'])
        } for p in squad if p.get('injury_days', 0) <= 0]
        for pos in formation_positions[formation]:
            best_player = get_best_player_for_position(available_players, pos)
            if best_player:
                for player in squad:
                    if player['name'] == best_player['name']:
                        player['formation_position'] = pos
                        player['is_starting'] = True
                        break
                available_players = [p for p in available_players if p['name'] != best_player['name']]
    # Add age/potential if not present
    for player in squad:
        if 'age' not in player:
            if player['rating'] >= 85:
                player['age'] = random.randint(24, 29)
            elif player['rating'] >= 80:
                player['age'] = random.randint(23, 28)
            elif player['rating'] >= 75:
                player['age'] = random.randint(21, 26)
            elif player['rating'] >= 70:
                player['age'] = random.randint(19, 24)
            else:
                player['age'] = random.randint(18, 22)
        if 'potential' not in player:
            player['potential'] = generate_player_potential(player)
    auto_assign_captain_and_set_pieces(squad)
    return squad


def auto_assign_captain_and_set_pieces(squad):
    """Ensure exactly one captain per squad and auto-assign set-piece takers.

    - If no captain exists, pick the best starting player (age >= 24 preferred,
      then highest rating) as captain.
    - If multiple captains exist, keep the highest-rated starter as captain and
      demote the rest.
    - Auto-assign penalty_taker / free_kick_taker / corner_taker to the best
      available starter for a suitable position if none is designated yet.
    """
    starters = [p for p in squad if p.get("is_starting", False)]
    if not starters:
        starters = list(squad)

    def best_for_positions(positions):
        eligible = [p for p in starters if p.get("position") in positions]
        eligible.sort(key=lambda p: p.get("rating", 0), reverse=True)
        return eligible[0] if eligible else None

    # --- Captain: exactly one ---
    captains = [p for p in squad if p.get("captain")]
    if not captains:
        # Prefer an experienced starter (age >= 24), else best starter
        experienced = [p for p in starters if int(p.get("age", 25) or 25) >= 24]
        pick = (experienced or starters)
        pick.sort(key=lambda p: p.get("rating", 0), reverse=True)
        pick[0]["captain"] = True
    elif len(captains) > 1:
        captains.sort(key=lambda p: p.get("rating", 0), reverse=True)
        for p in captains[1:]:
            p["captain"] = False

    # --- Set-piece takers (one per type; a player can hold several) ---
    pen = best_for_positions(["ST", "CF", "CAM", "CM"])
    if pen and not any(p.get("penalty_taker") for p in squad):
        pen["penalty_taker"] = True

    fk = best_for_positions(["CAM", "CM", "ST", "LW", "RW"])
    if fk and not any(p.get("free_kick_taker") for p in squad):
        fk["free_kick_taker"] = True

    corner = best_for_positions(["LM", "LW", "RM", "RW", "CM"])
    if corner and not any(p.get("corner_taker") for p in squad):
        corner["corner_taker"] = True

    return squad


def substitute_players(squad, current_formation):
    print(f"\n{Colors.BOLD}{Colors.CYAN}🔄 Edit Team{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 60)
    
    # First display current formation with players
    print(f"\n{Colors.BOLD}{Colors.WHITE}Current Team Setup:{Colors.RESET}")
    
    # Initialize formation if needed
    if not any('is_starting' in p for p in squad):
        squad = initialize_formation(squad, current_formation)
    
    # Sort squad to ensure starting XI are first
    squad.sort(key=lambda x: (not x.get('is_starting', False), -x['rating']))
    
    # Display current formation
    display_formation(squad, current_formation)
    
    # Show full squad with numbers
    print(f"\n{Colors.BOLD}{Colors.WHITE}Full Squad List:{Colors.RESET}")
    print(f"{Colors.CYAN}-" * 80)
    print(f"{Colors.BOLD}{Colors.WHITE}{'No.':<3} | {'Name':<20} | {'Position':<8} | {'Rating':<6} | {'Formation Position':<17} | {'Status':<10}{Colors.RESET}")
    print(f"{Colors.CYAN}-" * 80)
    
    # Display all players with their status
    for i, player in enumerate(squad, 1):
        status = f"{Colors.GREEN}Starting XI{Colors.RESET}" if player.get('is_starting', False) else f"{Colors.YELLOW}Bench{Colors.RESET}"
        form_pos = player.get('formation_position', 'N/A')
        name = player['name'][:20].ljust(20)
        position = player['position'].ljust(8)
        rating = str(player['rating']).ljust(6)
        form_pos = str(form_pos).ljust(17)
        print(f"{i:<3} | {name} | {position} | {rating} | {form_pos} | {status}")
    
    # Get player to substitute out
    while True:
        try:
            out_idx = int(input(f"\n{Colors.BOLD}Enter player number to substitute OUT (0 to cancel): {Colors.RESET}")) - 1
            if out_idx == -1:  # User entered 0
                return squad
            if 0 <= out_idx < len(squad):
                player_out = squad[out_idx]
                if not player_out.get('is_starting', False):
                    print(f"{Colors.RED}❌ This player is not in the Starting XI!{Colors.RESET}")
                    continue
                break
            print(f"{Colors.RED}❌ Invalid player number!{Colors.RESET}")
        except ValueError:
            print(f"{Colors.RED}❌ Please enter a valid number!{Colors.RESET}")
    
    # Get player to substitute in
    print(f"\n{Colors.BOLD}Select player to substitute IN for {player_out['name']} ({player_out.get('formation_position', 'N/A')}):{Colors.RESET}")
    print(f"\n{Colors.BOLD}Available substitutes:{Colors.RESET}")
    for i, player in enumerate(squad, 1):
        if not player.get('is_starting', False):
            print(f"{Colors.WHITE}{i}. {player['name']} ({player['position']}, {player['rating']}){Colors.RESET}")
    
    while True:
        try:
            in_idx = int(input(f"\n{Colors.BOLD}Enter player number to substitute IN (0 to cancel): {Colors.RESET}")) - 1
            if in_idx == -1:  # User entered 0
                return squad
            if 0 <= in_idx < len(squad):
                player_in = squad[in_idx]
                if player_in.get('is_starting', False):
                    print(f"{Colors.RED}❌ This player is already in the Starting XI!{Colors.RESET}")
                    continue
                break
            print(f"{Colors.RED}❌ Invalid player number!{Colors.RESET}")
        except ValueError:
            print(f"{Colors.RED}❌ Please enter a valid number!{Colors.RESET}")
    
    # Confirm substitution
    print(f"\n{Colors.BOLD}Confirm substitution:{Colors.RESET}")
    print(f"{Colors.WHITE}OUT: {player_out['name']} ({player_out['position']}, {player_out['rating']}) - {player_out.get('formation_position', 'N/A')}{Colors.RESET}")
    print(f"{Colors.WHITE}IN: {player_in['name']} ({player_in['position']}, {player_in['rating']}){Colors.RESET}")
    
    confirm = input(f"\n{Colors.BOLD}Confirm substitution? (y/n): {Colors.RESET}").lower()
    if confirm == 'y':
        # Swap formation positions and starting status
        player_in['formation_position'] = player_out['formation_position']
        player_out['formation_position'] = None
        player_in['is_starting'] = True
        player_out['is_starting'] = False
        
        # Re-sort the squad to maintain starting XI first
        squad.sort(key=lambda x: (not x.get('is_starting', False), -x['rating']))
        
        print(f"\n{Colors.BRIGHT_GREEN}✅ Substitution complete: {player_out['name']} OUT ↔️ {player_in['name']} IN{Colors.RESET}")
        
        # Show updated formation
        print(f"\n{Colors.BOLD}{Colors.WHITE}Updated Team Setup:{Colors.RESET}")
        display_formation(squad, current_formation)
        
        # Show updated squad list
        print(f"\n{Colors.BOLD}{Colors.WHITE}Updated Squad List:{Colors.RESET}")
        print(f"{Colors.CYAN}-" * 80)
        print(f"{Colors.BOLD}{Colors.WHITE}{'No.':<3} | {'Name':<20} | {'Position':<8} | {'Rating':<6} | {'Formation Position':<17} | {'Status':<10}{Colors.RESET}")
        print(f"{Colors.CYAN}-" * 80)
        for i, player in enumerate(squad, 1):
            status = f"{Colors.GREEN}Starting XI{Colors.RESET}" if player.get('is_starting', False) else f"{Colors.YELLOW}Bench{Colors.RESET}"
            form_pos = player.get('formation_position', 'N/A')
            name = player['name'][:20].ljust(20)
            position = player['position'].ljust(8)
            rating = str(player['rating']).ljust(6)
            form_pos = str(form_pos).ljust(17)
            print(f"{i:<3} | {name} | {position} | {rating} | {form_pos} | {status}")
    
    return squad

def play_season(teams, managed_team=None):
    if len(teams) < 2:
        print(f"{Colors.RED}❌ Not enough teams in the league to simulate a season! Need at least 2 teams.{Colors.RESET}")
        return {'table': {}, 'current_week': 0, 'matchweeks': []}

    fixtures = []
    n = len(teams)
    rounds = n - 1
    matchweeks = []

    # Initialize season stats
    table = {team: {
        "pts": 0, "W": 0, "D": 0, "L": 0, "GF": 0, "GA": 0,
        "form": [], "last_5": "-" * 5
    } for team in teams}

    # Generate fixtures
    for round_num in range(rounds * 2):  # Home + Away
        week = []
        for i in range(n // 2):
            home = teams[i]
            away = teams[n - 1 - i]
            if round_num >= rounds:
                home, away = away, home  # switch home/away for reverse leg
            week.append((home, away))
        teams.insert(1, teams.pop())
        matchweeks.append(week)

    def update_form(team, result):
        table[team]["form"].append(result)
        if len(table[team]["form"]) > 5:
            table[team]["form"].pop(0)
        table[team]["last_5"] = "".join(table[team]["form"][-5:])

    def simulate_match(home, away):
        # Home advantage factor
        home_advantage = 0.2
        
        # Calculate team strength based on average player rating with position weighting
        def get_team_strength(team_name):
            for league_teams in real_squads.values():
                if team_name in league_teams:
                    players = league_teams[team_name]
                    if players:
                        # Calculate weighted average based on player positions
                        total_weight = 0
                        weighted_sum = 0
                        for player in players:
                            # Give more weight to attacking players and key positions
                            if player['position'] in ['ST', 'CF', 'LW', 'RW']:
                                weight = 1.2
                            elif player['position'] in ['CAM', 'CM']:
                                weight = 1.1
                            elif player['position'] in ['CB', 'GK']:
                                weight = 1.0
                            else:
                                weight = 0.9
                            weighted_sum += player['rating'] * weight
                            total_weight += weight
                        return weighted_sum / total_weight
                    else:
                        return 70  # Default rating if no players found
            return 70  # Default rating if team not found

        # Get team strengths
        home_strength = get_team_strength(home)
        away_strength = get_team_strength(away)
        
        # Apply home advantage
        home_strength *= (1 + home_advantage)
        
        # Calculate strength difference
        strength_diff = (home_strength - away_strength) / 100
        
        # Base probabilities adjusted by team strength difference
        home_goals = max(0, min(5, int(random.gauss(
            1.2 + strength_diff * 1.5,  # Mean goals increases with strength difference
            0.9  # Standard deviation
        ))))
        
        away_goals = max(0, min(4, int(random.gauss(
            1.0 - strength_diff * 1.5,  # Mean goals decreases with strength difference
            0.9  # Standard deviation
        ))))
        
        # If this is the managed team's match, give them a slight boost
        if managed_team in [home, away]:
            if managed_team == home:
                home_goals = max(0, min(5, int(random.gauss(
                    1.3 + strength_diff * 1.8,  # Increased mean and strength impact
                    0.9
                ))))
            else:
                away_goals = max(0, min(4, int(random.gauss(
                    1.2 - strength_diff * 1.2,  # Better chance as away team
                    0.9
                ))))
        
        return home_goals, away_goals

    print(f"\n{Colors.BOLD}{Colors.CYAN}📅 Season Schedule{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 60)

    current_week = 0
    while current_week < len(matchweeks):
        print(f"\n{Colors.BOLD}{Colors.WHITE}Matchweek {current_week + 1}{Colors.RESET}")
        print(f"{Colors.CYAN}-" * 30)
        
        for home, away in matchweeks[current_week]:
            home_goals, away_goals = simulate_match(home, away)
            
            # Update table
            table[home]["GF"] += home_goals
            table[home]["GA"] += away_goals
            table[away]["GF"] += away_goals
            table[away]["GA"] += home_goals
            
            if home_goals > away_goals:
                table[home]["pts"] += 3
                table[home]["W"] += 1
                table[away]["L"] += 1
                update_form(home, "W")
                update_form(away, "L")
            elif away_goals > home_goals:
                table[away]["pts"] += 3
                table[away]["W"] += 1
                table[home]["L"] += 1
                update_form(home, "L")
                update_form(away, "W")
            else:
                table[home]["pts"] += 1
                table[away]["pts"] += 1
                table[home]["D"] += 1
                table[away]["D"] += 1
                update_form(home, "D")
                update_form(away, "D")
            
            # Show detailed result for managed team's matches
            if managed_team in [home, away]:
                print(f"{Colors.MAGENTA}🎯 {home} {home_goals} - {away_goals} {away}{Colors.RESET}")
            else:
                print(f"{Colors.WHITE}{home} {home_goals} - {away_goals} {away}{Colors.RESET}")

        # Show table after every 5 matchweeks or if it's the last matchweek
        if (current_week + 1) % 5 == 0 or current_week == len(matchweeks) - 1:
            show_table(table, managed_team)
            input_value = input(f"\n{Colors.BOLD}Press Enter to continue or 'q' to quit to menu: {Colors.RESET}").lower()
            if input_value == 'q':
                return {'table': table, 'current_week': current_week, 'matchweeks': matchweeks}
        
        current_week += 1

    # After season is complete, process player development for managed team
    if managed_team:
        for league_name_iter, league_teams in real_squads.items():
            if managed_team in league_teams:
                # Pass managed_team and its league to apply_season_growth.
                # is_managed=True so the managed club runs the manual contract
                # system instead of auto-renewing expiring contracts.
                apply_season_growth(
                    league_teams[managed_team],
                    managed_team,
                    league_name_iter,
                    is_managed=True,
                )
                break
    
    return {'table': table, 'current_week': current_week, 'matchweeks': matchweeks}

def show_table(table, highlight_team=None):
    print(f"\n{Colors.BOLD}{Colors.CYAN}🏆 League Table{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 80)
    print(f"{Colors.BOLD}{Colors.WHITE}{'Pos':>3} {'Team':<25} {'Pts':>3} {'P':>3} {'W':>3} {'D':>3} {'L':>3} {'GF':>3} {'GA':>3} {'GD':>4} {'Form':<5}{Colors.RESET}")
    print(f"{Colors.CYAN}-" * 80)
    
    sorted_teams = sorted(
        table.items(),
        key=lambda x: (-x[1]["pts"], -(x[1]["GF"] - x[1]["GA"]), -x[1]["GF"])
    )
    
    for pos, (team, stats) in enumerate(sorted_teams, 1):
        games_played = stats['W'] + stats['D'] + stats['L']
        goal_diff = stats['GF'] - stats['GA']
        
        # Highlight the managed team
        team_name = team
        if highlight_team and team == highlight_team:
            team_name = f"{Colors.BRIGHT_GREEN}➡️ {team}{Colors.RESET}"
        else:
            team_name = f"{Colors.WHITE}{team}{Colors.RESET}" # Ensure other teams are white
        
        # Colorize form based on result
        colored_form = "".join([
            f"{Colors.GREEN}W{Colors.RESET}" if r == 'W' else 
            f"{Colors.YELLOW}D{Colors.RESET}" if r == 'D' else 
            f"{Colors.RED}L{Colors.RESET}" for r in stats['form']
        ])

        # Calculate the padding width for the 'Form' column to avoid ValueError
        form_padding_width = 5 + len(Colors.RESET)*2 * 5 

        print(
            f"{pos:>3} {team_name:<34} {stats['pts']:>3} {games_played:>3} "
            f"{stats['W']:>3} {stats['D']:>3} {stats['L']:>3} {stats['GF']:>3} "
            f"{stats['GA']:>3} {goal_diff:>4} {colored_form:<{form_padding_width}}"
        )

def simulate_next_match(season_data, managed_team):
    if not season_data or 'current_week' not in season_data or 'matchweeks' not in season_data:
        return None

    current_week = season_data['current_week']
    matchweeks = season_data['matchweeks']
    
    if current_week >= len(matchweeks):
        print(f"\n{Colors.YELLOW}Season is complete!{Colors.RESET}")
        return None

    print(f"\n{Colors.BOLD}{Colors.CYAN}⚽ Next Match Simulation{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 60)
    
    # Find managed team's match
    managed_match = None
    for home, away in matchweeks[current_week]:
        if managed_team in [home, away]:
            managed_match = (home, away)
            break
    
    if not managed_match:
        print(f"{Colors.YELLOW}No match found for your team this week!{Colors.RESET}")
        return None
    
    home, away = managed_match
    print(f"\n{Colors.BOLD}{Colors.WHITE}Upcoming Match: {home} vs {away}{Colors.RESET}")
    
    # Show current form
    if 'table' in season_data:
        print(f"\n{Colors.BOLD}{Colors.CYAN}Current Form:{Colors.RESET}")
        if home in season_data['table']:
            home_form = "".join([
                f"{Colors.GREEN}W{Colors.RESET}" if r == 'W' else 
                f"{Colors.YELLOW}D{Colors.RESET}" if r == 'D' else 
                f"{Colors.RED}L{Colors.RESET}" for r in season_data['table'][home]['form']
            ])
            print(f"{home}: {home_form}")
        if away in season_data['table']:
            away_form = "".join([
                f"{Colors.GREEN}W{Colors.RESET}" if r == 'W' else 
                f"{Colors.YELLOW}D{Colors.RESET}" if r == 'D' else 
                f"{Colors.RED}L{Colors.RESET}" for r in season_data['table'][away]['form']
            ])
            print(f"{away}: {away_form}")
    
    input(f"\n{Colors.BOLD}Press Enter to simulate the match...{Colors.RESET}")
    
    # Simulate match
    def simulate_match(home, away):
        home_advantage = 0.2
        def get_team_strength(team_name):
            for league_teams in real_squads.values():
                if team_name in league_teams:
                    players = league_teams[team_name]
                    if players:
                        return sum(p['rating'] for p in players) / len(players)
            return 70
        
        home_strength = get_team_strength(home) * (1 + home_advantage)
        away_strength = get_team_strength(away)
        
        home_goals = max(0, min(5, int(random.gauss(home_strength/20, 1))))
        away_goals = max(0, min(4, int(random.gauss(away_strength/22, 1))))
        return home_goals, away_goals
    
    home_goals, away_goals = simulate_match(home, away)
    
    print(f"\n{Colors.BOLD}{Colors.WHITE}⚽ Final Score:{Colors.RESET}")
    print(f"{Colors.GREEN}🏠 {home} {home_goals} - {away_goals} {away} 🏃{Colors.RESET}")
    
    # Update season data
    if 'table' in season_data:
        table = season_data['table']
        # Update stats
        table[home]["GF"] += home_goals
        table[home]["GA"] += away_goals
        table[away]["GF"] += away_goals
        table[away]["GA"] += home_goals
        
        if home_goals > away_goals:
            table[home]["pts"] += 3
            table[home]["W"] += 1
            table[away]["L"] += 1
            table[home]["form"].append("W")
            table[away]["form"].append("L")
        elif away_goals > home_goals:
            table[away]["pts"] += 3
            table[away]["W"] += 1
            table[home]["L"] += 1
            table[home]["form"].append("L")
            table[away]["form"].append("W")
        else:
            table[home]["pts"] += 1
            table[away]["pts"] += 1
            table[home]["D"] += 1
            table[away]["D"] += 1
            table[home]["form"].append("D")
            table[away]["form"].append("D")
        
        # Update last 5 games form
        for team in [home, away]:
            if len(table[team]["form"]) > 5:
                table[team]["form"] = table[team]["form"][-5:]
            table[team]["last_5"] = "".join(table[team]["form"])
    
    # Increment current week
    season_data['current_week'] = current_week + 1
    
    return season_data

def generate_transfer_news(buying_team, selling_team, player, fee):
    """Generate a news headline for a transfer"""
    headlines = [
        f"OFFICIAL: {buying_team} sign {player['name']} from {selling_team} for ${fee/1000000:.1f}M!",
        f"DONE DEAL: {player['name']} completes ${fee/1000000:.1f}M move to {buying_team}",
        f"TRANSFER: {player['name']} joins {buying_team} in ${fee/1000000:.1f}M deal",
        f"{buying_team} secure the signing of {player['name']} for ${fee/1000000:.1f}M",
        f"Breaking: {player['name']} leaves {selling_team} for {buying_team} in ${fee/1000000:.1f}M transfer"
    ]
    return random.choice(headlines)

def calculate_player_value(player):
    """Calculate a realistic transfer value for a player based on FC 24/25 value ranges"""
    rating = player['rating']
    age = player.get('age', 25)
    potential = player.get('potential', rating)
    position = player.get('position', 'ST')

    # Base value calculation based on rating (adjusted to FC 24/25 ranges)
    if rating >= 91:  # World class (Haaland, Mbappe level)
        base_value = 120000000 # Increased base for top tier
    elif rating >= 89:  # Elite (De Bruyne, Kane level)
        base_value = 90000000
    elif rating >= 87:  # Top tier (Bruno Fernandes level)
        base_value = 70000000
    elif rating >= 85:  # Very good (Kimmich level)
        base_value = 50000000
    elif rating >= 83:  # Good (Gabriel Jesus level)
        base_value = 40000000
    elif rating >= 80:  # Above average
        base_value = 30000000
    elif rating >= 77:  # Decent
        base_value = 18000000
    elif rating >= 75:  # Average
        base_value = 10000000
    else:  # Below average
        base_value = 5000000

    # Age factor (more dramatic effect on value for young players)
    if age <= 18: # Wonderkids
        if rating >= 80: # Exceptionally high-rated wonderkids
            age_factor = 2.5
        elif rating >= 75: # Promising wonderkids
            age_factor = 2.0
        else:
            age_factor = 1.8
    elif age <= 21:
        if rating >= 85:  # Young superstar
            age_factor = 1.9
        elif rating >= 80:  # Top young talent
            age_factor = 1.7
        else:
            age_factor = 1.5
    elif age <= 23:
        if rating >= 85:
            age_factor = 1.6
        else:
            age_factor = 1.4
    elif age <= 26:  # Prime years approaching
        age_factor = 1.2
    elif age <= 29:  # Prime years
        age_factor = 1.0
    elif age <= 31:
        age_factor = 0.8
    elif age <= 33:
        age_factor = 0.6
    else:
        age_factor = 0.3 # More significant drop for very old players

    # Position factor (based on FC 24/25 market trends)
    position_factors = {
        'ST': 1.4,    # Strikers most expensive
        'LW': 1.3,    # Wingers very valuable
        'RW': 1.3,
        'CAM': 1.2,   # Attacking midfielders
        'CM': 1.1,    # Central midfielders
        'CDM': 1.0,   # Defensive midfielders
        'CB': 1.1,    # Center backs
        'LB': 0.9,    # Full backs
        'RB': 0.9,
        'GK': 0.8     # Goalkeepers generally cheaper
    }
    position_factor = position_factors.get(position, 1.0)

    # Potential factor (more dramatic impact for young players, less for older)
    potential_diff = potential - rating
    if age <= 21:
        if potential_diff >= 10:
            potential_factor = 2.5 # Huge boost for high potential wonderkids
        elif potential_diff >= 7:
            potential_factor = 2.0
        elif potential_diff >= 5:
            potential_factor = 1.7
        elif potential_diff > 0:
            potential_factor = 1.4
        else: # Potential <= rating for young players
            potential_factor = 0.9 # Small penalty if potential is low for young player
    elif age <= 26:
        if potential_diff >= 7:
            potential_factor = 1.6
        elif potential_diff >= 5:
            potential_factor = 1.4
        elif potential_diff > 0:
            potential_factor = 1.2
        else:
            potential_factor = 0.9
    else:
        if potential_diff >= 5:
            potential_factor = 1.1
        elif potential_diff > 0:
            potential_factor = 1.05
        else: # Older players, potential <= rating
            potential_factor = 0.8 # Larger penalty for older players nearing decline

    # Calculate initial value with main factors
    value = int(base_value * age_factor * position_factor * potential_factor)

    # Additional modifiers for specific cases and value floors
    if rating >= 90 and age <= 23:  # Elite young world class (Mbappe, Haaland, Bellingham at peak young form)
        value = max(value, 150000000) # Ensure very high minimum value
    elif rating >= 87 and age <= 20:  # Top tier wonder kids
        value = max(value, 120000000)
    elif rating >= 85 and age <= 22:  # Very strong young talents
        value = max(value, 80000000)
    elif rating >= 83 and age <= 24: # Good young talents
        value = max(value, 50000000)

    # Apply value depreciation for older players based on age and rating
    if age > 30 and rating < 85:
        value = int(value * 0.8) # Significant but consistent depreciation
    elif age > 32:
        value = int(value * 0.65) # Even steeper, consistent depreciation
    
    # Value caps based on rating ranges (to prevent unrealistic values)
    if rating >= 91:
        value = min(value, 200000000)  # Max value cap
    elif rating >= 88:
        value = min(value, 160000000)
    elif rating >= 85:
        value = min(value, 120000000)
    elif rating >= 82:
        value = min(value, 80000000)
    elif rating >= 79:
        value = min(value, 50000000)
    else:
        value = min(value, 30000000)

    # Minimum value threshold
    value = max(value, 500000)  # Minimum 0.5M value

    return value

def simulate_ai_transfers(league_name, managed_team, transfer_window_days=30, quiet=False):
    """Run needs-, status- and budget-aware AI transfers without touching the managed club.

    Clubs only sign players they can afford, who fit a squad need, and who are
    willing to join a club of that stature; elite clubs get first pick of elite
    talent, so a superstar never ends up at a third-division side.
    """
    if not quiet:
        print(f"{Colors.CYAN}AI clubs are assessing squad needs and transfer budgets...{Colors.RESET}")
    transfers = []
    all_teams = {}
    for current_league, teams in real_squads.items():
        for team_name, players in teams.items():
            all_teams[team_name] = {"players": players, "league": current_league}

    wealthy_clubs = {
        "Manchester City", "PSG", "Real Madrid", "Manchester United",
        "Bayern München", "Liverpool", "Chelsea", "Barcelona", "Arsenal"
    }
    protected_talents = {
        "Lamine Yamal", "Gavi", "Pedri", "Bellingham", "Musiala",
        "Alejandro Balde", "Pau Cubarsí", "Endrick", "Warren Zaïre-Emery",
        "Florian Wirtz", "Xavi Simons", "Kobbie Mainoo"
    }

    # Spent budget per club this window so a club's moves deplete its funds.
    spent_by_club = {}
    moved_players = set()

    reputation_cache = {}

    def club_reputation(club, league):
        key = (club, league)
        if key in reputation_cache:
            return reputation_cache[key]
        tier = LEAGUE_DIVISION_TIERS.get(league, 3)
        prestige = {1: 85, 2: 68, 3: 52, 4: 38, 5: 28}.get(tier, 50)
        if club in wealthy_clubs:
            prestige = max(prestige, 92)
        reputation = prestige + max(0, min(10, (get_team_strength(club) - 70) / 3))
        reputation_cache[key] = reputation
        return reputation

    for day in range(max(0, int(transfer_window_days))):
        for buying_team, buyer_data in all_teams.items():
            if buying_team == managed_team or random.random() >= 0.012:
                continue
            buyer_players = buyer_data["players"]
            counts = {}
            for player in buyer_players:
                pos = player.get("position", "CM")
                counts[pos] = counts.get(pos, 0) + 1
            target_position = min(("GK", "CB", "CM", "ST"), key=lambda pos: counts.get(pos, 0))

            buyer_league = buyer_data["league"]
            budget = effective_team_budget(buyer_league, buying_team) * 1_000_000
            budget -= spent_by_club.get(buying_team, 0)
            if budget <= 0:
                continue
            reputation = club_reputation(buying_team, buyer_league)

            targets = []
            for selling_team, seller_data in all_teams.items():
                if selling_team == buying_team or selling_team == managed_team:
                    continue
                for player in list(seller_data["players"]):
                    if player.get("position") != target_position:
                        continue
                    rating = int(player.get("rating", 0))
                    age = int(player.get("age", 25))
                    potential = int(player.get("potential", rating))
                    if player.get("name") in moved_players:
                        continue
                    # A player of this level only joins a club of matching stature.
                    if rating >= 80:
                        required_reputation = rating - 8
                    else:
                        required_reputation = max(0, rating - 18) if age <= 24 else max(0, rating - 14)
                    if reputation < required_reputation:
                        continue
                    if rating >= 87 and buying_team not in wealthy_clubs:
                        continue
                    if player.get("name") in protected_talents and buying_team not in wealthy_clubs:
                        continue
                    if age <= 21 and potential >= 88 and buying_team not in wealthy_clubs:
                        continue
                    value = calculate_player_value(player)
                    if value > budget * (0.75 if buying_team in wealthy_clubs else 0.55):
                        continue
                    # Prefer targets who improve the squad, but allow affordable depth signings.
                    score = rating + max(0, potential - rating) * 0.25
                    if counts.get(target_position, 0) < 2:
                        score += 8
                    # Bigger clubs outcompete smaller ones for the same player.
                    score += reputation / 20
                    targets.append((score, player, selling_team, value))

            if not targets:
                continue
            targets.sort(key=lambda item: item[0], reverse=True)
            shortlist = targets[:min(5, len(targets))]
            _, player, selling_team, fee = random.choice(shortlist)
            if fee > budget:
                continue
            seller_data = all_teams[selling_team]
            try:
                seller_data["players"].remove(player)
            except ValueError:
                continue
            buyer_players.append(player)
            moved_players.add(player.get("name"))
            spent_by_club[buying_team] = spent_by_club.get(buying_team, 0) + fee
            transfers.append({
                "day": day + 1, "player": player.get("name", "Unknown"),
                "from": selling_team, "to": buying_team, "fee": fee,
                "position": player.get("position", "N/A")
            })
    return transfers


def estimate_weekly_wage(player):
    """Estimate a player's weekly wage in the game's dollar economy."""
    rating = int(player.get("rating", 60))
    age = int(player.get("age", 25))
    value = calculate_player_value(player)
    wage = max(1500, int(value * 0.00018))
    if age <= 21 and int(player.get("potential", rating)) - rating >= 8:
        wage = int(wage * 1.12)
    return min(wage, 900000)


def negotiate_player_contract(player, buying_team, transfer_fee=0):
    """Negotiate contract length and wage before a signing is completed."""
    suggested_wage = estimate_weekly_wage(player)
    print(f"\n{Colors.BOLD}{Colors.CYAN}Contract Negotiations — {player['name']}{Colors.RESET}")
    print(f"Suggested wage: ${suggested_wage:,.0f}/week")
    print("Contract length: 1–5 seasons")
    try:
        years = int(input("Offer contract length (seasons): ").strip())
        if not 1 <= years <= 5:
            print("Contract length must be between 1 and 5 seasons.")
            return False, None
        wage_text = input(f"Offer weekly wage in dollars [Enter for ${suggested_wage:,.0f}]: ").strip()
        wage = int(float(wage_text)) if wage_text else suggested_wage
        if wage <= 0:
            print("Wage must be greater than zero.")
            return False, None
    except (ValueError, EOFError):
        print("Invalid contract offer.")
        return False, None

    # Players judge offers against their expected wage and career stage.
    expected = suggested_wage
    wage_ratio = wage / expected
    acceptance = 0.0
    if wage_ratio >= 1.0:
        acceptance = min(0.98, 0.72 + (wage_ratio - 1.0) * 0.22)
    elif wage_ratio >= 0.85:
        acceptance = 0.52
    elif wage_ratio >= 0.70:
        acceptance = 0.25
    if years >= 3:
        acceptance += 0.06
    if years == 1 and int(player.get("age", 25)) <= 23:
        acceptance -= 0.08
    if random.random() <= max(0.05, min(0.98, acceptance)):
        player["contract_years"] = years
        player["weekly_wage"] = wage
        player["contract_club"] = buying_team
        print(f"{Colors.GREEN}Contract agreed: {years} season(s), ${wage:,.0f}/week.{Colors.RESET}")
        return True, {"years": years, "weekly_wage": wage}
    print(f"{Colors.RED}The player rejected the contract terms.{Colors.RESET}")
    return False, None


def migrate_player_contract(player, club_name):
    """Add contract data to legacy players without changing football attributes."""
    if not isinstance(player, dict):
        return
    rating = int(player.get("rating", 60) or 60)
    age = int(player.get("age", 25) or 25)
    if not isinstance(player.get("contract_years"), int):
        if age >= 32:
            years = 1
        elif age <= 21:
            years = 3
        elif rating >= 85:
            years = 2
        else:
            years = 2
        player["contract_years"] = years
    if not isinstance(player.get("weekly_wage"), (int, float)) or player.get("weekly_wage", 0) <= 0:
        player["weekly_wage"] = estimate_weekly_wage(player)
    player.setdefault("contract_club", club_name)
    player.setdefault("contract_status", "Active")
    player.setdefault("morale", 60)
    player.setdefault("captain", False)
    player.setdefault("penalty_taker", False)
    player.setdefault("free_kick_taker", False)
    player.setdefault("corner_taker", False)


def initialize_contracts_for_all_teams():
    for league_teams in real_squads.values():
        for club_name, players in league_teams.items():
            for player in players:
                migrate_player_contract(player, club_name)


def contract_management(squad, managed_team):
    """Dashboard and renewal flow for the managed club."""
    while True:
        print(f"\n{Colors.BOLD}{Colors.CYAN}📑 CONTRACT MANAGEMENT — {managed_team}{Colors.RESET}")
        print("=" * 76)
        if not squad:
            print("No players found in this squad.")
            return squad
        for player in squad:
            migrate_player_contract(player, managed_team)
        ordered = sorted(squad, key=lambda p: (p.get("contract_years", 0), -p.get("rating", 0), p.get("name", "")))
        total_wage = sum(float(p.get("weekly_wage", 0)) for p in squad)
        expiring = sum(1 for p in squad if int(p.get("contract_years", 0)) <= 1)
        print(f"Players: {len(squad)} | Weekly wage bill: ${total_wage:,.0f} | Expiring within 1 season: {expiring}")
        print("\n#  Player                         Pos  OVR  Age  Years left   Weekly wage")
        print("-" * 76)
        for i, player in enumerate(ordered, 1):
            years = int(player.get("contract_years", 0))
            status = "EXPIRING" if years <= 1 else f"{years} season(s)"
            print(f"{i:>2}. {player.get('name','Unknown')[:28]:<28} {player.get('position','-'):<4} {player.get('rating',0):>3}  {player.get('age',0):>3}  {status:<11} ${player.get('weekly_wage',0):>10,.0f}")
        print("\n[1] Renew a contract  [2] Expiring contracts only  [0] Back")
        choice = input("Choose: ").strip()
        if choice == "0":
            return squad
        if choice == "2":
            expiring_players = [p for p in ordered if int(p.get("contract_years", 0)) <= 1]
            if not expiring_players:
                print("No contracts are expiring within one season.")
            else:
                for p in expiring_players:
                    print(f"• {p.get('name')} — {p.get('contract_years')} season(s) left, ${p.get('weekly_wage',0):,.0f}/week")
            input("Press Enter to continue...")
            continue
        if choice == "1":
            try:
                number = int(input("Player number from the list: ").strip())
                if not 1 <= number <= len(ordered):
                    print("Invalid player number.")
                    continue
                player = ordered[number - 1]
                current_wage = int(player.get("weekly_wage", estimate_weekly_wage(player)))
                print(f"Renewing {player.get('name')} | Current: {player.get('contract_years')} season(s), ${current_wage:,.0f}/week")
                years = int(input("New contract length (1–5 seasons): ").strip())
                wage = int(float(input(f"New weekly wage [Enter for ${current_wage:,.0f}]: ").strip() or current_wage))
                if not 1 <= years <= 5 or wage <= 0:
                    print("Contract length must be 1–5 seasons and wage must be positive.")
                    continue
                expected = estimate_weekly_wage(player)
                ratio = wage / max(1, expected)
                acceptance = 0.15 if ratio < 0.70 else 0.40 if ratio < 0.85 else 0.68 if ratio < 1.0 else min(0.97, 0.82 + (ratio - 1.0) * 0.15)
                if years >= 3:
                    acceptance += 0.05
                if int(player.get("age", 25)) >= 32 and years >= 3:
                    acceptance -= 0.12
                if random.random() <= max(0.05, min(0.98, acceptance)):
                    player["contract_years"] = years
                    player["weekly_wage"] = wage
                    player["contract_club"] = managed_team
                    player["contract_status"] = "Active"
                    player.pop("contract_last_processed_age", None)
                    print(f"{Colors.GREEN}Renewal agreed: {years} season(s), ${wage:,.0f}/week.{Colors.RESET}")
                else:
                    print(f"{Colors.YELLOW}{player.get('name')} rejected the offer. Try improved terms.{Colors.RESET}")
            except (ValueError, EOFError):
                print("Invalid input; no contract changes were made.")
            input("Press Enter to continue...")
            continue
        print("Invalid option.")


def process_contract_expiries(squad, club_name, quiet=False):
    """Run once per player-age rollover; move expired players to free agents."""
    retained = []
    for player in squad:
        migrate_player_contract(player, club_name)
        age_marker = int(player.get("age", 0))
        if player.get("contract_last_processed_age") != age_marker:
            player["contract_years"] = max(0, int(player.get("contract_years", 1)) - 1)
            player["contract_last_processed_age"] = age_marker
        if int(player.get("contract_years", 0)) <= 0:
            player["contract_status"] = "Free Agent"
            player["former_club"] = club_name
            free_agents.append(player.copy())
            if not quiet:
                print(f"{Colors.YELLOW}Contract expired: {player.get('name')} has left {club_name} and is now a free agent.{Colors.RESET}")
        else:
            retained.append(player)
    return retained


def transfer_market(squad, budget, managed_team, league_name):
    print(f"\n{Colors.BOLD}{Colors.CYAN}💰 Transfer Market{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 60)
    
    # Start AI transfers in background
    ai_transfers = simulate_ai_transfers(league_name, managed_team)
    
    # Keep track of transfer history
    transfer_history = []
    
    # Generate list of available players from other teams
    available_players = []
    for league_name_iter, teams_in_league in real_squads.items():
        for team, players_list in teams_in_league.items():
            if team != managed_team:
                for player_data in players_list:
                    # Ensure age is present for players from other teams
                    if 'age' not in player_data:
                        if player_data['rating'] >= 85:
                            player_data['age'] = random.randint(24, 29)
                        elif player_data['rating'] >= 80:
                            player_data['age'] = random.randint(23, 28)
                        elif player_data['rating'] >= 75:
                            player_data['age'] = random.randint(21, 26)
                        elif player_data['rating'] >= 70:
                            player_data['age'] = random.randint(19, 24)
                        else:
                            player_data['age'] = random.randint(18, 22)

                    # Ensure potential is generated for players from other teams
                    if 'potential' not in player_data:
                        player_data['potential'] = generate_player_potential(player_data)

                    player_value = calculate_player_value(player_data)
                    available_players.append({
                        'name': player_data['name'],
                        'position': player_data['position'],
                        'rating': player_data['rating'],
                        'team': team,
                        'value': player_value,
                        'league': league_name_iter,
                        'age': player_data['age'],
                        'potential': player_data['potential']
                    })
    
    def display_players(players_list, start_idx=0, count=10):
        print(f"\n{Colors.BOLD}{Colors.WHITE}Available Players:{Colors.RESET}")
        print(f"{Colors.CYAN}-" * 130)
        print(f"{Colors.BOLD}{Colors.WHITE}{'No.':<3} | {'Name':<20} | {'POS':<3} | {'AGE':<3} | {'OVR':<3} | {'POT':<3} | {'Value':<14} | {'Team':<20} | {'Status':<15}{Colors.RESET}")
        print(f"{Colors.CYAN}-" * 130)
        
        for i, player in enumerate(players_list[start_idx:start_idx + count], start_idx + 1):
            age = player['age']
            potential = player['potential']
            status = get_player_status(player)
            value_str = f"{Colors.YELLOW}${player['value']:,}{Colors.RESET}"
            print(f"{i:<3} | {player['name']:<20} | {player['position']:<3} | {age:<3} | {player['rating']:<3} | {potential:<3} | {value_str:<14} | {player['team']:<20} | {status}")
        
        return min(len(players_list), start_idx + count)

    def search_players(all_players):
        while True:
            print(f"\n{Colors.BOLD}{Colors.MAGENTA}🔍 Search Players{Colors.RESET}")
            print(f"{Colors.MAGENTA}-" * 60)
            print(f"{Colors.WHITE}1. Search by Name{Colors.RESET}")
            print(f"{Colors.WHITE}2. Search by Position{Colors.RESET}")
            print(f"{Colors.WHITE}3. Search by Rating Range{Colors.RESET}")
            print(f"{Colors.WHITE}4. Search by Age Range{Colors.RESET}")
            print(f"{Colors.WHITE}5. Search by Value Range{Colors.RESET}")
            print(f"{Colors.WHITE}6. Search by Team{Colors.RESET}")
            print(f"{Colors.WHITE}7. Filter by Potential{Colors.RESET}")
            print(f"{Colors.WHITE}8. Sort Players{Colors.RESET}")
            print(f"{Colors.WHITE}9. Reset Filters{Colors.RESET}")
            print(f"{Colors.WHITE}10. Return to Transfer Menu{Colors.RESET}")
            
            choice = input(f"\n{Colors.BOLD}Select search option (1-10): {Colors.RESET}").strip()
        
            if choice == "1":
                name = input(f"{Colors.WHITE}Enter player name to search: {Colors.RESET}").lower()
                return [p for p in all_players if name in p['name'].lower()]
            
            elif choice == "2":
                    positions = {
                        "1": "GK", "2": "CB", "3": "RB", "4": "LB", 
                        "5": "CDM", "6": "CM", "7": "CAM",
                        "8": "RW", "9": "LW", "10": "ST"
                    }
                    print(f"\n{Colors.BOLD}{Colors.WHITE}Select Position:{Colors.RESET}")
                    for num, pos in positions.items():
                        print(f"{Colors.WHITE}{num}. {pos}{Colors.RESET}")
                    pos_choice = input(f"\n{Colors.BOLD}Enter position number: {Colors.RESET}")
                    if pos_choice in positions:
                        return [p for p in all_players if p['position'] == positions[pos_choice]]
                    else:
                        print(f"{Colors.RED}❌ Invalid position choice!{Colors.RESET}")
                        return all_players
            
            elif choice == "3":
                try:
                    min_rating = int(input(f"{Colors.WHITE}Enter minimum rating (0-99): {Colors.RESET}"))
                    max_rating = int(input(f"{Colors.WHITE}Enter maximum rating (0-99): {Colors.RESET}"))
                    return [p for p in all_players if min_rating <= p['rating'] <= max_rating]
                except ValueError:
                    print(f"{Colors.RED}❌ Invalid rating values!{Colors.RESET}")
                    return all_players
            
            elif choice == "4":
                try:
                    min_age = int(input(f"{Colors.WHITE}Enter minimum age: {Colors.RESET}"))
                    max_age = int(input(f"{Colors.WHITE}Enter maximum age: {Colors.RESET}"))
                    return [p for p in all_players if min_age <= p['age'] <= max_age]
                except ValueError:
                    print(f"{Colors.RED}❌ Invalid age values!{Colors.RESET}")
                    return all_players
                
            elif choice == "5":
                try:
                    min_value = float(input(f"{Colors.WHITE}Enter minimum value (in millions): {Colors.RESET}")) * 1000000
                    max_value = float(input(f"{Colors.WHITE}Enter maximum value (in millions): {Colors.RESET}")) * 1000000
                    return [p for p in all_players if min_value <= p['value'] <= max_value]
                except ValueError:
                    print(f"{Colors.RED}❌ Invalid value range!{Colors.RESET}")
                    return all_players
                
            elif choice == "6":
                team = input(f"{Colors.WHITE}Enter team name: {Colors.RESET}").lower()
                return [p for p in all_players if team in p['team'].lower()]
            
            elif choice == "7":
                try:
                    min_potential = int(input(f"{Colors.WHITE}Enter minimum potential (0-99): {Colors.RESET}"))
                    return [p for p in all_players if p['potential'] >= min_potential]
                except ValueError:
                    print(f"{Colors.RED}❌ Invalid potential value!{Colors.RESET}")
                    return all_players
            
            elif choice == "8":
                print(f"\n{Colors.BOLD}{Colors.WHITE}Sort by:{Colors.RESET}")
                print(f"{Colors.WHITE}1. Rating (High to Low){Colors.RESET}")
                print(f"{Colors.WHITE}2. Rating (Low to High){Colors.RESET}")
                print(f"{Colors.WHITE}3. Value (High to Low){Colors.RESET}")
                print(f"{Colors.WHITE}4. Value (Low to High){Colors.RESET}")
                print(f"{Colors.WHITE}5. Age (Young to Old){Colors.RESET}")
                print(f"{Colors.WHITE}6. Age (Old to Young){Colors.RESET}")
                print(f"{Colors.WHITE}7. Potential (High to Low){Colors.RESET}")
                
                sort_choice = input(f"\n{Colors.BOLD}Select sort option (1-7): {Colors.RESET}").strip()
                if sort_choice == "1":
                    return sorted(all_players, key=lambda x: x['rating'], reverse=True)
                elif sort_choice == "2":
                    return sorted(all_players, key=lambda x: x['rating'])
                elif sort_choice == "3":
                    return sorted(all_players, key=lambda x: x['value'], reverse=True)
                elif sort_choice == "4":
                    return sorted(all_players, key=lambda x: x['value'])
                elif sort_choice == "5":
                    return sorted(all_players, key=lambda x: x['age'])
                elif sort_choice == "6":
                    return sorted(all_players, key=lambda x: x['age'], reverse=True)
                elif sort_choice == "7":
                    return sorted(all_players, key=lambda x: x['potential'], reverse=True)
                else:
                    print(f"{Colors.RED}❌ Invalid sort option!{Colors.RESET}")
                return all_players
                
            elif choice == "9":
                return available_players
                
            elif choice == "10":
                return filtered_players
                
            else:
                print(f"{Colors.RED}❌ Invalid choice!{Colors.RESET}")
                return all_players

    def negotiate_transfer(player, is_buying=True):
        base_value = player.get('value')
        if base_value is None:
            base_value = calculate_player_value(player)
            player['value'] = base_value
        
        if is_buying:
            print(f"\n{Colors.BOLD}Negotiating for {player['name']}{Colors.RESET}")
            print(f"{Colors.WHITE}Club's asking price: {Colors.YELLOW}${base_value:,}{Colors.RESET}")
            
            while True:
                try:
                    offer = float(input(f"\n{Colors.BOLD}Enter your offer (in millions): {Colors.RESET}")) * 1000000
                    if offer >= base_value * 0.7:  # Club will consider offers above 70% of value
                        acceptance_chance = (offer / base_value) * 100
                        if random.random() * 100 < acceptance_chance:
                            return True, offer
                        else:
                            counter_offer = max(base_value * 0.9, offer * 1.1)
                            print(f"\n{Colors.BOLD}Club counter-offers: {Colors.YELLOW}${counter_offer:,.0f}{Colors.RESET}")
                            accept = input(f"{Colors.BOLD}Accept counter-offer? (y/n): {Colors.RESET}").lower() == 'y'
                            if accept:
                                return True, counter_offer
                            else:
                                retry = input(f"{Colors.BOLD}Make another offer? (y/n): {Colors.RESET}").lower() == 'y'
                                if not retry:
                                    return False, 0
                    else:
                        print(f"\n{Colors.RED}❌ Offer too low! Club rejects immediately.{Colors.RESET}")
                        retry = input(f"{Colors.BOLD}Make another offer? (y/n): {Colors.RESET}").lower() == 'y'
                        if not retry:
                            return False, 0
                except ValueError:
                    print(f"{Colors.RED}❌ Invalid offer amount!{Colors.RESET}")
                    return False, 0
        else:
            # Selling logic
            print(f"\n{Colors.BOLD}Negotiating sale of {player['name']}{Colors.RESET}")
            print(f"{Colors.WHITE}Suggested value: {Colors.YELLOW}${base_value:,}{Colors.RESET}")
            
            # AI makes an offer
            offer_percentage = random.uniform(0.8, 1.2)  # Offer between 80% and 120% of value
            ai_offer = base_value * offer_percentage
            print(f"\n{Colors.BOLD}Offer received: {Colors.YELLOW}${ai_offer:,.0f}{Colors.RESET}")
            
            accept = input(f"{Colors.BOLD}Accept offer? (y/n): {Colors.RESET}").lower() == 'y'
            if accept:
                return True, ai_offer
            
            counter_offer = float(input(f"\n{Colors.BOLD}Make counter-offer (in millions): {Colors.RESET}")) * 1000000
            if counter_offer <= base_value * 1.5:  # AI will consider reasonable counter-offers
                acceptance_chance = (base_value / counter_offer) * 100
                if random.random() * 100 < acceptance_chance:
                    print(f"\n{Colors.GREEN}Offer accepted!{Colors.RESET}")
                    return True, counter_offer
                else:
                    print(f"\n{Colors.RED}❌ Counter-offer rejected.{Colors.RESET}")
            else:
                print(f"\n{Colors.RED}❌ Counter-offer too high!{Colors.RESET}")
            
            return False, 0

    def display_transfer_history():
        if not transfer_history:
            print(f"\n{Colors.YELLOW}📝 No transfers completed yet!{Colors.RESET}")
            return
        
        print(f"\n{Colors.BOLD}{Colors.CYAN}📝 Transfer History{Colors.RESET}")
        print(f"{Colors.CYAN}-" * 100)
        print(f"{Colors.BOLD}{Colors.WHITE}{'Type':<4} | {'Player':<20} | {'From':<20} | {'To':<20} | {'Fee':<15}{Colors.RESET}")
        print(f"{Colors.CYAN}-" * 100)
        
        for transfer in transfer_history:
            transfer_type = f"{Colors.GREEN}BUY{Colors.RESET} " if transfer['type'] == 'buy' else f"{Colors.RED}SELL{Colors.RESET}"
            fee_str = f"{Colors.YELLOW}${transfer['fee']:,.0f}{Colors.RESET}"
            print(f"{transfer_type:<8} | {transfer['player']:<20} | {transfer['from']:<20} | {transfer['to']:<20} | {fee_str}")

    # Sort by rating initially
    available_players.sort(key=lambda x: x['rating'], reverse=True)
    filtered_players = available_players
    current_page = 0
    players_per_page = 10

    while True:
        print(f"\n{Colors.BOLD}{Colors.WHITE}💰 Current Budget: {Colors.YELLOW}${budget:,.2f}M{Colors.RESET}")
        print(f"\n{Colors.BOLD}{Colors.CYAN}Options:{Colors.RESET}")
        print(f"{Colors.WHITE}1. Buy Player{Colors.RESET}")
        print(f"{Colors.WHITE}2. Sell Player{Colors.RESET}")
        print(f"{Colors.WHITE}3. Search/Filter Players{Colors.RESET}")
        print(f"{Colors.WHITE}4. Next Page{Colors.RESET}")
        print(f"{Colors.WHITE}5. Previous Page{Colors.RESET}")
        print(f"{Colors.WHITE}6. View Transfer History{Colors.RESET}")
        print(f"{Colors.WHITE}7. Return to Main Menu{Colors.RESET}")
        
        # Display current page of players
        max_idx = display_players(filtered_players, current_page * players_per_page, players_per_page)
        
        choice = input(f"\n{Colors.BOLD}Select option (1-7): {Colors.RESET}").strip()

        if choice == "1":
            try:
                player_num = int(input(f"\n{Colors.BOLD}Enter player number to buy: {Colors.RESET}"))
                if 1 <= player_num <= max_idx:
                    target_player = filtered_players[player_num - 1]
                    success, final_fee = negotiate_transfer(target_player, is_buying=True)
                    
                    if success and final_fee <= budget * 1000000:
                        # A transfer is only completed after personal terms are agreed.
                        incoming_player = {
                            'name': target_player['name'],
                            'position': target_player['position'],
                            'rating': target_player['rating'],
                            'age': target_player['age'],
                            'potential': target_player['potential']
                        }
                        contract_ok, contract = negotiate_player_contract(incoming_player, managed_team, final_fee)
                        if not contract_ok:
                            print(f"{Colors.YELLOW}Transfer cancelled: personal terms were not agreed.{Colors.RESET}")
                            continue
                        squad.append(incoming_player)
                        # Removed: print(f"DEBUG: Player {target_player['name']} added to squad in transfer_market. Squad size: {len(squad)}")
                        
                        # Update budget
                        budget -= final_fee / 1000000
                            
                        # Remove player from original team
                        original_team = target_player['team']
                        for league_teams in real_squads.values():
                            if original_team in league_teams:
                                league_teams[original_team] = [p for p in league_teams[original_team] 
                                                            if p['name'] != target_player['name']]
                        
                        # Add to transfer history
                        transfer_history.append({
                            'type': 'buy',
                            'player': target_player['name'],
                            'from': original_team,
                            'to': managed_team,
                            'fee': final_fee
                        })
                        
                        print(f"\n{Colors.GREEN}✅ Transfer completed! {target_player['name']} has joined your team!{Colors.RESET}")
                        news = generate_transfer_news(managed_team, target_player['team'], 
                                                   target_player, final_fee)
                        print(f"\n📰 {news}")
                            
                        # Remove player from available players
                        filtered_players = [p for p in filtered_players if p != target_player]
                        
                    elif success:
                        print(f"\n{Colors.RED}❌ Not enough budget for this transfer!{Colors.RESET}")
                else:
                    print(f"\n{Colors.RED}❌ Invalid player number!{Colors.RESET}")
            except ValueError:
                print(f"\n{Colors.RED}❌ Invalid input!{Colors.RESET}")
        
        elif choice == "2":
            print(f"\n{Colors.BOLD}{Colors.WHITE}Your Squad:{Colors.RESET}")
            print(f"{Colors.CYAN}-" * 100)
            print(f"{Colors.BOLD}{Colors.WHITE}{'No.':<3} | {'Name':<20} | {'Position':<8} | {'Age':<3} | {'OVR':<3} | {'POT':<3} | {'Value':<14} | {'Status':<15}{Colors.RESET}")
            print(f"{Colors.CYAN}-" * 100)
            
            for i, player in enumerate(squad, 1):
                value = calculate_player_value(player)
                status = get_player_status(player)
                value_str = f"{Colors.YELLOW}${value:,}{Colors.RESET}"
                print(f"{i:<3} | {player['name']:<20} | {player['position']:<8} | {player['age']:<3} | "
                      f"{player['rating']:<3} | {player['potential']:<3} | {value_str:<14} | {status}")
            
            try:
                player_num = int(input(f"\n{Colors.BOLD}Enter player number to sell (1-{{{len(squad)}}}: {Colors.RESET}")) - 1
                if 0 <= player_num < len(squad):
                    player = squad[player_num]
                    success, final_fee = negotiate_transfer(player, is_buying=False)
                    
                    if success:
                        # Remove player from squad
                        sold_player = squad.pop(player_num)
                        budget += final_fee / 1000000
                        
                        # Choose random buying team (never the managed team; never crash on small leagues)
                        other_teams = [t for t in real_squads.get(league_name, {}).keys() if t != managed_team]
                        if not other_teams:
                            # No buyer available: return player to squad and undo the sale
                            squad.insert(player_num, sold_player)
                            budget -= final_fee / 1000000
                            print(f"{Colors.YELLOW}⚠ No other team in {league_name} to buy {sold_player['name']}; sale cancelled.{Colors.RESET}")
                            input("Press Enter to continue...")
                            continue
                        buying_team = random.choice(other_teams)
                        
                        # Add player to buying team
                        real_squads[league_name][buying_team].append(sold_player)
                        
                        # Add to transfer history
                        transfer_history.append({
                            'type': 'sell',
                            'player': sold_player['name'],
                            'from': managed_team,
                            'to': buying_team,
                            'fee': final_fee
                        })
                        
                        print(f"\n{Colors.GREEN}✅ Transfer completed! {sold_player['name']} has been sold!{Colors.RESET}")
                        news = generate_transfer_news(buying_team, managed_team, sold_player, final_fee)
                        print(f"\n📰 {news}")
                        
                        return squad, budget # Return both squad and budget
            except ValueError:
                print(f"{Colors.RED}❌ Invalid input!{Colors.RESET}")

        elif choice == "3":
            filtered_players = search_players(available_players)
            current_page = 0
            if not filtered_players:
                print(f"\n{Colors.RED}❌ No players found matching your search criteria!{Colors.RESET}")
                filtered_players = available_players

        elif choice == "4":
            if (current_page + 1) * players_per_page < len(filtered_players):
                current_page += 1

        elif choice == "5":
            if current_page > 0:
                current_page -= 1
        
        elif choice == "6":
            display_transfer_history()

        elif choice == "7":
            return squad, budget

        else:
            print(f"{Colors.RED}❌ Invalid option!{Colors.RESET}")

def get_default_save_dir():
    """Return the path to the user's Documents/FootballGameSaves folder."""
    return os.path.join(os.path.expanduser("~"), "Documents", "FootballGameSaves")

def save_game(save_data, save_name=None, auto_save=False, confirm_overwrite=True, user_note=None):
    """Save the current game state with metadata, backup, and integrity hash."""
    try:
        save_dir = get_default_save_dir()
        if not os.path.exists(save_dir):
            os.makedirs(save_dir)

        # Generate save name if not provided
        if not save_name:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            save_name = f"save_{timestamp}.json"
        elif not save_name.endswith('.json'):
            save_name += '.json'

        save_path = os.path.join(save_dir, save_name)

        # Handle overwrite
        if os.path.exists(save_path) and confirm_overwrite and not auto_save:
            confirm = input(f"{Colors.YELLOW}⚠️ Save '{save_name}' exists. Overwrite? (y/n): {Colors.RESET}").lower()
            if confirm != 'y':
                print(f"{Colors.YELLOW}❌ Save cancelled.{Colors.RESET}")
                return False, "User cancelled overwrite."
            os.replace(save_path, save_path + ".bak")  # backup

        # Add game metadata
        save_data['real_squads'] = real_squads
        # Persist prospects and scouting assignments as part of this career.
        save_data['youth_academies'] = youth_academies
        save_data['team_scouts'] = team_scouts
        save_data['free_agents'] = free_agents
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        save_data['metadata'] = {
            'timestamp': timestamp,
            'game_version': GAME_VERSION,
            'user_note': user_note or "",
        }

        # Integrity hash
        data_copy = save_data.copy()
        data_copy.pop('integrity_hash', None)
        json_str = json.dumps(data_copy, sort_keys=True)
        save_data['integrity_hash'] = hashlib.sha256(json_str.encode('utf-8')).hexdigest()

        # Write save
        with open(save_path, 'w') as f:
            json.dump(save_data, f, indent=4)

        if not auto_save:
            print(f"\n{Colors.GREEN}✅ Saved as {save_name} in {save_dir}{Colors.RESET}")
        return True, None
    except Exception as e:
        print(f"\n{Colors.RED}❌ Save failed: {e}{Colors.RESET}")
        return False, str(e)


def load_game():
    """Load a saved game from Documents/FootballGameSaves."""
    global real_squads, youth_academies, team_scouts, youth_players, free_agents
    try:
        save_dir = get_default_save_dir()
        if not os.path.exists(save_dir):
            print(f"\n{Colors.YELLOW}❌ No saved games found!{Colors.RESET}")
            return None

        save_files = [f for f in os.listdir(save_dir) if f.endswith('.json')]
        if not save_files:
            print(f"\n{Colors.YELLOW}❌ No saved games found!{Colors.RESET}")
            return None

        # Display saves
        print(f"\n{Colors.CYAN}{'📂 Available Saves'.center(50, '=')}{Colors.RESET}")
        for i, save_file in enumerate(save_files, 1):
            try:
                with open(os.path.join(save_dir, save_file), 'r') as f:
                    save_data = json.load(f)
                metadata = save_data.get("metadata", {})
                timestamp = metadata.get("timestamp", "Unknown date")
                user_note = metadata.get("user_note", "")
                print(f"{Colors.GREEN}[{i}] {Colors.WHITE}{save_file}{Colors.RESET} "
                      f"{Colors.YELLOW}({timestamp}) {user_note}{Colors.RESET}")
            except Exception:
                print(f"{Colors.RED}[{i}] {save_file} (corrupted){Colors.RESET}")

        # Pick save
        while True:
            choice = input(f"\n👉 {Colors.BOLD}Select save number (or 'b' to go back): {Colors.RESET}").strip().lower()
            if choice == 'b':
                return None
            try:
                idx = int(choice) - 1
                if 0 <= idx < len(save_files):
                    save_path = os.path.join(save_dir, save_files[idx])
                    with open(save_path, 'r') as f:
                        save_data = json.load(f)
                    if 'real_squads' in save_data:
                        real_squads.clear()
                        real_squads.update(save_data['real_squads'])
                    if 'youth_academies' in save_data:
                        youth_academies.clear()
                        youth_academies.update(save_data['youth_academies'])
                    if 'team_scouts' in save_data:
                        team_scouts.clear()
                        team_scouts.update(save_data['team_scouts'])
                    free_agents.clear()
                    free_agents.extend(save_data.get('free_agents', []))
                    youth_players.clear()
                    for academy_key, academy_data in youth_academies.items():
                        if isinstance(academy_data, dict):
                            youth_players[academy_key] = academy_data.setdefault('players', [])
                    print(f"\n{Colors.GREEN}✅ Loaded {save_files[idx]} successfully!{Colors.RESET}")
                    return save_data
                else:
                    print(f"{Colors.RED}❌ Invalid choice!{Colors.RESET}")
            except ValueError:
                print(f"{Colors.RED}❌ Enter a number!{Colors.RESET}")
    except Exception as e:
        print(f"\n{Colors.RED}❌ Error loading saves: {e}{Colors.RESET}")
        return None


def display_squad(squad):
    print(f"\n{Colors.BOLD}{Colors.CYAN}📋 Squad List{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 100)
    print(f"{Colors.BOLD}{Colors.WHITE}{'No.':<3} | {'Name':<20} | {'Position':<8} | {'Age':<3} | {'OVR':<3} | {'POT':<3} | {'Status':<15}{Colors.RESET}")
    print(f"{Colors.CYAN}-" * 100)
    
    # Sort players by position and rating
    position_order = {"GK": 1, "CB": 2, "LB": 2, "RB": 2, "CDM": 3, "CM": 3, "CAM": 3, "LM": 3, "RM": 3, "LW": 4, "RW": 4, "ST": 4}
    sorted_squad = sorted(squad, key=lambda x: (position_order.get(x['position'], 5), -x['rating']))
    
    for i, player in enumerate(sorted_squad, 1):
        age = player['age']  # Use actual age from player data
        potential = player['potential']  # Use actual potential from player data
        status = get_player_status(player)
        print(f"{i:<3} | {player['name']:<20} | {player['position']:<8} | {age:<3} | {player['rating']:<3} | {potential:<3} | {status}")
    print(f"{Colors.CYAN}-" * 100)
    
    # Show squad statistics
    positions = [player['position'] for player in squad]
    avg_rating = sum(player['rating'] for player in squad) / len(squad)
    avg_age = sum(player['age'] for player in squad) / len(squad)  # Use actual ages
    
    print(f"\n{Colors.BOLD}{Colors.CYAN}Squad Statistics:{Colors.RESET}")
    print(f"Total Players: {Colors.YELLOW}{len(squad)}{Colors.RESET}")
    print(f"Average Rating: {Colors.YELLOW}{avg_rating:.1f}{Colors.RESET}")
    print(f"Average Age: {Colors.YELLOW}{avg_age:.1f}{Colors.RESET}")
    print(f"Goalkeepers: {Colors.YELLOW}{positions.count('GK')}{Colors.RESET}")
    print(f"Defenders: {Colors.YELLOW}{sum(1 for pos in positions if pos in ['CB', 'LB', 'RB'])}{Colors.RESET}")
    print(f"Midfielders: {Colors.YELLOW}{sum(1 for pos in positions if pos in ['CDM', 'CM', 'CAM', 'LM', 'RM'])}{Colors.RESET}")
    print(f"Forwards: {Colors.YELLOW}{sum(1 for pos in positions if pos in ['LW', 'RW', 'ST'])}{Colors.RESET}")

def change_formation(squad, current_formation):
    print(f"\n{Colors.BOLD}{Colors.CYAN}⚽ Change Formation{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 60)
    
    formations = ["4-3-3", "4-3-3 Holding", "4-3-3 Attack", "4-3-3 False 9", "4-4-2", "4-2-3-1", "3-5-2"]
    
    print(f"\n{Colors.BOLD}{Colors.WHITE}Available formations:{Colors.RESET}")
    for i, formation in enumerate(formations, 1):
        if formation == current_formation:
            print(f"{Colors.YELLOW}{i}. {formation} (Current){Colors.RESET}")
        else:
            print(f"{Colors.WHITE}{i}. {formation}{Colors.RESET}")
    
    while True:
        try:
            choice = int(input(f"\n{Colors.BOLD}Select formation (1-{len(formations)}): {Colors.RESET}"))
            if 1 <= choice <= len(formations):
                new_formation = formations[choice-1]
                if new_formation != current_formation:
                    print(f"\n{Colors.GREEN}Changing formation to {new_formation}...{Colors.RESET}")
                    squad = initialize_formation(squad, new_formation)
                    display_formation(squad, new_formation)
                    return new_formation
                else:
                    print(f"{Colors.YELLOW}Already using this formation!{Colors.RESET}")
                    return current_formation
            print(f"{Colors.RED}❌ Invalid choice!{Colors.RESET}")
        except ValueError:
            print(f"{Colors.RED}❌ Please enter a valid number!{Colors.RESET}")
    return current_formation
    
def get_team_strength(team_name):
    """Calculate team strength based on player ratings with position weights"""
    if not team_name:
        raise ValueError("Team name cannot be empty")
        
    # Search for team in all leagues
    for league_teams in real_squads.values():
        if team_name in league_teams:
            players = league_teams[team_name]
            if not players:
                return 70
                
            # Calculate weighted average based on player positions
            total_weight = 0
            weighted_sum = 0
            
            for player in players:
                if not isinstance(player, dict) or 'position' not in player or 'rating' not in player:
                    continue
                    
                # Give more weight to attacking players and key positions
                if player['position'] in ['ST', 'CF', 'LW', 'RW']:
                    weight = 1.2
                elif player['position'] in ['CAM', 'CM']:
                    weight = 1.1
                elif player['position'] in ['CDM', 'CB', 'GK']:
                    weight = 1.0
                else:
                    weight = 0.9
            
                total_weight += weight
                weighted_sum += player['rating'] * weight
            
            if total_weight == 0:
                return 70
            
            return weighted_sum / total_weight
    
    return 70

def simulate_match(home, away, is_champions_league=False):
    """Simulate a match between two teams"""
    # Display squads before match
    display_match_squads(home, away)
    
    # Different home advantage for different competitions
    home_advantage = 0.15 if is_champions_league else 0.2
    
    # Get team strengths
    home_strength = get_team_strength(home)
    away_strength = get_team_strength(away)
    
    # Apply home advantage
    home_strength *= (1 + home_advantage)
    
    # Calculate strength difference
    strength_diff = (home_strength - away_strength) / 100
    
    # Base probabilities adjusted by team strength difference
    home_goals = max(0, min(5, int(random.gauss(
        1.2 + strength_diff * 1.5,  # Mean goals increases with strength difference
        0.9  # Standard deviation
    ))))
    
    away_goals = max(0, min(4, int(random.gauss(
        1.0 - strength_diff * 1.5,  # Mean goals decreases with strength difference
        0.9  # Standard deviation
    ))))
    
    return home_goals, away_goals

def simulate_champions_league_match(home, away):
    """Simulate a Champions League match"""
    return simulate_match(home, away, is_champions_league=True)

def process_match_performance(scorer, assister):
    """Update player stats after a goal is scored"""
    if scorer:
        # Update scorer's stats
        if 'goals' not in scorer:
            scorer['goals'] = 0
        scorer['goals'] += 1
        
        # Small rating boost for scoring
        if 'rating' in scorer:
            scorer['rating'] = min(99, scorer['rating'] + 0.1)
        # Goals lift morale
        scorer['morale'] = max(0, min(100, scorer.get('morale', 60) + 1))

    if assister:
        # Update assister's stats
        if 'assists' not in assister:
            assister['assists'] = 0
        assister['assists'] += 1

        # Small rating boost for assisting
        if 'rating' in assister:
            assister['rating'] = min(99, assister['rating'] + 0.05)
        # Assists lift morale too
        assister['morale'] = max(0, min(100, assister.get('morale', 60) + 1))

MATCH_EVENT_CHOICES: dict[str, dict] = {
    "boardroom": {
        "title": "The board is watching",
        "text": "The chairman asks what message he should relay to the dressing room.",
        "options": [
            {"text": "Full attack - go for it!", "effect": {"momentum": 0.15, "shot_quality": 0.04, "threshold": 0.04}},
            {"text": "Stay compact and disciplined", "effect": {"momentum": -0.05, "threshold": -0.03}},
            {"text": "No message - let them play", "effect": {}},
        ],
    },
    "dressing_room": {
        "title": "Dressing room argument",
        "text": "Two senior players are clashing over tactics at half-time. What do you do?",
        "options": [
            {"text": "Back the captain - push forward", "effect": {"momentum": 0.1, "shot_quality": 0.03}},
            {"text": "Bring the young one off", "effect": {"momentum": -0.1, "threshold": -0.04}},
            {"text": "Shake hands and move on", "effect": {"momentum": 0.03}},
        ],
    },
    "penalty": {
        "title": "Penalty decision",
        "text": "Play stops and the referee is consulting VAR about a penalty claim. The stadium holds its breath.",
        "options": [
            {"text": "Demand the penalty loudly", "effect": {"penalty": 0.12}},
            {"text": "Stay calm, trust the ref", "effect": {"penalty": -0.04}},
            {"text": "Ask the keeper to prepare", "effect": {"keeper": 0.08}},
        ],
    },
    "free_kick": {
        "title": "Free-kick opportunity",
        "text": "A dangerous free-kick just outside the box. Who takes it?",
        "options": [
            {"text": "Let the designated free-kick taker hit it", "effect": {"free_kick": 0.15}},
            {"text": "Trust a strong-distance specialist", "effect": {"free_kick": 0.07}},
            {"text": "Play it safe and keep possession", "effect": {}},
        ],
    },
    "corner": {
        "title": "Corner kick",
        "text": "We have a dangerous corner coming in. Where do we aim it?",
        "options": [
            {"text": "Cross to the near post", "effect": {"corner": 0.12}},
            {"text": "Cross to the far post", "effect": {"corner": 0.06}},
            {"text": "Short corner - keep it low", "effect": {"corner": -0.03}},
        ],
    },
    "injury": {
        "title": "Injury scare",
        "text": "Your star man is limping badly. The medic asks whether he can continue.",
        "options": [
            {"text": "Keep him on - we need him", "effect": {"momentum": 0.05, "shot_quality": 0.02, "injury_risk": 0.1}},
            {"text": "Substitute him immediately", "effect": {"momentum": -0.08}},
            {"text": "Send him back out but cautious", "effect": {"momentum": -0.02}},
        ],
    },
    "crowd": {
        "title": "The crowd erupts",
        "text": "The home support is roaring, sensing something big. How do you channel it?",
        "options": [
            {"text": "Push the team forward", "effect": {"momentum": 0.12, "shot_quality": 0.05}},
            {"text": "Slow the tempo down", "effect": {"momentum": -0.04, "threshold": -0.02}},
            {"text": "Wave them on and trust the team", "effect": {"momentum": 0.06}},
        ],
    },
    "keeper": {
        "title": "Keeper mistake",
        "text": "Your goalkeeper is rattled after a howler. He looks at you from the goal line.",
        "options": [
            {"text": "Scream at him to focus", "effect": {"keeper": 0.05, "momentum": -0.05}},
            {"text": "Give him a thumbs up", "effect": {"keeper": -0.03, "momentum": 0.04}},
            {"text": "Ignore it and let him recover", "effect": {}},
        ],
    },
}


def choose_match_event(callback=None, event_key=None, minute=None, score=None, team_names=None):
    """Present a random in-match decision. Returns the chosen option's effect dict.

    ``callback`` receives one dict per event: {"key", "title", "text", "minute",
    "score", "teams", "options": [{"text", "effect"}]} and returns the index of
    the chosen option (None means no callback is available and a random option
    is picked silently, so non-interactive simulations keep working).
    """
    key = event_key or random.choice(list(MATCH_EVENT_CHOICES.keys()))
    template = MATCH_EVENT_CHOICES[key]
    options = template["options"]

    print(f"\n{Colors.BOLD}{Colors.MAGENTA}--- MATCH EVENT ({minute}'): {template['title']} ---{Colors.RESET}")
    print(f"{Colors.WHITE}{template['text']}{Colors.RESET}")
    for i, opt in enumerate(options, 1):
        print(f"  [{i}] {opt['text']}")

    choice = None
    if callback is not None:
        try:
            choice = callback({
                "key": key,
                "title": template["title"],
                "text": template["text"],
                "minute": minute,
                "score": score,
                "teams": team_names,
                "options": [{"text": o["text"], "effect": o["effect"]} for o in options],
            })
        except Exception:
            choice = None
    try:
        idx = int(choice) - 1 if choice is not None else random.randrange(len(options))
    except (TypeError, ValueError):
        idx = random.randrange(len(options))
    idx = max(0, min(len(options) - 1, idx))

    chosen = options[idx]
    print(f"{Colors.CYAN}You chose: {chosen['text']}{Colors.RESET}")
    return chosen["effect"]


def simulate_detailed_match(home, away, is_final=False, choice_callback=None):
    # Display squads before match
    display_match_squads(home, away)
    
    print(f"\n{Colors.BOLD}{Colors.CYAN}⚽ Match Simulation{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 60)
    print(f"{Colors.BOLD}{Colors.WHITE}🏟️ {home} vs {away}{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 60)
    
    # Initialize match stats
    home_stats = {
        "goals": 0,
        "shots": 0,
        "shots_on_target": 0,
        "possession": 0,
        "yellow_cards": [],
        "red_cards": [],
        "scorers": [],
        "players": [],
        "team_rating": 0,
        "momentum": 1.0  # New momentum factor
    }
    
    away_stats = {
        "goals": 0,
        "shots": 0,
        "shots_on_target": 0,
        "possession": 0,
        "yellow_cards": [],
        "red_cards": [],
        "scorers": [],
        "players": [],
        "team_rating": 0,
        "momentum": 1.0  # New momentum factor
    }
    
    # Get players and calculate team ratings
    for league_teams in real_squads.values():
        if home in league_teams:
            home_stats["players"] = sorted(league_teams[home], key=lambda x: x["rating"], reverse=True)
            home_stats["team_rating"] = sum(p["rating"] for p in home_stats["players"]) / max(1, len(home_stats["players"]))
        if away in league_teams:
            away_stats["players"] = sorted(league_teams[away], key=lambda x: x["rating"], reverse=True)
            away_stats["team_rating"] = sum(p["rating"] for p in away_stats["players"]) / max(1, len(away_stats["players"]))
    
    # Print team ratings
    print(f"\n{Colors.BOLD}{Colors.CYAN}Team Ratings:{Colors.RESET}")
    print(f"{Colors.WHITE}{home}: {home_stats['team_rating']:.1f}{Colors.RESET}")
    print(f"{Colors.WHITE}{away}: {away_stats['team_rating']:.1f}{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 60)
    
    def get_random_player(team_stats, exclude_red_cards=True, attacking=False):
        available_players = [p for p in team_stats["players"] 
                           if not exclude_red_cards or p["name"] not in team_stats["red_cards"]]
        if attacking:
            # For attacking actions, prefer forwards and attacking midfielders
            attacking_positions = ["ST", "CF", "LW", "RW", "CAM"]
            attacking_players = [p for p in available_players if p["position"] in attacking_positions]
            if attacking_players:
                available_players = attacking_players
        
        if available_players:
            # Better players and high-morale players are more likely to be involved
            weights = [(p["rating"] ** 2) * (0.4 + float(p.get("morale", 60)) / 100.0)
                       for p in available_players]
            return random.choices(available_players, weights=weights)[0]
        return None

    def get_random_assister(team_stats, scorer):
        available_players = [p for p in team_stats["players"] 
                           if p["name"] != scorer["name"] and p["name"] not in team_stats["red_cards"]]
        if available_players:
            # Prefer midfielders and forwards for assists
            playmaker_positions = ["CAM", "CM", "LW", "RW", "ST", "CF"]
            playmakers = [p for p in available_players if p["position"] in playmaker_positions]
            if playmakers:
                available_players = playmakers
            weights = [(p["rating"] ** 1.5) * (0.4 + float(p.get("morale", 60)) / 100.0)
                       for p in available_players]
            return random.choices(available_players, weights=weights)[0]
        return None

    def generate_commentary(minute, event_type, team, player=None, assister=None):
        if event_type == "shot_saved":
            return [
                f"{Colors.YELLOW}🧤 {minute}' Great save! {player['name']}'s shot is denied!{Colors.RESET}",
                f"{Colors.YELLOW}🧤 {minute}' Brilliant goalkeeping to stop {player['name']}'s attempt!{Colors.RESET}",
                f"{Colors.YELLOW}🧤 {minute}' The keeper makes a fantastic save from {player['name']}!{Colors.RESET}"
            ]
        elif event_type == "shot_missed":
            return [
                f"{Colors.BRIGHT_RED}📌 {minute}' {player['name']} fires wide of the target!{Colors.RESET}",
                f"{Colors.BRIGHT_RED}📌 {minute}' Close! {player['name']}'s shot goes just over the bar!{Colors.RESET}",
                f"{Colors.BRIGHT_RED}📌 {minute}' {player['name']} misses a good chance!{Colors.RESET}"
            ]
        elif event_type == "goal":
            if assister:
                return [
                    f"{Colors.GREEN}⚽ {minute}' GOOOAL! {player['name']} scores for {team}! Assisted by {assister['name']}!{Colors.RESET}",
                    f"{Colors.GREEN}⚽ {minute}' Brilliant finish by {player['name']}! Great assist from {assister['name']}!{Colors.RESET}",
                    f"{Colors.GREEN}⚽ {minute}' {player['name']} finds the net! {assister['name']} with the assist!{Colors.RESET}"
                ]
            else:
                return [
                    f"{Colors.GREEN}⚽ {minute}' GOOOAL! {player['name']} scores for {team}!{Colors.RESET}",
                    f"{Colors.GREEN}⚽ {minute}' Brilliant solo goal by {player['name']}!{Colors.RESET}",
                    f"{Colors.GREEN}⚽ {minute}' {player['name']} finds the net!{Colors.RESET}"
                ]
        elif event_type == "yellow_card":
            return [
                f"{Colors.YELLOW}🟨 {minute}' Yellow card shown to {player['name']}!{Colors.RESET}",
                f"{Colors.YELLOW}🟨 {minute}' {player['name']} goes into the referee's book!{Colors.RESET}",
                f"{Colors.YELLOW}🟨 {minute}' Booking for {player['name']} after a bad foul!{Colors.RESET}"
            ]
        elif event_type == "red_card":
            return [
                f"{Colors.RED}🟥 {minute}' RED CARD! {player['name']} is sent off!{Colors.RESET}",
                f"{Colors.RED}🟥 {minute}' {player['name']} receives a straight red card!{Colors.RESET}",
                f"{Colors.RED}🟥 {minute}' Disaster for {team}! {player['name']} is shown a red card!{Colors.RESET}"
            ]
        elif event_type == "possession":
            return [
                f"{Colors.BLUE}⚽ {minute}' {team} controlling the game with good possession.{Colors.RESET}",
                f"{Colors.BLUE}⚽ {minute}' Nice passing sequence from {team}.{Colors.RESET}",
                f"{Colors.BLUE}⚽ {minute}' {team} keeping the ball well.{Colors.RESET}"
            ]
    
    # Calculate initial possession based on team ratings
    total_rating = home_stats["team_rating"] + away_stats["team_rating"]
    base_home_possession = (home_stats["team_rating"] / total_rating) * 100
    
    # Add home advantage to possession
    home_advantage = 5  # 5% home advantage
    home_stats["possession"] = min(75, base_home_possession + home_advantage)
    away_stats["possession"] = 100 - home_stats["possession"]
    
    # Simulate match
    minutes = list(range(1, 91))
    first_half_extra = random.randint(1, 3)
    second_half_extra = random.randint(2, 5)
    
    # Add extra time minutes
    for i in range(first_half_extra):
        minutes.insert(45, 45)
    for i in range(second_half_extra):
        minutes.append(90)
    
    last_update = 0
    last_event_minute = 0

    # In-match manager decisions: 2-3 random events per detailed match
    current_managed = globals().get("managed_team")
    managed = current_managed if current_managed in (home, away) else home
    managed_stats = home_stats if managed == home else away_stats
    match_effects = {"shot_quality": 0.0, "threshold": 0.0, "keeper": 0.0}
    event_minutes = sorted(random.sample(range(5, 89), k=random.randint(2, 3)))
    event_pool = random.sample(list(MATCH_EVENT_CHOICES.keys()), k=len(event_minutes))
    event_queue = list(zip(event_minutes, event_pool))

    for minute in minutes:
        # Show extra time announcements
        if minute == 45 and first_half_extra > 0 and last_update != 45:
            print(f"\n{Colors.YELLOW}⏱️ {first_half_extra} minutes of added time in the first half{Colors.RESET}")
            last_update = 45
        elif minute == 90 and second_half_extra > 0 and last_update != 90:
            print(f"\n{Colors.YELLOW}⏱️ {second_half_extra} minutes of added time{Colors.RESET}")
            last_update = 90

        # Manager decision event
        if event_queue and minute == event_queue[0][0]:
            _, event_key = event_queue.pop(0)
            eff = choose_match_event(
                callback=choice_callback,
                event_key=event_key,
                minute=minute,
                score=f"{home} {home_stats['goals']} - {away_stats['goals']} {away}",
                team_names=(home, away),
            )
            managed_stats["momentum"] = max(0.7, min(1.4, managed_stats["momentum"] + eff.get("momentum", 0)))
            match_effects["shot_quality"] += eff.get("shot_quality", 0)
            match_effects["threshold"] += eff.get("threshold", 0)
            match_effects["keeper"] += eff.get("keeper", 0)
            if eff.get("injury_risk") and random.random() < eff["injury_risk"]:
                managed_stats["momentum"] = max(0.7, managed_stats["momentum"] - 0.2)
                print(f"{Colors.RED}💥 Injury worsens! {managed} lose momentum.{Colors.RESET}")
            if "penalty" in eff and random.random() < 0.5 + eff["penalty"]:
                # Prefer the designated penalty taker, fall back to random attacker
                penalty_takers = [p for p in attacking_team.get("players", [])
                                  if p.get("penalty_taker") and p["name"] not in attacking_team.get("red_cards", [])]
                shooter = penalty_takers[0] if penalty_takers else get_random_player(managed_stats, attacking=True)
                if shooter:
                    managed_stats["shots"] += 1
                    if random.random() < 0.78:
                        managed_stats["goals"] += 1
                        managed_stats["shots_on_target"] += 1
                        managed_stats["scorers"].append((minute, shooter, None))
                        process_match_performance(shooter, None)
                        print(f"{Colors.GREEN}⚽ {minute}' PENALTY CONVERTED! {shooter['name']} makes no mistake!{Colors.RESET}")
                    else:
                        print(f"{Colors.YELLOW}🧤 {minute}' Penalty saved! The keeper guesses right.{Colors.RESET}")
            if "free_kick" in eff:
                fk_takers = [p for p in attacking_team.get("players", [])
                             if p.get("free_kick_taker") and p["name"] not in attacking_team.get("red_cards", [])]
                taker = fk_takers[0] if fk_takers else get_random_player(managed_stats, attacking=True)
                if taker:
                    managed_stats["shots"] += 1
                    scored = random.random() < 0.22 + (taker.get("rating", 60) - 60) / 200
                    if scored:
                        managed_stats["goals"] += 1
                        managed_stats["shots_on_target"] += 1
                        managed_stats["scorers"].append((minute, taker, None))
                        process_match_performance(taker, None)
                        print(f"{Colors.GREEN}⚽ {minute}' FREE-KICK GOAL! {taker['name']} curls it into the top corner!{Colors.RESET}")
                    else:
                        print(f"{Colors.YELLOW}🧤 {minute}' Free-kick goes over the bar!{Colors.RESET}")
            if "corner" in eff:
                ct_takers = [p for p in attacking_team.get("players", [])
                             if p.get("corner_taker") and p["name"] not in attacking_team.get("red_cards", [])]
                taker = ct_takers[0] if ct_takers else get_random_player(managed_stats, attacking=True)
                if taker:
                    managed_stats["shots"] += 1
                    scored = random.random() < 0.18 + eff["corner"] + (taker.get("rating", 60) - 60) / 250
                    if scored:
                        managed_stats["goals"] += 1
                        managed_stats["shots_on_target"] += 1
                        managed_stats["scorers"].append((minute, taker, None))
                        process_match_performance(taker, None)
                        print(f"{Colors.GREEN}⚽ {minute}' CORNER GOAL! {taker['name']} rises highest to head it in!{Colors.RESET}")
                    else:
                        print(f"{Colors.YELLOW}🧤 {minute}' Corner cleared away by the defence!{Colors.RESET}")
            time.sleep(0.5)
        
        # Event probability based on time since last event
        base_event_prob = 0.4 + (minute - last_event_minute) * 0.02  # Increased chance of events as time passes
        event_prob = random.random()
        
        # Determine attacking team based on momentum and team strength
        home_attack_prob = (
            0.55 +  # Base home advantage
            (home_stats["team_rating"] - away_stats["team_rating"]) * 0.01 +  # Team rating difference
            (home_stats["momentum"] - away_stats["momentum"]) * 0.1  # Momentum factor
        )
        
        attacking_team = home_stats if random.random() < home_attack_prob else away_stats
        defending_team = away_stats if attacking_team == home_stats else home_stats
        
        # Shot event (increased probability)
        if event_prob < base_event_prob:
            shooter = get_random_player(attacking_team, attacking=True)
            if not shooter:
                continue
            
            attacking_team["shots"] += 1
            last_event_minute = minute
            
            # Calculate shot quality
            rating_diff = (attacking_team["team_rating"] - defending_team["team_rating"]) / 100
            home_bonus = 0.08 if attacking_team == home_stats else 0
            
            # Calculate time pressure factor - increases chances in last 15 minutes if tied
            time_pressure = 0
            if minute >= 75 and home_stats["goals"] == away_stats["goals"]:
                time_pressure = (minute - 75) / 200  # Gradually increases from 0 to 0.075
                # Add small random spikes of pressure
                if random.random() < 0.15:  # 15% chance of pressure spike
                    time_pressure += 0.05
            
            # Calculate fatigue factor - teams get slightly more vulnerable late in game
            fatigue_factor = min(0.05, (minute / 90) * 0.05)  # Increases up to 0.05
            
            shot_quality = (
                (shooter["rating"] / 100) * 0.5 +      # Player skill (50% weight)
                rating_diff * 0.2 +                    # Team difference (20% weight)
                home_bonus +                           # Home advantage (8% bonus)
                random.random() * 0.15 +               # Random factor (15% weight)
                (0.06 if attacking_team["goals"] < defending_team["goals"] else 0) +  # Trailing team bonus
                (attacking_team["momentum"] - 1.0) * 0.06 +  # Momentum bonus
                (shooter.get("morale", 60) - 50) / 1000 +    # Player morale (-0.05 … +0.05)
                time_pressure +                         # Time pressure bonus
                (match_effects["shot_quality"] if attacking_team == managed_stats else 0)
            )
            
            # Goal scoring limits per team
            max_goals = 5  # Maximum goals per team
            if attacking_team["goals"] >= max_goals:
                shot_quality *= 0.5  # Much harder to score if already scored a lot
            
            # Adjust thresholds for more realistic goal frequency
            if shot_quality > 0.58:  # Harder to get shots on target
                attacking_team["shots_on_target"] += 1
                
                # Dynamic goal probability
                base_threshold = 0.72  # Base threshold
                
                # Late game adjustments
                if minute > 75:  # Late game period
                    # If tied
                    if home_stats["goals"] == away_stats["goals"]:
                        base_threshold -= 0.08  # Moderate reduction in threshold
                        # Random chance of easier goal
                        if random.random() < 0.2:  # 20% chance
                            base_threshold -= 0.05
                    # One goal difference
                    elif abs(home_stats["goals"] - away_stats["goals"]) == 1:
                        base_threshold -= 0.06
                    
                    # Add fatigue factor
                    base_threshold -= fatigue_factor
                
                # Additional adjustments
                if attacking_team["goals"] < defending_team["goals"]:
                    trailing_bonus = 0.07  # Trailing team bonus
                    if minute > 80:  # Extra push in final 10 minutes
                        trailing_bonus += 0.04
                    base_threshold -= trailing_bonus
                
                # Random factor to break deadlocks
                if home_stats["goals"] == away_stats["goals"] and random.random() < 0.2:  # 20% chance
                    base_threshold -= 0.06

                # Manager decision effects from in-match events
                if attacking_team == managed_stats:
                    base_threshold -= match_effects["threshold"]
                else:
                    base_threshold += match_effects["keeper"]  # our keeper's form

                if shot_quality > base_threshold:  # Goal!
                    assister = get_random_assister(attacking_team, shooter)
                    attacking_team["goals"] += 1
                    attacking_team["scorers"].append((minute, shooter, assister))
                    
                    # Track performance for scorer and assister
                    process_match_performance(shooter, assister)
                    
                    # Update momentum with moderate impact
                    momentum_boost = 0.15 if minute > 75 else 0.1
                    attacking_team["momentum"] = min(1.4, attacking_team["momentum"] + momentum_boost)
                    defending_team["momentum"] = max(0.7, defending_team["momentum"] - (momentum_boost * 0.6))
                    
                    commentary = generate_commentary(minute, "goal", 
                                                  home if attacking_team == home_stats else away,
                                                  shooter, assister)
                    print(random.choice(commentary))
                    print(f"\n{Colors.BOLD}Score: {home} {home_stats['goals']} - {away_stats['goals']} {away}{Colors.RESET}")
                    time.sleep(2)
                else:
                    commentary = generate_commentary(minute, "shot_saved", None, shooter)
                    print(random.choice(commentary))
                    time.sleep(0.5)
            else:
                commentary = generate_commentary(minute, "shot_missed", None, shooter)
                print(random.choice(commentary))
                time.sleep(0.5)
        
        # Gradually normalize momentum (moderate normalization in late game)
        momentum_decay = 0.8 if minute > 75 else 0.9
        home_stats["momentum"] = 1.0 + (home_stats["momentum"] - 1.0) * momentum_decay
        away_stats["momentum"] = 1.0 + (away_stats["momentum"] - 1.0) * momentum_decay
        
        # Small increase in event probability in late game if tied
        if minute > 75 and home_stats["goals"] == away_stats["goals"]:
            base_event_prob += 0.05  # Slightly more likely to have events in late game when tied
        
        if is_final:
            time.sleep(0.3)
    
    # Calculate possession
    total_events = home_stats["shots"] + away_stats["shots"] + len(home_stats["yellow_cards"]) + len(away_stats["yellow_cards"])
    if total_events > 0:
        home_stats["possession"] = round((home_stats["shots"] + len(home_stats["yellow_cards"])) / total_events * 100)
        away_stats["possession"] = 100 - home_stats["possession"]
    
    # Match summary
    print(f"\n{Colors.BOLD}{Colors.CYAN}📊 Match Summary{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 60)
    print(f"{Colors.BOLD}{Colors.WHITE}Final Score: {home} {home_stats['goals']} - {away_stats['goals']} {away}{Colors.RESET}")
    print(f"\n{Colors.BOLD}{Colors.CYAN}Match Stats:{Colors.RESET}")
    print(f"{Colors.WHITE}Possession: {home} {home_stats['possession']}% - {away_stats['possession']}% {away}{Colors.RESET}")
    print(f"{Colors.WHITE}Shots (On Target): {home} {home_stats['shots']}({home_stats['shots_on_target']}) - {away_stats['shots']}({away_stats['shots_on_target']}) {away}{Colors.RESET}")
    
    if home_stats["scorers"] or away_stats["scorers"]:
        print(f"\n{Colors.BOLD}{Colors.CYAN}Scorers:{Colors.RESET}")
        for minute, scorer, assister in home_stats["scorers"]:
            if assister:
                print(f"{Colors.WHITE}{home} - {minute}' {scorer['name']} (Assist: {assister['name']}){Colors.RESET}")
            else:
                print(f"{Colors.WHITE}{home} - {minute}' {scorer['name']}{Colors.RESET}")
        for minute, scorer, assister in away_stats["scorers"]:
            if assister:
                print(f"{Colors.WHITE}{away} - {minute}' {scorer['name']} (Assist: {assister['name']}){Colors.RESET}")
            else:
                print(f"{Colors.WHITE}{away} - {minute}' {scorer['name']}{Colors.RESET}")
    
    if home_stats["yellow_cards"] or away_stats["yellow_cards"]:
        print(f"\n{Colors.BOLD}{Colors.YELLOW}Yellow Cards:{Colors.RESET}")
        for player in home_stats["yellow_cards"]:
            print(f"{Colors.YELLOW}{home} - {player}{Colors.RESET}")
        for player in away_stats["yellow_cards"]:
            print(f"{Colors.YELLOW}{away} - {player}{Colors.RESET}")
    
    if home_stats["red_cards"] or away_stats["red_cards"]:
        print(f"\n{Colors.BOLD}{Colors.RED}Red Cards:{Colors.RESET}")
        for player in home_stats["red_cards"]:
            print(f"{Colors.RED}{home} - {player}{Colors.RESET}")
        for player in away_stats["red_cards"]:
            print(f"{Colors.RED}{away} - {player}{Colors.RESET}")
    
    return home_stats["goals"], away_stats["goals"]

def simulate_penalty_shootout(home, away, home_stats, away_stats):
    print(f"\n{Colors.BOLD}{Colors.CYAN}🎯 Penalty Shootout{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 60)
    print(f"{Colors.BOLD}{Colors.WHITE}{home} vs {away}{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 60)
    
    home_penalties = []
    away_penalties = []
    home_score = 0
    away_score = 0
    
    def get_penalty_taker(team_stats, taken_penalties):
        # Prefer players with higher ratings who haven't taken a penalty yet
        available_players = [p for p in team_stats["players"] 
                           if p["name"] not in taken_penalties 
                           and p["name"] not in team_stats["red_cards"]]
        if not available_players:
            # If all players have taken penalties, reset the list
            available_players = [p for p in team_stats["players"] 
                               if p["name"] not in team_stats["red_cards"]]
        
        # Prefer attackers and midfielders
        preferred_positions = ["ST", "CF", "CAM", "CM", "LW", "RW"]
        preferred_players = [p for p in available_players if p["position"] in preferred_positions]
        
        if preferred_players:
            weights = [p["rating"] ** 1.5 for p in preferred_players]
            return random.choices(preferred_players, weights=weights)[0]
        elif available_players:
            weights = [p["rating"] for p in available_players]
            return random.choices(available_players, weights=weights)[0]
        return None

    def simulate_penalty(taker, is_home_team):
        # Calculate penalty success probability
        base_probability = taker["rating"] / 100
        pressure_factor = random.uniform(0.8, 1.2)  # Pressure can help or hurt
        
        # More pressure in later rounds
        if len(home_penalties) >= 5:
            pressure_factor *= 0.95
        
        success_probability = base_probability * pressure_factor
        
        # Simulate the penalty
        if random.random() < success_probability:
            directions = ["left", "right", "center"]
            direction = random.choice(directions)
            messages = [
                f"{Colors.GREEN}⚽ GOAL! {taker['name']} scores! Sends the keeper the wrong way!{Colors.RESET}",
                f"{Colors.GREEN}⚽ GOAL! Perfect penalty by {taker['name']}! Right into the {direction} corner!{Colors.RESET}",
                f"{Colors.GREEN}⚽ GOAL! {taker['name']} makes no mistake from the spot!{Colors.RESET}"
            ]
            return True, random.choice(messages)
        else:
            miss_types = ["saves", "hits the post", "blazes over", "puts wide"]
            miss_type = random.choice(miss_types)
            messages = [
                f"{Colors.RED}❌ MISS! {taker['name']}'s penalty is {miss_type}!{Colors.RESET}",
                f"{Colors.RED}❌ SAVED! The goalkeeper denies {taker['name']}!{Colors.RESET}",
                f"{Colors.RED}❌ {taker['name']} fails to convert! {miss_type.capitalize()}!{Colors.RESET}"
            ]
            return False, random.choice(messages)

    # Initial 5 penalties
    for round in range(5):
        # Home team penalty
        print(f"\n{Colors.BOLD}Round {round + 1}:{Colors.RESET}")
        home_taker = get_penalty_taker(home_stats, [p[0] for p in home_penalties])
        scored, message = simulate_penalty(home_taker, True)
        home_penalties.append((home_taker["name"], scored))
        if scored:
            home_score += 1
        print(f"{Colors.WHITE}{home} - {home_taker['name']}: {message}{Colors.RESET}")
        print(f"{Colors.BOLD}Score: {home} {home_score} - {away_score} {away}{Colors.RESET}")
        time.sleep(2)
        
        # Check if away team can still equalize
        if round >= 3:  # After 4th penalty
            remaining_home = 5 - len(home_penalties)
            remaining_away = 5 - len(away_penalties)
            if away_score + remaining_away < home_score:
                print(f"\n{Colors.BRIGHT_GREEN}🏆 {home} wins the penalty shootout {home_score} - {away_score}!{Colors.RESET}")
                return home
            elif home_score + remaining_home < away_score:
                print(f"\n{Colors.BRIGHT_GREEN}🏆 {away} wins the penalty shootout {away_score} - {home_score}!{Colors.RESET}")
                return away
        
        # Away team penalty
        away_taker = get_penalty_taker(away_stats, [p[0] for p in away_penalties])
        scored, message = simulate_penalty(away_taker, False)
        away_penalties.append((away_taker["name"], scored))
        if scored:
            away_score += 1
        print(f"{Colors.WHITE}{away} - {away_taker['name']}: {message}{Colors.RESET}")
        print(f"{Colors.BOLD}Score: {home} {home_score} - {away_score} {away}{Colors.RESET}")
        time.sleep(2)
    
    # Sudden death if tied after 5 penalties
    round = 5
    while home_score == away_score:
        round += 1
        print(f"\n{Colors.BOLD}Sudden Death - Round {round}:{Colors.RESET}")
        
        # Home team penalty
        home_taker = get_penalty_taker(home_stats, [p[0] for p in home_penalties])
        scored, message = simulate_penalty(home_taker, True)
        home_penalties.append((home_taker["name"], scored))
        if scored:
            home_score += 1
        print(f"{Colors.WHITE}{home} - {home_taker['name']}: {message}{Colors.RESET}")
        print(f"{Colors.BOLD}Score: {home} {home_score} - {away_score} {away}{Colors.RESET}")
        time.sleep(2)
        
        # Away team penalty
        away_taker = get_penalty_taker(away_stats, [p[0] for p in away_penalties])
        scored, message = simulate_penalty(away_taker, False)
        away_penalties.append((away_taker["name"], scored))
        if scored:
            away_score += 1
        print(f"{Colors.WHITE}{away} - {away_taker['name']}: {message}{Colors.RESET}")
        print(f"{Colors.BOLD}Score: {home} {home_score} - {away_score} {away}{Colors.RESET}")
        time.sleep(2)
        
        if home_score != away_score:
            winner = home if home_score > away_score else away
            print(f"\n{Colors.BRIGHT_GREEN}🏆 {winner} wins the penalty shootout {home_score} - {away_score}!{Colors.RESET}")
            return winner
    
    return home if home_score > away_score else away

def play_champions_league(qualified_teams, managed_team=None):
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'='*60}")
    print(f"          🏆  UEFA CHAMPIONS LEAGUE SIMULATION 🏆")
    print(f"{'='*60}{Colors.RESET}")
    
    # Group Stage Setup
    num_groups = 8
    teams_per_group = 4
    groups = {chr(65+i): [] for i in range(num_groups)}  # Groups A–H
    
    random.shuffle(qualified_teams)
    for i, team in enumerate(qualified_teams):
        groups[chr(65 + (i // teams_per_group))].append(team)

    # Show Groups
    print(f"\n{Colors.BOLD}{Colors.CYAN}📋 GROUP STAGE DRAW{Colors.RESET}")
    print(f"{Colors.CYAN}{'-'*60}{Colors.RESET}")
    for g, teams in groups.items():
        print(f"\n{Colors.BOLD}{Colors.MAGENTA}Group {g}{Colors.RESET}")
        print(f"{Colors.MAGENTA}{'-'*25}{Colors.RESET}")
        for t in teams:
            if t == managed_team:
                print(f"{Colors.BRIGHT_GREEN}➡️ {t}{Colors.RESET}")
            else:
                print(f"  {Colors.WHITE}{t}{Colors.RESET}")
    
    input(f"\n{Colors.BOLD}Press Enter to start the group stage...{Colors.RESET}")
    
    # Group tables
    group_tables = {g: {t: {"pts":0,"W":0,"D":0,"L":0,"GF":0,"GA":0,"GD":0,"played":0} for t in teams}
                    for g, teams in groups.items()}
    
    # Simulate Groups
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'⚽ GROUP STAGE MATCHES ⚽':^60}{Colors.RESET}")
    print(f"{Colors.CYAN}{'='*60}{Colors.RESET}")
    for group_letter, group_teams in groups.items():
        print(f"\n{Colors.BOLD}{Colors.WHITE}>>> Group {group_letter} <<< {Colors.RESET}")
        print(f"{Colors.CYAN}{'-'*30}{Colors.RESET}")
        
        matches = [(h,a) for i,h in enumerate(group_teams) for j,a in enumerate(group_teams) if i<j]
        for home, away in matches:
            print(f"\n{Colors.BOLD}{Colors.YELLOW}{home}{Colors.RESET} vs {Colors.YELLOW}{away}{Colors.RESET}")
            watch_detailed = (managed_team in [home, away] and 
                              input(f"Watch detailed simulation? (y/n): ").lower() == 'y')
            
            if watch_detailed:
                home_goals, away_goals = simulate_detailed_match(home, away)
            else:
                home_goals, away_goals = simulate_champions_league_match(home, away)
                print(f"   {Colors.WHITE}Result: {home} {home_goals} - {away_goals} {away}{Colors.RESET}")
            
            # Update table
            table = group_tables[group_letter]
            for t, gf, ga in [(home, home_goals, away_goals), (away, away_goals, home_goals)]:
                table[t]["played"] += 1
                table[t]["GF"] += gf
                table[t]["GA"] += ga
                table[t]["GD"] = table[t]["GF"] - table[t]["GA"]
            if home_goals > away_goals:
                table[home]["pts"] += 3; table[home]["W"] += 1; table[away]["L"] += 1
            elif away_goals > home_goals:
                table[away]["pts"] += 3; table[away]["W"] += 1; table[home]["L"] += 1
            else:
                for t in [home,away]: table[t]["pts"]+=1; table[t]["D"]+=1
            
            # Mini standings after match
            print(f"\n{Colors.BOLD}{Colors.CYAN}Updated Standings (Group {group_letter}):{Colors.RESET}")
            print(f"{Colors.CYAN}{'-'*60}{Colors.RESET}")
            sorted_teams = sorted(group_teams, key=lambda x:(-table[x]["pts"],-table[x]["GD"],-table[x]["GF"]))
            print(f"{Colors.BOLD}{'Team':<20} P W D L GF GA GD Pts{Colors.RESET}")
            for team in sorted_teams:
                row = table[team]
                color = Colors.BRIGHT_GREEN if team==managed_team else Colors.WHITE
                print(f"{color}{team:<20} {row['played']} {row['W']} {row['D']} {row['L']} {row['GF']} {row['GA']} {row['GD']:+} {row['pts']}{Colors.RESET}")
        
        input(f"\n{Colors.BOLD}Press Enter to continue...{Colors.RESET}")
    
    # Advance
    knockout_teams = []
    for g, table in group_tables.items():
        sorted_teams = sorted(table.keys(), key=lambda x:(-table[x]["pts"],-table[x]["GD"],-table[x]["GF"]))
        knockout_teams.extend(sorted_teams[:2])
    
    # Knockouts
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'='*60}")
    print(f"            🏟️ CHAMPIONS LEAGUE KNOCKOUT STAGE")
    print(f"{'='*60}{Colors.RESET}")
    
    rounds = [("Round of 16",16),("Quarter Finals",8),("Semi Finals",4),("Final",2)]
    remaining = knockout_teams
    for round_name,num in rounds:
        print(f"\n{Colors.BOLD}{Colors.YELLOW}{'='*60}")
        print(f"              {round_name.upper()}")
        print(f"{'='*60}{Colors.RESET}")
        
        random.shuffle(remaining)
        matches = [(remaining[i],remaining[i+1]) for i in range(0,num,2)]
        winners = []
        for h,a in matches:
            print(f"\n{Colors.WHITE}{h}{Colors.RESET} vs {Colors.WHITE}{a}{Colors.RESET}")
            watch = (managed_team in [h,a] and input("Watch detailed? (y/n): ").lower() == 'y')
            if watch:
                hg,ag = simulate_detailed_match(h,a,is_final=(round_name=="Final"))
            else:
                hg,ag = simulate_champions_league_match(h,a)
                print(f"   {Colors.WHITE}Result: {h} {hg} - {ag} {a}{Colors.RESET}")
            if hg==ag:
                print(f"{Colors.YELLOW}Draw! Going to penalties...{Colors.RESET}")
                winner = simulate_penalty_shootout(h,a,{}, {})
            else:
                winner = h if hg>ag else a
            winners.append(winner)
            print(f"{Colors.BRIGHT_GREEN}✅ {winner} advances!{Colors.RESET}")
        remaining = winners
    
    champ = remaining[0]
    print(f"\n{Colors.BOLD}{Colors.BRIGHT_GREEN}{'='*60}")
    print(f"         🎉 {champ} are the Champions League Winners! 🎉")
    print(f"{'='*60}{Colors.RESET}")
    return champ


def start_champions_league(managed_team):
    # Select qualified teams (top teams from each major league)
    qualified_teams = []
    
    # Define number of teams to qualify from each league with proper mappings
    league_spots = {
        "Premier League": 4,
        "LALIGA EA SPORTS": 4,
        "Serie A": 4,  # Corrected to match real_squads key
        "Bundesliga": 4,
        "Ligue 1": 2,  # Corrected to match real_squads key
        "Eredivisie": 1,
        "Saudi Pro League": 1  # Corrected to match real_squads key
    }
    
    # Removed league_name_mapping as it's no longer needed after correcting league_spots
    # league_name_mapping = {
    #     "Serie A": "Serie A Enilive",
    #     "Ligue 1": "Ligue 1 McDonald's",
    #     "Saudi Pro League": "ROSHN Saudi League"
    # }
    
    for league_name, num_spots in league_spots.items():
        # Use league_name directly as it now matches real_squads keys
        actual_league_name = league_name
        if actual_league_name in real_squads:
            # Get all teams from the league
            league_teams = list(real_squads[actual_league_name].keys())
            # Take the specified number of teams
            qualified_teams.extend(league_teams[:num_spots])
    
    # Ensure we have exactly 32 teams
    while len(qualified_teams) > 32:
        qualified_teams.pop()
    while len(qualified_teams) < 32:
        # Add random teams from major leagues
        for league_name in ["Premier League", "LALIGA EA SPORTS", "Serie A", "Bundesliga"]: # Corrected league names here too
            if len(qualified_teams) < 32:
                teams = list(real_squads[league_name].keys())
                for team in teams:
                    if team not in qualified_teams:
                        qualified_teams.append(team)
                        break
    
    # Start the Champions League
    champion = play_champions_league(qualified_teams, managed_team)
    return champion

def calculate_new_budget(team, league, final_position, champions_league_winner=None, cl_progress=None):
    try:
        # Get the team's initial budget from the global team_budgets dictionary
        # Normalize team name to match keys in team_budgets
        normalized_team_name = normalize_team_name(team)

        initial_team_budget_million = effective_team_budget(league, team)
        
        # Convert to raw value for calculation if needed, or keep in millions for consistency
        # Let's keep it in millions and convert at the very end or where needed.
        
        # Position bonus/penalty
        position_modifier = 1.0 # Default to no change
        if final_position == 1:
            position_modifier = 1.5  # 50% bonus for winning
        elif final_position <= 4:
            position_modifier = 1.25 # Increased bonus for Champions League spots
        elif final_position <= 6:
            position_modifier = 1.15 # Increased bonus for Europa League spots
        elif final_position >= 15:
            position_modifier = 0.8  # 20% penalty for poor performance
        
        # Champions League bonus based on progression
        cl_bonus_factor = 1.0
        if team == champions_league_winner: # Check if the managed team won CL
            cl_bonus_factor = 1.5 # 50% bonus for winning Champions League
        elif cl_progress == "Runner-up":
            cl_bonus_factor = 1.3 # 30% bonus for reaching final
        elif cl_progress == "Semi-final":
            cl_bonus_factor = 1.2 # 20% bonus for reaching semi-final
        elif cl_progress == "Quarter-final":
            cl_bonus_factor = 1.1 # 10% bonus for reaching quarter-final
        elif cl_progress == "Round of 16":
            cl_bonus_factor = 1.05 # 5% bonus for reaching round of 16
        # Group Stage progression is handled by the initial team budget and league position

        # Calculate final budget by applying modifiers to the initial team budget
        new_budget = int(initial_team_budget_million * position_modifier * cl_bonus_factor)

        # Ensure budget doesn't go too low (e.g., minimum 10M)
        new_budget = max(new_budget, 10) 

        return new_budget
        
    except Exception as e:
        print(f"Error calculating budget for {team} in {league}: {str(e)}")
        return 50  # Default fallback budget in case of any unhandled error

def simulate_full_season(managed_team, league):
    try:
        # Initialize tracking variables
        league_winner = None
        cl_winner = None
        cl_progress = "Not Qualified" # Initialize cl_progress here
        final_position = None
        new_budget = None
        
        # Calculate team strengths
        team_strengths = {}
        for team in real_squads[league]:
            try:
                squad = real_squads[league][team]
                if squad:
                    total_rating = sum(p['rating'] for p in squad)
                    team_strengths[team] = total_rating / len(squad)
                else:
                    team_strengths[team] = 70
            except:
                team_strengths[team] = 70
        
        # Initialize league table
        teams = list(real_squads[league].keys())
        
        if not teams:
            print(f"{Colors.RED}❌ No teams found in {league} to simulate season!{Colors.RESET}")
            return {
                'league_winner': None,
                'cl_winner': None,
                'final_position': None,
                'new_budget': 50,
                'domestic_cup_winner': None
            }
        
        table = {team: {
            "pts": 0, "W": 0, "D": 0, "L": 0, "GF": 0, "GA": 0,
            "form": [], "last_5": "-" * 5
        } for team in teams}
        
        # Generate and simulate all matches
        matches = []
        for home in teams:
            for away in teams:
                if home != away:
                    matches.append((home, away))
                    
                    # Simulate match directly
                    home_strength = team_strengths[home]
                    away_strength = team_strengths[away]
                    
                    # Calculate match odds
                    strength_diff = (home_strength - away_strength) / 80
                    home_advantage = 0.15
                    
                    home_win_prob = 0.45 + strength_diff + home_advantage
                    away_win_prob = 0.35 - strength_diff
                    draw_prob = 1 - home_win_prob - away_win_prob
                    
                    # Normalize probabilities
                    total_prob = home_win_prob + away_win_prob + draw_prob
                    home_win_prob /= total_prob
                    away_win_prob /= total_prob
                    draw_prob /= total_prob
                    
                    # Simulate match
                    result = random.random()
                    if result < home_win_prob:
                        home_goals = max(1, min(5, int(random.gauss(2.2 + strength_diff, 0.8))))
                        away_goals = max(0, min(home_goals - 1, int(random.gauss(0.8 - strength_diff, 0.6))))
                        table[home]["W"] += 1
                        table[home]["pts"] += 3
                        table[away]["L"] += 1
                    elif result < home_win_prob + away_win_prob:
                        away_goals = max(1, min(4, int(random.gauss(1.8 - strength_diff, 0.8))))
                        home_goals = max(0, min(away_goals - 1, int(random.gauss(0.7 + strength_diff, 0.6))))
                        table[away]["W"] += 1
                        table[away]["pts"] += 3
                        table[home]["L"] += 1
                    else:
                        home_goals = away_goals = max(0, min(3, int(random.gauss(1.5, 0.5))))
                        table[home]["D"] += 1
                        table[away]["D"] += 1
                        table[home]["pts"] += 1
                        table[away]["pts"] += 1
                    
                    # Update goals
                    table[home]["GF"] += home_goals
                    table[home]["GA"] += away_goals
                    table[away]["GF"] += away_goals
                    table[away]["GA"] += home_goals
        
        # Get league standings
        sorted_teams = sorted(
            table.items(),
            key=lambda x: (-x[1]["pts"], -(x[1]["GF"] - x[1]["GA"]), -x[1]["GF"])
        )
        
        league_winner = sorted_teams[0][0]
        
        # Find managed team's position
        final_position = None
        for pos, (team, _) in enumerate(sorted_teams, 1):
            if team == managed_team:
                final_position = pos
                break
        
        # Display only top 5 and managed team's position if not in top 5
        print(f"\n{Colors.BOLD}{Colors.CYAN}📊 Season Results{Colors.RESET}")
        print(f"{Colors.CYAN}=" * 60)
        print(f"{Colors.BOLD}{Colors.WHITE}{'Pos':>3} {'Team':<25} {'Pts':>3} {'W':>3} {'D':>3} {'L':>3} {'GD':>4}{Colors.RESET}")
        print(f"{Colors.CYAN}-" * 60)
        
        # Show top 5
        for pos, (team, stats) in enumerate(sorted_teams[:5], 1):
            goal_diff = stats['GF'] - stats['GA']
            team_name = f"{Colors.BRIGHT_GREEN}➡️ {team}{Colors.RESET}" if team == managed_team else f"{Colors.WHITE}{team}{Colors.RESET}"
            print(f"{pos:>3} {team_name:<34} {stats['pts']:>3} {stats['W']:>3} {stats['D']:>3} {stats['L']:>3} {goal_diff:>4}")
        
        # Show managed team if not in top 5
        if managed_team and final_position > 5:
            print(f"{Colors.WHITE}...{Colors.RESET}" if final_position > 6 else "", end="")
            team_stats = table[managed_team]
            goal_diff = team_stats['GF'] - team_stats['GA']
            print(f"{final_position:>3} {Colors.BRIGHT_GREEN}➡️ {managed_team:<23}{Colors.RESET} {team_stats['pts']:>3} {team_stats['W']:>3} {team_stats['D']:>3} {team_stats['L']:>3} {goal_diff:>4}")
        
        # Simulate Champions League if qualified
        if managed_team and final_position and final_position <= 4:
            # Select qualified teams (top teams from each major league)
            qualified_teams = []
            
            # Define number of teams to qualify from each league
            league_spots = {
                "Premier League": 4,
                "LALIGA EA SPORTS": 4,
                "Serie A": 4,
                "Bundesliga": 4,
                "Ligue 1": 2,
                "Eredivisie": 1,
                "Saudi Pro League": 1
            }
            
            # Removed redundant league_name_mapping
            
            for league_name_iter, num_spots in league_spots.items():
                # Use league_name_iter directly as it now matches real_squads keys
                if league_name_iter in real_squads:
                    # Get all teams from the league
                    league_teams = list(real_squads[league_name_iter].keys())
                    # Take the specified number of teams
                    qualified_teams.extend(league_teams[:num_spots])
            
            # Ensure we have exactly 32 teams
            while len(qualified_teams) > 32:
                qualified_teams.pop()
            while len(qualified_teams) < 32:
                # Add random teams from major leagues
                for league_name in ["Premier League", "LALIGA EA SPORTS", "Serie A", "Bundesliga"]:
                    if len(qualified_teams) < 32:
                        cl_teams_for_qualification = list(real_squads[league_name].keys()) # Renamed 'teams' to avoid conflict
                        for team in cl_teams_for_qualification:
                            if team not in qualified_teams:
                                qualified_teams.append(team)
                                break
            
            # Use quick simulation for Champions League
            cl_winner, cl_progress = quick_simulate_champions_league(qualified_teams, managed_team)
            if cl_winner == managed_team:
                print(f"\n{Colors.BRIGHT_GREEN}🏆 Won Champions League!{Colors.RESET}")
        
        # Simulate Domestic Cup
        domestic_cup_winner = quick_simulate_domestic_cup(teams, managed_team, league)
        if domestic_cup_winner == managed_team:
            print(f"\n{Colors.BRIGHT_GREEN}🏆 Won Domestic Cup!{Colors.RESET}")
        else:
            print(f"\n{Colors.YELLOW}{domestic_cup_winner} won the Domestic Cup!{Colors.RESET}")

        # Calculate new budget and apply growth
        if managed_team:
            # Removed redundant league_name_map
            budget_league = league
            new_budget = calculate_new_budget(managed_team, budget_league, final_position, cl_winner, cl_progress)
            
        # Apply growth and ensure squad is updated for ALL teams in ALL leagues
        managed_team_updates = grow_all_clubs(league, managed_team)

        if managed_team: # Re-add the managed team summary after all team growth has been applied
            # Show only key summary for managed team
            print(f"\n{Colors.BOLD}{Colors.CYAN}📈 Season Summary for {managed_team}{Colors.RESET}")
            print(f"Position: {Colors.YELLOW}{final_position}{Colors.RESET}")
            print(f"New Budget: {Colors.YELLOW}${new_budget}M{Colors.RESET}")
            budget = new_budget
            
            # Display managed team player growth and decline
            if managed_team_updates:
                print(f"\n{Colors.BOLD}{Colors.CYAN}📊 Player Development for {managed_team}:{Colors.RESET}")
                print(f"{Colors.CYAN}-" * 60)
                for update_msg in managed_team_updates:
                    print(update_msg)
                print(f"{Colors.CYAN}-" * 60)

        # Simulate AI transfers for all teams after the season
        print(f"\n{Colors.BOLD}{Colors.CYAN} mercato! AI Teams are active in the transfer market...{Colors.RESET}")
        # Corrected order of arguments: league first, then managed_team
        all_ai_transfers = simulate_ai_transfers(league, managed_team)
        if all_ai_transfers:
            print(f"{Colors.MAGENTA}📰 {len(all_ai_transfers)} AI transfers completed!{Colors.RESET}")
        else:
            print(f"{Colors.YELLOW}No AI transfers this window.{Colors.RESET}")

        # After season is complete, generate youth players for all teams
        for team in real_squads[league]:
            generate_youth_players(team, league)
            # Preserve the existing youth-friendly club auto-promotion feature.
            if team in youth_friendly_teams:
                pool = _get_youth_academy(team, league)["players"]
                promote_count = min(len(pool), random.randint(1, 2))
                pool.sort(key=lambda p: (p.get("potential", p.get("rating", 0)),
                                         p.get("rating", 0)), reverse=True)
                for _ in range(promote_count):
                    player = pool.pop(0)
                    real_squads[league][team].append(player)
                    print(f"{Colors.BRIGHT_GREEN}{player['name']} auto-promoted to {team} first team!{Colors.RESET}")

        return {
            'league_winner': league_winner,
            'cl_winner': cl_winner,
            'final_position': final_position,
            'new_budget': new_budget,
            'domestic_cup_winner': domestic_cup_winner
        }
        
    except Exception as e:
        print(f"\n{Colors.RED}❌ Error during season simulation: {str(e)}{Colors.RESET}")
        return {
            'league_winner': league_winner if 'league_winner' in locals() else None,
            'cl_winner': cl_winner if 'cl_winner' in locals() else None,
            'final_position': final_position if 'final_position' in locals() else None,
            'new_budget': 50
        }

# ======================= CAREER MODE 3.0: DATE-BASED SEASONS =======================

def _career_team_strength(team):
    try:
        strength = get_team_strength(team)
    except Exception:
        strength = None
        for league_teams in real_squads.values():
            if team in league_teams:
                players = league_teams[team]
                strength = sum(p.get("rating", 65) for p in players) / max(1, len(players))
                break
        if strength is None:
            return 65.0
    # Injuries bite: each unavailable starter shaves the team's edge.
    squad = None
    for league_teams in real_squads.values():
        if team in league_teams:
            squad = league_teams[team]
            break
    if squad:
        injured = [p for p in squad if p.get("injury_days", 0) > 0]
        if injured:
            lost = sum(p.get("rating", 65) for p in injured) / max(1, len(squad))
            strength = max(40.0, strength - lost * 0.35)
        # Morale shapes performance: a confident side plays above its paper
        # strength; a broken dressing room underperforms (±12% around average).
        morale_vals = [float(p.get("morale", 60)) for p in squad]
        avg_morale = sum(morale_vals) / max(1, len(morale_vals))
        strength *= 0.88 + (avg_morale / 100.0) * 0.24  # 0.88× … 1.12×
    return max(40.0, strength)


# ---------------- Career events & injuries ----------------

INJURY_TYPES = [
    ("Hamstring strain", 7, 21),
    ("Ankle sprain", 10, 28),
    ("Knee knock", 5, 14),
    ("Groin injury", 12, 30),
    ("Calf tear", 14, 35),
    ("Concussion", 6, 12),
    ("Broken toe", 18, 40),
    ("Shoulder injury", 14, 28),
    ("Back spasms", 7, 18),
    ("ACL tear", 120, 240),
]

CAREER_EVENT_TEMPLATES = [
    {
        "key": "homesick",
        "title": "Homesick",
        "text": "{name} is homesick and struggling to settle in the city. His family is far away and his form is dipping.",
        "options": [
            ("Promise extra leave to visit family", {"morale": 8, "cost": 0}),
            ("Pay for family flights and relocation", {"morale": 12, "cost": 120000}),
            ("Tell him to focus on football", {"morale": -10}),
        ],
    },
    {
        "key": "locker_bustup",
        "title": "Dressing-room bust-up",
        "text": "{name} was involved in a heated argument with a teammate after training.",
        "options": [
            ("Fine both players", {"morale": -4, "cost": 0}),
            ("Mediate a meeting between them", {"morale": 6, "cost": 0}),
            ("Back {name} publicly", {"morale": 10, "cost": 0}),
        ],
    },
    {
        "key": "media_rumor",
        "title": "Transfer rumour",
        "text": "Rumours link {name} with a move away. Reporters are camped outside the training ground.",
        "options": [
            ("Deny everything in a press conference", {"morale": 2}),
            ("Tell him he is part of the plan", {"morale": 8}),
            ("Leave the door open for a sale", {"morale": -8}),
        ],
    },
    {
        "key": "night_out",
        "title": "Seen out late",
        "text": "{name} was spotted at a nightclub three days before the match.",
        "options": [
            ("Two-week fine", {"morale": -8, "cost": 60000}),
            ("Private warning", {"morale": 1}),
            ("Drop him from the XI", {"morale": -12, "drop": True}),
        ],
    },
    {
        "key": "family_news",
        "title": "Family news",
        "text": "{name} got difficult family news and asked for your support.",
        "options": [
            ("Give him time off", {"morale": 9}),
            ("Offer the club's counselling service", {"morale": 6, "cost": 0}),
            ("Ask him to keep playing", {"morale": -9}),
        ],
    },
    {
        "key": "hot_form",
        "title": "Hot streak",
        "text": "{name} has been unplayable in training and the fans are chanting his name.",
        "options": [
            ("Praise him to the press", {"morale": 8}),
            ("Challenge him to keep it up", {"morale": 5}),
            ("Rest him to avoid burnout", {"morale": 2}),
        ],
    },
    {
        "key": "contract_talks",
        "title": "Contract frustration",
        "text": "{name} feels his contract talks have gone quiet and is losing focus.",
        "options": [
            ("Open talks now", {"morale": 9}),
            ("Promise talks at season's end", {"morale": 2}),
            ("Ignore him", {"morale": -8}),
        ],
    },
    {
        "key": "language_barrier",
        "title": "Language barrier",
        "text": "{name} is struggling to understand team instructions and feels isolated.",
        "options": [
            ("Hire a personal translator", {"morale": 7, "cost": 45000}),
            ("Pair him with a teammate who speaks his language", {"morale": 5}),
            ("Expect him to adapt on his own", {"morale": -6}),
        ],
    },
]


def _career_event_team(state):
    team = state.get("managed_team")
    for league_teams in real_squads.values():
        if team in league_teams:
            return league_teams[team]
    return []


def roll_career_event(state, chance=0.35):
    """Roll a between-match random event for the managed club. Returns an event dict or None."""
    if random.random() > chance:
        return None
    squad = [p for p in _career_event_team(state) if p.get("injury_days", 0) <= 0]
    if not squad:
        return None
    player = random.choice(squad)
    template = random.choice(CAREER_EVENT_TEMPLATES)
    options = []
    for label, effect in template["options"]:
        options.append({"label": label.format(name=player["name"]), "effect": effect})
    return {
        "key": template["key"],
        "title": template["title"],
        "text": template["text"].format(name=f"{player['name']} ({player.get('position', '?')}, {player.get('rating', '?')} OVR)"),
        "player": player["name"],
        "options": options,
    }


def apply_career_event_choice(event, choice_index, state=None):
    """Apply the chosen option of a career event. Returns a one-line outcome string."""
    options = event.get("options") or []
    if not options:
        return ""
    idx = max(0, min(choice_index, len(options) - 1))
    option = options[idx]
    effect = option.get("effect") or {}
    player_name = event.get("player", "")
    squad = _career_event_team(state) if state else []
    player = next((p for p in squad if p.get("name") == player_name), None)
    morale = effect.get("morale", 0)
    if player is not None:
        player["morale"] = max(0, min(100, player.get("morale", 60) + morale))
    if effect.get("drop") and player is not None:
        player["is_starting"] = False
        player["formation_position"] = None
    cost = effect.get("cost", 0)
    if state is not None and cost and "budget" in state:
        state["budget"] = round(float(state["budget"]) - cost / 1_000_000, 2)
    sign = "+" if morale >= 0 else ""
    parts = [f"{player_name} morale {sign}{morale}"]
    if cost:
        parts.append(f"${cost:,.0f} spent")
    return f"{event.get('title', 'Event')}: {option['label']} → " + ", ".join(parts)


def roll_random_injury(state, chance=0.3):
    """Roll a random injury for a managed-club player. Returns a one-line string or None."""
    squad = [p for p in _career_event_team(state) if p.get("injury_days", 0) <= 0]
    if not squad or random.random() > chance:
        return None
    # Starters are likelier subjects than fringe players.
    starters = [p for p in squad if p.get("is_starting")]
    pool = starters if starters and random.random() < 0.65 else squad
    player = random.choice(pool)
    name, lo, hi = random.choice(INJURY_TYPES)
    days = random.randint(lo, hi)
    player["injury_days"] = days
    player["injury_desc"] = name
    # An injured starter is out of the XI until he recovers.
    player["is_starting"] = False
    player["formation_position"] = None
    return f"{player['name']} injured: {name} ({days} days out)"


def process_injury_recovery(state, days=1):
    """Tick injuries down by `days` for every player in the world. Returns recovered-player lines."""
    recovered = []
    for league_teams in real_squads.values():
        for team, players in league_teams.items():
            for player in players:
                remaining = player.get("injury_days", 0)
                if remaining > 0:
                    remaining = max(0, remaining - days)
                    player["injury_days"] = remaining
                    if remaining == 0:
                        desc = player.pop("injury_desc", "injury")
                        recovered.append(f"{player['name']} ({team}) recovered from {desc}")
    return recovered


def injured_player_names(team):
    squad = None
    for league_teams in real_squads.values():
        if team in league_teams:
            squad = league_teams[team]
            break
    if not squad:
        return []
    return [f"{p['name']} ({p.get('injury_desc', 'injury')}, {p['injury_days']}d)" for p in squad if p.get("injury_days", 0) > 0]


def _career_round_robin(teams, start_date, competition, season_year):
    """Create a dated double round-robin using the circle method."""
    from datetime import timedelta
    clubs = list(teams)
    if len(clubs) < 2:
        return []
    if len(clubs) % 2:
        clubs.append(None)
    n = len(clubs)
    rotation = clubs[:]
    rounds = []
    for round_no in range(n - 1):
        pairings = []
        for i in range(n // 2):
            a, b = rotation[i], rotation[n - 1 - i]
            if a is not None and b is not None:
                if round_no % 2:
                    a, b = b, a
                pairings.append((a, b))
        rounds.append(pairings)
        rotation = [rotation[0]] + [rotation[-1]] + rotation[1:-1]
    fixtures = []
    counter = 1
    for leg in range(2):
        for round_no, pairings in enumerate(rounds):
            # Weekend league matchdays, with a winter pause built into the calendar.
            match_date = start_date + timedelta(days=7 * (round_no + leg * len(rounds)))
            if match_date.month == 12 and match_date.day >= 20:
                match_date += timedelta(days=14)
            for home, away in pairings:
                if leg:
                    home, away = away, home
                fixtures.append({
                    "id": f"{competition[:3].upper()}-{season_year}-{counter:03d}",
                    "competition": competition, "date": match_date.isoformat(),
                    "home": home, "away": away, "status": "scheduled",
                    "home_goals": None, "away_goals": None, "round": round_no + 1 + leg * len(rounds)
                })
                counter += 1
    return fixtures


def _career_make_cup_fixtures(teams, first_date, competition, season_year):
    """Single-elimination cup with byes where required."""
    from datetime import timedelta
    entrants = list(teams)
    random.shuffle(entrants)
    fixtures = []
    round_no = 1
    day = first_date
    counter = 1
    while len(entrants) > 1:
        winners = []
        random.shuffle(entrants)
        paired_count = len(entrants) // 2
        # An odd entrant receives a bye into the next round.
        if len(entrants) % 2:
            winners.append(entrants.pop())
        for i in range(paired_count):
            home, away = entrants[i * 2], entrants[i * 2 + 1]
            fixtures.append({
                "id": f"CUP-{season_year}-{counter:03d}", "competition": competition,
                "date": day.isoformat(), "home": home, "away": away,
                "status": "scheduled", "home_goals": None, "away_goals": None,
                "round": round_no, "knockout": True
            })
            # Placeholder advancement is resolved from results after each round.
        entrants = winners + [f"__WINNER_{round_no}_{i}__" for i in range(paired_count)]
        day += timedelta(days=28)
        round_no += 1
        counter += paired_count
    return fixtures


def _career_new_state(league, managed_team, season_year=2026):
    from datetime import date, timedelta
    clubs = list(real_squads.get(league, {}).keys())
    start = date(season_year, 8, 1)
    fixtures = _career_round_robin(clubs, start + timedelta(days=14), league, season_year)
    # European competition: select up to 36 strongest clubs across the loaded database.
    all_clubs = []
    seen = set()
    for league_teams in real_squads.values():
        for club in league_teams:
            if club not in seen:
                seen.add(club)
                all_clubs.append(club)
    qualified = sorted(all_clubs, key=_career_team_strength, reverse=True)[:min(36, len(all_clubs))]
    if managed_team not in qualified and managed_team in all_clubs:
        qualified[-1:] = [managed_team]
    random.shuffle(qualified)
    ucl_start = date(season_year, 9, 16)
    # Eight league-phase rounds using a rotating pairing wheel, avoiding repeat opponents.
    ucl_pool = qualified[:]
    if len(ucl_pool) % 2:
        ucl_pool.append(None)
    for r in range(min(8, max(0, len(ucl_pool) - 1))):
        for i in range(len(ucl_pool) // 2):
            home, away = ucl_pool[i], ucl_pool[-1 - i]
            if home is None or away is None:
                continue
            if (r + i) % 2:
                home, away = away, home
            fixtures.append({
                "id": f"UCL-{season_year}-{r+1:02d}-{i+1:02d}",
                "competition": "UEFA Champions League",
                "date": (ucl_start + timedelta(days=21*r)).isoformat(),
                "home": home, "away": away, "status": "scheduled",
                "home_goals": None, "away_goals": None, "round": r + 1,
                "stage": "league_phase"
            })
        ucl_pool = [ucl_pool[0]] + [ucl_pool[-1]] + ucl_pool[1:-1]
    # Domestic knockout cup. Later rounds are generated only after prior-round results.
    cup_date = date(season_year, 9, 30)
    cup_entrants = clubs[:]
    random.shuffle(cup_entrants)
    cup_byes = []
    if len(cup_entrants) % 2:
        cup_byes = [cup_entrants.pop()]
    cup_round = 1
    cup_counter = 1
    for i in range(0, len(cup_entrants), 2):
        home, away = cup_entrants[i], cup_entrants[i+1]
        fixtures.append({
            "id": f"DOM-{season_year}-{cup_counter:03d}",
            "competition": "Domestic Cup", "date": cup_date.isoformat(),
            "home": home, "away": away, "status": "scheduled",
            "home_goals": None, "away_goals": None, "round": cup_round,
            "knockout": True
        })
        cup_counter += 1
    table = {club: {"P":0,"W":0,"D":0,"L":0,"GF":0,"GA":0,"Pts":0,"form":[]} for club in clubs}
    return {
        "current_date": start.isoformat(), "season_year": season_year,
        "season_label": f"{season_year}/{season_year+1}", "league": league,
        "managed_team": managed_team, "fixtures": fixtures, "table": table,
        "match_history": [], "processed_days": [], "cup_winners": {},
        "ucl_table": {club: {"P":0,"W":0,"D":0,"L":0,"GF":0,"GA":0,"Pts":0} for club in qualified},
        "ucl_round": 0, "ucl_fixture_counter": 1, "ucl_champion": None,
        "season_complete": False,
        "cup_byes": cup_byes, "cup_round": 1, "cup_fixture_counter": cup_counter
    }


def _career_update_table(state, fixture):
    comp = fixture["competition"]
    if comp not in (state["league"], "UEFA Champions League"):
        return
    table = state["table"] if comp == state["league"] else state.get("ucl_table", {})
    home, away = fixture["home"], fixture["away"]
    hg, ag = int(fixture["home_goals"]), int(fixture["away_goals"])
    if home not in table or away not in table:
        return
    h, a = table[home], table[away]
    h["P"] += 1; a["P"] += 1
    h["GF"] += hg; h["GA"] += ag
    a["GF"] += ag; a["GA"] += hg
    if hg > ag:
        h["W"] += 1; h["Pts"] += 3; a["L"] += 1
    elif hg < ag:
        a["W"] += 1; a["Pts"] += 3; h["L"] += 1
    else:
        h["D"] += 1; a["D"] += 1; h["Pts"] += 1; a["Pts"] += 1
    if comp == state["league"]:
        h["form"].append("W" if hg > ag else "D" if hg == ag else "L")
        a["form"].append("W" if ag > hg else "D" if hg == ag else "L")
        h["form"] = h["form"][-5:]; a["form"] = a["form"][-5:]


def _career_sim_fixture(state, fixture, detailed=False):
    if fixture.get("status") == "played":
        return
    home, away = fixture["home"], fixture["away"]
    if detailed and state["managed_team"] in (home, away):
        hg, ag = simulate_detailed_match(home, away)
    else:
        hs, ass = _career_team_strength(home), _career_team_strength(away)
        diff = (hs - ass) / 45.0
        hg = max(0, min(6, int(random.gauss(1.35 + diff + 0.20, 1.0))))
        ag = max(0, min(6, int(random.gauss(1.15 - diff, 1.0))))
    if fixture.get("knockout") and hg == ag:
        # A tied knockout match is settled after extra time/penalties.
        if random.random() < 0.5:
            hg += 1
        else:
            ag += 1
    fixture["home_goals"], fixture["away_goals"] = int(hg), int(ag)
    fixture["status"] = "played"
    fixture["played_at"] = state["current_date"]
    _career_update_table(state, fixture)
    if fixture["competition"] == "UEFA Champions League":
        _career_advance_ucl(state)
    state["match_history"].append({
        "date": state["current_date"], "competition": fixture["competition"],
        "home": home, "away": away, "score": f"{hg}-{ag}"
    })
    if fixture["competition"] == "Domestic Cup":
        _career_advance_cup_round(state)


def _career_advance_cup_round(state):
    """Create the next domestic cup round once every fixture in the current round is complete."""
    cup = [f for f in state["fixtures"] if f["competition"] == "Domestic Cup"]
    if not cup:
        return
    round_no = int(state.get("cup_round", 1))
    current = [f for f in cup if int(f.get("round", 1)) == round_no]
    if not current or any(f["status"] != "played" for f in current):
        return
    winners = list(state.get("cup_byes", []))
    for fixture in current:
        hg, ag = fixture["home_goals"], fixture["away_goals"]
        winners.append(fixture["home"] if hg > ag else fixture["away"])
    if len(winners) <= 1:
        if winners:
            state.setdefault("cup_winners", {})["Domestic Cup"] = winners[0]
            print(f"Domestic Cup winner: {winners[0]}")
        return
    random.shuffle(winners)
    next_byes = []
    if len(winners) % 2:
        next_byes = [winners.pop()]
    from datetime import date, timedelta
    latest = max(date.fromisoformat(f["date"]) for f in current)
    next_date = latest + timedelta(days=28)
    next_round = round_no + 1
    counter = int(state.get("cup_fixture_counter", 1))
    for i in range(0, len(winners), 2):
        home, away = winners[i], winners[i+1]
        state["fixtures"].append({
            "id": f"DOM-{state['season_year']}-{counter:03d}",
            "competition": "Domestic Cup", "date": next_date.isoformat(),
            "home": home, "away": away, "status": "scheduled",
            "home_goals": None, "away_goals": None, "round": next_round,
            "knockout": True
        })
        counter += 1
    state["cup_byes"] = next_byes
    state["cup_round"] = next_round
    state["cup_fixture_counter"] = counter


def _career_advance_ucl(state):
    """Advance the UCL league phase into a 16-team knockout bracket."""
    all_ucl = [f for f in state["fixtures"] if f["competition"] == "UEFA Champions League"]
    phase = [f for f in all_ucl if f.get("stage") == "league_phase"]
    knockouts = [f for f in all_ucl if f.get("stage") == "knockout"]
    if not phase or any(f["status"] != "played" for f in phase):
        return
    if not knockouts:
        table = state.get("ucl_table", {})
        ranked = sorted(table.items(), key=lambda kv: (-kv[1]["Pts"], -(kv[1]["GF"]-kv[1]["GA"]), -kv[1]["GF"]))
        qualifiers = [team for team, _ in ranked[:min(16, len(ranked))]]
        if len(qualifiers) < 2:
            return
        random.shuffle(qualifiers)
        from datetime import date, timedelta
        next_day = max(date.fromisoformat(f["date"]) for f in phase) + timedelta(days=14)
        for i in range(0, len(qualifiers)-1, 2):
            state["fixtures"].append({
                "id": f"UCLKO-{state['season_year']}-R16-{i//2+1}",
                "competition": "UEFA Champions League", "date": next_day.isoformat(),
                "home": qualifiers[i], "away": qualifiers[i+1], "status": "scheduled",
                "home_goals": None, "away_goals": None, "round": "Round of 16",
                "round_index": 1, "stage": "knockout", "knockout": True
            })
        state["ucl_round"] = 1
        return
    current_round = int(state.get("ucl_round", 1))
    current = [f for f in knockouts if int(f.get("round_index", 1)) == current_round]
    if not current or any(f["status"] != "played" for f in current):
        return
    winners = [f["home"] if f["home_goals"] > f["away_goals"] else f["away"] for f in current]
    if len(winners) == 1:
        state["ucl_champion"] = winners[0]
        print(f"UEFA Champions League winner: {winners[0]}")
        return
    random.shuffle(winners)
    from datetime import date, timedelta
    next_day = max(date.fromisoformat(f["date"]) for f in current) + timedelta(days=14)
    next_round = current_round + 1
    labels = {2:"Quarter-finals", 3:"Semi-finals", 4:"Final"}
    for i in range(0, len(winners)-1, 2):
        state["fixtures"].append({
            "id": f"UCLKO-{state['season_year']}-R{next_round}-{i//2+1}",
            "competition": "UEFA Champions League", "date": next_day.isoformat(),
            "home": winners[i], "away": winners[i+1], "status": "scheduled",
            "home_goals": None, "away_goals": None,
            "round": labels.get(next_round, f"Round {next_round}"),
            "round_index": next_round, "stage": "knockout", "knockout": True
        })
    state["ucl_round"] = next_round


def _career_process_date(state, play_managed=True):
    today = state["current_date"]
    for line in process_injury_recovery(state):
        print(f"{Colors.MAGENTA}📰 {line}{Colors.RESET}")
    todays = [f for f in state["fixtures"] if f["date"] == today and f["status"] == "scheduled"]
    managed = [f for f in todays if state["managed_team"] in (f["home"], f["away"])]
    for fixture in todays:
        if fixture in managed:
            continue
        _career_sim_fixture(state, fixture)
    if managed and play_managed:
        for fixture in managed:
            print(f"\n{Colors.BOLD}{Colors.CYAN}{fixture['competition']} | Matchday {fixture.get('round','')}{Colors.RESET}")
            print(f"{fixture['home']} vs {fixture['away']}  |  {today}")
            print("[1] Play match   [2] Quick simulate   [3] Decide later")
            action = input("Choose: ").strip()
            if action == "1":
                _career_sim_fixture(state, fixture, detailed=True)
            elif action == "2":
                _career_sim_fixture(state, fixture)
            else:
                return False
    state["processed_days"].append(today)
    return True


def _career_standings(state):
    table = state["table"]
    ordered = sorted(table.items(), key=lambda kv: (-kv[1]["Pts"], -(kv[1]["GF"]-kv[1]["GA"]), -kv[1]["GF"]))
    print(f"\n{Colors.BOLD}{Colors.CYAN}{state['league']} — {state['season_label']}{Colors.RESET}")
    print(f"{'Pos':>3} {'Club':<26} {'P':>3} {'W':>3} {'D':>3} {'L':>3} {'GF':>4} {'GA':>4} {'GD':>4} {'Pts':>4} {'Form':<5}")
    print("-" * 82)
    for pos, (club, s) in enumerate(ordered, 1):
        gd = s["GF"] - s["GA"]
        marker = "▶" if club == state["managed_team"] else " "
        print(f"{pos:>3} {marker}{club:<25} {s['P']:>3} {s['W']:>3} {s['D']:>3} {s['L']:>3} {s['GF']:>4} {s['GA']:>4} {gd:>4} {s['Pts']:>4} {''.join(s['form']):<5}")


def _career_calendar_view(state):
    from datetime import date, timedelta
    current = date.fromisoformat(state["current_date"])
    year, month = current.year, current.month
    first = date(year, month, 1)
    next_month = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
    days = (next_month - first).days
    print(f"\n{Colors.BOLD}{Colors.CYAN}CAREER CALENDAR — {first.strftime('%B %Y')}{Colors.RESET}")
    print("Mo   Tu   We   Th   Fr   Sa   Su")
    offset = first.weekday()
    cells = ["    "] * offset
    for d in range(1, days + 1):
        day = date(year, month, d).isoformat()
        has_match = any(f["date"] == day for f in state["fixtures"])
        marker = "*" if has_match else " "
        cells.append(f"{d:02d}{marker}  ")
    while len(cells) % 7:
        cells.append("    ")
    for i in range(0, len(cells), 7):
        print("".join(cells[i:i+7]))
    print("* = scheduled fixture")
    for f in state["fixtures"]:
        if f["date"].startswith(f"{year:04d}-{month:02d}"):
            status = "FT" if f["status"] == "played" else "UPCOMING"
            print(f"{f['date']} | {f['competition']:<24} | {f['home']} vs {f['away']} | {status}")


def _career_next_fixture(state):
    upcoming = [f for f in state["fixtures"] if f["status"] == "scheduled" and state["managed_team"] in (f["home"], f["away"])]
    return min(upcoming, key=lambda f: f["date"]) if upcoming else None


def _career_advance(state, days):
    from datetime import date, timedelta
    advanced = 0
    for _ in range(days):
        current = date.fromisoformat(state["current_date"])
        state["current_date"] = (current + timedelta(days=1)).isoformat()
        advanced += 1
        # Between-match club life: events needing a decision.
        event = roll_career_event(state)
        if event:
            print(f"\n{Colors.BOLD}{Colors.YELLOW}📰 {event['title']}{Colors.RESET}")
            print(event["text"])
            for i, opt in enumerate(event["options"], 1):
                print(f"[{i}] {opt['label']}")
            raw = input("Choose: ").strip()
            try:
                pick = int(raw)
            except ValueError:
                pick = 1
            print(f"{Colors.BRIGHT_GREEN}➜ {apply_career_event_choice(event, pick - 1, state)}{Colors.RESET}")
        injury = roll_random_injury(state)
        if injury:
            print(f"{Colors.MAGENTA}📰 {injury}{Colors.RESET}")
        # Never silently skip a managed club fixture while advancing the calendar.
        if not _career_process_date(state, play_managed=True):
            print("Calendar paused on your matchday. Play or simulate the fixture before advancing.")
            break
    print(f"Date: {state['current_date']} ({advanced} day(s) advanced).")


def _career_season_rollover(state, managed_team, league):
    from datetime import date
    print(f"\n{Colors.BOLD}{Colors.BRIGHT_GREEN}SEASON COMPLETE — {state['season_label']}{Colors.RESET}")
    _career_standings(state)
    managed_updates = grow_all_clubs(league, managed_team)
    for line in managed_updates:
        print(line)
    ai_transfers = simulate_ai_transfers(league, managed_team, quiet=True)
    print(f"{Colors.MAGENTA}📰 Transfer market: {len(ai_transfers)} AI club moves completed.{Colors.RESET}")
    new_year = state["season_year"] + 1
    new_state = _career_new_state(league, managed_team, new_year)
    print(f"\nNew season generated: {new_state['season_label']}. Fixtures and standings reset.")
    return new_state


def _career_simulate_full_season(state, managed_team, league, print_summary=True):
    """Simulate the rest of the season in one go, print a summary and roll into the next season."""
    table_before = {club: dict(stats) for club, stats in state["table"].items()}
    before_order = sorted(table_before.items(), key=lambda kv: (-kv[1]["Pts"], -(kv[1]["GF"] - kv[1]["GA"]), -kv[1]["GF"]))
    prev_pos = next((pos for pos, (club, _) in enumerate(before_order, 1) if club == managed_team), None)
    simulated = 0
    for _sweep in range(20):
        pending = [f for f in state["fixtures"] if f["status"] == "scheduled"]
        if not pending:
            break
        pending.sort(key=lambda f: f["date"])
        for fixture in pending:
            if fixture["status"] != "scheduled":
                continue
            _career_sim_fixture(state, fixture, detailed=False)
            simulated += 1
    played_dates = [f["date"] for f in state["fixtures"] if f["status"] == "played"]
    if played_dates:
        state["current_date"] = max(played_dates)
    if not print_summary:
        return simulated
    print(f"\n{Colors.BOLD}{Colors.BRIGHT_GREEN}SEASON SIMULATION COMPLETE{Colors.RESET}")
    print(f"{simulated} fixtures simulated.")
    _career_standings(state)
    ordered = sorted(state["table"].items(), key=lambda kv: (-kv[1]["Pts"], -(kv[1]["GF"] - kv[1]["GA"]), -kv[1]["GF"]))
    final_pos = next((pos for pos, (club, _) in enumerate(ordered, 1) if club == managed_team), len(ordered))
    if prev_pos:
        print(f"\n{managed_team}: finished {final_pos} (was {prev_pos} when the simulation started)")
    for comp in ("UEFA Champions League", "Domestic Cup"):
        fixtures = [f for f in state["fixtures"] if f["competition"] == comp and f["status"] == "played"]
        if fixtures:
            recent = sorted(fixtures, key=lambda f: f["date"], reverse=True)[:3]
            print(f"\n{comp} - {len(fixtures)} matches played. Latest:")
            for f in recent:
                print(f"  {f['date']}  {f['home']} {f['home_goals']} - {f['away_goals']} {f['away']}")
    if state.get("cup_winners", {}).get("Domestic Cup"):
        print(f"Domestic Cup winner: {state['cup_winners']['Domestic Cup']}")
    if state.get("ucl_champion"):
        print(f"UEFA Champions League winner: {state['ucl_champion']}")
    return _career_season_rollover(state, managed_team, league)



def manager_mode(load_save=False):
    global real_squads
    if not load_save:
        real_squads.clear()
        real_squads.update(copy.deepcopy(ORIGINAL_REAL_SQUADS))
        initialize_all_squads_potential()

    if load_save:
        save_data = load_game()
        if not save_data:
            return
        managed_team = save_data["managed_team"]
        budget = save_data["budget"]
        league = save_data["league"]
        season_data = save_data.get("season_data")
        current_formation = save_data.get("formation", "4-3-3")
        career_state = save_data.get("career_state")
        if not career_state:
            career_state = _career_new_state(league, managed_team)
            print("Legacy save detected: a new calendar season has been created.")
    else:
        available_leagues = list(real_squads.keys())
        available_countries = [c for c, ls in country_to_leagues.items() if any(x in available_leagues for x in ls)]
        while True:
            print(f"\n{Colors.CYAN}{'═'*60}{Colors.RESET}\n{Colors.BOLD}{Colors.YELLOW}SELECT COUNTRY{Colors.RESET}")
            for i, country in enumerate(available_countries, 1):
                print(f"[{i}] {country}")
            try:
                idx = int(input("Country: ")) - 1
                if 0 <= idx < len(available_countries):
                    selected_country = available_countries[idx]
                    break
            except ValueError:
                pass
            print("Invalid selection.")
        leagues = [x for x in country_to_leagues[selected_country] if x in real_squads]
        while True:
            for i, name in enumerate(leagues, 1):
                print(f"[{i}] {name}")
            try:
                idx = int(input("League: ")) - 1
                if 0 <= idx < len(leagues):
                    league = leagues[idx]
                    break
            except ValueError:
                pass
            print("Invalid selection.")
        teams = list(real_squads[league])
        while True:
            for i, name in enumerate(teams, 1):
                print(f"[{i}] {name}")
            try:
                idx = int(input("Choose club: ")) - 1
                if 0 <= idx < len(teams):
                    managed_team = teams[idx]
                    break
            except ValueError:
                pass
            print("Invalid selection.")
        budget = effective_team_budget(league, managed_team)
        squad = real_squads[league][managed_team]
        for player in squad:
            player.setdefault("potential", generate_player_potential(player))
        current_formation = "4-3-3"
        season_data = None
        career_state = _career_new_state(league, managed_team)
    initialize_contracts_for_all_teams()
    if managed_team not in real_squads.get(league, {}):
        print("Career club could not be found in the loaded league.")
        return

    while True:
        squad = real_squads[league][managed_team]
        next_match = _career_next_fixture(career_state)
        next_line = "No remaining managed fixtures" if not next_match else f"{next_match['date']} — {next_match['competition']}: {next_match['home']} vs {next_match['away']}"
        print(f"\n{Colors.CYAN}{'═'*72}{Colors.RESET}")
        print(f"{Colors.BOLD}{Colors.BRIGHT_GREEN}⚽ MANAGER CAREER 3.0{Colors.RESET}   |   {career_state['season_label']}")
        print(f"{Colors.CYAN}{'═'*72}{Colors.RESET}")
        print(f"Club: {managed_team}   League: {league}   Budget: ${budget}M")
        print(f"Date: {career_state['current_date']}   Formation: {current_formation}")
        print(f"NEXT: {next_line}")
        print("-" * 72)
        menu = [
            "Calendar & fixtures", "Play today's match", "Advance 1 day",
            "Advance to next managed match", "League table", "View squad",
            "Change formation", "Edit starting XI", "Transfer market",
            "Youth academy & scouting", "Contract management",
            "Champions League overview", "Domestic cup overview",
            "View other teams", "Stadium management", "Simulate season (summary)", "Save career", "Exit career"
        ]
        for i, label in enumerate(menu, 1):
            print(f"[{i:02d}] {label}")
        choice = input("Select: ").strip()
        if choice == "1":
            _career_calendar_view(career_state)
        elif choice == "2":
            if not _career_process_date(career_state, play_managed=True):
                print("No managed fixture today, or match deferred.")
        elif choice == "3":
            _career_advance(career_state, 1)
        elif choice == "4":
            upcoming = _career_next_fixture(career_state)
            if upcoming:
                from datetime import date
                gap = (date.fromisoformat(upcoming["date"]) - date.fromisoformat(career_state["current_date"])).days
                _career_advance(career_state, max(0, gap))
            else:
                print("All scheduled fixtures have been completed.")
        elif choice == "5":
            _career_standings(career_state)
        elif choice == "6":
            display_squad(squad)
            display_formation(squad, current_formation)
        elif choice == "7":
            current_formation = change_formation(squad, current_formation)
        elif choice == "8":
            squad = substitute_players(squad, current_formation)
            real_squads[league][managed_team] = squad
        elif choice == "9":
            squad, budget = transfer_market(squad, budget, managed_team, league)
            real_squads[league][managed_team] = squad
        elif choice == "10":
            budget = view_youth_academy(managed_team, budget, league)
        elif choice == "11":
            squad = contract_management(squad, managed_team)
            real_squads[league][managed_team] = squad
        elif choice == "12":
            upcoming = [f for f in career_state["fixtures"] if f["competition"] == "UEFA Champions League"]
            played = sum(f["status"] == "played" for f in upcoming)
            print(f"UEFA Champions League: {played}/{len(upcoming)} fixtures completed.")
            for f in upcoming:
                if managed_team in (f["home"], f["away"]):
                    print(f"{f['date']} | {f['home']} vs {f['away']} | {f['status']}")
        elif choice == "13":
            upcoming = [f for f in career_state["fixtures"] if f["competition"] == "Domestic Cup"]
            played = sum(f["status"] == "played" for f in upcoming)
            print(f"Domestic Cup: {played}/{len(upcoming)} fixtures completed.")
            for f in upcoming:
                if managed_team in (f["home"], f["away"]):
                    print(f"{f['date']} | {f['home']} vs {f['away']} | {f['status']}")
        elif choice == "14":
            view_other_teams()
        elif choice == "15":
            new_budget = view_stadium(managed_team, budget)
            if new_budget is not None:
                budget = new_budget
        elif choice == "16":
            confirm = input("Simulate the rest of the season and start the next one? (y/n): ").strip().lower()
            if confirm == "y":
                career_state = _career_simulate_full_season(career_state, managed_team, league)
        elif choice == "17":
            payload = {
                "managed_team": managed_team, "budget": budget, "league": league,
                "season_data": season_data, "formation": current_formation,
                "career_state": career_state
            }
            save_game_menu(payload)
        elif choice == "18":
            print("Exiting Manager Career.")
            break
        else:
            print("Invalid option.")

        # Season completion: once the calendar has passed the final scheduled fixture
        # and no managed or AI fixtures remain, start the next season automatically.
        if all(f["status"] == "played" for f in career_state["fixtures"]):
            career_state = _career_season_rollover(career_state, managed_team, league)

def view_other_teams():
    print(f"\n{Colors.BOLD}{Colors.CYAN}📋 View Team Squads{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 60)
    
    # Show available leagues
    available_leagues = list(real_squads.keys())
    print(f"\n{Colors.BOLD}{Colors.WHITE}Available leagues:{Colors.RESET}")
    for idx, league_name in enumerate(available_leagues, 1):
        print(f"{Colors.WHITE}{idx}. {league_name}{Colors.RESET}")
    
    try:
        league_choice = int(input(f"\n{Colors.BOLD}Select a league (enter number): {Colors.RESET}"))
        if 1 <= league_choice <= len(available_leagues):
            selected_league = available_leagues[league_choice - 1]
            
            # Show teams in selected league
            teams = list(real_squads[selected_league].keys())
            print(f"\n{Colors.BOLD}{Colors.WHITE}Teams in {selected_league}:{Colors.RESET}")
            for idx, team_name in enumerate(teams, 1):
                print(f"{Colors.WHITE}{idx}. {team_name}{Colors.RESET}")
            
            team_choice = int(input(f"\n{Colors.BOLD}Select a team (enter number): {Colors.RESET}"))
            if 1 <= team_choice <= len(teams):
                selected_team = teams[team_choice - 1]
                squad = real_squads[selected_league][selected_team]
                
                # Generate potentials for each player and ensure age is present
                for player in squad:
                    if 'age' not in player:
                        # Assign realistic age based on rating
                        if player['rating'] >= 85:
                            player['age'] = random.randint(24, 29)
                        elif player['rating'] >= 80:
                            player['age'] = random.randint(23, 28)
                        elif player['rating'] >= 75:
                            player['age'] = random.randint(21, 26)
                        elif player['rating'] >= 70:
                            player['age'] = random.randint(19, 24)
                        else:
                            player['age'] = random.randint(18, 22)
                    
                    if 'potential' not in player:
                        player['potential'] = generate_player_potential(player)
                
                # Show formation options
                formations = ["4-3-3", "4-4-2", "4-2-3-1", "3-5-2"]
                print(f"\n{Colors.BOLD}{Colors.WHITE}Select formation to view team in:{Colors.RESET}")
                for idx, formation in enumerate(formations, 1):
                    print(f"{Colors.WHITE}{idx}. {formation}{Colors.RESET}")
                
                try:
                    formation_choice = int(input(f"\n{Colors.BOLD}Select formation (1-4): {Colors.RESET}"))
                    if 1 <= formation_choice <= len(formations):
                        selected_formation = formations[formation_choice - 1]
                        
                        # Initialize formation for the selected team
                        squad_copy = squad.copy()
                        initialized_squad = initialize_formation(squad_copy, selected_formation)
                        
                        # Display squad list
                        print(f"\n{Colors.BOLD}{Colors.WHITE}Squad of {selected_team}:{Colors.RESET}")
                        print(f"{Colors.CYAN}-" * 80)
                        print(f"{Colors.BOLD}{Colors.WHITE}{'No.':<3} | {'Name':<20} | {'Position':<8} | {'Age':<3} | {'Rating':<6} | {'Potential':<8} | {'Status':<15}{Colors.RESET}")
                        print(f"{Colors.CYAN}-" * 80)
                        
                        # Sort players by position and rating
                        position_order = {"GK": 1, "CB": 2, "LB": 2, "RB": 2, "CDM": 3, "CM": 3, "CAM": 3, "LM": 3, "RM": 3, "LW": 4, "RW": 4, "ST": 4}
                        sorted_squad = sorted(initialized_squad, key=lambda x: (position_order.get(x['position'], 5), -x['rating']))
                        
                        for i, player in enumerate(sorted_squad, 1):
                            name = player['name'][:20].ljust(20)
                            age = player.get('age', '-')
                            potential = player.get('potential', player['rating'])
                            status = get_player_status(player)
                            # Removed: formation_pos = player.get('formation_position', 'Bench')
                            print(f"{i:<3} | {name} | {player['position']:<8} | {age:<3} | {player['rating']:<6} | {potential:<8} | {status if status else ''}")
                        
                        # Show team statistics
                        print(f"\n{Colors.BOLD}{Colors.CYAN}Team Statistics:{Colors.RESET}")
                        avg_rating = sum(p['rating'] for p in squad) / len(squad)
                        print(f"Average Rating: {Colors.YELLOW}{avg_rating:.1f}{Colors.RESET}")
                        print(f"Squad Size: {Colors.YELLOW}{len(squad)}{Colors.RESET}")
                        
                        # Display formation visualization
                        print(f"\n{Colors.BOLD}{Colors.CYAN}Team Formation:{Colors.RESET}")
                        display_formation(initialized_squad, selected_formation)
                        
                        input(f"\n{Colors.BOLD}Press Enter to continue...{Colors.RESET}")
                    else:
                        print(f"{Colors.RED}Invalid formation choice!{Colors.RESET}")
                except ValueError:
                    print(f"{Colors.RED}Please enter a valid formation number!{Colors.RESET}")
            else:
                print(f"{Colors.RED}Invalid team choice!{Colors.RESET}")
        else:
            print(f"{Colors.RED}Invalid league choice!{Colors.RESET}")
    except ValueError:
        print(f"{Colors.RED}Please enter valid numbers!{Colors.RESET}")

def transfer_player(player, from_team, to_team, from_league, to_league):
    """Transfer a player between teams"""
    try:
        if not all([player, from_team, to_team, from_league, to_league]):
            raise ValueError("Missing required transfer information")
        
        # Verify the teams exist in their respective leagues
        if from_league not in real_squads or from_team not in real_squads[from_league]:
            raise ValueError(f"Source team {from_team} not found in {from_league}")
        
        if to_league not in real_squads or to_team not in real_squads[to_league]:
            raise ValueError(f"Destination team {to_team} not found in {to_league}")
        
        # Find and remove player from source team
        source_squad = real_squads[from_league][from_team]
        player_found = False
        for i, p in enumerate(source_squad):
            if p['name'] == player['name']:
                source_squad.pop(i)
                player_found = True
                break
        
        if not player_found:
            raise ValueError(f"Player {player['name']} not found in {from_team}")
        
        # Add player to destination team
        real_squads[to_league][to_team].append(player.copy())
        
        print(f"✅ {player['name']} has been transferred from {from_team} to {to_team}")
        return True
    
    except Exception as e:
        print(f"❌ Transfer failed: {str(e)}")
    return False

def display_match_squads(home, away):
    """Display both teams' squads before a match"""
    print(f"\n{Colors.BOLD}{Colors.CYAN}🏟️ Match Preview{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 60)
    
    # Find teams in real_squads
    home_squad = None
    away_squad = None
    home_league = None
    away_league = None
    
    for league, teams in real_squads.items():
        if home in teams:
            home_squad = teams[home]
            home_league = league
        if away in teams:
            away_squad = teams[away]
            away_league = league
    
    if home_squad and away_squad:
        # Display home team
        print(f"\n{Colors.BOLD}{Colors.WHITE}{home} Squad ({home_league}):{Colors.RESET}")
        print(f"{Colors.CYAN}-" * 40)
        position_order = {"GK": 1, "CB": 2, "LB": 2, "RB": 2, "CDM": 3, "CM": 3, "CAM": 3, "LM": 3, "RM": 3, "LW": 4, "RW": 4, "ST": 4}
        sorted_squad = sorted(home_squad, key=lambda x: (position_order.get(x['position'], 5), -x['rating']))
        
        for player in sorted_squad:
            print(f"{Colors.WHITE}{player['position']:<4} | {player['name']:<20} | {player['rating']}{Colors.RESET}")
        
        # Display away team
        print(f"\n{Colors.BOLD}{Colors.WHITE}{away} Squad ({away_league}):{Colors.RESET}")
        print(f"{Colors.CYAN}-" * 40)
        sorted_squad = sorted(away_squad, key=lambda x: (position_order.get(x['position'], 5), -x['rating']))
        
        for player in sorted_squad:
            print(f"{Colors.WHITE}{player['position']:<4} | {player['name']:<20} | {player['rating']}{Colors.RESET}")
        
        # Show average ratings
        home_avg = sum(p['rating'] for p in home_squad) / len(home_squad)
        away_avg = sum(p['rating'] for p in away_squad) / len(away_squad)
        print(f"\n{Colors.BOLD}{Colors.CYAN}Team Ratings:{Colors.RESET} {home}: {Colors.YELLOW}{home_avg:.1f}{Colors.RESET} - {away}: {Colors.YELLOW}{away_avg:.1f}{Colors.RESET}")
        
        input(f"\n{Colors.BOLD}Press Enter to start the match...{Colors.RESET}")

def main():
    while True:
        # fancy header
        print(Colors.CYAN + "╔══════════════════════════════════════════════╗" + Colors.ENDC)
        print(Colors.BOLD + Colors.YELLOW + "         ⚽  ULTIMATE MANAGER MODE  ⚽" + Colors.ENDC)
        print(Colors.CYAN + "╚══════════════════════════════════════════════╝" + Colors.ENDC)

        # options
        print(Colors.GREEN + " [1] " + Colors.ENDC + Colors.BOLD + "🚀 Start New Career")
        print(Colors.GREEN + " [2] " + Colors.ENDC + Colors.BOLD + "💾 Load Save")
        print(Colors.GREEN + " [3] " + Colors.ENDC + Colors.BOLD + "🏟️  Club Editor")
        print(Colors.GREEN + " [4] " + Colors.ENDC + Colors.BOLD + "⬅️  Back to Main Menu")

        print(Colors.CYAN + "──────────────────────────────────────────────" + Colors.ENDC)

        # input
        choice = input(Colors.BOLD + Colors.YELLOW + "👉 Pick your destiny: " + Colors.ENDC)

        # handling options
        if choice == "1":
            manager_mode(load_save=False)
        elif choice == "2":
            manager_mode(load_save=True)
        elif choice == "3":
            view_other_teams()
        elif choice == "4":
            print("\n👋 Back to Main Menu...")
            break
        else:
            print(Colors.RED + "❌ Invalid choice, rookie. Try again!" + Colors.ENDC)




def get_player_status(player):
    """Get special status for players based on potential and age"""
    age = player.get('age', 25)
    current_rating = player['rating']
    potential = player.get('potential', current_rating)
    
    # Calculate potential difference
    potential_diff = potential - current_rating

    # Special statuses for young players (wonderkids, high potential)
    if age <= 21:
        if potential >= 90 and potential_diff >= 5:
            return "🌟 Has that special something" # Young, very high potential
        elif potential >= 85 and potential_diff >= 3:
            return "⭐ An exciting prospect" # Young, high potential
        elif potential_diff >= 10:
            return "📈 Showing great potential" # Large potential gap
    elif age <= 24:
        if potential >= 88 and potential_diff >= 2:
            return "💫 At the club since youth" # High potential, slightly older
        elif potential_diff >= 8:
            return "📊 High potential" # Significant potential gap

    # General statuses for all players based on potential relative to current rating
    if potential_diff > 0:
        if potential_diff >= 5:
            return "🚀 Still Developing" # Significant room for growth
        else:
            return "⬆️ Developing" # Some room for growth
    elif potential_diff == 0:
        if age <= 25:
            return "↔️ Stable" # In prime or fully developed
        else:
            return "➖ Maintaining Form" # Older, maintaining rating
    else: # potential_diff < 0 (potential is lower than current rating, implying decline)
        return "⬇️ Approaching Decline" # Older player, potential lower than current

def apply_season_growth(squad, managed_team_name, managed_team_league, quiet=False, is_managed=False):
    """Apply end of season growth to players based on age and potential.

    When ``is_managed`` is False (an AI club), expiring contracts are renewed
    automatically so the squad is not gutted season after season. Only the
    club the user manages runs the manual contract system.
    """

    # Create a copy of the squad to work with
    updated_squad = []
    player_updates = [] # List to store update messages
    
    for player in squad:
        # Create a new player dictionary with all attributes
        updated_player = player.copy()
        
        # Store previous rating for comparison
        old_rating = updated_player['rating']
        
        # Increase age
        if 'age' not in updated_player:
            # Assign realistic age if not present
            if updated_player['rating'] >= 85:
                updated_player['age'] = random.randint(24, 29)
            elif updated_player['rating'] >= 80:
                updated_player['age'] = random.randint(23, 28)
            elif updated_player['rating'] >= 75:
                updated_player['age'] = random.randint(21, 26)
            else:
                updated_player['age'] = random.randint(18, 23)
        else:
            updated_player['age'] += 1

        # Generate or update potential
        if 'potential' not in updated_player:
            updated_player['potential'] = generate_player_potential(updated_player)
        
        # Calculate growth based on age and potential
        age = updated_player['age']
        current_rating = updated_player['rating']
        potential = updated_player['potential']
        
        # Calculate gap to potential
        rating_to_potential = potential - current_rating
        
        # Base growth calculation with higher chances for young players
        if age <= 21:
            max_growth = min(5, rating_to_potential)  # Can grow up to 5 points, but not exceed potential
            chance_of_growth = 0.95  # 95% chance for very young players
        elif age <= 23:
            max_growth = min(4, rating_to_potential)
            chance_of_growth = 0.85  # 85% chance
        elif age <= 25:
            max_growth = min(3, rating_to_potential)
            chance_of_growth = 0.75  # 75% chance
        elif age <= 28:
            max_growth = min(2, rating_to_potential)
            chance_of_growth = 0.60  # 60% chance
        elif age <= 31:
            max_growth = min(1, rating_to_potential)
            chance_of_growth = 0.40  # 40% chance
        else:
            # Players over 31 might decline
            max_growth = -1
            chance_of_growth = 0.70  # 70% chance of decline
        
        # Adjust growth based on distance from potential
        if rating_to_potential > 0:
            # Calculate growth rate based on potential gap
            potential_factor = rating_to_potential / 10  # 10% of the gap to potential
            max_growth = min(max_growth + int(potential_factor), rating_to_potential)  # Can't exceed gap to potential
            
            # Higher chance of growth if far from potential
            chance_of_growth = min(chance_of_growth + (rating_to_potential / 20), 0.95)
        
        # Apply random growth within limits
        if random.random() < chance_of_growth:
            # Determine growth/decline range
            growth_lower_bound = 0
            growth_upper_bound = 0
            
            if age <= 21:
                growth_lower_bound = 1
                growth_upper_bound = 5
            elif age <= 23:
                growth_lower_bound = 0
                growth_upper_bound = 4
            elif age <= 25:
                growth_lower_bound = 0
                growth_upper_bound = 3
            elif age <= 28:
                growth_lower_bound = 0
                growth_upper_bound = 2
            elif age <= 31:
                growth_lower_bound = -1
                growth_upper_bound = 1
            else: # age > 31, mostly decline
                growth_lower_bound = -5
                growth_upper_bound = -1

            # Adjust based on potential remaining
            if rating_to_potential > 0: # Still has potential to grow
                growth_upper_bound = min(growth_upper_bound, rating_to_potential)
                # Ensure lower bound doesn't exceed upper bound if potential is small
                growth_lower_bound = min(growth_lower_bound, growth_upper_bound)
                # Add a floor to min_growth to ensure some growth if potential is there for young players
                if age <= 25:
                    growth_lower_bound = max(growth_lower_bound, 0)

            else: # At or above potential, or declining (rating_to_potential <= 0)
                # Cannot grow past current rating if potential is lower or equal
                growth_upper_bound = min(growth_upper_bound, 0)
                # Can decline more significantly if far below potential and older, or just generally declining
                growth_lower_bound = min(growth_lower_bound, max(-5, rating_to_potential)) # Decline by at least -5 or up to rating_to_potential if more negative

            # Final check to ensure valid range for random.randint
            if growth_lower_bound > growth_upper_bound:
                growth_lower_bound = growth_upper_bound # Set bounds equal if inverted

            growth = random.randint(growth_lower_bound, growth_upper_bound)
            
            new_rating = current_rating + growth
            # Ensure rating doesn't exceed potential and doesn't go below 50
            new_rating = min(new_rating, potential) # Clamp to potential
            new_rating = max(new_rating, 50) # Clamp to minimum of 50 OVR
            
            # Update the player's rating
            updated_player['rating'] = new_rating
            
            # Capture development message for later printing
            if new_rating > old_rating:
                player_updates.append(f"📈 {updated_player['name']} ({updated_player['position']}, {age} years) +{new_rating - old_rating}: {old_rating} → {new_rating} (Potential: {potential})")
            elif new_rating < old_rating:
                player_updates.append(f"📉 {updated_player['name']} ({updated_player['position']}, {age} years) {new_rating - old_rating}: {old_rating} → {new_rating} (Potential: {potential})")
            else:
                player_updates.append(f"➖ {updated_player['name']} ({updated_player['position']}, {age} years): Maintained at {old_rating} (Potential: {potential})")
        else:
            # Player did not grow/decline this season based on chance_of_growth
            player_updates.append(f"➖ {updated_player['name']} ({updated_player['position']}, {age} years): Maintained at {current_rating} (Potential: {potential})")
        
        # Contract expiry is processed once for each age/season rollover.
        # Expired players are removed from the club and retained in the free-agent pool.
        expiry_result = process_contract_expiries([updated_player], managed_team_name, quiet=quiet)
        if expiry_result:
            updated_squad.append(expiry_result[0])
        elif not is_managed:
            # AI clubs renew expiring contracts instead of losing the player, so
            # squads are not gutted season after season. Only the managed club
            # runs the manual contract system (contract_management screen).
            updated_player["contract_years"] = 1 if int(updated_player.get("age", 25)) >= 32 else 3
            updated_player["contract_status"] = "Active"
            updated_player["contract_club"] = managed_team_name
            updated_player["contract_last_processed_age"] = int(updated_player.get("age", 0))
            updated_squad.append(updated_player)
            if not quiet:
                player_updates.append(
                    f"📝 {updated_player['name']} ({updated_player['position']}) "
                    f"contract renewed by {managed_team_name}."
                )
    
    # Handle retirements
    final_squad = []
    for player in updated_squad:
        age = player.get('age', 25)
        # Players consider retirement from age 31
        if age >= 31:
            retirement_chance = 0.05 * (age - 30) # 5% chance at 31, 10% at 32, etc.
            # Increase retirement chance if rating is low and age is high
            if player['rating'] < 70 and age >= 33:
                retirement_chance += 0.10
            if random.random() < retirement_chance:
                player_updates.append(f"{Colors.RED}👋 Retirement Announcement: {player['name']} ({player['age']}) has decided to retire!{Colors.RESET}")
                
                # Generate Regen Player
                # Determine regen potential based on the retiring player's current rating
                if player['rating'] >= 85: # Elite players get very high potential regens
                    regen_potential = random.randint(90, 99)
                elif player['rating'] >= 80: # High-rated players get high potential regens
                    regen_potential = random.randint(85, 95)
                elif player['rating'] >= 75: # Decent players get good potential regens
                    regen_potential = random.randint(78, 88)
                else: # Average/lower-rated players get more moderate potential regens
                    regen_potential = random.randint(player['rating'] + 5, player['rating'] + 15) # Base on their retirement OVR
                    regen_potential = min(regen_potential, 85) # Cap for lower-rated player regens

                regen_position = player['position']
                # Calculate a realistic starting OVR for a 17-year-old regen
                # It should be significantly lower than potential, allowing for growth
                regen_rating = max(50, regen_potential - random.randint(15, 25)) 
                
                new_regen_player = {
                    'name': f"New Talent ({regen_position})", # Placeholder name
                    'position': regen_position,
                    'rating': regen_rating,
                    'age': 17,
                    'potential': regen_potential
                }
                final_squad.append(new_regen_player) # Add regen to the final squad
                player_updates.append(f"{Colors.BRIGHT_GREEN}✨ Regen Spotted! {new_regen_player['name']} ({new_regen_player['position']}) with {new_regen_player['rating']} OVR (Potential: {new_regen_player['potential']}) has joined the club!{Colors.RESET}")
                continue # Do not add the retired player to final squad
        final_squad.append(player)
    
    # Return both the updated squad and the list of updates
    return final_squad, player_updates


def grow_all_clubs(managed_league=None, managed_team=None):
    """Age and develop every club's squad, returning only the managed club's lines.

    The whole football world progresses between seasons, not just the club the
    user manages, so the transfer market reflects every club's development.
    """
    managed_updates = []
    for league_name, teams_in_league in list(real_squads.items()):
        for team_name, squad in list(teams_in_league.items()):
            is_managed = managed_league is not None and league_name == managed_league and team_name == managed_team
            updated_squad, updates = apply_season_growth(squad, team_name, league_name, quiet=not is_managed, is_managed=is_managed)
            real_squads[league_name][team_name] = updated_squad
            if is_managed:
                managed_updates = updates
    return managed_updates

def normalize_team_name(team_name):
    """Convert team names to their standardized format"""
    team_name_map = {
        "Manchester United": "Man Utd",
        "Newcastle United": "Newcastle Utd",
        "Nottingham Forest": "Nott'm Forest",
        "Bournemouth": "AFC Bournemouth",
        # "Manchester City": "Man City", # Removed this line to keep Manchester City as is
        "Tottenham Hotspur": "Spurs",
        "Wolverhampton": "Wolves",
        "West Ham United": "West Ham",
        # Add more mappings as needed
    }
    return team_name_map.get(team_name, team_name)

def quick_simulate_champions_league(qualified_teams, managed_team=None):
    """Quick simulation of Champions League based on team ratings"""
    print(f"\n{Colors.BOLD}{Colors.CYAN}🏆 Champions League Quick Simulation{Colors.RESET}")
    
    if not qualified_teams:
        print(f"{Colors.YELLOW}⚠️ No qualified teams for Champions League simulation.{Colors.RESET}")
        return None, "Not Applicable" # Return progress as well

    # Calculate team strengths
    team_strengths = {}
    managed_team_cl_progress = "Group Stage" # Initialize managed team's CL progress

    for team in qualified_teams:
        for league_teams in real_squads.values():
            if team in league_teams:
                squad = league_teams[team]
                if squad:
                    total_rating = sum(p['rating'] for p in squad)
                    team_strengths[team] = total_rating / len(squad)
                    break
        if team not in team_strengths:
            team_strengths[team] = 70

    # Group Stage
    num_groups = 8
    teams_per_group = 4
    groups = {chr(65+i): [] for i in range(num_groups)}
    
    # Randomly assign teams to groups
    random.shuffle(qualified_teams)
    for i, team in enumerate(qualified_teams):
        group_letter = chr(65 + (i // teams_per_group))
        groups[group_letter].append(team)
    
    # Simulate group matches and get qualified teams
    knockout_teams = []
    for group_letter, group_teams in groups.items():
        print(f"\n{Colors.BOLD}{Colors.WHITE}Group {group_letter} Results:{Colors.RESET}")
        
        # Simulate all matches and calculate points
        points = {team: 0 for team in group_teams}
        for home in group_teams:
            for away in group_teams:
                if home != away:
                    # Calculate match result based on team strengths
                    home_strength = team_strengths[home]
                    away_strength = team_strengths[away]
                    
                    # Add home advantage
                    strength_diff = (home_strength - away_strength + 3) / 100
                    
                    # Simulate result
                    result = random.random()
                    if result < (0.45 + strength_diff):  # Home win
                        points[home] += 3
                    elif result < (0.8 + strength_diff):  # Draw
                        points[home] += 1
                        points[away] += 1
                    else:  # Away win
                        points[away] += 3
        
        # Sort teams by points
        group_standings = sorted(points.items(), key=lambda x: x[1], reverse=True)
        
        # Display group results
        for pos, (team, pts) in enumerate(group_standings, 1):
            team_name = team
            if team == managed_team:
                team_name = f"{Colors.BRIGHT_GREEN}➡️ {team}{Colors.RESET}"
            else:
                team_name = f"{Colors.WHITE}{team}{Colors.RESET}"
            print(f"{Colors.WHITE}{pos}. {team_name} - {pts} pts{Colors.RESET}")
        
        # Top 2 teams qualify
        group_qualifiers = [team for team, _ in group_standings[:2]]
        knockout_teams.extend(group_qualifiers)

        # Update managed team progress if qualified from group
        if managed_team and managed_team in group_teams and managed_team in group_qualifiers:
            managed_team_cl_progress = "Round of 16"

    print(f"\n{Colors.BOLD}{Colors.CYAN}Knockout Stage:{Colors.RESET}")
    
    # Simulate knockout rounds
    rounds = [
        ("Round of 16", 16, "Round of 16"),
        ("Quarter-finals", 8, "Quarter-final"),
        ("Semi-finals", 4, "Semi-final"),
        ("Final", 2, "Runner-up")
    ]
    
    remaining_teams = knockout_teams
    for round_name, num_teams, progress_stage in rounds:
        # If managed team is eliminated, don't update progress further
        if managed_team and managed_team_cl_progress not in ["Winner", "Runner-up", "Semi-final", "Quarter-final", "Round of 16", "Group Stage"] and managed_team not in remaining_teams:
            break

        print(f"\n{Colors.BOLD}{Colors.WHITE}{round_name}:{Colors.RESET}")
        
        # Pair teams for matches
        random.shuffle(remaining_teams)
        matches = [(remaining_teams[i], remaining_teams[i+1]) 
                  for i in range(0, num_teams, 2)]
        
        winners = []
        for home, away in matches:
            # Two-legged tie except for final
            if round_name != "Final":
                # First leg
                home_strength = team_strengths[home]
                away_strength = team_strengths[away]
                
                # Simulate both legs
                agg_home_goals = 0
                agg_away_goals = 0
                
                # First leg
                strength_diff = (home_strength - away_strength) / 80
                home_goals = max(0, min(4, int(random.gauss(1.5 + strength_diff, 0.8))))
                away_goals = max(0, min(3, int(random.gauss(1.0 - strength_diff, 0.8))))
                agg_home_goals += home_goals
                agg_away_goals += away_goals
                
                # Second leg (reverse home/away)
                strength_diff = (away_strength - home_strength) / 80
                away_goals_2 = max(0, min(4, int(random.gauss(1.5 + strength_diff, 0.8))))
                home_goals_2 = max(0, min(3, int(random.gauss(1.0 - strength_diff, 0.8))))
                agg_home_goals += home_goals_2
                agg_away_goals += away_goals_2
                
                print(f"{Colors.WHITE}{home} vs {away}: {agg_home_goals}-{agg_away_goals} on aggregate{Colors.RESET}")
                
                # Determine winner
                if agg_home_goals > agg_away_goals:
                    winner = home
                elif agg_away_goals > agg_home_goals:
                    winner = away
                else:
                    # If tied, slightly favor the team with better rating
                    winner = home if team_strengths[home] >= team_strengths[away] else away
            
            else:
                # Final - single match with extra time/penalties if needed
                home_strength = team_strengths[home]
                away_strength = team_strengths[away]
                
                strength_diff = (home_strength - away_strength) / 100
                home_goals = max(0, min(4, int(random.gauss(1.2 + strength_diff, 0.8))))
                away_goals = max(0, min(4, int(random.gauss(1.2 - strength_diff, 0.8))))
                
                print(f"{Colors.WHITE}Final: {home} {home_goals}-{away_goals} {away}{Colors.RESET}")
                
                if home_goals > away_goals:
                    winner = home
                elif away_goals > home_goals:
                    winner = away
                else:
                    # Penalties - 55-45 advantage to team with higher rating
                    winner = home if (random.random() < (0.5 + (strength_diff/2))) else away
                    print(f"{Colors.YELLOW}{winner} wins on penalties!{Colors.RESET}")
            
            winners.append(winner)
            
            # Update managed team progress if they reached this stage and are still in
            if managed_team and managed_team == winner:
                managed_team_cl_progress = progress_stage if round_name != "Final" else "Winner"
            elif managed_team and managed_team in [home, away] and managed_team != winner and round_name == "Final":
                managed_team_cl_progress = "Runner-up" # Lost the final

        remaining_teams = winners
    
    champion = remaining_teams[0]
    print(f"\n{Colors.BRIGHT_GREEN}🏆 {champion} wins the Champions League!{Colors.RESET}")
    
    return champion, managed_team_cl_progress # Return progress as well

def process_transfer_requests(squad, budget, managed_team, league_name):
    """Process incoming transfer requests"""
    requests = generate_transfer_requests(squad, managed_team, league_name)
    
    if not requests:
        print("\nNo transfer requests received.")
        return squad, budget
    
    print("\n📨 Transfer Requests")
    print("=" * 60)
    
    for request in requests:
        club = request['club']
        player = request['player']
        max_budget = request['max_budget']
        
        success, fee = handle_transfer_request(player, club, squad, managed_team)
        
        if success:
            # Remove player from squad
            squad.remove(player)
            # Update budget
            budget += fee / 1000000
            # Generate transfer news
            news = generate_transfer_news(club, managed_team, player, fee)
            print(f"\n📰 {news}")
    
    return squad, budget

def generate_transfer_requests(squad, managed_team, league_name):
    """Generate realistic transfer requests from AI clubs"""
    requests = []
    
    # Club tiers based on prestige and budget
    top_clubs = {
        'Real Madrid': {'max_budget': 400, 'min_rating': 85},
        'Manchester City': {'max_budget': 450, 'min_rating': 83},
        'Bayern München': {'max_budget': 400, 'min_rating': 84},
        'PSG': {'max_budget': 400, 'min_rating': 84},
        'Manchester United': {'max_budget': 400, 'min_rating': 82},
        'Liverpool': {'max_budget': 350, 'min_rating': 82},
        'Barcelona': {'max_budget': 350, 'min_rating': 83}
    }
    
    mid_tier_clubs = {
        'Arsenal': {'max_budget': 350, 'min_rating': 80},
        'Chelsea': {'max_budget': 300, 'min_rating': 80},
        'Tottenham': {'max_budget': 250, 'min_rating': 78},
        'Atletico Madrid': {'max_budget': 250, 'min_rating': 80},
        'AC Milan': {'max_budget': 250, 'min_rating': 78},
        'Inter Milan': {'max_budget': 280, 'min_rating': 78},
        'Dortmund': {'max_budget': 230, 'min_rating': 78}
    }
    
    other_clubs = {
        'Newcastle': {'max_budget': 250, 'min_rating': 75},
        'Aston Villa': {'max_budget': 170, 'min_rating': 75},
        'West Ham': {'max_budget': 180, 'min_rating': 75},
        'Sevilla': {'max_budget': 100, 'min_rating': 75},
        'Roma': {'max_budget': 200, 'min_rating': 75},
        'Leverkusen': {'max_budget': 250, 'min_rating': 75},
        'Leipzig': {'max_budget': 200, 'min_rating': 75}
    }
    
    # Position needs for each club
    club_needs = {
        'Real Madrid': ['ST', 'RW'],
        'Manchester City': ['LB', 'CM'],
        'Bayern München': ['RB', 'CB'],
        'PSG': ['CDM', 'CB'],
        'Manchester United': ['ST', 'CB'],
        'Arsenal': ['ST', 'CDM'],
        'Chelsea': ['ST', 'CB'],
        'Tottenham': ['CB', 'CM'],
        'Newcastle': ['CAM', 'RW'],
        'Aston Villa': ['ST', 'CM'],
        'Liverpool': ['CDM', 'CB'],
        'Barcelona': ['RB', 'CDM']
    }
    
    # Generate 1-3 transfer requests
    num_requests = random.randint(1, 3)
    
    for _ in range(num_requests):
        # Randomly select a club tier
        tier = random.choices(['top', 'mid', 'other'], weights=[0.2, 0.3, 0.5])[0]
        
        if tier == 'top':
            clubs = top_clubs
        elif tier == 'mid':
            clubs = mid_tier_clubs
        else:
            clubs = other_clubs
        
        # Select a random club from the tier
        club_name = random.choice(list(clubs.keys()))
        club_info = clubs[club_name]
        
        # Get club's position needs
        needed_positions = club_needs.get(club_name, ['ST', 'CM', 'CB'])  # Default positions if not specified
        
        # Find suitable players from squad
        suitable_players = []
        for player in squad:
            # Check if player meets club's minimum rating requirement
            if player['rating'] >= club_info['min_rating']:
                # Check if player's position is needed
                if player['position'] in needed_positions:
                    # Calculate player value
                    value = calculate_player_value(player)
                    # Check if club can afford (with some buffer for negotiation)
                    if value <= club_info['max_budget'] * 1000000 * 1.2:
                        suitable_players.append(player)
        
        # If suitable players found, add a transfer request
        if suitable_players:
            target_player = random.choice(suitable_players)
            requests.append({
                'club': club_name,
                'player': target_player,
                'max_budget': club_info['max_budget']
            })
    
    return requests

def handle_transfer_request(player, requesting_club, squad, managed_team):
    """Handle incoming transfer requests for your players"""
    player_value = calculate_player_value(player)
    
    print(f"\n📨 Transfer Request Received")
    print("=" * 60)
    print(f"{requesting_club} is interested in {player['name']}")
    
    # Calculate initial offer (80-90% of value)
    initial_offer = player_value * random.uniform(0.8, 0.9)
    print(f"\nPlayer Value: ${player_value:,.2f}")
    print(f"Initial Offer: ${initial_offer:,.2f}")
    
    while True:
        print("\nOptions:")
        print("1. Accept Offer")
        print("2. Reject Offer")
        print("3. Make Counter-offer")
        print("4. Mark as Not for Sale")
        
        choice = input("\nYour choice (1-4): ").strip()
        
        if choice == "1":
            # Accept the offer
            return True, initial_offer
        elif choice == "2":
            # Reject but keep negotiating
            new_offer = initial_offer * random.uniform(1.1, 1.2)
            print(f"\n{requesting_club} increases offer to ${new_offer:,.2f}")
            initial_offer = new_offer
        elif choice == "3":
            try:
                counter = float(input("\nEnter your counter-offer (in millions): ")) * 1000000
                if counter <= player_value * 1.5:  # Club will consider reasonable counter-offers
                    if random.random() < (player_value / counter):  # Higher chance to accept if closer to value
                        print(f"\n✅ {requesting_club} accepts your counter-offer!")
                        return True, counter
                    else:
                        new_offer = counter * random.uniform(0.9, 0.95)
                        print(f"\n{requesting_club} counter-offers: ${new_offer:,.2f}")
                        initial_offer = new_offer
                else:
                    print("\n❌ Counter-offer too high! Negotiations broken down.")
                    return False, 0
            except ValueError:
                print("❌ Invalid amount!")
        elif choice == "4":
            print(f"\n{player['name']} marked as not for sale.")
            return False, 0
        else:
            print("❌ Invalid choice!")

def _randint_clamped(lo, hi):
    """randint that never raises on an inverted range; clamps lo to hi."""
    lo, hi = int(lo), int(hi)
    if lo > hi:
        lo, hi = hi, lo
    if lo == hi:
        return lo
    return random.randint(lo, hi)


def generate_player_potential(player):
    """Generate realistic potential rating for a player based on age, current rating, and position"""
    age = player.get('age', 25)
    current_rating = player['rating']
    position = player.get('position', 'ST')

    # Initialize potential. This will be adjusted.
    potential = current_rating

    # Potential adjustments based on age and current rating for more variation
    if age <= 18: # Very Young, specifically for wonderkids like Yamal
        if current_rating >= 80:
            potential = _randint_clamped(max(current_rating + 8, 90), 99) # High-rated youngsters get very high potential
        elif current_rating >= 70:
            potential = _randint_clamped(max(current_rating + 10, 85), 95)
        else:
            potential = _randint_clamped(max(current_rating + 12, 80), 92)
    elif age <= 20: # Still very young, high growth potential
        if current_rating >= 80:
            potential = _randint_clamped(max(current_rating + 5, 87), 98) # High-rated youngsters still grow
        elif current_rating >= 70:
            potential = _randint_clamped(max(current_rating + 8, 82), 94)
        else:
            potential = _randint_clamped(max(current_rating + 10, 78), 90)
    elif age <= 23: # Young: Still strong growth potential
        if current_rating >= 80:
            potential = _randint_clamped(max(current_rating + 3, 84), 96)
        elif current_rating >= 70:
            potential = _randint_clamped(max(current_rating + 5, 79), 92)
        else:
            potential = _randint_clamped(max(current_rating + 7, 74), 88)
    elif age <= 26: # Approaching Prime: Moderate growth potential
        if current_rating >= 80:
            potential = _randint_clamped(max(current_rating + 1, 82), 94)
        elif current_rating >= 70:
            potential = _randint_clamped(max(current_rating + 2, 75), 88)
        else:
            potential = _randint_clamped(max(current_rating + 3, 70), 85)
    elif age <= 29: # Prime: Maintain or slight growth/decline
        potential_change = random.randint(-2, 2) # Small fluctuations
        potential = current_rating + potential_change
    elif age <= 32: # Past Prime: More likely to decline
        potential_change = random.randint(-4, -1)
        potential = current_rating + potential_change
    else: # Older Players: Significant decline
        potential_change = random.randint(-7, -3)
        potential = current_rating + potential_change

    # Ensure potential doesn't exceed 99 and doesn't go below a reasonable minimum (e.g., 50)
    potential = min(99, potential)
    potential = max(50, potential)

    # Specific position maximums (ensure realism for top-tier players)
    position_max_potential = {
        'GK': 95,
        'CB': 94,
        'RB': 92,
        'LB': 92,
        'CDM': 93,
        'CM': 96,
        'CAM': 96,
        'RW': 99,
        'LW': 98,
        'ST': 99
    }

    max_allowed = position_max_potential.get(position, 94)
    potential = min(potential, max_allowed)

    # Ensure potential is at least current rating for younger/prime players not in decline
    if age <= 29 and potential < current_rating:
        potential = current_rating  # Potential should not be lower than current OVR for these players

    # Final clamp to ensure values are within bounds
    potential = min(99, potential)
    potential = max(50, potential)

    return potential

def play_domestic_cup(teams, managed_team=None, selected_league=None):
    print(f"\n{Colors.BOLD}{Colors.CYAN}🏆 Domestic Cup{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 60)
    
    # Ensure teams list is a copy to avoid modifying the original
    current_cup_teams = list(teams)
    
    # Filter teams to ensure only those from the selected league are included
    if selected_league and selected_league in real_squads:
        current_cup_teams = [team for team in current_cup_teams if team in real_squads[selected_league]]

    if not current_cup_teams:
        print(f"{Colors.YELLOW}⚠️ No teams remaining in {selected_league} for Domestic Cup after filtering.{Colors.RESET}")
        return None


    random.shuffle(current_cup_teams)

    # Determine the starting round based on the number of teams
    initial_num_teams = len(current_cup_teams) # Capture initial count for setup
    if initial_num_teams > 32:
        import math
        initial_num_teams = 2**int(math.log2(initial_num_teams))
        current_cup_teams = random.sample(current_cup_teams, initial_num_teams)
        print(f"{Colors.YELLOW}Reducing {len(teams)} teams to {initial_num_teams} for Domestic Cup (Round of {initial_num_teams}){Colors.RESET}")
        time.sleep(2)
    
    rounds = {
        32: "Round of 32",
        16: "Round of 16",
        8: "Quarter-finals",
        4: "Semi-finals",
        2: "Final"
    }

    while len(current_cup_teams) >= 2:
        num_teams_in_round = len(current_cup_teams)
        round_name = rounds.get(num_teams_in_round, f"Round of {num_teams_in_round}")
        print(f"\n{Colors.BOLD}{Colors.WHITE}{round_name}{Colors.RESET}")
        print(f"{Colors.CYAN}-" * 30)
        
        # Handle odd number of teams with a bye
        bye_team = None
        if num_teams_in_round % 2 != 0 and num_teams_in_round > 1:
            bye_team = random.choice(current_cup_teams)
            current_cup_teams.remove(bye_team)
            print(f"{Colors.YELLOW}➡️ {bye_team} receives a bye and advances to the next round!{Colors.RESET}")

        random.shuffle(current_cup_teams)
        matches = [(current_cup_teams[i], current_cup_teams[i+1]) 
                   for i in range(0, len(current_cup_teams), 2)] # Corrected range
        
        winners = []
        if bye_team:
            winners.append(bye_team) # Add the bye team to winners

        for home, away in matches:
            print(f"\n{Colors.BOLD}{Colors.WHITE}⚽ {home} vs {away}{Colors.RESET}")
            
            watch_detailed = False
            if managed_team in [home, away]:
                watch_detailed = input(f"{Colors.BOLD}Would you like to watch a detailed simulation? (y/n): {Colors.RESET}").lower() == 'y'
            
            if watch_detailed:
                home_goals, away_goals = simulate_detailed_match(home, away)
            else:
                home_goals, away_goals = simulate_match(home, away)
                print(f"{Colors.WHITE}Result: {home} {home_goals} - {away_goals} {away}{Colors.RESET}")
            
            # Determine winner, go to penalties if draw
            if home_goals == away_goals:
                print(f"{Colors.YELLOW}Match ends in a draw! Going to penalties!{Colors.RESET}")
                # Prepare stats for penalty shootout
                home_squad_for_penalties = None
                away_squad_for_penalties = None
                for league_squads in real_squads.values():
                    if home in league_squads: home_squad_for_penalties = league_squads[home].copy()
                    if away in league_squads: away_squad_for_penalties = league_squads[away].copy()
                
                if home_squad_for_penalties and away_squad_for_penalties:
                    home_stats_for_penalties = {"players": home_squad_for_penalties, "red_cards": []}
                    away_stats_for_penalties = {"players": away_squad_for_penalties, "red_cards": []}
                    winner = simulate_penalty_shootout(home, away, home_stats_for_penalties, away_stats_for_penalties)
                else:
                    # Fallback if squad data not found for some reason
                    winner = random.choice([home, away])
                    print(f"{Colors.YELLOW}Could not find squad data for penalties. Random winner: {winner}{Colors.RESET}")
            else:
                winner = home if home_goals > away_goals else away
            
            winners.append(winner)
            print(f"{Colors.BRIGHT_GREEN}🎉 {winner} advances!{Colors.RESET}")
            
            if managed_team in [home, away]:
                input(f"\n{Colors.BOLD}Press Enter to continue...{Colors.RESET}")
        
        current_cup_teams = winners
        num_teams_in_round = len(current_cup_teams)
        
    cup_winner = current_cup_teams[0]
    print(f"\n{Colors.BOLD}{Colors.BRIGHT_GREEN}🏆 {cup_winner} lifts the Domestic Cup!{Colors.RESET}")
    return cup_winner

def quick_simulate_domestic_cup(teams, managed_team=None, selected_league=None):
    print(f"\n{Colors.BOLD}{Colors.CYAN}🏆 Domestic Cup Quick Simulation{Colors.RESET}")
    print(f"{Colors.CYAN}=" * 60)

    if not teams:
        print(f"{Colors.YELLOW}⚠️ No teams provided for Domestic Cup simulation.{Colors.RESET}")
        return None

    current_cup_teams = list(teams)
    

    # Filter teams to ensure only those from the selected league are included
    if selected_league and selected_league in real_squads:
        current_cup_teams = [team for team in current_cup_teams if team in real_squads[selected_league]]
    
    if not current_cup_teams:
        print(f"{Colors.YELLOW}⚠️ No teams remaining in {selected_league} for Domestic Cup after filtering.{Colors.RESET}")
        return None


    random.shuffle(current_cup_teams)

    num_teams_to_start_round = len(current_cup_teams)
    if num_teams_to_start_round > 32:
        import math
        num_teams_to_start_round = 2**int(math.log2(num_teams_to_start_round))
        current_cup_teams = random.sample(current_cup_teams, num_teams_to_start_round)
        print(f"{Colors.YELLOW}Reducing {len(teams)} teams to {num_teams_to_start_round} for Domestic Cup (Round of {num_teams_to_start_round}){Colors.RESET}")

    rounds = {
        32: "Round of 32",
        16: "Round of 16",
        8: "Quarter-finals",
        4: "Semi-finals",
        2: "Final"
    }

    while len(current_cup_teams) >= 2:
        num_teams_in_round = len(current_cup_teams)
        round_name = rounds.get(num_teams_in_round, f"Round of {num_teams_in_round}")
        print(f"\n{Colors.BOLD}{Colors.WHITE}{round_name}{Colors.RESET}")
        
        # Handle odd number of teams with a bye
        bye_team = None
        if num_teams_in_round % 2 != 0 and num_teams_in_round > 1:
            bye_team = random.choice(current_cup_teams)
            current_cup_teams.remove(bye_team)
            print(f"{Colors.YELLOW}➡️ {bye_team} receives a bye and advances to the next round!{Colors.RESET}")
            
        random.shuffle(current_cup_teams)
        matches = [(current_cup_teams[i], current_cup_teams[i+1]) 
                   for i in range(0, len(current_cup_teams), 2)]
        
        winners = []
        if bye_team:
            winners.append(bye_team) # Add the bye team to winners

        for home, away in matches:
            # Simulate match using quick method
            home_strength = get_team_strength(home)
            away_strength = get_team_strength(away)
            
            # Apply home advantage
            home_strength *= (1 + 0.15) # Standard home advantage
            
            strength_diff = (home_strength - away_strength) / 100
            
            # Base probabilities adjusted by team strength difference
            home_goals = max(0, min(5, int(random.gauss(1.2 + strength_diff * 1.5, 0.9))))
            away_goals = max(0, min(4, int(random.gauss(1.0 - strength_diff * 1.5, 0.9))))
            
            # Determine winner, simulate penalties if draw
            if home_goals == away_goals:
                # Simple penalty simulation: higher strength wins
                winner = home if home_strength > away_strength else away
                if home_strength == away_strength: # Truly random if strengths are equal
                    winner = random.choice([home, away])
                print(f"{Colors.WHITE}{home} vs {away}: {home_goals}-{away_goals} (Penalties: {winner} wins){Colors.RESET}")
            else:
                winner = home if home_goals > away_goals else away
                print(f"{Colors.WHITE}{home} vs {away}: {home_goals}-{away_goals} ({winner} wins){Colors.RESET}")
            
            winners.append(winner)
        
        current_cup_teams = winners
        num_teams_in_round = len(current_cup_teams)
        
    cup_winner = current_cup_teams[0]
    print(f"\n{Colors.BOLD}{Colors.BRIGHT_GREEN}🏆 {cup_winner} lifts the Domestic Cup!{Colors.RESET}")
    return cup_winner

def get_sorted_teams_from_table(table):
    # Returns a list of team names sorted by final position (best first)
    return [team for team, stats in sorted(
        table.items(),
        key=lambda x: (-x[1]["pts"], -(x[1]["GF"] - x[1]["GA"]), -x[1]["GF"])
    )]

def handle_promotion_relegation(league_pairs, season_tables):
    # league_pairs: list of (upper_league, lower_league)
    # season_tables: dict {league_name: table_dict}
    for upper_league, lower_league in league_pairs:
        if upper_league not in season_tables or lower_league not in season_tables:
            continue
        upper_sorted = get_sorted_teams_from_table(season_tables[upper_league])
        lower_sorted = get_sorted_teams_from_table(season_tables[lower_league])
        relegated = upper_sorted[-3:]
        promoted = lower_sorted[:3]
        # Move teams
        for team in relegated:
            real_squads[lower_league][team] = real_squads[upper_league].pop(team)
        for team in promoted:
            real_squads[upper_league][team] = real_squads[lower_league].pop(team)
        print(f"{Colors.CYAN}Promoted to {upper_league}: {', '.join(promoted)}{Colors.RESET}")
        print(f"{Colors.YELLOW}Relegated to {lower_league}: {', '.join(relegated)}{Colors.RESET}")

# Example league pairs for England, Spain, Germany, Italy, France
LEAGUE_PAIRS = [
    ("Premier League", "EFL Championship"),
    ("LALIGA EA SPORTS", "LaLiga Hypermotion"),
    ("Bundesliga", "2. Bundesliga"),
    ("Serie A", "Serie B"),
    ("Ligue 1", "Ligue 2")
]

# At the end of a season, after all tables are finalized, call:
# handle_promotion_relegation(LEAGUE_PAIRS, season_tables)
# where season_tables = {league_name: table_dict, ...} for all leagues played this season.

def save_game_menu(save_data, auto_save=False, confirm_overwrite=True, user_note=None):
    print(f"\n{Colors.BOLD}{Colors.CYAN}Save Game Options:{Colors.RESET}")
    print(f"{Colors.WHITE}1. Create New Save\n2. Overwrite Existing Save\n3. Cancel{Colors.RESET}")
    while True:
        option = input(f"\nSelect save option (1-3): ").strip()
        if option == '1':
            # Ask for custom save name
            custom_name = input(f"Enter a name for your save (leave blank for default): ").strip()
            # Ask for optional note
            note = input(f"Enter a note/description for this save (optional): ").strip()
            success, err = save_game(save_data, save_name=custom_name if custom_name else None, auto_save=auto_save, confirm_overwrite=confirm_overwrite, user_note=note if note else user_note)
            if success:
                break
            else:
                print(f"{Colors.RED}❌ Error saving game: {err}{Colors.RESET}")
                break
        elif option == '2':
            # Overwrite: list saves and let user pick
            save_dir = get_default_save_dir()
            save_files = [f for f in os.listdir(save_dir) if f.endswith('.json')]
            if not save_files:
                print(f"{Colors.YELLOW}No existing saves to overwrite!{Colors.RESET}")
                continue
            print(f"\n{Colors.BOLD}Available saves to overwrite:{Colors.RESET}")
            for i, fname in enumerate(save_files, 1):
                print(f"{i}. {fname}")
            idx = input(f"Select save to overwrite (1-{len(save_files)}): ").strip()
            try:
                idx = int(idx) - 1
                if 0 <= idx < len(save_files):
                    note = input(f"Enter a note/description for this save (optional): ").strip()
                    success, err = save_game(save_data, save_name=save_files[idx], auto_save=auto_save, confirm_overwrite=True, user_note=note if note else user_note)
                    if success:
                        break
                    else:
                        print(f"{Colors.RED}❌ Error saving game: {err}{Colors.RESET}")
                        break
                else:
                    print(f"{Colors.RED}Invalid selection!{Colors.RESET}")
            except ValueError:
                print(f"{Colors.RED}Please enter a valid number!{Colors.RESET}")
        elif option == '3':
            print(f"{Colors.YELLOW}Save cancelled.{Colors.RESET}")
            break
        else:
            print(f"{Colors.RED}Invalid option!{Colors.RESET}")





if __name__ == "__main__":
    main() 
    

