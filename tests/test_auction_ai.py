import random
import unittest

from auction.ai import (
    PERSONALITY_AGGRESSIVE,
    PERSONALITY_BARGAIN,
    PERSONALITY_OPPORTUNIST,
    PERSONALITY_TACTICAL,
    PERSONALITY_YOUTH,
    AuctionAI,
)
from auction.engine import AuctionEngine
from auction.models import FORMAT_FREE, FORMAT_TURN, AuctionSettings, Manager, PoolPlayer
from auction.squad import is_squad_complete


def pp(name, group="FWD", position="ST", rating=85, age=25, value=30_000_000):
    return PoolPlayer(player_id=f"L::C::{name}", name=name, position=position,
                      group=group, rating=rating, age=age, club="C", league="L",
                      value_eur=value)


def ai_manager(mid="ai1", personality=PERSONALITY_TACTICAL, budget=250_000_000,
               squad=None, difficulty=1.0):
    return Manager(manager_id=mid, name=mid, club_name=f"FC {mid}", kind="ai",
                   personality=personality, difficulty=difficulty,
                   budget_eur=budget, squad=list(squad or []))


def brain(personality, manager=None, settings=None, seed=1):
    return AuctionAI(manager or ai_manager(personality=personality),
                     settings or AuctionSettings(),
                     rng=random.Random(seed))


def make_player(name, rating, age=25, position="ST"):
    return {"name": name, "position": position, "rating": rating,
            "age": age, "potential": rating}


def small_squads():
    return {"League A": {
        "Club One": [make_player("Star One", 88, 26, "ST"),
                     make_player("Star Two", 84, 27, "CM")],
        "Club Two": [make_player("Star Three", 79, 28, "CB"),
                     make_player("Star Four", 91, 25, "CAM")],
    }}


class PersonalityTests(unittest.TestCase):
    def test_aggressive_bids_more_on_elite_than_bargain_hunter(self):
        # Value chosen so neither AI hits its fair-share cap: the gap then
        # comes from the elite bonus + willingness + fair-share parameters.
        player = pp("Elite", rating=91, value=15_000_000)
        agg = brain(PERSONALITY_AGGRESSIVE, seed=1).max_bid(player)
        bar = brain(PERSONALITY_BARGAIN, seed=1).max_bid(player)
        self.assertGreater(agg, bar * 1.25)

    def test_bargain_hunter_refuses_overpaying(self):
        player = pp("Target", rating=80, value=40_000_000)
        ai = brain(PERSONALITY_BARGAIN, seed=3)
        action, amount = ai.decide_bid(player, 60_000_000, 60_500_000)
        self.assertIn(action, ("pass", "withdraw"))
        self.assertIsNone(amount)

    def test_youth_specialist_prefers_young_players(self):
        young = pp("Young", rating=85, age=20, value=12_000_000)
        old = pp("Old", rating=85, age=33, value=12_000_000)
        ai = brain(PERSONALITY_YOUTH, seed=2)
        self.assertGreater(ai.max_bid(young), ai.max_bid(old) * 1.4)

    def test_tactical_manager_pays_more_for_needed_position(self):
        settings = AuctionSettings(min_goalkeepers=0, min_defenders=1,
                                   min_midfielders=0, min_forwards=0, budget_per_manager_eur=250_000_000)
        needy = ai_manager(personality=PERSONALITY_TACTICAL)
        filled = ai_manager(personality=PERSONALITY_TACTICAL,
                            squad=[pp("Back", "DEF", "CB")])
        player = pp("New Back", "DEF", "CB", value=30_000_000)
        a = AuctionAI(needy, settings, rng=random.Random(5))
        b = AuctionAI(filled, settings, rng=random.Random(5))
        self.assertGreater(a.max_bid(player), b.max_bid(player))

    def test_opportunist_spends_more_when_market_is_hot(self):
        player = pp("Target", value=12_000_000)
        cold = brain(PERSONALITY_OPPORTUNIST, seed=5)
        hot = brain(PERSONALITY_OPPORTUNIST, seed=5)
        ctx = {"interested_count": 6, "recent_bids": 5}
        self.assertGreater(hot.max_bid(player, ctx), cold.max_bid(player))

    def test_ai_respects_budget_and_first_bid_bounds(self):
        player = pp("Target", value=40_000_000)
        for personality in (PERSONALITY_AGGRESSIVE, PERSONALITY_BARGAIN,
                            PERSONALITY_YOUTH, PERSONALITY_TACTICAL,
                            PERSONALITY_OPPORTUNIST):
            ai = brain(personality, seed=4)
            self.assertLessEqual(ai.max_bid(player), ai.manager.budget_eur)
            opening = ai.choose_first_bid(player)
            if opening is not None:
                self.assertGreaterEqual(opening, ai.settings.min_first_bid_eur)
                self.assertLessEqual(opening, ai.manager.budget_eur)

    def test_ai_with_tiny_budget_passes_first_bid(self):
        ai = brain(PERSONALITY_AGGRESSIVE,
                   manager=ai_manager(personality=PERSONALITY_AGGRESSIVE, budget=100_000),
                   seed=1)
        self.assertIsNone(ai.choose_first_bid(pp("Target", value=40_000_000)))


