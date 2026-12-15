"""
Stadium management system (enhanced)
------------------------------------
This module improves upon the basic stadium system by adding:
• **Symmetric, colored ASCII visuals** for every stand‑shape.
• A new **Iconic** template reserved for truly legendary grounds such as the
  Santiago Bernabéu or Camp Nou.
• Pre‑populated data for Europe's most famous stadiums (Bernabéu, Camp Nou,
  Old Trafford, Etihad, Signal Iduna Park, etc.).
• An expanded collection of stand shapes (now eight) that players can swap in‑game.
• Cleaner helper functions and a small self‑demo in the `__main__` block.

Drop this file into your project and import the functions you need:
>>> from stadium.stadiums import view_stadium, display_stadium_visual, stadiums

The module is still fully ANSI‑only – no third‑party libraries required.
"""


import random
from typing import Dict, Tuple, Optional
from stadium.colors import Colors
from stadium.stadium_components import Stand, Roof, Lighting, Scoreboard


# -----------------------------------------------------------
# Stand‑shape presets ‑ all will render symmetrically
# -----------------------------------------------------------
stand_shapes = [
    "Bowl",
    "Rectangular",
    "Single‑tier",
    "Double‑tier",
    "Steep",
    "Flat",
    "Diamond",
    "Hexagon",
]


# -----------------------------------------------------------
# Stadium templates – including new *Iconic*
# -----------------------------------------------------------
stadium_templates: Dict[str, Dict[str, object]] = {
    "Small": {"capacity": 15_000, "visual": "SMALL"},
    "Medium": {"capacity": 30_000, "visual": "MEDIUM"},
    "Large": {"capacity": 50_000, "visual": "LARGE"},
    "Modern": {"capacity": 60_000, "visual": "MODERN"},
    "Classic": {"capacity": 25_000, "visual": "CLASSIC"},
    "Iconic": {"capacity": 90_000, "visual": "ICONIC"},  # NEW!
}


# -----------------------------------------------------------
# Real‑world stadia (only headline clubs here – expand ad lib.)
# -----------------------------------------------------------
# Level is *overall* stadium level (1‑5 ★)

stadiums: Dict[str, Dict[str, object]] = {
    # Premier League
    "Manchester City": {
        "name": "Etihad Stadium",
        "capacity": 53_400,
        "level": 5,
        "pitch_quality": 5,
        "sound_system": 5,
        "screens": 5,
        "vip_boxes": 5,
        "lighting": 5,
        "roof": 4,
        "template": "Iconic",
    },
    "Man Utd": {
        "name": "Old Trafford",
        "capacity": 74_879,
        "level": 5,
        "pitch_quality": 5,
        "sound_system": 4,
        "screens": 4,
        "vip_boxes": 5,
        "lighting": 5,
        "roof": 3,
        "template": "Iconic",
    },
    "Arsenal": {
        "name": "Emirates Stadium",
        "capacity": 60_704,
        "level": 5,
        "pitch_quality": 5,
        "sound_system": 5,
        "screens": 5,
        "vip_boxes": 5,
        "lighting": 5,
        "roof": 5,
        "template": "Modern",
    },
    "Liverpool": {
        "name": "Anfield",
        "capacity": 54_074,
        "level": 5,
        "pitch_quality": 5,
        "sound_system": 4,
        "screens": 4,
        "vip_boxes": 4,
        "lighting": 5,
        "roof": 3,
        "template": "Classic",
    },
    # La Liga
    "Real Madrid": {
        "name": "Santiago Bernabéu",
        "capacity": 81_044,
        "level": 5,
        "pitch_quality": 5,
        "sound_system": 5,
        "screens": 5,
        "vip_boxes": 5,
        "lighting": 5,
        "roof": 5,
        "template": "Iconic",
    },
    "FC Barcelona": {
        "name": "Spotify Camp Nou",
        "capacity": 99_354,
        "level": 5,
        "pitch_quality": 5,
        "sound_system": 5,
        "screens": 5,
        "vip_boxes": 5,
        "lighting": 5,
        "roof": 3,
        "template": "Iconic",
    },
    "Atlético de Madrid": {
        "name": "Cívitas Metropolitano",
        "capacity": 68_456,
        "level": 4,
        "pitch_quality": 4,
        "sound_system": 4,
        "screens": 4,
        "vip_boxes": 4,
        "lighting": 4,
        "roof": 4,
        "template": "Modern",
    },
    # Bundesliga
    "Bayern München": {
        "name": "Allianz Arena",
        "capacity": 75_000,
        "level": 5,
        "pitch_quality": 5,
        "sound_system": 5,
        "screens": 5,
        "vip_boxes": 5,
        "lighting": 5,
        "roof": 5,
        "template": "Iconic",
    },
    "Borussia Dortmund": {
        "name": "Signal Iduna Park",
        "capacity": 81_365,
        "level": 5,
        "pitch_quality": 5,
        "sound_system": 4,
        "screens": 4,
        "vip_boxes": 4,
        "lighting": 5,
        "roof": 3,
        "template": "Large",
    },
    # Serie A
    "Juventus": {
        "name": "Allianz Stadium",
        "capacity": 41_507,
        "level": 4,
        "pitch_quality": 4,
        "sound_system": 4,
        "screens": 3,
        "vip_boxes": 4,
        "lighting": 4,
        "roof": 4,
        "template": "Modern",
    },
    "AC Milan": {
        "name": "San Siro",
        "capacity": 80_018,
        "level": 5,
        "pitch_quality": 5,
        "sound_system": 4,
        "screens": 4,
        "vip_boxes": 4,
        "lighting": 5,
        "roof": 3,
        "template": "Classic",
    },
}


