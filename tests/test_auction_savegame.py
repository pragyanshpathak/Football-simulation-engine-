import json
import random
import tempfile
import unittest
from pathlib import Path

from auction.engine import AuctionEngine
from auction.models import FORMAT_FREE, FORMAT_TURN, AuctionSettings
from auction.savegame import (
    SCHEMA,
    AuctionSaveError,
    get_auction_save_dir,
    list_saves,
    load_game,
    save_game,
)


class FakeClock:
    def __init__(self, start=1000.0):
        self.now = start

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def make_player(name, rating, age=25, position="ST"):
    return {"name": name, "position": position, "rating": rating,
            "age": age, "potential": rating}


def squads():
    return {"League A": {
        "Club One": [make_player("Player One", 88, 26, "ST"),
                     make_player("Player Two", 84, 27, "CM"),
                     make_player("Player Three", 82, 28, "CB")],
        "Club Two": [make_player("Player Four", 91, 25, "CAM"),
                     make_player("Player Five", 83, 30, "GK"),
                     make_player("Player Six", 86, 29, "LB")],
    }}


def make_engine(fmt=FORMAT_TURN, clock=None, seed=1):
    clock = clock or FakeClock()
    settings = AuctionSettings(format=fmt, min_nomination_rating=0)
    specs = [
        {"manager_id": "m1", "name": "One", "club_name": "FC One"},
        {"manager_id": "m2", "name": "Two", "club_name": "FC Two", "kind": "ai",
         "personality": "aggressive", "difficulty": 1.4, "colour": "red"},
    ]
    return AuctionEngine.create(settings, specs, squads=squads(),
                                clock=clock, rng=random.Random(seed))


def player_named(engine, name):
    return next(p for p in engine.pool.players if p.name == name)


