"""Tournament hub screen (Phase 8): create a tournament, pick your XI
manually per formation slot, play/simulate fixtures with the existing
match engine, and follow tables and top scorers.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, DataTable, Footer, Header, Label, Select, Static

from auction.engine import AuctionEngine
from auction.tournament import (
    FORMAT_GROUPS,
    FORMAT_KNOCKOUT,
    FORMAT_LEAGUE,
    Tournament,
    TournamentError,
    TournamentSettings,
    eligibility_problems,
    select_best_xi,
)
from tui.pitch_view import FORMATIONS, formation_slots, render_pitch_text


class AuctionTournamentScreen(Screen):
    BINDINGS = [("escape", "go_back", "Back")]

    def __init__(self, engine: AuctionEngine) -> None:
        super().__init__()
        self.engine = engine
        self._fixture_rows: list[str] = []

    # -- compose -----------------------------------------------------------

    def compose(self) -> ComposeResult:
        e = self.engine
        yield Header(show_clock=True)
        with VerticalScroll():
            with Vertical(classes="panel", id="at-setup-panel"):
                yield Label("CREATE TOURNAMENT", classes="panel-title")
                yield Select(
                    [("League (double round robin)", FORMAT_LEAGUE),
                     ("Knockout", FORMAT_KNOCKOUT),
                     ("Groups + Knockout", FORMAT_GROUPS)],
                    value=FORMAT_LEAGUE, id="at-format-select", allow_blank=False)
                yield Select(
                    [("Double round robin (home & away)", "double"),
                     ("Single round robin", "single")],
                    value="double", id="at-rr-select", allow_blank=False)
                yield Static("", id="at-eligibility", classes="auction-info")
                yield Button("Create Tournament", variant="success", id="at-create-btn")

            with Vertical(classes="panel"):
                yield Label("TOURNAMENT HUB", classes="panel-title")
                yield Static("No tournament yet.", id="at-info", classes="stat-banner")

            with Vertical(classes="panel", id="at-xi-panel"):
                yield Label("STARTING XI — pick your team manually", classes="panel-title")
                with Horizontal(classes="toolbar"):
                    yield Select(
                        [(f"{m.name} ({m.club_name})", m.manager_id) for m in e.managers],
                        id="at-manager-select", allow_blank=False)
                    yield Select([(f, f) for f in FORMATIONS], value="4-3-3",
                                 id="at-formation-select", allow_blank=False)
                for i in range(11):
                    with Horizontal(id=f"at-xi-row-{i}", classes="toolbar"):
                        yield Label(f"Slot {i + 1}:", id=f"at-slot-label-{i}")
                        yield Select([], id=f"at-xi-{i}", allow_blank=True)
                with Horizontal(classes="toolbar"):
                    yield Button("Save My XI", variant="success", id="at-save-xi-btn")
                yield Static("", id="at-pitch")

            with Vertical(classes="panel"):
                yield Label("FIXTURES", classes="panel-title")
                yield DataTable(id="at-fixtures-table")
                with Horizontal(classes="toolbar"):
                    yield Button("Play Selected (Quick Sim)", variant="success", id="at-play-btn")
                    yield Button("Play Selected (Detailed)", id="at-play-detailed-btn")
                    yield Button("Simulate All Remaining", id="at-sim-all-btn")

            with Vertical(classes="panel"):
                yield Label("LEAGUE TABLE", classes="panel-title")
                yield Select([("League", "League")], value="League",
                             id="at-group-select", allow_blank=False)
                yield Static("", id="at-table-note", classes="auction-info")
                yield DataTable(id="at-standings-table")

            with Vertical(classes="panel"):
                yield Label("TOP SCORERS", classes="panel-title")
                yield DataTable(id="at-scorers-table")

            with Horizontal(classes="toolbar"):
                yield Button("Back to Auction", id="at-back-btn")
        yield Footer()

    def on_mount(self) -> None:
        for table_id, columns in (
            ("#at-fixtures-table", ("ID", "Stage", "Match", "Result", "Status")),
            ("#at-standings-table", ("#", "Team", "P", "W", "D", "L", "GF", "GA", "GD", "Pts")),
            ("#at-scorers-table", ("Player", "Team", "Goals", "Assists")),
        ):
            self.query_one(table_id, DataTable).add_columns(*columns)
        self._refresh_all()

    # -- helpers ---------------------------------------------------------------

    def _tournament(self) -> Tournament | None:
        return getattr(self.engine, "tournament", None)

    def _club_label(self, manager_id: str) -> str:
        mgr = self.engine.manager(manager_id)
        return f"{mgr.club_name} ({mgr.name})"

    def _refresh_eligibility(self) -> None:
        static = self.query_one("#at-eligibility", Static)
        if self._tournament() is not None:
            static.update("Tournament created — see hub below.")
            return
        problems = eligibility_problems(
            self.engine, [m.manager_id for m in self.engine.managers])
        if problems:
            static.update("Squads not ready yet:\n" + "\n".join(f"• {p}" for p in problems))
        else:
            static.update("All squads complete ✔ — ready to create the tournament.")

    def _refresh_xi_picker(self) -> None:
        t = self._tournament()
        manager_sel = self.query_one("#at-manager-select", Select)
        formation = str(self.query_one("#at-formation-select", Select).value or "4-3-3")
        current_id = str(manager_sel.value or "")
        if t is not None and current_id not in t.states:
            current_id = t.participant_ids[0]
            manager_sel.value = current_id
        mgr = self.engine.manager(current_id) if current_id else None
        if mgr is None:
            return
        slots = formation_slots(formation)[:11]
        state = t.states.get(current_id) if t else None
        if state is not None and state.formation == formation:
            chosen = list(state.starting_xi)
        else:
            chosen = select_best_xi(mgr.squad, formation)["starting_xi"]
        visible = min(len(slots), len(mgr.squad))
        options = [(f"{p.name} • {p.rating} {p.position}", p.player_id) for p in mgr.squad]
        for i in range(11):
            row = self.query_one(f"#at-xi-row-{i}", Horizontal)
            if i < visible:
                row.styles.display = "block"
                self.query_one(f"#at-slot-label-{i}", Label).update(f"{slots[i]}:")
                sel = self.query_one(f"#at-xi-{i}", Select)
                sel.set_options(options)
                if i < len(chosen):
                    sel.value = chosen[i]
            else:
                row.styles.display = "none"
        # Pitch preview from the current picker values.
        preview = []
        by_id = {p.player_id: p for p in mgr.squad}
        for i in range(visible):
            value = str(self.query_one(f"#at-xi-{i}", Select).value or "")
            player = by_id.get(value)
            if player is not None:
                preview.append({"name": player.name, "rating": player.rating,
                                "is_starting": True, "formation_position": slots[i]})
        self.query_one("#at-pitch", Static).update(render_pitch_text(preview, formation))

    def _refresh_tables(self) -> None:
        t = self._tournament()
        fixtures_table = self.query_one("#at-fixtures-table", DataTable)
        fixtures_table.clear()
        self._fixture_rows = []
        standings_table = self.query_one("#at-standings-table", DataTable)
        standings_table.clear()
        scorers_table = self.query_one("#at-scorers-table", DataTable)
        scorers_table.clear()
        info = self.query_one("#at-info", Static)
        if t is None:
            info.update("No tournament yet — create one above when every squad is complete.")
            return

        for f in t.fixtures:
            self._fixture_rows.append(f.fixture_id)
            result = f"{f.home_goals}-{f.away_goals}" if f.status == "played" else "vs"
            fixtures_table.add_row(
                f.fixture_id, f.stage,
                f"{self._club_label(f.home_id)} vs {self._club_label(f.away_id)}",
                result, f.status)

        group_sel = self.query_one("#at-group-select", Select)
        if t.settings.format == FORMAT_GROUPS:
            letters = sorted({f.group for f in t.fixtures if f.group})
            options = [("All Groups", "")] + [(f"Group {x}", x) for x in letters]
            group_sel.set_options(options)
            selected_group = str(group_sel.value or "") or None
            note = ("Knockout stage follows the group tables." if t._ko_started
                    else "Top 2 from each group reach the knockout stage.")
        elif t.settings.format == FORMAT_LEAGUE:
            group_sel.set_options([("League", "League")])
            selected_group = None
            note = "Double round robin — win = 3 pts, draw = 1 pt." if t.settings.double_round_robin \
                else "Single round robin — win = 3 pts, draw = 1 pt."
        else:
            group_sel.set_options([("Knockout", "")])
            selected_group = None
            note = "Knockout matches: drawn games are settled after extra time/penalties."
        self.query_one("#at-table-note", Static).update(note)

        if t.settings.format != FORMAT_KNOCKOUT:
            for row in t.standings(group=selected_group):
                standings_table.add_row(
                    str(row["pos"]), f"{row['club_name']} ({row['name']})",
                    str(row["P"]), str(row["W"]), str(row["D"]), str(row["L"]),
                    str(row["GF"]), str(row["GA"]), str(row["GD"]), str(row["Pts"]))
        for s in t.top_scorers(10):
            scorers_table.add_row(s["player_name"], self._club_label(s["team_id"]),
                                  str(s["goals"]), str(s["assists"]))

        if t.champion_id:
            champ = self.engine.manager(t.champion_id)
            info.update(f"🏆 Champion: {champ.club_name} ({champ.name}) — tournament complete!")
        else:
            played = sum(1 for f in t.fixtures if f.status == "played")
            info.update(f"{t.settings.format.replace('_', ' ').title()} — "
                        f"{played}/{len(t.fixtures)} matches played.")

    def _refresh_all(self) -> None:
        setup_panel = self.query_one("#at-setup-panel", Vertical)
        setup_panel.styles.display = "none" if self._tournament() is not None else "block"
        self._refresh_eligibility()
        self._refresh_xi_picker()
        self._refresh_tables()

    def _selected_fixture(self):
        t = self._tournament()
        if t is None:
            self.notify("Create a tournament first.", severity="warning")
            return None
        row = self.query_one("#at-fixtures-table", DataTable).cursor_row
        if row is None or not (0 <= row < len(self._fixture_rows)):
            self.notify("Select a fixture row first.", severity="warning")
            return None
        return t.fixtures[[f.fixture_id for f in t.fixtures].index(self._fixture_rows[row])]

    # -- actions -----------------------------------------------------------------

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id in ("at-manager-select", "at-formation-select"):
            self._refresh_xi_picker()
        elif event.select.id == "at-group-select":
            self._refresh_tables()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        try:
            if bid == "at-back-btn":
                self.app.pop_screen()
                return
            if bid == "at-create-btn":
                settings = TournamentSettings(
                    format=str(self.query_one("#at-format-select", Select).value),
                    double_round_robin=str(
                        self.query_one("#at-rr-select", Select).value) == "double")
                Tournament.create(self.engine, settings)
                self.notify("Tournament created — good luck!")
                self._refresh_all()
                return
            if bid == "at-save-xi-btn":
                t = self._tournament()
                if t is None:
                    raise TournamentError("Create a tournament first, then pick your XI.")
                manager_id = str(self.query_one("#at-manager-select", Select).value)
                formation = str(self.query_one("#at-formation-select", Select).value)
                mgr = self.engine.manager(manager_id)
                slots = formation_slots(formation)[:11]
                visible = min(len(slots), len(mgr.squad))
                xi = [str(self.query_one(f"#at-xi-{i}", Select).value or "")
                      for i in range(visible)]
                t.set_starting_xi(manager_id, formation, xi)
                self.notify(f"XI saved for {mgr.name} in {formation}.")
                self._refresh_xi_picker()
                return
            if bid == "at-play-btn" or bid == "at-play-detailed-btn":
                fixture = self._selected_fixture()
                if fixture is None:
                    return
                played = self._tournament().play_fixture(
                    fixture.fixture_id, detailed=(bid == "at-play-detailed-btn"))
                self.notify(f"{self._club_label(played.home_id)} {played.home_goals}-"
                            f"{played.away_goals} {self._club_label(played.away_id)}")
                self._refresh_all()
                return
            if bid == "at-sim-all-btn":
                t = self._tournament()
                if t is None:
                    raise TournamentError("Create a tournament first.")
                played = t.sim_all_remaining()
                self.notify(f"Simulated {played} remaining match(es).")
                self._refresh_all()
                return
        except TournamentError as exc:
            self.notify(str(exc), severity="error")
            self._refresh_all()

    def action_go_back(self) -> None:
        self.app.pop_screen()
