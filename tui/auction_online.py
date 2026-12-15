"""Online/LAN auction lobby and room screens (Phase 9).

The lobby collects your manager identity and connection details, then
creates a private room, joins one by code, or enters matchmaking. The
room screen renders server snapshots only -- all rules, timers and
budgets are enforced by the authoritative server.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, DataTable, Footer, Header, Input, Label, Select, Static

from auction.models import FORMAT_FREE, FORMAT_TURN
from auction.net.client import AuctionClient
from auction.net.server import AuctionServer
from tui.auction_setup import COLOURS


def _local_ip() -> str:
    """Best-guess LAN IP of this computer (for telling friends where to join)."""
    import socket as _socket

    try:
        return _socket.gethostbyname(_socket.gethostname())
    except OSError:
        return "127.0.0.1"


def _eur(amount) -> str:
    if amount is None:
        return "—"
    if abs(amount) >= 1_000_000:
        return f"€{amount / 1_000_000:,.1f}M"
    return f"€{amount:,}"


class AuctionOnlineMenuScreen(Screen):
    BINDINGS = [("escape", "go_back", "Back")]

    def __init__(self) -> None:
        super().__init__()
        self._embedded_server: AuctionServer | None = None

    def on_unmount(self) -> None:
        if self._embedded_server is not None:
            self._embedded_server.stop()
            self._embedded_server = None

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with VerticalScroll():
            with Vertical(classes="panel"):
                yield Label("ONLINE / LAN AUCTION", classes="panel-title")
                yield Static(
                    "Creating a room on THIS computer starts the server automatically\n"
                    "inside the game — just press Create Private Room. Friends on the\n"
                    "same network then join with your computer's IP, this port, and\n"
                    "the room code shown. (A dedicated server can also be run with:\n"
                    "python -m auction.net.server --port 9999)\n"
                    "Quick Matchmaking waits for 2 humans, then fills seats with AI.",
                    classes="auction-info")
                with Horizontal(classes="toolbar"):
                    yield Label("Server IP:")
                    yield Input("127.0.0.1", id="ao-host", classes="au-setting-input")
                    yield Label("Port:")
                    yield Input("9999", id="ao-port", classes="au-setting-input-sm")
                with Horizontal(classes="toolbar"):
                    yield Label("Your manager name:")
                    yield Input("Manager 1", id="ao-name", classes="au-in-name")
                    yield Label("Club name:")
                    yield Input("FC Alpha", id="ao-club", classes="au-in-club")
                    yield Select([(c, c) for c in COLOURS], value="red",
                                 id="ao-colour", allow_blank=False, classes="au-sel-colour")
                with Horizontal(classes="toolbar"):
                    yield Label("Total managers (incl. AI seats):")
                    yield Select([(str(i), str(i)) for i in range(2, 9)], value="2",
                                 id="ao-total", allow_blank=False, classes="au-sel-kind")
                    yield Label("Style:")
                    yield Select([("Free bidding", FORMAT_FREE), ("Turn by turn", FORMAT_TURN)],
                                 value=FORMAT_FREE, id="ao-format", allow_blank=False,
                                 classes="au-sel-kind")
                with Horizontal(classes="toolbar"):
                    yield Label("Budget (€M):")
                    yield Input("250", id="ao-budget", classes="au-setting-input")
                    yield Label("Squad size:")
                    yield Input("18", id="ao-squad-size", classes="au-setting-input-sm")
                    yield Label("Closing wait (sec):")
                    yield Input("60", id="ao-closing", classes="au-setting-input-sm")
                    yield Label("Minimum OVR:")
                    yield Input("80", id="ao-min-rating", classes="au-setting-input-sm")
                with Horizontal(classes="toolbar"):
                    yield Button("Create Private Room", variant="success", id="ao-create-btn")
                    yield Button("Quick Matchmaking", variant="primary", id="ao-match-btn")
                with Horizontal(classes="toolbar"):
                    yield Label("Room code:")
                    yield Input("", placeholder="e.g. K7P2QX", id="ao-code",
                                classes="au-setting-input")
                    yield Button("Join Private Room", id="ao-join-btn")
                yield Static("", id="ao-error", classes="error-text")
            with Horizontal(classes="toolbar"):
                yield Button("Back", id="ao-back-btn")
        yield Footer()

    def _error(self, message: str) -> None:
        self.query_one("#ao-error", Static).update(f"⚠ {message}")

    @staticmethod
    def _is_local(host: str) -> bool:
        if host in ("127.0.0.1", "localhost", "::1", "0.0.0.0"):
            return True
        try:
            import socket as _socket

            return host == _socket.gethostbyname(_socket.gethostname())
        except OSError:
            return False

    def _connect(self, for_create: bool = False) -> AuctionClient | None:
        host = str(self.query_one("#ao-host", Input).value or "127.0.0.1").strip()
        try:
            port = int(str(self.query_one("#ao-port", Input).value or "").strip())
        except ValueError:
            self._error("Port must be a number.")
            return None
        try:
            client = AuctionClient(host, port, timeout=10)
            client.connect()
        except OSError:
            # No server listening there. When creating a room on this very
            # computer, start the embedded server automatically instead of
            # making the host run a separate terminal command.
            if not (for_create and self._is_local(host)):
                self._error(
                    f"No server at {host}:{port}. The host must create a room "
                    f"first (or run: python -m auction.net.server --port {port}).")
                return None
            server = AuctionServer(host="0.0.0.0", port=port or 9999)
            try:
                server.start()
            except OSError as exc:
                self._error(f"Could not start a server on port {server.port}: {exc}")
                return None
            self._embedded_server = server
            self._error(f"Started a server on this computer (port {server.port}). "
                        f"Friends join with your computer's IP address.")
            try:
                client = AuctionClient(host, server.port, timeout=10)
                client.connect()
            except OSError as exc:
                self._error(f"Started server but could not connect to it: {exc}")
                server.stop()
                self._embedded_server = None
                return None
        client.send({
            "type": "hello",
            "name": str(self.query_one("#ao-name", Input).value or "Manager"),
            "club_name": str(self.query_one("#ao-club", Input).value or "FC"),
            "colour": str(self.query_one("#ao-colour", Select).value or "white"),
        })
        return client

    def _settings(self) -> dict:
        def _float(widget_id, label):
            raw = str(self.query_one(widget_id, Input).value or "").strip()
            try:
                return float(raw)
            except ValueError:
                raise ValueError(f"{label} must be a number") from None

        def _int(widget_id, label):
            raw = str(self.query_one(widget_id, Input).value or "").strip()
            try:
                return int(raw)
            except ValueError:
                raise ValueError(f"{label} must be a whole number") from None

        return {
            "format": str(self.query_one("#ao-format", Select).value),
            "budget_per_manager_eur": int(round(_float("#ao-budget", "Budget") * 1_000_000)),
            "squad_size": _int("#ao-squad-size", "Squad size"),
            "closing_wait_seconds": _float("#ao-closing", "Closing wait"),
            "min_nomination_rating": _int("#ao-min-rating", "Minimum OVR"),
        }

    def _wait_welcome(self, client: AuctionClient):
        msg = client.wait_for(lambda m: m.get("type") in ("welcome", "error"), timeout=15)
        if msg is None:
            self._error("Timed out waiting for the server. Is the host running?")
            client.close()
            return None
        if msg.get("type") == "error":
            self._error(msg.get("message", "Server error"))
            client.close()
            return None
        return msg

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        if bid == "ao-back-btn":
            self.app.pop_screen()
            return
        if bid not in ("ao-create-btn", "ao-join-btn", "ao-match-btn"):
            return
        try:
            settings = self._settings() if bid != "ao-join-btn" else {}
            total = int(self.query_one("#ao-total", Select).value)
        except (ValueError, TypeError) as exc:
            self._error(str(exc))
            return
        client = self._connect(for_create=(bid == "ao-create-btn"))
        if client is None:
            return
        if bid == "ao-create-btn":
            client.send({"type": "create_room", "total_managers": total, "settings": settings})
        elif bid == "ao-join-btn":
            code = str(self.query_one("#ao-code", Input).value or "").strip().upper()
            if not code:
                self._error("Enter a room code to join.")
                client.close()
                return
            client.send({"type": "join_room", "code": code})
        else:
            client.send({"type": "matchmaking", "total_managers": total,
                         "humans_wanted": 2, "settings": settings})
        welcome = self._wait_welcome(client)
        if welcome is None:
            if self._embedded_server is not None:
                self._embedded_server.stop()
                self._embedded_server = None
            return
        room_screen = AuctionOnlineRoomScreen(
            client, welcome, embedded_server=self._embedded_server)
        self._embedded_server = None  # ownership passes to the room screen
        self.app.push_screen(room_screen)

    def action_go_back(self) -> None:
        self.app.pop_screen()


class AuctionOnlineRoomScreen(Screen):
    BINDINGS = [("escape", "go_back", "Back"), ("b", "focus_bid", "Bid amount")]

    def __init__(self, client: AuctionClient, welcome: dict,
                 embedded_server: AuctionServer | None = None) -> None:
        super().__init__()
        self.client = client
        self.welcome = welcome
        self._embedded_server = embedded_server

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with VerticalScroll():
            with Vertical(classes="panel"):
                yield Label("ONLINE AUCTION ROOM", classes="panel-title")
                yield Static("", id="aor-status", classes="auction-price")
                yield Static("Connecting…", id="aor-player", classes="auction-info")
                yield Static("", id="aor-price", classes="auction-price")
                with Horizontal(classes="toolbar"):
                    yield Input("", placeholder="Your bid in € millions  (Enter = bid)",
                                id="aor-bid-amount", classes="au-setting-input")
                    yield Button("Place Bid €M", variant="success", id="aor-bid-btn")
                    yield Button("Pass", id="aor-pass-btn")
                    yield Button("Withdraw", variant="error", id="aor-withdraw-btn")
                with Horizontal(classes="toolbar"):
                    yield Button("Start Next Lot", variant="primary", id="aor-start-btn")
                    yield Button("Leave Room", id="aor-back-btn")
            with Vertical(classes="panel"):
                yield Label("MANAGERS", classes="panel-title")
                yield DataTable(id="aor-managers-table")
                yield Label("AUCTION HISTORY", classes="panel-title")
                yield DataTable(id="aor-history-table")
        yield Footer()

    def on_mount(self) -> None:
        mt = self.query_one("#aor-managers-table", DataTable)
        mt.add_columns("Manager", "Club", "Type", "Budget left", "Squad", "In this lot")
        ht = self.query_one("#aor-history-table", DataTable)
        ht.add_columns("Seq", "Event", "Manager", "Amount", "Player")
        self.set_interval(0.25, self._poll)
        if self.client.last_state is not None:
            self._render_state(self.client.last_state)

    def on_unmount(self) -> None:
        self.client.close()
        if self._embedded_server is not None:
            self._embedded_server.stop()
            self._embedded_server = None

    def _poll(self) -> None:
        for msg in self.client.drain_states():
            if msg.get("type") == "error":
                self.notify(str(msg.get("message", "Server error")), severity="error")
            elif msg.get("type") == "notice":
                self.notify(str(msg.get("message", "")), severity="warning")
            elif msg.get("type") == "state":
                self._render_state(msg.get("state") or {})

    def _render_state(self, state: dict) -> None:
        if not state:
            return
        your_id = state.get("your_manager_id") or self.welcome.get("manager_id")
        managers = {m["manager_id"]: m for m in state.get("managers", [])}
        you = managers.get(your_id, {})
        hosting_note = (f"   •   🎮 You are hosting — friends join with IP "
                        f"{_local_ip()}:{self.client.port} + room code "
                        f"{state.get('room_code', self.welcome.get('room_code', '?'))}"
                        if self._embedded_server is not None else "")
        self.query_one("#aor-status", Static).update(
            f"Room {state.get('room_code', self.welcome.get('room_code', '?'))}   •   "
            f"You are {you.get('name', '?')} ({you.get('club_name', '?')})   •   "
            f"Your budget: {_eur(you.get('budget_eur'))}{hosting_note}")

        lot = state.get("lot")
        player_static = self.query_one("#aor-player", Static)
        price_static = self.query_one("#aor-price", Static)
        if lot is None:
            player_static.update("No player is on auction right now. "
                                 "Press 'Start Next Lot' when ready.")
            price_static.update("")
        else:
            p = lot["player"]
            player_static.update(
                f"{p['name']}   •   OVR {p['rating']}   •   {p['position']} ({p['group']})"
                f"   •   Age {p['age']}\n{p['club']} — {p['league']}"
                f"   •   Market value (reference): {_eur(p['value_eur'])}")
            if lot["status"] == "sold":
                winner = managers.get(lot.get("winner_id") or "", {})
                price_static.update(
                    f"SOLD to {winner.get('name', '?')} for {_eur(lot.get('winning_price_eur'))}")
            elif lot["status"] == "unsold":
                price_static.update("UNSOLD — nobody bought this player.")
            elif lot["status"] == "awaiting_first_bid":
                cur = managers.get(lot.get("current_turn_id") or "", {})
                price_static.update(
                    f"Waiting for the FIRST bid from {cur.get('name', '?')} "
                    f"({cur.get('club_name', '?')}) — he chooses the amount, or passes.")
            else:
                leader = managers.get(lot.get("leader_id") or "", {})
                text = (f"Highest bid: {_eur(lot.get('current_bid_eur'))} by "
                        f"{leader.get('name', '?')} ({leader.get('club_name', '?')})")
                remaining = lot.get("deadline_remaining_seconds")
                if remaining is not None:
                    text += f"   •   Closes in {remaining:.0f}s if nobody bids"
                price_static.update(text)

        mt = self.query_one("#aor-managers-table", DataTable)
        mt.clear()
        for m in state.get("managers", []):
            status = "—"
            if lot and lot["status"] in ("awaiting_first_bid", "active"):
                if m["manager_id"] == lot.get("leader_id"):
                    status = "LEADING"
                elif m["manager_id"] in lot.get("withdrawn_ids", []):
                    status = "Withdrawn"
                elif lot.get("current_turn_id") == m["manager_id"]:
                    status = "To act"
                elif m["manager_id"] in lot.get("alive_ids", []):
                    status = "Active"
            you_mark = " ★YOU" if m["manager_id"] == your_id else ""
            mt.add_row(f"{m['name']}{you_mark}", m["club_name"], m["kind"],
                       _eur(m["budget_eur"]), f"{len(m['squad'])}/{state.get('settings', {}).get('squad_size', '?')}",
                       status)

        ht = self.query_one("#aor-history-table", DataTable)
        ht.clear()
        for h in state.get("history", [])[-25:]:
            mgr = managers.get(h.get("manager_id") or "", {})
            ht.add_row(str(h.get("seq")), h.get("kind", ""),
                       mgr.get("name", "—"), _eur(h.get("amount_eur")),
                       str(h.get("player_id", "")).split("::")[-1])

    def _send_bid(self) -> None:
        raw = str(self.query_one("#aor-bid-amount", Input).value or "").strip()
        try:
            amount = int(round(float(raw) * 1_000_000))
        except ValueError:
            self.notify("Enter a bid amount in € millions, e.g. 35", severity="error")
            return
        self.client.send({"type": "bid", "amount_eur": amount,
                          "bid_id": self.client.new_bid_id()})
        self.query_one("#aor-bid-amount", Input).value = ""

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "aor-bid-amount":
            self._send_bid()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        try:
            if bid == "aor-bid-btn":
                self._send_bid()
            elif bid == "aor-pass-btn":
                self.client.send({"type": "pass"})
            elif bid == "aor-withdraw-btn":
                self.client.send({"type": "withdraw"})
            elif bid == "aor-start-btn":
                self.client.send({"type": "start_lot"})
            elif bid == "aor-back-btn":
                self._leave()
        except OSError as exc:
            self.notify(f"Connection problem: {exc}", severity="error")

    def _leave(self) -> None:
        self.client.close()
        self.app.pop_screen()

    def action_go_back(self) -> None:
        self._leave()

    def action_focus_bid(self) -> None:
        self.query_one("#aor-bid-amount", Input).focus()
