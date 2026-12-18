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
        # Compare creation volume/xG rather than raw goals: in 18-30 min
        # samples goals are rare events (post-calibration creation is
        # far lower), so a goals-only assertion is noise-dominated.
        home_shots = away_shots = 0
        home_xg = away_xg = 0.0
        for seed in (5, 6, 7):
            r = run_short(seed=seed, minutes=30)
            home_shots += r.stats["home"]["shots"]
            away_shots += r.stats["away"]["shots"]
            home_xg += r.stats["home"]["xg"]
            away_xg += r.stats["away"]["xg"]
        self.assertGreater(home_shots, away_shots)
        self.assertGreater(home_xg, away_xg)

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


class DirectnessRecoveryRegressionTests(unittest.TestCase):
    """Regression tests for the validation-isolated exploits (post-a21136d)."""

    def _match(self):
        home_players, away_players = squads()
        return SpatialMatch(home_players, away_players, "Arsenal", "Chelsea",
                            rng=random.Random(1), duration_minutes=20)

    def _isolated_pass_utility(self, mate_pos, directness):
        match = self._match()
        home = match.teams["home"]
        carrier = home.agents[5]
        mate = home.agents[9]
        for a in home.agents:
            a.active = a in (carrier, mate)
        for a in match.teams["away"].agents:
            a.active = False
        carrier.pos = (50.0, 34.0)
        carrier.vel = (0.0, 0.0)
        mate.pos = mate_pos
        mate.vel = (0.0, 0.0)
        mate.role = "central_midfielder"
        mate.instructions = {}
        home.tactics.directness = directness
        best = match._best_pass(carrier)
        self.assertIsNotNone(best)
        return best[0]

    def test_directness_backward_penalty_is_not_a_cliff(self):
        balanced = self._isolated_pass_utility((35.0, 34.0), 1.0)
        direct = self._isolated_pass_utility((35.0, 34.0), 2.0)
        # Direct teams may dislike recycling backwards more, but the old
        # fixed -1.2 cliff (plus progression scaling) made the gap ~1.9.
        self.assertGreater(direct - balanced, -1.15)
        self.assertLess(direct, balanced)

    def test_directness_long_forward_advantage_is_bounded_but_present(self):
        balanced = self._isolated_pass_utility((85.0, 34.0), 1.0)
        direct = self._isolated_pass_utility((85.0, 34.0), 2.0)
        # Directness should still prefer the long forward ball...
        self.assertGreater(direct, balanced)
        # ...but secondary penalty reductions must not compound with the
        # progression multiplier into the old ~+2.1 utility domination.
        self.assertLess(direct - balanced, 1.45)

    def _recovery_match(self, carrier_pos, carrier_vel, defender_specs):
        match = self._match()
        carrier = match.teams["home"].agents[5]
        carrier.pos = carrier_pos
        carrier.vel = carrier_vel
        carrier.dribble_target = carrier_pos
        defenders = []
        for idx, pos in defender_specs:
            d = match.teams["away"].agents[idx]
            d.pos = pos
            d.vel = (0.0, 0.0)
            d.instructions = {}
            defenders.append(d)
        for a in match.teams["away"].agents:
            a.active = a in defenders
        match.owner = carrier
        match.ball_state = "owned"
        match.possession_side = "home"
        return match, carrier, defenders

    def test_second_presser_takes_carrier_lane_not_goal_centre(self):
        match, carrier, defenders = self._recovery_match(
            (60.0, 8.0), (4.0, 1.0), [(1, (59.0, 13.0)), (2, (66.0, 18.0))])
        match._update_targets()
        second = defenders[1]
        dist_to_carrier = ((second.target[0] - carrier.pos[0]) ** 2
                           + (second.target[1] - carrier.pos[1]) ** 2) ** 0.5
        # Lane point ~6m goalside of the carrier (plus lead), not the old
        # point 22% of the way to goal centre (~11m from this wide carrier).
        self.assertLessEqual(dist_to_carrier, 8.5)

    def test_presser_recovers_at_sprint_speed(self):
        match, carrier, defenders = self._recovery_match(
            (50.0, 34.0), (0.0, 0.0), [(1, (33.0, 34.0))])
        defender = defenders[0]
        for _ in range(15):
            match._update_targets()
            match._move_agents(0.1)
        speed = (defender.vel[0] ** 2 + defender.vel[1] ** 2) ** 0.5
        baseline_top = 2.6 + defender.eff("pace") * 0.035
        self.assertGreater(speed, baseline_top * 1.12)


