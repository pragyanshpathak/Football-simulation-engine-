import random
import tempfile
import unittest
from unittest.mock import patch

from auction.engine import AuctionEngine
from auction.models import FORMAT_FREE, AuctionSettings
from auction.savegame import load_game, save_game
from auction.tournament import (
    FORMAT_GROUPS,
    FORMAT_KNOCKOUT,
    FORMAT_LEAGUE,
    Tournament,
    TournamentError,
    TournamentSettings,
    select_best_xi,
)


def make_engine(n_managers=4, squad_size=4, mins=(1, 1, 1, 1), seed=1):
    settings = AuctionSettings(
        format=FORMAT_FREE, squad_size=squad_size,
        min_goalkeepers=mins[0], min_defenders=mins[1],
        min_midfielders=mins[2], min_forwards=mins[3],
        min_nomination_rating=0,
    )
    specs = [
        {"manager_id": f"m{i + 1}", "name": f"Manager {i + 1}",
         "club_name": f"FC {i + 1}"}
        for i in range(n_managers)
    ]
    return AuctionEngine.create(settings, specs, rng=random.Random(seed))


def complete_squads(engine, groups=("GK", "DEF", "MID", "FWD")):
    """Give every manager a legal squad from the real pool."""
    used = set()
    for mgr in engine.managers:
        for group in groups:
            candidate = next(
                p for p in engine.pool.players
                if p.group == group and p.player_id not in used)
            used.add(candidate.player_id)
            candidate.status = "sold"
            candidate.sold_to_manager_id = mgr.manager_id
            candidate.sold_price_eur = 1_000_000
            mgr.squad.append(candidate)
            mgr.budget_eur -= 1_000_000
            mgr.total_spent_eur += 1_000_000


class CreationTests(unittest.TestCase):
    def test_incomplete_squads_rejected_with_reasons(self):
        e = make_engine()
        with self.assertRaises(TournamentError) as ctx:
            Tournament.create(e, TournamentSettings(format=FORMAT_LEAGUE))
        self.assertIn("incomplete", str(ctx.exception))

    def test_league_double_round_robin_fixtures(self):
        e = make_engine()
        complete_squads(e)
        random.seed(5)
        t = Tournament.create(e, TournamentSettings(format=FORMAT_LEAGUE))
        # 4 teams, double round robin = 12 fixtures
        self.assertEqual(len(t.fixtures), 12)
        self.assertTrue(all(f.stage == "League" for f in t.fixtures))
        played = t.sim_all_remaining()
        self.assertEqual(played, 12)
        self.assertTrue(all(f.status == "played" for f in t.fixtures))
        table = t.standings()
        self.assertEqual(len(table), 4)
        self.assertEqual(sum(r["P"] for r in table), 24)
        self.assertIsNotNone(t.champion_id)
        self.assertEqual(t.champion_id, table[0]["manager_id"])
        self.assertTrue(t.is_complete)

    def test_league_single_round_robin(self):
        e = make_engine()
        complete_squads(e)
        random.seed(5)
        t = Tournament.create(e, TournamentSettings(
            format=FORMAT_LEAGUE, double_round_robin=False))
        self.assertEqual(len(t.fixtures), 6)

    def test_knockout_bracket_and_champion(self):
        e = make_engine()
        complete_squads(e)
        random.seed(5)
        t = Tournament.create(e, TournamentSettings(format=FORMAT_KNOCKOUT))
        self.assertEqual(len(t.fixtures), 2)  # two semi-finals first
        self.assertTrue(all(f.knockout for f in t.fixtures))
        t.sim_all_remaining()
        self.assertEqual(len(t.fixtures), 3)  # + final
        self.assertIsNotNone(t.champion_id)
        for f in t.fixtures:
            self.assertNotEqual(f.home_goals, f.away_goals)  # no draws in knockout

    def test_groups_then_knockout(self):
        e = make_engine(n_managers=8, squad_size=2, mins=(1, 0, 0, 1))
        complete_squads(e, groups=("GK", "FWD"))
        random.seed(5)
        t = Tournament.create(e, TournamentSettings(
            format=FORMAT_GROUPS, group_size=4))
        group_fixtures = [f for f in t.fixtures if f.group]
        self.assertEqual(len(group_fixtures), 12)  # 2 groups x 6
        self.assertEqual(sorted({f.group for f in group_fixtures}), ["A", "B"])
        t.sim_all_remaining()
        self.assertIsNotNone(t.champion_id)
        knockout = [f for f in t.fixtures if f.knockout]
        self.assertEqual(len(knockout), 3)  # 2 semis + final


