"""Textual screens for Quick Match and Player Career Mode."""

from __future__ import annotations

import random
from typing import Any

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    RichLog,
    Select,
    Static,
    TabbedContent,
    TabPane,
)

import football as fb
from tui import helpers


class QuickMatchScreen(Screen):
    """Head-to-head quick showdown screen."""

    BINDINGS = [("escape", "go_back", "Back"), ("r", "play_match", "Rematch")]

    def __init__(self) -> None:
        super().__init__()
        self.p1 = fb.Player("Player 1")
        self.p2 = fb.Player("Player 2")

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Vertical(classes="panel"):
            yield Label("HEAD-TO-HEAD QUICK MATCH", classes="panel-title")
            with Horizontal(classes="row"):
                with Vertical(classes="col"):
                    yield Label("Player 1 Name:")
                    yield Input(value="Player 1", id="qm-p1-name")
                with Vertical(classes="col"):
                    yield Label("Player 2 Name:")
                    yield Input(value="Player 2", id="qm-p2-name")
            with Horizontal(classes="toolbar"):
                yield Button("Play Showdown", variant="success", id="qm-play")
                yield Button("New Random Players", variant="primary", id="qm-reroll")
                yield Button("Back to Menu", variant="default", id="qm-back")
        yield Static("", id="qm-result", classes="stat-banner")
        yield RichLog(id="qm-log", markup=True)
        yield Footer()

    def on_mount(self) -> None:
        self._run_showdown()

    def _run_showdown(self) -> None:
        n1 = self.query_one("#qm-p1-name", Input).value.strip() or "Player 1"
        n2 = self.query_one("#qm-p2-name", Input).value.strip() or "Player 2"
        self.p1.name = n1
        self.p2.name = n2
        res = helpers.run_head_to_head_nonblocking(self.p1, self.p2)
        banner = (
            f"[bold cyan]{self.p1.name}[/] ({self.p1.club}, Skill {self.p1.skill})  "
            f"[bold yellow]{res['p1_goals']} - {res['p2_goals']}[/]  "
            f"[bold cyan]{self.p2.name}[/] ({self.p2.club}, Skill {self.p2.skill})\n"
            f"Assists: {res['p1_assists']} vs {res['p2_assists']}  |  "
            f"[bold green]{res['verdict']}[/]"
        )
        self.query_one("#qm-result", Static).update(banner)
        log = self.query_one("#qm-log", RichLog)
        log.write(
            f"[bold]{self.p1.name}[/] {res['p1_goals']}G/{res['p1_assists']}A vs "
            f"[bold]{self.p2.name}[/] {res['p2_goals']}G/{res['p2_assists']}A -> {res['verdict']}"
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "qm-play":
            self._run_showdown()
        elif event.button.id == "qm-reroll":
            n1 = self.query_one("#qm-p1-name", Input).value.strip() or "Player 1"
            n2 = self.query_one("#qm-p2-name", Input).value.strip() or "Player 2"
            self.p1 = fb.Player(n1)
            self.p2 = fb.Player(n2)
            self._run_showdown()
        elif event.button.id == "qm-back":
            self.action_go_back()

    def action_play_match(self) -> None:
        self._run_showdown()

    def action_go_back(self) -> None:
        self.app.pop_screen()


class PlayerCareerSetupScreen(Screen):
    """Create or load a Player Career Mode save."""

    BINDINGS = [("escape", "go_back", "Back")]

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with TabbedContent():
            with TabPane("New Player Career", id="pc-new-tab"):
                with VerticalScroll():
                    with Vertical(classes="panel"):
                        yield Label("START NEW PLAYER CAREER", classes="panel-title")
                        yield Label("Player 1 Name:")
                        yield Input(value="Alex", id="pc-p1-name")
                        yield Label("Player 2 Name:")
                        yield Input(value="Marco", id="pc-p2-name")
                        yield Label("Career Length (seasons):")
                        yield Input(value="20", id="pc-seasons")
                        yield Label("Save File Name:")
                        yield Input(value="player_career.json", id="pc-save-name")
                        yield Static("", id="pc-new-error", classes="error-text")
                        with Horizontal(classes="toolbar"):
                            yield Button("Start Career", variant="success", id="pc-start-btn")
                            yield Button("Back", id="pc-back-btn")
            with TabPane("Load Saved Career", id="pc-load-tab"):
                with Vertical(classes="panel"):
                    yield Label("SELECT A SAVED PLAYER CAREER", classes="panel-title")
                    yield DataTable(id="pc-saves-table")
                    yield Static("", id="pc-load-status", classes="error-text")
                    with Horizontal(classes="toolbar"):
                        yield Button("Load Selected", variant="primary", id="pc-load-btn")
                        yield Button("Refresh", id="pc-refresh-btn")
                        yield Button("Back", id="pc-load-back-btn")
        yield Footer()

    def on_mount(self) -> None:
        self._refresh_saves()

    def _refresh_saves(self) -> None:
        table = self.query_one("#pc-saves-table", DataTable)
        table.clear(columns=True)
        table.cursor_type = "row"
        table.add_columns("File", "Player 1", "Age", "Player 2", "Age", "Saved On")
        self._saves = helpers.list_player_saves()
        for item in self._saves:
            table.add_row(
                item["filename"],
                str(item["p1"]),
                str(item["age1"]),
                str(item["p2"]),
                str(item["age2"]),
                str(item["saved_on"]),
                key=item["filename"],
            )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        if bid in ("pc-back-btn", "pc-load-back-btn"):
            self.action_go_back()
        elif bid == "pc-refresh-btn":
            self._refresh_saves()
        elif bid == "pc-start-btn":
            n1 = self.query_one("#pc-p1-name", Input).value.strip()
            n2 = self.query_one("#pc-p2-name", Input).value.strip()
            raw_seasons = self.query_one("#pc-seasons", Input).value.strip()
            save_name = self.query_one("#pc-save-name", Input).value.strip() or "player_career.json"
            err = self.query_one("#pc-new-error", Static)
            if not n1 or not n2:
                err.update("Both player names are required.")
                return
            try:
                seasons = max(1, min(30, int(raw_seasons)))
            except ValueError:
                err.update("Seasons must be a valid integer (1-30).")
                return
            p1 = fb.Player(n1)
            p2 = fb.Player(n2)
            saved_file = helpers.save_player_career(p1, p2, [], [], save_name)
            self.app.push_screen(PlayerCareerScreen(p1, p2, [], [], saved_file, seasons))
        elif bid == "pc-load-btn":
            table = self.query_one("#pc-saves-table", DataTable)
            status = self.query_one("#pc-load-status", Static)
            if not self._saves:
                status.update("No saved player career files found in current directory.")
                return
            row_idx = table.cursor_row
            if row_idx < 0 or row_idx >= len(self._saves):
                status.update("Please select a save row first.")
                return
            fname = self._saves[row_idx]["filename"]
            try:
                p1, p2, log1, log2, loaded_name = helpers.load_player_career(fname)
            except Exception as exc:
                status.update(f"Failed to load {fname}: {exc}")
                return
            self.app.push_screen(PlayerCareerScreen(p1, p2, log1, log2, loaded_name, 20))

    def action_go_back(self) -> None:
        self.app.pop_screen()


class TransferDecisionModal(ModalScreen[bool]):
    """Ask the user whether to accept a transfer offer."""

    def __init__(self, player_name: str, current_club: str, offer_club: str) -> None:
        super().__init__()
        self.player_name = player_name
        self.current_club = current_club
        self.offer_club = offer_club

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-overlay"):
            with Vertical(classes="modal-dialog"):
                yield Label("TRANSFER OFFER RECEIVED", classes="modal-title")
                yield Static(
                    f"[bold]{self.player_name}[/] (currently at [cyan]{self.current_club}[/]) "
                    f"received an offer from [bold yellow]{self.offer_club}[/]."
                )
                with Horizontal(classes="toolbar"):
                    yield Button("Accept Transfer", variant="success", id="td-accept")
                    yield Button("Stay at Club", variant="error", id="td-reject")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "td-accept")


