import json
import random
import tempfile
import unittest
from pathlib import Path

from auction.ai import PERSONALITY_AGGRESSIVE, PERSONALITY_BARGAIN, PERSONALITY_TACTICAL, AuctionAI
from auction.engine import AuctionEngine
from auction.models import AuctionSettings
from auction.savegame import load_game, save_game
from auction.trading import TradingCentre, TradingError


def make_player(name, rating, age=25, position="ST"):
    return {"name": name, "position": position, "rating": rating,
            "age": age, "potential": rating}


def squads():
    return {"League A": {
        "Club One": [make_player("Player One", 88, 26, "ST"),
                     make_player("Player Two", 84, 27, "CM"),
                     make_player("Player Three", 82, 28, "CB"),
                     make_player("Player Nine", 84, 27, "ST")],
        "Club Two": [make_player("Player Four", 91, 25, "CAM"),
                     make_player("Player Five", 83, 30, "GK"),
                     make_player("Player Six", 86, 29, "LB"),
                     make_player("Player Seven", 85, 26, "ST")],
    }}


def make_engine(seed=1, **settings_kw):
    settings_kw.setdefault("min_nomination_rating", 0)
    settings_kw.setdefault("min_goalkeepers", 0)
    settings_kw.setdefault("min_defenders", 0)
    settings_kw.setdefault("min_midfielders", 0)
    settings_kw.setdefault("min_forwards", 0)
    settings = AuctionSettings(**settings_kw)
    specs = [
        {"manager_id": "m1", "name": "One", "club_name": "FC One"},
        {"manager_id": "m2", "name": "Two", "club_name": "FC Two"},
        {"manager_id": "m3", "name": "Three", "club_name": "FC Three"},
    ]
    engine = AuctionEngine.create(settings, specs, squads=squads(),
                                  clock=lambda: 1000.0, rng=random.Random(seed))
    return engine, TradingCentre(engine)


def give(engine, manager_id, player_name, price=10_000_000):
    player = next(p for p in engine.pool.players if p.name == player_name)
    mgr = engine.manager(manager_id)
    player.status = "sold"
    player.sold_price_eur = price
    player.sold_to_manager_id = manager_id
    mgr.squad.append(player)
    mgr.budget_eur -= price
    mgr.total_spent_eur += price
    return player


class TradeLifecycleTests(unittest.TestCase):
    def test_cash_purchase_accept(self):
        e, tc = make_engine()
        p1 = give(e, "m1", "Player One", price=20_000_000)
        proposal = tc.propose("m2", "m1", give_cash_eur=25_000_000,
                              receive_players=[p1.player_id])
        tc.accept(proposal.proposal_id, "m1")
        self.assertEqual(proposal.status, "accepted")
        self.assertIn(p1, e.manager("m2").squad)
        self.assertEqual(p1.sold_to_manager_id, "m2")
        self.assertIsNone(p1.sold_price_eur)
        self.assertEqual(e.manager("m2").budget_eur, 250_000_000 - 25_000_000)
        self.assertEqual(e.manager("m1").budget_eur, 250_000_000 - 20_000_000 + 25_000_000)

    def test_player_swap_and_bundle_with_cash(self):
        e, tc = make_engine()
        p1 = give(e, "m1", "Player One")
        p2 = give(e, "m1", "Player Two")
        p4 = give(e, "m2", "Player Four")
        proposal = tc.propose("m1", "m2", give_players=[p1.player_id, p2.player_id],
                              give_cash_eur=3_000_000, receive_players=[p4.player_id])
        tc.accept(proposal.proposal_id, "m2")
        self.assertEqual({p.name for p in e.manager("m1").squad}, {"Player Four"})
        self.assertEqual({p.name for p in e.manager("m2").squad}, {"Player One", "Player Two"})
        kinds = [h.kind for h in tc.history]
        self.assertEqual(kinds, ["proposed", "accepted"])

    def test_reject_and_cancel_permissions(self):
        e, tc = make_engine()
        p1 = give(e, "m1", "Player One")
        proposal = tc.propose("m2", "m1", give_cash_eur=9_000_000,
                              receive_players=[p1.player_id])
        with self.assertRaises(TradingError):
            tc.accept(proposal.proposal_id, "m2")  # proposer cannot accept own offer
        with self.assertRaises(TradingError):
            tc.reject(proposal.proposal_id, "m2")
        tc.reject(proposal.proposal_id, "m1")
        self.assertEqual(proposal.status, "rejected")
        with self.assertRaises(TradingError):
            tc.accept(proposal.proposal_id, "m1")  # no longer pending

        proposal2 = tc.propose("m2", "m1", give_cash_eur=9_000_000,
                               receive_players=[p1.player_id])
        tc.cancel(proposal2.proposal_id, "m2")
        self.assertEqual(proposal2.status, "cancelled")

    def test_counteroffer_flow(self):
        e, tc = make_engine()
        p1 = give(e, "m1", "Player One")
        original = tc.propose("m2", "m1", give_cash_eur=10_000_000,
                              receive_players=[p1.player_id])
        counter = tc.counter(original.proposal_id, "m1",
                             give_players=[p1.player_id], receive_cash_eur=20_000_000)
        self.assertEqual(original.status, "countered")
        self.assertEqual(counter.parent_id, original.proposal_id)
        self.assertEqual(counter.status, "pending")
        tc.accept(counter.proposal_id, "m2")
        self.assertIn(p1, e.manager("m2").squad)
        self.assertEqual(e.manager("m2").budget_eur, 250_000_000 - 20_000_000)


