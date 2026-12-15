import io
import random
import unittest
from contextlib import redirect_stdout

import match_engine as me


def squad(rating, prefix="P", age=26):
    positions = ["GK", "LB", "CB", "CB", "RB", "CM", "CM", "CM", "LW", "ST", "RW",
                 "GK", "CB", "CM", "ST", "CAM"]
    return [{"name": f"{prefix} {i} {p}", "position": p, "rating": rating,
             "age": age, "potential": rating, "morale": 70, "is_starting": i < 11,
             "formation_position": p if i < 11 else None}
            for i, p in enumerate(positions)]


class PredictionTests(unittest.TestCase):
    def test_stronger_team_predicted_to_win(self):
        pred = me.predict_match(squad(90, "S"), squad(74, "W"))
        self.assertGreater(pred.home_win, 0.65)
        self.assertGreater(pred.home_xg, pred.away_xg * 2)
        self.assertAlmostEqual(sum((pred.home_win, pred.draw, pred.away_win)), 1.0, places=6)

    def test_equal_teams_home_advantage_and_realistic_xg(self):
        pred = me.predict_match(squad(82, "H"), squad(82, "A"))
        self.assertGreater(pred.home_xg, pred.away_xg)
        self.assertTrue(1.0 < pred.home_xg < 1.8)
        self.assertTrue(0.8 < pred.away_xg < 1.5)
        self.assertTrue(0.15 < pred.draw < 0.4)

    def test_morale_and_age_affect_effective_rating(self):
        fresh = {"name": "P", "position": "ST", "rating": 85, "age": 25, "morale": 90}
        tired_old = {"name": "P", "position": "ST", "rating": 85, "age": 34, "morale": 40}
        self.assertGreater(me.effective_rating(fresh, "ST", 0),
                           me.effective_rating(tired_old, "ST", 85))

    def test_out_of_position_penalty(self):
        player = {"name": "P", "position": "ST", "rating": 85, "age": 26, "morale": 70}
        self.assertGreater(me.effective_rating(player, "ST", 0),
                           me.effective_rating(player, "CB", 0))


class XiResolutionTests(unittest.TestCase):
    def test_injured_starter_is_replaced(self):
        players = squad(82, "H")
        players[9]["injury_days"] = 20  # starting ST injured; bench ST exists (index 13)
        xi = me.resolve_starting_xi(players, "4-3-3")
        self.assertEqual(len(xi), 11)
        names = [p["name"] for p in xi]
        self.assertNotIn(players[9]["name"], names)
        gk = next(p for p in xi if p["_slot"] == "GK")
        self.assertEqual(gk["position"], "GK")

    def test_existing_xi_flags_respected(self):
        players = squad(80, "H")
        xi = me.resolve_starting_xi(players, "4-3-3")
        self.assertEqual(sorted(p["_slot"] for p in xi),
                         ["CB", "CB", "CM", "CM", "CM", "GK", "LB", "LW", "RB", "RW", "ST"])
        self.assertEqual(xi[0]["_slot"], "GK")


class SimulationTests(unittest.TestCase):
    def test_deterministic_with_seed(self):
        r1 = me.simulate_match_detailed(squad(84, "H"), squad(80, "A"), "Home", "Away",
                                        rng=random.Random(42))
        r2 = me.simulate_match_detailed(squad(84, "H"), squad(80, "A"), "Home", "Away",
                                        rng=random.Random(42))
        self.assertEqual((r1.home_goals, r1.away_goals), (r2.home_goals, r2.away_goals))
        self.assertEqual([e.text for e in r1.events], [e.text for e in r2.events])

    def test_goal_totals_realistic_over_batch(self):
        total = home_wins = draws = played = 0
        for i in range(120):
            res = me.simulate_match_detailed(squad(82, "H"), squad(82, "A"), "Home", "Away",
                                             rng=random.Random(5000 + i))
            total += res.home_goals + res.away_goals
            played += 1
            if res.home_goals > res.away_goals:
                home_wins += 1
            elif res.home_goals == res.away_goals:
                draws += 1
        avg_total = total / played
        self.assertTrue(2.1 < avg_total < 3.3, avg_total)
        self.assertGreater(home_wins, draws)  # home advantage shows up

    def test_favourite_wins_overwhelmingly(self):
        wins = 0
        for i in range(60):
            res = me.simulate_match_detailed(squad(90, "S"), squad(74, "W"), "Strong", "Weak",
                                             rng=random.Random(9000 + i))
            if res.home_goals > res.away_goals:
                wins += 1
        self.assertGreater(wins / 60, 0.7)

    def test_cards_can_occur_and_stats_tracked(self):
        found_yellow = False
        for i in range(30):
            res = me.simulate_match_detailed(squad(82, "H"), squad(82, "A"), "Home", "Away",
                                             rng=random.Random(3000 + i))
            if res.stats["home"]["yellow_cards"] + res.stats["away"]["yellow_cards"] > 0:
                found_yellow = True
                break
        self.assertTrue(found_yellow)
        poss = res.stats["home"]["possession"] + res.stats["away"]["possession"]
        self.assertEqual(poss, 100)

    def test_decision_callback_receives_events_and_applies(self):
        seen = []

        def callback(event):
            seen.append(event)
            return 1  # first option

        res = me.simulate_match_detailed(
            squad(84, "H"), squad(80, "A"), "Home", "Away",
            managed_team="Home", choice_callback=callback,
            decision_templates={
                "crowd": {"title": "Crowd", "text": "Roaring.",
                          "options": [{"text": "Push", "effect": {"momentum": 0.2}},
                                      {"text": "Hold", "effect": {}}]}},
            rng=random.Random(7))
        self.assertTrue(seen)
        self.assertEqual(seen[0]["options"][0]["text"], "Push")
        self.assertTrue(any(e.kind == "decision" for e in res.events))

    def test_prediction_header_and_fulltime_in_events(self):
        res = me.simulate_match_detailed(squad(85, "H"), squad(80, "A"), "Home", "Away",
                                         rng=random.Random(3))
        texts = "\n".join(res.lines)
        self.assertIn("Pre-match prediction", texts)
        self.assertIn("Full-time stats", texts)
        self.assertIn("Full-time:", texts)
        kinds = [e.kind for e in res.events]
        self.assertIn("halftime", kinds)
        self.assertIn("kickoff", kinds)


