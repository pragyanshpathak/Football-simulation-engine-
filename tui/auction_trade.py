"""Trading Centre screen (Phase 7): manager-to-manager offers.

Build an offer (players and/or cash each way), send it, and accept /
reject / counter / cancel incoming proposals. Proposals addressed to an
AI manager get an immediate AI response (accept, reject, or a counter
at its valuation); AI managers can also make an offer to you.
"""

from __future__ import annotations

import random

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, DataTable, Footer, Header, Input, Label, Select, Static

from auction.ai import AuctionAI
from auction.engine import AuctionEngine
from auction.models import Manager
from auction.trading import TradingCentre, TradingError


def _eur(amount: int) -> str:
    if abs(amount) >= 1_000_000:
        return f"€{amount / 1_000_000:,.1f}M"
    return f"€{amount:,}"


def _millions_text(amount_eur: int) -> str:
    value = amount_eur / 1_000_000
    return str(int(value)) if value == int(value) else f"{value:g}"


class AuctionTradeScreen(Screen):
    """Negotiate trades between managers of a local auction game."""

    BINDINGS = [("escape", "go_back", "Back")]

    def __init__(self, engine: AuctionEngine) -> None:
        super().__init__()
        self.engine = engine
        self.trading: TradingCentre = engine.trading or TradingCentre(engine)
        self._brains = {
            m.manager_id: AuctionAI(m, engine.settings, rng=random.Random(2000 + i))
            for i, m in enumerate(engine.managers) if m.kind == "ai"
        }
        self._rng = random.Random(1234)
        self._give_players: list[str] = []
        self._receive_players: list[str] = []
        self._counter_parent_id: str | None = None
        self._proposal_rows: list[str] = []

    # -- compose -------------------------------------------------------------

    def _manager_options(self):
        return [(f"{m.name} ({m.club_name})", m.manager_id) for m in self.engine.managers]

    def _player_options(self, manager: Manager):
        options = [(f"{p.name} • {p.rating} {p.position}", p.player_id) for p in manager.squad]
        return options or [("— no players —", "")]

    def compose(self) -> ComposeResult:
        e = self.engine
        first = e.managers[0].manager_id
        second = e.managers[1].manager_id if len(e.managers) > 1 else first
        yield Header(show_clock=True)
        with VerticalScroll():
            with Vertical(classes="panel"):
                yield Label("TRADING CENTRE", classes="panel-title")
                with Horizontal(classes="toolbar"):
                    yield Label("From:")
                    yield Select(self._manager_options(), value=first,
                                 id="at-from-select", allow_blank=False)
                    yield Label("To:")
                    yield Select(self._manager_options(), value=second,
                                 id="at-to-select", allow_blank=False)
                with Horizontal(classes="toolbar"):
                    yield Label("Cash I give (€M):")
                    yield Input("", placeholder="0", id="at-give-cash")
                    yield Label("Cash I receive (€M):")
                    yield Input("", placeholder="0", id="at-receive-cash")
                with Horizontal(classes="toolbar"):
                    yield Select(self._player_options(e.manager(first)),
                                 id="at-give-player", allow_blank=True)
                    yield Button("Add Player I Give", id="at-add-give-btn")
                    yield Select(self._player_options(e.manager(second)),
                                 id="at-receive-player", allow_blank=True)
                    yield Button("Add Player I Want", id="at-add-receive-btn")
                yield Static("", id="at-offer-summary", classes="auction-info")
                with Horizontal(classes="toolbar"):
                    yield Button("Send Proposal", variant="success", id="at-send-btn")
                    yield Button("Clear Offer", id="at-clear-btn")
                    yield Button("🤖 AI: Make Me an Offer", id="at-ai-offer-btn")
            with Vertical(classes="panel"):
                yield Label("PROPOSALS (select a row, then act)", classes="panel-title")
                yield DataTable(id="at-proposals-table")
                with Horizontal(classes="toolbar"):
                    yield Button("Accept Selected", variant="success", id="at-accept-btn")
                    yield Button("Reject Selected", id="at-reject-btn")
                    yield Button("Counter Selected", id="at-counter-btn")
                    yield Button("Cancel Mine", id="at-cancel-btn")
                    yield Button("🤖 AI Responds to Selected", id="at-ai-respond-btn")
            with Vertical(classes="panel"):
                yield Label("TRANSACTION HISTORY", classes="panel-title")
                yield DataTable(id="at-history-table")
            with Horizontal(classes="toolbar"):
                yield Button("Back to Auction", id="at-back-btn")
        yield Footer()

    def on_mount(self) -> None:
        pt = self.query_one("#at-proposals-table", DataTable)
        pt.add_columns("ID", "From", "To", "Status", "Deal")
        ht = self.query_one("#at-history-table", DataTable)
        ht.add_columns("Seq", "Event", "Proposal", "Detail")
        self._refresh_all()

    # -- helpers -----------------------------------------------------------------

    def _manager_by_id(self, manager_id: str) -> Manager:
        return self.engine.manager(manager_id)

    def _selected(self, widget_id: str) -> str:
        return str(self.query_one(widget_id, Select).value or "")

    def _parse_cash(self, widget_id: str) -> int:
        raw = str(self.query_one(widget_id, Input).value or "").strip()
        if not raw:
            return 0
        try:
            amount = int(round(float(raw) * 1_000_000))
        except ValueError:
            raise TradingError("Cash amounts must be numbers in € millions") from None
        return amount

    def _player_name(self, player_id: str) -> str:
        return self.engine.pool.get(player_id).name

    def _refresh_pickers(self) -> None:
        from_mgr = self._manager_by_id(self._selected("#at-from-select"))
        to_mgr = self._manager_by_id(self._selected("#at-to-select"))
        give_sel = self.query_one("#at-give-player", Select)
        give_sel.set_options(self._player_options(from_mgr))
        give_sel.value = from_mgr.squad[0].player_id if from_mgr.squad else ""
        recv_sel = self.query_one("#at-receive-player", Select)
        recv_sel.set_options(self._player_options(to_mgr))
        recv_sel.value = to_mgr.squad[0].player_id if to_mgr.squad else ""

    def _refresh_summary(self) -> None:
        try:
            from_mgr = self._manager_by_id(self._selected("#at-from-select"))
            to_mgr = self._manager_by_id(self._selected("#at-to-select"))
            give_cash = self.query_one("#at-give-cash", Input).value or "0"
            recv_cash = self.query_one("#at-receive-cash", Input).value or "0"
        except Exception:
            return
        give_names = ", ".join(self._player_name(pid) for pid in self._give_players) or "—"
        recv_names = ", ".join(self._player_name(pid) for pid in self._receive_players) or "—"
        counter_note = (f"  (counteroffer to {self._counter_parent_id})"
                        if self._counter_parent_id else "")
        self.query_one("#at-offer-summary", Static).update(
            f"{from_mgr.name} gives: {give_names} + €{give_cash}M   ↔   "
            f"{to_mgr.name} gives: {recv_names} + €{recv_cash}M{counter_note}")

    def _refresh_tables(self) -> None:
        pt = self.query_one("#at-proposals-table", DataTable)
        pt.clear()
        self._proposal_rows = []
        for proposal in self.trading.proposals.values():
            self._proposal_rows.append(proposal.proposal_id)
            pt.add_row(proposal.proposal_id,
                       self._manager_by_id(proposal.from_manager_id).name,
                       self._manager_by_id(proposal.to_manager_id).name,
                       proposal.status, self.trading.describe(proposal))

        ht = self.query_one("#at-history-table", DataTable)
        ht.clear()
        for event in self.trading.history[-30:]:
            ht.add_row(str(event.seq), event.kind, event.proposal_id, event.detail)

    def _refresh_all(self) -> None:
        self._refresh_pickers()
        self._refresh_summary()
        self._refresh_tables()

    def _selected_proposal(self):
        row = self.query_one("#at-proposals-table", DataTable).cursor_row
        if row is None or not (0 <= row < len(self._proposal_rows)):
            self.notify("Select a proposal row first.", severity="warning")
            return None
        return self.trading.proposals[self._proposal_rows[row]]

    def _clear_offer(self) -> None:
        self._give_players = []
        self._receive_players = []
        self._counter_parent_id = None
        self.query_one("#at-give-cash", Input).value = ""
        self.query_one("#at-receive-cash", Input).value = ""
        self._refresh_summary()

    # -- AI responses --------------------------------------------------------------

    def _ai_respond_to(self, proposal) -> None:
        brain = self._brains.get(proposal.to_manager_id)
        if brain is None:
            return
        decision = brain.decide_proposal(proposal, self.engine.pool)
        if decision == "accept":
            self.trading.accept(proposal.proposal_id, proposal.to_manager_id)
            self.notify(f"🤖 {brain.manager.name} accepted {proposal.proposal_id}!")
        elif self._rng.random() < 0.5:
            terms = brain.counter_terms(proposal, self.engine.pool)
            counter = self.trading.counter(proposal.proposal_id, proposal.to_manager_id, **terms)
            self.notify(f"🤖 {brain.manager.name} countered with {counter.proposal_id} "
                        f"— see proposals below.")
        else:
            self.trading.reject(proposal.proposal_id, proposal.to_manager_id)
            self.notify(f"🤖 {brain.manager.name} rejected {proposal.proposal_id}.")

    # -- actions ----------------------------------------------------------------------

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id in ("at-from-select", "at-to-select"):
            self._give_players = []
            self._receive_players = []
            self._counter_parent_id = None
            self._refresh_pickers()
            self._refresh_summary()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        try:
            if bid == "at-back-btn":
                self.app.pop_screen()
                return
            if bid == "at-clear-btn":
                self._clear_offer()
                return
            if bid == "at-add-give-btn":
                pid = self._selected("#at-give-player")
                if pid and pid not in self._give_players:
                    self._give_players.append(pid)
                self._refresh_summary()
                return
            if bid == "at-add-receive-btn":
                pid = self._selected("#at-receive-player")
                if pid and pid not in self._receive_players:
                    self._receive_players.append(pid)
                self._refresh_summary()
                return
            if bid == "at-send-btn":
                from_id, to_id = self._selected("#at-from-select"), self._selected("#at-to-select")
                kwargs = dict(
                    give_players=list(self._give_players),
                    give_cash_eur=self._parse_cash("#at-give-cash"),
                    receive_players=list(self._receive_players),
                    receive_cash_eur=self._parse_cash("#at-receive-cash"),
                )
                if self._counter_parent_id:
                    proposal = self.trading.counter(self._counter_parent_id, from_id, **kwargs)
                else:
                    proposal = self.trading.propose(from_id, to_id, **kwargs)
                self.notify(f"Proposal {proposal.proposal_id} sent to "
                            f"{self._manager_by_id(to_id).name}.")
                self._clear_offer()
                if proposal.to_manager_id in self._brains:
                    self._ai_respond_to(proposal)
                self._refresh_all()
                return
            if bid == "at-ai-offer-btn":
                self._ai_make_offer()
                self._refresh_all()
                return
            if bid == "at-ai-respond-btn":
                proposal = self._selected_proposal()
                if proposal is None:
                    return
                if proposal.to_manager_id not in self._brains:
                    self.notify("That proposal is not addressed to an AI manager.",
                                severity="warning")
                    return
                self._ai_respond_to(proposal)
                self._refresh_all()
                return

            proposal = self._selected_proposal()
            if proposal is None:
                return
            if bid == "at-accept-btn":
                if proposal.to_manager_id in self._brains:
                    self.notify("That manager is AI — use 'AI Responds to Selected'.",
                                severity="warning")
                    return
                self.trading.accept(proposal.proposal_id, proposal.to_manager_id)
                self.notify(f"{proposal.proposal_id} accepted — deal done!")
            elif bid == "at-reject-btn":
                if proposal.to_manager_id in self._brains:
                    self.notify("That manager is AI — use 'AI Responds to Selected'.",
                                severity="warning")
                    return
                self.trading.reject(proposal.proposal_id, proposal.to_manager_id)
                self.notify(f"{proposal.proposal_id} rejected.")
            elif bid == "at-cancel-btn":
                self.trading.cancel(proposal.proposal_id, proposal.from_manager_id)
                self.notify(f"{proposal.proposal_id} cancelled.")
            elif bid == "at-counter-btn":
                if proposal.to_manager_id in self._brains:
                    self.notify("That manager is AI — use 'AI Responds to Selected'.",
                                severity="warning")
                    return
                self._counter_parent_id = proposal.proposal_id
                self.query_one("#at-from-select", Select).value = proposal.to_manager_id
                self.query_one("#at-to-select", Select).value = proposal.from_manager_id
                self._give_players = list(proposal.receive_players)
                self._receive_players = list(proposal.give_players)
                self.query_one("#at-give-cash", Input).value = _millions_text(proposal.receive_cash_eur)
                self.query_one("#at-receive-cash", Input).value = _millions_text(proposal.give_cash_eur)
                self._refresh_pickers()
                self._refresh_summary()
                self.notify("Counteroffer loaded above — adjust cash/players, then Send Proposal.")
                return
            self._refresh_all()
        except TradingError as exc:
            self.notify(str(exc), severity="error")
            self._refresh_all()

    def _ai_make_offer(self) -> None:
        e = self.engine
        target_id = self._selected("#at-from-select")
        target = self._manager_by_id(target_id)
        if target.kind == "ai":
            humans = [m for m in e.managers if m.kind != "ai"]
            if not humans:
                self.notify("No human manager to make an offer to.", severity="warning")
                return
            target = humans[0]
        ai_managers = [m for m in e.managers if m.kind == "ai" and m.manager_id != target.manager_id]
        if not ai_managers:
            self.notify("No AI managers in this game.", severity="warning")
            return
        ai_mgr = self._rng.choice(ai_managers)
        brain = self._brains[ai_mgr.manager_id]
        terms = brain.propose_trade_terms(target, e.pool)
        if terms is None:
            self.notify(f"🤖 {ai_mgr.name} could not find a deal it wants right now.",
                        severity="warning")
            return
        proposal = self.trading.propose(ai_mgr.manager_id, target.manager_id, **terms)
        wanted = self.engine.pool.get(terms["receive_players"][0]).name
        self.notify(f"🤖 {ai_mgr.name} offers {_eur(terms['give_cash_eur'])} for {wanted} "
                    f"({proposal.proposal_id}) — accept or reject below.")

    def action_go_back(self) -> None:
        self.app.pop_screen()
