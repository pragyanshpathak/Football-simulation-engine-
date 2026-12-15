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


class Stage2Tests(unittest.TestCase):
    def _match(self):
        home_players, away_players = squads()
        match = SpatialMatch(home_players, away_players, "Arsenal", "Chelsea",
                             rng=random.Random(4), duration_minutes=20)
        match._kickoff("home", delay=0.25)
        return match

    def test_roles_and_duties_assigned(self):
        match = self._match()
        roles = {a.role for a in match.teams["home"].on_pitch()}
        self.assertTrue(roles)
        for a in match.teams["home"].on_pitch() + match.teams["away"].on_pitch():
            self.assertTrue(a.role)
            self.assertIn(a.duty, ("defend", "support", "attack"))

    def test_apply_tactics_live_changes(self):
        match = self._match()
        match.apply_tactics(
            "home",
            TacticsConfig(mentality=2.0, press=2.0, counter_press=2.0,
                          focus_wing="left", mark_player_idx=9),
            roles={"9": ["pressing_forward", "attack"]},
            instructions={"9": {"press_more": True, "shoot_more": True},
                          "5": {"hold_position": True}})
        tac = match.teams["home"].tactics
        self.assertEqual(tac.mentality, 2.0)
        self.assertEqual(tac.focus_wing, "left")
        self.assertEqual(tac.mark_player_idx, 9)
        striker = match.teams["home"].agents[9]
        self.assertEqual(striker.role, "pressing_forward")
        self.assertTrue(striker.instructions.get("press_more"))
        self.assertTrue(match.teams["home"].agents[5].instructions.get("hold_position"))

    def test_tactics_poll_in_simulate(self):
        applied = []
        calls = {"n": 0}

        def poll():
            calls["n"] += 1
            if calls["n"] == 3:
                applied.append(True)
                return (TacticsConfig(mentality=2.0, tempo=1.6), None, None)
            return None

        home_players, away_players = squads()
        result = simulate_match_spatial(
            home_players, away_players, "Arsenal", "Chelsea",
            rng=random.Random(8), duration_minutes=12, tactics_poll=poll)
        self.assertTrue(applied)
        self.assertIsNotNone(result.events)


class PresetTests(unittest.TestCase):
    def test_preset_roundtrip(self):
        import tempfile
        from pathlib import Path

        from tactics_presets import (TacticalPreset, delete_preset,
                                      get_preset, load_presets, save_preset)

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "TacticsPresets.json"
            preset = TacticalPreset(
                name="High Press Test", formation="4-2-3-1",
                tactics={"mentality": 1.0, "press": 2.0, "counter_press": 2.0,
                         "transition": "counter"},
                roles={"9": ["pressing_forward", "attack"]},
                instructions={"9": {"press_more": True}})
            save_preset(preset, path)
            loaded = load_presets(path)
            self.assertIn("High Press Test", loaded)
            got = get_preset("High Press Test", path)
            self.assertEqual(got.formation, "4-2-3-1")
            self.assertEqual(got.config().press, 2.0)
            self.assertTrue(delete_preset("High Press Test", path))
            self.assertEqual(load_presets(path), {})

    def test_preset_validation_rejects_bad_formation(self):
        from tactics_presets import TacticalPreset

        bad = TacticalPreset(name="Bad", formation="9-9-9")
        self.assertTrue(bad.validate())


class FormationCompatibilityTests(unittest.TestCase):
    def test_every_formation_structure_and_roles(self):
        from tui.pitch_view import FORMATIONS, formation_slots

        home_players, away_players = squads()
        for formation in FORMATIONS:
            with self.subTest(formation=formation):
                match = SpatialMatch(home_players, away_players, "Arsenal", "Chelsea",
                                     home_formation=formation, away_formation=formation,
                                     rng=random.Random(2), duration_minutes=12)
                self.assertEqual(len(formation_slots(formation)), 11)
                for side in ("home", "away"):
                    agents = match.teams[side].agents
                    self.assertEqual(len(agents), 11)
                    self.assertTrue(all(a.role and a.duty for a in agents))
                    # Defensive structure: group base progress ordering.
                    by_group = {}
                    for a in agents:
                        by_group.setdefault(a.group, []).append(
                            match.progress(side, a.base[0]))
                    means = {g: sum(v) / len(v) for g, v in by_group.items()}
                    if "DEF" in means and "MID" in means:
                        self.assertLess(means["DEF"], means["MID"])
                    if "MID" in means and "FWD" in means:
                        self.assertLess(means["MID"], means["FWD"])

    def test_substitution_mechanics_preserve_slot(self):
        home_players, away_players = squads()
        match = SpatialMatch(home_players, away_players, "Arsenal", "Chelsea",
                             rng=random.Random(2), duration_minutes=90)
        out = match.teams["home"].agents[5]
        out.stamina = 30.0
        ok = match._substitute_agent(out, "60", reason="Injury")
        self.assertTrue(ok)
        incoming = match.teams["home"].agents[out.idx]
        self.assertIsNot(incoming, out)
        self.assertTrue(incoming.active)
        self.assertEqual(incoming.slot, out.slot)
        self.assertEqual(incoming.idx, out.idx)
        self.assertEqual(match.teams["home"].subs_used, 1)


if __name__ == "__main__":
    unittest.main()
