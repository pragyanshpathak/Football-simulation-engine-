"""Wire protocol helpers: JSON-line messages and public state snapshots."""

from __future__ import annotations

import json
import time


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
    return {
        "version": version,
        "room_code": room_code,
        "settings": {
            "format": engine.settings.format,
            "squad_size": engine.settings.squad_size,
            "closing_wait_seconds": engine.settings.closing_wait_seconds,
            "min_nomination_rating": engine.settings.min_nomination_rating,
        },
        "managers": [
            {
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
            }
            for m in engine.managers
        ],
        "lot": lot_data,
        "history": [
            {"seq": h.seq, "kind": h.kind, "player_id": h.player_id,
             "manager_id": h.manager_id, "amount_eur": h.amount_eur, "detail": h.detail}
            for h in engine.history[-50:]
        ],
        "all_squads_complete": all(
            len(m.squad) >= engine.settings.squad_size for m in engine.managers),
    }