class TradeValidationTests(unittest.TestCase):
    def test_propose_rejects_self_trade_not_owned_duplicates_and_overbudget(self):
        e, tc = make_engine()
        p1 = give(e, "m1", "Player One")
        with self.assertRaises(TradingError):
            tc.propose("m1", "m1", give_players=[p1.player_id])  # self-trade
        with self.assertRaises(TradingError):
            tc.propose("m2", "m1", give_players=[p1.player_id], give_cash_eur=1_000_000)
        with self.assertRaises(TradingError):
            tc.propose("m2", "m1", receive_players=[p1.player_id, p1.player_id],
                       give_cash_eur=5_000_000)
        with self.assertRaises(TradingError):
            tc.propose("m2", "m1", receive_players=[p1.player_id],
                       give_cash_eur=e.settings.budget_per_manager_eur + 1)
        with self.assertRaises(TradingError):
            tc.propose("m2", "m1")  # empty deal

    def test_stale_proposal_fails_after_player_traded_away(self):
        e, tc = make_engine()
        p1 = give(e, "m1", "Player One")
        first = tc.propose("m2", "m1", give_cash_eur=11_000_000, receive_players=[p1.player_id])
        second = tc.propose("m3", "m1", give_cash_eur=12_000_000, receive_players=[p1.player_id])
        tc.accept(first.proposal_id, "m1")
        with self.assertRaises(TradingError):
            tc.accept(second.proposal_id, "m1")

    def test_squad_size_limit_on_accept(self):
        e, tc = make_engine(squad_size=2)
        p1 = give(e, "m1", "Player One")
        give(e, "m2", "Player Two")
        give(e, "m2", "Player Three")  # m2 squad full (2)
        proposal = tc.propose("m2", "m1", give_cash_eur=9_000_000,
                              receive_players=[p1.player_id])
        with self.assertRaises(TradingError):
            tc.accept(proposal.proposal_id, "m1")

    def test_positional_minimum_cannot_be_broken(self):
        settings = dict(squad_size=4, min_goalkeepers=1, min_defenders=1,
                        min_midfielders=1, min_forwards=1)
        e, tc = make_engine(**settings)
        give(e, "m1", "Player Five")    # GK
        give(e, "m1", "Player Three")   # CB
        give(e, "m1", "Player Two")     # CM
        striker = give(e, "m1", "Player One")  # ST (only FWD: at minimum)
        proposal = tc.propose("m2", "m1", give_cash_eur=15_000_000,
                              receive_players=[striker.player_id])
        with self.assertRaises(TradingError):
            tc.accept(proposal.proposal_id, "m1")

    def test_positional_cap_cannot_be_exceeded(self):
        settings = dict(squad_size=4, min_goalkeepers=1, min_defenders=1,
                        min_midfielders=1, min_forwards=1)
        e, tc = make_engine(**settings)
        # m1 has a spare forward (2 FWDs), m2 already has its 1-FWD cap full.
        spare = give(e, "m1", "Player One")
        give(e, "m1", "Player Nine")
        give(e, "m2", "Player Seven")
        proposal = tc.propose("m2", "m1", give_cash_eur=9_000_000,
                              receive_players=[spare.player_id])
        with self.assertRaises(TradingError):
            tc.accept(proposal.proposal_id, "m1")


