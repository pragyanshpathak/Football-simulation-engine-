"""Multiplayer Auction room, manager dashboard and stats screens (Phase 5).

Local play on one computer: a manager-chooser selects which human is
bidding right now; AI managers act automatically through the same engine
calls a human would make. Free-format lots tick on a 0.25s interval --
the engine (with its injected clock) owns the closing countdown.
"""

from __future__ import annotations

import random

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, DataTable, Footer, Header, Input, Label, Select, Static

from auction.ai import AuctionAI
from auction.engine import AuctionEngine, AuctionError
from auction.models import FORMAT_FREE, FORMAT_TURN
from auction.savegame import AuctionSaveError
from auction.savegame import load_game as load_auction_game
from auction.savegame import list_saves
from auction.savegame import save_game as save_auction_game
from auction.models import position_group
from auction.stats import compare_managers, compute_manager_stats
from tui.pitch_view import FORMATIONS, formation_slots, render_pitch_text

_GROUP_ORDER = {"GK": 0, "DEF": 1, "MID": 2, "FWD": 3}


class AuctionSaveModal(ModalScreen[str | None]):
    """Ask for a save name; empty string means 'use automatic name'."""

    def compose(self) -> ComposeResult:
        with Vertical(classes="modal-overlay"):
            with Vertical(classes="modal-dialog"):
                yield Label("SAVE AUCTION GAME", classes="modal-title")
                yield Input("", placeholder="Save name (blank = automatic)", id="asv-name")
                yield Static("Saved in Documents/FootballGameSaves/AuctionSaves",
                             classes="muted-text")
                with Horizontal(classes="toolbar"):
                    yield Button("Save", variant="success", id="asv-save-btn")
                    yield Button("Cancel", id="asv-cancel-btn")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "asv-save-btn":
            self.dismiss(str(self.query_one("#asv-name", Input).value or ""))
        elif event.button.id == "asv-cancel-btn":
            self.dismiss(None)


def _eur(amount: int | None) -> str:
    if amount is None:
        return "—"
    if abs(amount) >= 1_000_000:
        return f"€{amount / 1_000_000:,.1f}M"
    return f"€{amount:,}"


def _slot_group(slot: str) -> str:
    return "FWD" if slot == "CF" else position_group(slot)


def display_xi(squad, formation: str = "4-3-3"):
    """Best-XI assignment for pitch display from an auction squad.

    Returns (xi_dicts, bench) where xi_dicts are manager-career-style
    player dicts in formation-slot order. Slots are filled by exact
    position first, then by position group, then by any remaining player
    (highest OVR first at each step) -- so partial squads mid-auction
    still show every bought player on the pitch. Display only; the
    manual XI picker arrives with the tournament phase.
    """
    slots = formation_slots(formation)
    remaining = list(squad)
    assigned: list = [None] * len(slots)

    def pick(predicate):
        candidates = [p for p in remaining if predicate(p)]
        if not candidates:
            return None
        best = max(candidates, key=lambda p: (p.rating, p.name))
        remaining.remove(best)
        return best

    for pass_no in range(3):
        for i, slot in enumerate(slots):
            if assigned[i] is not None:
                continue
            if pass_no == 0:
                chosen = pick(lambda p, s=slot: p.position == s or (s == "CF" and p.position == "ST"))
            elif pass_no == 1:
                chosen = pick(lambda p, s=slot: p.group == _slot_group(s))
            else:
                chosen = pick(lambda p: True)
            if chosen is not None:
                assigned[i] = (slot, chosen)

    xi_dicts = [
        {"name": p.name, "rating": p.rating, "is_starting": True, "formation_position": slot}
        for slot, p in (a for a in assigned if a is not None)
    ]
    bench = sorted(remaining, key=lambda p: -p.rating)
    return xi_dicts, bench


