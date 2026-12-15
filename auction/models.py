"""Data models for Multiplayer Auction Mode (Phase 1-2: pool + engine).

Pure data only -- no I/O, no Textual, no prints. Money is always an
``int`` number of euros (e.g. 35_000_000), never millions-as-float, so
budget arithmetic is exact.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Player pool lifecycle states.
STATUS_AVAILABLE = "available"
STATUS_NOMINATED = "nominated"   # currently on the lot (or awaiting first bid)
STATUS_SOLD = "sold"
STATUS_UNSOLD = "unsold"         # lot closed with no winner; never re-nominated

# Auction format identifiers (Settings.format).
FORMAT_TURN = "turn"   # managers are asked one by one, in order, no timer
FORMAT_FREE = "free"   # anyone may bid at any time; closing countdown after a bid

# Position code -> squad group. real_squads.py uses exactly these 12 codes.
POSITION_GROUPS = {
    "GK": "GK",
    "CB": "DEF", "RB": "DEF", "LB": "DEF",
    "CDM": "MID", "CM": "MID", "CAM": "MID", "LM": "MID", "RM": "MID",
    "ST": "FWD", "LW": "FWD", "RW": "FWD",
}


def position_group(position: str) -> str:
    """Return the squad group (GK/DEF/MID/FWD) for a position code."""
    try:
        return POSITION_GROUPS[position]
    except KeyError:
        raise ValueError(f"Unknown position code: {position!r}") from None


@dataclass(frozen=True)
class AuctionSettings:
    """Configurable auction rules. Defaults are the agreed spec values."""

    format: str = FORMAT_FREE
    budget_per_manager_eur: int = 250_000_000
    squad_size: int = 18
    min_first_bid_eur: int = 500_000
    min_increment_eur: int = 500_000
    # Free mode: seconds with no new bid before the lot closes (resets on
    # every bid). Not used in turn mode.
    closing_wait_seconds: float = 60.0
    # Weighted nomination exponents (Phase 1 pool).
    rating_weight_exp: float = 1.5
    value_weight_exp: float = 0.4
    recent_club_window: int = 5
    recent_club_penalty: float = 0.6    # per recent nomination of same club
    recent_position_penalty: float = 0.85  # per recent nomination of same position
    # Minimum squad composition (Phase 3). Sum must not exceed squad_size;
    # any leftover slots are free-choice because per-group caps are
    # min + (squad_size - sum(minimums)).
    min_goalkeepers: int = 2
    min_defenders: int = 6
    min_midfielders: int = 6
    min_forwards: int = 4
    # Only players at or above this OVR can be nominated (default 80,
    # per user request). Lower-rated players remain in the database for
    # other game modes but never appear in the auction.
    min_nomination_rating: int = 80

    def __post_init__(self) -> None:
        if self.format not in (FORMAT_TURN, FORMAT_FREE):
            raise ValueError(f"Unknown auction format: {self.format!r}")
        if self.budget_per_manager_eur <= 0:
            raise ValueError("budget_per_manager_eur must be positive")
        if self.squad_size < 1:
            raise ValueError("squad_size must be at least 1")
        if self.min_first_bid_eur <= 0 or self.min_increment_eur <= 0:
            raise ValueError("minimum bids must be positive")
        if self.closing_wait_seconds <= 0:
            raise ValueError("closing_wait_seconds must be positive")
        minimums = (self.min_goalkeepers, self.min_defenders,
                    self.min_midfielders, self.min_forwards)
        if any(m < 0 for m in minimums):
            raise ValueError("Positional minimums cannot be negative")
        if sum(minimums) > self.squad_size:
            raise ValueError("Positional minimums sum exceeds squad_size")
        if not 0 <= self.min_nomination_rating <= 99:
            raise ValueError("min_nomination_rating must be between 0 and 99")

    @property
    def positional_minimums(self) -> dict:
        return {
            "GK": self.min_goalkeepers,
            "DEF": self.min_defenders,
            "MID": self.min_midfielders,
            "FWD": self.min_forwards,
        }


@dataclass
class PoolPlayer:
    """One auction-eligible footballer, built from real_squads.py.

    Deliberately has NO ``potential`` (hidden by design) and NO
    ``nationality`` (the source database has none, so we do not show it;
    see the agreed decision). ``value_eur`` is the existing engine's
    market-value estimate, kept as a display/AI reference only -- it is
    never used as an automatic opening bid.
    """

    player_id: str          # unique: "<league>::<club>::<name>[#n]"
    name: str
    position: str           # raw code, e.g. "CB"
    group: str              # GK / DEF / MID / FWD
    rating: int             # OVR
    age: int
    club: str
    league: str
    value_eur: int
    status: str = STATUS_AVAILABLE
    sold_price_eur: int | None = None
    sold_to_manager_id: str | None = None

    def display_dict(self) -> dict:
        """What the UI may show. Potential is not stored, so it cannot leak."""
        return {
            "player_id": self.player_id,
            "name": self.name,
            "position": self.position,
            "group": self.group,
            "rating": self.rating,
            "age": self.age,
            "club": self.club,
            "league": self.league,
            "value_eur": self.value_eur,
        }


@dataclass
class Manager:
    """An auction participant (human or AI). AI fields activate in Phase 4."""

    manager_id: str
    name: str
    club_name: str
    colour: str = "white"
    kind: str = "human"                # "human" | "ai"
    personality: str | None = None     # Phase 4 (auction.ai personality id)
    difficulty: float = 1.0            # Phase 4 AI difficulty multiplier
    budget_eur: int = 0
    total_spent_eur: int = 0
    squad: list = field(default_factory=list)  # list[PoolPlayer]

    def remaining_budget_eur(self) -> int:
        return self.budget_eur

    def squad_full(self, squad_size: int) -> bool:
        return len(self.squad) >= squad_size


@dataclass(frozen=True)
class Bid:
    manager_id: str
    amount_eur: int
    timestamp: float
    is_opening: bool = False


@dataclass
class HistoryEvent:
    """Append-only audit record for one lot / the whole auction."""

    seq: int
    kind: str  # lot_started | first_bid | bid | pass | withdraw | sold | unsold
    player_id: str
    manager_id: str | None = None
    amount_eur: int | None = None
    timestamp: float = 0.0
    detail: str = ""


@dataclass
class Lot:
    """One player's auction, from nomination to sold/unsold."""

    player: PoolPlayer
    first_bidder_id: str
    status: str = "awaiting_first_bid"  # awaiting_first_bid|active|sold|unsold
    current_bid_eur: int | None = None
    leader_id: str | None = None
    bids: list = field(default_factory=list)          # list[Bid]
    withdrawn_ids: set = field(default_factory=set)   # permanent per lot
    passed_ids: set = field(default_factory=set)      # turn mode, since last bid
    alive_ids: list = field(default_factory=list)     # managers who may still bid
    first_bid_candidates: list = field(default_factory=list)
    current_turn_id: str | None = None                # turn mode / first-bid phase
    deadline: float | None = None                     # free mode closing time
    winner_id: str | None = None
    winning_price_eur: int | None = None