class EngineIntegrationTests(unittest.TestCase):
    def make_engine(self, specs, fmt=FORMAT_TURN, seed=1, clock=None):
        settings = AuctionSettings(format=fmt)
        return AuctionEngine.create(settings, specs, squads=small_squads(),
                                    clock=clock or (lambda: 1000.0),
                                    rng=random.Random(seed))

    def test_ai_makes_first_bid_when_asked(self):
        specs = [
            {"manager_id": "ai1", "name": "AI One", "club_name": "FC AI", "kind": "ai",
             "personality": PERSONALITY_AGGRESSIVE},
            {"manager_id": "h2", "name": "Human", "club_name": "FC H"},
        ]
        e = self.make_engine(specs)
        player = next(p for p in e.pool.players if p.name == "Star One")
        lot = e.start_next_lot(player=player, first_bidder_id="ai1")
        ai = AuctionAI(e.manager("ai1"), e.settings, rng=random.Random(2))
        self.assertEqual(ai.act_for_manager(e), "bid")
        self.assertEqual(lot.leader_id, "ai1")
        self.assertGreaterEqual(lot.current_bid_eur, e.settings.min_first_bid_eur)

    def test_ai_outbids_human_in_turn_order(self):
        specs = [
            {"manager_id": "ai1", "name": "AI One", "club_name": "FC AI", "kind": "ai",
             "personality": PERSONALITY_AGGRESSIVE},
            {"manager_id": "h2", "name": "Human Two", "club_name": "FC H2"},
            {"manager_id": "h3", "name": "Human Three", "club_name": "FC H3"},
        ]
        e = self.make_engine(specs)
        player = next(p for p in e.pool.players if p.name == "Star One")
        lot = e.start_next_lot(player=player, first_bidder_id="h2")
        e.place_first_bid("h2", 5_000_000)
        e.pass_turn("h3")  # turn -> ai1
        ai = AuctionAI(e.manager("ai1"), e.settings, rng=random.Random(2))
        self.assertEqual(ai.act_for_manager(e), "bid")
        self.assertEqual(lot.leader_id, "ai1")
        self.assertGreater(lot.current_bid_eur, 5_000_000)


