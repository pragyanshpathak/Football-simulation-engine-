"""Live tactical pitch view for detailed matches (movie-style playback).

The match engine streams events (via an ``on_event`` callback into a
queue) while it simulates; this screen consumes that queue on a timer,
interpolating player dots between event states so the match appears to
happen live on a formation pitch: home dots (●) attack upwards, away
dots (○) attack downwards, and the ball (★) follows possession —
into the box for chances, into the net for goals, at the centre spot
for kick-offs/decisions.

Manager decisions still pause the simulation (the worker thread blocks
on the decision modal, which stacks above this screen). Speed controls
and Skip let the user fast-forward; the screen dismisses with the
finished ``DetailedMatchResult`` once the user presses Continue.
"""

from __future__ import annotations

import math
import queue
import re

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, RichLog, Static

from tui.pitch_view import POSITIONS

GRID_W = 76
GRID_H = 24
_SLOT_GROUPS = {"GK": "GK", "CB": "DEF", "LB": "DEF", "RB": "DEF",
                "CDM": "MID", "CM": "MID", "CAM": "MID", "LM": "MID", "RM": "MID",
                "ST": "FWD", "LW": "FWD", "RW": "FWD", "CF": "FWD"}


def _minute_num(label: str) -> int:
    match = re.match(r"\d+", label or "")
    return int(match.group()) if match else 0


def _base_positions(xi: list[dict], formation: str, mirror: bool = False) -> list[tuple[float, float]]:
    # Assign coords sequentially per slot code in XI order.
    # mirror=True flips vertically (away team: GK at the top, attacking down).
    counters: dict[str, int] = {}
    out = []
    for player in xi:
        slot = player.get("_slot") or player["position"]
        coords = POSITIONS.get(formation, {}).get(slot) or [(40, 17)]
        idx = counters.get(slot, 0)
        counters[slot] = idx + 1
        x, y = coords[min(idx, len(coords) - 1)]
        scaled_y = y * (GRID_H - 1) / 35
        out.append((x * (GRID_W - 1) / 80, (GRID_H - 1) - scaled_y if mirror else scaled_y))
    return out


def tactical_targets(home_xi, away_xi, event, phase: str):
    """Desired dot positions for one event. Returns (home, away, ball, phase).

    Home attacks upwards (decreasing y), away attacks downwards.
    Players drift around their formation slots; the attacking team
    pushes up a few rows, defenders extra in the box for chances.
    """
    minute = _minute_num(event.minute)
    kind = event.kind
    # `phase` ("home"/"away") is resolved by the caller from event.team.
    home_targets = []
    away_targets = []
    for side_key, xi, targets in (("home", home_xi, home_targets), ("away", away_xi, away_targets)):
        attacking = side_key == phase
        for i, player in enumerate(xi):
            bx, by = player["_base"]
            group = _SLOT_GROUPS.get(player.get("_slot") or player["position"], "MID")
            shift = {"FWD": 4.0, "MID": 2.5, "DEF": 1.0, "GK": 0.0}[group] if attacking else \
                {"FWD": 0.5, "MID": 1.0, "DEF": 2.5, "GK": 0.0}[group]
            direction = -1 if side_key == "home" else 1
            dx = round(2 * math.sin(minute * 0.6 + i * 1.7))
            dy = round(2 * math.cos(minute * 0.45 + i * 1.3))
            x = min(GRID_W - 2, max(1, bx + dx))
            y = min(GRID_H - 2, max(1, by + direction * shift + dy))
            targets.append((x, y))
    cx, cy = GRID_W // 2, GRID_H // 2
    if kind == "goal":
        ball = (cx + 3, 2) if phase == "home" else (cx - 3, GRID_H - 3)
    elif kind in ("save", "miss"):
        ball = (cx, 3) if phase == "home" else (cx, GRID_H - 4)
    elif kind in ("decision", "kickoff", "halftime"):
        ball = (cx, cy)
    elif kind in ("yellow_card", "red_card", "substitution", "injury"):
        ball = (cx - 8, cy) if phase == "home" else (cx + 8, cy)
    else:
        ball = (cx + round(6 * math.sin(minute * 0.4)) * (1 if phase == "home" else -1),
                cy - 4 if phase == "home" else cy + 4)
    ball = (min(GRID_W - 2, max(1, ball[0])), min(GRID_H - 2, max(1, ball[1])))
    return home_targets, away_targets, ball, phase


