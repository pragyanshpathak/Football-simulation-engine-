import random
import unittest

from auction.engine import AuctionEngine, AuctionError
from auction.models import FORMAT_FREE, FORMAT_TURN, AuctionSettings


def make_player(name, rating, age=25, position="ST", potential=None):
    return {
        "name": name,
        "position": position,
        "rating": rating,
        "age": age,
        "potential": potential if potential is not None else rating,
    }


class FakeClock:
    def __init__(self, start=1000.0):
        self.now = start

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def squads():
    return {
        "League A": {
            "Club One": [
                make_player("Player One", 88, 26, "ST"),
                make_player("Player Two", 84, 27, "CM"),
                make_player("Player Three", 79, 28, "CB"),
            ],
            "Club Two": [
                make_player("Player Four", 91, 25, "CAM"),
                make_player("Player Five", 72, 30, "GK"),
                make_player("Player Six", 77, 29, "LB"),
            ],
        }
    }


def make_engine(fmt=FORMAT_TURN, n=3, squad_size=18, clock=None, seed=1, **settings_kw):
    clock = clock or FakeClock()
    settings = AuctionSettings(format=fmt, squad_size=squad_size, **settings_kw)
    specs = [
        {"manager_id": f"m{i + 1}", "name": f"Manager {i + 1}", "club_name": f"FC {i + 1}"}
        for i in range(n)
    ]
    return AuctionEngine.create(
        settings, specs, squads=squads(), clock=clock, rng=random.Random(seed)
    )


def first_player(engine, name="Player One"):
    return next(p for p in engine.pool.players if p.name == name)


class FirstBidTests(unittest.TestCase):
    def test_custom_first_bid_amount_is_used_not_market_value(self):
        e = make_engine()
        player = first_player(e)
        lot = e.start_next_lot(player=player, first_bidder_id="m1")
        self.assertEqual(lot.current_turn_id, "m1")
        e.place_first_bid("m1", 5_000_000)  # far below market value: allowed
        self.assertEqual(lot.current_bid_eur, 5_000_000)
        self.assertEqual(lot.leader_id, "m1")
        self.assertLess(lot.current_bid_eur, player.value_eur)

    def test_wrong_manager_cannot_make_first_bid(self):
        e = make_engine()
        e.start_next_lot(player=first_player(e), first_bidder_id="m2")
        with self.assertRaises(AuctionError):
            e.place_first_bid("m1", 5_000_000)

    def test_first_bid_pass_rotates_then_unsold_when_all_pass(self):
        e = make_engine()
        player = first_player(e)
        lot = e.start_next_lot(player=player, first_bidder_id="m2")
        e.pass_first_bid("m2")
        self.assertEqual(lot.current_turn_id, "m3")
        e.pass_first_bid("m3")
        self.assertEqual(lot.current_turn_id, "m1")
        e.pass_first_bid("m1")
        self.assertEqual(lot.status, "unsold")
        self.assertEqual(player.status, "unsold")
        for mgr in e.managers:
            self.assertEqual(mgr.budget_eur, e.settings.budget_per_manager_eur)
            self.assertEqual(mgr.squad, [])

    def test_both_withdraw_during_first_bid_closes_unsold(self):
        # Regression: non-current manager withdraws first, then current --
        # the lot used to strand forever waiting on a withdrawn manager.
        e = make_engine()
        player = first_player(e)
        lot = e.start_next_lot(player=player, first_bidder_id="m1")
        e.withdraw("m2")  # not the current first bidder
        self.assertEqual(lot.status, "awaiting_first_bid")
        self.assertEqual(lot.current_turn_id, "m1")
        e.withdraw("m1")  # current withdraws; advance skips withdrawn m2 -> m3
        self.assertEqual(lot.status, "awaiting_first_bid")
        self.assertEqual(lot.current_turn_id, "m3")
        e.withdraw("m3")  # last manager out -> lot closes unsold
        self.assertEqual(lot.status, "unsold")
        self.assertEqual(player.status, "unsold")
        # And the next lot can start straight away.
        lot2 = e.start_next_lot(player=first_player(e, "Player Two"), first_bidder_id="m3")
        self.assertEqual(lot2.status, "awaiting_first_bid")

    def test_withdraw_then_pass_skips_withdrawn_candidate(self):
        e = make_engine()
        lot = e.start_next_lot(player=first_player(e), first_bidder_id="m1")
        e.withdraw("m2")       # not current
        e.pass_first_bid("m1")  # advance must skip withdrawn m2 -> m3
        self.assertEqual(lot.current_turn_id, "m3")
        e.place_first_bid("m3", 5_000_000)
        self.assertEqual(lot.leader_id, "m3")
        self.assertEqual(lot.status, "active")

    def test_random_first_bidder_is_a_manager(self):
        for seed in range(5):
            e = make_engine(seed=seed)
            lot = e.start_next_lot(player=first_player(e))
            self.assertIn(lot.first_bidder_id, {"m1", "m2", "m3"})


