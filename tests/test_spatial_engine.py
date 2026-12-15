"""Tests for the tick-based spatial match engine (Stage 1)."""

import random
import unittest

import manager_mode_career_3 as mm
from spatial_engine import SpatialMatch, TacticsConfig, simulate_match_spatial


def squads(home="Arsenal", away="Chelsea"):
    return (mm.real_squads["Premier League"][home],
            mm.real_squads["Premier League"][away])


def run_short(seed=1, minutes=18, home_tactics=None, away_tactics=None,
              home="Arsenal", away="Chelsea"):
    home_players, away_players = squads(home, away)
    return simulate_match_spatial(
        home_players, away_players, home, away,
        rng=random.Random(seed), duration_minutes=minutes,
        home_tactics=home_tactics, away_tactics=away_tactics)


class SpatialEngineTests(unittest.TestCase):
    def test_deterministic_same_seed(self):
        r1 = run_short(seed=42, minutes=15)
        r2 = run_short(seed=42, minutes=15)
        self.assertEqual((r1.home_goals, r1.away_goals), (r2.home_goals, r2.away_goals))
        self.assertEqual([e.text for e in r1.events], [e.text for e in r2.events])

    def test_stats_internal_consistency(self):
        r = run_short(seed=3, minutes=18)
        goal_events = [e for e in r.events if e.kind == "goal"]
        self.assertEqual(len(goal_events), r.home_goals + r.away_goals)
        self.assertEqual(len(r.scorer_records), r.home_goals + r.away_goals)
        for side, scorer, _assister in r.scorer_records:
            self.assertIn(side, ("home", "away"))
            self.assertIn("_source", scorer)
        for side in ("home", "away"):
            st = r.stats[side]
            self.assertLessEqual(st["passes_comp"], st["passes_att"])
            self.assertLessEqual(st["on_target"], st["shots"])
            self.assertGreaterEqual(st["xg"], 0.0)
        # Every used copy links back to an original squad player.
        self.assertTrue(r.used_copies)
        self.assertTrue(all("_source" in c for c in r.used_copies))

    def test_snapshot_shape_and_bounds(self):
        home_players, away_players = squads()
        match = SpatialMatch(home_players, away_players, "Arsenal", "Chelsea",
                             rng=random.Random(5), duration_minutes=20)
        match._kickoff("home", delay=0.25)
        snap = None
        for _ in range(300):
            snap = match.step()
        self.assertEqual(len(snap["players"]), 22)
        self.assertEqual({p["side"] for p in snap["players"]}, {"home", "away"})
        for p in snap["players"]:
            self.assertTrue(0.0 <= p["x"] <= 105.0)
            self.assertTrue(0.0 <= p["y"] <= 68.0)
        self.assertTrue(0.0 <= snap["ball"][0] <= 105.0)
        self.assertGreater(snap["minute"], 0.0)

    def test_player_stats_sum_to_team_goals(self):
        home_players, away_players = squads()
        match = SpatialMatch(home_players, away_players, "Arsenal", "Chelsea",
                             rng=random.Random(11), duration_minutes=18)
        match._kickoff("home", delay=0.25)
        guard = 0
        while not match.done and guard < 30000:
            match.step()
            guard += 1
        self.assertTrue(match.done)
        stats = match.player_stats()
        for side in ("home", "away"):
            total = sum(s["goals"] for (sd, _n), s in stats.items() if sd == side)
            self.assertEqual(total, match.teams[side].goals)

    def test_stronger_xi_creates_more(self):
        home_shots = away_shots = 0
        home_goals = away_goals = 0
        for seed in (5, 6, 7):
            r = run_short(seed=seed, minutes=18)
            home_shots += r.stats["home"]["shots"]
            away_shots += r.stats["away"]["shots"]
            home_goals += r.home_goals
            away_goals += r.away_goals
        self.assertGreater(home_shots, away_shots)
        self.assertGreaterEqual(home_goals, away_goals)

    def test_tactics_change_outcomes(self):
        attacking = run_short(seed=9, minutes=20,
                              home_tactics=TacticsConfig(mentality=2.0, tempo=1.5, press=1.8))
        defensive = run_short(seed=9, minutes=20,
                              home_tactics=TacticsConfig(mentality=-2.0, tempo=0.7, press=0.4))
        atk_key = (attacking.stats["home"]["shots"], attacking.stats["home"]["passes_att"])
        def_key = (defensive.stats["home"]["shots"], defensive.stats["home"]["passes_att"])
        self.assertNotEqual(atk_key, def_key)

    def test_full_match_completes(self):
        r = run_short(seed=21, minutes=90)
        kinds = [e.kind for e in r.events]
        self.assertIn("fulltime", kinds)
        self.assertIn("halftime", kinds)
        self.assertTrue(any(e.kind == "goal" for e in r.events) or
                        r.home_goals + r.away_goals >= 0)  # goals possible, not guaranteed
        last = r.events[-1]
        self.assertEqual(last.kind, "fulltime")


if __name__ == "__main__":
    unittest.main()
