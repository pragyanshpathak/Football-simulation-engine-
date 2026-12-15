"""Textual screens for Manager Career Mode 3.0."""

from __future__ import annotations

import asyncio
import datetime as dt
import queue
import random
from typing import Any

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.worker import Worker, WorkerState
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

import manager_mode_career_3 as mm
from match_engine import find_squad, predict_match, resolve_starting_xi
from stadium import stadiums as st
from tui import helpers, season_sim
from tui.match_live import MatchLiveScreen
from tui.pitch_view import FORMATIONS, formation_slots, render_pitch_text


DEFAULT_TRANSFER_FILTERS: dict[str, Any] = {
    "min_age": 16, "max_age": 40,
    "min_rating": 0, "max_rating": 99,
    "min_potential": 0, "max_potential": 99,
    "min_value_m": 0, "max_value_m": 200,
    "league": "any", "club": "", "nationality": "",
    "max_contract_years": 5,
    "sort_by": "rating_desc",
}


def _morale_cell(morale: int) -> str:
    """Color-coded morale string for the squad table (green / yellow / red)."""
    if morale >= 75:
        return f"🟢 {morale}"
    if morale >= 45:
        return f"🟡 {morale}"
    return f"🔴 {morale}"


class FocusSafeTabbedContent(TabbedContent):
    """TabbedContent that ignores focus events coming from hidden panes.

    Textual moves focus to the next focusable widget when the focused one is
    hidden. If that widget lives in a hidden TabPane, the stock TabbedContent
    switches back to that pane (``_on_tab_pane_focused`` sets ``active``),
    undoing a tab switch made by the user or the app.
    """

    def _on_tab_pane_focused(self, event: TabPane.Focused) -> None:
        event.stop()
        if event.tab_pane.display and event.tab_pane.id is not None:
            self.active = event.tab_pane.id


class ManagerSetupScreen(Screen):
    """Select country/league/club for a new career or load an existing save."""

    BINDINGS = [("escape", "go_back", "Back")]

    def __init__(self) -> None:
        super().__init__()
        self._saves: list[dict[str, Any]] = []

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with TabbedContent():
            with TabPane("New Manager Career", id="mm-new-tab"):
                with VerticalScroll():
                    with Vertical(classes="panel"):
                        yield Label("START NEW MANAGER CAREER 3.0", classes="panel-title")
                        yield Label("Country:")
                        yield Select([], id="mm-country")
                        yield Label("League:")
                        yield Select([], id="mm-league")
                        yield Label("Club:")
                        yield Select([], id="mm-club")
                        yield Static("", id="mm-club-preview", classes="stat-banner")
                        with Horizontal(classes="toolbar"):
                            yield Button("Start Career", variant="success", id="mm-start-btn")
                            yield Button("Back", id="mm-back-btn")
            with TabPane("Load Saved Career", id="mm-load-tab"):
                with Vertical(classes="panel"):
                    yield Label("SAVED CAREERS (~/Documents/FootballGameSaves)", classes="panel-title")
                    yield DataTable(id="mm-saves-table")
                    yield Static("", id="mm-load-status", classes="error-text")
                    with Horizontal(classes="toolbar"):
                        yield Button("Load Selected", variant="primary", id="mm-load-btn")
                        yield Button("Refresh", id="mm-refresh-btn")
                        yield Button("Back", id="mm-load-back-btn")
        yield Footer()

    def on_mount(self) -> None:
        helpers.reset_manager_world()
        countries = helpers.get_available_countries()
        country_sel = self.query_one("#mm-country", Select)
        country_sel.set_options([(c, c) for c in countries])
        if countries:
            default_country = "England" if "England" in countries else countries[0]
            country_sel.value = default_country
            self._populate_leagues(default_country)
        self._refresh_saves()

    def _populate_leagues(self, country: str) -> None:
        leagues = helpers.get_leagues_for_country(country)
        league_sel = self.query_one("#mm-league", Select)
        league_sel.set_options([(lg, lg) for lg in leagues])
        if leagues:
            league_sel.value = leagues[0]
            self._populate_clubs(leagues[0])

    def _populate_clubs(self, league: str) -> None:
        clubs = list(mm.real_squads.get(league, {}).keys())
        club_sel = self.query_one("#mm-club", Select)
        club_sel.set_options([(c, c) for c in clubs])
        if clubs:
            club_sel.value = clubs[0]
            self._update_club_preview(league, clubs[0])

    def _update_club_preview(self, league: str, club: str) -> None:
        squad = mm.real_squads.get(league, {}).get(club, [])
        avg_ovr = sum(p.get("rating", 65) for p in squad) / max(1, len(squad))
        budget = helpers.get_starting_budget(league, club)
        self.query_one("#mm-club-preview", Static).update(
            f"[bold cyan]{club}[/] ({league})\n"
            f"Squad Size: [bold]{len(squad)}[/]  |  Average OVR: [bold yellow]{avg_ovr:.1f}[/]  |  "
            f"Starting Budget: [bold green]${budget}M[/]"
        )

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.value is Select.BLANK or event.value is Select.NULL:
            return
        sid = event.select.id
        if sid == "mm-country":
            self._populate_leagues(str(event.value))
        elif sid == "mm-league":
            self._populate_clubs(str(event.value))
        elif sid == "mm-club":
            lg = self.query_one("#mm-league", Select).value
            if lg is Select.BLANK or lg is Select.NULL:
                return
            self._update_club_preview(str(lg), str(event.value))

    def _refresh_saves(self) -> None:
        table = self.query_one("#mm-saves-table", DataTable)
        table.clear(columns=True)
        table.cursor_type = "row"
        table.add_columns("File", "Club", "League", "Budget ($M)", "Timestamp", "Note")
        self._saves = helpers.list_manager_saves()
        for item in self._saves:
            table.add_row(
                item["filename"],
                str(item["club"]),
                str(item["league"]),
                str(item["budget"]),
                str(item["timestamp"]),
                str(item["note"]),
                key=item["filename"],
            )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        if bid in ("mm-back-btn", "mm-load-back-btn"):
            self.action_go_back()
        elif bid == "mm-refresh-btn":
            self._refresh_saves()
        elif bid == "mm-start-btn":
            lg = self.query_one("#mm-league", Select).value
            club = self.query_one("#mm-club", Select).value
            if lg is Select.BLANK or club is Select.BLANK:
                return
            career_data = helpers.create_new_manager_career(str(lg), str(club))
            self.app.push_screen(ManagerDashboardScreen(career_data))
        elif bid == "mm-load-btn":
            table = self.query_one("#mm-saves-table", DataTable)
            status = self.query_one("#mm-load-status", Static)
            if not self._saves:
                status.update("No saved career files found.")
                return
            idx = table.cursor_row
            if idx < 0 or idx >= len(self._saves):
                status.update("Select a save row first.")
                return
            fname = self._saves[idx]["filename"]
            try:
                career_data = helpers.load_manager_save_file(fname)
            except Exception as exc:
                status.update(f"Failed to load {fname}: {exc}")
                return
            self.app.push_screen(ManagerDashboardScreen(career_data))

    def action_go_back(self) -> None:
        self.app.pop_screen()


def _prob_bar(pct: float, width: int = 18) -> str:
    filled = int(round(pct * width))
    return "█" * filled + "░" * (width - filled)


class EditTeamModal(ModalScreen[dict[str, Any] | None]):
    """Manual starting-XI editor: pick any squad player for each formation
    slot (e.g. your star striker on the wing, your poacher in the middle),
    with a live pitch preview. Dismisses with
    {"formation": str, "xi": [[slot, player_name], ...]} or None."""

    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, squad: list[dict[str, Any]], formation: str = "4-3-3") -> None:
        super().__init__()
        self.squad = squad
        self.formation = formation
        self._options = [
            (f"{p['name']} • {p['rating']} {p['position']}", p["name"])
            for p in sorted(squad, key=lambda p: -p.get("rating", 0))
        ]

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-overlay"):
            with VerticalScroll(classes="modal-dialog", id="te-dialog"):
                yield Label("✏️ EDIT TEAM — Starting XI", classes="modal-title")
                yield Static(
                    "Pick any player for each slot — e.g. your best striker on the wing "
                    "and your poacher in the middle. Players you leave out start on the bench.",
                    classes="muted-text")
                with Horizontal(classes="toolbar"):
                    yield Label("Formation:")
                    yield Select([(f, f) for f in FORMATIONS], value=self.formation,
                                 id="te-formation", allow_blank=False)
                for i in range(11):
                    with Horizontal(id=f"te-row-{i}", classes="toolbar"):
                        yield Label(f"Slot {i + 1}:", id=f"te-label-{i}")
                        yield Select([], id=f"te-slot-{i}", allow_blank=True)
                yield Static("", id="te-pitch", classes="pitch-static")
                yield Static("", id="te-error", classes="error-text")
                with Horizontal(classes="toolbar"):
                    yield Button("Save Starting XI", variant="success", id="te-save")
                    yield Button("Auto-Pick Best XI", id="te-auto")
                    yield Button("Cancel", id="te-cancel")

    def on_mount(self) -> None:
        self._apply_defaults(self.formation)
        self._refresh_preview()

    def _visible_slots(self, formation: str) -> list[str]:
        return formation_slots(formation)[: min(11, len(self.squad))]

    def _apply_defaults(self, formation: str) -> None:
        slots = self._visible_slots(formation)
        if formation == self.formation:
            # Current XI from squad flags, in slot order.
            chosen: dict[str, list[str]] = {}
            for p in self.squad:
                if p.get("is_starting") and p.get("formation_position"):
                    chosen.setdefault(p["formation_position"], []).append(p["name"])
            defaults = []
            counters: dict[str, int] = {}
            for slot in slots:
                names = chosen.get(slot, [])
                idx = counters.get(slot, 0)
                counters[slot] = idx + 1
                defaults.append(names[idx] if idx < len(names) else None)
            if any(v is None for v in defaults):
                auto = [p["name"] for p in resolve_starting_xi(self.squad, formation)]
                defaults = [d if d is not None else (auto[i] if i < len(auto) else None)
                            for i, d in enumerate(defaults)]
        else:
            defaults = [p["name"] for p in resolve_starting_xi(self.squad, formation)]
        for i in range(11):
            row = self.query_one(f"#te-row-{i}", Horizontal)
            if i < len(slots):
                row.styles.display = "block"
                self.query_one(f"#te-label-{i}", Label).update(f"{slots[i]}:")
                sel = self.query_one(f"#te-slot-{i}", Select)
                sel.set_options(self._options)
                value = defaults[i] if i < len(defaults) else None
                sel.value = value if value else Select.BLANK
            else:
                row.styles.display = "none"

    def _chosen_pairs(self) -> list[tuple[str, str]]:
        formation = str(self.query_one("#te-formation", Select).value or self.formation)
        slots = self._visible_slots(formation)
        pairs = []
        for i, slot in enumerate(slots):
            value = self.query_one(f"#te-slot-{i}", Select).value
            if value is Select.BLANK or not value:
                continue
            pairs.append((slot, str(value)))
        return pairs

    def _refresh_preview(self) -> None:
        formation = str(self.query_one("#te-formation", Select).value or self.formation)
        by_name = {p["name"]: p for p in self.squad}
        preview = []
        for slot, name in self._chosen_pairs():
            player = by_name.get(name)
            if player is not None:
                preview.append({**player, "is_starting": True, "formation_position": slot})
        self.query_one("#te-pitch", Static).update(render_pitch_text(preview, formation))

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "te-formation":
            self._apply_defaults(str(event.value))
        self._refresh_preview()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        if bid == "te-cancel":
            self.dismiss(None)
            return
        formation = str(self.query_one("#te-formation", Select).value or self.formation)
        if bid == "te-auto":
            self._apply_defaults(formation) if formation == self.formation else None
            # Force fresh auto defaults for the selected formation.
            auto = [p["name"] for p in resolve_starting_xi(self.squad, formation)]
            slots = self._visible_slots(formation)
            for i in range(11):
                if i < len(slots):
                    sel = self.query_one(f"#te-slot-{i}", Select)
                    sel.value = auto[i] if i < len(auto) else Select.BLANK
            self._refresh_preview()
            return
        # Save with validation shown inside the modal.
        pairs = self._chosen_pairs()
        names = [name for _slot, name in pairs]
        error_el = self.query_one("#te-error", Static)
        slots = self._visible_slots(formation)
        if len(pairs) != len(slots):
            error_el.update(f"Pick a player for every slot ({len(slots)} needed, {len(pairs)} chosen).")
            return
        if len(set(names)) != len(names):
            error_el.update("The same player is picked twice — each player can only play in one slot.")
            return
        if slots and any(p.get("position") == "GK" for p in self.squad):
            gk_name = pairs[0][1]
            gk = next((p for p in self.squad if p["name"] == gk_name), None)
            if gk is None or gk.get("position") != "GK":
                error_el.update("The first slot is goalkeeper — pick your GK there.")
                return
        self.dismiss({"formation": formation, "xi": [[slot, name] for slot, name in pairs]})

    def action_cancel(self) -> None:
        self.dismiss(None)