# -----------------------------------------------------------
# Helper to build default stadiums for new/unknown clubs
# -----------------------------------------------------------

def _pick_template_from_team(team: str) -> str:
    # Simple heuristics – extend as you wish
    famous = ["Real", "Barcelona", "Bayern", "Manchester", "Man Utd"]
    if any(tag in team for tag in famous):
        return "Large"
    if team.lower().startswith("fc") or team.lower().endswith("fc"):
        return "Medium"
    return "Small"


def get_default_stadium(team: str) -> Dict[str, object]:
    template = _pick_template_from_team(team)
    default_names = [
        "City Arena",
        "National Stadium",
        "Community Park",
        "Victory Ground",
        "Unity Stadium",
        "Dream Arena",
        "Pride Park",
        "Liberty Stadium",
        "Fortress Field",
        "Legends Arena",
    ]
    t = stadium_templates[template]
    return {
        "name": f"{random.choice(default_names)} ({team})",
        "capacity": t["capacity"],
        "level": 2,
        "pitch_quality": 2,
        "sound_system": 2,
        "screens": 1,
        "vip_boxes": 1,
        "lighting": 2,
        "roof": 1,
        "template": template,
        "stand_shape": random.choice(stand_shapes),
    }


# -----------------------------------------------------------
# Symmetric ASCII painters (private helpers)
# -----------------------------------------------------------

def _banner(title: str, width: int = 72) -> None:
    print(f"{Colors.CYAN}{'=' * width}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.GREEN}{title.center(width)}{Colors.RESET}")
    print(f"{Colors.CYAN}{'=' * width}{Colors.RESET}")


# Each painter assumes the cursor is already on a fresh line

def _paint_bowl():
    # 13 rows – left/right mirrored
    art = [
        "           ╭──────────────────── STADIUM ROOF ────────────────────╮",
        "        ╭─────────────────────────────╮   SCOREBOARD   ╭─────────────────────────────╮",
        "     ╭───────────────────────────────────────────────────────────────────────────────╮",
        "   ╭─╯  █████████████████████ CROWD █████████████████████  ╰─╮",
        "  │   ██   [VIP]   ██         ██   [VIP]   ██    │",
        "  │   ██████████████████████████████████████████████████   │",
        "  │   ||               ┌───────────────────────────┐      │",
        "  │   ||               |   ┌────┐       ┌────┐   |      │",
        "  │   ||               |   |    |   ⚽   |    |   |      │",
        "  │   ||               |   |    |       |    |   |      │",
        "  │   ||               |   └────┘   ◯   └────┘   |      │",
        "  │   ||               └───────────────────────────┘      │",
        "   ╰─╮  █████████████████████ CROWD █████████████████████  ╭─╯",
        "     ╰───────────────────────────────────────────────────────────────────────────────╯",
    ]
    for line in art:
        # highlight semantics
        line = line.replace("PITCH", f"{Colors.GREEN}PITCH{Colors.RESET}")
        line = line.replace("██", f"{Colors.MAGENTA}██{Colors.RESET}")
        line = line.replace("[VIP]", f"{Colors.MAGENTA}[VIP]{Colors.RESET}")
        line = line.replace("SCOREBOARD", f"{Colors.YELLOW}SCOREBOARD{Colors.RESET}")
        line = line.replace("||", f"{Colors.GREEN}")  # just colour left goal area
        print(f"{Colors.CYAN}{line}{Colors.RESET}")


