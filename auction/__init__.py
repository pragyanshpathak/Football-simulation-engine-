"""Multiplayer Auction Mode package.

Pool + engine (Phases 1-2), squad/finance/stats (Phase 3), AI managers
(Phase 4), TUI screens in ``tui/auction_*.py`` (Phase 5), and versioned
save/resume (Phase 6, ``auction.savegame``). Trading (Phase 7),
tournament (Phase 8) and networking (Phase 9) build on these.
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
from auction.savegame import AuctionSaveError, get_auction_save_dir, list_saves
from auction.savegame import load_game as load_auction_game
from auction.savegame import save_game as save_auction_game
from auction.net.client import AuctionClient
from auction.net.server import AuctionServer
from auction.tournament import Tournament, TournamentError, TournamentSettings
from auction.trading import TradeProposal, TradingCentre, TradingError

__all__ = [
    "FORMAT_FREE",
    "FORMAT_TURN",
    "PERSONALITIES",
    "AuctionAI",
    "AuctionClient",
    "AuctionEngine",
    "AuctionServer",
    "AuctionError",
    "AuctionSaveError",
    "AuctionSettings",
    "Bid",
    "HistoryEvent",
    "Lot",
    "Manager",
    "ManagerStats",
    "MarketIndicators",
    "PlayerPool",
    "PoolPlayer",
    "Tournament",
    "TournamentError",
    "TournamentSettings",
    "TradeProposal",
    "TradingCentre",
    "TradingError",
    "best_bargain",
    "biggest_purchase",
    "build_pool",
    "can_add_player",
    "can_afford",
    "compare_managers",
    "compute_manager_stats",
    "get_auction_save_dir",
    "is_squad_complete",
    "list_saves",
    "load_auction_game",
    "market_indicators",
    "position_group",
    "positional_counts",
    "positional_gaps",
    "save_auction_game",
    "squad_value_eur",
]