class TurnFormatTests(unittest.TestCase):
    def test_bid_pass_rotation_awards_highest_bidder(self):
        e = make_engine()
        player = first_player(e)
        lot = e.start_next_lot(player=player, first_bidder_id="m1")
        e.place_first_bid("m1", 10_000_000)
        self.assertEqual(lot.current_turn_id, "m2")
        e.place_bid("m2", 12_000_000)  # outbids; turn goes to m3
        self.assertEqual(lot.current_turn_id, "m3")
        e.pass_turn("m3")
        self.assertEqual(lot.current_turn_id, "m1")
        e.pass_turn("m1")  # everyone else passed -> m2 wins
        self.assertEqual(lot.status, "sold")
        self.assertEqual(lot.winner_id, "m2")
        self.assertEqual(lot.winning_price_eur, 12_000_000)
        winner = e.manager("m2")
        self.assertEqual(winner.budget_eur, e.settings.budget_per_manager_eur - 12_000_000)
        self.assertEqual(winner.total_spent_eur, 12_000_000)
        self.assertIn(player, winner.squad)
        self.assertEqual(player.status, "sold")

    def test_out_of_turn_and_too_low_bids_rejected(self):
        e = make_engine()
        e.start_next_lot(player=first_player(e), first_bidder_id="m1")
        e.place_first_bid("m1", 10_000_000)
        with self.assertRaises(AuctionError):
            e.place_bid("m3", 20_000_000)  # m2's turn
        with self.assertRaises(AuctionError):
            e.place_bid("m2", 10_000_000)  # not above current bid

    def test_withdrawal_is_permanent(self):
        e = make_engine()
        e.start_next_lot(player=first_player(e), first_bidder_id="m1")
        e.place_first_bid("m1", 10_000_000)
        e.withdraw("m3")
        e.place_bid("m2", 12_000_000)
        # m3 withdrew: after m1 passes, m2 must win without m3 being asked.
        e.pass_turn("m1")
        lot = e.current_lot
        self.assertEqual(lot.status, "sold")
        self.assertEqual(lot.winner_id, "m2")
        with self.assertRaises(AuctionError):
            e.withdraw("m3")  # lot closed

    def test_leader_withdrawal_restores_previous_bid(self):
        e = make_engine()
        lot = e.start_next_lot(player=first_player(e), first_bidder_id="m1")
        e.place_first_bid("m1", 10_000_000)
        e.place_bid("m2", 12_000_000)
        e.withdraw("m2")  # leader leaves -> m1's 10M is current again
        self.assertEqual(lot.leader_id, "m1")
        self.assertEqual(lot.current_bid_eur, 10_000_000)
        e.pass_turn("m3")  # only m1 and m3 left; m3 passes -> m1 wins at 10M
        self.assertEqual(lot.winner_id, "m1")
        self.assertEqual(lot.winning_price_eur, 10_000_000)


class FreeFormatTests(unittest.TestCase):
    def test_anyone_can_bid_and_timer_extends_on_bid(self):
        clock = FakeClock()
        e = make_engine(fmt=FORMAT_FREE, clock=clock)
        lot = e.start_next_lot(player=first_player(e), first_bidder_id="m1")
        e.place_first_bid("m1", 10_000_000)
        self.assertEqual(lot.deadline, clock.now + 60.0)
        clock.advance(50)
        e.tick()
        self.assertEqual(lot.status, "active")
        e.place_bid("m3", 15_000_000)  # out of order is fine in free format
        self.assertEqual(lot.deadline, clock.now + 60.0)
        clock.advance(50)
        e.tick()
        self.assertEqual(lot.status, "active")  # 100s since first bid, 50s since last
        clock.advance(11)
        e.tick()
        self.assertEqual(lot.status, "sold")
        self.assertEqual(lot.winner_id, "m3")
        self.assertEqual(lot.winning_price_eur, 15_000_000)

    def test_free_withdrawals_close_lot_for_remaining_leader(self):
        e = make_engine(fmt=FORMAT_FREE)
        lot = e.start_next_lot(player=first_player(e), first_bidder_id="m1")
        e.place_first_bid("m1", 10_000_000)
        e.withdraw("m2")
        self.assertEqual(lot.status, "active")
        e.withdraw("m3")
        self.assertEqual(lot.status, "sold")  # only m1 remains
        self.assertEqual(lot.winner_id, "m1")

    def test_free_all_withdraw_unsold(self):
        e = make_engine(fmt=FORMAT_FREE)
        lot = e.start_next_lot(player=first_player(e), first_bidder_id="m1")
        e.place_first_bid("m1", 10_000_000)
        e.withdraw("m1")  # leader leaves, no other bids -> back to first bid
        self.assertEqual(lot.status, "awaiting_first_bid")
        e.withdraw("m2")
        e.withdraw("m3")
        self.assertEqual(lot.status, "unsold")


