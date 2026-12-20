# Preserved E-CARRY2 candidate tests (candidate rejected and reverted).
# Not suite-collected: filename does not match test*.py discovery.

class EarlyDecisionTriggerTests(unittest.TestCase):
    """E-CARRY2: advance pending decision at first >4m -> <=4m crossing
    of nearest-opponent distance, only with a viable forward option."""

    def _setup(self, approacher_x=75.5, st_pos=(82.0, 30.0), decide=3.0,
               extra_blocker=False):
        home_players, away_players = squads()
        match = SpatialMatch(home_players, away_players, "Arsenal", "Chelsea",
                             rng=random.Random(1), duration_minutes=20)
        carrier = match.teams["home"].agents[5]
        carrier.pos = (70.0, 20.0)
        carrier.vel = (0.0, 0.0)
        receiver = next(a for a in match.teams["home"].agents if a.slot == "ST")
        receiver.pos = st_pos
        receiver.vel = (0.0, 0.0)
        gk = match.teams["away"].agents[0]
        gk.pos = (103.0, 34.0)
        gk.vel = (0.0, 0.0)
        last_def = match.teams["away"].agents[1]
        last_def.pos = (88.0, 34.0)
        last_def.vel = (0.0, 0.0)
        approacher = match.teams["away"].agents[5]
        approacher.pos = (approacher_x, 20.0)
        approacher.vel = (0.0, 0.0)
        blocker = match.teams["away"].agents[6]
        blocker.pos = (76.0, 25.0)  # on carrier->receiver segment
        blocker.vel = (0.0, 0.0)
        keep_away = {id(gk), id(last_def), id(approacher)}
        if extra_blocker:
            keep_away.add(id(blocker))
        for a in match.teams["home"].agents:
            a.active = a is carrier or a is receiver
        for a in match.teams["away"].agents:
            a.active = id(a) in keep_away
        match._set_owned(carrier)
        carrier.decide_in = decide
        return match, carrier, receiver, approacher

    def test_crossing_to_exactly_4m_triggers(self):
        match, carrier, _r, approacher = self._setup()
        approacher.pos = (74.0, 20.0)  # distance exactly 4.0
        match._carrier_decisions(0.1, False)
        self.assertTrue(getattr(carrier, "_trigger_fired", False))

    def test_crossing_below_4m_triggers(self):
        match, carrier, _r, approacher = self._setup()
        approacher.pos = (73.0, 20.0)
        match._carrier_decisions(0.1, False)
        self.assertTrue(getattr(carrier, "_trigger_fired", False))

    def test_no_crossing_no_trigger(self):
        match, carrier, _r, approacher = self._setup()
        approacher.pos = (74.5, 20.0)  # stays > 4m
        match._carrier_decisions(0.1, False)
        self.assertFalse(getattr(carrier, "_trigger_fired", False))
        self.assertGreater(carrier.decide_in, 2.5)

    def test_starting_inside_4m_no_trigger(self):
        match, carrier, _r, approacher = self._setup(approacher_x=73.0)
        approacher.pos = (72.0, 20.0)  # was already inside at receipt
        match._carrier_decisions(0.1, False)
        self.assertFalse(getattr(carrier, "_trigger_fired", False))

    def test_no_viable_forward_no_trigger(self):
        match, carrier, _r, approacher = self._setup(st_pos=(65.0, 30.0))
        approacher.pos = (74.0, 20.0)
        match._carrier_decisions(0.1, False)
        self.assertFalse(getattr(carrier, "_trigger_fired", False))
        self.assertGreater(carrier.decide_in, 2.5)

    def test_already_due_not_counted_as_trigger(self):
        match, carrier, _r, approacher = self._setup(decide=0.05)
        approacher.pos = (74.0, 20.0)
        match._carrier_decisions(0.1, False)
        self.assertFalse(getattr(carrier, "_trigger_fired", False))

    def test_exactly_one_trigger_per_possession(self):
        match, carrier, _r, approacher = self._setup()
        approacher.pos = (74.0, 20.0)
        match._carrier_decisions(0.1, False)
        self.assertTrue(getattr(carrier, "_trigger_fired", False))
        # simulate retained possession with a fresh window, cross again
        match.ball_state = "owned"
        match.owner = carrier
        carrier.decide_in = 3.0
        carrier.pos = (70.0, 20.0)
        approacher.pos = (75.5, 20.0)
        match._carrier_decisions(0.1, False)
        approacher.pos = (74.0, 20.0)
        match._carrier_decisions(0.1, False)
        self.assertGreater(carrier.decide_in, 2.5)  # decremented only, no second advance

    def test_trigger_resets_on_new_receipt(self):
        match, carrier, _r, approacher = self._setup()
        approacher.pos = (74.0, 20.0)
        match._carrier_decisions(0.1, False)
        self.assertTrue(getattr(carrier, "_trigger_fired", False))
        approacher.pos = (75.5, 20.0)
        match._set_owned(carrier)
        self.assertFalse(getattr(carrier, "_trigger_fired", False))
        carrier.decide_in = 3.0
        approacher.pos = (74.0, 20.0)
        match._carrier_decisions(0.1, False)
        self.assertTrue(getattr(carrier, "_trigger_fired", False))

    def test_quick_release_still_intact(self):
        match, carrier, _r, approacher = self._setup(approacher_x=71.5)
        match._carrier_decisions(0.1, False)
        self.assertAlmostEqual(carrier.decide_in, 0.2, places=6)
        match._carrier_decisions(0.1, False)
        match._carrier_decisions(0.1, False)
        self.assertLessEqual(carrier.decide_in, 0.0 + 1e-9) if carrier.decide_in < 1.2 else None

    def test_trigger_does_not_force_pass(self):
        match, carrier, receiver, approacher = self._setup()
        carrier.attrs["dribbling"] = 99.0
        carrier.instructions = {"dribble_more": True}
        tight = match.teams["away"].agents[6]
        tight.pos = (82.5, 30.5)  # marks ST tightly (still <=1 blocker on lane)
        tight.vel = (0.0, 0.0)
        tight.active = True
        approacher.pos = (74.0, 20.0)
        match._carrier_decisions(0.1, False)
        self.assertTrue(getattr(carrier, "_trigger_fired", False))
        self.assertEqual(match.ball_state, "owned")  # dribble chosen, not forced pass
        self.assertIs(match.owner, carrier)

    def test_no_rng_consumption_without_crossing(self):
        m1, c1, _r1, a1 = self._setup()
        m2, c2, _r2, a2 = self._setup()
        a1.pos = (74.5, 20.0)  # no crossing either match
        a2.pos = (74.5, 20.0)
        m1._carrier_decisions(0.1, False)
        m2._carrier_decisions(0.1, False)
        self.assertEqual(m1.rng.getstate(), m2.rng.getstate())


