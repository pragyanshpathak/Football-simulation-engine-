"""Authoritative multiplayer auction server (Phase 9).

One TCP listener, newline-delimited JSON. The server owns the auction
engine (bids, budgets, ownership, timers) -- clients render snapshots
and send intents. Rooms are private (6-character codes) or formed by
public matchmaking (queue until enough humans, AI fill the rest).

Disconnect behaviour: a human manager who drops is temporarily taken
over by an AI brain under the same engine rules; reconnecting with the
welcome token reclaims the manager. Duplicate bids are deduped by a
client-supplied ``bid_id``. After each lot closes the room autosaves
to ``AuctionSaves/online_<CODE>.json``.

Run directly:  python -m auction.net.server --port 9999
"""

from __future__ import annotations

import dataclasses
import json
import random
import secrets
import socket
import string
import threading
import time
import uuid
from dataclasses import dataclass, field

from auction.ai import PERSONALITY_TACTICAL, AuctionAI
from auction.engine import AuctionEngine, AuctionError
from auction.models import FORMAT_FREE, AuctionSettings
from auction.net.protocol import decode_message, encode_message, snapshot
from auction.savegame import save_game as save_auction_game
from auction.trading import TradingCentre

AI_PERSONALITIES_CYCLE = ["aggressive", "bargain_hunter", "youth_specialist",
                          "tactical", "opportunist"]


@dataclass(eq=False)
class ClientConn:
    sock: socket.socket
    send_lock: threading.Lock = field(default_factory=threading.Lock)
    manager_id: str | None = None
    room_code: str | None = None
    profile: dict = field(default_factory=dict)
    closed: bool = False


@dataclass
class Room:
    code: str
    engine: AuctionEngine
    host_id: str
    clients: dict = field(default_factory=dict)      # manager_id -> ClientConn
    tokens: dict = field(default_factory=dict)       # manager_id -> token
    brains: dict = field(default_factory=dict)       # manager_id -> AuctionAI
    lock: threading.RLock = field(default_factory=threading.RLock)
    version: int = 0
    last_snapshot_key: str | None = None
    seen_bid_ids: set = field(default_factory=set)
    saved_lots: set = field(default_factory=set)
    takeover: set = field(default_factory=set)
    ai_price_seen: tuple | None = None
    closed: bool = False
    tick_thread: threading.Thread | None = None


