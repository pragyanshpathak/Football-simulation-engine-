import json
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from auction.web.server import BrowserAuctionApp, make_handler

SMALL_SETTINGS = {
    "format": "free", "squad_size": 2,
    "min_goalkeepers": 0, "min_defenders": 0,
    "min_midfielders": 0, "min_forwards": 0,
    "min_nomination_rating": 0,
    "budget_per_manager_eur": 50_000_000,
    "closing_wait_seconds": 2,
}


def http_json(method, url, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode())


class BrowserAuctionWebTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.app = BrowserAuctionApp(save_dir=self._tmp.name)
        self.app.start()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.app))
        self.port = self.server.server_address[1]
        import threading
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.app.stop()
        self._tmp.cleanup()

    def _session(self, mode="create", **extra):
        payload = {"mode": mode, "name": "Web Host", "club_name": "FC Web",
                   "colour": "red", "total_managers": 2, "settings": SMALL_SETTINGS}
        payload.update(extra)
        status, data = http_json("POST", self.base + "/api/session", payload)
        self.assertEqual(status, 200, data)
        return data

    def _state(self, session_id):
        status, data = http_json("GET", f"{self.base}/api/state?session_id={session_id}")
        self.assertEqual(status, 200, data)
        return data

    def test_index_serves_lobby_and_room_ui(self):
        with urllib.request.urlopen(self.base + "/", timeout=10) as resp:
            html = resp.read().decode()
        self.assertIn("MULTIPLAYER AUCTION", html)
        self.assertIn("bid-btn", html)
        self.assertIn("room-code", html)
        self.assertIn("squad-manager-select", html)
        self.assertIn("squad-groups", html)
        self.assertIn('value="2" selected>2 — you + 1 seat', html)
        self.assertIn("squad-pitch", html)
        self.assertIn("squad-formation-select", html)
        self.assertIn("PITCH_POSITIONS", html)
        self.assertIn("quota is full", html)
        self.assertIn("fifa69_session_id", html)
        self.assertIn("trade-send-btn", html)
        self.assertIn("tournament-create-btn", html)
        self.assertIn("stats-body", html)

    def test_create_session_start_lot_and_bid(self):
        # Two web sessions (host + joined guest, no AI seats left) keep
        # prices deterministic for assertions.
        created = self._session()
        self.assertEqual(len(created["room_code"]), 6)
        sid = created["session_id"]
        guest = self._session(mode="join", code=created["room_code"], name="Web Guest")
        sessions = {created["manager_id"]: sid, guest["manager_id"]: guest["session_id"]}

        status, _ = http_json("POST", self.base + "/api/action",
                              {"session_id": sid, "type": "start_lot"})
        self.assertEqual(status, 200)

        deadline = time.time() + 10
        state = None
        attempt = 0
        while time.time() < deadline:
            data = self._state(sid)
            state = data["state"]
            lot = state["lot"]
            if lot and lot["status"] == "active":
                break
            if lot and lot["status"] == "awaiting_first_bid":
                attempt += 1
                actor_sid = sessions[lot["current_turn_id"]]
                http_json("POST", self.base + "/api/action",
                          {"session_id": actor_sid, "type": "bid",
                           "amount_eur": 2_000_000, "bid_id": f"web-first-{attempt}"})
            time.sleep(0.2)
        self.assertIsNotNone(state)
        self.assertIsNotNone(state["lot"])
        self.assertEqual(state["lot"]["status"], "active")
        self.assertEqual(len(state["managers"]), 2)

        # The other human outbids by exactly +1M with a known bid id.
        leader = state["lot"]["leader_id"]
        bidder_id = next(m for m in sessions if m != leader)
        target = state["lot"]["current_bid_eur"] + 1_000_000
        http_json("POST", self.base + "/api/action",
                  {"session_id": sessions[bidder_id], "type": "bid",
                   "amount_eur": target, "bid_id": "web-dup"})
        deadline = time.time() + 10
        while time.time() < deadline:
            state = self._state(sid)["state"]
            if state["lot"] and state["lot"]["current_bid_eur"] == target:
                break
            time.sleep(0.2)
        self.assertEqual(state["lot"]["current_bid_eur"], target)

        # Resending the same bid_id is deduped by the game server.
        http_json("POST", self.base + "/api/action",
                  {"session_id": sessions[bidder_id], "type": "bid",
                   "amount_eur": target + 5_000_000, "bid_id": "web-dup"})
        time.sleep(0.5)
        data = self._state(sessions[bidder_id])
        events = [e for e in data["events"] if e.get("type") == "notice"]
        self.assertTrue(events, "duplicate bid should produce a notice event")
        self.assertEqual(self._state(sid)["state"]["lot"]["current_bid_eur"], target)

    def test_join_unknown_room_returns_error(self):
        status, data = http_json("POST", self.base + "/api/session",
                                  {"mode": "join", "code": "ZZZZZZ",
                                   "name": "Lost", "club_name": "FC Lost"})
        self.assertEqual(status, 400)
        self.assertIn("No room", data["error"])

    def _give_player(self, code, manager_id, player):
        engine = self.app.internal.rooms[code].engine
        player.status = "sold"
        player.sold_to_manager_id = manager_id
        engine.manager(manager_id).squad.append(player)
        return engine

    def test_trade_flow_via_http(self):
        host = self._session()
        guest = self._session(mode="join", code=host["room_code"], name="Web Guest")
        engine = self._give_player(host["room_code"], host["manager_id"],
                                   self.app.internal.rooms[host["room_code"]].engine.pool.players[0])
        pid = engine.pool.players[0].player_id

        status, data = http_json("POST", self.base + "/api/trade", {
            "session_id": guest["session_id"], "action": "propose",
            "to_manager_id": host["manager_id"], "give_cash_eur": 15_000_000,
            "receive_players": [pid]})
        self.assertEqual(status, 200, data)
        state = self._state(host["session_id"])["state"]
        proposals = state["trades"]["proposals"]
        self.assertEqual(len(proposals), 1)
        self.assertEqual(proposals[0]["status"], "pending")

        status, data = http_json("POST", self.base + "/api/trade", {
            "session_id": host["session_id"], "action": "accept",
            "proposal_id": proposals[0]["proposal_id"]})
        self.assertEqual(status, 200, data)
        state = self._state(guest["session_id"])["state"]
        self.assertEqual(state["trades"]["proposals"][0]["status"], "accepted")
        guest_mgr = next(m for m in state["managers"] if m["manager_id"] == guest["manager_id"])
        self.assertIn(pid, [p["player_id"] for p in guest_mgr["squad"]])

    def test_tournament_via_http(self):
        host = self._session()
        guest = self._session(mode="join", code=host["room_code"], name="Web Guest")
        code = host["room_code"]
        engine = self.app.internal.rooms[code].engine
        pool = list(engine.pool.players)
        for mgr, players in ((host["manager_id"], pool[:2]), (guest["manager_id"], pool[2:4])):
            for p in players:
                self._give_player(code, mgr, p)

        status, data = http_json("POST", self.base + "/api/tournament", {
            "session_id": host["session_id"], "action": "create",
            "format": "league", "double_round_robin": True})
        self.assertEqual(status, 200, data)
        state = self._state(host["session_id"])["state"]
        self.assertIsNotNone(state["tournament"])
        self.assertEqual(len(state["tournament"]["fixtures"]), 2)

        status, data = http_json("POST", self.base + "/api/tournament", {
            "session_id": host["session_id"], "action": "sim_all"})
        self.assertEqual(status, 200, data)
        state = self._state(guest["session_id"])["state"]
        self.assertTrue(all(f["status"] == "played" for f in state["tournament"]["fixtures"]))
        self.assertIsNotNone(state["tournament"]["champion_id"])

    def test_unknown_session_state_404(self):
        status, _data = http_json("GET", self.base + "/api/state?session_id=nope")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
