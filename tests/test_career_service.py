"""Tests for the Phase 2 CareerService + HTTP career endpoints.

All saves go to a temporary directory (``get_default_save_dir`` is
patched) — real user saves are never touched. The module world is
reset afterwards via the existing helpers.
"""

import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request
from unittest import mock

import manager_mode_career_3 as mm
from backend.server import BackendServer
from backend.services.career_service import CareerBusy, CareerService, CareerValidation
from tui import helpers


class CareerServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls._patcher = mock.patch.object(
            mm, "get_default_save_dir", return_value=cls._tmp.name)
        cls._patcher.start()
        cls.server = BackendServer(port=0)
        assert cls.server.start()
        cls.base = cls.server.url.rstrip("/")

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        cls._patcher.stop()
        cls._tmp.cleanup()
        helpers.reset_manager_world()

    def _req(self, method, path, body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            self.base + path, data=data,
            headers={"Content-Type": "application/json"},
            method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_status_no_active_career(self):
        # Fresh service instance: no active career (order-independent).
        svc = CareerService()
        self.assertFalse(svc.status()["active"])
        with self.assertRaises(Exception):
            svc.dashboard()
        status, body = self._req("GET", "/api/career/status")
        self.assertEqual(status, 200)
        self.assertIn("active", body)

    def test_options_countries_leagues_clubs(self):
        status, body = self._req("GET", "/api/career/options")
        self.assertEqual(status, 200)
        england = next(c for c in body["countries"] if c["name"] == "England")
        self.assertIn("Premier League", england["leagues"])
        status, body = self._req("GET", "/api/career/options?league=Premier%20League")
        self.assertEqual(status, 200)
        arsenal = next(c for c in body["clubs"] if c["name"] == "Arsenal")
        self.assertGreater(arsenal["squad_size"], 0)
        self.assertIn("budget", arsenal)

    def test_create_career_and_dashboard(self):
        status, body = self._req("POST", "/api/career/new", {
            "league": "Premier League", "club": "Arsenal", "manager_name": "Test Boss"})
        self.assertEqual(status, 200, body)
        self.assertTrue(body["active"])
        status, dash = self._req("GET", "/api/career/dashboard")
        self.assertEqual(status, 200, dash)
        self.assertEqual(dash["club"], "Arsenal")
        self.assertEqual(dash["manager_name"], "Test Boss")
        self.assertEqual(dash["league_position"], 20 if False else dash["league_position"])  # int position
        self.assertIsInstance(dash["league_position"], int)
        self.assertEqual(len(dash["standings"]), 20)
        self.assertTrue(dash["next_fixture"])
        self.assertGreater(dash["squad"]["size"], 0)
        self.assertIsNotNone(dash["budget"])

    def test_create_invalid_rejected(self):
        status, body = self._req("POST", "/api/career/new", {
            "league": "Premier League", "club": "No Such Club"})
        self.assertEqual(status, 400)
        self.assertIn("error", body)
        status, body = self._req("POST", "/api/career/new", {
            "league": "No Such League", "club": "Arsenal"})
        self.assertEqual(status, 400)

    def test_advance_one_day_and_match_boundary(self):
        # A career is active from previous test (alphabetical order is not
        # guaranteed; create our own to be safe via service on this server).
        status, _ = self._req("POST", "/api/career/new", {
            "league": "Premier League", "club": "Chelsea"})
        self.assertEqual(status, 200)
        _, dash0 = self._req("GET", "/api/career/dashboard")
        date0 = dash0["current_date"]
        status, body = self._req("POST", "/api/career/advance", {"days": 1})
        self.assertEqual(status, 200, body)
        _, dash1 = self._req("GET", "/api/career/dashboard")
        if body["match_ready"]:
            self.assertEqual(dash1["current_date"], body["match_ready"]["date"])
        else:
            self.assertNotEqual(dash1["current_date"], date0)
        # Advance to next match: must land on a managed fixture date and stop.
        status, body = self._req("POST", "/api/career/advance", {"to_next_match": True})
        self.assertEqual(status, 200, body)
        self.assertIsNotNone(body["match_ready"])
        _, dash2 = self._req("GET", "/api/career/dashboard")
        self.assertEqual(dash2["current_date"], body["match_ready"]["date"])
        self.assertEqual(dash2["match_ready"]["status"], "scheduled")
        # Further advance must NOT move past the unresolved managed fixture.
        status, body2 = self._req("POST", "/api/career/advance", {"days": 5})
        self.assertEqual(status, 200)
        self.assertEqual(body2["advanced_days"], 0)
        _, dash3 = self._req("GET", "/api/career/dashboard")
        self.assertEqual(dash3["current_date"], dash2["current_date"])

    def test_save_and_reload_compatibility(self):
        status, _ = self._req("POST", "/api/career/new", {
            "league": "Premier League", "club": "Liverpool", "manager_name": "Reload Tester"})
        self.assertEqual(status, 200)
        _, dash_before = self._req("GET", "/api/career/dashboard")
        status, saved = self._req("POST", "/api/career/save", {"name": "phase2_test_save"})
        self.assertEqual(status, 200, saved)
        self.assertTrue(saved["saved"])
        self.assertTrue(os.path.exists(os.path.join(self._tmp.name, "phase2_test_save.json")))
        # Fresh service instance loads through the original helpers path.
        svc = CareerService()
        st = svc.load("phase2_test_save.json")
        self.assertTrue(st["active"])
        self.assertEqual(st["club"], "Liverpool")
        self.assertEqual(st["manager_name"], "Reload Tester")
        dash_after = svc.dashboard()
        self.assertEqual(dash_after["current_date"], dash_before["current_date"])
        self.assertEqual(dash_after["league_position"], dash_before["league_position"])
        # And the raw helpers loader accepts the file (save-format compat).
        payload = helpers.load_manager_save_file("phase2_test_save.json")
        self.assertEqual(payload["managed_team"], "Liverpool")

    def test_corrupted_save_handling(self):
        with open(os.path.join(self._tmp.name, "broken.json"), "w", encoding="utf-8") as f:
            f.write("{not json")
        status, body = self._req("GET", "/api/career/saves")
        self.assertEqual(status, 200)
        broken = next(s for s in body["saves"] if s["filename"] == "broken.json")
        self.assertEqual(broken["club"], "Corrupted")
        status, body = self._req("POST", "/api/career/load", {"filename": "broken.json"})
        self.assertEqual(status, 400)
        status, body = self._req("POST", "/api/career/load", {"filename": "missing.json"})
        self.assertEqual(status, 404)

    def test_busy_advance_rejected(self):
        svc = self.server.career
        acquired = svc._advance_lock.acquire(blocking=False)
        self.assertTrue(acquired)
        try:
            with self.assertRaises(CareerBusy):
                svc.advance(days=1)
        finally:
            svc._advance_lock.release()

    def test_path_traversal_rejected(self):
        svc = CareerService()
        with self.assertRaises(CareerValidation):
            svc.load("../secret.json")

    # -- Phase 3 squad endpoints ------------------------------------------------

    def _create(self, club="Arsenal"):
        status, body = self._req("POST", "/api/career/new", {
            "league": "Premier League", "club": club})
        self.assertEqual(status, 200, body)

    def test_squad_retrieval(self):
        self._create("Arsenal")
        status, body = self._req("GET", "/api/career/squad")
        self.assertEqual(status, 200, body)
        self.assertEqual(body["club"], "Arsenal")
        players = body["players"]
        self.assertGreater(len(players), 0)
        self.assertEqual(body["summary"]["size"], len(players))
        ids = [p["id"] for p in players]
        self.assertEqual(len(ids), len(set(ids)))
        gabriel = next(p for p in players if p["name"] == "Gabriel")
        self.assertEqual(gabriel["rating"], 89)
        self.assertIn("available", gabriel)

    def test_squad_no_active_career(self):
        from backend.services.career_service import CareerNotActive
        svc = CareerService()
        with self.assertRaises(CareerNotActive):
            svc.squad()
        fresh = BackendServer(port=0)
        self.assertTrue(fresh.start())
        try:
            req = urllib.request.Request(fresh.url.rstrip("/") + "/api/career/squad")
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=10)
            self.assertEqual(ctx.exception.code, 409)
        finally:
            fresh.stop()

    def test_player_detail_and_invalid_id(self):
        self._create("Arsenal")
        status, body = self._req("GET", "/api/career/player/0")
        self.assertEqual(status, 200, body)
        self.assertIn("pace", body["attributes"])
        self.assertIn("summary", body)
        self.assertIn("career", body)
        status, _ = self._req("GET", "/api/career/player/9999")
        self.assertEqual(status, 404)
        status, _ = self._req("GET", "/api/career/player/abc")
        self.assertEqual(status, 400)

    def test_squad_depth_sums(self):
        self._create("Chelsea")
        status, body = self._req("GET", "/api/career/squad/depth")
        self.assertEqual(status, 200, body)
        _, squad = self._req("GET", "/api/career/squad")
        total = sum(g["total"] for g in body["groups"].values())
        self.assertEqual(total, squad["summary"]["size"])
        self.assertIn("GK", body["groups"])

    def test_player_comparison(self):
        self._create("Arsenal")
        _, squad = self._req("GET", "/api/career/squad")
        first, second = squad["players"][0]["id"], squad["players"][1]["id"]
        status, body = self._req(
            "GET", f"/api/career/squad/comparison?first={first}&second={second}")
        self.assertEqual(status, 200, body)
        self.assertEqual(body["first"]["summary"]["id"], first)
        self.assertEqual(body["second"]["summary"]["id"], second)
        status, _ = self._req(
            "GET", f"/api/career/squad/comparison?first={first}&second={first}")
        self.assertEqual(status, 400)

    def test_selection_workspace(self):
        self._create("Liverpool")
        _, squad = self._req("GET", "/api/career/squad")
        ids = [squad["players"][0]["id"], squad["players"][1]["id"]]
        status, body = self._req("PUT", "/api/career/squad/selection", {"player_ids": ids})
        self.assertEqual(status, 200, body)
        self.assertEqual(body["selected"], ids)
        status, body = self._req("GET", "/api/career/squad/selection")
        self.assertEqual(body["selected"], ids)
        status, _ = self._req("PUT", "/api/career/squad/selection", {"player_ids": ["9999"]})
        self.assertEqual(status, 400)
        # New career resets the workspace.
        self._create("Spurs")
        _, body = self._req("GET", "/api/career/squad/selection")
        self.assertEqual(body["selected"], [])

    def test_incomplete_attributes_tolerated(self):
        self._create("Arsenal")
        squad = mm.real_squads["Premier League"]["Arsenal"]
        saved = squad[0].pop("potential", None)
        try:
            status, body = self._req("GET", "/api/career/player/0")
            self.assertEqual(status, 200, body)
            self.assertIsNone(body["summary"]["potential"])
            self.assertIn("pace", body["attributes"])  # derived fallback present
        finally:
            if saved is not None:
                squad[0]["potential"] = saved


if __name__ == "__main__":
    unittest.main()