class AuctionRoomScreen(Screen):
    """The live auction room for a local game."""

    BINDINGS = [("escape", "go_back", "Back"), ("b", "focus_bid", "Bid amount")]

    def __init__(self, engine: AuctionEngine) -> None:
        super().__init__()
        self.engine = engine
        self._brains = {
            m.manager_id: AuctionAI(m, engine.settings, rng=random.Random(1000 + i))
            for i, m in enumerate(engine.managers) if m.kind == "ai"
        }
        self._human_ids = [m.manager_id for m in engine.managers if m.kind != "ai"]
        self._notified_close: tuple[str, str] | None = None

    def compose(self) -> ComposeResult:
        e = self.engine
        yield Header(show_clock=True)
        with VerticalScroll():
            with Vertical(classes="panel"):
                yield Label("AUCTION ROOM", classes="panel-title")
                yield Static("Press 'Nominate Next Player' to start.", id="ar-player",
                             classes="auction-info")
                yield Static("", id="ar-status", classes="auction-price")
                yield Label("Bidding as (local pass-and-play chooser):")
                with Horizontal(classes="toolbar"):
                    _humans = [(f"{m.name} ({m.club_name})", m.manager_id)
                               for m in self.engine.managers if m.manager_id in self._human_ids]
                    if _humans:
                        yield Select(_humans, value=_humans[0][1],
                                     id="ar-manager-select", allow_blank=False)
                    else:
                        yield Select([("No human managers", "")], value="",
                                     id="ar-manager-select", allow_blank=True)
                    yield Input("", placeholder="Bid in € millions, e.g. 35  (Enter = place bid)",
                                id="ar-bid-amount")
                with Horizontal(classes="toolbar"):
                    yield Button("Place Bid €M", variant="success", id="ar-bid-btn")
                    yield Button("Pass", id="ar-pass-btn")
                    yield Button("Withdraw", variant="error", id="ar-withdraw-btn")
            with Horizontal(classes="toolbar"):
                yield Button("Nominate Next Player", variant="primary", id="ar-start-btn")
                yield Button("Manager Dashboard", id="ar-dashboard-btn")
                yield Button("Team Pitch View", id="ar-pitch-btn")
                yield Button("All Managers / Stats", id="ar-stats-btn")
                yield Button("Save Game", id="ar-save-btn")
                yield Button("Trading Centre", id="ar-trade-btn")
                yield Button("Tournament", id="ar-tournament-btn")
                yield Button("Back", id="ar-back-btn")
            with Vertical(classes="panel"):
                yield Label("MANAGERS", classes="panel-title")
                yield DataTable(id="ar-managers-table")
                yield Label("LOT HISTORY", classes="panel-title")
                yield DataTable(id="ar-history-table")
        yield Footer()

    def on_mount(self) -> None:
        if self._human_ids:
            self.query_one("#ar-manager-select", Select).value = self._human_ids[0]
        mt = self.query_one("#ar-managers-table", DataTable)
        mt.add_columns("Manager", "Club", "Type", "Budget left", "Spent", "Squad", "In this lot")
        ht = self.query_one("#ar-history-table", DataTable)
        ht.add_columns("Seq", "Event", "Manager", "Amount", "Player")
        self.set_interval(0.25, self._on_tick)
        self._refresh()

    # -- AI + ticking ---------------------------------------------------------

    def _process_ai(self) -> None:
        e = self.engine
        for _ in range(100):
            lot = e.current_lot
            if lot is None or lot.status in ("sold", "unsold"):
                return
            if lot.status == "awaiting_first_bid":
                brain = self._brains.get(lot.current_turn_id or "")
                if brain is None:
                    return
                before = lot.status
                brain.act_for_manager(e)
                if e.current_lot is lot and lot.status == before and lot.current_turn_id not in self._brains:
                    return
                continue
            if e.settings.format == FORMAT_TURN:
                brain = self._brains.get(lot.current_turn_id or "")
                if brain is None:
                    return
                brain.act_for_manager(e)
                continue
            # Free format: one AI round per event (start of lot / after a bid).
            for brain in self._brains.values():
                if lot.status != "active":
                    break
                brain.act_for_manager(e)
            return

    def _on_tick(self) -> None:
        e = self.engine
        lot = e.current_lot
        if lot is None or lot.status != "active" or e.settings.format != FORMAT_FREE:
            return
        e.tick()
        if lot.status in ("sold", "unsold"):
            self._notify_close(lot)
        self._refresh()

    def _notify_close(self, lot) -> None:
        key = (lot.player.player_id, lot.status)
        if self._notified_close == key:
            return
        self._notified_close = key
        if lot.status == "sold":
            winner = self.engine.manager(lot.winner_id)
            self.notify(f"Sold: {lot.player.name} to {winner.name} for {_eur(lot.winning_price_eur)}")
        else:
            self.notify(f"Unsold: {lot.player.name}", severity="warning")

    def _on_save_name(self, result: str | None) -> None:
        if result is None:  # cancelled
            return
        try:
            path = save_auction_game(self.engine, result or None)
            self.notify(f"Game saved as {path.name}")
        except (AuctionSaveError, OSError) as exc:
            self.notify(f"Save failed: {exc}", severity="error")

    # -- actions ----------------------------------------------------------------

    def _chosen_manager(self) -> str | None:
        # A chosen id: the chooser always lists human managers only.
        try:
            value = self.query_one("#ar-manager-select", Select).value
        except Exception:
            return None
        return str(value) if value else None

    def _parse_amount(self) -> int | None:
        raw = str(self.query_one("#ar-bid-amount", Input).value or "").strip()
        try:
            return int(round(float(raw) * 1_000_000))
        except ValueError:
            self.notify("Enter a bid amount in € millions, e.g. 35 or 35.5", severity="error")
            return None

    def _submit_bid(self) -> None:
        """Place a bid for the chosen manager (Bid button or Enter key)."""
        e = self.engine
        manager_id = self._chosen_manager()
        amount = self._parse_amount()
        if manager_id is None or amount is None:
            return
        lot = e.current_lot
        if lot is not None and lot.status == "awaiting_first_bid":
            e.place_first_bid(manager_id, amount)
        else:
            e.place_bid(manager_id, amount)
        self.query_one("#ar-bid-amount", Input).value = ""
        self._process_ai()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "ar-bid-amount":
            try:
                self._submit_bid()
            except AuctionError as exc:
                self.notify(str(exc), severity="error")
            self._refresh()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        e = self.engine
        bid_id = event.button.id
        try:
            if bid_id == "ar-back-btn":
                self.app.pop_screen()
            elif bid_id == "ar-start-btn":
                e.start_next_lot()
                self._process_ai()
            elif bid_id == "ar-bid-btn":
                self._submit_bid()
            elif bid_id == "ar-pass-btn":
                manager_id = self._chosen_manager()
                if manager_id is None:
                    return
                lot = e.current_lot
                if lot is not None and lot.status == "awaiting_first_bid":
                    e.pass_first_bid(manager_id)
                elif lot is not None and lot.status == "active" and e.settings.format == FORMAT_TURN:
                    e.pass_turn(manager_id)
                else:
                    self.notify("In free bidding there is no pass — just don't bid, or withdraw.",
                                severity="warning")
                    return
                self._process_ai()
            elif bid_id == "ar-withdraw-btn":
                manager_id = self._chosen_manager()
                if manager_id is None:
                    return
                e.withdraw(manager_id)
                self._process_ai()
            elif bid_id == "ar-dashboard-btn":
                self.app.push_screen(AuctionDashboardScreen(e))
            elif bid_id == "ar-pitch-btn":
                self.app.push_screen(AuctionPitchScreen(e))
            elif bid_id == "ar-stats-btn":
                self.app.push_screen(AuctionStatsScreen(e))
            elif bid_id == "ar-save-btn":
                self.app.push_screen(AuctionSaveModal(), self._on_save_name)
            elif bid_id == "ar-trade-btn":
                from tui.auction_trade import AuctionTradeScreen

                self.app.push_screen(AuctionTradeScreen(e))
            elif bid_id == "ar-tournament-btn":
                from tui.auction_tournament import AuctionTournamentScreen

                self.app.push_screen(AuctionTournamentScreen(e))
        except AuctionError as exc:
            self.notify(str(exc), severity="error")
        self._refresh()

    def action_go_back(self) -> None:
        self.app.pop_screen()

    def action_focus_bid(self) -> None:
        self.query_one("#ar-bid-amount", Input).focus()

    # -- rendering ----------------------------------------------------------------

    def _player_text(self) -> str:
        lot = self.engine.current_lot
        if lot is None:
            return ("No player on the auction block yet.\n"
                    "Press 'Nominate Next Player' — the game picks a player at random "
                    "(top players come more often) and a random manager to bid first.")
        p = lot.player
        head = (f"{p.name}   •   OVR {p.rating}   •   {p.position} ({p.group})   •   Age {p.age}\n"
                f"{p.club} — {p.league}   •   Market value (reference only): {_eur(p.value_eur)}")
        if lot.status == "sold":
            winner = self.engine.manager(lot.winner_id)
            return head + f"\nSOLD to {winner.name} ({winner.club_name}) for {_eur(lot.winning_price_eur)}"
        if lot.status == "unsold":
            return head + "\nUNSOLD — nobody bought this player. He will not return."
        return head

    def _status_text(self) -> str:
        e = self.engine
        lot = e.current_lot
        if lot is None:
            return ""
        if lot.status in ("sold", "unsold"):
            return "Auction closed for this player. Nominate the next one when ready."
        leader = e.manager(lot.leader_id) if lot.leader_id else None
        if lot.status == "awaiting_first_bid":
            cur = e.manager(lot.current_turn_id)
            return (f"Waiting for the FIRST bid from {cur.name} ({cur.club_name}) — "
                    f"he chooses the amount, or passes to the next manager.")
        price_line = f"Highest bid: {_eur(lot.current_bid_eur)} by {leader.name} ({leader.club_name})"
        if e.settings.format == FORMAT_TURN:
            cur = e.manager(lot.current_turn_id) if lot.current_turn_id else None
            turn = f"Turn: {cur.name}" if cur else ""
            return f"{price_line}   •   {turn} — bid, pass, or withdraw."
        remaining = ""
        if lot.deadline is not None:
            import time as _time

            secs = max(0.0, lot.deadline - _time.monotonic())
            remaining = f"   •   Closes in {secs:.0f}s if nobody bids"
        return price_line + remaining + "   •   Anyone can bid higher at any time."

    def _refresh(self) -> None:
        e = self.engine
        lot = e.current_lot
        self.query_one("#ar-player", Static).update(self._player_text())
        self.query_one("#ar-status", Static).update(self._status_text())
        self.query_one("#ar-start-btn", Button).disabled = bool(
            lot is not None and lot.status in ("awaiting_first_bid", "active"))

        # Preselect the human whose decision is being asked for.
        if lot is not None and lot.current_turn_id in self._human_ids:
            try:
                sel = self.query_one("#ar-manager-select", Select)
                if sel.value != lot.current_turn_id:
                    sel.value = lot.current_turn_id
            except Exception:
                pass

        mt = self.query_one("#ar-managers-table", DataTable)
        mt.clear()
        for m in e.managers:
            status = "—"
            if lot is not None and lot.status in ("awaiting_first_bid", "active"):
                if m.manager_id == lot.leader_id:
                    status = "LEADING"
                elif m.manager_id in lot.withdrawn_ids:
                    status = "Withdrawn"
                elif lot.current_turn_id == m.manager_id:
                    status = "To act"
                elif m.manager_id in lot.passed_ids:
                    status = "Passed"
                elif m.manager_id in lot.alive_ids:
                    status = "Active"
                else:
                    status = "Out (quota/budget)"
            mt.add_row(
                Text(m.name, style=f"bold {m.colour}"),
                m.club_name,
                "AI" if m.kind == "ai" else "Human",
                _eur(m.budget_eur),
                _eur(m.total_spent_eur),
                f"{len(m.squad)}/{e.settings.squad_size}",
                status,
            )

        ht = self.query_one("#ar-history-table", DataTable)
        ht.clear()
        for h in e.history[-30:]:
            player_name = h.player_id.split("::")[-1]
            mgr_name = e.manager(h.manager_id).name if h.manager_id else "—"
            ht.add_row(str(h.seq), h.kind, mgr_name, _eur(h.amount_eur), player_name)


