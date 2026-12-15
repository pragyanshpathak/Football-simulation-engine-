"""Auction engine: a pure state machine with no UI and no I/O (Phase 2).

Rules implemented (agreed spec):
- A lot's player is shown first; a randomly chosen manager makes the FIRST
  bid and chooses the amount himself (never an automatic market-value
  price). If he passes, the next manager is asked; if all pass, unsold.
- Turn format: after the first bid, managers are asked one by one in
  rotation (bid / pass / permanently withdraw). No timer.
- Free format: after the first bid anyone may bid at any time (locally via
  the manager-chooser box; online via their own client). Each bid resets
  the closing countdown (default 60s of silence, then the lot closes).
- You cannot bid more than your remaining budget. Money moves only when
  a lot is won. Withdrawal is permanent for that lot.
- Every bid/pass/withdrawal/result is recorded in ``history``.

Time is an injected monotonic clock and randomness an injected
``random.Random`` so the whole engine is deterministically testable --
and so the same code can later run authoritatively on a server.
"""

from __future__ import annotations

import random
import time

from auction.models import (
    FORMAT_FREE,
    FORMAT_TURN,
    STATUS_SOLD,
    STATUS_UNSOLD,
    AuctionSettings,
    Bid,
    HistoryEvent,
    Lot,
    Manager,
    PoolPlayer,
)
from auction.pool import PlayerPool
from auction.squad import can_add_player, group_cap, positional_counts


class AuctionError(ValueError):
    """Raised for any rule violation (wrong turn, bad amount, ...)."""


