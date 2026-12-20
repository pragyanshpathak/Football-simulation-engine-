"""Tests for the Phase 1 backend API (backend/server.py + data_service)."""

import json
import unittest
import urllib.error
import urllib.request

from backend.server import BackendServer
from game_data.real_squads import real_squads


class BackendApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = BackendServer(port=0)
        assert cls.server.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()

    def _get(self, path, headers=None):
        req = urllib.request.Request(self.server.url.rstrip("/") + path,
                                     headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8")), resp.headers
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8")), exc.headers

    def test_health(self):
        status, body, _ = self._get("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")
        self.assertIn("api_version", body)

    def test_leagues_listing(self):
        status, body, _ = self._get("/api/leagues")
        self.assertEqual(status, 200)
        names = [lg["name"] for lg in body["leagues"]]
        self.assertEqual(len(names), len(real_squads))
        self.assertIn("Premier League", names)
        pl = next(lg for lg in body["leagues"] if lg["name"] == "Premier League")
        self.assertEqual(pl["club_count"], len(real_squads["Premier League"]))

    def test_clubs_filtering(self):
        status, body, _ = self._get("/api/clubs?league=Premier%20League")
        self.assertEqual(status, 200)
        names = [c["name"] for c in body["clubs"]]
        self.assertIn("Arsenal", names)
        arsenal = next(c for c in body["clubs"] if c["name"] == "Arsenal")
        self.assertEqual(arsenal["squad_size"], len(real_squads["Premier League"]["Arsenal"]))

    def test_squad_retrieval(self):
        status, body, _ = self._get("/api/squad?league=Premier%20League&club=Arsenal")
        self.assertEqual(status, 200)
        self.assertEqual(body["club"], "Arsenal")
        self.assertEqual(body["league"], "Premier League")
        names = [p["name"] for p in body["players"]]
        self.assertIn("Gabriel", names)
        gabriel = next(p for p in body["players"] if p["name"] == "Gabriel")
        self.assertEqual(gabriel["position"], "CB")
        self.assertEqual(gabriel["rating"], 89)

    def test_invalid_league(self):
        status, body, _ = self._get("/api/clubs?league=No%20Such%20League")
        self.assertEqual(status, 404)
        self.assertIn("error", body)

    def test_invalid_club(self):
        status, body, _ = self._get("/api/squad?league=Premier%20League&club=No%20Such%20Club")
        self.assertEqual(status, 404)
        self.assertIn("error", body)

    def test_missing_parameters(self):
        status, body, _ = self._get("/api/clubs")
        self.assertEqual(status, 400)
        self.assertIn("error", body)
        status, body, _ = self._get("/api/squad")
        self.assertEqual(status, 400)
        self.assertIn("error", body)

    def test_unknown_path_404_json(self):
        status, body, _ = self._get("/api/nope")
        self.assertEqual(status, 404)
        self.assertIn("error", body)

    def test_unicode_round_trip(self):
        # Find a player with a non-ASCII name in the real data.
        found = None
        for league, clubs in real_squads.items():
            for club, players in clubs.items():
                for p in players:
                    if any(ord(ch) > 127 for ch in p["name"]):
                        found = (league, club, p["name"])
                        break
                if found:
                    break
            if found:
                break
        self.assertIsNotNone(found)
        league, club, name = found
        from urllib.parse import quote
        status, body, _ = self._get(f"/api/squad?league={quote(league)}&club={quote(club)}")
        self.assertEqual(status, 200)
        self.assertIn(name, [p["name"] for p in body["players"]])

    def test_cors_restricted_to_dev_origins(self):
        _s, _b, headers = self._get("/api/health", {"Origin": "http://127.0.0.1:5173"})
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "http://127.0.0.1:5173")
        _s, _b, headers = self._get("/api/health", {"Origin": "http://evil.example"})
        self.assertIsNone(headers.get("Access-Control-Allow-Origin"))


if __name__ == "__main__":
    unittest.main()