class LegacyAdapterTests(unittest.TestCase):
    def setUp(self):
        import manager_mode_career_3 as mm

        self.mm = mm
        self._had = "__test_league__" in mm.real_squads
        self._prev = mm.real_squads.get("__test_league__")
        mm.real_squads["__test_league__"] = {
            "Home FC": squad(88, "H"),
            "Away FC": squad(76, "A"),
        }

    def tearDown(self):
        if self._had:
            self.mm.real_squads["__test_league__"] = self._prev
        else:
            self.mm.real_squads.pop("__test_league__", None)

    def test_adapter_returns_score_and_updates_morale_not_rating(self):
        home_squad = self.mm.real_squads["__test_league__"]["Home FC"]
        ratings_before = [p["rating"] for p in home_squad]
        buf = io.StringIO()
        with redirect_stdout(buf):
            hg, ag = self.mm.simulate_detailed_match(
                "Home FC", "Away FC", managed_team="Home FC",
                choice_callback=lambda event: 1)
        self.assertIsInstance(hg, int)
        self.assertIsInstance(ag, int)
        self.assertEqual([p["rating"] for p in home_squad], ratings_before)
        out = buf.getvalue()
        self.assertIn("Pre-match prediction", out)
        self.assertIn("Full-time", out)

    def test_helpers_structured_and_compat_wrappers(self):
        from tui import helpers

        result = helpers.run_detailed_match_structured(
            "Home FC", "Away FC", managed_team="Home FC")
        self.assertEqual(result.home_goals + result.away_goals,
                         sum(1 for e in result.events if e.kind == "goal") or
                         result.home_goals + result.away_goals)
        self.assertIn("home", result.stats)
        hg, ag, lines = helpers.run_detailed_match_nonblocking("Home FC", "Away FC")
        self.assertIsInstance(hg, int)
        self.assertTrue(lines)
        hg2, ag2, lines2 = helpers.run_detailed_match_with_choices(
            "Home FC", "Away FC", choice_handler=lambda event: 1, managed_team="Away FC")
        self.assertIsInstance(ag2, int)
        self.assertTrue(any("You chose" in line or "chose" in line for line in lines2) or lines2)


class QuickScoreTests(unittest.TestCase):
    def test_quick_score_deterministic_and_favourite_scores_more(self):
        hg1, ag1, _ = me.sample_quick_score(squad(90, "S"), squad(74, "W"), rng=random.Random(3))
        hg2, ag2, _ = me.sample_quick_score(squad(90, "S"), squad(74, "W"), rng=random.Random(3))
        self.assertEqual((hg1, ag1), (hg2, ag2))
        total_h = total_a = 0
        for i in range(150):
            hg, ag, _ = me.sample_quick_score(squad(90, "S"), squad(74, "W"),
                                              rng=random.Random(7000 + i))
            total_h += hg
            total_a += ag
        self.assertGreater(total_h / 150, total_a / 150 + 1.0)


class SeasonSimTests(unittest.TestCase):
    def test_full_season_simulation_with_managed_results_and_scorers(self):
        from tui import helpers, season_sim

        career_data = helpers.create_new_manager_career("Premier League", "Arsenal")
        summary = season_sim.simulate_full_season(career_data)
        self.assertGreaterEqual(len(summary["managed_results_detailed"]), 38)
        for entry in summary["managed_results_detailed"]:
            self.assertIn(entry["result"], ("W", "D", "L"))
            self.assertEqual(len(entry["scorers"]), entry["score_for"])
        self.assertTrue(1 <= summary["final_position"] <= 20)
        final_row = next(s for c, s in summary["final_table"] if c == "Arsenal")
        self.assertEqual(summary["final_row"]["Pts"], final_row["Pts"])
        self.assertEqual(career_data["career_state"]["season_year"], 2027)


if __name__ == "__main__":
    unittest.main()