class MatchPreviewModal(ModalScreen[str | None]):
    """Pre-match preview: prediction bars, team ratings and both XIs.

    Dismisses with "kick" (play detailed), "quick" (quick-sim instead),
    or None (cancel).
    """

    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, fixture: dict[str, Any], home_squad: list, away_squad: list,
                 home_formation: str = "4-3-3", away_formation: str = "4-3-3") -> None:
        super().__init__()
        self.fixture = fixture
        self.home_squad = home_squad
        self.away_squad = away_squad
        self.home_formation = home_formation
        self.away_formation = away_formation
        self.prediction = predict_match(home_squad, away_squad, home_formation, away_formation)

    def _xi_lines(self, squad: list, formation: str) -> str:
        xi = resolve_starting_xi(squad, formation)
        return "\n".join(
            f"{p.get('_slot', p['position']):>4}  {p['name']:<22} {p['rating']}" for p in xi)

    def compose(self) -> ComposeResult:
        pred = self.prediction
        hp, ap = pred.home_profile, pred.away_profile
        home, away = self.fixture["home"], self.fixture["away"]
        with Vertical(classes="modal-overlay"):
            with Vertical(classes="modal-dialog"):
                yield Label(f"⚽ {home} vs {away}", classes="modal-title")
                yield Static(
                    f"📊 Prediction — {home} {_prob_bar(pred.home_win)} {pred.home_win:.0%}   •   "
                    f"Draw {_prob_bar(pred.draw)} {pred.draw:.0%}   •   "
                    f"{away} {_prob_bar(pred.away_win)} {pred.away_win:.0%}\n"
                    f"Expected goals (xG): {pred.home_xg:.2f} – {pred.away_xg:.2f}   •   "
                    f"Most likely score: {pred.likely_score[0]}-{pred.likely_score[1]}\n"
                    f"Ratings — Attack {hp['attack']:.1f}–{ap['attack']:.1f} • "
                    f"Midfield {hp['midfield']:.1f}–{ap['midfield']:.1f} • "
                    f"Defense {hp['defense']:.1f}–{ap['defense']:.1f} • "
                    f"GK {hp['goalkeeper']:.1f}–{ap['goalkeeper']:.1f}")
                with Horizontal():
                    with Vertical(classes="panel"):
                        yield Label(f"{home} ({self.home_formation})", classes="panel-title")
                        yield Static(self._xi_lines(self.home_squad, self.home_formation))
                    with Vertical(classes="panel"):
                        yield Label(f"{away} ({self.away_formation})", classes="panel-title")
                        yield Static(self._xi_lines(self.away_squad, self.away_formation))
                with Horizontal(classes="toolbar"):
                    yield Button("▶ Kick Off (Detailed)", variant="success", id="mp-kick")
                    yield Button("Quick Sim", id="mp-quick")
                    yield Button("Cancel", id="mp-cancel")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss({"mp-kick": "kick", "mp-quick": "quick"}.get(str(event.button.id)))

    def action_cancel(self) -> None:
        self.dismiss(None)


class MatchDecisionModal(ModalScreen[int | None]):
    """An in-match manager decision: pick one option that changes the match."""

    BINDINGS = [("escape", "skip", "Skip")]

    def __init__(self, event: dict[str, Any]) -> None:
        super().__init__()
        self.event = event

    _ICONS = {"penalty": "🎯", "free_kick": "🎯", "corner": "🚩", "keeper": "🧤",
              "injury": "🤕", "boardroom": "💼", "dressing_room": "🗣️", "crowd": "📣"}

    def compose(self) -> ComposeResult:
        ev = self.event
        icon = self._ICONS.get(str(ev.get("key") or ""), "⚡")
        with Vertical(classes="modal-overlay"):
            with Vertical(classes="modal-dialog"):
                yield Label(
                    f"{icon} {ev.get('minute', '?')}' - {ev['title']}  ({ev.get('score', '')})",
                    classes="modal-title",
                )
                yield Static(ev["text"])
                for i, opt in enumerate(ev["options"], 1):
                    yield Button(f"[{i}] {opt['text']}", id=f"md-choice-{i}")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        idx = int(str(event.button.id).rsplit("-", 1)[1])
        self.dismiss(idx)

    def action_skip(self) -> None:
        self.dismiss(None)


class CareerEventModal(ModalScreen[int | None]):
    """A between-match club event: pick one option and live with the consequences."""

    BINDINGS = [("escape", "skip", "Skip")]

    def __init__(self, event: dict[str, Any]) -> None:
        super().__init__()
        self.event = event

    def compose(self) -> ComposeResult:
        ev = self.event
        with Vertical(classes="modal-overlay"):
            with Vertical(classes="modal-dialog"):
                yield Label(f"📰 {ev['title']}", classes="modal-title")
                yield Static(ev["text"])
                for i, opt in enumerate(ev["options"], 1):
                    yield Button(f"[{i}] {opt['label']}", id=f"ce-choice-{i}")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        idx = int(str(event.button.id).rsplit("-", 1)[1])
        self.dismiss(idx)

    def action_skip(self) -> None:
        self.dismiss(1)


class MatchReportModal(ModalScreen[None]):
    """Displays detailed match commentary and stats."""

    BINDINGS = [("escape", "close", "Close")]

    def __init__(self, title: str, lines: list[str], result=None) -> None:
        super().__init__()
        self.title_text = title
        self.lines = lines
        self.result = result

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-overlay"):
            with Vertical(classes="modal-dialog"):
                yield Label(self.title_text, classes="modal-title")
                if self.result is not None:
                    pred = self.result.prediction
                    hs, as_ = self.result.stats["home"], self.result.stats["away"]
                    yield Static(
                        f"📊 Prediction was — Home {pred.home_win:.0%} • Draw {pred.draw:.0%} • "
                        f"Away {pred.away_win:.0%} (xG {pred.home_xg:.2f}–{pred.away_xg:.2f})\n"
                        f"Possession {hs['possession']}%–{as_['possession']}% • "
                        f"Shots {hs['shots']}–{as_['shots']} (on target {hs['on_target']}–{as_['on_target']}) • "
                        f"xG {hs['xg']:.2f}–{as_['xg']:.2f} • "
                        f"Cards {hs['yellow_cards']}Y/{hs['red_cards']}R – {as_['yellow_cards']}Y/{as_['red_cards']}R",
                        classes="stat-banner")
                yield RichLog(id="mr-log", markup=False)
                yield Button("Continue", variant="success", id="mr-close")

    def on_mount(self) -> None:
        log = self.query_one("#mr-log", RichLog)
        for line in self.lines:
            log.write(line)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(None)

    def action_close(self) -> None:
        self.dismiss(None)


class SeasonSummaryModal(ModalScreen[None]):
    """Structured season-complete summary: final position banner,
    standings table (managed club highlighted), your results with
    scorers, competition winners and player growth."""

    BINDINGS = [("escape", "close", "Close")]

    def __init__(self, summary: dict[str, Any]) -> None:
        super().__init__()
        self.summary = summary

    @staticmethod
    def _ordinal(n: int) -> str:
        if 10 <= n % 100 <= 20:
            suffix = "th"
        else:
            suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
        return f"{n}{suffix}"

    def compose(self) -> ComposeResult:
        s = self.summary
        final_row = s.get("final_row") or {}
        pos = s.get("final_position")
        prev = s.get("previous_position")
        movement = ""
        if prev and pos:
            if pos < prev:
                movement = f"  ▲ up {prev - pos} from {self._ordinal(prev)}"
            elif pos > prev:
                movement = f"  ▼ down {pos - prev} from {self._ordinal(prev)}"
            else:
                movement = f"  (same as {self._ordinal(prev)} last time)"
        header_lines = [f"🏆 Finished {self._ordinal(pos) if pos else '—'}{movement}"]
        if final_row:
            header_lines.append(
                f"{final_row.get('Pts', '?')} pts • {final_row.get('W', '?')}W "
                f"{final_row.get('D', '?')}D {final_row.get('L', '?')}L • "
                f"GF {final_row.get('GF', '?')} GA {final_row.get('GA', '?')}")
        header_lines.append(f"Simulated {s.get('simulated', 0)} remaining fixtures with the match engine")
        if s.get("cup_winners", {}).get("Domestic Cup"):
            header_lines.append(f"🏆 Domestic Cup: {s['cup_winners']['Domestic Cup']}")
        if s.get("ucl_champion"):
            header_lines.append(f"🏆 Champions League: {s['ucl_champion']}")
        header_lines.append(
            f"Next season ({s.get('new_season', '?')}) starts with "
            f"{s.get('new_fixture_count', '?')} fixtures ready.")

        with Vertical(classes="modal-overlay"):
            with VerticalScroll(classes="modal-dialog"):
                yield Label(
                    f"📊 Season Complete — {s.get('managed_team', '')}", classes="modal-title")
                yield Static("\n".join(header_lines), classes="stat-banner", id="ss-info")
                yield Label("Final standings", classes="modal-title")
                yield DataTable(id="ss-table")
                yield Label("Your results in this simulation", classes="modal-title")
                yield Static(self._results_text(), classes="auction-info")
                if s.get("competition_lines"):
                    yield Label("Competitions", classes="modal-title")
                    yield Static("\n".join(s["competition_lines"]), classes="auction-info")
                yield Label("Player growth", classes="modal-title")
                yield Static("\n".join(s.get("growth_lines") or ["No growth recorded."]),
                             classes="auction-info")
                yield Button("Continue", variant="success", id="ss-close")

    def _results_text(self) -> str:
        detailed = self.summary.get("managed_results_detailed") or []
        if detailed:
            icons = {"W": "✅", "D": "➖", "L": "❌"}
            lines = []
            for d in detailed:
                scorer_text = ""
                if d.get("scorers"):
                    scorer_text = "  ⚽ " + ", ".join(
                        f"{sc['name']} {sc['minute']}'" for sc in d["scorers"])
                lines.append(
                    f"{icons.get(d['result'], '•')} {d['score_for']}-{d['score_against']} "
                    f"vs {d['opponent']} ({d['competition']}){scorer_text}")
            return "\n".join(lines)
        legacy = self.summary.get("managed_results") or []
        return "\n".join(legacy) if legacy else "No matches were simulated."

    def on_mount(self) -> None:
        table = self.query_one("#ss-table", DataTable)
        table.add_columns("#", "Team", "P", "W", "D", "L", "GF", "GA", "GD", "Pts")
        managed = self.summary.get("managed_team")
        for pos, (club, stats) in enumerate(self.summary.get("final_table") or [], 1):
            gd = (stats.get("GF", 0) or 0) - (stats.get("GA", 0) or 0)
            table.add_row(
                str(pos), f"{club} ★" if club == managed else club,
                str(stats.get("P", "?")), str(stats.get("W", "?")),
                str(stats.get("D", "?")), str(stats.get("L", "?")),
                str(stats.get("GF", "?")), str(stats.get("GA", "?")),
                f"{gd:+d}" if isinstance(gd, int) else str(gd),
                str(stats.get("Pts", "?")))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(None)

    def action_close(self) -> None:
        self.dismiss(None)


class BuyPlayerModal(ModalScreen[tuple[float, int, int] | None]):
    """Negotiate transfer fee and contract terms for a target player (legacy simple modal)."""

    def __init__(self, target: dict[str, Any], budget: float) -> None:
        super().__init__()
        self.target = target
        self.budget = budget

    def compose(self) -> ComposeResult:
        val_m = round(self.target["value"] / 1_000_000, 2)
        exp_wage = mm.estimate_weekly_wage(self.target)
        with Vertical(classes="modal-overlay"):
            with Vertical(classes="modal-dialog"):
                yield Label(f"SIGN {self.target['name']} ({self.target['position']})", classes="modal-title")
                yield Static(
                    f"Club: [cyan]{self.target['team']}[/]  |  OVR: [bold]{self.target['rating']}[/]  |  "
                    f"POT: [bold]{self.target['potential']}[/]  |  Club Budget: [green]${self.budget:.2f}M[/]\n"
                    f"Asking Value: [yellow]${val_m:.2f}M[/]  |  Expected Wage: [yellow]${exp_wage:,}/wk[/]"
                )
                yield Label("Transfer Offer ($ Millions):")
                yield Input(value=f"{val_m:.2f}", id="bp-fee")
                yield Label("Contract Years (1-5):")
                yield Input(value="3", id="bp-years")
                yield Label("Weekly Wage ($):")
                yield Input(value=str(exp_wage), id="bp-wage")
                yield Static("", id="bp-err", classes="error-text")
                with Horizontal(classes="toolbar"):
                    yield Button("Submit Offer", variant="success", id="bp-submit")
                    yield Button("Cancel", id="bp-cancel")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "bp-cancel":
            self.dismiss(None)
            return
        try:
            fee = float(self.query_one("#bp-fee", Input).value.strip())
            years = int(self.query_one("#bp-years", Input).value.strip())
            wage = int(float(self.query_one("#bp-wage", Input).value.strip()))
            if fee <= 0 or not 1 <= years <= 5 or wage <= 0:
                raise ValueError
        except ValueError:
            self.query_one("#bp-err", Static).update("Enter valid positive fee, 1-5 years, and positive wage.")
            return
        self.dismiss((fee, years, wage))


