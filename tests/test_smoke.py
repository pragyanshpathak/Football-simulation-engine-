import py_compile
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class SmokeTests(unittest.TestCase):
    def test_all_primary_modules_compile(self):
        modules = [
            "colors.py",
            "stadium_components.py",
            "stadiums.py",
            "career_calendar.py",
            "football.py",
            "manager_mode_career_3.py",
            "host.py",
            "join.py",
        ]
        for mod in modules:
            with self.subTest(module=mod):
                py_compile.compile(str(ROOT / mod), doraise=True)

    def test_player_simulation_and_serialization(self):
        import football

        p = football.Player("Test Striker")
        d = p.to_dict()
        restored = football.Player.from_dict(d)
        self.assertEqual(restored.name, "Test Striker")
        self.assertEqual(restored.pace, p.pace)
        self.assertEqual(restored.shooting, p.shooting)

        matches, goals, assists = p.simulate_match()
        self.assertGreaterEqual(matches, 3)
        self.assertGreaterEqual(goals, 0)
        self.assertGreaterEqual(assists, 0)

    def test_stadium_persistence_and_team_normalization(self):
        import stadiums
        import manager_mode_career_3 as mm

        self.assertIn("Man Utd", stadiums.stadiums)
        custom = stadiums.get_or_create_stadium("Test FC")
        custom["name"] = "Test Arena"
        self.assertEqual(stadiums.get_or_create_stadium("Test FC")["name"], "Test Arena")
        stadiums.stadiums.pop("Test FC", None)

        self.assertEqual(mm.normalize_team_name("Manchester United"), "Man Utd")
        self.assertEqual(mm.normalize_team_name("Tottenham Hotspur"), "Spurs")

    def test_career_calendar_round_robin(self):
        import career_calendar

        teams = ["Alpha FC", "Beta FC", "Gamma FC", "Delta FC"]
        state = career_calendar.init_calendar_state(teams, "Test League", "Alpha FC", 2026)
        self.assertEqual(len(state["fixtures"]), 12)
        self.assertEqual(len(state["standings"]), 4)


if __name__ == "__main__":
    unittest.main()
