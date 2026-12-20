"""Tests for the standalone 2D viewer (viewer/session.py, viewer/server.py).

The viewer must never simulate anything itself: these tests drive the
real SpatialMatch through the session/HTTP layers and assert that the
exposed state is the engine's state (22 players, in-bounds positions,
engine feed events, full-time lifecycle, pause/speed controls).
"""

import json
import time
import unittest
import urllib.request

from viewer.server import ViewerServer
from viewer.session import MatchSession


def _wait_for(predicate, timeout=30.0, interval=0.1):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        last = predicate()
        if last:
            return last
        time.sleep(interval)
    return last


class ViewerSessionTests(unittest.TestCase):
    def test_short_match_runs_to_fulltime_with_engine_state(self):
        session = MatchSession(duration_minutes=2.0, base_pace=10.0)
        try:
            state = session.start("Arsenal", "Chelsea", seed=42)
            self.assertEqual(len(state["players"]), 22)
            session.set_speed(4)
            state = _wait_for(
                lambda: (s if (s := session.state_dict())["state"] == "fulltime" else None))
            self.assertIsNotNone(state, "short match never reached full-time")
            self.assertEqual(len(state["players"]), 22)
            self.assertEqual(sum(p["active"] for p in state["players"]), 22)
            for p in state["players"]:
                self.assertTrue(0 <= p["x"] <= 105 and 0 <= p["y"] <= 68)
            self.assertTrue(0 <= state["ball"]["x"] <= 105
                            and 0 <= state["ball"]["y"] <= 68)
            self.assertEqual({p["side"] for p in state["players"]}, {"home", "away"})
            self.assertTrue(any(p["is_gk"] for p in state["players"]))
            seqs = [f["seq"] for f in state["feed"]]
            self.assertEqual(seqs, sorted(seqs))
            self.assertTrue(any(f["kind"] == "fulltime" for f in state["feed"]))
            self.assertIn("shots", state["stats"]["home"])
        finally:
            session.stop()

    def test_pause_freezes_clock_and_resume_continues(self):
        session = MatchSession(duration_minutes=2.0, base_pace=10.0)
        try:
            session.start("Arsenal", "Chelsea", seed=3)
            session.set_speed(4)
            time.sleep(0.5)
            session.set_paused(True)
            time.sleep(0.2)
            frozen = session.state_dict()
            self.assertEqual(frozen["state"], "paused")
            time.sleep(0.6)
            self.assertEqual(session.state_dict()["minute"], frozen["minute"])
            session.set_paused(False)
            state = _wait_for(
                lambda: (s if (s := session.state_dict())["state"] == "fulltime" else None))
            self.assertIsNotNone(state)
            self.assertGreater(state["minute"], frozen["minute"])
        finally:
            session.stop()

    def test_restart_keeps_teams_and_resets(self):
        session = MatchSession(duration_minutes=2.0, base_pace=10.0)
        try:
            session.start("Liverpool", "Spurs", home_form="4-4-2",
                          away_form="4-2-3-1", seed=9)
            session.set_speed(4)
            restarted = session.restart()
            self.assertEqual(restarted["home"], "Liverpool")
            self.assertEqual(restarted["away"], "Spurs")
            self.assertEqual(restarted["speed"], 1.0)
            self.assertEqual(restarted["minute"], 0.0)
            self.assertEqual(len(restarted["players"]), 22)
        finally:
            session.stop()

    def test_positions_match_engine_snapshot(self):
        """Viewer positions are the engine's own agent positions."""
        session = MatchSession(duration_minutes=2.0, base_pace=10.0)
        try:
            session.start("Arsenal", "Chelsea", seed=11)
            session.set_paused(True)
            time.sleep(0.3)
            state = session.state_dict()
            engine = session._match
            self.assertIsNotNone(engine)
            for side in ("home", "away"):
                mine = [p for p in state["players"] if p["side"] == side]
                theirs = engine.teams[side].agents
                self.assertEqual(len(mine), len(theirs))
                for shown, agent in zip(mine, theirs):
                    self.assertAlmostEqual(shown["x"], agent.pos[0], places=1)
                    self.assertAlmostEqual(shown["y"], agent.pos[1], places=1)
            self.assertAlmostEqual(state["ball"]["x"], engine.ball_pos[0], places=1)
            self.assertAlmostEqual(state["ball"]["y"], engine.ball_pos[1], places=1)
        finally:
            session.stop()


class ViewerServerTests(unittest.TestCase):
    def setUp(self):
        self.server = ViewerServer(duration_minutes=2.0, port=0, base_pace=10.0)
        self.assertTrue(self.server.start())

    def tearDown(self):
        self.server.stop()

    def _call(self, path, body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            self.server.url.rstrip("/") + path, data=data,
            headers={"Content-Type": "application/json"},
            method="POST" if data is not None else "GET")
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read().decode("utf-8")

    def test_page_and_teams_endpoints(self):
        code, body = self._call("/")
        self.assertEqual(code, 200)
        self.assertIn('<svg id="pitch"', body)
        self.assertIn("START MATCH", body)
        code, body = self._call("/teams")
        self.assertEqual(code, 200)
        data = json.loads(body)
        self.assertIn("Arsenal", data["teams"]["Premier League"])
        self.assertIn("4-3-3", data["formations"])

    def test_http_match_lifecycle(self):
        code, body = self._call("/start", {"home": "Arsenal", "away": "Chelsea",
                                           "seed": 7})
        self.assertEqual(code, 200)
        self.assertEqual(len(json.loads(body)["players"]), 22)
        self._call("/speed", {"speed": 4})
        state = _wait_for(
            lambda: (s if (s := json.loads(self._call("/state")[1]))["state"] == "fulltime"
                     else None))
        self.assertIsNotNone(state, "HTTP match never reached full-time")
        self.assertEqual(len(state["players"]), 22)
        code, _body = self._call("/restart", {})
        self.assertEqual(code, 200)
        state = json.loads(self._call("/state")[1])
        self.assertEqual(state["state"], "playing")
        self.assertEqual(state["speed"], 1.0)


if __name__ == "__main__":
    unittest.main()
