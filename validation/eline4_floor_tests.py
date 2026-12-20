# Preserved E-LINE4 candidate tests (candidate reverted pending approval).
# Not suite-collected: filename does not match test*.py discovery.

class DefensiveLineFloorTests(unittest.TestCase):
    """E-LINE4: deep-side floor on CB/zonal mark targets.

    Reference = median progress of deepest-subgroup zonal targets;
    mark target progress is floored at ref - 6m (team-relative).
    """

    def _setup(self, def_side="home", attacker_prog=39.0, carrier_prog=60.0,
               deactivate_second_cb=False, press_carrier=False):
        home_players, away_players = squads()
        match = SpatialMatch(home_players, away_players, "Arsenal", "Chelsea",
                             rng=random.Random(1), duration_minutes=20)
        atk_side = "away" if def_side == "home" else "home"

        def abs_x(side, prog):
            return prog if side == "home" else 105.0 - prog

        # Lone marked attacker (ST) + a teammate carrier in possession.
        st = next(a for a in match.teams[atk_side].agents if a.slot == "ST")
        st.pos = (abs_x(def_side, attacker_prog), 34.0)
        st.vel = (0.0, 0.0)
        carrier = match.teams[atk_side].agents[5]
        carrier.pos = (abs_x(def_side, carrier_prog), 20.0)
        carrier.vel = (0.0, 0.0)
        for a in match.teams[atk_side].agents:
            a.active = a is st or a is carrier
        # Far-side winger for the zonal-mark case.
        lw = next(a for a in match.teams[atk_side].agents if a.slot == "LW")
        lw.pos = (abs_x(def_side, attacker_prog), 55.0 if def_side == "home" else 13.0)
        lw.vel = (0.0, 0.0)
        lw.active = True
        # Press bait: defending FWD nearest the carrier soaks up press slots.
        bait = next(a for a in match.teams[def_side].agents if a.slot == "ST")
        bait.pos = (carrier.pos[0] + (1.0 if def_side == "home" else -1.0), 21.0)
        bait.vel = (0.0, 0.0)
        if deactivate_second_cb:
            cbs = [a for a in match.teams[def_side].agents if a.slot == "CB"]
            cbs[1].active = False
        match.owner = carrier
        match.ball_state = "owned"
        match.possession_side = atk_side
        match.ball_pos = carrier.pos
        return match, def_side, st, lw, bait

    def _cb(self, match, side):
        return next(a for a in match.teams[side].agents if a.slot == "CB")

    def test_normal_marking_unchanged_home_defending(self):
        match, side, _st, _lw, _bait = self._setup("home", attacker_prog=39.0)
        match._update_targets()
        prog = match.progress(side, self._cb(match, side).target[0])
        self.assertAlmostEqual(prog, 0.82 * 39.0, places=1)

    def test_deep_mark_floored_home_defending(self):
        match, side, _st, _lw, _bait = self._setup("home", attacker_prog=9.0)
        match._update_targets()
        prog = match.progress(side, self._cb(match, side).target[0])
        self.assertGreater(prog, 14.5)
        self.assertLess(prog, 17.5)  # ref ~21.9, floor ~15.9

    def test_deep_mark_floored_away_defending(self):
        match, side, _st, _lw, _bait = self._setup("away", attacker_prog=9.0)
        match._update_targets()
        prog = match.progress(side, self._cb(match, side).target[0])
        self.assertGreater(prog, 14.5)
        self.assertLess(prog, 17.5)

    def test_normal_marking_unchanged_away_defending(self):
        match, side, _st, _lw, _bait = self._setup("away", attacker_prog=39.0)
        match._update_targets()
        prog = match.progress(side, self._cb(match, side).target[0])
        self.assertAlmostEqual(prog, 0.82 * 39.0, places=1)

    def test_zonal_mark_floored(self):
        match, side, _st, _lw, _bait = self._setup(
            "home", attacker_prog=9.0, deactivate_second_cb=True)
        match._update_targets()
        rb = next(a for a in match.teams[side].agents if a.slot == "RB")
        prog = match.progress(side, rb.target[0])
        self.assertGreater(prog, 14.5)
        self.assertLess(prog, 17.5)

    def test_press_target_not_floored(self):
        match, side, _st, _lw, bait = self._setup(
            "home", attacker_prog=9.0, carrier_prog=10.0)
        match._update_targets()
        # Bait is first presser: target is the carrier point (prog 10),
        # below the floor, and must remain unchanged.
        self.assertAlmostEqual(match.progress(side, bait.target[0]), 10.0, places=1)

    def test_gk_target_not_floored(self):
        match, side, _st, _lw, _bait = self._setup("home", attacker_prog=9.0)
        match._update_targets()
        gk = match.teams[side].gk()
        self.assertLess(match.progress(side, gk.target[0]), 12.0)

    def test_missing_defenders_safe(self):
        match, side, _st, _lw, _bait = self._setup("home", attacker_prog=9.0)
        for a in match.teams[side].agents:
            if a.group == "DEF":
                a.active = False
        match._update_targets()  # must not raise
        match._update_targets()