class AuctionDashboardScreen(Screen):
    """One manager's squad/finance view, with a pass-and-play privacy cover."""

    BINDINGS = [("escape", "go_back", "Back")]

    def __init__(self, engine: AuctionEngine, manager_id: str | None = None) -> None:
        super().__init__()
        self.engine = engine
        self._current_id = manager_id or engine.managers[0].manager_id

    def compose(self) -> ComposeResult:
        e = self.engine
        yield Header(show_clock=True)
        with VerticalScroll():
            with Vertical(classes="panel"):
                yield Label("MANAGER DASHBOARD", classes="panel-title")
                yield Select(
                    [(f"{m.name} ({m.club_name})", m.manager_id) for m in e.managers],
                    value=self._current_id, id="ad-manager-select", allow_blank=False)
                yield Static("", id="ad-cover", classes="auction-cover")
                yield Button("Reveal dashboard", variant="primary", id="ad-reveal-btn")
            with Vertical(id="ad-content"):
                yield Static("", id="ad-summary", classes="stat-banner")
                with Vertical(classes="panel"):
                    yield Static("", id="ad-positions", classes="auction-info")
                    yield Static("", id="ad-stats", classes="auction-info")
                with Vertical(classes="panel"):
                    yield Label("SQUAD", classes="panel-title")
                    yield DataTable(id="ad-squad-table")
            with Horizontal(classes="toolbar"):
                yield Button("View Pitch", id="ad-pitch-btn")
                yield Button("Back to Auction", id="ad-back-btn")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#ad-squad-table", DataTable)
        table.add_columns("Player", "Pos", "OVR", "Age", "Club", "Value", "Paid")
        self._apply_manager(self._current_id)

    def _apply_manager(self, manager_id: str) -> None:
        self._current_id = manager_id
        mgr = self.engine.manager(manager_id)
        is_human = mgr.kind != "ai"
        cover = self.query_one("#ad-cover", Static)
        reveal = self.query_one("#ad-reveal-btn", Button)
        content = self.query_one("#ad-content", Vertical)
        if is_human:
            cover.update(f"🔒 Passing control to {mgr.name} ({mgr.club_name}).\n"
                         f"Press Reveal when {mgr.name} is ready — squad and budget are hidden until then.")
            cover.styles.display = "block"
            reveal.styles.display = "block"
            content.styles.display = "none"
        else:
            cover.styles.display = "none"
            reveal.styles.display = "none"
            content.styles.display = "block"
            self._refresh()

    def _refresh(self) -> None:
        e = self.engine
        mgr = e.manager(self._current_id)
        stats = compute_manager_stats(mgr, e.history, e.settings)
        sel = self.query_one("#ad-manager-select", Select)
        try:
            if sel.value != mgr.manager_id:
                sel.value = mgr.manager_id
        except Exception:
            pass
        self.query_one("#ad-summary", Static).update(
            f"{mgr.name} — {mgr.club_name}   •   {'AI' if mgr.kind == 'ai' else 'Human'}"
            f"{f' ({mgr.personality})' if mgr.personality else ''}\n"
            f"Budget left: {_eur(mgr.budget_eur)}   •   Spent: {_eur(mgr.total_spent_eur)}"
            f"   •   Squad value: {_eur(stats.squad_value_eur)}"
            f"   •   Players: {len(mgr.squad)}/{e.settings.squad_size}")
        counts, gaps, mins = stats.positional_counts, stats.positional_gaps, e.settings.positional_minimums
        self.query_one("#ad-positions", Static).update(
            f"Positions — GK {counts['GK']}/{mins['GK']}   DEF {counts['DEF']}/{mins['DEF']}   "
            f"MID {counts['MID']}/{mins['MID']}   FWD {counts['FWD']}/{mins['FWD']}"
            + (f"   •   Still needed: " + ", ".join(f"{g} ×{n}" for g, n in gaps.items() if n) if any(gaps.values()) else "   •   Minimums met ✔"))
        biggest = (f"{stats.biggest_purchase[0]} ({_eur(stats.biggest_purchase[1])})"
                   if stats.biggest_purchase else "—")
        bargain = stats.best_bargain
        bargain_text = (f"{bargain[0]} — paid {_eur(bargain[1])} vs value {_eur(bargain[2])} "
                        f"(saved {_eur(bargain[3])})" if bargain else "—")
        self.query_one("#ad-stats", Static).update(
            f"Auctions won: {stats.auctions_won}   •   Bids placed: {stats.bids_placed}"
            f"   •   Lots took part in: {stats.lots_participated}\n"
            f"Biggest purchase: {biggest}   •   Best bargain: {bargain_text}")

        table = self.query_one("#ad-squad-table", DataTable)
        table.clear()
        for p in sorted(mgr.squad, key=lambda p: (_GROUP_ORDER.get(p.group, 9), -p.rating, p.name)):
            table.add_row(p.name, p.position, str(p.rating), str(p.age), p.club,
                          _eur(p.value_eur), _eur(p.sold_price_eur))

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "ad-manager-select" and event.value:
            self._apply_manager(str(event.value))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "ad-pitch-btn":
            self.app.push_screen(AuctionPitchScreen(self.engine, self._current_id))
        elif event.button.id == "ad-reveal-btn":
            self.query_one("#ad-cover", Static).styles.display = "none"
            event.button.styles.display = "none"
            self.query_one("#ad-content", Vertical).styles.display = "block"
            self._refresh()
        elif event.button.id == "ad-back-btn":
            self.app.pop_screen()

    def action_go_back(self) -> None:
        self.app.pop_screen()