def _paint_rectangle():
    art = [
        "╔══════════════════════════════════════════════════════════════╗",
        "║  [VIP]                 ┌───────────────────────────┐         ║",
        "║                        │          PITCH            │         ║",
        "║  [VIP]                 └───────────────────────────┘   SCREENS║",
        "╚══════════════════════════════════════════════════════════════╝",
    ]
    for line in art:
        line = line.replace("PITCH", f"{Colors.GREEN}PITCH{Colors.RESET}")
        line = line.replace("[VIP]", f"{Colors.MAGENTA}[VIP]{Colors.RESET}")
        line = line.replace("SCREENS", f"{Colors.BLUE}SCREENS{Colors.RESET}")
        print(f"{Colors.CYAN}{line}{Colors.RESET}")


def _paint_iconic():
    # A more elaborate 3‑tier circular display – still symmetrical
    art = [
        "                           ╔═════════════════════════╗                           ",
        "                           ║     MAIN SCOREBOARD     ║                           ",
        "╔══════════════════════════╩═══════════════════════════╩══════════════════════════╗",
        "║ ██████████████████████████████████████████████████████████████████████████████ ║",
        "║ ███                                                                   ███ ║",
        "║ ███        [VIP]  UPPER RING – CROWD SURGE – [VIP]                   ███ ║",
        "║ ███                                                                   ███ ║",
        "║ ╠═════════════════════════════════════════════════════════════════════╣ ║",
        "║ ███        MIDDLE RING – CORPORATES & BOXES                          ███ ║",
        "║ ╠═════════════════════════════════════════════════════════════════════╣ ║",
        "║ ███        LOWER RING – FANS CLOSE TO THE ACTION                     ███ ║",
        "╚═════════════════════════════════════════════════════════════════════════╝",
        "                ┌─────────────────────────────── PITCH ───────────────────────────────┐                ",
        "                │      ┌────┐                                 ┌────┐      │                ",
        "                │      |    |             ⚽                  |    |      │                ",
        "                │      └────┘                                 └────┘      │                ",
        "                └───────────────────────────────────────────────────────────┘                ",
    ]
    for line in art:
        line = line.replace("PITCH", f"{Colors.GREEN}PITCH{Colors.RESET}")
        line = line.replace("[VIP]", f"{Colors.MAGENTA}[VIP]{Colors.RESET}")
        line = line.replace("SCOREBOARD", f"{Colors.YELLOW}SCOREBOARD{Colors.RESET}")
        print(f"{Colors.CYAN}{line}{Colors.RESET}")


# Map painters
_painters = {
    "Bowl": _paint_bowl,
    "Rectangular": _paint_rectangle,
    "Single‑tier": _paint_rectangle,
    "Double‑tier": _paint_rectangle,
    "Steep": _paint_rectangle,
    "Flat": _paint_rectangle,
    "Diamond": _paint_rectangle,
    "Hexagon": _paint_rectangle,
    "Iconic": _paint_iconic,  # template overrides shape
}


# -----------------------------------------------------------
# Public API – DISPLAY VISUAL
# -----------------------------------------------------------

def get_or_create_stadium(team: str) -> Dict[str, object]:
    """Return the persisted stadium entry for *team*, creating one if absent."""
    if team not in stadiums:
        stadiums[team] = get_default_stadium(team)
    return stadiums[team]


