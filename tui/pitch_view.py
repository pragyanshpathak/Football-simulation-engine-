"""Shared ASCII football-pitch renderer for the TUI (extracted from
ManagerDashboardScreen._render_pitch_view, which had copied the CLI
manager_mode.display_formation drawing code).

``render_pitch_text`` is pure: it takes squad player dicts (with
``is_starting``, ``formation_position``, ``name``, ``rating`` -- the shape
used throughout the manager-career code) and returns the pitch as a
Rich-markup string, ready for a ``Static`` widget.
"""

from __future__ import annotations

WIDTH = 80
HEIGHT = 35

FORMATIONS = [
    "4-3-3",
    "4-3-3 Holding",
    "4-3-3 Attack",
    "4-3-3 False 9",
    "4-4-2",
    "4-2-3-1",
    "3-5-2",
    "3-4-3",
    "4-1-4-1",
    "5-3-2",
]

# Formation slots as (position code -> [(x, y), ...]).
POSITIONS = {
    "4-3-3": {
        "GK": [(WIDTH//2, HEIGHT-3)],
        "CB": [(WIDTH//2-10, HEIGHT-8), (WIDTH//2+10, HEIGHT-8)],
        "LB": [(8, HEIGHT-8)],
        "RB": [(WIDTH-9, HEIGHT-8)],
        "CM": [(WIDTH//2-10, HEIGHT-15), (WIDTH//2, HEIGHT-15), (WIDTH//2+10, HEIGHT-15)],
        "LW": [(12, HEIGHT-22)],
        "ST": [(WIDTH//2, HEIGHT-22)],
        "RW": [(WIDTH-13, HEIGHT-22)],
    },
    "4-3-3 Holding": {
        "GK": [(WIDTH//2, HEIGHT-3)],
        "CB": [(WIDTH//2-10, HEIGHT-8), (WIDTH//2+10, HEIGHT-8)],
        "LB": [(8, HEIGHT-8)],
        "RB": [(WIDTH-9, HEIGHT-8)],
        "CDM": [(WIDTH//2, HEIGHT-13)],
        "CM": [(WIDTH//2-12, HEIGHT-18), (WIDTH//2+12, HEIGHT-18)],
        "LW": [(12, HEIGHT-22)],
        "ST": [(WIDTH//2, HEIGHT-22)],
        "RW": [(WIDTH-13, HEIGHT-22)],
    },
    "4-3-3 Attack": {
        "GK": [(WIDTH//2, HEIGHT-3)],
        "CB": [(WIDTH//2-10, HEIGHT-8), (WIDTH//2+10, HEIGHT-8)],
        "LB": [(8, HEIGHT-8)],
        "RB": [(WIDTH-9, HEIGHT-8)],
        "CM": [(WIDTH//2-10, HEIGHT-15), (WIDTH//2+10, HEIGHT-15)],
        "CAM": [(WIDTH//2, HEIGHT-18)],
        "LW": [(12, HEIGHT-22)],
        "ST": [(WIDTH//2, HEIGHT-22)],
        "RW": [(WIDTH-13, HEIGHT-22)],
    },
    "4-3-3 False 9": {
        "GK": [(WIDTH//2, HEIGHT-3)],
        "CB": [(WIDTH//2-10, HEIGHT-8), (WIDTH//2+10, HEIGHT-8)],
        "LB": [(8, HEIGHT-8)],
        "RB": [(WIDTH-9, HEIGHT-8)],
        "CM": [(WIDTH//2-10, HEIGHT-15), (WIDTH//2+10, HEIGHT-15)],
        "CAM": [(WIDTH//2, HEIGHT-18)],
        "LW": [(12, HEIGHT-22)],
        "CF": [(WIDTH//2, HEIGHT-20)],
        "RW": [(WIDTH-13, HEIGHT-22)],
    },
    "4-4-2": {
        "GK": [(WIDTH//2, HEIGHT-3)],
        "CB": [(WIDTH//2-10, HEIGHT-8), (WIDTH//2+10, HEIGHT-8)],
        "LB": [(8, HEIGHT-8)],
        "RB": [(WIDTH-9, HEIGHT-8)],
        "LM": [(12, HEIGHT-15)],
        "CM": [(WIDTH//2-8, HEIGHT-15), (WIDTH//2+8, HEIGHT-15)],
        "RM": [(WIDTH-13, HEIGHT-15)],
        "ST": [(WIDTH//2-8, HEIGHT-22), (WIDTH//2+8, HEIGHT-22)],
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
        "ST": [(WIDTH//2, HEIGHT-22)],
    },
    "3-5-2": {
        "GK": [(WIDTH//2, HEIGHT-3)],
        "CB": [(WIDTH//2-12, HEIGHT-8), (WIDTH//2, HEIGHT-8), (WIDTH//2+12, HEIGHT-8)],
        "LM": [(8, HEIGHT-15)],
        "CM": [(WIDTH//2-10, HEIGHT-15), (WIDTH//2, HEIGHT-15), (WIDTH//2+10, HEIGHT-15)],
        "RM": [(WIDTH-9, HEIGHT-15)],
        "ST": [(WIDTH//2-8, HEIGHT-22), (WIDTH//2+8, HEIGHT-22)],
    },
    "3-4-3": {
        "GK": [(WIDTH//2, HEIGHT-3)],
        "CB": [(WIDTH//2-12, HEIGHT-8), (WIDTH//2, HEIGHT-8), (WIDTH//2+12, HEIGHT-8)],
        "LM": [(8, HEIGHT-15)],
        "CM": [(WIDTH//2-7, HEIGHT-14), (WIDTH//2+7, HEIGHT-14)],
        "RM": [(WIDTH-9, HEIGHT-15)],
        "LW": [(12, HEIGHT-21)],
        "ST": [(WIDTH//2, HEIGHT-22)],
        "RW": [(WIDTH-13, HEIGHT-21)],
    },
    "4-1-4-1": {
        "GK": [(WIDTH//2, HEIGHT-3)],
        "CB": [(WIDTH//2-10, HEIGHT-8), (WIDTH//2+10, HEIGHT-8)],
        "LB": [(8, HEIGHT-8)],
        "RB": [(WIDTH-9, HEIGHT-8)],
        "CDM": [(WIDTH//2, HEIGHT-13)],
        "LM": [(12, HEIGHT-18)],
        "CM": [(WIDTH//2-9, HEIGHT-16), (WIDTH//2+9, HEIGHT-16)],
        "RM": [(WIDTH-13, HEIGHT-18)],
        "ST": [(WIDTH//2, HEIGHT-22)],
    },
    "5-3-2": {
        "GK": [(WIDTH//2, HEIGHT-3)],
        "CB": [(WIDTH//2-13, HEIGHT-8), (WIDTH//2, HEIGHT-7), (WIDTH//2+13, HEIGHT-8)],
        "LB": [(6, HEIGHT-12)],
        "RB": [(WIDTH-7, HEIGHT-12)],
        "CDM": [(WIDTH//2, HEIGHT-14)],
        "CM": [(WIDTH//2-11, HEIGHT-17), (WIDTH//2+11, HEIGHT-17)],
        "ST": [(WIDTH//2-8, HEIGHT-22), (WIDTH//2+8, HEIGHT-22)],
    },
}

def formation_slots(formation: str) -> list[str]:
    """Slot position codes for a formation, in pitch order (e.g. 4-3-3)."""
    slots: list[str] = []
    for pos, coords in POSITIONS.get(formation, {}).items():
        slots.extend([pos] * len(coords))
    return slots


def render_pitch_text(squad, formation: str = "4-3-3") -> str:
    """Render the pitch for ``squad`` (player dicts) in ``formation``."""
    positions = POSITIONS.get(formation, POSITIONS["4-3-3"])
    if formation not in POSITIONS:
        formation = "4-3-3"

    field = [[" " for _ in range(WIDTH + 1)] for _ in range(HEIGHT + 1)]

    VERTICAL_LINE = "│"
    HORIZONTAL_LINE = "─"
    TOP_LEFT = "┌"
    TOP_RIGHT = "┐"
    BOTTOM_LEFT = "└"
    BOTTOM_RIGHT = "┘"
    PLAYER_SYMBOL = "●"
    GOAL_POST = "█"

    for x in range(WIDTH + 1):
        field[0][x] = HORIZONTAL_LINE
        field[HEIGHT][x] = HORIZONTAL_LINE

    for y in range(HEIGHT + 1):
        field[y][0] = VERTICAL_LINE
        field[y][WIDTH] = VERTICAL_LINE

    field[0][0] = TOP_LEFT
    field[0][WIDTH] = TOP_RIGHT
    field[HEIGHT][0] = BOTTOM_LEFT
    field[HEIGHT][WIDTH] = BOTTOM_RIGHT

    for x in range(WIDTH + 1):
        field[HEIGHT // 2][x] = HORIZONTAL_LINE

    circle_radius = 6
    for y in range(HEIGHT // 2 - circle_radius, HEIGHT // 2 + circle_radius + 1):
        for x in range(WIDTH // 2 - circle_radius, WIDTH // 2 + circle_radius + 1):
            if (x - WIDTH // 2) ** 2 + (y - HEIGHT // 2) ** 2 <= circle_radius ** 2:
                if field[y][x] == " ":
                    field[y][x] = "·"

    for y in range(1, 8):
        for x in range(WIDTH // 2 - 12, WIDTH // 2 + 13):
            if y == 1 or y == 7:
                field[y][x] = HORIZONTAL_LINE
        field[y][WIDTH // 2 - 12] = VERTICAL_LINE
        field[y][WIDTH // 2 + 12] = VERTICAL_LINE

    for y in range(HEIGHT - 7, HEIGHT):
        for x in range(WIDTH // 2 - 12, WIDTH // 2 + 13):
            if y == HEIGHT - 7 or y == HEIGHT - 1:
                field[y][x] = HORIZONTAL_LINE
        field[y][WIDTH // 2 - 12] = VERTICAL_LINE
        field[y][WIDTH // 2 + 12] = VERTICAL_LINE

    for x in range(WIDTH // 2 - 5, WIDTH // 2 + 6):
        field[0][x] = GOAL_POST
        field[HEIGHT][x] = GOAL_POST

    starting_xi = [p for p in squad if p.get('is_starting', False)]
    position_counters: dict[str, int] = {}

    for player in starting_xi:
        pos = player.get('formation_position')
        if pos and pos in positions:
            if pos not in position_counters:
                position_counters[pos] = 0
            coords_list = positions[pos]
            if position_counters[pos] < len(coords_list):
                x, y = coords_list[position_counters[pos]]
                position_counters[pos] += 1

                field[y][x] = PLAYER_SYMBOL

                name = player['name']
                rating = str(player['rating'])

                name_start = max(1, x - len(name) // 2)
                for i, char in enumerate(name):
                    if name_start + i < WIDTH:
                        field[y - 1][name_start + i] = char

                rating_start = max(1, x - len(rating) // 2)
                for i, char in enumerate(rating):
                    if rating_start + i < WIDTH:
                        field[y + 1][rating_start + i] = char

                label_start = max(1, x - len(pos) // 2)
                for i, char in enumerate(pos):
                    if label_start + i < WIDTH and y + 2 < HEIGHT:
                        field[y + 2][label_start + i] = char

    lines = [f"[bold green]⚽ Formation: {formation}[/]"]
    lines.append("[green]" + "=" * (WIDTH + 2) + "[/]")

    for y in range(HEIGHT + 1):
        line = "".join(field[y])
        lines.append(f" {line}")

    lines.append("[green]" + "=" * (WIDTH + 2) + "[/]")
    lines.append("\n[bold]Legend:[/] [yellow]●[/] = Player  |  Name above, Rating below")
    return "\n".join(lines)
