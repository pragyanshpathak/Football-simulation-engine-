"""HTTP bridge + static frontend for the browser auction (Phase 12).

Stdlib only (``http.server``). Browser sessions are bridged 1:1 to
internal ``AuctionClient`` connections against an embedded
``AuctionServer`` running on an ephemeral localhost port, so the web
layer contains no game rules of its own.
"""

from __future__ import annotations

import json
import random
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from auction.ai import AuctionAI
from auction.net.client import AuctionClient
from auction.net.server import AuctionServer
from auction.tournament import Tournament, TournamentError, TournamentSettings
from auction.trading import TradingCentre, TradingError

STATIC_INDEX = Path(__file__).parent / "static" / "index.html"


class WebSessionError(ValueError):
    pass


class BrowserAuctionApp:
    """Owns the internal game server and browser sessions."""

    def __init__(self, save_dir=None):
        self.internal = AuctionServer(host="127.0.0.1", port=0, save_dir=save_dir)
        self.sessions: dict[str, AuctionClient] = {}
        self._lock = threading.Lock()

    def start(self) -> None:
        self.internal.start()

    def stop(self) -> None:
        with self._lock:
            clients = list(self.sessions.values())
            self.sessions.clear()
        for client in clients:
            client.close()
        self.internal.stop()

    @property
    def port(self) -> int:
        return self.internal.port

    def create_session(self, mode: str, payload: dict) -> dict:
        client = AuctionClient("127.0.0.1", self.internal.port, timeout=10)
        try:
            client.connect()
            client.send({
                "type": "hello",
                "name": str(payload.get("name") or "Manager"),
                "club_name": str(payload.get("club_name") or "FC"),
                "colour": str(payload.get("colour") or "white"),
            })
            if mode == "create":
                client.send({"type": "create_room",
                             "total_managers": int(payload.get("total_managers", 4)),
                             "settings": payload.get("settings") or {}})
            elif mode == "join":
                client.send({"type": "join_room",
                             "code": str(payload.get("code") or "").upper()})
            elif mode == "matchmaking":
                client.send({"type": "matchmaking",
                             "total_managers": int(payload.get("total_managers", 4)),
                             "humans_wanted": 2,
                             "settings": payload.get("settings") or {}})
            else:
                raise WebSessionError(f"Unknown session mode: {mode!r}")
            msg = client.wait_for(lambda m: m.get("type") in ("welcome", "error"), timeout=15)
            if msg is None:
                raise WebSessionError("Timed out waiting for the game server.")
            if msg.get("type") == "error":
                raise WebSessionError(str(msg.get("message", "Server error")))
        except WebSessionError:
            client.close()
            raise
        except (OSError, ValueError) as exc:
            client.close()
            raise WebSessionError(str(exc)) from None
        session_id = uuid.uuid4().hex
        with self._lock:
            self.sessions[session_id] = client
        return {
            "session_id": session_id,
            "manager_id": msg.get("manager_id"),
            "token": msg.get("token"),
            "room_code": msg.get("room_code"),
        }

    def _client(self, session_id: str) -> AuctionClient:
        with self._lock:
            client = self.sessions.get(session_id or "")
        if client is None:
            raise KeyError("Unknown or expired session — please rejoin the room.")
        return client

    def get_state(self, session_id: str) -> dict:
        client = self._client(session_id)
        events = [m for m in client.drain_states()
                  if m.get("type") in ("error", "notice")]
        return {
            "state": client.last_state,
            "events": events,
            "welcome": {
                "manager_id": (client.welcome or {}).get("manager_id"),
                "room_code": (client.welcome or {}).get("room_code"),
            },
        }

    def action(self, session_id: str, payload: dict) -> None:
        client = self._client(session_id)
        mtype = payload.get("type")
        if mtype == "bid":
            amount = payload.get("amount_eur")
            if isinstance(amount, float) and amount.is_integer():
                amount = int(amount)
            if isinstance(amount, bool) or not isinstance(amount, int):
                raise WebSessionError("Bid amount must be a whole number of euros.")
            client.send({"type": "bid", "amount_eur": amount,
                         "bid_id": str(payload.get("bid_id") or uuid.uuid4().hex)})
        elif mtype in ("pass", "withdraw", "start_lot"):
            client.send({"type": mtype})
        else:
            raise WebSessionError(f"Unknown action: {mtype!r}")

    def _room_for(self, client: AuctionClient):
        code = (client.welcome or {}).get("room_code")
        room = self.internal.rooms.get(code or "")
        if room is None:
            raise WebSessionError("Your room no longer exists on the server.")
        return room

    def _ai_respond(self, room, trading: TradingCentre, proposal) -> None:
        brain = room.brains.get(proposal.to_manager_id)
        if brain is None:
            mgr = room.engine.manager(proposal.to_manager_id)
            if mgr.kind != "ai":
                return
            brain = AuctionAI(mgr, room.engine.settings, rng=random.Random(9000 + len(room.brains)))
            room.brains[proposal.to_manager_id] = brain
        if brain.decide_proposal(proposal, room.engine.pool) == "accept":
            trading.accept(proposal.proposal_id, proposal.to_manager_id)
        elif random.random() < 0.5:
            trading.counter(proposal.proposal_id, proposal.to_manager_id,
                            **brain.counter_terms(proposal, room.engine.pool))
        else:
            trading.reject(proposal.proposal_id, proposal.to_manager_id)

    def trade_action(self, session_id: str, payload: dict) -> None:
        client = self._client(session_id)
        room = self._room_for(client)
        manager_id = (client.welcome or {}).get("manager_id")
        engine = room.engine
        trading = engine.trading or TradingCentre(engine)
        action = payload.get("action")
        try:
            with room.lock:
                if action == "propose":
                    terms = dict(
                        give_players=list(payload.get("give_players") or []),
                        give_cash_eur=int(payload.get("give_cash_eur") or 0),
                        receive_players=list(payload.get("receive_players") or []),
                        receive_cash_eur=int(payload.get("receive_cash_eur") or 0),
                    )
                    parent = payload.get("counter_parent_id")
                    if parent:
                        proposal = trading.counter(str(parent), manager_id, **terms)
                    else:
                        proposal = trading.propose(
                            manager_id, str(payload.get("to_manager_id") or ""), **terms)
                    if engine.manager(proposal.to_manager_id).kind == "ai":
                        self._ai_respond(room, trading, proposal)
                elif action == "accept":
                    trading.accept(str(payload.get("proposal_id")), manager_id)
                elif action == "reject":
                    trading.reject(str(payload.get("proposal_id")), manager_id)
                elif action == "cancel":
                    trading.cancel(str(payload.get("proposal_id")), manager_id)
                elif action == "ai_respond":
                    proposal = trading.proposals.get(str(payload.get("proposal_id")))
                    if proposal is None:
                        raise WebSessionError("Unknown proposal.")
                    self._ai_respond(room, trading, proposal)
                elif action == "ai_offer":
                    target = engine.manager(manager_id)
                    ais = [m for m in engine.managers
                           if m.kind == "ai" and m.manager_id != manager_id]
                    if not ais:
                        raise WebSessionError("No AI managers in this room.")
                    ai_mgr = random.choice(ais)
                    brain = room.brains.get(ai_mgr.manager_id) or AuctionAI(
                        ai_mgr, engine.settings, rng=random.Random(9100 + len(room.brains)))
                    room.brains[ai_mgr.manager_id] = brain
                    terms = brain.propose_trade_terms(target, engine.pool)
                    if terms is None:
                        raise WebSessionError(f"{ai_mgr.name} could not find a deal it wants right now.")
                    trading.propose(ai_mgr.manager_id, manager_id, **terms)
                else:
                    raise WebSessionError(f"Unknown trade action: {action!r}")
                self.internal._after_change(room)
        except TradingError as exc:
            raise WebSessionError(str(exc)) from None

    def tournament_action(self, session_id: str, payload: dict) -> None:
        client = self._client(session_id)
        room = self._room_for(client)
        manager_id = (client.welcome or {}).get("manager_id")
        engine = room.engine
        action = payload.get("action")
        try:
            with room.lock:
                if action == "create":
                    settings = TournamentSettings(
                        format=str(payload.get("format") or "league"),
                        double_round_robin=bool(payload.get("double_round_robin", True)),
                        group_size=int(payload.get("group_size") or 4),
                    )
                    Tournament.create(engine, settings)
                else:
                    tournament = engine.tournament
                    if tournament is None:
                        raise WebSessionError("No tournament yet — create one first.")
                    if action == "set_xi":
                        tournament.set_starting_xi(
                            manager_id, str(payload.get("formation") or "4-3-3"),
                            [str(x) for x in (payload.get("xi_player_ids") or [])])
                    elif action == "play":
                        tournament.play_fixture(str(payload.get("fixture_id") or ""),
                                                detailed=bool(payload.get("detailed")))
                    elif action == "sim_all":
                        tournament.sim_all_remaining()
                    else:
                        raise WebSessionError(f"Unknown tournament action: {action!r}")
                self.internal._after_change(room)
        except TournamentError as exc:
            raise WebSessionError(str(exc)) from None

    def leave(self, session_id: str) -> None:
        with self._lock:
            client = self.sessions.pop(session_id or "", None)
        if client is not None:
            client.close()