class SaveLoadTests(unittest.TestCase):
    def test_roundtrip_mid_auction_turn_mode(self):
        clock = FakeClock()
        e = make_engine(clock=clock)
        player = player_named(e, "Player One")
        e.start_next_lot(player=player, first_bidder_id="m1")
        e.place_first_bid("m1", 10_000_000)
        e.place_bid("m2", 12_000_000)

        with tempfile.TemporaryDirectory() as tmp:
            path = save_game(e, "midgame", save_dir=tmp)
            # Mutate the original after saving; loaded copy must be unaffected.
            e.pass_turn("m1")

            loaded = load_game(path, clock=clock, squads=squads())
            lot = loaded.current_lot
            self.assertEqual(lot.player.player_id, player.player_id)
            self.assertEqual(lot.status, "active")
            self.assertEqual(lot.current_bid_eur, 12_000_000)
            self.assertEqual(lot.leader_id, "m2")
            self.assertEqual(lot.current_turn_id, "m1")
            self.assertEqual(len(lot.bids), 2)
            kinds = [h.kind for h in loaded.history]
            self.assertEqual(kinds, ["lot_started", "first_bid", "bid"])
            ai = loaded.manager("m2")
            self.assertEqual(ai.kind, "ai")
            self.assertEqual(ai.personality, "aggressive")
            self.assertEqual(ai.difficulty, 1.4)
            self.assertEqual(ai.colour, "red")

            # Resumed game can finish the lot normally.
            loaded.pass_turn("m1")
            self.assertEqual(loaded.current_lot.status, "sold")
            self.assertEqual(loaded.current_lot.winner_id, "m2")

    def test_roundtrip_free_mode_preserves_remaining_countdown(self):
        clock = FakeClock()
        e = make_engine(fmt=FORMAT_FREE, clock=clock)
        player = player_named(e, "Player Four")
        e.start_next_lot(player=player, first_bidder_id="m1")
        e.place_first_bid("m1", 9_000_000)
        clock.advance(25)  # 35s of the 60s closing wait remain

        with tempfile.TemporaryDirectory() as tmp:
            path = save_game(e, "free1", save_dir=tmp)
            loaded = load_game(path, clock=clock, squads=squads())
            self.assertAlmostEqual(loaded.current_lot.deadline, clock.now + 35.0, places=6)
            clock.advance(34)
            loaded.tick()
            self.assertEqual(loaded.current_lot.status, "active")
            clock.advance(2)
            loaded.tick()
            self.assertEqual(loaded.current_lot.status, "sold")
            self.assertEqual(loaded.current_lot.winner_id, "m1")

    def test_roundtrip_sold_squads_and_pool_status(self):
        e = make_engine()
        p1 = player_named(e, "Player One")
        e.start_next_lot(player=p1, first_bidder_id="m1")
        e.place_first_bid("m1", 7_000_000)
        e.pass_turn("m2")  # m2 passes, m1 wins at 7M

        with tempfile.TemporaryDirectory() as tmp:
            path = save_game(e, "afterwin", save_dir=tmp)
            loaded = load_game(path, squads=squads())
            winner = loaded.manager("m1")
            self.assertEqual([p.name for p in winner.squad], ["Player One"])
            self.assertEqual(winner.squad[0].status, "sold")
            self.assertEqual(winner.squad[0].sold_price_eur, 7_000_000)
            self.assertEqual(winner.budget_eur,
                             loaded.settings.budget_per_manager_eur - 7_000_000)
            self.assertEqual(loaded.current_lot.status, "sold")

    def test_saved_file_metadata_and_atomic_backup(self):
        e = make_engine()
        with tempfile.TemporaryDirectory() as tmp:
            path = save_game(e, "slot1", save_dir=tmp)
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema"], SCHEMA)
            self.assertEqual(payload["version"], 3)
            self.assertIn("integrity_hash", payload)
            self.assertTrue(payload["saved_on"])
            self.assertFalse(path.with_suffix(".tmp").exists())

            save_game(e, "slot1", save_dir=tmp)  # overwrite rotates a .bak
            self.assertTrue((tmp and Path(tmp) / "slot1.bak.json").exists())

    def test_tampered_file_fails_integrity_check(self):
        e = make_engine()
        with tempfile.TemporaryDirectory() as tmp:
            path = save_game(e, "slot1", save_dir=tmp)
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["managers"][0]["budget_eur"] += 999_000_000
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(AuctionSaveError):
                load_game(path, squads=squads())

    def test_wrong_version_and_corrupt_json_rejected(self):
        e = make_engine()
        with tempfile.TemporaryDirectory() as tmp:
            path = save_game(e, "slot1", save_dir=tmp)
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["version"] = 99
            # Recompute a valid hash so only the version check can fail.
            from auction.savegame import _integrity
            body = {k: v for k, v in payload.items() if k != "integrity_hash"}
            payload["integrity_hash"] = _integrity(body)
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(AuctionSaveError):
                load_game(path, squads=squads())

            bad = Path(tmp) / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            with self.assertRaises(AuctionSaveError):
                load_game(bad, squads=squads())

    def test_name_traversal_is_sanitized(self):
        e = make_engine()
        with tempfile.TemporaryDirectory() as tmp:
            path = save_game(e, "../evil", save_dir=tmp)
            self.assertEqual(path.parent, Path(tmp))
            self.assertEqual(path.name, "evil.json")

    def test_list_saves_includes_corrupt_without_crashing(self):
        e = make_engine()
        with tempfile.TemporaryDirectory() as tmp:
            save_game(e, "good", save_dir=tmp)
            (Path(tmp) / "broken.json").write_text("oops", encoding="utf-8")
            entries = list_saves(tmp)
            self.assertEqual(len(entries), 2)
            by_name = {x["filename"]: x for x in entries}
            self.assertIsNone(by_name["good.json"]["error"])
            self.assertEqual(by_name["good.json"]["manager_count"], 2)
            self.assertIsNotNone(by_name["broken.json"]["error"])

    def test_default_save_dir_is_separate_from_career_saves(self):
        directory = get_auction_save_dir()
        self.assertEqual(directory.name, "AuctionSaves")
        self.assertEqual(directory.parent.name, "FootballGameSaves")


if __name__ == "__main__":
    unittest.main()