class AiTradingTests(unittest.TestCase):
    def test_bargain_hunter_rejects_lowball_for_elite(self):
        e, tc = make_engine()
        e.manager("m2").kind = "ai"
        e.manager("m2").personality = PERSONALITY_BARGAIN
        elite = give(e, "m2", "Player Four", price=30_000_000)
        proposal = tc.propose("m1", "m2", give_cash_eur=5_000_000,
                              receive_players=[elite.player_id])
        brain = AuctionAI(e.manager("m2"), e.settings, rng=random.Random(1))
        self.assertEqual(brain.decide_proposal(proposal, e.pool), "reject")

    def test_aggressive_accepts_star_for_average(self):
        e, tc = make_engine()
        e.manager("m2").kind = "ai"
        e.manager("m2").personality = PERSONALITY_AGGRESSIVE
        star = give(e, "m1", "Player Four", price=10_000_000)   # 91 CAM
        avg = give(e, "m2", "Player Five", price=10_000_000)    # 83 GK
        proposal = tc.propose("m1", "m2", give_players=[star.player_id],
                              receive_players=[avg.player_id])
        brain = AuctionAI(e.manager("m2"), e.settings, rng=random.Random(1))
        self.assertEqual(brain.decide_proposal(proposal, e.pool), "accept")

    def test_counter_terms_split_the_gap(self):
        e, tc = make_engine()
        e.manager("m2").kind = "ai"
        e.manager("m2").personality = PERSONALITY_TACTICAL
        elite = give(e, "m2", "Player Four", price=30_000_000)
        proposal = tc.propose("m1", "m2", give_cash_eur=5_000_000,
                              receive_players=[elite.player_id])
        brain = AuctionAI(e.manager("m2"), e.settings, rng=random.Random(1))
        terms = brain.counter_terms(proposal, e.pool)
        self.assertEqual(terms["give_players"], [elite.player_id])
        self.assertEqual(terms["receive_players"], [])
        self.assertGreater(terms["receive_cash_eur"], 5_000_000)

    def test_ai_initiates_cash_offer_within_budget(self):
        e, tc = make_engine()
        e.manager("m2").kind = "ai"
        e.manager("m2").personality = PERSONALITY_AGGRESSIVE
        target_player = give(e, "m1", "Player One", price=10_000_000)  # 88 ST
        brain = AuctionAI(e.manager("m2"), e.settings, rng=random.Random(1))
        terms = brain.propose_trade_terms(e.manager("m1"), e.pool)
        self.assertIsNotNone(terms)
        self.assertEqual(terms["receive_players"], [target_player.player_id])
        self.assertGreaterEqual(terms["give_cash_eur"], 500_000)
        self.assertLessEqual(terms["give_cash_eur"], e.manager("m2").budget_eur)
        proposal = tc.propose("m2", "m1", **terms)
        self.assertEqual(proposal.status, "pending")


class SaveTradingTests(unittest.TestCase):
    def test_v2_roundtrip_restores_pending_proposal(self):
        e, tc = make_engine()
        p1 = give(e, "m1", "Player One")
        proposal = tc.propose("m2", "m1", give_cash_eur=11_000_000,
                              receive_players=[p1.player_id])
        with tempfile.TemporaryDirectory() as tmp:
            path = save_game(e, "trade1", save_dir=tmp)
            loaded = load_game(path, squads=squads())
            self.assertIsNotNone(loaded.trading)
            restored = loaded.trading.proposals[proposal.proposal_id]
            self.assertEqual(restored.status, "pending")
            self.assertEqual(restored.give_cash_eur, 11_000_000)
            loaded.trading.accept(restored.proposal_id, "m1")
            self.assertIn(p1.player_id,
                          [p.player_id for p in loaded.manager("m2").squad])

    def test_v1_save_without_trades_still_loads(self):
        from auction.savegame import _integrity

        e, tc = make_engine()
        give(e, "m1", "Player One")
        with tempfile.TemporaryDirectory() as tmp:
            path = save_game(e, "v1save", save_dir=tmp)
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload.pop("trades", None)
            payload["version"] = 1
            body = {k: v for k, v in payload.items() if k != "integrity_hash"}
            payload["integrity_hash"] = _integrity(body)
            path.write_text(json.dumps(payload), encoding="utf-8")
            loaded = load_game(path, squads=squads())
            self.assertIsNone(loaded.trading)
            self.assertEqual(len(loaded.manager("m1").squad), 1)


if __name__ == "__main__":
    unittest.main()
