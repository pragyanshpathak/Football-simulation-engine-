"""Wire protocol helpers: JSON-line messages and public state snapshots."""

from __future__ import annotations

import dataclasses
import json
import time

from auction.stats import compute_manager_stats


def encode_message(obj: dict) -> bytes:
    return (json.dumps(obj) + "\n").encode("utf-8")


def decode_message(line: bytes | str) -> dict:
    if isinstance(line, bytes):
        line = line.decode("utf-8")
    return json.loads(line)


def snapshot(engine, room_code: str, version: int) -> dict:
    """Public, JSON-serialisable view of the game (no potential anywhere)."""
    lot = engine.current_lot
    lot_data = None
    if lot is not None:
        remaining = None
        if lot.deadline is not None:
            remaining = max(0.0, lot.deadline - time.monotonic())
        lot_data = {
            "player": lot.player.display_dict(),
            "status": lot.status,
            "current_bid_eur": lot.current_bid_eur,
            "leader_id": lot.leader_id,
            "current_turn_id": lot.current_turn_id,
            "first_bidder_id": lot.first_bidder_id,
            "deadline_remaining_seconds": remaining,
            "winner_id": lot.winner_id,
            "winning_price_eur": lot.winning_price_eur,
            "withdrawn_ids": sorted(lot.withdrawn_ids),
            "alive_ids": list(lot.alive_ids),
            "bids": [
                {"manager_id": b.manager_id, "amount_eur": b.amount_eur,
                 "is_opening": b.is_opening}
                for b in lot.bids
            ],
        }
    managers_data = []
    for m in engine.managers:
        stats = compute_manager_stats(m, engine.history, engine.settings)
        managers_data.append({
            "manager_id": m.manager_id, "name": m.name, "club_name": m.club_name,
            "colour": m.colour, "kind": m.kind, "personality": m.personality,
            "budget_eur": m.budget_eur, "total_spent_eur": m.total_spent_eur,
            "squad": [
                {"player_id": p.player_id, "name": p.name, "position": p.position,
                 "group": p.group, "rating": p.rating, "club": p.club,
                 "value_eur": p.value_eur,
                 "sold_price_eur": p.sold_price_eur}
                for p in m.squad
            ],
            "stats": {
                "auctions_won": stats.auctions_won,
                "bids_placed": stats.bids_placed,
                "lots_participated": stats.lots_participated,
                "squad_value_eur": stats.squad_value_eur,
                "positional_counts": stats.positional_counts,
                "positional_gaps": stats.positional_gaps,
                "biggest_purchase": list(stats.biggest_purchase) if stats.biggest_purchase else None,
                "best_bargain": list(stats.best_bargain) if stats.best_bargain else None,
            },
        })

    trading = getattr(engine, "trading", None)
    trades_data = {
        "proposals": [dataclasses.asdict(p) for p in trading.proposals.values()] if trading else [],
        "history": [dataclasses.asdict(h) for h in trading.history] if trading else [],
    }

    tournament = getattr(engine, "tournament", None)
    tournament_data = None
    if tournament is not None:
        from auction.tournament import FORMAT_GROUPS, FORMAT_LEAGUE

        standings_by_group = {}
        if tournament.settings.format == FORMAT_GROUPS:
            for letter in sorted({f.group for f in tournament.fixtures if f.group}):
                standings_by_group[letter] = tournament.standings(group=letter)
        tournament_data = {
            "settings": dataclasses.asdict(tournament.settings),
            "fixtures": [dataclasses.asdict(f) for f in tournament.fixtures],
            "states": {mid: dataclasses.asdict(s) for mid, s in tournament.states.items()},
            "champion_id": tournament.champion_id,
            "standings": tournament.standings() if tournament.settings.format == FORMAT_LEAGUE else [],
            "standings_by_group": standings_by_group,
            "top_scorers": tournament.top_scorers(10),
        }

    return {
        "version": version,
        "room_code": room_code,
        "settings": {
            "format": engine.settings.format,
            "squad_size": engine.settings.squad_size,
            "closing_wait_seconds": engine.settings.closing_wait_seconds,
            "min_nomination_rating": engine.settings.min_nomination_rating,
            "positional_minimums": engine.settings.positional_minimums,
        },
        "managers": managers_data,
        "trades": trades_data,
        "tournament": tournament_data,
        "lot": lot_data,
        "history": [
            {"seq": h.seq, "kind": h.kind, "player_id": h.player_id,
             "manager_id": h.manager_id, "amount_eur": h.amount_eur, "detail": h.detail}
            for h in engine.history[-50:]
        ],
        "all_squads_complete": all(
            len(m.squad) >= engine.settings.squad_size for m in engine.managers),
    }
