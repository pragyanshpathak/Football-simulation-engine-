"""Statistics and market indicators (Phase 3).

Everything here is derived from the squads plus the engine's append-only
history -- no separate bookkeeping to drift out of sync. Demand indicators
are display/AI inputs only; they never modify a submitted bid.
"""

from __future__ import annotations

from dataclasses import dataclass

from auction.finance import best_bargain, biggest_purchase, squad_value_eur
from auction.models import AuctionSettings, Manager, PoolPlayer
from auction.pool import PlayerPool
from auction.squad import can_add_player, positional_counts, positional_gaps

_PARTICIPATION_KINDS = {"first_bid", "bid", "pass", "withdraw"}


@dataclass(frozen=True)
class ManagerStats:
    manager_id: str
    name: str
    club_name: str
    colour: str
    kind: str
    remaining_budget_eur: int
    total_spent_eur: int
    squad_value_eur: int
    squad_size_current: int
    positional_counts: dict
    positional_gaps: dict
    biggest_purchase: tuple | None
    best_bargain: tuple | None
    auctions_won: int
    bids_placed: int
    lots_participated: int


def compute_manager_stats(manager: Manager, history, settings: AuctionSettings) -> ManagerStats:
    own = [h for h in history if h.manager_id == manager.manager_id]
    return ManagerStats(
        manager_id=manager.manager_id,
        name=manager.name,
        club_name=manager.club_name,
        colour=manager.colour,
        kind=manager.kind,
        remaining_budget_eur=manager.budget_eur,
        total_spent_eur=manager.total_spent_eur,
        squad_value_eur=squad_value_eur(manager),
        squad_size_current=len(manager.squad),
        positional_counts=positional_counts(manager.squad),
        positional_gaps=positional_gaps(manager, settings),
        biggest_purchase=biggest_purchase(manager),
        best_bargain=best_bargain(manager),
        auctions_won=sum(1 for h in own if h.kind == "sold"),
        bids_placed=sum(1 for h in own if h.kind in ("bid", "first_bid")),
        lots_participated=len({h.player_id for h in own if h.kind in _PARTICIPATION_KINDS}),
    )


def compare_managers(managers: list[Manager], history, settings: AuctionSettings) -> list[ManagerStats]:
    """All managers' stats, most valuable squad first."""
    stats = [compute_manager_stats(m, history, settings) for m in managers]
    return sorted(stats, key=lambda s: (-s.squad_value_eur, -s.total_spent_eur, s.name))


@dataclass(frozen=True)
class MarketIndicators:
    interested_count: int          # managers who could still bid on this player
    needs_position_count: int      # ...of those, managers below the group minimum
    best_remaining_rating: int     # best still-unknown player in this group (0 if none)
    remaining_in_group: int        # available players left in this group


def market_indicators(managers: list[Manager], settings: AuctionSettings,
                      player: PoolPlayer, pool: PlayerPool,
                      current_price_eur: int | None) -> MarketIndicators:
    threshold = (
        settings.min_first_bid_eur if current_price_eur is None
        else current_price_eur + settings.min_increment_eur
    )
    interested = [
        m for m in managers
        if can_add_player(m, player, settings) and m.budget_eur >= threshold
    ]
    needs = sum(1 for m in interested if positional_gaps(m, settings)[player.group] > 0)
    remaining = [
        p for p in pool.eligible()
        if p.group == player.group and p.player_id != player.player_id
    ]
    return MarketIndicators(
        interested_count=len(interested),
        needs_position_count=needs,
        best_remaining_rating=max((p.rating for p in remaining), default=0),
        remaining_in_group=len(remaining),
    )
