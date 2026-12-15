"""AI managers (Phase 4): five personalities under the same engine rules.

AI sees only public information -- the same display fields a human sees
(no ``potential``, which the pool never stores). Difficulty scales how
accurately an AI perceives value and how willing it is to spend: lower
difficulty = noisier judgement, higher = sharper and bolder.

Trading behaviour for AI arrives with the trading centre (Phase 7);
here an AI participates in lots only. There is no sell-back in this
game (agreed), so AI sells nothing -- players move only via trades.
"""

from __future__ import annotations

import random

from auction.finance import remaining_slots
from auction.models import FORMAT_TURN, AuctionSettings, Manager, PoolPlayer
from auction.squad import positional_gaps

PERSONALITY_AGGRESSIVE = "aggressive"
PERSONALITY_BARGAIN = "bargain_hunter"
PERSONALITY_YOUTH = "youth_specialist"
PERSONALITY_TACTICAL = "tactical"
PERSONALITY_OPPORTUNIST = "opportunist"

PERSONALITIES = {
    PERSONALITY_AGGRESSIVE,
    PERSONALITY_BARGAIN,
    PERSONALITY_YOUTH,
    PERSONALITY_TACTICAL,
    PERSONALITY_OPPORTUNIST,
}

# Per-personality tuning (Phase 10 balance pass). opening: first bid as a
# share of perceived value -- deliberately low, real auction prices are
# discovered by bidding, and >=80 squads must fit the budget (average
# market value of the shown pool is ~€39M vs ~€14M per squad slot).
# max_ratio: highest share of perceived value the AI will ever bid.
# fair_share: max bid = this multiple of (remaining budget / remaining
# squad slots), so caps self-tighten as budget runs down.
_PARAMS = {
    PERSONALITY_AGGRESSIVE: dict(opening=0.22, max_ratio=0.70, fair_share=1.7, jump=(2, 6)),
    PERSONALITY_BARGAIN: dict(opening=0.18, max_ratio=0.65, fair_share=1.2, jump=(1, 2)),
    PERSONALITY_YOUTH: dict(opening=0.22, max_ratio=0.80, fair_share=1.6, jump=(1, 3)),
    PERSONALITY_TACTICAL: dict(opening=0.24, max_ratio=0.80, fair_share=1.5, jump=(1, 3)),
    PERSONALITY_OPPORTUNIST: dict(opening=0.22, max_ratio=0.75, fair_share=1.6, jump=(1, 4)),
}

_ROUND_TO = 100_000