class TransferNegotiationModal(ModalScreen[dict[str, Any] | None]):
    """Detailed transfer negotiation: bidding, agent fees, payment structure,
    sell-on clauses, release clauses, and personal terms."""

    def __init__(self, target: dict[str, Any], budget: float) -> None:
        super().__init__()
        self.target = target
        self.budget = budget
        self.base_value = target["value"]
        self.phase = "offer"  # "offer", "counter", "contract"
        self.current_offer = 0.0
        self.counter_offer = 0.0
        self.max_offers = 3
        self.offers_made = 0
        self.agent_fee_pct = 3.0
        self.sell_on_pct = 0.0
        self.payment_structure = "upfront"  # "upfront" | "installments"
        self.release_clause_m = 0.0

    def compose(self) -> ComposeResult:
        val_m = round(self.base_value / 1_000_000, 2)
        exp_wage = mm.estimate_weekly_wage(self.target)
        with Vertical(classes="modal-overlay"):
            with Vertical(classes="modal-dialog", id="tn-dialog"):
                yield Label(f"NEGOTIATE: {self.target['name']} ({self.target['position']})", classes="modal-title")
                yield Static(
                    f"Club: [cyan]{self.target['team']}[/]  |  OVR: [bold]{self.target['rating']}[/]  |  "
                    f"POT: [bold]{self.target['potential']}[/]  |  Age: {self.target.get('age', '?')}\n"
                    f"Club Budget: [green]${self.budget:.2f}M[/]  |  Asking Value: [yellow]${val_m:.2f}M[/]  |  "
                    f"Expected Wage: [yellow]${exp_wage:,}/wk[/]",
                    id="tn-info",
                )
                yield Static("", id="tn-status")
                yield RichLog(id="tn-history", highlight=False, markup=True, auto_scroll=True, classes="tn-history")
                yield Label("Your Offer ($ Millions):", id="tn-offer-label")
                yield Input(value="", placeholder=f"Min ${val_m * 0.7:.2f}M", id="tn-offer")
                yield Label("Agent Fee (% of fee):", id="tn-agent-label")
                yield Input(value="3", id="tn-agent")
                yield Label("Payment Structure:", id="tn-pay-label")
                yield Select(
                    [("Upfront (paid now)", "upfront"), ("Installments (3 yearly payments)", "installments")],
                    value="upfront",
                    id="tn-payment",
                )
                yield Label("Sell-On Clause (% of future sale):", id="tn-sellon-label")
                yield Input(value="0", id="tn-sellon")
                with Horizontal(classes="toolbar", id="tn-buttons"):
                    yield Button("Submit Offer", variant="success", id="tn-submit")
                    yield Button("Cancel", id="tn-cancel")

    def on_mount(self) -> None:
        self._update_status(f"[bold]Make an opening offer[/] (minimum ${self.base_value * 0.7 / 1e6:.2f}M)")
        self._log("Negotiations opened.")
        self.query_one("#tn-offer", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Enter in any negotiation field submits like the main button."""
        if self.phase == "offer":
            self._handle_offer()
        elif self.phase == "counter":
            self._handle_counter()
        elif self.phase == "contract":
            self._handle_contract()

    def _update_status(self, msg: str) -> None:
        self.query_one("#tn-status", Static).update(msg)

    def _log(self, msg: str) -> None:
        self.query_one("#tn-history", RichLog).write(msg)

    def _update_phase(self, phase: str) -> None:
        self.phase = phase
        if phase == "counter":
            self.query_one("#tn-offer-label", Label).update("Club Counter-Offer ($ Millions):")
            self.query_one("#tn-offer", Input).value = f"{self.counter_offer / 1e6:.2f}"
            self.query_one("#tn-submit", Button).label = "Accept Counter-Offer"
            self._update_status(f"[yellow]Club counter-offers: ${self.counter_offer/1e6:.2f}M[/]\nAccept or table a new offer.")
        elif phase == "contract":
            self._show_contract_phase()

    def _show_contract_phase(self) -> None:
        # Remove the offer/bidding widgets, keep history & info
        for wid in (
            "#tn-offer-label", "#tn-offer", "#tn-agent-label", "#tn-agent",
            "#tn-pay-label", "#tn-payment", "#tn-sellon-label", "#tn-sellon",
            "#tn-submit", "#tn-cancel",
        ):
            self.query_one(wid).remove()

        exp_wage = mm.estimate_weekly_wage(self.target)
        struct_txt = "Upfront" if self.payment_structure == "upfront" else "3-year instalments"
        dialog = self.query_one(".modal-dialog", Vertical)
        dialog.mount(Label("Personal Terms:", classes="modal-title"))
        dialog.mount(
            Static(
                f"Fee agreed: [green]${self.current_offer/1e6:.2f}M[/]  |  {struct_txt}  |  "
                f"Agent fee: {self.agent_fee_pct:.0f}%  |  Sell-on: {self.sell_on_pct:.0f}%",
                id="tn-deal",
            )
        )
        dialog.mount(Label("Contract Years (1-5):"))
        dialog.mount(Input(value="3", id="tn-years"))
        dialog.mount(Label("Weekly Wage ($):"))
        dialog.mount(Input(value=str(exp_wage), id="tn-wage"))
        dialog.mount(Label("Release Clause ($M, optional):"))
        dialog.mount(Input(value="", placeholder="None", id="tn-release"))
        dialog.mount(Static("", id="tn-err", classes="error-text"))
        toolbar = Horizontal(classes="toolbar")
        dialog.mount(toolbar)
        toolbar.mount(Button("Submit Contract", variant="success", id="tn-contract-submit"))
        toolbar.mount(Button("Cancel", id="tn-cancel-2"))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id in ("tn-cancel", "tn-cancel-2"):
            self.dismiss(None)
            return

        if self.phase == "offer":
            self._handle_offer()
        elif self.phase == "counter":
            self._handle_counter()
        elif self.phase == "contract":
            self._handle_contract()

    def _handle_offer(self) -> None:
        try:
            offer_m = float(self.query_one("#tn-offer", Input).value.strip())
            agent_pct = float(self.query_one("#tn-agent", Input).value.strip() or 0)
            sell_on = float(self.query_one("#tn-sellon", Input).value.strip() or 0)
            if offer_m <= 0 or not 0 <= agent_pct <= 30 or not 0 <= sell_on <= 50:
                raise ValueError
            payment = self.query_one("#tn-payment", Select).value
            if payment is Select.BLANK:
                payment = "upfront"
        except ValueError:
            self._update_status("[red]Enter a valid offer (agent 0-30%, sell-on 0-50%).[/]")
            return

        offer_dollars = offer_m * 1_000_000
        agent_fee_m = offer_m * agent_pct / 100.0

        if offer_dollars < self.base_value * 0.7:
            min_offer = self.base_value * 0.7 / 1e6
            self._update_status(f"[red]Offer too low! Minimum is ${min_offer:.2f}M.[/]")
            return
        if offer_m + agent_fee_m > self.budget:
            self._update_status(f"[red]Insufficient budget! Need ${offer_m + agent_fee_m:.2f}M incl. agent fee.[/]")
            return

        self.agent_fee_pct = agent_pct
        self.sell_on_pct = sell_on
        self.payment_structure = payment
        self.current_offer = offer_dollars
        self.offers_made += 1

        acceptance = (offer_dollars / max(1, self.base_value)) * 100.0
        if payment == "installments":
            acceptance *= 0.80  # clubs prefer cash now
        acceptance *= 1.0 + sell_on * 0.005  # sell-on sweetens the deal
        acceptance = max(0.0, min(100.0, acceptance))

        self._log(
            f"Round {self.offers_made}: You offered ${offer_m:.2f}M "
            f"(agent {agent_pct:.0f}%, {payment}, sell-on {sell_on:.0f}%)."
        )
        if random.random() * 100 < acceptance:
            self._log("[green]The club accepted your offer.[/]")
            self._update_phase("contract")
            return

        if self.offers_made >= self.max_offers:
            self._log("[red]The club walked away — negotiations failed.[/]")
            self._update_status("[red]Negotiations collapsed.[/]")
            self.set_timer(1.5, lambda: self.dismiss({"failed": True, "target": self.target["name"]}))
            return

        self.counter_offer = max(self.base_value * 0.9, offer_dollars * 1.1)
        self._log(f"[yellow]The club counter-offers ${self.counter_offer/1e6:.2f}M.[/]")
        self._update_phase("counter")

    def _handle_counter(self) -> None:
        # User accepts the club's counter-offer
        self.current_offer = self.counter_offer
        self._log(f"[green]You accepted the club's counter: ${self.counter_offer/1e6:.2f}M.[/]")
        self._update_phase("contract")

    def _handle_contract(self) -> None:
        try:
            years = int(self.query_one("#tn-years", Input).value.strip())
            wage = int(float(self.query_one("#tn-wage", Input).value.strip()))
            release_text = self.query_one("#tn-release", Input).value.strip()
            release_clause_m = float(release_text) if release_text else 0.0
            if not 1 <= years <= 5 or wage <= 0 or release_clause_m < 0:
                raise ValueError
        except ValueError:
            self.query_one("#tn-err", Static).update("Enter 1-5 seasons, a positive wage, and a valid release clause.")
            return

        expected = mm.estimate_weekly_wage(self.target)
        wage_ratio = wage / max(1, expected)
        if wage_ratio >= 1.0:
            acceptance = min(0.98, 0.72 + (wage_ratio - 1.0) * 0.22)
        elif wage_ratio >= 0.85:
            acceptance = 0.52
        elif wage_ratio >= 0.70:
            acceptance = 0.25
        else:
            acceptance = 0.10
        if years >= 3:
            acceptance += 0.06
        if years == 1 and self.target.get("age", 25) <= 23:
            acceptance -= 0.08
        if release_clause_m > 0:
            acceptance *= 1.05  # players like an escape route
        acceptance = max(0.05, min(0.98, acceptance))

        if random.random() <= acceptance:
            self.dismiss({
                "fee": self.current_offer,
                "years": years,
                "wage": wage,
                "agent_fee_pct": self.agent_fee_pct,
                "sell_on_pct": self.sell_on_pct,
                "release_clause_m": release_clause_m,
                "payment_structure": self.payment_structure,
                "success": True,
            })
        else:
            self.query_one("#tn-err", Static).update(f"[red]{self.target['name']} rejected the personal terms![/]")


class RenewContractModal(ModalScreen[tuple[int, int] | None]):
    """Renew an existing squad player's contract."""

    def __init__(self, player: dict[str, Any]) -> None:
        super().__init__()
        self.player = player

    def compose(self) -> ComposeResult:
        cur_wage = int(self.player.get("weekly_wage", mm.estimate_weekly_wage(self.player)))
        exp_wage = mm.estimate_weekly_wage(self.player)
        with Vertical(classes="modal-overlay"):
            with Vertical(classes="modal-dialog"):
                yield Label(f"RENEW CONTRACT — {self.player.get('name')}", classes="modal-title")
                yield Static(
                    f"OVR: {self.player.get('rating')} | Age: {self.player.get('age')} | "
                    f"Years left: {self.player.get('contract_years', 1)} | "
                    f"Current: ${cur_wage:,}/wk (Expected ~${exp_wage:,}/wk)"
                )
                yield Label("New Contract Length (1-5 seasons):")
                yield Input(value="3", id="rc-years")
                yield Label("New Weekly Wage ($):")
                yield Input(value=str(max(cur_wage, exp_wage)), id="rc-wage")
                yield Static("", id="rc-err", classes="error-text")
                with Horizontal(classes="toolbar"):
                    yield Button("Offer Renewal", variant="success", id="rc-submit")
                    yield Button("Cancel", id="rc-cancel")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "rc-cancel":
            self.dismiss(None)
            return
        try:
            years = int(self.query_one("#rc-years", Input).value.strip())
            wage = int(float(self.query_one("#rc-wage", Input).value.strip()))
            if not 1 <= years <= 5 or wage <= 0:
                raise ValueError
        except ValueError:
            self.query_one("#rc-err", Static).update("Enter 1-5 seasons and a positive weekly wage.")
            return
        self.dismiss((years, wage))


class SaveCareerModal(ModalScreen[tuple[str, str] | None]):
    """Prompt for save filename and optional note."""

    def __init__(self, default_name: str) -> None:
        super().__init__()
        self.default_name = default_name

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-overlay"):
            with Vertical(classes="modal-dialog"):
                yield Label("SAVE MANAGER CAREER", classes="modal-title")
                yield Label("Save File Name:")
                yield Input(value=self.default_name, id="sc-name")
                yield Label("Note (optional):")
                yield Input(placeholder="e.g., Mid-season push", id="sc-note")
                with Horizontal(classes="toolbar"):
                    yield Button("Save", variant="success", id="sc-save")
                    yield Button("Cancel", id="sc-cancel")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "sc-cancel":
            self.dismiss(None)
            return
        name = self.query_one("#sc-name", Input).value.strip() or self.default_name
        note = self.query_one("#sc-note", Input).value.strip()
        self.dismiss((name, note))


class AdvancedFiltersModal(ModalScreen[dict[str, Any] | None]):
    """Advanced transfer market filters - matches CLI manager_mode.py search options."""

    def __init__(self, current_filters: dict[str, Any]) -> None:
        super().__init__()
        self.current = current_filters

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-overlay"):
            with VerticalScroll(classes="modal-dialog"):
                yield Label("ADVANCED TRANSFER FILTERS", classes="modal-title")
                yield Static(
                    "[dim]All filters are optional - leave blank to ignore[/]",
                    classes="muted-text"
                )

                # Section: Age Range
                yield Label("📅 Age Range", classes="filter-section")
                with Horizontal(classes="filter-row"):
                    yield Label("Min:", classes="filter-label")
                    yield Input(value=str(self.current.get("min_age", 16)), id="af-min-age", type="integer", classes="filter-input")
                    yield Label("Max:", classes="filter-label")
                    yield Input(value=str(self.current.get("max_age", 40)), id="af-max-age", type="integer", classes="filter-input")

                # Section: Rating Range
                yield Label("⭐ Rating Range", classes="filter-section")
                with Horizontal(classes="filter-row"):
                    yield Label("Min:", classes="filter-label")
                    yield Input(value=str(self.current.get("min_rating", 0)), id="af-min-rating", type="integer", classes="filter-input")
                    yield Label("Max:", classes="filter-label")
                    yield Input(value=str(self.current.get("max_rating", 99)), id="af-max-rating", type="integer", classes="filter-input")

                # Section: Potential Range
                yield Label("📈 Potential Range", classes="filter-section")
                with Horizontal(classes="filter-row"):
                    yield Label("Min:", classes="filter-label")
                    yield Input(value=str(self.current.get("min_potential", 0)), id="af-min-pot", type="integer", classes="filter-input")
                    yield Label("Max:", classes="filter-label")
                    yield Input(value=str(self.current.get("max_potential", 99)), id="af-max-pot", type="integer", classes="filter-input")

                # Section: Value Range
                yield Label("💰 Value Range (Millions)", classes="filter-section")
                with Horizontal(classes="filter-row"):
                    yield Label("Min:", classes="filter-label")
                    yield Input(value=str(self.current.get("min_value_m", 0)), id="af-min-val", type="integer", classes="filter-input")
                    yield Label("Max:", classes="filter-label")
                    yield Input(value=str(self.current.get("max_value_m", 200)), id="af-max-val", type="integer", classes="filter-input")

                # Section: League & Club
                yield Label("🏆 League & Club", classes="filter-section")
                with Horizontal(classes="filter-row"):
                    yield Label("League:", classes="filter-label")
                    yield Select(
                        [("Any", "any")] + [(lg, lg) for lg in sorted(mm.real_squads.keys())],
                        value=self.current.get("league", "any"),
                        id="af-league",
                        allow_blank=False,
                        classes="filter-select",
                    )
                with Horizontal(classes="filter-row"):
                    yield Label("Club/Team:", classes="filter-label")
                    yield Input(value=self.current.get("club", ""), placeholder="e.g., Real Madrid, Liverpool", id="af-club", classes="filter-input")
                    yield Label("Nationality:", classes="filter-label")
                    yield Input(value=self.current.get("nationality", ""), placeholder="e.g., Brazil, Spain", id="af-nat", classes="filter-input")

                # Section: Contract & Sort
                yield Label("📝 Contract & Sort", classes="filter-section")
                with Horizontal(classes="filter-row"):
                    yield Label("Max Contract Years:", classes="filter-label")
                    yield Input(value=str(self.current.get("max_contract_years", 5)), id="af-max-contract", type="integer", classes="filter-input")
                    yield Label("Sort By:", classes="filter-label")
                    yield Select(
                        [("Rating (High→Low)", "rating_desc"), ("Rating (Low→High)", "rating_asc"),
                         ("Value (High→Low)", "value_desc"), ("Value (Low→High)", "value_asc"),
                         ("Age (Young→Old)", "age_asc"), ("Age (Old→Young)", "age_desc"),
                         ("Potential (High→Low)", "potential_desc")],
                        value=self.current.get("sort_by", "rating_desc"),
                        id="af-sort",
                        allow_blank=False,
                        classes="filter-select",
                    )

                yield Static("", id="af-err", classes="error-text")
                with Horizontal(classes="toolbar"):
                    yield Button("Apply Filters", variant="success", id="af-apply")
                    yield Button("Reset All", variant="warning", id="af-reset")
                    yield Button("Cancel", id="af-cancel")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "af-cancel":
            self.dismiss(None)
            return
        if event.button.id == "af-reset":
            self.dismiss(dict(DEFAULT_TRANSFER_FILTERS))
            return
        try:
            filters = {
                "min_age": int(self.query_one("#af-min-age", Input).value.strip() or 16),
                "max_age": int(self.query_one("#af-max-age", Input).value.strip() or 40),
                "min_rating": int(self.query_one("#af-min-rating", Input).value.strip() or 0),
                "max_rating": int(self.query_one("#af-max-rating", Input).value.strip() or 99),
                "min_potential": int(self.query_one("#af-min-pot", Input).value.strip() or 0),
                "max_potential": int(self.query_one("#af-max-pot", Input).value.strip() or 99),
                "min_value_m": int(self.query_one("#af-min-val", Input).value.strip() or 0),
                "max_value_m": int(self.query_one("#af-max-val", Input).value.strip() or 200),
                "league": str(self.query_one("#af-league", Select).value or "any"),
                "club": str(self.query_one("#af-club", Input).value.strip()),
                "nationality": str(self.query_one("#af-nat", Input).value.strip()),
                "max_contract_years": int(self.query_one("#af-max-contract", Input).value.strip() or 5),
                "sort_by": str(self.query_one("#af-sort", Select).value or "rating_desc"),
            }
        except ValueError:
            self.query_one("#af-err", Static).update("Enter valid numbers for all numeric fields.")
            return
        self.dismiss(filters)


class ManagerDashboardScreen(Screen):
    """Main interactive Manager Career 3.0 dashboard."""

    BINDINGS = [
        ("escape", "go_back", "Exit Career"),
        ("a", "advance_day", "Advance 1 Day"),
        ("s", "open_save", "Save"),
    ]

    def __init__(self, career_data: dict[str, Any]) -> None:
        super().__init__()
        self.career_data = career_data
        self._transfer_pool: list[dict[str, Any]] = []
        self._filtered_pool: list[dict[str, Any]] = []
        self._contract_order: list[dict[str, Any]] = []
        self._transfer_filters: dict[str, Any] = dict(DEFAULT_TRANSFER_FILTERS)

    @property
    def managed_team(self) -> str:
        return self.career_data["managed_team"]

    @property
    def league(self) -> str:
        return self.career_data["league"]

    @property
    def budget(self) -> float:
        return float(self.career_data["budget"])

    @budget.setter
    def budget(self, val: float) -> None:
        self.career_data["budget"] = round(float(val), 2)

    @property
    def formation(self) -> str:
        return self.career_data.get("formation", "4-3-3")

    @formation.setter
    def formation(self, val: str) -> None:
        self.career_data["formation"] = val

    @property
    def state(self) -> dict[str, Any]:
        return self.career_data["career_state"]

    @property
    def squad(self) -> list[dict[str, Any]]:
        return mm.real_squads[self.league][self.managed_team]

    @squad.setter
    def squad(self, new_squad: list[dict[str, Any]]) -> None:
        mm.real_squads[self.league][self.managed_team] = new_squad

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Static("", id="md-header-banner", classes="stat-banner")
        with Horizontal(classes="toolbar"):
            yield Button("Advance 1 Day", variant="primary", id="btn-adv-day")
            yield Button("Advance to Next Match", variant="primary", id="btn-adv-next")
            yield Button("Play Today (Detailed)", variant="success", id="btn-play-detail")
            yield Button("Quick Sim Today", variant="warning", id="btn-play-quick")
            yield Button("Simulate Season", variant="warning", id="btn-sim-season")
            yield Button("Save Career", variant="default", id="btn-save")
            yield Button("Exit Career", variant="error", id="btn-exit")

        with FocusSafeTabbedContent(id="md-tabs"):
            with TabPane("Calendar & Feed", id="tab-calendar"):
                with Horizontal(classes="row"):
                    yield Static("", id="cal-month-grid", classes="panel col")
                    yield RichLog(id="cal-feed", markup=True, classes="col")
                yield DataTable(id="cal-fixtures-table")

            with TabPane("League & Cups", id="tab-standings"):
                with Horizontal(classes="toolbar"):
                    yield Select(
                        [
                            ("League Table", "league"),
                            ("UEFA Champions League Table", "ucl_table"),
                            ("UEFA Champions League Fixtures", "ucl_fixtures"),
                            ("Domestic Cup Fixtures", "cup_fixtures"),
                        ],
                        value="league",
                        id="standings-comp-select",
                        allow_blank=False,
                    )
                yield DataTable(id="standings-table")

            with TabPane("Top Scorers", id="tab-scorers"):
                with Horizontal(classes="toolbar"):
                    yield Label("Competition:")
                    yield Select(
                        [
                            ("All Competitions", "all"),
                            (self.league, self.league),
                            ("Domestic Cup", "Domestic Cup"),
                            ("UEFA Champions League", "UEFA Champions League"),
                        ],
                        value="all",
                        id="ts-comp-select",
                        allow_blank=False,
                    )
                yield Static("", id="ts-note", classes="auction-info")
                with Horizontal(classes="row"):
                    with Vertical(classes="panel col"):
                        yield Label("League-Wide Top Scorers / Assisters", classes="panel-title")
                        yield DataTable(id="ts-league-table")
                    with Vertical(classes="panel col"):
                        yield Label(f"My Club — {self.managed_team}", classes="panel-title")
                        yield DataTable(id="ts-club-table")

            with TabPane("Squad Hub", id="tab-squad"):
                with Horizontal(classes="toolbar"):
                    yield Select(
                        [(f, f) for f in ("4-3-3", "4-3-3 Holding", "4-3-3 Attack", "4-3-3 False 9", "4-4-2", "4-2-3-1", "3-5-2")],
                        value=self.formation,
                        id="sq-formation-select",
                        allow_blank=False,
                    )
                    yield Button("Auto-Pick Best XI", variant="primary", id="btn-auto-xi")
                    yield Button("✏️ Edit Team (Starting XI)", variant="success", id="btn-edit-team")
                    yield Button("View Pitch", variant="primary", id="btn-view-pitch")
                with Horizontal(classes="toolbar"):
                    yield Select([], id="sq-out-select", prompt="Starting XI OUT")
                    yield Select([], id="sq-in-select", prompt="Bench IN")
                    yield Button("Swap Players", variant="success", id="btn-swap-xi")
                with Horizontal(classes="toolbar"):
                    yield Label("⚡ Quick Actions:", classes="label")
                    yield Button("Renew Expiring Contracts", variant="success", id="btn-sq-renew-expiring")
                    yield Button("Renew Selected Player", variant="primary", id="btn-sq-renew-selected")
                    yield Button("Show Expiring Only", variant="warning", id="btn-sq-show-expiring")
                with Horizontal(classes="toolbar"):
                    yield Label("👑 Captain & Set-Pieces:", classes="label")
                    yield Select(
                        [], id="sq-desig-select", prompt="Select player", allow_blank=True
                    )
                    yield Button("Make Captain", variant="primary", id="btn-sq-make-captain")
                    yield Button("Penalty Taker", variant="default", id="btn-sq-pen-taker")
                    yield Button("Free-Kick Taker", variant="default", id="btn-sq-fk-taker")
                    yield Button("Corner Taker", variant="default", id="btn-sq-corner-taker")
                with Horizontal(classes="row"):
                    yield Static("", id="sq-pitch-view", classes="panel col")
                    yield DataTable(id="sq-table")

            with TabPane("Transfers", id="tab-transfers"):
                # Toolbar 1: Search & Filters
                with Horizontal(classes="toolbar", id="tr-toolbar-filters"):
                    yield Input(placeholder="Filter by player or club...", id="tr-search", classes="tr-search-input")
                    yield Select(
                        [(pos, pos) for pos in ("ALL", "GK", "CB", "LB", "RB", "CDM", "CM", "CAM", "LW", "RW", "ST")],
                        value="ALL",
                        id="tr-pos-filter",
                        allow_blank=False,
                        classes="tr-pos-select",
                    )
                    yield Select(
                        [("Any", "any"), ("Europe", "Europe"), ("South America", "South America"), ("North America", "North America"), ("Africa", "Africa"), ("Asia", "Asia")],
                        value="any",
                        id="tr-region-filter",
                        allow_blank=False,
                        classes="tr-region-select",
                    )
                    yield Button("Advanced Filters", variant="primary", id="btn-adv-filters", classes="tr-btn")
                # Toolbar 2: Actions
                with Horizontal(classes="toolbar", id="tr-toolbar-actions"):
                    yield Button("Buy Selected Player", variant="success", id="btn-buy-player", classes="tr-btn-buy")
                    yield Label("", id="tr-separator", classes="tr-separator")
                    yield Select([], id="tr-sell-select", prompt="Select player from your squad to sell", classes="tr-sell-select")
                    yield Button("Sell Selected Player", variant="warning", id="btn-sell-player", classes="tr-btn-sell")
                yield DataTable(id="tr-table")

            with TabPane("Youth & Scouts", id="tab-youth"):
                yield Static("", id="ya-summary", classes="panel")
                with Horizontal(classes="toolbar"):
                    yield Button("Generate Youth Intake", variant="success", id="btn-ya-intake")
                    yield Button("Upgrade Academy", variant="warning", id="btn-ya-upgrade")
                    yield Button("Promote Selected", variant="primary", id="btn-ya-promote")
                    yield Button("Release Selected", variant="error", id="btn-ya-release")
                yield DataTable(id="ya-prospects-table")
                with Horizontal(classes="toolbar"):
                    yield Input(placeholder="New scout name...", id="sc-hire-name")
                    yield Button("Hire Scout ($3-7M)", variant="success", id="btn-sc-hire")
                    yield Select([(r, r) for r in mm.scouting_regions], value=mm.scouting_regions[0], id="sc-region", allow_blank=False)
                    yield Button("Assign Scout", variant="primary", id="btn-sc-assign")
                    yield Button("Advance Scouting Week", variant="warning", id="btn-sc-week")
                    yield Button("Release Scout", variant="error", id="btn-sc-fire")
                yield DataTable(id="sc-table")

            with TabPane("Contracts", id="tab-contracts"):
                yield Static("", id="ct-summary", classes="panel")
                with Horizontal(classes="toolbar"):
                    yield Button("Renew Selected Contract", variant="success", id="btn-ct-renew")
                yield DataTable(id="ct-table")

            with TabPane("Stadium", id="tab-stadium"):
                with Horizontal(classes="toolbar"):
                    yield Button("Upgrade Capacity", variant="success", id="st-up-cap")
                    yield Button("Pitch", id="st-up-pitch")
                    yield Button("Sound", id="st-up-sound")
                    yield Button("Screens", id="st-up-screens")
                    yield Button("VIP Boxes", id="st-up-vip")
                    yield Button("Lighting", id="st-up-light")
                    yield Button("Roof", id="st-up-roof")
                with Horizontal(classes="toolbar"):
                    yield Input(placeholder="New stadium name...", id="st-rename-input")
                    yield Button("Rename Stadium", variant="primary", id="st-rename-btn")
                    yield Select([(s, s) for s in st.stand_shapes], value=st.stand_shapes[0], id="st-shape-select", allow_blank=False)
                    yield Button("Set Stand Shape", variant="primary", id="st-shape-btn")
                    yield Button("Upgrade Component", variant="warning", id="st-up-comp")
                with VerticalScroll():
                    yield Static("", id="st-visual", classes="panel")
                    yield DataTable(id="st-comp-table")

            with TabPane("World Teams", id="tab-world"):
                with Horizontal(classes="toolbar"):
                    yield Select([(lg, lg) for lg in mm.real_squads.keys()], value=self.league, id="wt-league", allow_blank=False)
                    yield Select([], id="wt-club")
                yield Static("", id="wt-summary", classes="panel")
                yield DataTable(id="wt-table")
        yield Footer()

    def on_mount(self) -> None:
        self._transfer_pool = helpers.build_transfer_market_pool(self.managed_team)
        self._filtered_pool = self._transfer_pool
        self._populate_world_clubs(self.league)
        self._refresh_all()
        self.query_one("#cal-feed", RichLog).write(
            f"[bold green]Welcome to {self.managed_team}![/] Season {self.state['season_label']} begins."
        )

    def _refresh_all(self) -> None:
        self._refresh_header()
        self._refresh_calendar()
        self._refresh_standings()
        self._refresh_top_scorers()
        self._refresh_squad()
        self._refresh_transfers()
        self._refresh_youth_and_scouts()
        self._refresh_contracts()
        self._refresh_stadium()
        self._refresh_world_squad()

    def _refresh_transfer_pool(self) -> None:
        """Rebuild the live transfer pool from real_squads so AI-club growth
        (age/OVR changes after a season rollover) is reflected on the market."""
        self._transfer_pool = helpers.build_transfer_market_pool(self.managed_team)
        self._filtered_pool = self._transfer_pool

    def _refresh_header(self) -> None:
        nxt = mm._career_next_fixture(self.state)
        nxt_txt = (
            f"{nxt['date']} — {nxt['competition']}: {nxt['home']} vs {nxt['away']}"
            if nxt
            else "No remaining fixtures"
        )
        self.query_one("#md-header-banner", Static).update(
            f"[bold green]{self.managed_team}[/] ({self.league})  |  "
            f"Season [yellow]{self.state['season_label']}[/]  |  Date: [bold cyan]{self.state['current_date']}[/]  |  "
            f"Budget: [bold green]${self.budget:,.2f}M[/]  |  Formation: [bold]{self.formation}[/]\n"
            f"Next Match: {nxt_txt}"
        )

    def _refresh_calendar(self) -> None:
        cur = dt.date.fromisoformat(self.state["current_date"])
        first = dt.date(cur.year, cur.month, 1)
        next_m = dt.date(cur.year + (cur.month == 12), 1 if cur.month == 12 else cur.month + 1, 1)
        days = (next_m - first).days
        lines = [f"[bold yellow]{first.strftime('%B %Y')}[/] (Today: {cur.day:02d})", "Mo   Tu   We   Th   Fr   Sa   Su"]
        cells = ["    "] * first.weekday()
        for d in range(1, days + 1):
            iso = dt.date(cur.year, cur.month, d).isoformat()
            has_match = any(f["date"] == iso for f in self.state["fixtures"])
            has_ours = any(f["date"] == iso and self.managed_team in (f["home"], f["away"]) for f in self.state["fixtures"])
            if d == cur.day:
                cells.append(f"[bold green][{d:02d}][/]")
            elif has_ours:
                cells.append(f"[bold yellow]{d:02d}* [/]")
            elif has_match:
                cells.append(f"{d:02d}. ")
            else:
                cells.append(f"{d:02d}  ")
        while len(cells) % 7:
            cells.append("    ")
        for i in range(0, len(cells), 7):
            lines.append("".join(cells[i : i + 7]))
        lines.append("\n[bold yellow]DD*[/] = Your match   |   DD. = League/Cup match")
        self.query_one("#cal-month-grid", Static).update("\n".join(lines))

        table = self.query_one("#cal-fixtures-table", DataTable)
        table.clear(columns=True)
        table.add_columns("Date", "Competition", "Round", "Home", "Score", "Away", "Status")
        managed_fixtures = sorted(
            [f for f in self.state["fixtures"] if self.managed_team in (f["home"], f["away"])],
            key=lambda f: f["date"],
        )
        for f in managed_fixtures:
            score = f"{f['home_goals']} - {f['away_goals']}" if f["status"] == "played" else "vs"
            table.add_row(
                f["date"],
                f["competition"],
                str(f.get("round", "-")),
                f["home"],
                score,
                f["away"],
                f["status"].upper(),
            )

    def _refresh_standings(self) -> None:
        mode = str(self.query_one("#standings-comp-select", Select).value or "league")
        table = self.query_one("#standings-table", DataTable)
        table.clear(columns=True)
        if mode in ("league", "ucl_table"):
            src = self.state["table"] if mode == "league" else self.state.get("ucl_table", {})
            table.add_columns("Pos", "Club", "P", "W", "D", "L", "GF", "GA", "GD", "Pts", "Form")
            for pos, club, s in helpers.get_ordered_standings(src):
                gd = s["GF"] - s["GA"]
                label = f"> {club}" if club == self.managed_team else club
                table.add_row(
                    str(pos), label, str(s["P"]), str(s["W"]), str(s["D"]), str(s["L"]),
                    str(s["GF"]), str(s["GA"]), f"{gd:+d}", str(s["Pts"]), "".join(s.get("form", [])),
                )
        else:
            comp = "UEFA Champions League" if mode == "ucl_fixtures" else "Domestic Cup"
            table.add_columns("Date", "Round", "Home", "Score", "Away", "Status")
            fixtures = [f for f in self.state["fixtures"] if f["competition"] == comp]
            for f in sorted(fixtures, key=lambda x: (x["date"], str(x.get("round", "")))):
                score = f"{f['home_goals']} - {f['away_goals']}" if f["status"] == "played" else "vs"
                table.add_row(f["date"], str(f.get("round", "-")), f["home"], score, f["away"], f["status"].upper())

    def _refresh_top_scorers(self) -> None:
        comp_value = str(self.query_one("#ts-comp-select", Select).value or "all")
        competition = None if comp_value == "all" else comp_value
        has_played = any(f.get("status") == "played" for f in self.state.get("fixtures", []))
        note = self.query_one("#ts-note", Static)
        if has_played:
            note.update("")
        elif self.state.get("previous_season_fixtures"):
            note.update(f"Showing last season ({self.state.get('previous_season_label', '?')}) "
                        f"— no matches played yet this season.")
        else:
            note.update("No matches played yet this season.")

        league_table = self.query_one("#ts-league-table", DataTable)
        league_table.clear(columns=True)
        league_table.add_columns("Player", "Team", "G", "A")
        for row in mm.career_top_scorers(self.state, competition=competition, limit=25):
            league_table.add_row(row["player"], row["team"], str(row["goals"]), str(row["assists"]))

        club_table = self.query_one("#ts-club-table", DataTable)
        club_table.clear(columns=True)
        club_table.add_columns("Player", "G", "A")
        for row in mm.career_top_scorers(self.state, managed_only=True,
                                         competition=competition, limit=25):
            club_table.add_row(row["player"], str(row["goals"]), str(row["assists"]))

    def _refresh_squad(self) -> None:
        squad = self.squad
        # (Re)pick a starting XI whenever the set of filled slots does not
        # exactly match the formation (e.g. injuries cleared individual
        # starters, leaving holes at GK/CB even though others remained).
        _expected_slots = formation_slots(self.formation)[:11]
        _filled_slots = [p.get("formation_position") for p in squad
                         if p.get("is_starting") and p.get("formation_position")]
        if len(squad) >= len(_expected_slots) and sorted(_filled_slots) != sorted(_expected_slots):
            mm.initialize_formation(squad, self.formation, user_control=False)
        table = self.query_one("#sq-table", DataTable)
        table.clear(columns=True)
        table.add_columns("Role", "Slot", "Name", "Pos", "Age", "OVR", "POT", "Morale", "Wage ($/wk)", "Contract", "Status")

        # Filter for expiring only if toggled
        if getattr(self, '_show_expiring_only', False):
            squad = [p for p in squad if int(p.get("contract_years", 0)) <= 1]

        sorted_sq = sorted(squad, key=lambda p: (not p.get("is_starting", False), -p.get("rating", 0)))
        starters = []
        bench = []
        for p in sorted_sq:
            is_xi = bool(p.get("is_starting", False))
            if is_xi:
                starters.append((f"{p['name']} ({p.get('formation_position') or p['position']}, {p['rating']})", p["name"]))
            else:
                bench.append((f"{p['name']} ({p['position']}, {p['rating']})", p["name"]))
            injury_days = int(p.get("injury_days", 0) or 0)
            status = f"🚑 {p.get('injury_desc', 'Injured')} ({injury_days}d)" if injury_days > 0 else "Fit"
            table.add_row(
                "XI" if is_xi else "Bench",
                str(p.get("formation_position") or "-"),
                f"{'🎖️ ' if p.get('captain') else ''}{p['name']}"
                f"{' (P)' if p.get('penalty_taker') else ''}"
                f"{' (FK)' if p.get('free_kick_taker') else ''}"
                f"{' (C)' if p.get('corner_taker') else ''}",
                p["position"],
                str(p.get("age", "-")),
                str(p.get("rating", "-")),
                str(p.get("potential", "-")),
                _morale_cell(int(p.get("morale", 60) or 60)),
                f"${p.get('weekly_wage', 0):,}",
                f"{p.get('contract_years', 1)}y",
                status,
            )
        self.query_one("#sq-out-select", Select).set_options(starters)
        self.query_one("#sq-in-select", Select).set_options(bench)
        self.query_one("#sq-desig-select", Select).set_options(
            [(p["name"], p["name"]) for p in sorted_sq]
        )
        self._render_pitch_view()

    def _render_pitch_view(self) -> None:
        """Render the football pitch with players positioned according to formation."""
        from tui.pitch_view import render_pitch_text

        self.query_one("#sq-pitch-view", Static).update(
            render_pitch_text(self.squad, self.formation))

    def _refresh_transfers(self) -> None:
        query = self.query_one("#tr-search", Input).value.strip().lower()
        pos_filter = str(self.query_one("#tr-pos-filter", Select).value or "ALL")
        region_filter = str(self.query_one("#tr-region-filter", Select).value or "any")

        # Apply advanced filters
        f = self._transfer_filters
        filtered = []
        for p in self._transfer_pool:
            if pos_filter != "ALL" and p["position"] != pos_filter:
                continue
            if query and query not in p["name"].lower() and query not in p["team"].lower():
                continue
            if region_filter != "any":
                # Check if player's league is in the selected region
                player_league = p.get("league", "")
                if not self._league_in_region(player_league, region_filter):
                    continue
            if p["age"] < f["min_age"] or p["age"] > f["max_age"]:
                continue
            if p["rating"] < f["min_rating"] or p["rating"] > f["max_rating"]:
                continue
            if p["potential"] < f["min_potential"] or p["potential"] > f["max_potential"]:
                continue
            value_m = p["value"] / 1_000_000
            if value_m < f["min_value_m"] or value_m > f["max_value_m"]:
                continue
            if f["league"] != "any" and p.get("league") != f["league"]:
                continue
            if f.get("club") and f["club"].lower() not in p.get("team", "").lower():
                continue
            if f["nationality"] and f["nationality"].lower() not in str(p.get("nationality", "")).lower():
                continue
            # Contract years left - we need to check the original player
            ref = p.get("_ref")
            if ref:
                contract_years = ref.get("contract_years", 5)
                if contract_years > f["max_contract_years"]:
                    continue
            filtered.append(p)

        # Apply sorting
        sort_key = f["sort_by"]
        if sort_key == "rating_desc":
            filtered.sort(key=lambda x: x["rating"], reverse=True)
        elif sort_key == "rating_asc":
            filtered.sort(key=lambda x: x["rating"])
        elif sort_key == "value_desc":
            filtered.sort(key=lambda x: x["value"], reverse=True)
        elif sort_key == "value_asc":
            filtered.sort(key=lambda x: x["value"])
        elif sort_key == "age_asc":
            filtered.sort(key=lambda x: x["age"])
        elif sort_key == "age_desc":
            filtered.sort(key=lambda x: x["age"], reverse=True)
        elif sort_key == "potential_desc":
            filtered.sort(key=lambda x: x["potential"], reverse=True)

        self._filtered_pool = filtered

        table = self.query_one("#tr-table", DataTable)
        table.clear(columns=True)
        table.cursor_type = "row"
        table.add_columns("Name", "Pos", "Age", "OVR", "POT", "Value", "Club", "League")
        for idx, p in enumerate(self._filtered_pool[:150]):
            table.add_row(
                p["name"],
                p["position"],
                str(p["age"]),
                str(p["rating"]),
                str(p["potential"]),
                f"${p['value']/1e6:.2f}M",
                p["team"],
                p["league"],
                key=f"{idx}",
            )
        sell_opts = [(f"{p['name']} ({p['position']}, OVR {p['rating']})", p["name"]) for p in self.squad]
        self.query_one("#tr-sell-select", Select).set_options(sell_opts)

    def _league_in_region(self, league: str, region: str) -> bool:
        """Check if a league belongs to a given region."""
        if region == "Europe":
            return league in ["Premier League", "La Liga", "Bundesliga", "Serie A", "Ligue 1",
                              "Eredivisie", "Primeira Liga", "Scottish Premiership", "Belgian Pro League",
                              "Turkish Super Lig", "Russian Premier League", "Swiss Super League",
                              "Austrian Bundesliga", "Danish Superliga", "Polish Ekstraklasa",
                              "Czech First League", "Greek Super League", "Norwegian Eliteserien",
                              "Swedish Allsvenskan", "Croatian HNL", "Ukrainian Premier League"]
        elif region == "South America":
            return league in ["Brasileirão", "Argentine Primera", "Colombian Primera A", "Chilean Primera División"]
        elif region == "North America":
            return league in ["MLS", "Liga MX"]
        elif region == "Africa":
            return league in ["South African Premiership", "Egyptian Premier League"]
        elif region == "Asia":
            return league in ["J1 League", "K League 1", "Chinese Super League", "A-League"]
        return True

    def _refresh_youth_and_scouts(self) -> None:
        academy = mm._get_youth_academy(self.managed_team, self.league)
        players = academy["players"]
        self.query_one("#ya-summary", Static).update(
            f"[bold cyan]Youth Academy[/]  |  Level: [bold yellow]{academy['rating']}/5[/]  |  "
            f"Academy Fund: ${academy['budget']}M  |  Prospects: {len(players)}"
        )
        ptable = self.query_one("#ya-prospects-table", DataTable)
        ptable.clear(columns=True)
        ptable.cursor_type = "row"
        ptable.add_columns("Name", "Pos", "Age", "OVR", "POT", "Nationality")
        for p in players:
            ptable.add_row(
                p.get("name", "Unknown"),
                p.get("position", "?"),
                str(p.get("age", "?")),
                str(p.get("rating", "?")),
                str(p.get("potential", "?")),
                p.get("nationality", "-"),
            )

        scouts = mm._get_team_scouts(self.managed_team, self.league)
        stable = self.query_one("#sc-table", DataTable)
        stable.clear(columns=True)
        stable.cursor_type = "row"
        stable.add_columns("Scout", "Rating", "Experience", "Assignment", "Weeks Left")
        for s in scouts:
            stable.add_row(
                s.get("name", "Scout"),
                f"{s.get('rating', 1)}★",
                f"{s.get('experience', 1)} yrs",
                str(s.get("assignment") or "Available"),
                str(s.get("weeks_left", 0)),
            )

    def _refresh_contracts(self) -> None:
        for p in self.squad:
            mm.migrate_player_contract(p, self.managed_team)
        self._contract_order = sorted(
            self.squad, key=lambda p: (p.get("contract_years", 0), -p.get("rating", 0), p.get("name", ""))
        )
        total_wage = sum(float(p.get("weekly_wage", 0)) for p in self.squad)
        expiring = sum(1 for p in self.squad if int(p.get("contract_years", 0)) <= 1)
        self.query_one("#ct-summary", Static).update(
            f"Squad Size: [bold]{len(self.squad)}[/]  |  Weekly Wage Bill: [yellow]${total_wage:,.0f}[/]  |  "
            f"Expiring <= 1 season: [bold red]{expiring}[/]"
        )
        table = self.query_one("#ct-table", DataTable)
        table.clear(columns=True)
        table.cursor_type = "row"
        table.add_columns("Player", "Pos", "OVR", "Age", "Years Left", "Weekly Wage")
        for p in self._contract_order:
            yrs = int(p.get("contract_years", 0))
            table.add_row(
                p.get("name", "Unknown"),
                p.get("position", "-"),
                str(p.get("rating", 0)),
                str(p.get("age", 0)),
                "EXPIRING" if yrs <= 1 else f"{yrs} season(s)",
                f"${p.get('weekly_wage', 0):,.0f}",
            )

    def _refresh_stadium(self) -> None:
        self.query_one("#st-visual", Static).update(helpers.capture_stadium_visual(self.managed_team))
        comps = helpers.ensure_stadium_components(self.managed_team)
        ctable = self.query_one("#st-comp-table", DataTable)
        ctable.clear(columns=True)
        ctable.cursor_type = "row"
        ctable.add_columns("Component", "Details")
        for c in comps:
            ctable.add_row(c.name, c.display())

    def _populate_world_clubs(self, league: str) -> None:
        clubs = list(mm.real_squads.get(league, {}).keys())
        sel = self.query_one("#wt-club", Select)
        sel.set_options([(c, c) for c in clubs])
        if clubs:
            sel.value = clubs[0]

    def _refresh_world_squad(self) -> None:
        lg = self.query_one("#wt-league", Select).value
        club = self.query_one("#wt-club", Select).value
        if lg is Select.BLANK or club is Select.BLANK:
            return
        squad = mm.real_squads.get(str(lg), {}).get(str(club), [])
        avg = sum(p.get("rating", 0) for p in squad) / max(1, len(squad))
        self.query_one("#wt-summary", Static).update(
            f"[bold cyan]{club}[/] ({lg})  |  Players: {len(squad)}  |  Avg OVR: [yellow]{avg:.1f}[/]"
        )
        table = self.query_one("#wt-table", DataTable)
        table.clear(columns=True)
        table.add_columns("Name", "Pos", "Age", "OVR", "POT")
        for p in sorted(squad, key=lambda x: -x.get("rating", 0)):
            table.add_row(p["name"], p["position"], str(p.get("age", "-")), str(p["rating"]), str(p.get("potential", "-")))

    def _todays_managed_fixtures(self) -> list[dict[str, Any]]:
        today = self.state["current_date"]
        return [
            f for f in self.state["fixtures"]
            if f["date"] == today and f["status"] == "scheduled" and self.managed_team in (f["home"], f["away"])
        ]

    def _check_season_end(self) -> None:
        updates = helpers.check_and_rollover_season(self.career_data)
        if updates:
            feed = self.query_one("#cal-feed", RichLog)
            feed.write("[bold yellow]=== SEASON COMPLETE ===[/]")
            for line in updates[:15]:
                feed.write(line)
            self.notify("Season complete! Next season generated.", severity="information")
            self._refresh_transfer_pool()
            self._refresh_all()

    def _simulate_season(self) -> None:
        """Finish the whole season in one go, then show the full summary."""
        summary = season_sim.simulate_full_season(self.career_data)
        # Season growth ran for every club in real_squads; rebuild the market pool
        # so AI clubs' aged/grown players show up on the transfer market.
        self._refresh_transfer_pool()
        feed = self.query_one("#cal-feed", RichLog)
        feed.write("[bold yellow]=== SEASON SIMULATED ===[/]")
        feed.write(f"Finished {summary['final_position']} in the league. New season: {summary['new_season']}.")
        self.notify("Season simulated! Summary opened.", severity="information")
        self._refresh_all()
        self.app.push_screen(SeasonSummaryModal(summary))

    def _advance_days(self, target_days: int) -> None:
        feed = self.query_one("#cal-feed", RichLog)
        if self._todays_managed_fixtures():
            self.notify("You have a match scheduled today! Play or simulate it first.", severity="warning")
            return
        pending_events: list[dict[str, Any]] = []
        for _ in range(max(1, target_days)):
            step = helpers.career_step_day(self.state)
            for res_line in step["ai_results"][:5]:
                feed.write(res_line)
            for ev_line in step.get("events", []):
                feed.write(f"[magenta]📰 {ev_line}[/]")
            if step.get("event"):
                pending_events.append(step["event"])
            if step["managed_fixtures"]:
                f = step["managed_fixtures"][0]
                feed.write(f"[bold yellow]Matchday ({step['date']}):[/] {f['home']} vs {f['away']} ({f['competition']})")
                self.notify(f"Matchday arrived: {f['home']} vs {f['away']}", severity="information")
                break
        self._refresh_header()
        self._refresh_calendar()
        self._refresh_standings()
        self._refresh_top_scorers()
        self._refresh_squad()
        self._check_season_end()
        if pending_events:
            self._show_next_event(pending_events)

    def _show_next_event(self, events: list[dict[str, Any]]) -> None:
        event = events[0]
        rest = events[1:]

        def _after_choice(idx: int | None) -> None:
            if idx is not None:
                line = mm.apply_career_event_choice(event, idx - 1, self.state,
                                                    budget_holder=self.career_data)
                self.query_one("#cal-feed", RichLog).write(f"[yellow]➜ {line}[/]")
                self._refresh_squad()
                self._refresh_header()
            if rest:
                self._show_next_event(rest)

        self.app.push_screen(CareerEventModal(event), _after_choice)

    def _play_today(self, detailed: bool) -> None:
        todays = self._todays_managed_fixtures()
        if not todays:
            self.notify("No managed match scheduled on today's date.", severity="warning")
            return
        fixture = todays[0]
        if detailed:
            self._show_match_preview(fixture)
            return
        res = helpers.career_resolve_fixture(self.state, fixture, detailed=False)
        self._finish_matchday(fixture, res, detailed=False)

    def _apply_edited_xi(self, result: dict[str, Any] | None) -> None:
        if not result:
            return
        formation = str(result["formation"])
        slot_by_name = {name: slot for slot, name in result["xi"]}
        self.formation = formation
        for player in self.squad:
            slot = slot_by_name.get(player["name"])
            if slot:
                player["is_starting"] = True
                player["formation_position"] = slot
            else:
                player["is_starting"] = False
                player["formation_position"] = None
        self._refresh_header()
        self._refresh_squad()
        self.notify(f"Starting XI saved in {formation} — see Squad Hub / View Pitch.",
                    severity="information")

    def _show_match_preview(self, fixture: dict[str, Any]) -> None:
        """Show win probabilities + both XIs before a detailed match."""
        try:
            home_squad = find_squad(mm.real_squads, fixture["home"])
            away_squad = find_squad(mm.real_squads, fixture["away"])
        except ValueError as exc:
            self.notify(str(exc), severity="error")
            return
        managed = self.managed_team
        home_formation = self.formation if fixture["home"] == managed else "4-3-3"
        away_formation = self.formation if fixture["away"] == managed else "4-3-3"

        def _after(choice: str | None) -> None:
            if choice == "kick":
                self._play_detailed(fixture)
            elif choice == "quick":
                res = helpers.career_resolve_fixture(self.state, fixture, detailed=False)
                self._finish_matchday(fixture, res, detailed=False)

        self.app.push_screen(
            MatchPreviewModal(fixture, home_squad, away_squad, home_formation, away_formation),
            _after)

    def _play_detailed(self, fixture: dict[str, Any]) -> None:
        """Open the live tactical screen, then run the detailed match in a
        thread streaming events into it (decision events pause for the pick)."""
        self.notify("Detailed match started - watch for match events!", severity="information")
        self._detailed_fixture = fixture
        try:
            home_squad = find_squad(mm.real_squads, fixture["home"])
            away_squad = find_squad(mm.real_squads, fixture["away"])
        except ValueError as exc:
            self._detailed_fixture = None
            self.notify(str(exc), severity="error")
            return
        home_formation = self.formation if fixture["home"] == self.managed_team else "4-3-3"
        away_formation = self.formation if fixture["away"] == self.managed_team else "4-3-3"
        self._live_queue: queue.Queue = queue.Queue()
        live_screen = MatchLiveScreen(
            fixture["home"], fixture["away"],
            resolve_starting_xi(home_squad, home_formation),
            resolve_starting_xi(away_squad, away_formation),
            self._live_queue, home_formation, away_formation)
        self._live_screen = live_screen
        self.app.push_screen(live_screen, self._after_live_screen)
        self.run_worker(
            self._run_detailed_worker(fixture),
            name="detailed-match",
            group="detailed-match",
            exit_on_error=False,
        )

    def _after_live_screen(self, result) -> None:
        live_screen = getattr(self, "_live_screen", None)
        if live_screen is not None:
            live_screen.stop_web_server()
        self._live_screen = None
        fixture = getattr(self, "_detailed_fixture", None)
        self._detailed_fixture = None
        if fixture is None:
            return
        if result is None:
            self.notify("Detailed match failed or was abandoned.", severity="error")
            return
        res = helpers.finish_detailed_fixture(
            self.state, fixture, result.home_goals, result.away_goals, result.lines)
        self._finish_matchday(fixture, res, detailed=True, match_result=result)

    async def _run_detailed_worker(self, fixture: dict[str, Any]):
        self._app_loop = asyncio.get_running_loop()
        live_queue = getattr(self, "_live_queue", None)
        home_formation = self.formation if fixture["home"] == self.managed_team else "4-3-3"
        away_formation = self.formation if fixture["away"] == self.managed_team else "4-3-3"

        def _pace():
            screen = getattr(self, "_live_screen", None)
            if screen is None:
                return 1
            return 0 if screen._paused else screen._speed

        def _on_snapshot(snap):
            if live_queue is not None:
                live_queue.put(("tick", snap))

        def _tactics_poll():
            screen = getattr(self, "_live_screen", None)
            return screen.take_pending_tactics() if screen is not None else None

        return await asyncio.to_thread(
            helpers.run_detailed_match_structured,
            fixture["home"],
            fixture["away"],
            self._ask_match_choice,
            False,
            self.managed_team,
            on_event=live_queue.put if live_queue is not None else None,
            engine="spatial",
            home_formation=home_formation,
            away_formation=away_formation,
            on_snapshot=_on_snapshot if live_queue is not None else None,
            pace_fn=_pace if live_queue is not None else None,
            tactics_poll=_tactics_poll if live_queue is not None else None,
        )

    def _ask_match_choice(self, event: dict[str, Any]) -> int | None:
        """Runs in the match thread: hand the modal answer back from the app's event loop."""
        loop = getattr(self, "_app_loop", None)
        if loop is None or loop.is_closed():
            return None
        future = asyncio.run_coroutine_threadsafe(
            self.app.push_screen_wait(MatchDecisionModal(event)), loop
        )
        try:
            return future.result(timeout=180)
        except Exception:
            return None

    def on_worker_state_changed(self, event: Worker.StateChanged) -> None:
        if event.worker.name != "detailed-match":
            return
        if event.state == WorkerState.SUCCESS:
            result = event.worker.result
            live_screen = getattr(self, "_live_screen", None)
            if live_screen is not None:
                # Hand the finished result to the live screen; _after_live_screen
                # completes the matchday flow when playback finishes.
                live_screen.set_finished(result)
                return
            fixture = getattr(self, "_detailed_fixture", None)
            self._detailed_fixture = None
            if not fixture or not result:
                return
            res = helpers.finish_detailed_fixture(
                self.state, fixture, result.home_goals, result.away_goals, result.lines)
            self._finish_matchday(fixture, res, detailed=True, match_result=result)
        elif event.state == WorkerState.ERROR:
            live_screen = getattr(self, "_live_screen", None)
            if live_screen is not None:
                live_screen.set_finished(None)
                return
            self._detailed_fixture = None
            self.notify(f"Detailed match failed: {event.worker.error}", severity="error")

    def _finish_matchday(self, fixture: dict[str, Any], res: dict[str, Any], detailed: bool,
                         match_result=None) -> None:
        # Ensure today's AI fixtures also complete if any remained
        for f in self.state["fixtures"]:
            if f["date"] == self.state["current_date"] and f["status"] == "scheduled" and self.managed_team not in (f["home"], f["away"]):
                mm._career_sim_fixture(self.state, f, detailed=False)
        if self.state["current_date"] not in self.state["processed_days"]:
            self.state["processed_days"].append(self.state["current_date"])
        feed = self.query_one("#cal-feed", RichLog)
        feed.write(
            f"[bold green]FT ({fixture['competition']}):[/] {fixture['home']} {res['hg']} - {res['ag']} {fixture['away']}"
        )
        if detailed and res["lines"]:
            self.app.push_screen(
                MatchReportModal(f"{fixture['home']} {res['hg']} - {res['ag']} {fixture['away']}",
                                 res["lines"], result=match_result)
            )
        self._refresh_header()
        self._refresh_calendar()
        self._refresh_standings()
        self._refresh_top_scorers()
        self._refresh_squad()
        self._check_season_end()

    def _upgrade_stadium(self, feature: str, mult: float, base_cost: int) -> None:
        stadium = st.get_or_create_stadium(self.managed_team)
        if feature == "capacity":
            if int(stadium["level"]) >= 5:
                self.notify("Stadium capacity is already maxed (Level 5)!", severity="warning")
                return
            cost = base_cost + int(stadium["level"]) * 8
            if self.budget < cost:
                self.notify(f"Need ${cost}M (budget ${self.budget:.2f}M).", severity="error")
                return
            stadium["level"] = int(stadium["level"]) + 1
            stadium["capacity"] = int(int(stadium["capacity"]) * mult)
        else:
            cur = int(stadium.get(feature, 1))
            if cur >= 5:
                self.notify(f"{feature.replace('_', ' ').title()} is already maxed!", severity="warning")
                return
            cost = base_cost + cur * 3
            if self.budget < cost:
                self.notify(f"Need ${cost}M (budget ${self.budget:.2f}M).", severity="error")
                return
            stadium[feature] = cur + 1
        self.budget -= cost
        self.notify(f"Upgraded {feature.replace('_', ' ')} for ${cost}M!", severity="information")
        self._refresh_header()
        self._refresh_stadium()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "tr-search":
            self._refresh_transfers()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.value is Select.BLANK:
            return
        sid = event.select.id
        if sid == "standings-comp-select":
            self._refresh_standings()
        elif sid == "ts-comp-select":
            self._refresh_top_scorers()
        elif sid == "sq-formation-select":
            self.formation = str(event.value)
            mm.initialize_formation(self.squad, self.formation, user_control=False)
            self._refresh_header()
            self._refresh_squad()
        elif sid == "tr-pos-filter":
            self._refresh_transfers()
        elif sid == "tr-region-filter":
            self._refresh_transfers()
        elif sid == "wt-league":
            self._populate_world_clubs(str(event.value))
            self._refresh_world_squad()
        elif sid == "wt-club":
            self._refresh_world_squad()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        if bid == "btn-adv-day":
            self._advance_days(1)
        elif bid == "btn-adv-next":
            nxt = mm._career_next_fixture(self.state)
            if not nxt:
                self.notify("No upcoming managed fixtures.", severity="warning")
                return
            gap = (dt.date.fromisoformat(nxt["date"]) - dt.date.fromisoformat(self.state["current_date"])).days
            if gap <= 0:
                self._play_today(detailed=False)
            else:
                self._advance_days(gap)
        elif bid == "btn-play-detail":
            self._play_today(detailed=True)
        elif bid == "btn-play-quick":
            self._play_today(detailed=False)
        elif bid == "btn-sim-season":
            self._simulate_season()
        elif bid == "btn-save":
            self.action_open_save()
        elif bid == "btn-exit":
            self.action_go_back()
        elif bid == "btn-auto-xi":
            mm.initialize_formation(self.squad, self.formation, user_control=False)
            self._refresh_squad()
            self.notify("Auto-picked best Starting XI.", severity="information")
        elif bid == "btn-edit-team":
            self.app.push_screen(EditTeamModal(self.squad, self.formation), self._apply_edited_xi)
        elif bid == "btn-swap-xi":
            out_name = self.query_one("#sq-out-select", Select).value
            in_name = self.query_one("#sq-in-select", Select).value
            if out_name is Select.BLANK or out_name is Select.NULL or not out_name \
                    or in_name is Select.BLANK or in_name is Select.NULL or not in_name:
                self.notify("Select both a Starting XI player and a Bench player.", severity="warning")
                return
            p_out = next((p for p in self.squad if p["name"] == out_name), None)
            p_in = next((p for p in self.squad if p["name"] == in_name), None)
            if p_out and p_in:
                p_in["formation_position"] = p_out.get("formation_position")
                p_out["formation_position"] = None
                p_in["is_starting"] = True
                p_out["is_starting"] = False
                self._refresh_squad()
                self.notify(f"Swapped {p_out['name']} <-> {p_in['name']}", severity="information")
        elif bid == "btn-sq-renew-expiring":
            expiring = [p for p in self.squad if int(p.get("contract_years", 0)) <= 1]
            if not expiring:
                self.notify("No contracts expiring within 1 season.", severity="information")
                return
            for player in expiring:
                current_wage = int(player.get("weekly_wage", mm.estimate_weekly_wage(player)))
                expected = mm.estimate_weekly_wage(player)
                # Auto-offer: 3 years at expected wage
                years = 3
                wage = expected
                ratio = wage / max(1, expected)
                acceptance = 0.68 if ratio < 1.0 else min(0.97, 0.82 + (ratio - 1.0) * 0.15)
                if years >= 3:
                    acceptance += 0.05
                if int(player.get("age", 25)) >= 32 and years >= 3:
                    acceptance -= 0.12
                if random.random() <= max(0.05, min(0.98, acceptance)):
                    player["contract_years"] = years
                    player["weekly_wage"] = wage
                    player["contract_club"] = self.managed_team
                    player["contract_status"] = "Active"
                    player.pop("contract_last_processed_age", None)
            self.notify(f"Auto-renewed {len(expiring)} expiring contract(s).", severity="information")
            self._refresh_contracts()
            self._refresh_squad()
        elif bid == "btn-sq-renew-selected":
            idx = self.query_one("#sq-table", DataTable).cursor_row
            if idx < 0 or idx >= len(self.squad):
                self.notify("Select a player in the Squad table.", severity="warning")
                return
            # Get sorted squad to match table
            sorted_sq = sorted(self.squad, key=lambda p: (not p.get("is_starting", False), -p.get("rating", 0)))
            player = sorted_sq[idx]

            def _after_renew(res: tuple[int, int] | None) -> None:
                if not res:
                    return
                years, wage = res
                expected = mm.estimate_weekly_wage(player)
                ratio = wage / max(1, expected)
                acceptance = 0.15 if ratio < 0.70 else (0.40 if ratio < 0.85 else (0.68 if ratio < 1.0 else min(0.97, 0.82 + (ratio - 1.0) * 0.15)))
                if years >= 3:
                    acceptance += 0.05
                if int(player.get("age", 25)) >= 32 and years >= 3:
                    acceptance -= 0.12
                if random.random() <= max(0.05, min(0.98, acceptance)):
                    player["contract_years"] = years
                    player["weekly_wage"] = wage
                    player["contract_club"] = self.managed_team
                    player["contract_status"] = "Active"
                    player.pop("contract_last_processed_age", None)
                    self.notify(f"Renewed {player['name']} ({years}y @ ${wage:,}/wk).", severity="information")
                    self._refresh_contracts()
                    self._refresh_squad()
                else:
                    self.notify(f"{player['name']} rejected the renewal offer.", severity="error")

            self.app.push_screen(RenewContractModal(player), _after_renew)
        elif bid == "btn-sq-make-captain":
            name = self.query_one("#sq-desig-select", Select).value
            if name is Select.BLANK or not name:
                self.notify("Select a player from the list first.", severity="warning")
                return
            player = next((p for p in self.squad if p["name"] == name), None)
            if not player:
                self.notify("Selected player not found in squad.", severity="error")
                return
            # Exactly one captain: demote any current captain first
            if player.get("captain"):
                self.notify(f"{player['name']} is already captain.", severity="information")
                return
            for p in self.squad:
                p["captain"] = False
            player["captain"] = True
            self._refresh_squad()
            self.notify(f"👑 {player['name']} is now team captain.", severity="information")
        elif bid in ("btn-sq-pen-taker", "btn-sq-fk-taker", "btn-sq-corner-taker"):
            name = self.query_one("#sq-desig-select", Select).value
            if name is Select.BLANK or not name:
                self.notify("Select a player from the list first.", severity="warning")
                return
            player = next((p for p in self.squad if p["name"] == name), None)
            if not player:
                self.notify("Selected player not found in squad.", severity="error")
                return
            key = {
                "btn-sq-pen-taker": "penalty_taker",
                "btn-sq-fk-taker": "free_kick_taker",
                "btn-sq-corner-taker": "corner_taker",
            }[bid]
            label = {
                "penalty_taker": "Penalty Taker",
                "free_kick_taker": "Free-Kick Taker",
                "corner_taker": "Corner Taker",
            }[key]
            # A player can hold several set-piece roles; each role has one taker
            if player.get(key):
                player[key] = False
                self._refresh_squad()
                self.notify(f"{player['name']} is no longer the {label}.", severity="information")
            else:
                for p in self.squad:
                    p[key] = False
                player[key] = True
                self._refresh_squad()
                self.notify(f"⚡ {player['name']} is now the {label}.", severity="information")
        elif bid == "btn-sq-show-expiring":
            # Toggle showing only expiring contracts
            self._show_expiring_only = not getattr(self, '_show_expiring_only', False)
            self._refresh_squad()
            if self._show_expiring_only:
                self.notify("Showing only expiring contracts (<= 1 season).", severity="information")
            else:
                self.notify("Showing full squad.", severity="information")
        elif bid == "btn-view-pitch":
            self._render_pitch_view()
            self.notify("Pitch view refreshed.", severity="information")
        elif bid == "btn-adv-filters":
            def _after_adv_filters(filters: dict[str, Any] | None) -> None:
                if filters:
                    self._transfer_filters = filters
                    self._refresh_transfers()
                    self.notify("Advanced filters applied.", severity="information")
            self.app.push_screen(AdvancedFiltersModal(self._transfer_filters), _after_adv_filters)
        elif bid == "btn-buy-player":
            table = self.query_one("#tr-table", DataTable)
            row_idx = table.cursor_row
            if row_idx < 0 or row_idx >= min(150, len(self._filtered_pool)):
                self.notify("Select a transfer target first.", severity="warning")
                return
            target = self._filtered_pool[row_idx]

            def _after_buy(result: dict[str, Any] | None) -> None:
                if not result:
                    return
                if result.get("failed"):
                    self.notify(f"Negotiations collapsed — {result.get('target', target['name'])} walks away.", severity="warning")
                    target["morale"] = max(0, target.get("morale", 50) - 5)
                    self._refresh_transfers()
                    return
                if not result.get("success"):
                    target["morale"] = max(0, target.get("morale", 50) - 5)
                    self._refresh_transfers()
                    return

                fee = result["fee"]
                years = result["years"]
                wage = result["wage"]
                fee_m = fee / 1_000_000
                agent_fee_pct = result.get("agent_fee_pct", 0.0)
                sell_on_pct = result.get("sell_on_pct", 0.0)
                release_clause_m = result.get("release_clause_m", 0.0)
                payment_structure = result.get("payment_structure", "upfront")

                ok, new_budget, msg = helpers.attempt_buy_player(
                    self.squad,
                    self.budget,
                    self.managed_team,
                    target,
                    fee_m,
                    years,
                    wage,
                    agent_fee_pct=agent_fee_pct,
                    sell_on_pct=sell_on_pct,
                    release_clause_m=release_clause_m,
                    payment_structure=payment_structure,
                    pre_accepted=True,  # the modal already rolled acceptance + personal terms
                )
                self.budget = new_budget
                self.notify(msg, severity="information" if ok else "error")
                if ok:
                    bought = next((p for p in self.squad if p["name"] == target["name"]), None)
                    if bought is not None:
                        bought["morale"] = min(100, bought.get("morale", 50) + 15)
                    self._transfer_pool = [p for p in self._transfer_pool if not (p["name"] == target["name"] and p["team"] == target["team"])]
                    self._refresh_header()
                    self._refresh_squad()
                    self._refresh_transfers()
                    self._refresh_contracts()

            self.app.push_screen(TransferNegotiationModal(target, self.budget), _after_buy)
        elif bid == "btn-sell-player":
            pname = self.query_one("#tr-sell-select", Select).value
            if pname is Select.BLANK or pname is Select.NULL or not pname:
                self.notify("Select a player to sell.", severity="warning")
                return
            ok, new_budget, msg = helpers.sell_squad_player(
                self.squad, self.budget, self.managed_team, self.league, str(pname)
            )
            self.budget = new_budget
            self.notify(msg, severity="information" if ok else "error")
            if ok:
                self._transfer_pool = helpers.build_transfer_market_pool(self.managed_team)
                self._refresh_all()
        elif bid == "btn-ya-intake":
            created = mm.generate_youth_players(self.managed_team, self.league)
            self.notify(f"{len(created)} youth prospect(s) added.", severity="information")
            self._refresh_youth_and_scouts()
        elif bid == "btn-ya-upgrade":
            academy = mm._get_youth_academy(self.managed_team, self.league)
            if academy["rating"] >= 5:
                self.notify("Academy already maxed (5/5).", severity="warning")
                return
            cost = 5 + academy["rating"] * 3
            if self.budget < cost:
                self.notify(f"Need ${cost}M to upgrade academy.", severity="error")
                return
            academy["rating"] += 1
            academy["budget"] += cost
            self.budget -= cost
            self.notify(f"Youth academy upgraded to Level {academy['rating']}!", severity="information")
            self._refresh_header()
            self._refresh_youth_and_scouts()
        elif bid in ("btn-ya-promote", "btn-ya-release"):
            academy = mm._get_youth_academy(self.managed_team, self.league)
            players = academy["players"]
            idx = self.query_one("#ya-prospects-table", DataTable).cursor_row
            if idx < 0 or idx >= len(players):
                self.notify("Select a youth prospect first.", severity="warning")
                return
            prospect = players.pop(idx)
            if bid == "btn-ya-promote":
                self.squad.append(prospect.copy())
                self.notify(f"Promoted {prospect['name']} to the first team!", severity="information")
                self._refresh_squad()
                self._refresh_contracts()
            else:
                self.notify(f"Released {prospect['name']}.", severity="warning")
            self._refresh_youth_and_scouts()
        elif bid == "btn-sc-hire":
            scouts = mm._get_team_scouts(self.managed_team, self.league)
            if len(scouts) >= 5:
                self.notify("Maximum of 5 scouts reached.", severity="warning")
                return
            name = self.query_one("#sc-hire-name", Input).value.strip()
            if not name:
                self.notify("Enter a scout name.", severity="warning")
                return
            cost = random.randint(3, 7)
            if self.budget < cost:
                self.notify(f"Need ${cost}M to hire scout.", severity="error")
                return
            rating = random.randint(2, 5)
            scouts.append({"name": name, "rating": rating, "experience": random.randint(1, 10), "assignment": None, "weeks_left": 0})
            self.budget -= cost
            self.query_one("#sc-hire-name", Input).value = ""
            self.notify(f"Hired {name} ({rating}★) for ${cost}M.", severity="information")
            self._refresh_header()
            self._refresh_youth_and_scouts()
        elif bid == "btn-sc-assign":
            scouts = mm._get_team_scouts(self.managed_team, self.league)
            idx = self.query_one("#sc-table", DataTable).cursor_row
            region = str(self.query_one("#sc-region", Select).value or mm.scouting_regions[0])
            if idx < 0 or idx >= len(scouts):
                self.notify("Select a scout first.", severity="warning")
                return
            mm.assign_scout(self.managed_team, idx, region, self.league)
            self.notify(f"Assigned {scouts[idx]['name']} to {region}.", severity="information")
            self._refresh_youth_and_scouts()
        elif bid == "btn-sc-week":
            found = mm.process_scouting(self.managed_team, self.league)
            self.notify(f"Scouting week processed: {len(found)} prospect(s) found.", severity="information")
            self._refresh_youth_and_scouts()
        elif bid == "btn-sc-fire":
            scouts = mm._get_team_scouts(self.managed_team, self.league)
            idx = self.query_one("#sc-table", DataTable).cursor_row
            if idx < 0 or idx >= len(scouts):
                self.notify("Select a scout first.", severity="warning")
                return
            if scouts[idx].get("assignment"):
                self.notify("Cannot release an assigned scout.", severity="warning")
                return
            removed = scouts.pop(idx)
            self.notify(f"Released {removed['name']}.", severity="warning")
            self._refresh_youth_and_scouts()
        elif bid == "btn-ct-renew":
            idx = self.query_one("#ct-table", DataTable).cursor_row
            if idx < 0 or idx >= len(self._contract_order):
                self.notify("Select a player in the Contracts table.", severity="warning")
                return
            player = self._contract_order[idx]

            def _after_renew(res: tuple[int, int] | None) -> None:
                if not res:
                    return
                years, wage = res
                expected = mm.estimate_weekly_wage(player)
                ratio = wage / max(1, expected)
                acceptance = 0.15 if ratio < 0.70 else (0.40 if ratio < 0.85 else (0.68 if ratio < 1.0 else min(0.97, 0.82 + (ratio - 1.0) * 0.15)))
                if years >= 3:
                    acceptance += 0.05
                if int(player.get("age", 25)) >= 32 and years >= 3:
                    acceptance -= 0.12
                if random.random() <= max(0.05, min(0.98, acceptance)):
                    player["contract_years"] = years
                    player["weekly_wage"] = wage
                    player["contract_club"] = self.managed_team
                    player["contract_status"] = "Active"
                    player.pop("contract_last_processed_age", None)
                    self.notify(f"Renewed {player['name']} ({years}y @ ${wage:,}/wk).", severity="information")
                    self._refresh_contracts()
                    self._refresh_squad()
                else:
                    self.notify(f"{player['name']} rejected the renewal offer.", severity="error")

            self.app.push_screen(RenewContractModal(player), _after_renew)
        elif bid == "st-up-cap":
            self._upgrade_stadium("capacity", 1.15, 10)
        elif bid == "st-up-pitch":
            self._upgrade_stadium("pitch_quality", 1.0, 5)
        elif bid == "st-up-sound":
            self._upgrade_stadium("sound_system", 1.0, 4)
        elif bid == "st-up-screens":
            self._upgrade_stadium("screens", 1.0, 4)
        elif bid == "st-up-vip":
            self._upgrade_stadium("vip_boxes", 1.0, 6)
        elif bid == "st-up-light":
            self._upgrade_stadium("lighting", 1.0, 4)
        elif bid == "st-up-roof":
            self._upgrade_stadium("roof", 1.0, 5)
        elif bid == "st-rename-btn":
            new_name = self.query_one("#st-rename-input", Input).value.strip()
            if new_name:
                st.get_or_create_stadium(self.managed_team)["name"] = new_name
                self.query_one("#st-rename-input", Input).value = ""
                self.notify(f"Stadium renamed to {new_name}!", severity="information")
                self._refresh_stadium()
        elif bid == "st-shape-btn":
            shape = str(self.query_one("#st-shape-select", Select).value or st.stand_shapes[0])
            st.get_or_create_stadium(self.managed_team)["stand_shape"] = shape
            self.notify(f"Stand shape set to {shape}.", severity="information")
            self._refresh_stadium()
        elif bid == "st-up-comp":
            comps = helpers.ensure_stadium_components(self.managed_team)
            idx = self.query_one("#st-comp-table", DataTable).cursor_row
            if idx < 0 or idx >= len(comps):
                self.notify("Select a component row first.", severity="warning")
                return
            # Route through the charged feature upgrade (budget + caps),
            # then sync the component object's level from the stadium.
            _feature_by_component = {
                "Stand": ("capacity", 1.15, 10),
                "Roof": ("roof", 1.0, 5),
                "Lighting": ("lighting", 1.0, 4),
                "Scoreboard": ("screens", 1.0, 4),
            }
            _mapped = _feature_by_component.get(type(comps[idx]).__name__)
            if _mapped is None:
                self.notify("This component cannot be upgraded.", severity="warning")
                return
            _feature, _mult, _base_cost = _mapped
            self._upgrade_stadium(_feature, _mult, _base_cost)
            _stadium = st.get_or_create_stadium(self.managed_team)
            comps[idx].level = int(_stadium.get("level" if _feature == "capacity" else _feature, comps[idx].level))
            self._refresh_stadium()

    def action_advance_day(self) -> None:
        self._advance_days(1)

    def action_open_save(self) -> None:
        default = f"{self.managed_team.lower().replace(' ', '_')}_career.json"

        def _after_save(res: tuple[str, str] | None) -> None:
            if not res:
                return
            name, note = res
            path = helpers.save_manager_save_file(self.career_data, name, note)
            self.notify(f"Saved career to {path}", severity="information")

        self.app.push_screen(SaveCareerModal(default), _after_save)

    def action_go_back(self) -> None:
        self.app.pop_screen()
