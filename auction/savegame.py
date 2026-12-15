"""Save/resume for Multiplayer Auction games (Phase 6).

Format: versioned JSON (``schema="fifa69-auction"``, currently ``version=3``;
v1/v2 saves without tournament still load) with a
SHA-256 integrity hash that IS verified on load (unlike the legacy career
saves). Saves live in ``~/Documents/FootballGameSaves/AuctionSaves/`` so
existing Career/Player saves are never touched. Writes are atomic
(temp file + ``os.replace``) with a ``.bak`` rotation of the previous save.

What is stored: settings, managers (budgets/squads/personalities), the
pool state of every player who is no longer available, the append-only
history, the current lot exactly as it stands (including bids and, for
free format, the *remaining* closing seconds -- never a wall-clock
deadline), and the history sequence counter.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import shutil
import time
from datetime import datetime
from pathlib import Path

from auction.engine import AuctionEngine
from auction.models import (
    STATUS_NOMINATED,
    STATUS_SOLD,
    STATUS_UNSOLD,
    AuctionSettings,
    Bid,
    HistoryEvent,
    Lot,
    Manager,
)
from auction.pool import build_pool
from auction.tournament import Tournament
from auction.trading import TradeEvent, TradeProposal, TradingCentre

SCHEMA = "fifa69-auction"
VERSION = 3  # v3 adds tournament state; v1/v2 saves still load
SUPPORTED_VERSIONS = (1, 2, 3)


class AuctionSaveError(ValueError):
    """Raised when a save file is missing, corrupt, or incompatible."""


def get_auction_save_dir() -> Path:
    return Path.home() / "Documents" / "FootballGameSaves" / "AuctionSaves"


def _resolve_path(name_or_path: str | Path, save_dir: Path | None) -> Path:
    path = Path(name_or_path)
    if path.is_absolute():
        return path
    base = Path(save_dir) if save_dir is not None else get_auction_save_dir()
    return base / path.name  # basename only: no path traversal


def _integrity(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def serialize(engine: AuctionEngine, clock=None) -> dict:
    # Default to the engine's own clock: a foreign clock would corrupt
    # the remaining-time calculation for the current lot.
    clock = clock if clock is not None else engine._clock
    settings = dataclasses.asdict(engine.settings)
    pool_state = {}
    for p in engine.pool.players:
        if p.status != "available":
            pool_state[p.player_id] = {
                "status": p.status,
                "sold_price_eur": p.sold_price_eur,
                "sold_to_manager_id": p.sold_to_manager_id,
            }
    managers = []
    for m in engine.managers:
        managers.append({
            "manager_id": m.manager_id,
            "name": m.name,
            "club_name": m.club_name,
            "colour": m.colour,
            "kind": m.kind,
            "personality": m.personality,
            "difficulty": m.difficulty,
            "budget_eur": m.budget_eur,
            "total_spent_eur": m.total_spent_eur,
            "squad_ids": [p.player_id for p in m.squad],
        })

    lot_data = None
    lot = engine.current_lot
    if lot is not None:
        remaining = None
        if lot.deadline is not None:
            remaining = max(0.0, lot.deadline - clock())
        lot_data = {
            "player_id": lot.player.player_id,
            "first_bidder_id": lot.first_bidder_id,
            "status": lot.status,
            "current_bid_eur": lot.current_bid_eur,
            "leader_id": lot.leader_id,
            "bids": [dataclasses.asdict(b) for b in lot.bids],
            "withdrawn_ids": sorted(lot.withdrawn_ids),
            "passed_ids": sorted(lot.passed_ids),
            "alive_ids": list(lot.alive_ids),
            "first_bid_candidates": list(lot.first_bid_candidates),
            "current_turn_id": lot.current_turn_id,
            "deadline_remaining_seconds": remaining,
            "winner_id": lot.winner_id,
            "winning_price_eur": lot.winning_price_eur,
        }

    trading = getattr(engine, "trading", None)
    trades_data = {
        "counter": trading._counter if trading else 0,
        "seq": trading._seq if trading else 0,
        "proposals": [dataclasses.asdict(p) for p in trading.proposals.values()] if trading else [],
        "history": [dataclasses.asdict(h) for h in trading.history] if trading else [],
    }

    payload = {
        "schema": SCHEMA,
        "version": VERSION,
        "saved_on": datetime.now().isoformat(timespec="seconds"),
        "settings": settings,
        "managers": managers,
        "pool_state": pool_state,
        "recent_nomination_ids": [p.player_id for p in engine.pool.recent_nominations],
        "history": [dataclasses.asdict(h) for h in engine.history],
        "history_seq": engine._seq,
        "current_lot": lot_data,
        "trades": trades_data,
        "tournament": engine.tournament.to_dict() if getattr(engine, "tournament", None) else None,
    }
    payload["integrity_hash"] = _integrity(payload)
    return payload


def save_game(engine: AuctionEngine, name: str | None = None,
              save_dir: str | Path | None = None, clock=None) -> Path:
    """Write the game atomically; returns the final save path."""
    directory = Path(save_dir) if save_dir is not None else get_auction_save_dir()
    directory.mkdir(parents=True, exist_ok=True)
    if not name:
        name = datetime.now().strftime("auction_%Y%m%d_%H%M%S.json")
    filename = Path(name).name
    if not filename.endswith(".json"):
        filename += ".json"
    dest = directory / filename

    payload = serialize(engine, clock=clock)
    text = json.dumps(payload, indent=2)
    tmp = dest.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    if dest.exists():
        shutil.copy2(dest, dest.with_suffix(".bak.json"))
    os.replace(tmp, dest)
    return dest


def _validate_payload(payload: dict) -> None:
    if not isinstance(payload, dict):
        raise AuctionSaveError("Save data is not a JSON object")
    if payload.get("schema") != SCHEMA:
        raise AuctionSaveError(f"Not a FIFA-69 auction save (schema={payload.get('schema')!r})")
    if payload.get("version") not in SUPPORTED_VERSIONS:
        raise AuctionSaveError(
            f"Unsupported auction save version {payload.get('version')!r} (expected one of {SUPPORTED_VERSIONS})")
    stored = payload.get("integrity_hash")
    body = {k: v for k, v in payload.items() if k != "integrity_hash"}
    if not stored or _integrity(body) != stored:
        raise AuctionSaveError("Save integrity check failed -- file is corrupt or tampered with")
    for key in ("settings", "managers", "pool_state", "history", "current_lot"):
        if key not in payload:
            raise AuctionSaveError(f"Save is missing required section: {key}")


def load_game(name_or_path: str | Path, save_dir: str | Path | None = None,
              clock=time.monotonic, rng=None, squads=None) -> AuctionEngine:
    path = _resolve_path(name_or_path, save_dir)
    if not path.exists():
        raise AuctionSaveError(f"Save file not found: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise AuctionSaveError(f"Save file is corrupt: {exc}") from None
    _validate_payload(payload)

    try:
        field_names = {f.name for f in dataclasses.fields(AuctionSettings)}
        settings = AuctionSettings(
            **{k: v for k, v in payload["settings"].items() if k in field_names})
        pool = build_pool(settings, squads=squads)

        for player_id, state in payload["pool_state"].items():
            if player_id not in pool._by_id:
                raise AuctionSaveError(f"Save references unknown player: {player_id}")
            player = pool.get(player_id)
            player.status = state["status"]
            player.sold_price_eur = state.get("sold_price_eur")
            player.sold_to_manager_id = state.get("sold_to_manager_id")
        pool.recent_nominations = [
            pool.get(pid) for pid in payload.get("recent_nomination_ids", [])
            if pid in pool._by_id
        ]

        managers = []
        owned: set[str] = set()
        for mdata in payload["managers"]:
            squad = []
            for pid in mdata["squad_ids"]:
                if pid in owned:
                    raise AuctionSaveError(f"Player owned twice in save: {pid}")
                if pid not in pool._by_id:
                    raise AuctionSaveError(f"Squad references unknown player: {pid}")
                owned.add(pid)
                squad.append(pool.get(pid))
            managers.append(Manager(
                manager_id=mdata["manager_id"], name=mdata["name"],
                club_name=mdata["club_name"], colour=mdata.get("colour", "white"),
                kind=mdata.get("kind", "human"), personality=mdata.get("personality"),
                difficulty=float(mdata.get("difficulty", 1.0)),
                budget_eur=int(mdata["budget_eur"]),
                total_spent_eur=int(mdata["total_spent_eur"]), squad=squad,
            ))

        engine = AuctionEngine(settings, managers, pool, clock=clock, rng=rng)
        engine.history = [HistoryEvent(**h) for h in payload["history"]]
        engine._seq = int(payload.get("history_seq", len(engine.history)))

        lot_data = payload.get("current_lot")
        if lot_data is not None:
            player = pool.get(lot_data["player_id"])
            deadline = None
            if lot_data.get("deadline_remaining_seconds") is not None:
                deadline = clock() + float(lot_data["deadline_remaining_seconds"])
            engine.current_lot = Lot(
                player=player,
                first_bidder_id=lot_data["first_bidder_id"],
                status=lot_data["status"],
                current_bid_eur=lot_data.get("current_bid_eur"),
                leader_id=lot_data.get("leader_id"),
                bids=[Bid(**b) for b in lot_data.get("bids", [])],
                withdrawn_ids=set(lot_data.get("withdrawn_ids", [])),
                passed_ids=set(lot_data.get("passed_ids", [])),
                alive_ids=list(lot_data.get("alive_ids", [])),
                first_bid_candidates=list(lot_data.get("first_bid_candidates", [])),
                current_turn_id=lot_data.get("current_turn_id"),
                deadline=deadline,
                winner_id=lot_data.get("winner_id"),
                winning_price_eur=lot_data.get("winning_price_eur"),
            )

        trades_data = payload.get("trades")
        if trades_data:
            trading = TradingCentre(engine)
            trading._counter = int(trades_data.get("counter", 0))
            trading._seq = int(trades_data.get("seq", 0))
            for pdata in trades_data.get("proposals", []):
                proposal = TradeProposal(**pdata)
                trading.proposals[proposal.proposal_id] = proposal
            trading.history = [TradeEvent(**h) for h in trades_data.get("history", [])]

        tournament_data = payload.get("tournament")
        if tournament_data:
            Tournament.from_dict(engine, tournament_data)
        return engine
    except AuctionSaveError:
        raise
    except (KeyError, TypeError, ValueError) as exc:
        raise AuctionSaveError(f"Save file failed validation: {exc}") from None


def list_saves(save_dir: str | Path | None = None) -> list[dict]:
    """Save files newest-first; corrupt files get an ``error`` entry."""
    directory = Path(save_dir) if save_dir is not None else get_auction_save_dir()
    if not directory.exists():
        return []
    entries = []
    for path in sorted(directory.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            managers = payload.get("managers") or []
            entries.append({
                "path": str(path),
                "filename": path.name,
                "saved_on": payload.get("saved_on", "?"),
                "manager_count": len(managers),
                "format": (payload.get("settings") or {}).get("format", "?"),
                "error": None,
            })
        except Exception as exc:  # corrupt file: list it, don't crash the screen
            entries.append({
                "path": str(path), "filename": path.name, "saved_on": "?",
                "manager_count": 0, "format": "?", "error": str(exc),
            })
    return entries