class AuctionEngine:
    def __init__(self, settings: AuctionSettings, managers: list[Manager],
                 pool: PlayerPool, clock=time.monotonic, rng: random.Random | None = None):
        if not (2 <= len(managers) <= 8):
            raise AuctionError("Auction needs 2-8 managers")
        ids = [m.manager_id for m in managers]
        if len(set(ids)) != len(ids):
            raise AuctionError("Manager ids must be unique")
        self.settings = settings
        self.managers = managers
        self._by_id = {m.manager_id: m for m in managers}
        self.pool = pool
        self._clock = clock
        self.rng = rng or random.Random()
        self.current_lot: Lot | None = None
        self.trading = None  # TradingCentre registers itself here (Phase 7)
        self.tournament = None  # Tournament registers itself here (Phase 8)
        self.history: list[HistoryEvent] = []
        self._seq = 0

    # -- setup helpers ----------------------------------------------------

    @classmethod
    def create(cls, settings: AuctionSettings, manager_specs: list[dict],
               squads=None, clock=time.monotonic, rng: random.Random | None = None) -> "AuctionEngine":
        """Build engine + pool from manager spec dicts (name/club/colour/kind/...)."""
        from auction.pool import build_pool

        managers = [
            Manager(
                manager_id=str(spec.get("manager_id") or f"m{i + 1}"),
                name=spec["name"],
                club_name=spec["club_name"],
                colour=spec.get("colour", "white"),
                kind=spec.get("kind", "human"),
                personality=spec.get("personality"),
                difficulty=float(spec.get("difficulty", 1.0)),
                budget_eur=settings.budget_per_manager_eur,
            )
            for i, spec in enumerate(manager_specs)
        ]
        return cls(settings, managers, build_pool(settings, squads=squads), clock=clock, rng=rng)

    def manager(self, manager_id: str) -> Manager:
        try:
            return self._by_id[manager_id]
        except KeyError:
            raise AuctionError(f"Unknown manager: {manager_id!r}") from None

    # -- history -----------------------------------------------------------

    def _record(self, kind: str, player_id: str, manager_id: str | None = None,
                amount_eur: int | None = None, detail: str = "") -> None:
        self._seq += 1
        self.history.append(HistoryEvent(
            seq=self._seq, kind=kind, player_id=player_id,
            manager_id=manager_id, amount_eur=amount_eur,
            timestamp=self._clock(), detail=detail,
        ))

    # -- lot lifecycle ------------------------------------------------------

    def _eligible_manager_ids(self, player: PoolPlayer | None = None) -> list[str]:
        """Managers who could still buy this player (or any player): squad
        space, budget for a minimum bid, and positional quota room."""
        ids = []
        for m in self.managers:
            if m.budget_eur < self.settings.min_first_bid_eur:
                continue
            if player is not None:
                if can_add_player(m, player, self.settings):
                    ids.append(m.manager_id)
            elif not m.squad_full(self.settings.squad_size):
                ids.append(m.manager_id)
        return ids

    def start_next_lot(self, player: PoolPlayer | None = None,
                       first_bidder_id: str | None = None) -> Lot:
        """Open a lot: weighted-random player (unless given) + random first bidder."""
        if self.current_lot is not None and self.current_lot.status in ("awaiting_first_bid", "active"):
            raise AuctionError("Previous lot is still open")
        if player is None:
            # Skip players nobody can currently buy (positional quota full
            # everywhere, budget too low, squads full). Those only tighten
            # during an auction, so such a player can never be bought in
            # this auction: mark unsold and nominate the next one.
            while True:
                try:
                    player = self.pool.nominate_next(self.rng)
                except ValueError:
                    raise AuctionError("Player pool exhausted") from None
                eligible = self._eligible_manager_ids(player)
                if eligible:
                    break
                player.status = STATUS_UNSOLD
                self._record("unsold", player.player_id,
                             detail="No eligible manager for this player")
        else:
            eligible = self._eligible_manager_ids(player)
            if not eligible:
                raise AuctionError("No manager can buy this player")
        if first_bidder_id is None:
            first_bidder_id = self.rng.choice(eligible)
        elif first_bidder_id not in eligible:
            raise AuctionError(f"First bidder {first_bidder_id!r} cannot buy right now")

        # Rotation order starting at the first bidder (pass -> next tries).
        idx = eligible.index(first_bidder_id)
        candidates = eligible[idx:] + eligible[:idx]
        lot = Lot(
            player=player,
            first_bidder_id=first_bidder_id,
            alive_ids=list(eligible),
            first_bid_candidates=list(candidates),
            current_turn_id=first_bidder_id,
        )
        self.current_lot = lot
        self._record("lot_started", player.player_id, manager_id=first_bidder_id,
                     detail=f"First bid requested from {first_bidder_id}")
        return lot

    def _lot(self) -> Lot:
        if self.current_lot is None or self.current_lot.status not in ("awaiting_first_bid", "active"):
            raise AuctionError("No open lot")
        return self.current_lot

    def _check_actor(self, lot: Lot, manager_id: str) -> Manager:
        mgr = self.manager(manager_id)
        if manager_id in lot.withdrawn_ids:
            raise AuctionError(f"{manager_id} has withdrawn from this lot")
        if manager_id not in lot.alive_ids:
            # Explain *why* this manager was never in the lot (the common
            # case: positional quota for this player's group is full).
            player = lot.player
            if mgr.squad_full(self.settings.squad_size):
                raise AuctionError(f"{mgr.name}'s squad is full ({len(mgr.squad)}/{self.settings.squad_size})")
            if not can_add_player(mgr, player, self.settings):
                count = positional_counts(mgr.squad).get(player.group, 0)
                cap = group_cap(player.group, self.settings)
                raise AuctionError(
                    f"{mgr.name} cannot bid on {player.name}: {player.group} quota is full "
                    f"({count}/{cap}) — the remaining squad spot must be filled by another position")
            raise AuctionError(f"{manager_id} is not active in this lot")
        return mgr

    @staticmethod
    def _check_amount(amount_eur, minimum: int) -> int:
        if isinstance(amount_eur, bool) or not isinstance(amount_eur, int):
            raise AuctionError("Bid amount must be an integer number of euros")
        if amount_eur < minimum:
            raise AuctionError(f"Bid must be at least €{minimum:,}")
        return amount_eur

    # -- first bid ------------------------------------------------------------

    def place_first_bid(self, manager_id: str, amount_eur: int) -> Bid:
        lot = self._lot()
        if lot.status != "awaiting_first_bid":
            raise AuctionError("First bid has already been made")
        if lot.current_turn_id != manager_id:
            raise AuctionError(f"It is {lot.current_turn_id}'s turn to make the first bid")
        mgr = self._check_actor(lot, manager_id)
        amount = self._check_amount(amount_eur, self.settings.min_first_bid_eur)
        if amount > mgr.budget_eur:
            raise AuctionError("Bid exceeds remaining budget")
        if not can_add_player(mgr, lot.player, self.settings):
            raise AuctionError("Positional quota or squad space does not allow this player")
        return self._accept_bid(lot, manager_id, amount, is_opening=True)

    def pass_first_bid(self, manager_id: str) -> None:
        lot = self._lot()
        if lot.status != "awaiting_first_bid" or lot.current_turn_id != manager_id:
            raise AuctionError("Not this manager's first-bid turn")
        self._check_actor(lot, manager_id)
        self._record("pass", lot.player.player_id, manager_id=manager_id, detail="Passed on first bid")
        self._advance_first_bidder(lot)

    def _advance_first_bidder(self, lot: Lot) -> None:
        # Prune the previous candidate and anyone who has since withdrawn:
        # the turn must never land on a withdrawn manager (that stranded
        # lots forever with nobody able to bid or pass).
        lot.first_bid_candidates = [
            c for c in lot.first_bid_candidates
            if c != lot.current_turn_id and c not in lot.withdrawn_ids and c in lot.alive_ids
        ]
        nxt_id = next(
            (cid for cid in lot.first_bid_candidates
             if can_add_player(self._by_id[cid], lot.player, self.settings)
             and self._by_id[cid].budget_eur >= self.settings.min_first_bid_eur),
            None,
        )
        if nxt_id is None:
            self._close_lot(lot, sold=False)
        else:
            lot.current_turn_id = nxt_id

    # -- bidding ----------------------------------------------------------------

    def _accept_bid(self, lot: Lot, manager_id: str, amount: int, is_opening: bool = False) -> Bid:
        bid = Bid(manager_id=manager_id, amount_eur=amount, timestamp=self._clock(), is_opening=is_opening)
        lot.bids.append(bid)
        lot.current_bid_eur = amount
        lot.leader_id = manager_id
        lot.status = "active"
        lot.passed_ids = set()
        self._record("first_bid" if is_opening else "bid", lot.player.player_id,
                     manager_id=manager_id, amount_eur=amount)
        if self.settings.format == FORMAT_FREE:
            lot.deadline = self._clock() + self.settings.closing_wait_seconds
            lot.current_turn_id = None
        else:
            lot.current_turn_id = self._next_turn(lot, after=manager_id)
            if lot.current_turn_id is None:
                self._close_lot(lot, sold=True)
        return bid

    def place_bid(self, manager_id: str, amount_eur: int) -> Bid:
        lot = self._lot()
        if lot.status != "active":
            raise AuctionError("No active bidding (first bid not made yet)")
        mgr = self._check_actor(lot, manager_id)
        if self.settings.format == FORMAT_TURN and lot.current_turn_id != manager_id:
            raise AuctionError(f"It is {lot.current_turn_id}'s turn to bid")
        if lot.leader_id == manager_id:
            raise AuctionError("Leading manager cannot bid over their own bid")
        minimum = lot.current_bid_eur + self.settings.min_increment_eur
        amount = self._check_amount(amount_eur, minimum)
        if amount > mgr.budget_eur:
            raise AuctionError("Bid exceeds remaining budget")
        if not can_add_player(mgr, lot.player, self.settings):
            raise AuctionError("Positional quota or squad space does not allow this player")
        return self._accept_bid(lot, manager_id, amount)

    def pass_turn(self, manager_id: str) -> None:
        """Turn format only: pass this turn (may bid again in a later round)."""
        lot = self._lot()
        if self.settings.format != FORMAT_TURN:
            raise AuctionError("Passing is a turn-format action; use withdraw in free format")
        if lot.status != "active" or lot.current_turn_id != manager_id:
            raise AuctionError(f"It is not {manager_id}'s turn")
        self._check_actor(lot, manager_id)
        lot.passed_ids.add(manager_id)
        self._record("pass", lot.player.player_id, manager_id=manager_id)
        if self._all_others_done(lot):
            self._close_lot(lot, sold=True)
        else:
            lot.current_turn_id = self._next_turn(lot, after=manager_id)

    def withdraw(self, manager_id: str) -> None:
        """Permanently leave this lot. If the leader withdraws, the next
        highest remaining bid becomes current (or bidding restarts)."""
        lot = self._lot()
        self._check_actor(lot, manager_id)
        was_leader = lot.leader_id == manager_id
        was_turn = lot.current_turn_id == manager_id
        was_first = lot.status == "awaiting_first_bid" and lot.current_turn_id == manager_id
        lot.withdrawn_ids.add(manager_id)
        lot.alive_ids = [m for m in lot.alive_ids if m != manager_id]
        lot.passed_ids.discard(manager_id)
        self._record("withdraw", lot.player.player_id, manager_id=manager_id)

        if lot.status == "awaiting_first_bid":
            # Withdrawal during the first-bid phase removes the manager
            # from the candidate queue wherever they sit in it; if nobody
            # is left, the lot closes unsold instead of stranding.
            lot.first_bid_candidates = [c for c in lot.first_bid_candidates if c != manager_id]
            if not lot.alive_ids:
                self._close_lot(lot, sold=False)
            elif was_first:
                self._advance_first_bidder(lot)
            return
        if was_leader:
            remaining = [b for b in lot.bids if b.manager_id not in lot.withdrawn_ids]
            if remaining:
                best = max(remaining, key=lambda b: b.amount_eur)
                lot.current_bid_eur, lot.leader_id = best.amount_eur, best.manager_id
                lot.passed_ids = set()
                if self.settings.format == FORMAT_FREE:
                    lot.deadline = self._clock() + self.settings.closing_wait_seconds
                elif lot.current_turn_id == best.manager_id or was_turn:
                    lot.current_turn_id = self._next_turn(lot, after=manager_id, skip={best.manager_id})
            else:
                lot.current_bid_eur = lot.leader_id = None
                lot.status = "awaiting_first_bid"
                lot.deadline = None
                lot.first_bid_candidates = list(lot.alive_ids)
                lot.current_turn_id = lot.alive_ids[0] if lot.alive_ids else None
                if lot.current_turn_id is None:
                    self._close_lot(lot, sold=False)
                return
        # Not leader (or recomputed): lot may now have a single active bidder.
        if lot.status == "active":
            if not lot.alive_ids:
                self._close_lot(lot, sold=False)
            elif lot.alive_ids == [lot.leader_id]:
                self._close_lot(lot, sold=True)
            elif self.settings.format == FORMAT_TURN and self._all_others_done(lot):
                self._close_lot(lot, sold=True)
            elif was_turn and self.settings.format == FORMAT_TURN:
                lot.current_turn_id = self._next_turn(lot, after=manager_id)

    def _all_others_done(self, lot: Lot) -> bool:
        others = [m for m in lot.alive_ids if m != lot.leader_id]
        return all(m in lot.passed_ids or m in lot.withdrawn_ids for m in others)

    def _next_turn(self, lot: Lot, after: str, skip: set | None = None) -> str | None:
        skip = skip or set()
        order = [m.manager_id for m in self.managers if m.manager_id in lot.alive_ids]
        if not order:
            return None
        start = order.index(after) + 1 if after in order else 0
        rotated = order[start:] + order[:start]
        for cand in rotated:
            if cand in skip:
                continue
            if cand == lot.leader_id and lot.status == "active":
                continue
            return cand
        return None

    # -- free-mode timer -------------------------------------------------------

    def tick(self, now: float | None = None) -> Lot | None:
        """Free format: close the lot when the closing countdown expires."""
        lot = self.current_lot
        if lot is None or lot.status != "active":
            return lot
        if self.settings.format != FORMAT_FREE or lot.deadline is None:
            return lot
        if (self._clock() if now is None else now) >= lot.deadline:
            self._close_lot(lot, sold=True)
        return lot

    # -- closing -----------------------------------------------------------------

    def _close_lot(self, lot: Lot, sold: bool) -> None:
        lot.current_turn_id = None
        lot.deadline = None
        if sold:
            winner = self.manager(lot.leader_id)
            price = lot.current_bid_eur
            if price > winner.budget_eur:  # invariant guard; bids are pre-checked
                raise AuctionError("Winner cannot afford the winning bid")
            winner.budget_eur -= price
            winner.total_spent_eur += price
            winner.squad.append(lot.player)
            lot.player.status = STATUS_SOLD
            lot.player.sold_price_eur = price
            lot.player.sold_to_manager_id = winner.manager_id
            lot.status = "sold"
            lot.winner_id = winner.manager_id
            lot.winning_price_eur = price
            self._record("sold", lot.player.player_id, manager_id=winner.manager_id,
                         amount_eur=price, detail=f"{lot.player.name} -> {winner.name}")
        else:
            lot.player.status = STATUS_UNSOLD
            lot.status = "unsold"
            self._record("unsold", lot.player.player_id, manager_id=lot.leader_id,
                         detail=lot.player.name)