class AuctionServer:
    def __init__(self, host: str = "0.0.0.0", port: int = 9999, save_dir=None):
        self.host = host
        self.port = port
        self.save_dir = save_dir
        self.listener: socket.socket | None = None
        self.rooms: dict[str, Room] = {}
        self._all_conns: set = set()
        self._handler_threads: set = set()
        self._rooms_lock = threading.Lock()
        self._matchmaking: list[dict] = []
        self._stopped = threading.Event()

    # -- lifecycle -----------------------------------------------------------

    def start(self) -> None:
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind((self.host, self.port))
        self.listener.listen(16)
        self.port = self.listener.getsockname()[1]
        threading.Thread(target=self._accept_loop, daemon=True, name="auction-accept").start()

    def serve_forever(self) -> None:  # pragma: no cover - manual CLI path
        self.start()
        print(f"Auction server listening on {self.host}:{self.port} (Ctrl+C to stop)", flush=True)
        try:
            while not self._stopped.is_set():
                time.sleep(3600)
        except KeyboardInterrupt:
            self.stop()

    def stop(self) -> None:
        self._stopped.set()
        if self.listener is not None:
            try:
                self.listener.close()
            except OSError:
                pass
        with self._rooms_lock:
            rooms = list(self.rooms.values())
        for room in rooms:
            room.closed = True
            for conn in list(room.clients.values()):
                self._close_conn(conn)
        for conn in list(self._all_conns):
            self._close_conn(conn)
        # Join worker threads so no autosave/broadcast writes land after
        # stop() returns (callers may delete save directories immediately).
        current = threading.current_thread()
        for room in rooms:
            if room.tick_thread is not None and room.tick_thread is not current:
                room.tick_thread.join(timeout=2)
        for thread in list(self._handler_threads):
            if thread is not current:
                thread.join(timeout=2)

    # -- connection handling ---------------------------------------------------

    def _accept_loop(self):
        while not self._stopped.is_set():
            try:
                sock, _addr = self.listener.accept()
            except OSError:
                return
            conn = ClientConn(sock=sock)
            self._all_conns.add(conn)
            thread = threading.Thread(target=self._handle_client, args=(conn,),
                                      daemon=True, name="auction-client")
            self._handler_threads.add(thread)
            thread.start()

    @staticmethod
    def _close_conn(conn: ClientConn) -> None:
        conn.closed = True
        try:
            conn.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            conn.sock.close()
        except OSError:
            pass

    def _send(self, conn: ClientConn, obj: dict) -> None:
        if conn.closed:
            return
        try:
            with conn.send_lock:
                conn.sock.sendall(encode_message(obj))
        except OSError:
            conn.closed = True

    def _handle_client(self, conn: ClientConn) -> None:
        try:
            with conn.sock.makefile("rb") as fh:
                for line in fh:
                    if conn.closed:
                        break
                    if not line.strip():
                        continue
                    try:
                        msg = decode_message(line)
                    except Exception:
                        self._send(conn, {"type": "error", "message": "Malformed message"})
                        continue
                    try:
                        self._dispatch(conn, msg)
                    except AuctionError as exc:
                        self._send(conn, {"type": "error", "message": str(exc)})
                    except Exception as exc:  # never kill the room on one bad message
                        self._send(conn, {"type": "error", "message": f"Server error: {exc}"})
        except OSError:
            pass
        finally:
            self._all_conns.discard(conn)
            self._handler_threads.discard(threading.current_thread())
            self._disconnect(conn)

    def _dispatch(self, conn: ClientConn, msg: dict) -> None:
        mtype = msg.get("type")
        if mtype == "hello":
            conn.profile = {
                "name": str(msg.get("name") or "Manager"),
                "club_name": str(msg.get("club_name") or msg.get("club") or "FC"),
                "colour": str(msg.get("colour") or "white"),
            }
            return
        if conn.room_code is None:
            if mtype == "create_room":
                self._handle_create(conn, msg)
            elif mtype == "join_room":
                self._handle_join(conn, msg)
            elif mtype == "matchmaking":
                self._handle_matchmaking(conn, msg)
            elif mtype == "reconnect":
                self._handle_reconnect(conn, msg)
            elif mtype == "ping":
                self._send(conn, {"type": "pong"})
            else:
                self._send(conn, {"type": "error", "message": "Say hello / create or join a room first"})
            return
        room = self.rooms.get(conn.room_code)
        if room is None:
            self._send(conn, {"type": "error", "message": "Room no longer exists"})
            return
        if mtype == "ping":
            self._send(conn, {"type": "pong"})
        elif mtype in ("start_lot", "bid", "pass", "withdraw"):
            self._handle_room_action(conn, room, msg)
        else:
            self._send(conn, {"type": "error", "message": f"Unknown message type: {mtype!r}"})

    def _disconnect(self, conn: ClientConn) -> None:
        conn.closed = True
        room_code, manager_id = conn.room_code, conn.manager_id
        if not room_code or not manager_id:
            return
        room = self.rooms.get(room_code)
        if room is None:
            return
        with room.lock:
            if room.clients.get(manager_id) is not conn:
                return  # already replaced by a reconnect
            del room.clients[manager_id]
            mgr = room.engine.manager(manager_id)
            if mgr.kind == "human":
                # AI takeover until the human reconnects with their token.
                mgr.kind = "ai"
                if not mgr.personality:
                    mgr.personality = PERSONALITY_TACTICAL
                room.takeover.add(manager_id)
                room.brains[manager_id] = AuctionAI(
                    mgr, room.engine.settings, rng=random.Random(7000 + len(room.takeover)))
                self._process_ai(room)
            self._after_change(room)

    # -- room setup --------------------------------------------------------------

    @staticmethod
    def _settings_from(raw) -> AuctionSettings:
        if not isinstance(raw, dict):
            return AuctionSettings()
        fields = {f.name for f in dataclasses.fields(AuctionSettings)}
        return AuctionSettings(**{k: v for k, v in raw.items() if k in fields})

    def _new_code(self) -> str:
        alphabet = string.ascii_uppercase + string.digits
        with self._rooms_lock:
            while True:
                code = "".join(secrets.choice(alphabet) for _ in range(6))
                if code not in self.rooms:
                    return code

    def _register(self, room: Room, conn: ClientConn, manager_id: str) -> str:
        token = uuid.uuid4().hex
        room.clients[manager_id] = conn
        room.tokens[manager_id] = token
        conn.manager_id = manager_id
        conn.room_code = room.code
        return token

    def _welcome(self, conn: ClientConn, room: Room, manager_id: str, token: str) -> None:
        self._send(conn, {"type": "welcome", "manager_id": manager_id, "token": token,
                          "room_code": room.code, "is_host": manager_id == room.host_id})

    def _make_room(self, code: str, settings: AuctionSettings, specs: list[dict]) -> Room:
        engine = AuctionEngine.create(settings, specs)
        TradingCentre(engine)  # register so saves/state include trading
        room = Room(code=code, engine=engine, host_id=specs[0]["manager_id"])
        for mgr in engine.managers:
            if mgr.kind == "ai":
                room.brains[mgr.manager_id] = AuctionAI(
                    mgr, settings, rng=random.Random(3000 + len(room.brains)))
        with self._rooms_lock:
            self.rooms[code] = room
        tick = threading.Thread(target=self._tick_loop, args=(room,), daemon=True,
                                name=f"auction-tick-{code}")
        room.tick_thread = tick
        tick.start()
        return room

    @staticmethod
    def _ai_specs(start: int, count: int) -> list[dict]:
        specs = []
        for i in range(count):
            n = start + i
            specs.append({
                "manager_id": f"m{n}", "name": f"AI Manager {n}",
                "club_name": f"AI FC {n}", "kind": "ai",
                "personality": AI_PERSONALITIES_CYCLE[(n - 2) % len(AI_PERSONALITIES_CYCLE)],
                "colour": "cyan",
            })
        return specs

    def _handle_create(self, conn: ClientConn, msg: dict) -> None:
        total = int(msg.get("total_managers", 2))
        if not 2 <= total <= 8:
            self._send(conn, {"type": "error", "message": "total_managers must be 2-8"})
            return
        ai_seats = int(msg.get("ai_seats", total - 1))
        ai_seats = max(0, min(ai_seats, total - 1))
        settings = self._settings_from(msg.get("settings"))
        profile = conn.profile
        specs = [{
            "manager_id": "m1",
            "name": str(msg.get("name") or profile.get("name") or "Manager"),
            "club_name": str(msg.get("club_name") or profile.get("club_name") or "FC"),
            "colour": str(msg.get("colour") or profile.get("colour") or "white"),
            "kind": "human",
        }] + self._ai_specs(2, total - 1)
        # ai_seats is informational at creation: all non-host slots start as
        # AI seats that later humans can claim by joining with the code.
        _ = ai_seats
        room = self._make_room(self._new_code(), settings, specs)
        with room.lock:
            token = self._register(room, conn, "m1")
            self._welcome(conn, room, "m1", token)
            self._after_change(room)

    def _handle_join(self, conn: ClientConn, msg: dict) -> None:
        code = str(msg.get("code") or msg.get("room_code") or "").upper().strip()
        room = self.rooms.get(code)
        if room is None:
            self._send(conn, {"type": "error", "message": f"No room with code {code!r}"})
            return
        with room.lock:
            slot = next((m for m in room.engine.managers if m.kind == "ai"), None)
            if slot is None:
                self._send(conn, {"type": "error", "message": "Room is full (no seat to take)"})
                return
            profile = conn.profile
            slot.kind = "human"
            slot.personality = None
            slot.name = str(msg.get("name") or profile.get("name") or slot.name)
            slot.club_name = str(msg.get("club_name") or profile.get("club_name") or slot.club_name)
            slot.colour = str(msg.get("colour") or profile.get("colour") or slot.colour)
            room.brains.pop(slot.manager_id, None)
            room.takeover.discard(slot.manager_id)
            token = self._register(room, conn, slot.manager_id)
            self._welcome(conn, room, slot.manager_id, token)
            self._after_change(room)

    def _handle_matchmaking(self, conn: ClientConn, msg: dict) -> None:
        entry = {
            "conn": conn,
            "profile": dict(conn.profile),
            "name": str(msg.get("name") or conn.profile.get("name") or "Manager"),
            "club_name": str(msg.get("club_name") or conn.profile.get("club_name") or "FC"),
            "colour": str(msg.get("colour") or conn.profile.get("colour") or "white"),
            "total_managers": int(msg.get("total_managers", 4)),
            "humans_wanted": int(msg.get("humans_wanted", 2)),
            "settings": msg.get("settings") or {},
        }
        with self._rooms_lock:
            self._matchmaking.append(entry)
            first = self._matchmaking[0]
            if len(self._matchmaking) < first["humans_wanted"]:
                self._send(conn, {"type": "notice", "message": "In matchmaking queue…"})
                return
            queued = self._matchmaking[: first["humans_wanted"]]
            del self._matchmaking[: first["humans_wanted"]]
        settings = self._settings_from(first["settings"])
        total = max(first["total_managers"], len(queued))
        specs = []
        for i, q in enumerate(queued):
            specs.append({
                "manager_id": f"m{i + 1}", "name": q["name"], "club_name": q["club_name"],
                "colour": q["colour"], "kind": "human",
            })
        specs += self._ai_specs(len(queued) + 1, total - len(queued))
        room = self._make_room(self._new_code(), settings, specs)
        with room.lock:
            for i, q in enumerate(queued):
                mid = f"m{i + 1}"
                token = self._register(room, q["conn"], mid)
                self._welcome(q["conn"], room, mid, token)
            self._after_change(room)

    def _handle_reconnect(self, conn: ClientConn, msg: dict) -> None:
        code = str(msg.get("room_code") or msg.get("code") or "").upper().strip()
        manager_id = str(msg.get("manager_id") or "")
        token = str(msg.get("token") or "")
        room = self.rooms.get(code)
        if room is None:
            self._send(conn, {"type": "error", "message": "Room not found"})
            return
        with room.lock:
            if room.tokens.get(manager_id) != token:
                self._send(conn, {"type": "error", "message": "Invalid reconnect token"})
                return
            mgr = room.engine.manager(manager_id)
            old = room.clients.get(manager_id)
            if old is not None and old is not conn:
                self._close_conn(old)
            mgr.kind = "human"
            mgr.personality = None
            room.takeover.discard(manager_id)
            room.brains.pop(manager_id, None)
            new_token = self._register(room, conn, manager_id)
            self._welcome(conn, room, manager_id, new_token)
            self._after_change(room)

    # -- game actions -------------------------------------------------------------

    def _brain_for(self, room: Room, manager_id: str):
        if manager_id in room.brains:
            return room.brains[manager_id]
        mgr = room.engine.manager(manager_id)
        if mgr.kind != "ai":
            return None
        brain = AuctionAI(mgr, room.engine.settings, rng=random.Random(5000 + len(room.brains)))
        room.brains[manager_id] = brain
        return brain

    def _process_ai(self, room: Room) -> None:
        e = room.engine
        for _ in range(100):
            lot = e.current_lot
            if lot is None or lot.status in ("sold", "unsold"):
                return
            if lot.status == "awaiting_first_bid":
                brain = self._brain_for(room, lot.current_turn_id or "")
                if brain is None:
                    return
                brain.act_for_manager(e)
                continue
            if e.settings.format != FORMAT_FREE:
                brain = self._brain_for(room, lot.current_turn_id or "")
                if brain is None:
                    return
                brain.act_for_manager(e)
                continue
            for mgr in e.managers:
                if lot.status != "active":
                    break
                brain = self._brain_for(room, mgr.manager_id)
                if brain is not None:
                    brain.act_for_manager(e)
            return

    def _handle_room_action(self, conn: ClientConn, room: Room, msg: dict) -> None:
        e = room.engine
        with room.lock:
            if room.clients.get(conn.manager_id) is not conn:
                self._send(conn, {"type": "error", "message": "You are not connected to this room"})
                return
            mtype = msg.get("type")
            if mtype == "start_lot":
                e.start_next_lot()
            elif mtype == "bid":
                bid_id = str(msg.get("bid_id") or "")
                if bid_id and bid_id in room.seen_bid_ids:
                    self._send(conn, {"type": "notice", "message": "Duplicate bid ignored."})
                    return
                amount = msg.get("amount_eur")
                if isinstance(amount, float) and amount.is_integer():
                    amount = int(amount)
                lot = e.current_lot
                if lot is not None and lot.status == "awaiting_first_bid":
                    e.place_first_bid(conn.manager_id, amount)
                else:
                    e.place_bid(conn.manager_id, amount)
                if bid_id:
                    room.seen_bid_ids.add(bid_id)
            elif mtype == "pass":
                lot = e.current_lot
                if lot is not None and lot.status == "awaiting_first_bid":
                    e.pass_first_bid(conn.manager_id)
                else:
                    e.pass_turn(conn.manager_id)
            elif mtype == "withdraw":
                e.withdraw(conn.manager_id)
            self._process_ai(room)
            self._after_change(room)

    # -- state broadcast / autosave ---------------------------------------------------

    def _after_change(self, room: Room) -> None:
        body = snapshot(room.engine, room.code, 0)
        key = json.dumps(body, sort_keys=True)
        if key == room.last_snapshot_key:
            return
        room.version += 1
        room.last_snapshot_key = key
        body["version"] = room.version
        lot = room.engine.current_lot
        if lot is not None and lot.status in ("sold", "unsold"):
            save_key = (lot.player.player_id, lot.status)
            if save_key not in room.saved_lots:
                room.saved_lots.add(save_key)
                try:
                    save_auction_game(room.engine, name=f"online_{room.code}",
                                      save_dir=self.save_dir)
                except Exception:
                    pass
        for mid, conn in list(room.clients.items()):
            personalized = dict(body)
            personalized["your_manager_id"] = mid
            self._send(conn, {"type": "state", "state": personalized})

    def _tick_loop(self, room: Room) -> None:
        while not room.closed and not self._stopped.is_set():
            time.sleep(0.25)
            with room.lock:
                lot = room.engine.current_lot
                if lot is None or lot.status != "active":
                    continue
                room.engine.tick()
                if room.engine.settings.format == FORMAT_FREE and lot.status == "active":
                    price_key = (lot.player.player_id, lot.current_bid_eur)
                    if price_key != room.ai_price_seen:
                        self._process_ai(room)
                        lot = room.engine.current_lot
                        room.ai_price_seen = (lot.player.player_id, lot.current_bid_eur) if lot else None
                self._after_change(room)


def main(argv=None) -> None:  # pragma: no cover - manual CLI path
    import argparse

    parser = argparse.ArgumentParser(description="FIFA-69 auction server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=9999)
    parser.add_argument("--save-dir", default=None)
    args = parser.parse_args(argv)
    AuctionServer(host=args.host, port=args.port, save_dir=args.save_dir).serve_forever()


if __name__ == "__main__":
    main()