class PlayerCareerScreen(Screen):
    """Interactive Player Career Mode dashboard."""

    BINDINGS = [("escape", "go_back", "Back"), ("n", "next_season", "Next Season")]

    def __init__(
        self,
        player1: fb.Player,
        player2: fb.Player,
        log1: list,
        log2: list,
        save_filename: str,
        season_limit: int = 20,
    ) -> None:
        super().__init__()
        self.p1 = player1
        self.p2 = player2
        self.log1 = log1
        self.log2 = log2
        self.save_filename = save_filename
        self.season_limit = season_limit
        self.ai_rivals = [
            fb.AIPlayer("Takumi Ishida"),
            fb.AIPlayer("Maximiliano Cruz"),
            fb.AIPlayer("Liam O'Brien"),
            fb.AIPlayer("Jean-Luc Mbaye"),
            fb.AIPlayer("Matteo Rossi"),
        ]

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Static("", id="pc-banner", classes="stat-banner")
        with Horizontal(classes="toolbar"):
            yield Select(
                [("P1: Technical", "1"), ("P1: Public Image", "2"), ("P1: Balanced", "3")],
                value="1",
                id="pc-train-1",
                allow_blank=False,
            )
            yield Select(
                [("P2: Technical", "1"), ("P2: Public Image", "2"), ("P2: Balanced", "3")],
                value="3",
                id="pc-train-2",
                allow_blank=False,
            )
            yield Button("Simulate Next Season", variant="success", id="pc-sim-season")
            yield Button("Head-to-Head Match", variant="primary", id="pc-h2h")
            yield Button("Save Game", variant="warning", id="pc-save")
            yield Button("Exit Career", id="pc-exit")
        with TabbedContent():
            with TabPane("Player Cards & Rivalry", id="pc-cards-tab"):
                with Horizontal(classes="row"):
                    yield Static("", id="pc-card-1", classes="panel col")
                    yield Static("", id="pc-card-2", classes="panel col")
                yield Static("", id="pc-rivalry", classes="panel")
            with TabPane("Season Feed", id="pc-feed-tab"):
                yield RichLog(id="pc-feed", markup=True)
            with TabPane("AI Rivals", id="pc-ai-tab"):
                yield DataTable(id="pc-ai-table")
            with TabPane("Trophies & History", id="pc-hist-tab"):
                yield RichLog(id="pc-history-log", markup=True)
        yield Footer()

    def on_mount(self) -> None:
        self._refresh_ui()
        self.query_one("#pc-feed", RichLog).write(
            f"[bold green]Career initialized[/] — Save file: [cyan]{self.save_filename}[/]"
        )

    def _format_card(self, p: fb.Player) -> str:
        ovr = helpers.player_overall(p)
        trophies_str = ", ".join(p.trophy_cabinet[-4:]) if p.trophy_cabinet else "None yet"
        return (
            f"[bold yellow]{p.name}[/] ({p.position})  |  [bold green]OVR {ovr}[/]\n"
            f"Age: {p.age}  |  Nation: {p.nation}  |  Club: [cyan]{p.club}[/]\n"
            f"Matches: {p.matches}  |  Goals: [bold]{p.goals}[/]  |  Assists: [bold]{p.assists}[/]\n"
            f"Skill: {p.skill}  |  Fame: {p.fame}  |  PAC {p.pace}  DRI {p.dribbling}  SHO {p.shooting}  PAS {p.passing}  DEF {p.defense}\n"
            f"Recent Trophies: {trophies_str}"
        )

    def _refresh_ui(self) -> None:
        season_num = max(1, self.p1.age - 15)
        self.query_one("#pc-banner", Static).update(
            f"[bold green]PLAYER CAREER MODE[/]  |  Season {season_num}/{self.season_limit}  |  "
            f"Save: [cyan]{self.save_filename}[/]"
        )
        self.query_one("#pc-card-1", Static).update(self._format_card(self.p1))
        self.query_one("#pc-card-2", Static).update(self._format_card(self.p2))

        o1 = (self.p1.skill + self.p1.fame + self.p1.goals + self.p1.assists) // 4
        o2 = (self.p2.skill + self.p2.fame + self.p2.goals + self.p2.assists) // 4
        leader = self.p1.name if o1 > o2 else (self.p2.name if o2 > o1 else "Tied")
        self.query_one("#pc-rivalry", Static).update(
            f"[bold yellow]Rivalry Comparison:[/] {self.p1.name} Score [bold]{o1}[/] vs "
            f"{self.p2.name} Score [bold]{o2}[/]  ->  Leader: [bold green]{leader}[/]"
        )

        ai_table = self.query_one("#pc-ai-table", DataTable)
        ai_table.clear(columns=True)
        ai_table.add_columns("Rival", "Age", "Club", "Skill", "Fame", "Goals", "Assists", "Trophies")
        for ai in self.ai_rivals:
            ai_table.add_row(
                ai.name,
                str(ai.age),
                ai.club,
                str(ai.skill),
                str(ai.fame),
                str(ai.goals),
                str(ai.assists),
                ", ".join(ai.trophies) if ai.trophies else "-",
            )

        hist = self.query_one("#pc-history-log", RichLog)
        hist.clear()
        for entry in self.log1[-10:]:
            hist.write(
                f"[cyan]{self.p1.name}[/] Age {entry['age']}: {entry['goals']}G {entry['assists']}A | "
                f"Skill {entry['skill']} | Fame {entry['fame']} | {entry['club']}"
            )
        for entry in self.log2[-10:]:
            hist.write(
                f"[magenta]{self.p2.name}[/] Age {entry['age']}: {entry['goals']}G {entry['assists']}A | "
                f"Skill {entry['skill']} | Fame {entry['fame']} | {entry['club']}"
            )

    def _simulate_season(self) -> None:
        feed = self.query_one("#pc-feed", RichLog)
        if self.p1.age - 15 >= self.season_limit or self.p2.age - 15 >= self.season_limit:
            feed.write("[bold yellow]Career season limit reached! You can review stats or exit.[/]")
            return

        t1 = str(self.query_one("#pc-train-1", Select).value or "1")
        t2 = str(self.query_one("#pc-train-2", Select).value or "3")

        res1 = helpers.simulate_player_season_step(
            self.p1,
            t1,
            accept_transfer_fn=lambda p, club: p.skill >= 55 and random.random() < 0.5,
        )
        res2 = helpers.simulate_player_season_step(
            self.p2,
            t2,
            accept_transfer_fn=lambda p, club: p.skill >= 55 and random.random() < 0.5,
        )

        for line in res1["events"]:
            feed.write(line)
        for line in res2["events"]:
            feed.write(line)

        for ai in self.ai_rivals:
            ai.simulate_season()

        self.log1.append({
            "age": self.p1.age,
            "goals": self.p1.goals,
            "assists": self.p1.assists,
            "skill": self.p1.skill,
            "fame": self.p1.fame,
            "club": self.p1.club,
        })
        self.log2.append({
            "age": self.p2.age,
            "goals": self.p2.goals,
            "assists": self.p2.assists,
            "skill": self.p2.skill,
            "fame": self.p2.fame,
            "club": self.p2.club,
        })
        helpers.save_player_career(self.p1, self.p2, self.log1, self.log2, self.save_filename)
        feed.write("[green]Season complete & auto-saved.[/]")
        self._refresh_ui()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        if bid == "pc-sim-season":
            self._simulate_season()
        elif bid == "pc-h2h":
            res = helpers.run_head_to_head_nonblocking(self.p1, self.p2)
            self.query_one("#pc-feed", RichLog).write(
                f"[bold cyan]Head-to-Head:[/] {self.p1.name} {res['p1_goals']}-{res['p2_goals']} "
                f"{self.p2.name} ({res['verdict']})"
            )
            self._refresh_ui()
        elif bid == "pc-save":
            helpers.save_player_career(self.p1, self.p2, self.log1, self.log2, self.save_filename)
            self.notify(f"Saved to {self.save_filename}", severity="information")
        elif bid == "pc-exit":
            self.action_go_back()

    def action_next_season(self) -> None:
        self._simulate_season()

    def action_go_back(self) -> None:
        self.app.pop_screen()
