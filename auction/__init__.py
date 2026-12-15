"""Multiplayer Auction Mode package.

Phase 1-2 provide the player pool and the pure auction engine.
UI (Phase 5), AI managers (Phase 4), trading (Phase 7), tournament
(Phase 8), saves (Phase 6) and networking (Phase 9) build on these.
"""

from auction.engine import AuctionEngine, AuctionError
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
    "AuctionEngine",
    "AuctionError",
    "AuctionSettings",
    "Bid",
    "HistoryEvent",
    "Lot",
    "Manager",
    "PlayerPool",
    "PoolPlayer",
    "build_pool",
    "position_group",
]