class AuctionStatsScreen(Screen):
    """All-managers comparison table."""

    BINDINGS = [("escape", "go_back", "Back")]

    def __init__(self, engine: AuctionEngine) -> None:
        super().__init__()
        self.engine = engine

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with VerticalScroll():
            with Vertical(classes="panel"):
                yield Label("ALL MANAGERS — COMPARISON", classes="panel-title")
                yield DataTable(id="as-table")
            with Horizontal(classes="toolbar"):
                yield Button("Back to Auction", id="as-back-btn")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#as-table", DataTable)
        table.add_columns("Manager", "Club", "Type", "Spent", "Budget left",
                          "Squad value", "Players", "Won", "Bids", "Biggest buy", "Best bargain")
        for s in compare_managers(self.engine.managers, self.engine.history, self.engine.settings):
            biggest = (f"{s.biggest_purchase[0]} {_eur(s.biggest_purchase[1])}"
                       if s.biggest_purchase else "—")
            bargain = (f"{s.best_bargain[0]} (saved {_eur(s.best_bargain[3])})"
                       if s.best_bargain else "—")
            table.add_row(
                Text(s.name, style=f"bold {s.colour}"), s.club_name, s.kind,
                _eur(s.total_spent_eur), _eur(s.remaining_budget_eur),
                _eur(s.squad_value_eur), f"{s.squad_size_current}/{self.engine.settings.squad_size}",
                str(s.auctions_won), str(s.bids_placed), biggest, bargain)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "as-back-btn":
            self.app.pop_screen()

    def action_go_back(self) -> None:
        self.app.pop_screen()


