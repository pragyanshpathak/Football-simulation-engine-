"""Multiplayer Auction setup screen (Phase 5).

Collects settings (format, budget, squad size, closing wait, positional
minimums) and 2-8 manager rows (name, club, colour, human/AI, AI
personality + difficulty), then starts a local auction game.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Input, Label, Select, Static

from auction.engine import AuctionEngine
from auction.models import FORMAT_FREE, FORMAT_TURN, AuctionSettings

COLOURS = ["red", "orange", "yellow", "green", "cyan", "blue", "magenta", "white"]
PERSONALITY_OPTIONS = [
    ("Tactical Manager", "tactical"),
    ("Aggressive Investor", "aggressive"),
    ("Bargain Hunter", "bargain_hunter"),
    ("Youth Specialist", "youth_specialist"),
    ("Opportunist", "opportunist"),
]
DIFFICULTY_OPTIONS = [("Easy", "0.6"), ("Normal", "1.0"), ("Hard", "1.4")]
DEFAULT_NAMES = ["Alex", "Riley", "Jordan", "Sam", "Taylor", "Casey", "Morgan", "Jamie"]
DEFAULT_CLUBS = ["FC Alpha", "Real Rovers", "Harbour SC", "Kings FC",
                 "Metro United", "North Athletic", "City Stars", "Royal FC"]


def _manager_row(index: int) -> Horizontal:
    n = index + 1
    kind = "human" if index == 0 else "ai"
    personality = "tactical" if index == 0 else ["aggressive", "bargain_hunter", "youth_specialist",
                                                 "tactical", "opportunist"][(index - 1) % 5]
    return Horizontal(
        Input(DEFAULT_NAMES[index], placeholder="Manager name", id=f"au-name-{n}",
              classes="au-in-name"),
        Input(DEFAULT_CLUBS[index], placeholder="Club name", id=f"au-club-{n}",
              classes="au-in-club"),
        Select([(c, c) for c in COLOURS], value=COLOURS[index % len(COLOURS)],
               id=f"au-colour-{n}", allow_blank=False, classes="au-sel-colour"),
        Select([("Human", "human"), ("AI Manager", "ai")], value=kind,
               id=f"au-kind-{n}", allow_blank=False, classes="au-sel-kind"),
        Select(PERSONALITY_OPTIONS, value=personality, id=f"au-personality-{n}",
               allow_blank=False, classes="au-sel-personality"),
        Select(DIFFICULTY_OPTIONS, value="1.0", id=f"au-difficulty-{n}", allow_blank=False,
               classes="au-sel-difficulty"),
        id=f"au-row-{n}",
        classes="au-manager-row",
    )


class AuctionSetupScreen(Screen):
    """Configure and start a local multiplayer auction."""

    BINDINGS = [("escape", "go_back", "Back")]

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with VerticalScroll():
            with Vertical(classes="panel"):
                yield Label("MULTIPLAYER AUCTION — SETUP", classes="panel-title")
                yield Label("Auction style:")
                yield Select(
                    [("Free bidding (real auction, 60s closing countdown)", FORMAT_FREE),
                     ("Turn by turn (bid / pass / withdraw in rotation)", FORMAT_TURN)],
                    value=FORMAT_FREE, id="au-format", allow_blank=False)
                with Horizontal(classes="toolbar"):
                    yield Label("Budget per manager (€M):")
                    yield Input("250", id="au-budget", classes="au-setting-input")
                    yield Label("Squad size:")
                    yield Input("18", id="au-squad-size", classes="au-setting-input-sm")
                    yield Label("Closing wait (seconds):")
                    yield Input("60", id="au-closing-wait", classes="au-setting-input-sm")
                    yield Label("Minimum OVR shown:")
                    yield Input("80", id="au-min-rating", classes="au-setting-input-sm")
                with Horizontal(classes="toolbar"):
                    yield Label("Minimum GK:")
                    yield Input("2", id="au-min-gk", classes="au-setting-input-sm")
                    yield Label("DEF:")
                    yield Input("6", id="au-min-def", classes="au-setting-input-sm")
                    yield Label("MID:")
                    yield Input("6", id="au-min-mid", classes="au-setting-input-sm")
                    yield Label("FWD:")
                    yield Input("4", id="au-min-fwd", classes="au-setting-input-sm")
                yield Label("Managers (2–8):")
                yield Select([(str(i), str(i)) for i in range(2, 9)], value="4",
                             id="au-count", allow_blank=False)
                yield Static("", id="au-error", classes="error-text")
            with Vertical(classes="panel", id="au-managers-panel"):
                yield Label("MANAGERS — name / club / colour / human or AI / AI personality / difficulty",
                            classes="panel-title")
                # All 8 rows are composed up front (dynamic mount() of Select
                # widgets is not reliable in Textual); count shows/hides rows.
                yield from (_manager_row(i) for i in range(8))
            with Horizontal(classes="toolbar"):
                yield Button("Start Auction", variant="success", id="au-start-btn")
                yield Button("Online / LAN Auction", id="au-online-btn")
                yield Button("Load Saved Auction", id="au-load-btn")
                yield Button("Back", id="au-back-btn")
        yield Footer()

    def on_mount(self) -> None:
        self._apply_count(4)

    def _apply_count(self, count: int) -> None:
        for i in range(1, 9):
            row = self.query_one(f"#au-row-{i}", Horizontal)
            row.styles.display = "block" if i <= count else "none"

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "au-count":
            self._apply_count(int(event.value))

    def _error(self, message: str) -> None:
        self.query_one("#au-error", Static).update(f"⚠ {message}")

    def _int_input(self, widget_id: str, label: str) -> int:
        raw = str(self.query_one(widget_id, Input).value or "").strip()
        try:
            value = int(raw)
        except ValueError:
            raise ValueError(f"{label} must be a whole number (got {raw!r})") from None
        return value

    def action_go_back(self) -> None:
        self.app.pop_screen()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "au-back-btn":
            self.app.pop_screen()
            return
        if event.button.id == "au-load-btn":
            from tui.auction_room import AuctionLoadScreen

            self.app.push_screen(AuctionLoadScreen())
            return
        if event.button.id == "au-online-btn":
            from tui.auction_online import AuctionOnlineMenuScreen

            self.app.push_screen(AuctionOnlineMenuScreen())
            return
        if event.button.id != "au-start-btn":
            return

        count = int(self.query_one("#au-count", Select).value)
        specs = []
        try:
            for i in range(count):
                n = i + 1
                kind = str(self.query_one(f"#au-kind-{n}", Select).value)
                specs.append({
                    "manager_id": f"m{n}",
                    "name": str(self.query_one(f"#au-name-{n}", Input).value or "").strip()
                            or DEFAULT_NAMES[i],
                    "club_name": str(self.query_one(f"#au-club-{n}", Input).value or "").strip()
                                 or DEFAULT_CLUBS[i],
                    "colour": str(self.query_one(f"#au-colour-{n}", Select).value),
                    "kind": kind,
                    "personality": str(self.query_one(f"#au-personality-{n}", Select).value)
                                   if kind == "ai" else None,
                    "difficulty": float(self.query_one(f"#au-difficulty-{n}", Select).value),
                })
            if not any(s["kind"] == "human" for s in specs):
                self._error("At least one manager must be human on this computer.")
                return
            budget_m = float(str(self.query_one("#au-budget", Input).value or "").strip())
            settings = AuctionSettings(
                format=str(self.query_one("#au-format", Select).value),
                budget_per_manager_eur=int(round(budget_m * 1_000_000)),
                squad_size=self._int_input("#au-squad-size", "Squad size"),
                closing_wait_seconds=float(self._int_input("#au-closing-wait", "Closing wait")),
                min_goalkeepers=self._int_input("#au-min-gk", "Minimum GK"),
                min_defenders=self._int_input("#au-min-def", "Minimum DEF"),
                min_midfielders=self._int_input("#au-min-mid", "Minimum MID"),
                min_forwards=self._int_input("#au-min-fwd", "Minimum FWD"),
                min_nomination_rating=self._int_input("#au-min-rating", "Minimum OVR shown"),
            )
            engine = AuctionEngine.create(settings, specs)
        except (ValueError, TypeError) as exc:
            self._error(str(exc))
            return

        from tui.auction_room import AuctionRoomScreen

        self.app.push_screen(AuctionRoomScreen(engine))
