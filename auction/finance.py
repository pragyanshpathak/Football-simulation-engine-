"""Money helpers (Phase 3). The engine remains the only place money moves."""

from __future__ import annotations

from auction.models import AuctionSettings, Manager


def can_afford(manager: Manager, amount_eur: int) -> bool:
    return 0 <= amount_eur <= manager.budget_eur


def remaining_slots(manager: Manager, settings: AuctionSettings) -> int:
    return max(0, settings.squad_size - len(manager.squad))


def squad_value_eur(manager: Manager) -> int:
    """Current market value of the squad (reference values, not sale prices)."""
    return sum(p.value_eur for p in manager.squad)


def biggest_purchase(manager: Manager) -> tuple[str, int] | None:
    """(player name, price paid) of the most expensive signing, if any."""
    priced = [p for p in manager.squad if p.sold_price_eur is not None]
    if not priced:
        return None
    best = max(priced, key=lambda p: p.sold_price_eur)
    return (best.name, best.sold_price_eur)


def best_bargain(manager: Manager) -> tuple[str, int, int, int] | None:
    """(name, paid, market value, saving) for the signing furthest below
    market value, if any signing is below market value."""
    priced = [p for p in manager.squad if p.sold_price_eur is not None]
    bargains = [(p.value_eur - p.sold_price_eur, p) for p in priced]
    saving, player = max(bargains, default=(0, None)) if bargains else (0, None)
    if player is None or saving <= 0:
        return None
    return (player.name, player.sold_price_eur, player.value_eur, saving)
