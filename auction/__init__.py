"""Multiplayer Auction Mode package.

Phase 1-2 provide the player pool and the pure auction engine.
UI (Phase 5), AI managers (Phase 4), trading (Phase 7), tournament
(Phase 8), saves (Phase 6) and networking (Phase 9) build on these.
"""

from auction.ai import PERSONALITIES, AuctionAI
from auction.engine import AuctionEngine, AuctionError
from auction.finance import best_bargain, biggest_purchase, can_afford, squad_value_eur
from auction.squad import can_add_player, is_squad_complete, positional_counts, positional_gaps
from auction.stats import ManagerStats, MarketIndicators, compare_managers, compute_manager_stats, market_indicators
from auction.models import (
    FORMAT_FREE,
    FORMAT_TURN,
    AuctionSettings,
    Bid,
    HistoryEvent,
    Lot,
    Manager,
    PoolPlayer,
    position_group,
)
from auction.pool import PlayerPool, build_pool

__all__ = [
    "FORMAT_FREE",
    "FORMAT_TURN",
    "PERSONALITIES",
    "AuctionAI",
    "AuctionEngine",
    "AuctionError",
    "AuctionSettings",
    "Bid",
    "HistoryEvent",
    "Lot",
    "Manager",
    "ManagerStats",
    "MarketIndicators",
    "PlayerPool",
    "PoolPlayer",
    "best_bargain",
    "biggest_purchase",
    "build_pool",
    "can_add_player",
    "can_afford",
    "compare_managers",
    "compute_manager_stats",
    "is_squad_complete",
    "market_indicators",
    "position_group",
    "positional_counts",
    "positional_gaps",
    "squad_value_eur",
]