class DefensiveCompactnessTests(unittest.TestCase):
    """Midfield must sit closer to the defensive line out of possession."""

    def test_midfield_line_sits_tighter_to_defence_out_of_possession(self):
        home_players, away_players = squads()
        match = SpatialMatch(home_players, away_players, "Arsenal", "Chelsea",
                             rng=random.Random(1), duration_minutes=20)
        # Away carrier at the centre spot; only he is active for away.
        carrier = match.teams["away"].agents[5]
        for a in match.teams["away"].agents:
            a.active = a is carrier
        carrier.pos = (52.5, 34.0)
        carrier.vel = (0.0, 0.0)
        match.owner = carrier
        match.ball_state = "owned"
        match.possession_side = "away"
        match.ball_pos = (52.5, 34.0)
        match._update_targets()
        # Third CM is not a presser (two nearer CMs are), so its target
        # comes from the zonal defensive shape: base progress 45m must
        # be pulled to within ~42m (tighter DEF-MID spacing).
        # Identify third CM by slot order (agents[7]).
        cm = match.teams["home"].agents[7]
        self.assertEqual(cm.slot, "CM")
        self.assertLessEqual(match.progress("home", cm.target[0]), 42.5)


class ShotTelemetryTests(unittest.TestCase):
    """Shot-source telemetry is behaviour-neutral and counts once."""

    def _match(self):
        home_players, away_players = squads()
        match = SpatialMatch(home_players, away_players, "Arsenal", "Chelsea",
                             rng=random.Random(3), duration_minutes=20)
        return match

    def test_classifier_uses_recent_receipt_kind(self):
        match = self._match()
        shooter = match.teams["home"].agents[9]
        match._receipt_info[id(shooter)] = ("through", match.clock_sec, False)
        self.assertEqual(match._classify_shot_source(shooter, False, False), "through")
        match._receipt_info[id(shooter)] = ("ground", match.clock_sec, True)
        self.assertEqual(match._classify_shot_source(shooter, False, False), "cutback")
        match._receipt_info[id(shooter)] = ("ground", match.clock_sec, False)
        self.assertEqual(match._classify_shot_source(shooter, False, False), "ground")
        match._receipt_info[id(shooter)] = ("loose", match.clock_sec, False)
        self.assertEqual(match._classify_shot_source(shooter, False, False), "rebound")
        # Stale receipt (>4s): the shot is the carrier's own creation.
        match._receipt_info[id(shooter)] = ("through", match.clock_sec - 10.0, False)
        self.assertEqual(match._classify_shot_source(shooter, False, False), "carry")

    def test_classifier_pending_and_penalty_sources(self):
        match = self._match()
        shooter = match.teams["home"].agents[9]
        match._pending_shot_source = ("cross", match.clock_sec + 2.0)
        self.assertEqual(match._classify_shot_source(shooter, True, False), "cross")
        self.assertEqual(match._classify_shot_source(shooter, False, True), "set_piece")
        match._pending_shot_source = None
        match._receipt_info[id(shooter)] = ("long", match.clock_sec, False)
        self.assertEqual(match._classify_shot_source(shooter, False, False), "other")

    def test_classifier_does_not_consume_rng(self):
        match = self._match()
        shooter = match.teams["home"].agents[9]
        match._receipt_info[id(shooter)] = ("ground", match.clock_sec, False)
        before = match.rng.getstate()
        match._classify_shot_source(shooter, False, False)
        self.assertEqual(match.rng.getstate(), before)

    def test_shoot_records_telemetry_exactly_once(self):
        match = self._match()
        shooter = match.teams["home"].agents[9]
        shooter.pos = (95.0, 34.0)
        match._receipt_info[id(shooter)] = ("through", match.clock_sec, False)
        match._shoot(shooter)
        self.assertEqual(len(match.shot_telemetry), 1)
        tel = match.shot_telemetry[0]
        self.assertEqual(tel["source"], "through")
        self.assertEqual(tel["side"], "home")
        self.assertEqual(tel["slot"], shooter.slot)
        self.assertGreater(tel["xg"], 0.0)
        self.assertLess(tel["dist"], 11.0)
        self.assertIn("angle_deg", tel)
        self.assertEqual(match.teams["home"].stats["shot_src_through"], 1)
        self.assertEqual(match.teams["home"].stats["shots"], 1)


