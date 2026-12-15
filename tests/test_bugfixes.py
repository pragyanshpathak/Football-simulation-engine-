"""Regression tests for the Phase-10 bug-fix batch."""

import json
import random
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch


class DeferredFixtureTests(unittest.TestCase):
    def test_deferred_match_not_stranded_by_advancing(self):
        import manager_mode_career_3 as mm
        from tui import helpers

        career = helpers.create_new_manager_career("Premier League", "Arsenal")
        state = career["career_state"]
        fixture = mm._career_next_fixture(state)
        self.assertIsNotNone(fixture)
        state["current_date"] = fixture["date"]

        with patch("builtins.input", return_value="3"):  # Decide later
            self.assertFalse(mm._career_process_date(state))
        self.assertEqual(fixture["status"], "scheduled")

        with patch.object(mm, "roll_career_event", return_value=None), \
                patch.object(mm, "roll_random_injury", return_value=None), \
                patch("builtins.input", return_value="2"):  # Quick simulate overdue match
            mm._career_advance(state, 1)
        self.assertEqual(fixture["status"], "played")
        self.assertGreater(state["current_date"], fixture["date"])


class EventCostTests(unittest.TestCase):
    def test_event_cost_deducted_from_budget_holder(self):
        import manager_mode_career_3 as mm

        player_name = mm.real_squads["Premier League"]["Arsenal"][0]["name"]
        event = {"title": "Fine", "player": player_name,
                 "options": [{"label": "Pay", "effect": {"morale": 5, "cost": 2_000_000}}]}
        holder = {"budget": 10.0}
        out = mm.apply_career_event_choice(
            event, 0, {"managed_team": "Arsenal"}, budget_holder=holder)
        self.assertEqual(holder["budget"], 8.0)
        self.assertIn("spent", out)


class SeasonalBudgetTests(unittest.TestCase):
    def test_prize_minus_wages_and_floor(self):
        import manager_mode_career_3 as mm

        self.assertEqual(mm.seasonal_budget(100, 1, 20, wage_bill_m=10), 120.0)
        self.assertEqual(mm.seasonal_budget(100, 20, 20, wage_bill_m=10), 91.5)
        self.assertEqual(mm.seasonal_budget(5, 20, 20, wage_bill_m=100), 5.0)


class SaveIntegrityTests(unittest.TestCase):
    def test_verify_helper(self):
        import hashlib

        import manager_mode_career_3 as mm

        data = {"a": 1}
        self.assertTrue(mm._verify_save_integrity(data))  # no hash yet: ok
        body = dict(data)
        data["integrity_hash"] = hashlib.sha256(
            json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()
        self.assertTrue(mm._verify_save_integrity(data))
        data["a"] = 2
        self.assertFalse(mm._verify_save_integrity(data))

    def test_helpers_save_load_roundtrip_youth_and_tamper(self):
        import manager_mode_career_3 as mm
        from tui import helpers

        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(mm, "get_default_save_dir", return_value=tmp):
                mm.youth_players["KEY"] = [{"name": "Kid One"}]
                try:
                    payload = {"managed_team": "Arsenal", "budget": 50.0,
                               "league": "Premier League", "season_data": None,
                               "formation": "4-3-3", "career_state": {}}
                    path = helpers.save_manager_save_file(payload, "bugfixcase")
                    mm.youth_players.clear()
                    loaded = helpers.load_manager_save_file("bugfixcase.json")
                    self.assertEqual(mm.youth_players.get("KEY"), [{"name": "Kid One"}])
                    self.assertEqual(loaded["youth_players"]["KEY"], [{"name": "Kid One"}])

                    data = json.loads(Path(path).read_text(encoding="utf-8"))
                    data["budget"] = 9999.0
                    Path(path).write_text(json.dumps(data), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        helpers.load_manager_save_file("bugfixcase.json")
                finally:
                    mm.youth_players.pop("KEY", None)


class LegacyLanTests(unittest.TestCase):
    def test_packet_framing_with_fragmented_sender(self):
        import football

        a, b = socket.socketpair()
        try:
            payload = {"player": "x" * 5000, "n": 3}
            raw = json.dumps(payload).encode()
            frame = len(raw).to_bytes(4, "big") + raw

            def sender():
                for i in range(0, len(frame), 700):
                    a.sendall(frame[i:i + 700])

            t = threading.Thread(target=sender, daemon=True)
            t.start()
            got = football._recv_packet(b)
            t.join(timeout=5)
            self.assertEqual(got, payload)
        finally:
            a.close()
            b.close()

    def test_host_join_game_json_handshake(self):
        import football

        results = {}

        def run_host():
            try:
                conn, p2 = football.host_game(football.Player("HostPlayer"))
                results["conn"] = conn
                results["p2"] = p2
            except Exception as exc:  # surfaced by assertions below
                results["error"] = exc

        t = threading.Thread(target=run_host, daemon=True)
        t.start()
        threading.Event().wait(0.5)
        with patch("builtins.input", return_value="GuestPlayer"):
            client, p1, p2 = football.join_game("127.0.0.1")
        t.join(timeout=10)
        self.assertFalse(t.is_alive(), "host_game thread did not finish")
        self.assertNotIn("error", results)
        self.assertEqual(p1.name, "HostPlayer")
        self.assertEqual(p2.name, "GuestPlayer")
        self.assertEqual(results["p2"].name, "GuestPlayer")
        client.close()
        results["conn"].close()


class PreAcceptedBuyTests(unittest.TestCase):
    def test_pre_accepted_skips_both_rolls(self):
        import manager_mode_career_3 as mm
        from tui import helpers

        original = mm.real_squads["Premier League"]["Arsenal"][0]
        target = dict(original)
        target["team"] = "Arsenal"
        target["league"] = "Premier League"
        target["value"] = mm.calculate_player_value(original)
        squad = []
        try:
            for seed in range(5):
                random.seed(seed)
                # Restore in case a previous iteration consumed the player.
                if all(p["name"] != original["name"]
                       for p in mm.real_squads["Premier League"]["Arsenal"]):
                    mm.real_squads["Premier League"]["Arsenal"].append(original)
                squad.clear()
                ok, new_budget, _msg = helpers.attempt_buy_player(
                    squad, 500.0, "Chelsea", target,
                    offer_millions=target["value"] / 1_000_000 * 0.71,
                    years=3, weekly_wage=mm.estimate_weekly_wage(target),
                    pre_accepted=True)
                self.assertTrue(ok)
                self.assertEqual(len(squad), 1)
                self.assertLess(new_budget, 500.0)
                # Undo the transfer for the next seed iteration.
                mm.real_squads["Premier League"]["Arsenal"].append(original)
                squad.clear()
        finally:
            if all(p["name"] != original["name"]
                   for p in mm.real_squads["Premier League"]["Arsenal"]):
                mm.real_squads["Premier League"]["Arsenal"].append(original)


if __name__ == "__main__":
    unittest.main()