class AuctionLoadScreen(Screen):
    """List saved auction games and resume one (Phase 6)."""

    BINDINGS = [("escape", "go_back", "Back")]

    def __init__(self) -> None:
        super().__init__()
        self._entries: list[dict] = []

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with VerticalScroll():
            with Vertical(classes="panel"):
                yield Label("LOAD SAVED AUCTION", classes="panel-title")
                yield DataTable(id="al-table")
            with Horizontal(classes="toolbar"):
                yield Button("Load Selected", variant="success", id="al-load-btn")
                yield Button("Back", id="al-back-btn")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#al-table", DataTable)
        table.add_columns("File", "Saved", "Managers", "Style", "Status")
        self._entries = list_saves()
        for entry in self._entries:
            status = entry["error"] or "OK"
            table.add_row(entry["filename"], str(entry["saved_on"]),
                          str(entry["manager_count"]), str(entry["format"]), status)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "al-back-btn":
            self.app.pop_screen()
        elif event.button.id == "al-load-btn":
            if not self._entries:
                self.notify("No saved auction games found.", severity="warning")
                return
            row = self.query_one("#al-table", DataTable).cursor_row
            if row is None or not (0 <= row < len(self._entries)):
                self.notify("Select a save row first.", severity="warning")
                return
            entry = self._entries[row]
            if entry["error"]:
                self.notify(f"Cannot load corrupt save: {entry['error']}", severity="error")
                return
            try:
                engine = load_auction_game(entry["path"])
            except AuctionSaveError as exc:
                self.notify(str(exc), severity="error")
                return
            self.app.push_screen(AuctionRoomScreen(engine))

    def action_go_back(self) -> None:
        self.app.pop_screen()


