import random
import unittest

from auction.models import AuctionSettings
from auction.pool import build_pool


def make_player(name, rating, age=25, position="ST", potential=None):
    return {
        "name": name,
        "position": position,
        "rating": rating,
        "age": age,
        "potential": potential if potential is not None else rating,
    }


def small_squads():
    return {
        "League A": {
            "Club One": [
                make_player("Elite Striker", 95, 25, "ST", 97),
                make_player("Good Mid", 82, 27, "CM", 84),
                make_player("Young CB", 74, 19, "CB", 88),
            ],
            "Club Two": [
                make_player("Average GK", 70, 29, "GK", 70),
                make_player("Weak Winger", 55, 31, "RW", 55),
                make_player("Solid FB", 76, 26, "LB", 76),
            ],
        },
        "League B": {
            "Club Three": [
                make_player("Second Mid", 71, 28, "CM", 71),
                make_player("Star CAM", 90, 24, "CAM", 93),
                make_player("Prospect ST", 68, 17, "ST", 90),
                make_player("Veteran CB", 80, 34, "CB", 80),
            ],
        },
    }


class PoolBuildTests(unittest.TestCase):
    def test_pool_from_real_squads_matches_database(self):
        from game_data.real_squads import real_squads

        pool = build_pool(AuctionSettings())
        expected = sum(len(s) for clubs in real_squads.values() for s in clubs.values())
        self.assertEqual(len(pool), expected)
        self.assertGreater(len(pool), 10000)

    def test_potential_and_nationality_never_stored(self):
        pool = build_pool(AuctionSettings(), squads=small_squads())
        for player in pool.players:
            self.assertNotIn("potential", vars(player))
            self.assertFalse(hasattr(player, "nationality"))
            shown = player.display_dict()
            self.assertNotIn("potential", shown)
            self.assertNotIn("nationality", shown)
            self.assertGreater(player.value_eur, 0)
            self.assertIn(player.group, {"GK", "DEF", "MID", "FWD"})

    def test_player_ids_unique_even_with_duplicate_names(self):
        squads = {"L": {"C": [make_player("Same Name", 70), make_player("Same Name", 71)]}}
        pool = build_pool(AuctionSettings(), squads=squads)
        ids = [p.player_id for p in pool.players]
        self.assertEqual(len(ids), len(set(ids)))


class WeightedNominationTests(unittest.TestCase):
    def setUp(self):
        self.pool = build_pool(AuctionSettings(), squads=small_squads())

    def test_elite_player_weighed_more_than_weak_player(self):
        elite = next(p for p in self.pool.players if p.name == "Elite Striker")
        weak = next(p for p in self.pool.players if p.name == "Weak Winger")
        self.assertGreater(elite.value_eur, weak.value_eur)
        self.assertGreater(self.pool.weight(elite), self.pool.weight(weak))

    def test_distribution_is_quality_biased_but_not_only_elites(self):
        rng = random.Random(42)
        candidates = self.pool.players[:]
        draws = 4000
        top = [p for p in candidates if p.rating >= 90]
        hits = 0
        for _ in range(draws):
            if self.pool.weighted_choice(candidates, rng) in top:
                hits += 1
        share = hits / draws
        uniform_share = len(top) / len(candidates)
        self.assertGreater(share, uniform_share * 1.5)
        self.assertLess(share, 0.65)

    def test_no_duplicate_nominations(self):
        pool = build_pool(AuctionSettings(min_nomination_rating=0), squads=small_squads())
        rng = random.Random(7)
        chosen = [pool.nominate_next(rng) for _ in range(len(pool))]
        ids = [p.player_id for p in chosen]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(pool.eligible(), [])
        with self.assertRaises(ValueError):
            pool.nominate_next(rng)

    def test_nominations_respect_minimum_rating_80_by_default(self):
        # Default pool context (setUp): only OVR >= 80 may be nominated.
        self.assertTrue(self.pool.eligible())
        self.assertGreaterEqual(min(p.rating for p in self.pool.eligible()), 80)
        rng = random.Random(3)
        for _ in range(len(self.pool.eligible())):
            chosen = self.pool.nominate_next(rng)
            self.assertGreaterEqual(chosen.rating, 80)
        with self.assertRaises(ValueError):
            self.pool.nominate_next(rng)

    def test_minimum_rating_is_configurable(self):
        pool = build_pool(AuctionSettings(min_nomination_rating=90), squads=small_squads())
        eligible_ratings = [p.rating for p in pool.eligible()]
        self.assertTrue(eligible_ratings)
        self.assertGreaterEqual(min(eligible_ratings), 90)

    def test_recent_club_and_position_soft_caps_reduce_weight(self):
        pool = self.pool
        target = next(p for p in pool.players if p.name == "Good Mid")
        base = pool.weight(target, recent=[])
        same_club = next(p for p in pool.players if p.club == target.club and p is not target)
        self.assertLess(pool.weight(target, recent=[same_club]), base)
        same_pos = next(p for p in pool.players if p.position == target.position and p is not target)
        self.assertLess(pool.weight(target, recent=[same_pos]), base)


if __name__ == "__main__":
    unittest.main()