def _round_down(amount: float) -> int:
    return int(amount // _ROUND_TO * _ROUND_TO)


def _round_up(amount: float) -> int:
    import math

    return int(math.ceil(amount / _ROUND_TO) * _ROUND_TO)


class AuctionAI:
    """Decision-making for one AI manager. Pure: talks to the engine only
    through ``act_for_manager``; all valuation maths is side-effect free
    apart from drawing from the injected RNG."""

    def __init__(self, manager: Manager, settings: AuctionSettings,
                 personality: str | None = None, difficulty: float | None = None,
                 rng: random.Random | None = None):
        if manager.kind != "ai":
            raise ValueError("AuctionAI requires a manager with kind='ai'")
        self.manager = manager
        self.settings = settings
        self.personality = personality or manager.personality or PERSONALITY_TACTICAL
        if self.personality not in PERSONALITIES:
            raise ValueError(f"Unknown AI personality: {self.personality!r}")
        self.difficulty = float(manager.difficulty if difficulty is None else difficulty)
        if self.difficulty <= 0:
            raise ValueError("difficulty must be positive")
        self.rng = rng or random.Random()
        self.params = _PARAMS[self.personality]

    # -- valuation ---------------------------------------------------------

    def _difficulty_scale(self) -> float:
        return 0.75 + 0.25 * self.difficulty

    def _demand_multiplier(self, market_context: dict | None) -> float:
        if self.personality != PERSONALITY_OPPORTUNIST or not market_context:
            return 1.0
        interested = market_context.get("interested_count", 0)
        recent_bids = market_context.get("recent_bids", 0)
        return min(1.35, 1.0 + 0.06 * min(interested, 5) + 0.04 * min(recent_bids, 5))

    def perceived_value(self, player: PoolPlayer, market_context: dict | None = None) -> float:
        """What this AI believes the player is worth (euros, float)."""
        value = float(player.value_eur)

        if self.personality == PERSONALITY_AGGRESSIVE and player.rating >= 88:
            value *= 1.35  # hunts elites
        elif self.personality == PERSONALITY_YOUTH:
            if player.age <= 21:
                value *= 1.35
            elif player.age <= 23:
                value *= 1.15
            elif player.age >= 30:
                value *= 0.70
        elif self.personality == PERSONALITY_TACTICAL:
            gap = positional_gaps(self.manager, self.settings)[player.group]
            value *= 1.30 if gap > 0 else 0.75

        value *= self._difficulty_scale()
        value *= self._demand_multiplier(market_context)

        # Perception noise: worse AI judges less accurately (uses age and
        # rating like a human scout would -- potential is never available).
        error = min(0.35, 0.22 / self.difficulty)
        value *= self.rng.uniform(1.0 - error, 1.0 + error)
        return value

    def max_bid(self, player: PoolPlayer, market_context: dict | None = None) -> int:
        """Most this AI will pay for the player right now (euros, int)."""
        perceived = self.perceived_value(player, market_context)
        willingness = perceived * self.params["max_ratio"]
        slots = remaining_slots(self.manager, self.settings)
        if slots <= 0:
            return 0
        fair_share_cap = (self.manager.budget_eur / slots) * self.params["fair_share"]
        return max(0, min(int(willingness), int(fair_share_cap), self.manager.budget_eur))

    # -- decisions -----------------------------------------------------------

    def choose_first_bid(self, player: PoolPlayer, market_context: dict | None = None) -> int | None:
        """Amount for the opening bid, or None to pass the first bid on."""
        cap = self.max_bid(player, market_context)
        if cap < self.settings.min_first_bid_eur:
            return None
        perceived = self.perceived_value(player, market_context)
        opening = _round_down(perceived * self.params["opening"])
        opening = max(opening, self.settings.min_first_bid_eur)
        if opening > cap:
            opening = _round_down(cap)
            if opening < self.settings.min_first_bid_eur:
                opening = cap  # cap >= min_first_bid (checked above)
        return int(opening)

    def decide_bid(self, player: PoolPlayer, current_price_eur: int,
                   minimum_next_eur: int, market_context: dict | None = None) -> tuple[str, int | None]:
        """Return ("bid", amount) | ("pass", None) | ("withdraw", None)."""
        cap = self.max_bid(player, market_context)
        if cap < minimum_next_eur:
            perceived = self.perceived_value(player, market_context)
            # Way over what we believe it's worth: leave permanently.
            # Merely too expensive this round: pass and keep options open.
            if current_price_eur > perceived * 1.2:
                return ("withdraw", None)
            return ("pass", None)
        lo, hi = self.params["jump"]
        steps = self.rng.randint(lo, hi)
        amount = current_price_eur + steps * self.settings.min_increment_eur
        amount = _round_up(amount)  # rounding down could drop below the minimum
        return ("bid", min(amount, cap))

    # -- trading (Phase 7) --------------------------------------------------------

    def evaluate_proposal(self, proposal, pool) -> float:
        """Net perceived gain (EUR) if this AI accepts the proposal.

        Positive = the deal is good for this AI at its own valuations.
        Uses perceived values both ways, plus a tactical penalty when
        giving away a player would drop a group below its minimum.
        """
        incoming = sum(self.perceived_value(pool.get(pid)) for pid in proposal.give_players)
        incoming += proposal.give_cash_eur
        outgoing = sum(self.perceived_value(pool.get(pid)) for pid in proposal.receive_players)
        outgoing += proposal.receive_cash_eur
        if self.personality == PERSONALITY_TACTICAL:
            from auction.squad import positional_counts as _counts

            counts = _counts(self.manager.squad)
            minimums = self.settings.positional_minimums
            for pid in proposal.receive_players:
                player = pool.get(pid)
                if counts[player.group] - 1 < minimums[player.group]:
                    outgoing += player.value_eur * 0.25
        return incoming - outgoing

    def decide_proposal(self, proposal, pool) -> str:
        """Accept/reject from this AI's point of view (receiver = this AI)."""
        net = self.evaluate_proposal(proposal, pool)
        given_value = (sum(pool.get(pid).value_eur for pid in proposal.receive_players)
                       + proposal.receive_cash_eur)
        if self.personality == PERSONALITY_AGGRESSIVE:
            threshold = -0.15 * max(given_value, 1)
        elif self.personality == PERSONALITY_BARGAIN:
            threshold = 0.10 * max(given_value, 1)
        else:
            threshold = 0.0
        return "accept" if net >= threshold else "reject"

    def counter_terms(self, proposal, pool) -> dict:
        """Counteroffer terms from this AI: same players, cash split halfway
        toward this AI's valuation of the gap."""
        incoming_value = sum(self.perceived_value(pool.get(pid)) for pid in proposal.give_players)
        outgoing_value = sum(self.perceived_value(pool.get(pid)) for pid in proposal.receive_players)
        net = incoming_value - outgoing_value  # before cash on either side
        give_cash = receive_cash = 0
        if net >= 0:
            give_cash = _round_down(net / 2)  # AI pays half the surplus
        else:
            receive_cash = _round_down(-net / 2)  # proposer pays half the shortfall
        return {
            "give_players": list(proposal.receive_players),
            "give_cash_eur": int(give_cash),
            "receive_players": list(proposal.give_players),
            "receive_cash_eur": int(receive_cash),
        }

    def propose_trade_terms(self, target: Manager, pool) -> dict | None:
        """Terms for this AI to buy one player from ``target``, or None."""
        from auction.squad import can_add_player

        candidates = [
            p for p in target.squad
            if can_add_player(self.manager, p, self.settings)
        ]
        if not candidates:
            return None
        wanted = max(candidates, key=lambda p: self.perceived_value(p))
        offer_fraction = {
            PERSONALITY_AGGRESSIVE: 0.95,
            PERSONALITY_BARGAIN: 0.70,
            PERSONALITY_YOUTH: 0.85,
            PERSONALITY_TACTICAL: 0.85,
            PERSONALITY_OPPORTUNIST: 0.80,
        }[self.personality]
        cash = _round_down(self.perceived_value(wanted) * offer_fraction)
        cash = min(cash, _round_down(self.manager.budget_eur))
        if cash < self.settings.min_first_bid_eur:
            return None
        return {
            "give_players": [],
            "give_cash_eur": int(cash),
            "receive_players": [wanted.player_id],
            "receive_cash_eur": 0,
        }

    # -- engine adapter ---------------------------------------------------------

    def act_for_manager(self, engine, market_context: dict | None = None) -> str | None:
        """Take this AI's action on the current lot, if it is allowed to act.

        Returns the action taken ("bid"/"pass"/"withdraw") or None when
        the AI should simply wait (not its turn, or already leading).
        """
        lot = engine.current_lot
        if lot is None or lot.status in ("sold", "unsold"):
            return None
        mid = self.manager.manager_id
        if mid in lot.withdrawn_ids or mid not in lot.alive_ids:
            return None

        if lot.status == "awaiting_first_bid":
            if lot.current_turn_id != mid:
                return None
            amount = self.choose_first_bid(lot.player, market_context)
            if amount is None:
                engine.pass_first_bid(mid)
                return "pass"
            engine.place_first_bid(mid, amount)
            return "bid"

        # Active lot.
        if lot.leader_id == mid:
            return None
        if engine.settings.format == FORMAT_TURN and lot.current_turn_id != mid:
            return None
        context = dict(market_context or {})
        context.setdefault("recent_bids", len(lot.bids))
        action, amount = self.decide_bid(
            lot.player, lot.current_bid_eur,
            lot.current_bid_eur + engine.settings.min_increment_eur, context,
        )
        if action == "bid":
            engine.place_bid(mid, amount)
            return "bid"
        if action == "withdraw":
            engine.withdraw(mid)
            return "withdraw"
        if engine.settings.format == FORMAT_TURN:
            engine.pass_turn(mid)
            return "pass"
        return None  # free format: holding back needs no engine call