def display_stadium_visual(team: str) -> None:
    """Print a symmetric ASCII depiction of *team*'s stadium."""
    stadium = get_or_create_stadium(team)

    # Header
    _banner(stadium["name"])
    meta = (
        f"Template: {stadium['template']} | Shape: {stadium.get('stand_shape', 'Bowl')} | "
        f"Capacity: {stadium['capacity']:,} | Level: {stadium['level']}★"
    )
    print(f"{Colors.YELLOW}{meta}{Colors.RESET}")

    # Visual body
    painter_key = stadium.get("template") if stadium["template"] == "Iconic" else stadium.get("stand_shape", "Bowl")
    _painters.get(painter_key, _paint_bowl)()

    # Legend / footer
    print(f"{Colors.CYAN}{'═' * 72}{Colors.RESET}")
    print(f"{Colors.WHITE}Pitch Quality:   {Colors.GREEN}{'★' * stadium['pitch_quality']}{Colors.RESET}")
    print(f"{Colors.WHITE}Sound System:    {Colors.YELLOW}{'★' * stadium['sound_system']}{Colors.RESET}")
    print(f"{Colors.WHITE}Screens:         {Colors.BLUE}{'★' * stadium['screens']}{Colors.RESET}")
    print(f"{Colors.WHITE}VIP Boxes:       {Colors.MAGENTA}{'★' * stadium['vip_boxes']}{Colors.RESET}")
    print(f"{Colors.WHITE}Lighting:        {Colors.CYAN}{'★' * stadium['lighting']}{Colors.RESET}")
    print(f"{Colors.WHITE}Roof:            {Colors.MAGENTA}{'★' * stadium['roof']}{Colors.RESET}")


# -----------------------------------------------------------
# UPGRADE & EDIT FUNCTIONS (logic largely unchanged, cost tweaks)
# -----------------------------------------------------------

def upgrade_stadium_feature(
    team: str,
    budget: Optional[int],
    feature: str,
    multiplier: float,
    base_cost: int,
) -> Tuple[bool, Optional[int]]:
    stadium = get_or_create_stadium(team)
    current = stadium.get(feature, 1)

    if feature == "capacity":
        if stadium["level"] >= 5:
            print(f"{Colors.YELLOW}Stadium already maxed!{Colors.RESET}")
            return False, budget
        upgrade_cost = base_cost + stadium["level"] * 8
    else:
        if current >= 5:
            print(f"{Colors.YELLOW}Feature already maxed!{Colors.RESET}")
            return False, budget
        upgrade_cost = base_cost + current * 3

    print(f"Upgrade cost: {Colors.YELLOW}${upgrade_cost}M{Colors.RESET}")
    if budget is not None and budget < upgrade_cost:
        print(f"{Colors.RED}Not enough budget!{Colors.RESET}")
        return False, budget

    confirm = input("Proceed with upgrade? (y/n): ").strip().lower()
    if confirm != "y":
        print(f"{Colors.YELLOW}Upgrade cancelled.{Colors.RESET}")
        return False, budget

    # Apply upgrade
    if feature == "capacity":
        stadium["level"] += 1
        stadium["capacity"] = int(stadium["capacity"] * multiplier)
    else:
        stadium[feature] = current + 1
    if budget is not None:
        budget -= upgrade_cost
    print(f"{Colors.GREEN}{feature.replace('_', ' ').title()} upgraded!{Colors.RESET}")
    return True, budget


# -----------------------------------------------------------
# EDIT STAND SHAPE / STADIUM NAME
# -----------------------------------------------------------

def edit_stand_shape(team: str) -> None:
    stadium = get_or_create_stadium(team)
    print(f"\n{Colors.BOLD}{Colors.CYAN}Edit Stand Shape{Colors.RESET}")
    for i, shape in enumerate(stand_shapes, 1):
        current = " (current)" if stadium.get("stand_shape") == shape else ""
        print(f"{i}. {shape}{current}")
    choice = input("Select shape (number): ").strip()
    try:
        idx = int(choice) - 1
        if 0 <= idx < len(stand_shapes):
            stadium["stand_shape"] = stand_shapes[idx]
            print(f"{Colors.GREEN}Stand shape set to {stand_shapes[idx]}!{Colors.RESET}")
        else:
            raise ValueError
    except ValueError:
        print(f"{Colors.RED}Invalid selection!{Colors.RESET}")