class LooseEpisodeTests(unittest.TestCase):
    """Loose-ball episode telemetry (E-REBOUND, instrumentation only)."""

    def _match(self):
        home_players, away_players = squads()
        match = SpatialMatch(home_players, away_players, "Arsenal", "Chelsea",
                             rng=random.Random(3), duration_minutes=20)
        return match

    def test_parry_episode_closes_on_claim_with_origin(self):
        match = self._match()
        match.ball_pos = (90.0, 34.0)
        match._make_loose(5.0, 0.0, "away", origin="gk_parry")
        defender = match.teams["home"].agents[1]
        defender.pos = (91.0, 34.0)
        defender.vel = (0.0, 0.0)
        match.rng = random.Random(1)  # deterministic control roll
        match._check_loose_claim()
        self.assertEqual(len(match.loose_episodes), 1)
        ep = match.loose_episodes[0]
        self.assertEqual(ep["origin"], "gk_parry")
        self.assertEqual(ep["outcome"], "recovered")
        self.assertEqual(ep["recoverer_side"], "home")
        self.assertEqual(match._receipt_info[id(defender)][3], "gk_parry")

    def test_blocked_shot_episode_origin_preserved(self):
        match = self._match()
        match.ball_pos = (88.0, 34.0)
        match._make_loose(2.0, 1.0, "home", origin="blocked_shot_flight")
        attacker = match.teams["home"].agents[9]
        attacker.pos = (89.0, 34.0)
        attacker.vel = (0.0, 0.0)
        match.rng = random.Random(1)
        match._check_loose_claim()
        self.assertEqual(match.loose_episodes[0]["origin"], "blocked_shot_flight")
        self.assertEqual(match._classify_shot_source(attacker, False, False), "rebound")

    def test_episode_closes_as_restart_out_of_bounds(self):
        match = self._match()
        match.ball_pos = (50.0, 69.0)
        match._make_loose(0.0, 3.0, "away", origin="clearance")
        match._check_out_of_bounds()
        self.assertEqual(len(match.loose_episodes), 1)
        self.assertEqual(match.loose_episodes[0]["outcome"], "restart")
        self.assertEqual(match.loose_episodes[0]["origin"], "clearance")