class ValidationTests(unittest.TestCase):
    def test_bid_above_budget_rejected(self):
        e = make_engine()
        e.start_next_lot(player=first_player(e), first_bidder_id="m1")
        with self.assertRaises(AuctionError):
            e.place_first_bid("m1", e.settings.budget_per_manager_eur + 1)

    def test_leader_cannot_bid_over_themselves(self):
        e = make_engine(fmt=FORMAT_FREE)
        e.start_next_lot(player=first_player(e), first_bidder_id="m1")
        e.place_first_bid("m1", 10_000_000)
        with self.assertRaises(AuctionError):
            e.place_bid("m1", 11_000_000)

    def test_quota_full_bid_rejected_with_explanation(self):
        e = make_engine(fmt=FORMAT_FREE, squad_size=4, min_goalkeepers=1,
                        min_defenders=1, min_midfielders=1, min_forwards=1)
        e.manager("m1").squad.append(first_player(e, "Player Two"))  # CM fills MID quota (1/1)
        target = first_player(e, "Player Four")  # CAM, also MID
        e.start_next_lot(player=target, first_bidder_id="m2")
        e.place_first_bid("m2", 5_000_000)
        with self.assertRaises(AuctionError) as ctx:
            e.place_bid("m1", 6_000_000)
        self.assertIn("quota is full", str(ctx.exception))
        self.assertIn("MID", str(ctx.exception))

    def test_full_squad_manager_cannot_bid_and_is_not_first_bidder(self):
        e = make_engine(squad_size=1, min_goalkeepers=0, min_defenders=0,
                        min_midfielders=0, min_forwards=0)
        e.manager("m1").squad.append(first_player(e, "Player Two"))
        with self.assertRaises(AuctionError):
            e.start_next_lot(player=first_player(e), first_bidder_id="m1")

    def test_new_lot_blocked_while_previous_open(self):
        e = make_engine()
        e.start_next_lot(player=first_player(e), first_bidder_id="m1")
        with self.assertRaises(AuctionError):
            e.start_next_lot(player=first_player(e, "Player Two"))

    def test_history_records_everything(self):
        e = make_engine()
        player = first_player(e)
        e.start_next_lot(player=player, first_bidder_id="m1")
        e.place_first_bid("m1", 10_000_000)
        e.place_bid("m2", 12_000_000)
        e.withdraw("m3")
        e.pass_turn("m1")
        kinds = [h.kind for h in e.history]
        self.assertEqual(kinds[0], "lot_started")
        self.assertIn("first_bid", kinds)
        self.assertIn("bid", kinds)
        self.assertIn("withdraw", kinds)
        self.assertIn("sold", kinds)
        bid_events = [h for h in e.history if h.kind == "bid"]
        self.assertEqual(bid_events[0].amount_eur, 12_000_000)
        self.assertEqual(bid_events[0].manager_id, "m2")
        seqs = [h.seq for h in e.history]
        self.assertEqual(seqs, sorted(seqs))
        self.assertEqual(len(seqs), len(set(seqs)))


class FullLotFlowTests(unittest.TestCase):
    def test_random_lots_never_repeat_players_and_money_is_consistent(self):
        e = make_engine(seed=3, min_nomination_rating=0)
        seen = set()
        for _ in range(4):
            lot = e.start_next_lot()
            self.assertNotIn(lot.player.player_id, seen)
            seen.add(lot.player.player_id)
            first = lot.first_bidder_id
            e.place_first_bid(first, 5_000_000)
            for mgr in e.managers:
                if mgr.manager_id != first:
                    e.withdraw(mgr.manager_id)
            self.assertEqual(lot.status, "sold")
        total_spent = sum(m.total_spent_eur for m in e.managers)
        self.assertEqual(total_spent, 4 * 5_000_000)
        for mgr in e.managers:
            self.assertEqual(
                mgr.budget_eur + mgr.total_spent_eur,
                e.settings.budget_per_manager_eur,
            )


if __name__ == "__main__":
    unittest.main()