class AuctionPitchScreen(Screen):
    """Pitch view of any manager's bought players (best XI auto-picked).

    Works mid-auction with partial squads: every bought player is shown,
    in his natural slot where possible. Manual XI selection arrives with
    the tournament phase. Any manager's team can be viewed here.
    """

    BINDINGS = [("escape", "go_back", "Back")]

    def __init__(self, engine: AuctionEngine, manager_id: str | None = None) -> None:
        super().__init__()
        self.engine = engine
        self._current_id = manager_id or engine.managers[0].manager_id

    def compose(self) -> ComposeResult:
        e = self.engine
        yield Header(show_clock=True)
        with VerticalScroll():
            with Vertical(classes="panel"):
                yield Label("TEAM PITCH VIEW", classes="panel-title")
                with Horizontal(classes="toolbar"):
                    yield Select(
                        [(f"{m.name} ({m.club_name})", m.manager_id) for m in e.managers],
                        value=self._current_id, id="ap-manager-select", allow_blank=False)
                    yield Select([(f, f) for f in FORMATIONS], value="4-3-3",
                                 id="ap-formation-select", allow_blank=False)
                yield Static("", id="ap-caption", classes="auction-info")
                yield Static("", id="ap-pitch")
                yield Static("", id="ap-bench", classes="auction-info")
            with Horizontal(classes="toolbar"):
                yield Button("Back", id="ap-back-btn")
        yield Footer()

    def on_mount(self) -> None:
        self._refresh()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "ap-manager-select" and event.value:
            self._current_id = str(event.value)
        self._refresh()

    def _refresh(self) -> None:
        e = self.engine
        mgr = e.manager(self._current_id)
        formation = str(self.query_one("#ap-formation-select", Select).value or "4-3-3")
        xi_dicts, bench = display_xi(mgr.squad, formation)
        self.query_one("#ap-caption", Static).update(
            f"{mgr.name} ({mgr.club_name}) — {len(mgr.squad)} player(s) bought so far. "
            f"Pitch shows the best XI in {formation} from those players.")
        self.query_one("#ap-pitch", Static).update(render_pitch_text(xi_dicts, formation))
        if not mgr.squad:
            bench_text = "No players bought yet."
        elif bench:
            bench_text = "Not in the XI: " + ", ".join(
                f"{p.name} ({p.rating} {p.position})" for p in bench)
        else:
            bench_text = "Bench: — (every bought player is in the XI)"
        self.query_one("#ap-bench", Static).update(bench_text)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "ap-back-btn":
            self.app.pop_screen()

    def action_go_back(self) -> None:
        self.app.pop_screen()
