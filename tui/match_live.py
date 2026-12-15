"""Live tactical pitch view for detailed matches (movie-style playback).

The match engine streams events (via an ``on_event`` callback into a
queue) while it simulates; this screen consumes that queue on a fast
timer and animates a living pitch at ~20fps:

- Players glide smoothly (exponential approach, not cell-to-cell steps)
  around their formation slots, drifting with play and tracking the ball.
- Between events the match keeps *playing*: the attacking team passes
  and dribbles the ball up the pitch while defenders shift toward it.
- When an event is revealed the ball is driven to its target (into the
  box for chances, into the net for goals, centre spot for kick-offs),
  held briefly for the moment to register, then play resumes — from
  the centre spot after a goal.
- Home dots (cyan ●) attack upwards, away dots (magenta ●) attack
  downwards; the ★ ball makes the carrier obvious (bold yellow).

Manager decisions still pause the simulation (the worker thread blocks
on the decision modal, which stacks above this screen). Pause / speed /
skip controls let the user fast-forward; the screen dismisses with the
finished ``DetailedMatchResult`` once the user presses Continue.
"""

from __future__ import annotations

import math
import queue
import random
import re
import time

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, RichLog, Select, Static

from spatial_engine import TacticsConfig
from tui.live_web import LiveWebServer
from tui.pitch_view import POSITIONS

GRID_W = 76
GRID_H = 24
_SLOT_GROUPS = {"GK": "GK", "CB": "DEF", "LB": "DEF", "RB": "DEF",
                "CDM": "MID", "CM": "MID", "CAM": "MID", "LM": "MID", "RM": "MID",
                "ST": "FWD", "LW": "FWD", "RW": "FWD", "CF": "FWD"}
_HOLD_SECONDS = {"goal": 1.9, "red_card": 1.2, "save": 1.25, "miss": 1.25,
                 "halftime": 1.6, "fulltime": 1.2, "decision": 0.9}
_DEFAULT_HOLD = 0.55


def _minute_num(label: str) -> int:
    match = re.match(r"\d+", label or "")
    return int(match.group()) if match else 0


def _base_positions(xi: list[dict], formation: str, mirror: bool = False,
                    grid_w: int = GRID_W, grid_h: int = GRID_H) -> list[tuple[float, float]]:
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
        scaled_y = y * (grid_h - 1) / 35
        out.append((x * (grid_w - 1) / 80, (grid_h - 1) - scaled_y if mirror else scaled_y))
    return out


