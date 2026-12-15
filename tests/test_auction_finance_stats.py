import random
import unittest

from auction.engine import AuctionEngine, AuctionError
from auction.finance import best_bargain, biggest_purchase, squad_value_eur
from auction.models import FORMAT_TURN, AuctionSettings, Manager, PoolPlayer
from auction.squad import can_add_player, group_cap, is_squad_complete, positional_counts, positional_gaps
from auction.stats import compare_managers, compute_manager_stats, market_indicators


def pp(name, group="MID", position="CM", rating=80, age=25, value=10_000_000,
       league="L", club="C", sold_price=None):
    return PoolPlayer(
        player_id=f"{league}::{club}::{name}", name=name, position=position,
        group=group, rating=rating, age=age, club=club, league=league,
        value_eur=value, sold_price_eur=sold_price,
    )


def mgr(mid, budget=250_000_000, squad=None):
    return Manager(manager_id=mid, name=mid, club_name=f"FC {mid}",
                   budget_eur=budget, squad=list(squad or []))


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


def make_engine(fmt=FORMAT_TURN, squad_size=18, seed=1, **settings_kw):
    settings = AuctionSettings(format=fmt, squad_size=squad_size, **settings_kw)
    specs = [
        {"manager_id": "m1", "name": "One", "club_name": "FC One"},
        {"manager_id": "m2", "name": "Two", "club_name": "FC Two"},
        {"manager_id": "m3", "name": "Three", "club_name": "FC Three"},
    ]
    return AuctionEngine.create(settings, specs, squads=small_squads(),
                                rng=random.Random(seed))


class SquadRuleTests(unittest.TestCase):
    def test_default_gaps(self):
        settings = AuctionSettings()
        gaps = positional_gaps(mgr("m1"), settings)
        self.assertEqual(gaps, {"GK": 2, "DEF": 6, "MID": 6, "FWD": 4})

    def test_counts_and_caps_with_zero_surplus(self):
        settings = AuctionSettings(squad_size=4, min_goalkeepers=1, min_defenders=1,
                                   min_midfielders=1, min_forwards=1)
        m = mgr("m1", squad=[pp("Keeper", "GK", "GK")])
        self.assertEqual(positional_counts(m.squad)["GK"], 1)
        self.assertFalse(can_add_player(m, pp("Keeper2", "GK", "GK"), settings))
        self.assertTrue(can_add_player(m, pp("Back", "DEF", "CB"), settings))
        self.assertEqual(group_cap("GK", settings), 1)

    def test_surplus_slots_raise_caps(self):
        settings = AuctionSettings(squad_size=10, min_goalkeepers=1, min_defenders=2,
                                   min_midfielders=2, min_forwards=1)
        self.assertEqual(group_cap("GK", settings), 1 + 4)

    def test_squad_complete_requires_minimums_met(self):
        settings = AuctionSettings(squad_size=2, min_goalkeepers=1, min_defenders=1,
                                   min_midfielders=0, min_forwards=0)
        m = mgr("m1", squad=[pp("K", "GK", "GK"), pp("D", "DEF", "CB")])
        self.assertTrue(is_squad_complete(m, settings))
        m2 = mgr("m2", squad=[pp("K1", "GK", "GK"), pp("K2", "GK", "GK")])
        self.assertFalse(is_squad_complete(m2, settings))

    def test_minimums_sum_validation(self):
        with self.assertRaises(ValueError):
            AuctionSettings(squad_size=4)  # defaults sum to 18

    def test_engine_blocks_first_bidder_at_positional_cap(self):
        settings_kw = dict(min_goalkeepers=1, min_defenders=1,
                           min_midfielders=0, min_forwards=0)
        e = make_engine(squad_size=2, **settings_kw)
        # small_squads has no GK: use the DEF cap (min_defenders=1).
        e.manager("m1").squad.append(pp("Existing Back", "DEF", "CB"))
        defender = next(p for p in e.pool.players if p.group == "DEF")
        with self.assertRaises(AuctionError):
            e.start_next_lot(player=defender, first_bidder_id="m1")


class FinanceStatsTests(unittest.TestCase):
    def test_squad_value_and_purchase_records(self):
        m = mgr("m1", squad=[
            pp("Cheap", value=20_000_000, sold_price=5_000_000),
            pp("Pricey", value=30_000_000, sold_price=25_000_000),
        ])
        self.assertEqual(squad_value_eur(m), 50_000_000)
        self.assertEqual(biggest_purchase(m), ("Pricey", 25_000_000))
        self.assertEqual(best_bargain(m), ("Cheap", 5_000_000, 20_000_000, 15_000_000))

    def test_stats_after_engine_win(self):
        e = make_engine()
        player = next(p for p in e.pool.players if p.name == "Star One")
        e.start_next_lot(player=player, first_bidder_id="m1")
        e.place_first_bid("m1", 5_000_000)
        e.pass_turn("m2")
        # turn passes to m3 (leader m1 skipped in rotation after m2 pass? verify via action)
        if e.current_lot.status == "active":
            e.pass_turn(e.current_lot.current_turn_id)
        self.assertEqual(e.current_lot.status, "sold")
        stats = compute_manager_stats(e.manager("m1"), e.history, e.settings)
        self.assertEqual(stats.auctions_won, 1)
        self.assertEqual(stats.bids_placed, 1)
        self.assertEqual(stats.lots_participated, 1)
        self.assertEqual(stats.total_spent_eur, 5_000_000)
        self.assertEqual(stats.biggest_purchase, ("Star One", 5_000_000))
        bargain = stats.best_bargain
        self.assertIsNotNone(bargain)
        self.assertEqual(bargain[0], "Star One")
        self.assertGreater(bargain[3], 0)

    def test_compare_managers_orders_by_squad_value(self):
        e = make_engine()
        player = next(p for p in e.pool.players if p.name == "Star One")
        e.start_next_lot(player=player, first_bidder_id="m2")
        e.place_first_bid("m2", 6_000_000)
        e.withdraw("m1")
        e.withdraw("m3")  # only leader remains -> sold to m2
        ranked = compare_managers(e.managers, e.history, e.settings)
        self.assertEqual(ranked[0].manager_id, "m2")
        self.assertEqual(ranked[0].squad_value_eur, player.value_eur)


class MarketIndicatorTests(unittest.TestCase):
    def test_interested_count_excludes_broke_and_full_quota(self):
        settings = AuctionSettings(squad_size=4, min_goalkeepers=1, min_defenders=1,
                                   min_midfielders=1, min_forwards=1)
        target = pp("Target Mid", "MID", "CM", rating=85)
        rich = mgr("rich")
        broke = mgr("broke", budget=100_000)
        full = mgr("full", squad=[pp("Other Mid", "MID", "CM")])
        from auction.pool import PlayerPool
        others = [pp("Scarce Star", "MID", "CAM", rating=92),
                  pp("Other Back", "DEF", "CB", rating=77)]
        pool = PlayerPool(players=[target] + others, settings=settings)
        ind = market_indicators([rich, broke, full], settings, target, pool, 10_000_000)
        self.assertEqual(ind.interested_count, 1)
        self.assertEqual(ind.needs_position_count, 1)
        self.assertEqual(ind.best_remaining_rating, 92)
        self.assertEqual(ind.remaining_in_group, 1)


if __name__ == "__main__":
    unittest.main()