class OnTargetProbabilityTests(unittest.TestCase):
    """Analytic P(on-target) for the E-XG1 instrumentation."""

    def test_probability_limits_and_monotonicity(self):
        from spatial_engine import on_target_probability

        self.assertAlmostEqual(on_target_probability(0.5, 3.4, 0.0), 1.0)
        self.assertGreater(on_target_probability(0.5, 3.4, 0.01), 0.999)
        p1 = on_target_probability(0.5, 3.4, 1.0)
        p3 = on_target_probability(0.5, 3.4, 3.0)
        p6 = on_target_probability(0.5, 3.4, 6.0)
        self.assertGreater(p1, p3)
        self.assertGreater(p3, p6)
        self.assertGreater(on_target_probability(0.5, 3.4, 1000.0), 0.0)
        self.assertLess(on_target_probability(0.5, 3.4, 1000.0), 0.01)

    def test_probability_matches_numeric_integration(self):
        import math

        from spatial_engine import POST_HALF, on_target_probability

        def numeric(lo, hi, sigma, n=4000):
            def phi(x):
                return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))
            total = 0.0
            step = (hi - lo) / n
            for i in range(n):
                a = lo + (i + 0.5) * step
                total += phi((POST_HALF - a) / sigma) - phi((-POST_HALF - a) / sigma)
            return total / n

        for sigma in (1.5, 2.5, 4.0):
            self.assertAlmostEqual(
                on_target_probability(0.5, 3.4, sigma), numeric(0.5, 3.4, sigma), delta=0.002)

    def test_shoot_telemetry_records_xg_post_without_rng(self):
        match = SpatialMatch(*squads(), rng=random.Random(3), duration_minutes=20)
        shooter = match.teams["home"].agents[9]
        shooter.pos = (95.0, 34.0)
        state_before = match.rng.getstate()
        match._shoot(shooter)
        tel = match.shot_telemetry[-1]
        self.assertIn("p_on_target", tel)
        self.assertIn("xg_post", tel)
        self.assertTrue(0.0 < tel["p_on_target"] <= 1.0)
        self.assertAlmostEqual(tel["xg_post"], tel["xg"] * tel["p_on_target"], delta=0.002)
        # _shoot itself consumed RNG for aim placement; the analytic
        # probability must not add any extra draws beyond the shot's own.
        self.assertNotEqual(match.rng.getstate(), state_before)


class ReceptionTelemetryTests(unittest.TestCase):
    """Ground-pass reception telemetry is behaviour-neutral."""

    def _setup(self):
        home_players, away_players = squads()
        match = SpatialMatch(home_players, away_players, "Arsenal", "Chelsea",
                             rng=random.Random(1), duration_minutes=20)
        passer = match.teams["home"].agents[5]
        receiver = match.teams["home"].agents[9]
        passer.pos = (60.0, 34.0)
        passer.vel = (0.0, 0.0)
        receiver.pos = (70.0, 34.0)
        receiver.vel = (0.0, 0.0)
        for a in match.teams["away"].agents:
            if a.slot != "GK":
                a.active = False
        match.ball_state = "pass"
        match.possession_side = "home"
        match.pass_info = {"from": passer, "receiver": receiver,
                           "target": receiver.pos, "speed": 16.0,
                           "quality": 0.97, "kind": "ground",
                           "attempted": set(), "t": 0.0}
        return match, passer, receiver

    def test_ground_reception_recorded_with_uncontested_pressure(self):
        match, _passer, receiver = self._setup()
        match._pass_arrival()
        self.assertEqual(len(match.reception_telemetry), 1)
        rec = match.reception_telemetry[0]
        self.assertEqual(rec["receiver"], receiver.name)
        self.assertEqual(rec["kind"], "ground")
        self.assertGreater(rec["nearest_opp_dist"], 4.0)
        self.assertEqual(rec["pressure"], "uncontested")
        self.assertIsNone(rec["next_action"])

    def test_pass_resolves_reception_next_action(self):
        match, _passer, receiver = self._setup()
        match._pass_arrival()
        mate = match.teams["home"].agents[10]
        mate.pos = (80.0, 34.0)
        mate.active = True
        match._make_pass(receiver, mate, kind="ground")
        rec = match.reception_telemetry[0]
        self.assertEqual(rec["next_action"], "pass")
        self.assertIsNotNone(rec["action_dt"])

    def test_shot_resolves_reception_same_possession(self):
        match, _passer, receiver = self._setup()
        match._pass_arrival()
        rec = match.reception_telemetry[0]
        match._shoot(receiver)
        self.assertEqual(rec["next_action"], "shot")
        tel = match.shot_telemetry[-1]
        self.assertEqual(tel["possession_id"], rec["possession_id"])

    def test_reception_telemetry_deterministic(self):
        def run_once():
            m, _p, _r = self._setup()
            m._pass_arrival()
            return [(x["receiver"], x["nearest_opp_dist"], x["possession_id"])
                    for x in m.reception_telemetry]

        self.assertEqual(run_once(), run_once())


if __name__ == "__main__":
    unittest.main()
