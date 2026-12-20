# Preserved E-RUN3 candidate tests (candidate rejected and reverted).
# Not suite-collected: filename does not match test*.py discovery.

class ReleaseTriggeredRunTests(unittest.TestCase):
    """E-RUN3: onside receiver runs to a release-time behind-line point
    during pass flight; ball trajectory logic unchanged."""

    def _setup(self, atk_side="home", receiver_prog=82.0, carrier_prog=70.0,
               last_def_prog=88.0):
        home_players, away_players = squads()
        match = SpatialMatch(home_players, away_players, "Arsenal", "Chelsea",
                             rng=random.Random(1), duration_minutes=20)
        def_side = "away" if atk_side == "home" else "home"

        def abs_x(prog):
            return prog if atk_side == "home" else 105.0 - prog

        carrier = match.teams[atk_side].agents[5]
        carrier.pos = (abs_x(carrier_prog), 20.0)
        carrier.vel = (0.0, 0.0)
        receiver = next(a for a in match.teams[atk_side].agents if a.slot == "ST")
        receiver.pos = (abs_x(receiver_prog), 30.0)
        receiver.vel = (0.0, 0.0)
        gk = match.teams[def_side].agents[0]
        gk.pos = (abs_x(103.0), 34.0)
        gk.vel = (0.0, 0.0)
        last_def = match.teams[def_side].agents[1]
        last_def.pos = (abs_x(last_def_prog), 34.0)
        last_def.vel = (0.0, 0.0)
        for a in match.teams[atk_side].agents:
            a.active = a is carrier or a is receiver
        for a in match.teams[def_side].agents:
            a.active = a is gk or a is last_def
        match.owner = carrier
        match.ball_state = "owned"
        match.possession_side = atk_side
        match.ball_pos = carrier.pos
        return match, carrier, receiver, last_def

    def test_onside_receiver_activates_run_home(self):
        match, carrier, receiver, _ld = self._setup("home")
        match._make_pass(carrier, receiver, kind="ground")
        self.assertIsNotNone(match.pass_info.get("run_target"))
        self.assertAlmostEqual(match.pass_info["run_target"][0], 91.0, places=1)
        self.assertAlmostEqual(match.pass_info["run_target"][1], 30.0, places=1)
        match._update_targets()
        self.assertAlmostEqual(receiver.target[0], 91.0, places=1)
        self.assertAlmostEqual(receiver.target[1], 30.0, places=1)

    def test_away_direction_run_target_team_relative(self):
        match, carrier, receiver, _ld = self._setup("away")
        match._make_pass(carrier, receiver, kind="ground")
        self.assertIsNotNone(match.pass_info.get("run_target"))
        self.assertAlmostEqual(match.pass_info["run_target"][0], 91.0, places=1)
        match._update_targets()
        self.assertAlmostEqual(receiver.target[0], 105.0 - 91.0, places=1)

    def test_beyond_at_release_no_run(self):
        match, carrier, receiver, _ld = self._setup("home", receiver_prog=95.0)
        match._make_pass(carrier, receiver, kind="ground")
        self.assertIsNone(match.pass_info.get("run_target"))

    def test_too_deep_no_run(self):
        match, carrier, receiver, _ld = self._setup("home", receiver_prog=70.0)
        match._make_pass(carrier, receiver, kind="ground")
        self.assertIsNone(match.pass_info.get("run_target"))

    def test_carrier_too_deep_no_run(self):
        match, carrier, receiver, _ld = self._setup("home", carrier_prog=50.0)
        match._make_pass(carrier, receiver, kind="ground")
        self.assertIsNone(match.pass_info.get("run_target"))

    def test_level_with_last_defender_runs(self):
        match, carrier, receiver, _ld = self._setup("home", receiver_prog=88.0)
        match._make_pass(carrier, receiver, kind="ground")
        self.assertIsNotNone(match.pass_info.get("run_target"))

    def test_run_target_frozen_at_release(self):
        match, carrier, receiver, last_def = self._setup("home")
        match._make_pass(carrier, receiver, kind="ground")
        last_def.pos = (78.0, 34.0)  # line drops after release
        match._update_targets()
        self.assertAlmostEqual(receiver.target[0], 91.0, places=1)

    def test_ball_trajectory_fields_unchanged_by_run(self):
        m1, c1, r1, _ = self._setup("home")
        expected_q = m1._pass_quality(c1, r1, r1.pos, "ground")
        m1._make_pass(c1, r1, kind="ground")
        self.assertEqual(m1.pass_info["kind"], "ground")
        self.assertAlmostEqual(m1.pass_info["speed"], 15.0 + math.hypot(
            r1.pos[0] - c1.pos[0], r1.pos[1] - c1.pos[1]) * 0.05, places=6)
        self.assertAlmostEqual(m1.pass_info["quality"], expected_q, places=9)
        self.assertEqual(m1.pass_info["target"], r1.pos)

    def test_commitment_cleared_on_reception(self):
        match, carrier, receiver, _ld = self._setup("home")
        match._make_pass(carrier, receiver, kind="ground")
        self.assertIsNotNone(match.pass_info.get("run_target"))
        match._set_owned(receiver)
        self.assertIsNone(match.pass_info)
        match._update_targets()
        self.assertGreater(abs(receiver.target[0] - 91.0), 5.0)


