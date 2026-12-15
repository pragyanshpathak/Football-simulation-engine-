"""Squad composition rules (Phase 3): positional minimums and caps."""

from __future__ import annotations

from auction.models import AuctionSettings, Manager, PoolPlayer

GROUPS = ("GK", "DEF", "MID", "FWD")


def positional_counts(squad: list[PoolPlayer]) -> dict[str, int]:
    counts = {g: 0 for g in GROUPS}
    for player in squad:
        counts[player.group] += 1
    return counts


def positional_gaps(manager: Manager, settings: AuctionSettings) -> dict[str, int]:
    """How many more players of each group are needed to reach the minimums."""
    counts = positional_counts(manager.squad)
    return {g: max(0, settings.positional_minimums[g] - counts[g]) for g in GROUPS}


def group_cap(group: str, settings: AuctionSettings) -> int:
    """Max players allowed in one group: its minimum plus all free slots."""
    surplus = settings.squad_size - sum(settings.positional_minimums.values())
    return settings.positional_minimums[group] + surplus


def can_add_player(manager: Manager, player: PoolPlayer, settings: AuctionSettings) -> bool:
    """Positional/squad-size check only (budget is checked separately)."""
    if manager.squad_full(settings.squad_size):
        return False
    if any(p.player_id == player.player_id for p in manager.squad):
        return False
    counts = positional_counts(manager.squad)
    return counts[player.group] < group_cap(player.group, settings)


def is_squad_complete(manager: Manager, settings: AuctionSettings) -> bool:
    """Full squad that also satisfies every positional minimum."""
    return (
        len(manager.squad) == settings.squad_size
        and all(gap == 0 for gap in positional_gaps(manager, settings).values())
    )
