import tempfile
import time
import unittest

from auction.net.client import AuctionClient
from auction.net.server import AuctionServer

SMALL_SETTINGS = {
    "format": "free",
    "squad_size": 2,
    "min_goalkeepers": 0,
    "min_defenders": 0,
    "min_midfielders": 0,
    "min_forwards": 0,
    "min_nomination_rating": 0,
    "budget_per_manager_eur": 50_000_000,
    "closing_wait_seconds": 2,
}


def connect_client(port, name, club="FC Test", colour="red"):
    client = AuctionClient("127.0.0.1", port)
    client.connect()
    client.send({"type": "hello", "name": name, "club_name": club, "colour": colour})
    return client


def wait_welcome(client, timeout=10):
    msg = client.wait_for(lambda m: m.get("type") == "welcome", timeout)
    assert msg is not None, "no welcome received"
    return msg


def lot_of(client):
    state = client.last_state or {}
    return state.get("lot")


class OnlineAuctionTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.server = AuctionServer(host="127.0.0.1", port=0, save_dir=self._tmp.name)
        self.server.start()
        self.port = self.server.port
        self.clients = []

    def tearDown(self):
        for c in self.clients:
            c.close()
        self.server.stop()
        self._tmp.cleanup()

    def _client(self, name, **kw):
        c = connect_client(self.port, name, **kw)
        self.clients.append(c)
        return c

    def _create_room(self, total=3, settings=None):
        host = self._client("Host")
        host.send({
            "type": "create_room", "total_managers": total,
            "settings": settings or SMALL_SETTINGS,
        })
        welcome = wait_welcome(host)
        return host, welcome

    def test_create_join_start_and_bid_flow_with_autosave(self):
        # 2 seats total: the guest's join replaces the only AI seat, so no
        # AI can outbid between the humans' messages (deterministic prices).
        host, hw = self._create_room(total=2)
        code = hw["room_code"]
        self.assertEqual(len(code), 6)
        self.assertEqual(hw["manager_id"], "m1")

        guest = self._client("Guest")
        guest.send({"type": "join_room", "code": code})
        gw = wait_welcome(guest)
        self.assertNotEqual(gw["manager_id"], hw["manager_id"])

        gid = gw["manager_id"]
        state = host.wait_for_state(
            lambda s: any(m["manager_id"] == gid and m["kind"] == "human"
                          for m in s.get("managers", [])), timeout=5)
        self.assertIsNotNone(state)
        kinds = {m["manager_id"]: m["kind"] for m in state["managers"]}
        self.assertEqual(kinds[gw["manager_id"]], "human")
        self.assertEqual(sum(1 for k in kinds.values() if k == "ai"), 0)

        host.send({"type": "start_lot"})
        # AI first-bidder acts automatically; a human first-bidder is bid for.
        for _ in range(50):
            lot = lot_of(host)
            if lot and lot["status"] == "active":
                break
            if lot and lot["status"] == "awaiting_first_bid":
                actor = host if lot["current_turn_id"] == "m1" else guest
                actor.send({"type": "bid", "amount_eur": 2_000_000,
                            "bid_id": actor.new_bid_id()})
            host.wait_for_state(lambda s: bool(s.get("lot")), timeout=2)
        lot = lot_of(host)
        self.assertEqual(lot["status"], "active")
        price = lot["current_bid_eur"]

        # The other human outbids by exactly +1M (free format).
        bidder = guest if lot["leader_id"] != gw["manager_id"] else host
        target = price + 1_000_000
        bidder.send({"type": "bid", "amount_eur": target, "bid_id": "bid-1"})
        state = host.wait_for_state(
            lambda s: s.get("lot") and s["lot"]["current_bid_eur"] == target, timeout=10)
        self.assertIsNotNone(state)

        # Duplicate bid_id is ignored.
        bidder.send({"type": "bid", "amount_eur": target + 5_000_000, "bid_id": "bid-1"})
        notice = bidder.wait_for(lambda m: m.get("type") == "notice", timeout=5)
        self.assertIsNotNone(notice)
        self.assertEqual(lot_of(host)["current_bid_eur"], target)

        # Over-budget bid is rejected with an error, state unchanged.
        bidder.send({"type": "bid", "amount_eur": 999_000_000, "bid_id": "bid-rich"})
        err = bidder.wait_for(lambda m: m.get("type") == "error", timeout=5)
        self.assertIsNotNone(err)

        # Closing countdown (2s) eventually sells the lot and autosaves.
        sold_state = host.wait_for_state(
            lambda s: s.get("lot") and s["lot"]["status"] == "sold", timeout=20)
        self.assertIsNotNone(sold_state)
        autosave = __import__("pathlib").Path(self._tmp.name) / f"online_{code}.json"
        self.assertTrue(autosave.exists())

    def test_disconnect_takeover_and_token_reconnect(self):
        host, hw = self._create_room(total=3)
        guest = self._client("Guest")
        guest.send({"type": "join_room", "code": hw["room_code"]})
        gw = wait_welcome(guest)
        guest_id, guest_token = gw["manager_id"], gw["token"]

        guest.close()
        state = host.wait_for_state(
            lambda s: any(m["manager_id"] == guest_id and m["kind"] == "ai"
                          for m in s.get("managers", [])), timeout=10)
        self.assertIsNotNone(state, "AI takeover did not happen after disconnect")

        # Wrong token is rejected.
        impostor = self._client("Impostor")
        impostor.send({"type": "reconnect", "room_code": hw["room_code"],
                       "manager_id": guest_id, "token": "wrong"})
        err = impostor.wait_for(lambda m: m.get("type") == "error", timeout=5)
        self.assertIsNotNone(err)

        # Correct token reclaims the manager.
        reborn = self._client("Guest Back")
        reborn.send({"type": "reconnect", "room_code": hw["room_code"],
                     "manager_id": guest_id, "token": guest_token})
        rw = wait_welcome(reborn)
        self.assertEqual(rw["manager_id"], guest_id)
        state = host.wait_for_state(
            lambda s: any(m["manager_id"] == guest_id and m["kind"] == "human"
                          for m in s.get("managers", [])), timeout=10)
        self.assertIsNotNone(state)

    def test_matchmaking_forms_room_with_two_humans_and_ai_fill(self):
        a = self._client("Queue A")
        b = self._client("Queue B")
        for c in (a, b):
            c.send({"type": "matchmaking", "total_managers": 3, "humans_wanted": 2,
                    "settings": SMALL_SETTINGS})
        wa = wait_welcome(a)
        wb = wait_welcome(b)
        self.assertEqual(wa["room_code"], wb["room_code"])
        self.assertNotEqual(wa["manager_id"], wb["manager_id"])
        state = a.wait_for_state(lambda s: len(s.get("managers", [])) == 3, timeout=5)
        self.assertIsNotNone(state)
        kinds = [m["kind"] for m in state["managers"]]
        self.assertEqual(kinds.count("human"), 2)
        self.assertEqual(kinds.count("ai"), 1)

    def test_client_reader_survives_idle_timeout(self):
        # Regression: with a short connect timeout, the reader thread used
        # to die after that many idle seconds, freezing last_state while
        # sends kept working (host screen stuck, Start Lot "did nothing").
        host = AuctionClient("127.0.0.1", self.port, timeout=1)
        host.connect()
        self.clients.append(host)
        host.send({"type": "hello", "name": "Host", "club_name": "FC H", "colour": "red"})
        host.send({"type": "create_room", "total_managers": 2, "settings": SMALL_SETTINGS})
        hw = wait_welcome(host)
        initial = host.wait_for_state(lambda s: bool(s.get("managers")), timeout=5)
        self.assertIsNotNone(initial)
        frozen_version = initial.get("version")
        time.sleep(1.3)  # idle longer than the connect timeout

        guest = self._client("Guest")
        guest.send({"type": "join_room", "code": hw["room_code"]})
        wait_welcome(guest)
        state = host.wait_for_state(
            lambda s: (s.get("version") or 0) > (frozen_version or 0), timeout=10)
        self.assertIsNotNone(state)
        self.assertGreater(state["version"], frozen_version or 0)

    def test_join_unknown_room_errors(self):
        c = self._client("Lost")
        c.send({"type": "join_room", "code": "ZZZZZZ"})
        err = c.wait_for(lambda m: m.get("type") == "error", timeout=5)
        self.assertIsNotNone(err)
        self.assertIn("No room", err["message"])


if __name__ == "__main__":
    unittest.main()
