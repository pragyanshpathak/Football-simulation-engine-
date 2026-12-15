"""Manager-to-manager trading (Phase 7).

Players move only between managers -- there is no sell-back to the game.
A proposal bundles players and/or cash from each side; the receiver may
accept, reject, or counteroffer. Acceptance re-validates everything
(ownership, budgets, squad size, positional caps and minimums) and then
executes atomically. The centre shares the auction engine's managers and
pool objects; it registers itself as ``engine.trading`` so saves include it.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from auction.models import AuctionSettings, Manager, PoolPlayer
from auction.squad import group_cap, is_squad_complete, positional_counts


class TradingError(ValueError):
    """Raised for any trade rule violation."""


@dataclass
class TradeProposal:
    proposal_id: str
    from_manager_id: str
    to_manager_id: str
    give_players: list = field(default_factory=list)     # player_ids from proposer
    give_cash_eur: int = 0
    receive_players: list = field(default_factory=list)  # player_ids from receiver
    receive_cash_eur: int = 0
    status: str = "pending"  # pending|accepted|rejected|countered|cancelled
    parent_id: str | None = None  # proposal this one counters, if any


@dataclass(frozen=True)
class TradeEvent:
    seq: int
    kind: str  # proposed|accepted|rejected|countered|cancelled
    proposal_id: str
    from_manager_id: str
    to_manager_id: str
    detail: str = ""
    timestamp: float = 0.0


class TradingCentre:
    def __init__(self, engine, clock=None):
        self.engine = engine
        self.managers = engine.managers
        self.settings: AuctionSettings = engine.settings
        self.pool = engine.pool
        self._clock = clock if clock is not None else engine._clock
        self.proposals: dict[str, TradeProposal] = {}
        self.history: list[TradeEvent] = []
        self._counter = 0
        self._seq = 0
        engine.trading = self

    # -- helpers ---------------------------------------------------------------

    def _manager(self, manager_id: str) -> Manager:
        for m in self.managers:
            if m.manager_id == manager_id:
                return m
        raise TradingError(f"Unknown manager: {manager_id!r}")

    def _record(self, kind, proposal: TradeProposal, detail=""):
        self._seq += 1
        self.history.append(TradeEvent(
            seq=self._seq, kind=kind, proposal_id=proposal.proposal_id,
            from_manager_id=proposal.from_manager_id,
            to_manager_id=proposal.to_manager_id, detail=detail,
            timestamp=self._clock()))

    @staticmethod
    def _check_cash(amount, label: str) -> int:
        if isinstance(amount, bool) or not isinstance(amount, int):
            raise TradingError(f"{label} must be an integer number of euros")
        if amount < 0:
            raise TradingError(f"{label} cannot be negative")
        return amount

    def _validate_terms(self, from_id, to_id, give_players, give_cash,
                        receive_players, receive_cash) -> None:
        if from_id == to_id:
            raise TradingError("A manager cannot trade with themselves")
        giver = self._manager(from_id)
        receiver = self._manager(to_id)
        give_cash = self._check_cash(give_cash, "Offered cash")
        receive_cash = self._check_cash(receive_cash, "Requested cash")
        all_ids = list(give_players) + list(receive_players)
        if len(all_ids) != len(set(all_ids)):
            raise TradingError("A player cannot appear twice in one proposal")
        if not all_ids and give_cash == 0 and receive_cash == 0:
            raise TradingError("Trade must involve at least one player or some cash")
        for pid in give_players:
            if pid not in self.pool._by_id:
                raise TradingError(f"Unknown player: {pid}")
            if all(p.player_id != pid for p in giver.squad):
                raise TradingError(f"{giver.name} does not own {pid}")
        for pid in receive_players:
            if pid not in self.pool._by_id:
                raise TradingError(f"Unknown player: {pid}")
            if all(p.player_id != pid for p in receiver.squad):
                raise TradingError(f"{receiver.name} does not own {pid}")
        if give_cash > giver.budget_eur:
            raise TradingError("Offered cash exceeds the proposer's remaining budget")
        if receive_cash > receiver.budget_eur:
            raise TradingError("Requested cash exceeds the receiver's remaining budget")

    def _proposal(self, proposal_id: str) -> TradeProposal:
        try:
            return self.proposals[proposal_id]
        except KeyError:
            raise TradingError(f"Unknown proposal: {proposal_id!r}") from None

    def _pending(self, proposal_id: str) -> TradeProposal:
        proposal = self._proposal(proposal_id)
        if proposal.status != "pending":
            raise TradingError(f"Proposal {proposal_id} is already {proposal.status}")
        return proposal

    # -- lifecycle ---------------------------------------------------------------

    def propose(self, from_id, to_id, give_players=(), give_cash_eur=0,
                receive_players=(), receive_cash_eur=0, parent_id=None) -> TradeProposal:
        self._validate_terms(from_id, to_id, list(give_players), give_cash_eur,
                             list(receive_players), receive_cash_eur)
        self._counter += 1
        proposal = TradeProposal(
            proposal_id=f"T{self._counter}",
            from_manager_id=from_id, to_manager_id=to_id,
            give_players=list(give_players), give_cash_eur=int(give_cash_eur),
            receive_players=list(receive_players), receive_cash_eur=int(receive_cash_eur),
            parent_id=parent_id,
        )
        self.proposals[proposal.proposal_id] = proposal
        self._record("countered" if parent_id else "proposed", proposal,
                     detail=f"Counters {parent_id}" if parent_id else "")
        return proposal

    def counter(self, proposal_id, from_id, give_players=(), give_cash_eur=0,
                receive_players=(), receive_cash_eur=0) -> TradeProposal:
        original = self._pending(proposal_id)
        if from_id != original.to_manager_id:
            raise TradingError("Only the receiver can counter a proposal")
        new = self.propose(from_id, original.from_manager_id, give_players,
                           give_cash_eur, receive_players, receive_cash_eur,
                           parent_id=proposal_id)
        original.status = "countered"
        return new

    def reject(self, proposal_id, manager_id) -> None:
        proposal = self._pending(proposal_id)
        if manager_id != proposal.to_manager_id:
            raise TradingError("Only the receiver can reject a proposal")
        proposal.status = "rejected"
        self._record("rejected", proposal)

    def cancel(self, proposal_id, manager_id) -> None:
        proposal = self._pending(proposal_id)
        if manager_id != proposal.from_manager_id:
            raise TradingError("Only the proposer can cancel a proposal")
        proposal.status = "cancelled"
        self._record("cancelled", proposal)

    # -- acceptance ---------------------------------------------------------------

    def _resulting_squad(self, manager: Manager, remove_ids, add_players) -> list[PoolPlayer]:
        kept = [p for p in manager.squad if p.player_id not in set(remove_ids)]
        return kept + list(add_players)

    def _check_resulting_squad(self, manager: Manager, resulting: list[PoolPlayer]) -> None:
        settings = self.settings
        if len(resulting) > settings.squad_size:
            raise TradingError(f"{manager.name}'s squad would exceed {settings.squad_size} players")
        counts = positional_counts(resulting)
        for group, count in counts.items():
            if count > group_cap(group, settings):
                raise TradingError(f"{manager.name} would exceed the {group} squad cap")
        # A completed squad (full + every positional minimum met) cannot be
        # broken below requirements by a trade. Incomplete squads -- the
        # norm while building -- trade freely within caps/size/budget.
        if is_squad_complete(manager, settings):
            class _View:
                squad = resulting

            if not is_squad_complete(_View(), settings):  # type: ignore[arg-type]
                raise TradingError(
                    f"Trade would break {manager.name}'s completed squad requirements")

    def accept(self, proposal_id, manager_id) -> TradeProposal:
        proposal = self._pending(proposal_id)
        if manager_id != proposal.to_manager_id:
            raise TradingError("Only the receiver can accept a proposal")
        # Full re-validation at acceptance time (state may have moved).
        self._validate_terms(proposal.from_manager_id, proposal.to_manager_id,
                             proposal.give_players, proposal.give_cash_eur,
                             proposal.receive_players, proposal.receive_cash_eur)
        giver = self._manager(proposal.from_manager_id)
        receiver = self._manager(proposal.to_manager_id)
        give_objs = [self.pool.get(pid) for pid in proposal.give_players]
        receive_objs = [self.pool.get(pid) for pid in proposal.receive_players]
        giver_after = self._resulting_squad(giver, proposal.give_players, receive_objs)
        receiver_after = self._resulting_squad(receiver, proposal.receive_players, give_objs)
        self._check_resulting_squad(giver, giver_after)
        self._check_resulting_squad(receiver, receiver_after)

        # Execute atomically: cash, then player movements.
        giver.budget_eur += -proposal.give_cash_eur + proposal.receive_cash_eur
        receiver.budget_eur += -proposal.receive_cash_eur + proposal.give_cash_eur
        giver.squad = giver_after
        receiver.squad = receiver_after
        for player in give_objs:
            player.sold_to_manager_id = receiver.manager_id
            player.sold_price_eur = None  # trade provenance resets purchase stats
        for player in receive_objs:
            player.sold_to_manager_id = giver.manager_id
            player.sold_price_eur = None
        proposal.status = "accepted"
        self._record("accepted", proposal,
                     detail=f"{proposal.give_players} <-> {proposal.receive_players}")
        return proposal

    # -- queries --------------------------------------------------------------------

    def pending_for(self, manager_id: str) -> list[TradeProposal]:
        return [p for p in self.proposals.values()
                if p.status == "pending" and manager_id in (p.from_manager_id, p.to_manager_id)]

    def describe(self, proposal: TradeProposal) -> str:
        def names(ids):
            return ", ".join(self.pool.get(i).name for i in ids) or "—"
        return (f"{proposal.proposal_id}: {proposal.from_manager_id} gives "
                f"[{names(proposal.give_players)}] + €{proposal.give_cash_eur / 1e6:.1f}M, "
                f"wants [{names(proposal.receive_players)}] + €{proposal.receive_cash_eur / 1e6:.1f}M "
                f"({proposal.status})")