def render_tactical_pitch(home_positions, away_positions, ball) -> str:
    """ANSI-coloured ASCII pitch with player dots and ball (plain chars when stripped)."""
    grid = [[" "] * GRID_W for _ in range(GRID_H)]
    colors = [[""] * GRID_W for _ in range(GRID_H)]

    def put(x, y, ch, color=""):
        xi, yi = int(round(x)), int(round(y))
        if 0 <= xi < GRID_W and 0 <= yi < GRID_H:
            grid[yi][xi] = ch
            colors[yi][xi] = color

    # Border + halfway + centre circle spots.
    for x in range(GRID_W):
        put(x, 0, "─", "\033[36m")
        put(x, GRID_H - 1, "─", "\033[36m")
    for y in range(GRID_H):
        put(0, y, "│", "\033[36m")
        put(GRID_W - 1, y, "│", "\033[36m")
    put(0, 0, "┌", "\033[36m"); put(GRID_W - 1, 0, "┐", "\033[36m")
    put(0, GRID_H - 1, "└", "\033[36m"); put(GRID_W - 1, GRID_H - 1, "┘", "\033[36m")
    mid_y = GRID_H // 2
    for x in range(1, GRID_W - 1):
        put(x, mid_y, "─", "\033[37m")
    cx, cy = GRID_W // 2, mid_y
    for dy in range(-2, 3):
        for dx in range(-6, 7):
            if abs((dx * dx) / 36 + (dy * dy) / 4 - 1) < 0.45:
                put(cx + dx, cy + dy, "·", "\033[37m")
    put(cx, cy, "○", "\033[37m")
    # Penalty boxes (top = away goal, bottom = home goal).
    for box_y0, box_y1 in ((1, 4), (GRID_H - 5, GRID_H - 2)):
        for x in range(cx - 14, cx + 15):
            put(x, box_y0, "─", "\033[37m")
            put(x, box_y1, "─", "\033[37m")
        for yy in range(box_y0, box_y1 + 1):
            put(cx - 14, yy, "│", "\033[37m")
            put(cx + 14, yy, "│", "\033[37m")
    put(cx - 2, 0, "█", "\033[37m"); put(cx - 1, 0, "█", "\033[37m")
    put(cx, 0, "█", "\033[37m"); put(cx + 1, 0, "█", "\033[37m"); put(cx + 2, 0, "█", "\033[37m")
    put(cx - 2, GRID_H - 1, "█", "\033[37m"); put(cx - 1, GRID_H - 1, "█", "\033[37m")
    put(cx, GRID_H - 1, "█", "\033[37m"); put(cx + 1, GRID_H - 1, "█", "\033[37m"); put(cx + 2, GRID_H - 1, "█", "\033[37m")

    for x, y in away_positions:
        put(x, y, "○", "\033[35m")
    for x, y in home_positions:
        put(x, y, "●", "\033[36m")
    put(ball[0], ball[1], "★", "\033[1;33m")

    lines = []
    for y in range(GRID_H):
        out = ""
        current = None
        for ch, color in zip(grid[y], colors[y]):
            if color != current:
                if current:
                    out += "\033[0m"
                if color:
                    out += color
                current = color
            out += ch
        if current:
            out += "\033[0m"
        lines.append(out)
    return "\n".join(lines)