class AiOnlySoakTests(unittest.TestCase):
    def test_eight_ai_managers_complete_auction(self):
        personalities = [
            PERSONALITY_AGGRESSIVE, PERSONALITY_BARGAIN, PERSONALITY_YOUTH,
            PERSONALITY_TACTICAL, PERSONALITY_OPPORTUNIST, PERSONALITY_AGGRESSIVE,
            PERSONALITY_BARGAIN, PERSONALITY_TACTICAL,
        ]
        settings = AuctionSettings(
            format=FORMAT_FREE, squad_size=6,
            min_goalkeepers=1, min_defenders=2, min_midfielders=2, min_forwards=1,
        )
        specs = [
            {"manager_id": f"ai{i + 1}", "name": f"AI {i + 1}",
             "club_name": f"FC AI{i + 1}", "kind": "ai", "personality": p}
            for i, p in enumerate(personalities)
        ]
        clock_box = {"now": 1000.0}
        e = AuctionEngine.create(settings, specs, clock=lambda: clock_box["now"],
                                 rng=random.Random(11))
        brains = {
            m.manager_id: AuctionAI(m, settings, rng=random.Random(100 + i))
            for i, m in enumerate(e.managers)
        }

        lots = 0
        while not all(is_squad_complete(m, settings) for m in e.managers):
            self.assertLess(lots, 800, "auction did not finish within 800 lots")
            if e.current_lot is None or e.current_lot.status in ("sold", "unsold"):
                e.start_next_lot()
                lots += 1
            lot = e.current_lot
            if lot.status == "awaiting_first_bid":
                brains[lot.current_turn_id].act_for_manager(e)
                continue
            # free format: one bidding round over all AIs, then advance time
            any_bid = False
            for brain in brains.values():
                if lot.status != "active":
                    break
                if brain.act_for_manager(e) == "bid":
                    any_bid = True
            if lot.status == "active" and not any_bid:
                clock_box["now"] += settings.closing_wait_seconds + 1
                e.tick()

        for m in e.managers:
            self.assertTrue(is_squad_complete(m, settings), m.manager_id)
            self.assertGreaterEqual(m.budget_eur, 0)
            self.assertEqual(m.budget_eur + m.total_spent_eur,
                             settings.budget_per_manager_eur)
        sold = [h for h in e.history if h.kind == "sold"]
        self.assertGreaterEqual(len(sold), 8 * settings.squad_size)


class DefaultSettingsGateTests(unittest.TestCase):
    """Phase 10 gate: at the real defaults (>=80 pool, €250M, 18-man
    squads, 8 AI managers) the auction must complete legal squads for
    everyone without exhausting budgets or the pool."""

    def test_eight_ai_complete_default_auction(self):
        personalities = [
            PERSONALITY_AGGRESSIVE, PERSONALITY_BARGAIN, PERSONALITY_YOUTH,
            PERSONALITY_TACTICAL, PERSONALITY_OPPORTUNIST, PERSONALITY_AGGRESSIVE,
            PERSONALITY_BARGAIN, PERSONALITY_TACTICAL,
        ]
        settings = AuctionSettings(format=FORMAT_FREE)  # all defaults
        specs = [
            {"manager_id": f"ai{i + 1}", "name": f"AI {i + 1}",
             "club_name": f"FC AI{i + 1}", "kind": "ai", "personality": p}
            for i, p in enumerate(personalities)
        ]
        clock_box = {"now": 1000.0}
        e = AuctionEngine.create(settings, specs, clock=lambda: clock_box["now"],
                                 rng=random.Random(11))
        brains = {
            m.manager_id: AuctionAI(m, settings, rng=random.Random(100 + i))
            for i, m in enumerate(e.managers)
        }
        lots = 0
        while not all(is_squad_complete(m, settings) for m in e.managers):
            self.assertLess(lots, 1000, "default auction did not complete")
            if e.current_lot is None or e.current_lot.status in ("sold", "unsold"):
                e.start_next_lot()
                lots += 1
            lot = e.current_lot
            if lot.status == "awaiting_first_bid":
                brains[lot.current_turn_id].act_for_manager(e)
                continue
            any_bid = False
            for brain in brains.values():
                if lot.status != "active":
                    break
                if brain.act_for_manager(e) == "bid":
                    any_bid = True
            if lot.status == "active" and not any_bid:
                clock_box["now"] += settings.closing_wait_seconds + 1
                e.tick()
        for m in e.managers:
            self.assertTrue(is_squad_complete(m, settings), m.manager_id)
            self.assertGreaterEqual(m.budget_eur, 0)
        sold = [h for h in e.history if h.kind == "sold"]
        self.assertGreaterEqual(len(sold), 8 * settings.squad_size)


if __name__ == "__main__":
    unittest.main()