def make_handler(app: BrowserAuctionApp):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):  # keep console quiet
            pass

        def _send_json(self, obj: dict, status: int = 200) -> None:
            body = json.dumps(obj).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                data = json.loads(raw.decode("utf-8") or "{}")
            except (ValueError, UnicodeDecodeError):
                return {}
            return data if isinstance(data, dict) else {}

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path in ("/", "/index.html"):
                try:
                    body = STATIC_INDEX.read_bytes()
                except OSError:
                    self._send_json({"error": "Frontend file missing."}, 500)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if parsed.path == "/api/state":
                session_id = (parse_qs(parsed.query).get("session_id") or [""])[0]
                try:
                    self._send_json(app.get_state(session_id))
                except KeyError as exc:
                    self._send_json({"error": str(exc)}, 404)
                return
            self._send_json({"error": "Not found."}, 404)

        def do_POST(self):
            parsed = urlparse(self.path)
            payload = self._read_json()
            try:
                if parsed.path == "/api/session":
                    mode = str(payload.get("mode") or "create")
                    result = app.create_session(mode, payload)
                    self._send_json(result)
                elif parsed.path == "/api/action":
                    app.action(str(payload.get("session_id") or ""), payload)
                    self._send_json({"ok": True})
                elif parsed.path == "/api/trade":
                    app.trade_action(str(payload.get("session_id") or ""), payload)
                    self._send_json({"ok": True})
                elif parsed.path == "/api/tournament":
                    app.tournament_action(str(payload.get("session_id") or ""), payload)
                    self._send_json({"ok": True})
                elif parsed.path == "/api/leave":
                    app.leave(str(payload.get("session_id") or ""))
                    self._send_json({"ok": True})
                else:
                    self._send_json({"error": "Not found."}, 404)
            except WebSessionError as exc:
                self._send_json({"error": str(exc)}, 400)
            except KeyError as exc:
                self._send_json({"error": str(exc)}, 404)
            except Exception as exc:  # keep the server alive on bad input
                self._send_json({"error": f"Server error: {exc}"}, 500)

    return Handler


def main(argv=None) -> None:  # pragma: no cover - manual CLI path
    import argparse

    parser = argparse.ArgumentParser(description="FIFA-69 browser auction server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--save-dir", default=None)
    args = parser.parse_args(argv)

    app = BrowserAuctionApp(save_dir=args.save_dir)
    app.start()
    server = ThreadingHTTPServer((args.host, args.port), make_handler(app))
    url = f"http://{args.host}:{server.server_address[1]}"
    print(f"Browser auction running at {url}", flush=True)
    print("Share with friends away from home: run a tunnel to this address, e.g.", flush=True)
    print(f"  cloudflared tunnel --url {url}", flush=True)
    print("then send them the https link + your room code. Ctrl+C to stop.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        app.stop()


if __name__ == "__main__":
    main()