class MatchLiveScreen(Screen):
    """Streaming tactical playback of a detailed match."""

    BINDINGS = [("escape", "skip", "Skip to End"), ("space", "toggle_pause", "Pause/Resume")]

    def __init__(self, home_name: str, away_name: str, home_xi: list, away_xi: list,
                 event_queue: queue.Queue, home_formation: str = "4-3-3",
                 away_formation: str = "4-3-3") -> None:
        super().__init__()
        self.home_name = home_name
        self.away_name = away_name
        self.home_xi = home_xi
        self.away_xi = away_xi
        self._home_formation = home_formation
        self._away_formation = away_formation
        self._queue = event_queue
        self._finished_result = None
        self._paused = False
        self._speed = 1
        self._phase = "home"
        self._minute_label = "0"
        self._score = (0, 0)
        self._xg = (0.0, 0.0)
        self._possession = (50, 50)
        self._momentum = 0.0
        self._home_pos = _base_positions(home_xi, home_formation)
        self._away_pos = _base_positions(away_xi, away_formation, mirror=True)
        for player, pos in zip(home_xi, self._home_pos):
            player["_base"] = pos
        for player, pos in zip(away_xi, self._away_pos):
            player["_base"] = pos
        self._home_targets = list(self._home_pos)
        self._away_targets = list(self._away_pos)
        self._ball = (GRID_W // 2, GRID_H // 2)
        self._ball_target = self._ball
        self._revealed = 0
        self._failed = False
        self._frame = 0
        self._failure_pending = False

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static("", id="ml-scorebug", classes="stat-banner"),
            Static("", id="ml-pitch"),
            Static("Legend: ● Home  ○ Away  ★ Ball", id="ml-legend"),
            RichLog(id="ml-feed", markup=False),
            Horizontal(
                Button("⏸ Pause", id="ml-pause-btn"),
                Button("Speed 1x", id="ml-speed-btn"),
                Button("⏩ Skip to Full-Time", id="ml-skip-btn"),
                Button("Continue", variant="success", id="ml-continue-btn"),
            ),
            classes="panel",
        )

    def on_mount(self) -> None:
        self.query_one("#ml-continue-btn", Button).disabled = True
        self._render_all()
        self.set_interval(0.18, self._advance_frame)
        if self._failure_pending:
            self._failure_pending = False
            self._apply_failure()

    # -- playback -------------------------------------------------------------

    def _apply_failure(self) -> None:
        self.query_one("#ml-feed", RichLog).write("⚠ Match simulation failed — press Continue.")
        self.query_one("#ml-continue-btn", Button).disabled = False

    def set_finished(self, result) -> None:
        self._finished_result = result
        if result is None:
            self._failed = True
            try:
                self._apply_failure()
            except Exception:
                # Worker finished before this screen mounted; apply on mount.
                self._failure_pending = True

    def _scorebug_text(self) -> str:
        home_goals, away_goals = self._score
        hx, ax = self._xg
        hp, ap = self._possession
        filled = int(round((self._momentum + 1) / 2 * 30))
        bar = "█" * filled + "░" * (30 - filled)
        return (f"⚽ {self.home_name} {home_goals}–{away_goals} {self.away_name}   •   {self._minute_label}'\n"
                f"Momentum [{bar}] {self.home_name} ◀ ▶ {self.away_name}\n"
                f"xG {hx:.2f}–{ax:.2f}   •   Possession {hp}%–{ap}%")

    def _render_all(self) -> None:
        self.query_one("#ml-scorebug", Static).update(self._scorebug_text())
        # Idle drift: dots/ball keep swaying around their targets so play
        # looks alive even while waiting for the next event (e.g. a
        # decision modal) instead of freezing mid-match.
        f = self._frame
        home_render = [(x + 0.7 * math.sin(f * 0.7 + i * 1.3),
                        y + 0.5 * math.cos(f * 0.6 + i * 1.7))
                       for i, (x, y) in enumerate(self._home_pos)]
        away_render = [(x + 0.7 * math.cos(f * 0.65 + i * 1.1),
                        y + 0.5 * math.sin(f * 0.55 + i * 1.9))
                       for i, (x, y) in enumerate(self._away_pos)]
        ball_render = (self._ball[0] + 0.8 * math.sin(f * 0.8),
                       self._ball[1] + 0.5 * math.cos(f * 0.7))
        pitch = render_tactical_pitch(home_render, away_render, ball_render)
        self.query_one("#ml-pitch", Static).update(Text.from_ansi(pitch))

    def _apply_event(self, event) -> None:
        self._revealed += 1
        self._minute_label = event.minute
        data = event.data or {}
        if "home_goals" in data:
            self._score = (data["home_goals"], data["away_goals"])
            self._xg = (data.get("home_xg", self._xg[0]), data.get("away_xg", self._xg[1]))
            total_poss = data.get("home_possession_minutes", 0) + data.get("away_possession_minutes", 0)
            if total_poss:
                hp = round(data["home_possession_minutes"] / total_poss * 100)
                self._possession = (hp, 100 - hp)
            self._momentum = data.get("momentum", self._momentum)
        if event.team == self.home_name and event.kind in ("goal", "save", "miss", "decision"):
            self._phase = "home"
        elif event.team == self.away_name and event.kind in ("goal", "save", "miss", "decision"):
            self._phase = "away"
        self._home_targets, self._away_targets, self._ball_target, _ = tactical_targets(
            self.home_xi, self.away_xi, event, self._phase)
        feed = self.query_one("#ml-feed", RichLog)
        style = {"goal": "bold green", "red_card": "bold red", "yellow_card": "yellow",
                 "decision": "magenta", "save": "yellow", "miss": "red"}.get(event.kind)
        for line in event.text.splitlines():
            feed.write(Text(line, style=style) if style else line)

    def _advance_frame(self) -> None:
        if self._paused:
            return
        self._frame += 1
        # Still animating toward the current targets?
        def settled(current, targets):
            return all(abs(c[0] - t[0]) < 0.6 and abs(c[1] - t[1]) < 0.6
                       for c, t in zip(current, targets))

        animating = not (settled(self._home_pos, self._home_targets)
                         and settled(self._away_pos, self._away_targets)
                         and abs(self._ball[0] - self._ball_target[0]) < 0.6
                         and abs(self._ball[1] - self._ball_target[1]) < 0.6)
        if animating:
            def lerp(current, targets):
                return [(c[0] + (t[0] - c[0]) * 0.45, c[1] + (t[1] - c[1]) * 0.45)
                        for c, t in zip(current, targets)]
            self._home_pos = lerp(self._home_pos, self._home_targets)
            self._away_pos = lerp(self._away_pos, self._away_targets)
            self._ball = (self._ball[0] + (self._ball_target[0] - self._ball[0]) * 0.5,
                          self._ball[1] + (self._ball_target[1] - self._ball[1]) * 0.5)
            self._render_all()
            return
        # Reveal next event(s) from the stream.
        revealed_any = False
        for _ in range(max(1, self._speed)):
            try:
                event = self._queue.get_nowait()
            except queue.Empty:
                break
            self._apply_event(event)
            revealed_any = True
        if revealed_any:
            self._render_all()
            return
        # Nothing queued right now: keep the pitch breathing (idle drift)
        # while the engine waits on the next event / a decision.
        self._render_all()
        # Finished?
        if self._finished_result is not None:
            total = len(self._finished_result.events)
            if self._revealed >= total:
                self.query_one("#ml-continue-btn", Button).disabled = False

    def _skip_to_end(self) -> None:
        while True:
            try:
                event = self._queue.get_nowait()
            except queue.Empty:
                break
            self._apply_event(event)
        self._home_pos = [(float(x), float(y)) for x, y in self._home_targets]
        self._away_pos = [(float(x), float(y)) for x, y in self._away_targets]
        self._ball = (float(self._ball_target[0]), float(self._ball_target[1]))
        if self._finished_result is not None:
            self.query_one("#ml-continue-btn", Button).disabled = False
        self._render_all()

    # -- controls --------------------------------------------------------------

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        if bid == "ml-pause-btn":
            self._paused = not self._paused
            event.button.label = "▶ Resume" if self._paused else "⏸ Pause"
        elif bid == "ml-speed-btn":
            self._speed = {1: 2, 2: 4, 4: 1}[self._speed]
            event.button.label = f"Speed {self._speed}x"
        elif bid == "ml-skip-btn":
            self._skip_to_end()
        elif bid == "ml-continue-btn":
            if self._finished_result is not None or self._failed:
                self.dismiss(self._finished_result)

    def action_toggle_pause(self) -> None:
        self._paused = not self._paused

    def action_skip(self) -> None:
        self._skip_to_end()