class ManualXiTests(unittest.TestCase):
    def setUp(self):
        self.e = make_engine()
        complete_squads(self.e)
        random.seed(5)
        self.t = Tournament.create(self.e, TournamentSettings(format=FORMAT_LEAGUE))

    def test_auto_xi_prefilled_for_every_manager(self):
        for state in self.t.states.values():
            self.assertEqual(len(state.starting_xi), 4)
            mgr = self.e.manager(state.manager_id)
            self.assertTrue(all(pid in {p.player_id for p in mgr.squad}
                                for pid in state.starting_xi))

    def test_set_starting_xi_happy_path_and_substitutes(self):
        mgr = self.e.manager("m1")
        xi = [p.player_id for p in mgr.squad]  # GK, DEF, MID, FWD as assigned
        self.t.set_starting_xi("m1", "4-4-2", xi)
        state = self.t.states["m1"]
        self.assertEqual(state.formation, "4-4-2")
        self.assertEqual(state.starting_xi, xi)
        self.assertEqual(state.substitutes, [])

    def test_set_starting_xi_validation(self):
        mgr = self.e.manager("m1")
        xi = [p.player_id for p in mgr.squad]
        with self.assertRaises(TournamentError):
            self.t.set_starting_xi("m1", "4-3-3", xi[:3])  # wrong count
        with self.assertRaises(TournamentError):
            self.t.set_starting_xi("m1", "4-3-3", [xi[0], xi[0], xi[2], xi[3]])  # duplicate
        other = self.e.manager("m2").squad[0].player_id
        with self.assertRaises(TournamentError):
            self.t.set_starting_xi("m1", "4-3-3", [xi[0], other, xi[2], xi[3]])  # not owned
        with self.assertRaises(TournamentError):
            self.t.set_starting_xi("m1", "4-3-3", [xi[1], xi[1], xi[2], xi[3]])  # dup (also non-GK slot)
        # Non-GK in the GK slot:
        with self.assertRaises(TournamentError):
            self.t.set_starting_xi("m1", "4-3-3", [xi[3], xi[1], xi[2], xi[0]])

    def test_select_best_xi_exact_positions(self):
        e = self.e
        mgr = e.manager("m1")
        result = select_best_xi(mgr.squad, "4-3-3")
        self.assertEqual(len(result["starting_xi"]), 4)  # squad_size 4, slots truncated


class MatchPlayTests(unittest.TestCase):
    def setUp(self):
        self.e = make_engine()
        complete_squads(self.e)
        random.seed(5)
        self.t = Tournament.create(self.e, TournamentSettings(format=FORMAT_LEAGUE))

    def test_scorers_attributed_for_every_goal(self):
        fixture = self.t.fixtures[0]
        self.t.play_fixture(fixture.fixture_id, detailed=False)
        total_goals = (fixture.home_goals or 0) + (fixture.away_goals or 0)
        self.assertEqual(len(fixture.scorers), total_goals)
        scorers = self.t.top_scorers()
        self.assertEqual(sum(s["goals"] for s in scorers), total_goals)

    def test_detailed_failure_falls_back_to_quick_sim(self):
        fixture = self.t.fixtures[0]
        with patch("tui.helpers.run_detailed_match_nonblocking",
                   side_effect=RuntimeError("detailed engine exploded")):
            played = self.t.play_fixture(fixture.fixture_id, detailed=True)
        self.assertEqual(played.status, "played")
        self.assertIsNotNone(played.home_goals)

    def test_playing_same_fixture_twice_rejected(self):
        fixture = self.t.fixtures[0]
        self.t.play_fixture(fixture.fixture_id)
        with self.assertRaises(TournamentError):
            self.t.play_fixture(fixture.fixture_id)

    def test_temp_league_registration_is_restored(self):
        import manager_mode_career_3 as mm

        self.assertNotIn("__auction_tournament__", mm.real_squads)
        self.t.play_fixture(self.t.fixtures[0].fixture_id)
        self.assertNotIn("__auction_tournament__", mm.real_squads)


class SaveTournamentTests(unittest.TestCase):
    def test_roundtrip_mid_tournament(self):
        e = make_engine()
        complete_squads(e)
        random.seed(5)
        t = Tournament.create(e, TournamentSettings(format=FORMAT_LEAGUE))
        t.play_fixture(t.fixtures[0].fixture_id)
        t.play_fixture(t.fixtures[1].fixture_id)
        with tempfile.TemporaryDirectory() as tmp:
            path = save_game(e, "tourny", save_dir=tmp)
            loaded = load_game(path)
            self.assertIsNotNone(loaded.tournament)
            lt = loaded.tournament
            self.assertEqual(len(lt.fixtures), 12)
            played = [f for f in lt.fixtures if f.status == "played"]
            self.assertEqual(len(played), 2)
            self.assertEqual(played[0].home_goals, t.fixtures[0].home_goals)
            self.assertEqual(len(played[0].scorers), len(t.fixtures[0].scorers))
            # Resume and finish.
            lt.sim_all_remaining()
            self.assertTrue(lt.is_complete)

    def test_v2_save_without_tournament_still_loads(self):
        import json

        from auction.savegame import _integrity

        e = make_engine()
        complete_squads(e)
        with tempfile.TemporaryDirectory() as tmp:
            path = save_game(e, "old", save_dir=tmp)
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload.pop("tournament", None)
            payload["version"] = 2
            body = {k: v for k, v in payload.items() if k != "integrity_hash"}
            payload["integrity_hash"] = _integrity(body)
            path.write_text(json.dumps(payload), encoding="utf-8")
            loaded = load_game(path)
            self.assertIsNone(loaded.tournament)


if __name__ == "__main__":
    unittest.main()
