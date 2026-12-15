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


import math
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

def get_or_create_stadium(team: str) -> Dict[str, object]:
    """Return the persisted stadium entry for *team*, creating one if absent."""
    if team not in stadiums:
        stadiums[team] = get_default_stadium(team)
    return stadiums[team]


def _clamp_level(value) -> int:
    try:
        return max(0, min(5, int(value)))
    except (TypeError, ValueError):
        return 1


def render_stadium(stadium: Dict[str, object]) -> str:
    """Render the stadium as a level-aware side-elevation ASCII picture.

    Every upgradeable feature visibly changes its part of the drawing:
    roof coverage (roof), floodlight pylons/rays (lighting), big-screen
    size (screens), crowd density (capacity level), lit VIP windows
    (vip_boxes), speaker notes (sound_system) and pitch stripes/lines
    (pitch_quality). Stand shape changes the stand profile. Returns
    ANSI-coloured text (the TUI strips ANSI for display; the console
    gets the colours).
    """
    width = 78
    shape = str(stadium.get("stand_shape", "Bowl"))
    template = str(stadium.get("template", "Medium"))
    level = _clamp_level(stadium.get("level", 1)) or 1
    roof_lvl = _clamp_level(stadium.get("roof", 1))
    lighting_lvl = _clamp_level(stadium.get("lighting", 1))
    screens_lvl = _clamp_level(stadium.get("screens", 1))
    vip_lvl = _clamp_level(stadium.get("vip_boxes", 1))
    sound_lvl = _clamp_level(stadium.get("sound_system", 1))
    pitch_lvl = _clamp_level(stadium.get("pitch_quality", 1))
    if template == "Iconic":
        shape = "Bowl"
        roof_lvl = max(roof_lvl, 3)
        screens_lvl = max(screens_lvl, 3)

    stand_h = 7 if shape == "Flat" else 11 if shape == "Steep" else 9
    stand_top = 7
    pitch_top = stand_top + stand_h + 1
    total_rows = pitch_top + 5
    grid = [[" "] * width for _ in range(total_rows)]
    colors = [[""] * width for _ in range(total_rows)]

    def put(x, y, ch, color=""):
        if 0 <= x < width and 0 <= y < total_rows:
            grid[y][x] = ch
            colors[y][x] = color

    def put_text(x, y, text, color=""):
        for i, ch in enumerate(text):
            put(x + i, y, ch, color)

    def hline(x1, x2, y, ch, color=""):
        for x in range(min(x1, x2), max(x1, x2) + 1):
            put(x, y, ch, color)

    def inset_at(row_idx: int) -> int:
        frac = row_idx / max(1, stand_h - 1)
        if shape == "Rectangular":
            return 4
        if shape == "Steep":
            return 2 + round(9 * frac)
        if shape == "Flat":
            return 7 + round(2 * frac)
        if shape == "Diamond":
            return 10 - round(6 * math.sin(math.pi * frac))
        if shape == "Hexagon":
            return 9 if row_idx in (0, stand_h - 1) else 4
        if shape == "Single‑tier":
            return 5 + round(3 * frac)
        # Bowl / Double-tier / Iconic default: gentle bowl curve.
        return 3 + round(6 * (frac ** 1.5))

    def corners(row_idx: int):
        if shape == "Rectangular":
            return ("┌", "┐") if row_idx == 0 else ("└", "┘") if row_idx == stand_h - 1 else ("│", "│")
        if shape == "Hexagon":
            if row_idx == 0:
                return ("╱", "╲")
            if row_idx == stand_h - 1:
                return ("╲", "╱")
            return ("│", "│")
        if shape == "Diamond" and row_idx == stand_h // 2:
            return ("◆", "◆")
        if row_idx == 0:
            return ("╭", "╮")
        if row_idx == stand_h - 1:
            return ("╰", "╯")
        return ("│", "│")

    left_top = inset_at(0)
    right_top = width - 1 - inset_at(0)

    # Roof arc (rows 1-2): coverage grows with roof level.
    if roof_lvl >= 1:
        roof_y = 2
        if roof_lvl >= 3:
            put(left_top - 1, roof_y, "╭", Colors.WHITE)
            put(right_top + 1, roof_y, "╮", Colors.WHITE)
            hline(left_top, right_top, roof_y, "─", Colors.WHITE)
            if roof_lvl >= 4:
                hline(left_top + 2, right_top - 2, roof_y + 1, "─", Colors.WHITE)
        elif roof_lvl == 2:
            hline(left_top - 1, left_top + 14, roof_y, "─", Colors.WHITE)
            hline(right_top - 14, right_top + 1, roof_y, "─", Colors.WHITE)
            put(left_top - 1, roof_y, "╭", Colors.WHITE)
            put(right_top + 1, roof_y, "╮", Colors.WHITE)
        else:  # level 1: small corner caps only
            hline(left_top - 1, left_top + 6, roof_y, "─", Colors.WHITE)
            hline(right_top - 6, right_top + 1, roof_y, "─", Colors.WHITE)

    # Floodlight pylons at both top corners; brighter/taller with level.
    lamp_chars = {0: "·", 1: "✦", 2: "✳", 3: "✺", 4: "✺", 5: "✺"}
    for side_x, inward in ((1, 1), (width - 2, -1)):
        top_y = max(1, 4 - lighting_lvl) if lighting_lvl >= 3 else 4
        put(side_x, top_y, lamp_chars[lighting_lvl], Colors.BRIGHT_YELLOW if lighting_lvl else "")
        for y in range(top_y + 1, stand_top + 2):
            put(side_x, y, "│", Colors.CYAN)
        if lighting_lvl >= 3:
            for step in range(1, 4):
                put(side_x + inward * step, stand_top - 1 + step, "·", Colors.BRIGHT_YELLOW)
                if lighting_lvl >= 5:
                    put(side_x + inward * (step + 2), stand_top - 1 + step, "·", Colors.BRIGHT_YELLOW)

    # Big screen centred above the stands, sized by screens level.
    screen_w = {0: 0, 1: 16, 2: 22, 3: 28, 4: 34, 5: 40}[screens_lvl]
    if screen_w:
        sx = (width - screen_w) // 2
        sy = 3
        put(sx, sy, "╔", Colors.BLUE)
        put(sx + screen_w - 1, sy, "╗", Colors.BLUE)
        hline(sx + 1, sx + screen_w - 2, sy, "═", Colors.BLUE)
        for yy in (sy + 1, sy + 2):
            put(sx, yy, "║", Colors.BLUE)
            put(sx + screen_w - 1, yy, "║", Colors.BLUE)
        put(sx, sy + 3, "╚", Colors.BLUE)
        put(sx + screen_w - 1, sy + 3, "╝", Colors.BLUE)
        hline(sx + 1, sx + screen_w - 2, sy + 3, "═", Colors.BLUE)
        label = "⚽ LIVE"
        put_text(sx + max(1, (screen_w - len(label)) // 2), sy + 1, label, Colors.YELLOW)
        put_text(sx + max(1, (screen_w - 9) // 2), sy + 2, "★ ★ ★ ★ ★", Colors.YELLOW)

    # Stands: tiers of crowd separated by the VIP band.
    vip_row = 0 if shape == "Single‑tier" else 3
    fill_fraction = [0.25, 0.45, 0.65, 0.85, 1.0][level - 1]
    window_positions = list(range(14, width - 10, 6))
    lit_windows = int(round(vip_lvl / 5 * len(window_positions))) if window_positions else 0
    lit_set = set(window_positions[:: max(1, len(window_positions) // max(1, lit_windows))][:lit_windows]) \
        if lit_windows and window_positions else set()
    for r in range(stand_h):
        inset = inset_at(r)
        lx, rx = inset, width - 1 - inset
        y = stand_top + r
        lc, rc = corners(r)
        put(lx, y, lc, Colors.CYAN)
        put(rx, y, rc, Colors.CYAN)
        if r == vip_row:
            put_text(lx + 2, y, "VIP", Colors.YELLOW)
            for x in range(lx + 6, rx):
                if x in lit_set:
                    put(x, y, "▦", Colors.YELLOW)
                elif (x - lx) % 6 == 0:
                    put(x, y, "▢", Colors.CYAN)
                else:
                    put(x, y, "─", Colors.CYAN)
            continue
        is_upper = r < vip_row
        for x in range(lx + 1, rx):
            if ((x * 7 + r * 13) % 20) < fill_fraction * 20:
                ch = "▓" if is_upper else "█"
                color = Colors.MAGENTA if ((x // 3) + r) % 2 == 0 else Colors.CYAN
                if not is_upper and ((x // 4) + r) % 2 == 0:
                    color = Colors.BLUE
                put(x, y, ch, color)
            else:
                put(x, y, "·", Colors.BLUE)
        # Speakers: ♪ at the walls on some rows, more with sound level.
        if sound_lvl >= 1 and r in (2, 5, 8) and r < stand_h:
            rows_needed = {1: {5}, 2: {5, 6}, 3: {4, 5, 6}, 4: {3, 4, 5, 6}, 5: {2, 3, 4, 5, 6}}[sound_lvl]
            if r in rows_needed:
                put(lx + 1, y, "♪", Colors.YELLOW)
                put(rx - 1, y, "♪", Colors.YELLOW)

    # Pitch with quality stripes and white markings.
    px1, px2 = 8, width - 9
    py = pitch_top
    put(px1, py, "┌", Colors.WHITE)
    put(px2, py, "┐", Colors.WHITE)
    hline(px1 + 1, px2 - 1, py, "─", Colors.WHITE)
    put(px1, py + 3, "└", Colors.WHITE)
    put(px2, py + 3, "┘", Colors.WHITE)
    hline(px1 + 1, px2 - 1, py + 3, "─", Colors.WHITE)
    put_text((px1 + px2) // 2 - 2, py, "PITCH", Colors.GREEN)
    stripe_chars = {0: (" ", "·"), 1: ("·", " "), 2: ("░", " "), 3: ("▒", "░"),
                    4: ("▓", "▒"), 5: ("█", "▓")}
    stripe_a, stripe_b = stripe_chars[pitch_lvl]
    for yy in range(py + 1, py + 3):
        for x in range(px1 + 1, px2):
            band = (x - px1) // 5
            if pitch_lvl <= 1 and ((x * 3 + yy * 7) % 9) != 0:
                put(x, yy, " ")
            else:
                put(x, yy, stripe_a if band % 2 == 0 else stripe_b,
                    Colors.BRIGHT_GREEN if band % 2 == 0 else Colors.GREEN)
    mid_x = (px1 + px2) // 2
    for yy in range(py + 1, py + 3):
        put(mid_x, yy, "│", Colors.WHITE)
    put(mid_x, py + 1, "○", Colors.WHITE)
    for box_x, direction in ((px1 + 1, 1), (px2 - 1, -1)):
        for yy in range(py + 1, py + 3):
            put(box_x + direction * 9, yy, "│", Colors.WHITE)
    put(px1 - 1, py + 1, "█", Colors.WHITE)
    put(px1 - 1, py + 2, "█", Colors.WHITE)
    put(px2 + 1, py + 1, "█", Colors.WHITE)
    put(px2 + 1, py + 2, "█", Colors.WHITE)
    hline(0, width - 1, total_rows - 1, "═", Colors.CYAN)

    def render_row(y: int) -> str:
        out = ""
        current = None
        for ch, color in zip(grid[y], colors[y]):
            if color != current:
                if current:
                    out += Colors.RESET
                if color:
                    out += color
                current = color
            out += ch
        if current:
            out += Colors.RESET
        return out

    lines = []
    name = str(stadium.get("name", "Stadium"))
    lines.append(f"{Colors.BOLD}{Colors.GREEN}{name.center(width)}{Colors.RESET}")
    meta = (f"Template: {template} | Shape: {shape} | "
            f"Capacity: {int(stadium.get('capacity', 0) or 0):,} | Level: {'★' * level}{'☆' * (5 - level)}")
    lines.append(f"{Colors.YELLOW}{meta.center(width)}{Colors.RESET}")
    lines.append(f"{Colors.CYAN}{'═' * width}{Colors.RESET}")
    lines.extend(render_row(y) for y in range(total_rows))
    lines.append(f"{Colors.CYAN}{'═' * width}{Colors.RESET}")

    def stars(value: int) -> str:
        return "★" * value + "☆" * (5 - value)

    lines.append(
        f"{Colors.WHITE}Roof:{Colors.MAGENTA} {stars(roof_lvl)}{Colors.RESET}  "
        f"{Colors.WHITE}Lighting:{Colors.CYAN} {stars(lighting_lvl)}{Colors.RESET}  "
        f"{Colors.WHITE}Screens:{Colors.BLUE} {stars(screens_lvl)}{Colors.RESET}")
    lines.append(
        f"{Colors.WHITE}Sound:{Colors.YELLOW} {stars(sound_lvl)}{Colors.RESET}  "
        f"{Colors.WHITE}VIP Boxes:{Colors.MAGENTA} {stars(vip_lvl)}{Colors.RESET}  "
        f"{Colors.WHITE}Pitch:{Colors.GREEN} {stars(pitch_lvl)}{Colors.RESET}  "
        f"{Colors.WHITE}Capacity:{Colors.YELLOW} {stars(level)}{Colors.RESET}")
    return "\n".join(lines)


def display_stadium_visual(team: str) -> None:
    """Print a level-aware ASCII elevation of *team*'s stadium."""
    print(render_stadium(get_or_create_stadium(team)))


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