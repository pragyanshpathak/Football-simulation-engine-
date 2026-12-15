"""Player pool built from the existing real_squads.py database (Phase 1).

The source database is read-only here: every PoolPlayer is a fresh object,
``potential`` is dropped, and market value comes from the existing
``manager_mode_career_3.calculate_player_value`` (reference/display only).
Nationality is not present in the source data, so it is not invented.
"""

from __future__ import annotations

import copy
import random

from auction.models import (
    STATUS_AVAILABLE,
    STATUS_NOMINATED,
    AuctionSettings,
    PoolPlayer,
    position_group,
)

# Recent-nomination soft caps are applied per nomination inside the window.


def build_pool(settings: AuctionSettings | None = None, squads=None) -> "PlayerPool":
    """Build a pool from real_squads (or an injected squads dict for tests)."""
    if squads is None:
        from game_data.real_squads import real_squads as squads
    # Local import: manager_mode_career_3 is the project's existing value
    # calculator; importing it at module load would also pull the CLI game.
    import manager_mode_career_3 as mm

    players: list[PoolPlayer] = []
    for league, clubs in squads.items():
        for club, squad in clubs.items():
            seen_names: dict[str, int] = {}
            for raw in squad:
                base_id = f"{league}::{club}::{raw['name']}"
                seen_names[raw["name"]] = seen_names.get(raw["name"], 0) + 1
                suffix = "" if seen_names[raw["name"]] == 1 else f"#{seen_names[raw['name']]}"
                clean = copy.deepcopy(raw)
                value = int(mm.calculate_player_value(raw))
                clean.pop("potential", None)  # hidden by design, never stored
                players.append(
                    PoolPlayer(
                        player_id=base_id + suffix,
                        name=clean["name"],
                        position=clean["position"],
                        group=position_group(clean["position"]),
                        rating=int(clean["rating"]),
                        age=int(clean["age"]),
                        club=club,
                        league=league,
                        value_eur=value,
                    )
                )
    return PlayerPool(players=players, settings=settings or AuctionSettings())


class PlayerPool:
    def __init__(self, players: list[PoolPlayer], settings: AuctionSettings):
        self.players = players
        self.settings = settings
        self._by_id = {p.player_id: p for p in players}
        self.max_value_eur = max((p.value_eur for p in players), default=1)
        self.recent_nominations: list[PoolPlayer] = []

    def __len__(self) -> int:
        return len(self.players)

    def get(self, player_id: str) -> PoolPlayer:
        return self._by_id[player_id]

    def eligible(self) -> list[PoolPlayer]:
        """Players that may still be nominated: not sold/unsold/nominated
        yet, and at or above the minimum nomination OVR (default 80)."""
        return [
            p for p in self.players
            if p.status == STATUS_AVAILABLE and p.rating >= self.settings.min_nomination_rating
        ]

    def weight(self, player: PoolPlayer, recent: list[PoolPlayer] | None = None) -> float:
        """Weighted-nomination weight: quality-biased, never zero.

        Combines OVR and market value with configurable exponents and a
        floor so lower-rated players always remain eligible, then applies
        soft caps against recent nominations from the same club/position.
        """
        s = self.settings
        rating_score = (player.rating / 100.0) ** s.rating_weight_exp
        value_score = (player.value_eur / self.max_value_eur) ** s.value_weight_exp if self.max_value_eur else 0.0
        weight = (0.15 + 0.85 * rating_score) * (0.15 + 0.85 * value_score)

        if recent:
            window = recent[-s.recent_club_window:] if s.recent_club_window > 0 else []
            for prev in window:
                if prev.club == player.club and prev.league == player.league:
                    weight *= s.recent_club_penalty
                if prev.position == player.position:
                    weight *= s.recent_position_penalty
        return weight

    def weighted_choice(self, candidates: list[PoolPlayer], rng: random.Random,
                        recent: list[PoolPlayer] | None = None) -> PoolPlayer:
        """Pick one candidate by weight (with replacement; caller filters)."""
        if not candidates:
            raise ValueError("No players available for nomination")
        weights = [self.weight(p, recent) for p in candidates]
        return rng.choices(candidates, weights=weights, k=1)[0]

    def nominate_next(self, rng: random.Random) -> PoolPlayer:
        """Randomly nominate the next player with quality-weighted odds.

        The chosen player is marked nominated so they can never be picked
        twice; sold/unsold players are never eligible again.
        """
        player = self.weighted_choice(self.eligible(), rng, recent=self.recent_nominations)
        player.status = STATUS_NOMINATED
        self.recent_nominations.append(player)
        return player