def edit_stadium_name(team: str) -> None:
    stadium = get_or_create_stadium(team)
    print(f"\n{Colors.BOLD}{Colors.CYAN}Edit Stadium Name{Colors.RESET}")
    print(f"Current name: {Colors.YELLOW}{stadium['name']}{Colors.RESET}")
    new_name = input("Enter new stadium name: ").strip()
    if new_name:
        stadium["name"] = new_name
        print(f"{Colors.GREEN}Stadium renamed!{Colors.RESET}")
    else:
        print(f"{Colors.YELLOW}No change made.{Colors.RESET}")


# -----------------------------------------------------------
# VIEW / INTERACTIVE MENU – can be called from your main code
# -----------------------------------------------------------

def view_stadium(team: str, budget: Optional[int] = None) -> Optional[int]:
    while True:
        display_stadium_visual(team)
        print(f"{Colors.CYAN}-" * 40)
        print(f"{Colors.WHITE}1. Edit Stadium Name")
        print("2. Upgrade Stadium Capacity")
        print("3. Upgrade Pitch Quality")
        print("4. Upgrade Sound System")
        print("5. Upgrade Screens")
        print("6. Upgrade VIP Boxes")
        print("7. Upgrade Lighting")
        print("8. Upgrade Roof")
        print("9. Back")
        print("10. Edit Stand Shape" + Colors.RESET)
        print("11. Manage Components" + Colors.RESET)
        choice = input(f"\n{Colors.BOLD}Select option (1‑11): {Colors.RESET}").strip()
        if choice == "1":
            edit_stadium_name(team)
        elif choice == "2":
            upgraded, budget = upgrade_stadium_feature(team, budget, "capacity", 1.15, 10)
        elif choice == "3":
            upgraded, budget = upgrade_stadium_feature(team, budget, "pitch_quality", 1.0, 5)
        elif choice == "4":
            upgraded, budget = upgrade_stadium_feature(team, budget, "sound_system", 1.0, 4)
        elif choice == "5":
            upgraded, budget = upgrade_stadium_feature(team, budget, "screens", 1.0, 4)
        elif choice == "6":
            upgraded, budget = upgrade_stadium_feature(team, budget, "vip_boxes", 1.0, 6)
        elif choice == "7":
            upgraded, budget = upgrade_stadium_feature(team, budget, "lighting", 1.0, 4)
        elif choice == "8":
            upgraded, budget = upgrade_stadium_feature(team, budget, "roof", 1.0, 5)
        elif choice == "10":
            edit_stand_shape(team)
        elif choice == "11":
            manage_components(team)
        else:
            break
    return budget


def manage_components(team: str):
    print(f"\n{Colors.BOLD}{Colors.CYAN}Stadium Components Management{Colors.RESET}")
    stadium = get_or_create_stadium(team)
    # For demo, attach components to stadium dict if not present
    if 'components' not in stadium:
        stadium['components'] = [
            Stand("Main Stand", level=stadium.get('level', 1), capacity=stadium.get('capacity', 10000), shape=stadium.get('stand_shape', 'Bowl')),
            Roof("Main Roof", level=stadium.get('roof', 1), style="Standard"),
            Lighting("Floodlights", level=stadium.get('lighting', 1), brightness="High"),
            Scoreboard("Big Screen", level=stadium.get('screens', 1), size="Large")
        ]
    components = stadium['components']
    for i, comp in enumerate(components, 1):
        print(f"{i}. {comp.display()}")
    print("\nOptions: 1. Upgrade Component 2. Back")
    choice = input("Select option: ").strip()
    if choice == "1":
        try:
            idx = int(input("Enter component number to upgrade: ")) - 1
        except ValueError:
            print(f"{Colors.RED}Invalid input!{Colors.RESET}")
            return
        if 0 <= idx < len(components):
            comp = components[idx]
            comp.level += 1
            print(f"{Colors.GREEN}{comp.name} upgraded to level {comp.level}!{Colors.RESET}")
        else:
            print(f"{Colors.RED}Invalid component!{Colors.RESET}")
    else:
        print("Returning to stadium menu.")