def tactical_targets(home_xi, away_xi, event, phase: str):
    """Event ball target for one event. Returns (home, away, ball, phase).

    Home attacks upwards (decreasing y), away attacks downwards.
    The continuous playback in MatchLiveScreen uses the ball target and
    phase; player positions are driven by its open-play model.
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


def _event_ball_target(event, phase: str, grid_w: int, grid_h: int):
    """Ball destination for an event, in the *current* grid dimensions."""
    kind = event.kind
    cx, cy = grid_w // 2, grid_h // 2
    if kind == "goal":
        return (cx + 3, 1) if phase == "home" else (cx - 3, grid_h - 2)
    if kind in ("save", "miss"):
        return (cx, 2) if phase == "home" else (cx, grid_h - 3)
    if kind in ("decision", "kickoff", "halftime", "fulltime"):
        return (cx, cy)
    if kind in ("yellow_card", "red_card", "substitution", "injury"):
        return (cx - grid_w // 6, cy) if phase == "home" else (cx + grid_w // 6, cy)
    minute = _minute_num(event.minute)
    return (cx + round(grid_w * 0.08 * math.sin(minute * 0.4)) * (1 if phase == "home" else -1),
            cy - grid_h // 5 if phase == "home" else cy + grid_h // 5)


def render_tactical_pitch(home_positions, away_positions, ball,
                          grid_w: int = GRID_W, grid_h: int = GRID_H) -> str:
    """ANSI-coloured ASCII pitch with player dots and ball (plain chars when stripped)."""
    grid = [[" "] * grid_w for _ in range(grid_h)]
    colors = [[""] * grid_w for _ in range(grid_h)]
    occupied: set[tuple[int, int]] = set()

    def put(x, y, ch, color=""):
        xi, yi = int(round(x)), int(round(y))
        if 0 <= xi < grid_w and 0 <= yi < grid_h:
            grid[yi][xi] = ch
            colors[yi][xi] = color

    def put_dot(x, y, ch, color):
        # Place a dot, nudging to a nearby free cell if it collides with
        # another dot so all 22 players stay visible.
        xi, yi = int(round(x)), int(round(y))
        xi = min(grid_w - 2, max(1, xi))
        yi = min(grid_h - 2, max(1, yi))
        if (xi, yi) in occupied:
            for dy in (0, -1, 1, -2, 2):
                for dx in (0, -1, 1, -2, 2, -3, 3):
                    cand = (min(grid_w - 2, max(1, xi + dx)), min(grid_h - 2, max(1, yi + dy)))
                    if cand not in occupied:
                        xi, yi = cand
                        break
                if (xi, yi) not in occupied:
                    break
        occupied.add((xi, yi))
        put(xi, yi, ch, color)
        return xi, yi

    cyan, white = "\033[36m", "\033[37m"
    # Border.
    for x in range(grid_w):
        put(x, 0, "─", cyan)
        put(x, grid_h - 1, "─", cyan)
    for y in range(grid_h):
        put(0, y, "│", cyan)
        put(grid_w - 1, y, "│", cyan)
    put(0, 0, "┌", cyan); put(grid_w - 1, 0, "┐", cyan)
    put(0, grid_h - 1, "└", cyan); put(grid_w - 1, grid_h - 1, "┘", cyan)
    mid_y = grid_h // 2
    for x in range(1, grid_w - 1):
        put(x, mid_y, "─", white)
    cx, cy = grid_w // 2, mid_y
    # Centre circle outline (dots only — no centre-spot glyph to confuse
    # with a player), drawn parametrically for a clean ellipse.
    rx = max(4, grid_w // 10)
    ry = max(1, grid_h // 9)
    for k in range(40):
        ang = 2 * math.pi * k / 40
        put(cx + round(rx * math.cos(ang)), cy + round(ry * math.sin(ang)), "·", white)
    # Penalty boxes connected to each goal line.
    box_half = max(10, grid_w // 5)
    box_depth = max(2, grid_h // 7)
    for top in (True, False):
        edge_y = 0 if top else grid_h - 1
        inner_y = box_depth if top else grid_h - 1 - box_depth
        for x in range(cx - box_half, cx + box_half + 1):
            put(x, inner_y, "─", white)
        step = -1 if top else 1
        for yy in range(inner_y, edge_y + step, step):
            put(cx - box_half, yy, "│", white)
            put(cx + box_half, yy, "│", white)
        # Penalty spot.
        put(cx, box_depth if top else grid_h - 1 - box_depth, "·", white)
        # Goal mouth: white blocks inlaid in the goal-line border.
        for gx in range(cx - 2, cx + 3):
            put(gx, edge_y, "█", white)
    # Away dots first (magenta), then home (cyan), then the ball.
    for x, y in away_positions:
        put_dot(x, y, "●", "\033[35m")
    for x, y in home_positions:
        put_dot(x, y, "●", cyan)
    bx, by = int(round(ball[0])), int(round(ball[1]))
    bx = min(grid_w - 2, max(1, bx)); by = min(grid_h - 2, max(1, by))
    if (bx, by) in occupied:
        for dy in (0, -1, 1):
            shifted = False
            for dx in (1, -1, 2, -2):
                cand = (min(grid_w - 2, max(1, bx + dx)), min(grid_h - 2, max(1, by + dy)))
                if cand not in occupied:
                    bx, by = cand
                    shifted = True
                    break
            if shifted:
                break
    put(bx, by, "★", "\033[1;33m")

    lines = []
    for y in range(grid_h):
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
    """Streaming tactical playback of a detailed match (continuous play model)."""

    BINDINGS = [("escape", "skip", "Skip to End"), ("space", "toggle_pause", "Pause/Resume")]

    DEFAULT_CSS = """
    MatchLiveScreen #ml-root { width: 100%; height: 100%; }
    MatchLiveScreen #ml-pitch { width: 100%; text-align: center; }
    MatchLiveScreen #ml-feed { height: 1fr; min-height: 5; }
    """

    def __init__(self, home_name: str, away_name: str, home_xi: list, away_xi: list,
                 event_queue: queue.Queue, home_formation: str = "4-3-3",
                 away_formation: str = "4-3-3") -> None:
        super().__init__()
        self.home_name = home_name
        self.away_name = away_name
        self.home_xi = home_xi
        self.away_xi = away_xi
        self._home_xi = home_xi
        self._away_xi = away_xi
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
        self._grid_w, self._grid_h = GRID_W, GRID_H
        self._home_pos = _base_positions(home_xi, home_formation)
        self._away_pos = _base_positions(away_xi, away_formation, mirror=True)
        for player, pos in zip(home_xi, self._home_pos):
            player["_base"] = pos
        for player, pos in zip(away_xi, self._away_pos):
            player["_base"] = pos
        self._ball = (GRID_W // 2, GRID_H // 2)
        self._ball_target = self._ball
        self._revealed = 0
        self._failed = False
        self._frame = 0
        self._failure_pending = False
        # Continuous-play state.
        self._t = 0.0
        self._last_tick = time.monotonic()
        self._state = "open"  # open | event | kickoff
        self._state_until = 0.0
        self._next_reveal_t = 0.35
        self._carrier_side = "home"
        self._carrier_idx = 6
        self._pass_from = self._ball
        self._pass_to = None  # (side, idx)
        self._pass_t0 = 0.0
        self._next_pass_t = 1.2
        self._finished_at_t = None
        # Browser mirror (localhost web server serving /state snapshots).
        self._feed_lines: list[dict] = []
        self._feed_seq = 0
        self._continue_ready = False
        self._remote_skip = False
        self._remote_continue = False
        self._web_server: LiveWebServer | None = None
        # Spatial-engine streaming: pending MatchEvents + tick snapshots
        # (t_mono, ball_m, home_m, away_m, minute) in engine metres.
        self._pending_events: list = []
        self._snap_prev = None
        self._snap_curr = None
        self._spatial = False
        # Live tactical changes (Stage 2): current config + pending apply.
        self._current_tactics = TacticsConfig()
        self._pending_tactics: TacticsConfig | None = None

    # -- grid sizing -----------------------------------------------------------

    def _apply_grid_size(self, width: int, height: int) -> None:
        # Terminal cells are ~2x taller than wide, so a natural-looking
        # pitch needs roughly 3.2 chars of width per row of height.
        avail_w = max(60, min(width - 12, 190))
        avail_h = max(16, min(height - 21, 34))
        new_w = int(min(avail_w, avail_h * 3.2))
        new_h = max(16, min(avail_h, round(new_w / 3.2)))
        if (new_w, new_h) == (self._grid_w, self._grid_h):
            return
        old_w, old_h = self._grid_w, self._grid_h
        self._grid_w, self._grid_h = new_w, new_h
        self._home_pos = _base_positions(self.home_xi, self._home_formation, grid_w=new_w, grid_h=new_h)
        self._away_pos = _base_positions(self.away_xi, self._away_formation, mirror=True, grid_w=new_w, grid_h=new_h)
        for player, pos in zip(self.home_xi, self._home_pos):
            player["_base"] = pos
        for player, pos in zip(self.away_xi, self._away_pos):
            player["_base"] = pos
        self._ball = (self._ball[0] * new_w / old_w, self._ball[1] * new_h / old_h)
        self._ball_target = (self._ball_target[0] * new_w / old_w,
                             self._ball_target[1] * new_h / old_h)
        self._pass_from = (self._pass_from[0] * new_w / old_w,
                           self._pass_from[1] * new_h / old_h)

    def on_resize(self, event) -> None:
        self._apply_grid_size(event.size.width, event.size.height)
        self._render_all()

    # -- composition / lifecycle ------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static("", id="ml-scorebug", classes="stat-banner"),
            Static("", id="ml-pitch"),
            Static("Legend: ● Home (cyan)   ● Away (magenta)   ★ Ball    •    Space pause • Esc skip", id="ml-legend"),
            RichLog(id="ml-feed", markup=False, wrap=True),
            Horizontal(
                Button("⏸ Pause", id="ml-pause-btn"),
                Button("Speed 1x", id="ml-speed-btn"),
                Button("⏩ Skip to Full-Time", id="ml-skip-btn"),
                Button("⚙ Tactics", id="ml-tactics-btn"),
                Button("Continue", variant="success", id="ml-continue-btn"),
            ),
            classes="panel",
            id="ml-root",
        )

    def on_mount(self) -> None:
        size = self.app.size
        self._apply_grid_size(size.width, size.height)
        self.query_one("#ml-continue-btn", Button).disabled = True
        self._last_tick = time.monotonic()
        self._render_all()
        self.set_interval(0.05, self._advance_frame)
        self._start_web_server()
        if self._failure_pending:
            self._failure_pending = False
            self._apply_failure()

    # -- browser mirror ---------------------------------------------------------

    def _start_web_server(self) -> bool:
        """Start the localhost browser view; returns True on success."""
        try:
            server = LiveWebServer(self.snapshot_dict, self._remote_control)
            if not server.start():
                return False
        except Exception:
            return False
        self._web_server = server
        try:
            legend = self.query_one("#ml-legend", Static)
            legend.update(
                "Legend: ● Home (cyan)   ● Away (magenta)   ★ Ball    •    Space pause • Esc skip\n"
                f"Watch it smoother in your browser: http://127.0.0.1:{server.port}/")
        except Exception:
            pass
        return True

    def stop_web_server(self) -> None:
        server, self._web_server = self._web_server, None
        if server is not None:
            server.stop()

    def on_unmount(self) -> None:
        self.stop_web_server()

    def _remote_control(self, action: str, payload: dict) -> None:
        """Browser control requests (called from the HTTP thread; only
        plain attribute writes here — the frame loop acts on them)."""
        if action == "skip":
            self._remote_skip = True
        elif action == "continue":
            self._remote_continue = True
        elif action == "pause":
            self._paused = not self._paused
        elif action == "speed":
            speed = payload.get("speed")
            if speed in (1, 2, 4):
                self._speed = int(speed)

    def _after_tactics_modal(self, config) -> None:
        if config is not None:
            self._current_tactics = config
            self._pending_tactics = config

    def take_pending_tactics(self):
        """Polled by the simulation worker thread (via the dashboard)."""
        if self._pending_tactics is None:
            return None
        pending, self._pending_tactics = self._pending_tactics, None
        return (pending, None, None)

    def snapshot_dict(self) -> dict:
        """JSON-serializable live state for the browser view."""
        gw = max(1, self._grid_w - 1)
        gh = max(1, self._grid_h - 1)
        players = []
        for side, xi, positions in (("home", self._home_xi, self._home_pos),
                                    ("away", self._away_xi, self._away_pos)):
            for player, (x, y) in zip(xi, positions):
                players.append({
                    "side": side,
                    "x": max(0.0, min(1.0, x / gw)),
                    "y": max(0.0, min(1.0, y / gh)),
                    "name": player.get("name", ""),
                })
        finished = bool(self._finished_result is not None and (
            self._continue_ready
            or (self._finished_result is not None
                and self._revealed >= len(self._finished_result.events))))
        return {
            "home_name": self.home_name,
            "away_name": self.away_name,
            "minute": str(self._minute_label),
            "score": [int(self._score[0]), int(self._score[1])],
            "xg": [float(self._xg[0]), float(self._xg[1])],
            "possession": [int(self._possession[0]), int(self._possession[1])],
            "momentum": float(self._momentum),
            "phase": self._phase,
            "paused": bool(self._paused),
            "speed": int(self._speed),
            "failed": bool(self._failed),
            "finished": finished or bool(self._failed),
            "ball": {"x": max(0.0, min(1.0, self._ball[0] / gw)),
                     "y": max(0.0, min(1.0, self._ball[1] / gh))},
            "players": players,
            "feed": list(self._feed_lines[-80:]),
        }

    def _dismiss(self, result) -> None:
        self.stop_web_server()
        self.dismiss(result)

    def _apply_failure(self) -> None:
        self._feed_seq += 1
        self._feed_lines.append({"seq": self._feed_seq,
                                  "text": "⚠ Match simulation failed — press Continue.",
                                  "kind": "miss"})
        self.query_one("#ml-feed", RichLog).write("⚠ Match simulation failed — press Continue.")
        self.query_one("#ml-continue-btn", Button).disabled = False
        self._continue_ready = True

    def set_finished(self, result) -> None:
        self._finished_result = result
        if result is None:
            self._failed = True
            try:
                self._apply_failure()
            except Exception:
                # Worker finished before this screen mounted; apply on mount.
                self._failure_pending = True

    # -- rendering ---------------------------------------------------------------

    def _scorebug_text(self) -> Text:
        home_goals, away_goals = self._score
        hx, ax = self._xg
        hp, ap = self._possession
        filled = int(round((self._momentum + 1) / 2 * 30))
        filled = max(0, min(30, filled))
        text = Text()
        text.append(f"⚽ {self.home_name} {home_goals}–{away_goals} {self.away_name}   •   {self._minute_label}'\n", style="bold")
        text.append("Momentum [")
        text.append("█" * filled, style="cyan")
        text.append("░" * (30 - filled), style="dim")
        text.append(f"] {self.home_name} ◀ ▶ {self.away_name}\n")
        text.append(f"xG {hx:.2f}–{ax:.2f}   •   Possession {hp}%–{ap}%")
        return text

    def _render_all(self) -> None:
        self.query_one("#ml-scorebug", Static).update(self._scorebug_text())
        pitch = render_tactical_pitch(self._home_pos, self._away_pos, self._ball,
                                      self._grid_w, self._grid_h)
        self.query_one("#ml-pitch", Static).update(Text.from_ansi(pitch))

    # -- events --------------------------------------------------------------------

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
        self._ball_target = _event_ball_target(event, self._phase, self._grid_w, self._grid_h)
        self._state = "event"
        hold = _HOLD_SECONDS.get(event.kind, _DEFAULT_HOLD)
        self._state_until = self._t + hold
        self._next_reveal_t = self._t + hold
        feed = self.query_one("#ml-feed", RichLog)
        style = {"goal": "bold green", "red_card": "bold red", "yellow_card": "yellow",
                 "decision": "magenta", "save": "yellow", "miss": "red"}.get(event.kind)
        for line in event.text.splitlines():
            feed.write(Text(line, style=style) if style else line)
            self._feed_seq += 1
            self._feed_lines.append({"seq": self._feed_seq, "text": line, "kind": event.kind})
        if len(self._feed_lines) > 200:
            del self._feed_lines[:100]

    # -- continuous play model -------------------------------------------------------

    def _side_positions(self, side: str):
        return self._home_pos if side == "home" else self._away_pos

    def _side_xi(self, side: str):
        return self._home_xi if side == "home" else self._away_xi

    def _pick_receiver(self, side: str, from_idx: int):
        positions = self._side_positions(side)
        fx, fy = positions[from_idx]
        goal_y = 1 if side == "home" else self._grid_h - 2
        scored = []
        for i, (x, y) in enumerate(positions):
            if i == from_idx:
                continue
            dist = math.hypot(x - fx, y - fy)
            progress = (fy - y) if side == "home" else (y - fy)
            towards_goal = abs(y - goal_y)
            score = dist - progress * 1.4 + towards_goal * 0.15
            scored.append((score, i))
        scored.sort()
        # Variety: usually one of the best options (forward/safe), sometimes
        # a switch of play to the far side so the ball travels wide.
        if scored and random.random() < 0.22:
            widest = max(scored, key=lambda s: abs(positions[s[1]][0] - fx))
            return widest[1]
        best_four = [i for _s, i in scored[:4]]
        return random.choice(best_four) if best_four else from_idx

    def _start_pass(self) -> None:
        side = self._phase
        receiver = self._pick_receiver(side, self._carrier_idx)
        self._pass_from = self._ball
        self._pass_to = (side, receiver)
        self._pass_t0 = self._t
        self._carrier_side, self._carrier_idx = side, receiver
        self._next_pass_t = self._t + random.uniform(0.9, 1.7)

    def _carrier_ball_pos(self):
        positions = self._side_positions(self._carrier_side)
        cx, cy = positions[self._carrier_idx]
        # Dribble slightly ahead of the carrier toward the attacking goal.
        if self._pass_to is not None:
            side, idx = self._pass_to
            tx, ty = self._side_positions(side)[idx]
            frac = min(1.0, (self._t - self._pass_t0) / 0.35)
            return (self._pass_from[0] + (tx - self._pass_from[0]) * frac,
                    self._pass_from[1] + (ty - self._pass_from[1]) * frac)
        dir_y = -1.5 if self._carrier_side == "home" else 1.5
        return (cx + 0.8 * math.sin(self._t * 2.2), cy + dir_y + 0.5 * math.cos(self._t * 1.7))

    def _compute_targets(self):
        """Per-frame desired positions: base + drift + shape shift toward ball."""

        def targets_for(side, xi, positions):
            attacking = side == self._phase
            direction = -1 if side == "home" else 1
            # Nearest opponent chases the ball a little (pressing/tracking).
            out = []
            for i, player in enumerate(xi):
                bx, by = player["_base"]
                group = _SLOT_GROUPS.get(player.get("_slot") or player["position"], "MID")
                push = {"FWD": 3.0, "MID": 2.0, "DEF": 0.7, "GK": 0.0}[group] if attacking else \
                    {"FWD": 0.4, "MID": 0.8, "DEF": 1.8, "GK": 0.0}[group]
                t = self._t
                drift_x = 1.5 * math.sin(t * 0.9 + i * 1.7 + (0 if side == "home" else 2.0))
                drift_y = 1.1 * math.cos(t * 0.75 + i * 1.3 + (0 if side == "home" else 1.0))
                ball_pull_x = (self._ball[0] - self._grid_w / 2) * 0.10
                x = bx + drift_x + ball_pull_x
                y = by + direction * push + drift_y
                if self._state == "kickoff":
                    x, y = bx + drift_x * 0.3, by + drift_y * 0.3
                if i == self._carrier_idx and side == self._carrier_side and self._state == "open":
                    # Ball carrier runs at the defence.
                    y += direction * 1.2
                out.append((max(1.0, min(self._grid_w - 2, x)), max(1.0, min(self._grid_h - 2, y))))
            return out

        home_t = targets_for("home", self._home_xi, self._home_pos)
        away_t = targets_for("away", self._away_xi, self._away_pos)
        # Closest defender on each side steps toward the ball.
        for side, targets, positions in (("home", home_t, self._home_pos), ("away", away_t, self._away_pos)):
            if positions:
                nearest = min(range(len(positions)),
                              key=lambda i: (positions[i][0] - self._ball[0]) ** 2
                              + (positions[i][1] - self._ball[1]) ** 2)
                tx, ty = targets[nearest]
                targets[nearest] = (tx + (self._ball[0] - tx) * 0.22,
                                    ty + (self._ball[1] - ty) * 0.22)
        return home_t, away_t

    def _glide(self, positions, targets, dt: float):
        k = min(1.0, dt * 4.5)
        return [(x + (tx - x) * k, y + (ty - y) * k)
                for (x, y), (tx, ty) in zip(positions, targets)]

    # -- spatial snapshot streaming ---------------------------------------------------

    def _drain_incoming(self) -> None:
        """Pull MatchEvents and ("tick", snapshot) items off the worker queue."""
        while True:
            try:
                item = self._queue.get_nowait()
            except queue.Empty:
                return
            if isinstance(item, tuple) and len(item) == 2 and item[0] == "tick":
                snap = item[1]
                home_m = [(p["x"], p["y"]) for p in snap["players"] if p["side"] == "home"]
                away_m = [(p["x"], p["y"]) for p in snap["players"] if p["side"] == "away"]
                self._snap_prev = self._snap_curr
                self._snap_curr = (time.monotonic(), snap["ball"], home_m, away_m,
                                   float(snap.get("minute", 0.0)))
                self._spatial = True
            else:
                self._pending_events.append(item)

    def _meters_to_grid(self, x: float, y: float):
        gx = y / 68.0 * (self._grid_w - 1)
        gy = (1.0 - x / 105.0) * (self._grid_h - 1)
        return (min(self._grid_w - 2, max(1.0, gx)), min(self._grid_h - 2, max(1.0, gy)))

    def _apply_snapshot_frame(self) -> None:
        """Interpolate between the last two engine snapshots (metres->grid)."""
        if self._snap_curr is None:
            return
        curr = self._snap_curr
        prev = self._snap_prev or curr
        now = time.monotonic()
        span = max(1e-3, curr[0] - prev[0])
        alpha = min(1.0, max(0.0, (now - prev[0]) / span)) if prev is not curr else 1.0

        def lerp_list(a_list, b_list):
            out = []
            for i, b in enumerate(b_list):
                a = a_list[i] if i < len(a_list) else b
                out.append((a[0] + (b[0] - a[0]) * alpha, a[1] + (b[1] - a[1]) * alpha))
            return [self._meters_to_grid(x, y) for x, y in out]

        if len(curr[2]) == len(self._home_pos):
            self._home_pos = lerp_list(prev[2], curr[2])
        if len(curr[3]) == len(self._away_pos):
            self._away_pos = lerp_list(prev[3], curr[3])
        ball_m = (prev[1][0] + (curr[1][0] - prev[1][0]) * alpha,
                  prev[1][1] + (curr[1][1] - prev[1][1]) * alpha)
        self._ball = self._meters_to_grid(*ball_m)
        self._minute_label = str(int(curr[4]))

    def _check_finished(self) -> None:
        if self._finished_result is not None and self._finished_at_t is None:
            total = len(self._finished_result.events)
            if self._revealed >= total:
                self._finished_at_t = self._t
        if self._finished_at_t is not None and self._t >= self._finished_at_t + 0.4:
            self.query_one("#ml-continue-btn", Button).disabled = False
            self._continue_ready = True

    # -- frame loop ------------------------------------------------------------------

    def _advance_frame(self) -> None:
        now = time.monotonic()
        dt_real = now - self._last_tick
        self._last_tick = now
        self._drain_incoming()
        # Browser remote controls (set from the HTTP thread).
        if self._remote_skip:
            self._remote_skip = False
            self._skip_to_end()
        if self._remote_continue and (self._failed or self._continue_ready):
            self._remote_continue = False
            self._dismiss(self._finished_result)
            return
        if self._paused:
            return
        self._frame += 1
        dt = min(0.1, max(0.0, dt_real)) * self._speed
        self._t += dt

        if self._spatial:
            # Real simulation positions drive the pitch; events drive the
            # feed/scorebug as they stream in.
            self._apply_snapshot_frame()
            while self._pending_events:
                self._apply_event(self._pending_events.pop(0))
            self._render_all()
            self._check_finished()
            return

        # State transitions.
        if self._state == "event" and self._t >= self._state_until:
            # Was the held event a goal? Reset to the centre spot.
            if self._minute_label and self._ball_target[1] in (1, self._grid_h - 2):
                self._state = "kickoff"
                self._ball_target = (self._grid_w // 2, self._grid_h // 2)
                self._state_until = self._t + 0.9
                self._next_reveal_t = self._t + 0.9
            else:
                self._state = "open"
                self._pass_to = None
                self._next_pass_t = self._t + 0.4
                self._carrier_side = self._phase
                positions = self._side_positions(self._phase)
                self._carrier_idx = min(range(len(positions)),
                                        key=lambda i: (positions[i][0] - self._ball[0]) ** 2
                                        + (positions[i][1] - self._ball[1]) ** 2)
        elif self._state == "kickoff" and self._t >= self._state_until:
            self._state = "open"
            self._pass_to = None
            self._carrier_side = self._phase
            self._carrier_idx = 6
            self._next_pass_t = self._t + 0.7

        # Reveal the next event when its turn comes.
        if self._t >= self._next_reveal_t:
            revealed = 0
            while revealed < max(1, self._speed) and self._pending_events:
                event = self._pending_events.pop(0)
                self._apply_event(event)
                revealed += 1
                if self._state == "event":
                    break  # one dramatic moment at a time at 1x-2x; speed handled by holds
            if revealed:
                self._next_reveal_t = max(self._next_reveal_t, self._state_until)

        # Open play: pass/dribble the ball around.
        if self._state == "open":
            if self._pass_to is not None and self._t - self._pass_t0 >= 0.35:
                self._pass_to = None
            if self._t >= self._next_pass_t:
                self._start_pass()
            self._ball_target = self._carrier_ball_pos()
        elif self._state == "kickoff":
            self._ball_target = (self._grid_w // 2, self._grid_h // 2)

        # Glide players and ball toward their targets.
        home_t, away_t = self._compute_targets()
        self._home_pos = self._glide(self._home_pos, home_t, dt)
        self._away_pos = self._glide(self._away_pos, away_t, dt)
        ball_k = min(1.0, dt * (7.0 if self._state == "open" else 4.0))
        self._ball = (self._ball[0] + (self._ball_target[0] - self._ball[0]) * ball_k,
                      self._ball[1] + (self._ball_target[1] - self._ball[1]) * ball_k)
        self._render_all()

        # Finished? Enable Continue once every event has been shown and
        # the final moment has settled.
        self._check_finished()

    def _skip_to_end(self) -> None:
        self._drain_incoming()
        while self._pending_events:
            self._apply_event(self._pending_events.pop(0))
        if self._spatial and self._snap_curr is not None:
            self._snap_prev = self._snap_curr
            self._apply_snapshot_frame()
            self._state = "open"
            if self._finished_result is not None:
                self.query_one("#ml-continue-btn", Button).disabled = False
                self._continue_ready = True
            self._render_all()
            return
        self._home_pos = [(float(x), float(y)) for x, y in
                          _base_positions(self.home_xi, self._home_formation,
                                          grid_w=self._grid_w, grid_h=self._grid_h)]
        self._away_pos = [(float(x), float(y)) for x, y in
                          _base_positions(self.away_xi, self._away_formation, mirror=True,
                                          grid_w=self._grid_w, grid_h=self._grid_h)]
        self._ball = (float(self._ball_target[0]), float(self._ball_target[1]))
        self._state = "open"
        if self._finished_result is not None:
            self.query_one("#ml-continue-btn", Button).disabled = False
            self._continue_ready = True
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
        elif bid == "ml-tactics-btn":
            self.app.push_screen(TacticsModal(self._current_tactics),
                                 self._after_tactics_modal)
        elif bid == "ml-continue-btn":
            if self._finished_result is not None or self._failed:
                self._dismiss(self._finished_result)

    def action_toggle_pause(self) -> None:
        self._paused = not self._paused

    def action_skip(self) -> None:
        self._skip_to_end()


def _nearest_option(options, current):
    """Option value closest to `current` (numeric) or exact match (str)."""
    if isinstance(current, str):
        return current if any(v == current for _l, v in options) else options[0][1]
    return min(options, key=lambda kv: abs(float(kv[1]) - float(current)))[1]


class TacticsModal(Screen):
    """In-match tactical changes, applied live to the simulation."""

    def __init__(self, current: TacticsConfig) -> None:
        super().__init__()
        self._current = current

    def _select(self, sid, options, current):
        return Select(options, value=_nearest_option(options, current),
                      allow_blank=False, id=sid)

    def compose(self) -> ComposeResult:
        c = self._current
        rows = [
            ("Mentality", self._select("tm-mentality",
                [("Very Defensive", -2.0), ("Defensive", -1.0), ("Balanced", 0.0),
                 ("Positive", 1.0), ("Attacking", 1.5), ("Very Attacking", 2.0)], c.mentality)),
            ("Tempo", self._select("tm-tempo",
                [("Slow", 0.7), ("Standard", 1.0), ("High", 1.3), ("Very Fast", 1.6)], c.tempo)),
            ("Pressing", self._select("tm-press",
                [("Low Block", 0.4), ("Mid Block", 1.0), ("High Press", 1.6),
                 ("Extreme Press", 2.0)], c.press)),
            ("Counter-Press", self._select("tm-counterpress",
                [("Off", 0.0), ("Standard", 1.0), ("Heavy", 2.0)], c.counter_press)),
            ("Defensive Line", self._select("tm-line",
                [("Drop Deep", -3.0), ("Low", -1.5), ("Standard", 0.0),
                 ("High", 1.5), ("Push Up", 3.0)], c.line)),
            ("Team Width", self._select("tm-width",
                [("Narrow", 0.8), ("Standard", 1.0), ("Wide", 1.25)], c.width)),
            ("Passing Directness", self._select("tm-direct",
                [("Shorter Passing", 0.4), ("Standard", 1.0), ("More Direct", 1.6),
                 ("Much More Direct", 2.0)], c.directness)),
            ("Transition", self._select("tm-transition",
                [("Hold Shape", "hold_shape"), ("Balanced", "balanced"),
                 ("Counter", "counter")], c.transition)),
            ("Focus Play", self._select("tm-focus",
                [("Both Wings", "both"), ("Left", "left"), ("Right", "right"),
                 ("Through Middle", "middle")], c.focus_wing)),
            ("Force Opposition", self._select("tm-force",
                [("No Preference", "none"), ("Inside", "inside"),
                 ("Outside", "outside")], c.force_side)),
            ("Crossing", self._select("tm-cross",
                [("Cross Less", 0.6), ("Standard", 1.0), ("Cross More Often", 1.6)], c.cross_freq)),
            ("Shooting", self._select("tm-shoot",
                [("Shoot Less", 0.7), ("Standard", 1.0), ("Shoot on Sight", 1.4)], c.shoot_bias)),
            ("Tackling", self._select("tm-tackle",
                [("Stay on Feet", 0.6), ("Standard", 1.0), ("Get Stuck In", 1.5)], c.tackle_aggro)),
        ]
        yield Vertical(
            Static("⚙ Tactical Changes — applied live to the match", classes="stat-banner"),
            *[row[1] for row in rows],
            Horizontal(
                Button("Apply", variant="success", id="tm-apply"),
                Button("Cancel", id="tm-cancel"),
            ),
            classes="panel",
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "tm-cancel":
            self.dismiss(None)
            return
        if event.button.id != "tm-apply":
            return

        def val(sid):
            return self.query_one(f"#{sid}", Select).value

        config = TacticsConfig(
            mentality=float(val("tm-mentality")), tempo=float(val("tm-tempo")),
            press=float(val("tm-press")), counter_press=float(val("tm-counterpress")),
            line=float(val("tm-line")), width=float(val("tm-width")),
            directness=float(val("tm-direct")), transition=str(val("tm-transition")),
            focus_wing=str(val("tm-focus")), force_side=str(val("tm-force")),
            cross_freq=float(val("tm-cross")), shoot_bias=float(val("tm-shoot")),
            tackle_aggro=float(val("tm-tackle")),
            buildup=self._current.buildup,
            mark_player_idx=self._current.mark_player_idx,
        )
        self.dismiss(config)
