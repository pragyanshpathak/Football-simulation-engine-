"""Post-auction tournament (Phase 8).

Formats: double/single round-robin league, single-elimination knockout,
groups + knockout. Matches are simulated by the existing engine's quick
sim (``manager_mode_career_3._career_sim_fixture``) against auction
squads temporarily registered in ``mm.real_squads`` under a private
league key and restored afterwards -- no new match simulator. A match
involving a manager can optionally be played through the existing
detailed-match bridge (``tui.helpers.run_detailed_match_nonblocking``);
it falls back to the quick sim if the detailed engine errors.

Goal/assist attribution for statistics is sampled afterwards with the
same rating-weighted idea the detailed engine uses for its scorers.
"""

from __future__ import annotations

import datetime as _dt
import random
from contextlib import contextmanager
from dataclasses import dataclass, field

from auction.finance import squad_value_eur
from auction.models import AuctionSettings, Manager, PoolPlayer
from auction.squad import is_squad_complete, positional_gaps
from tui.pitch_view import POSITIONS, formation_slots

TEMP_LEAGUE = "__auction_tournament__"
FORMAT_LEAGUE = "league"
FORMAT_KNOCKOUT = "knockout"
FORMAT_GROUPS = "groups_knockout"
FORMATS = (FORMAT_LEAGUE, FORMAT_KNOCKOUT, FORMAT_GROUPS)


class TournamentError(ValueError):
    pass


@dataclass(frozen=True)
class TournamentSettings:
    format: str = FORMAT_LEAGUE
    double_round_robin: bool = True
    group_size: int = 4
    season_year: int = 2026

    def __post_init__(self):
        if self.format not in FORMATS:
            raise ValueError(f"Unknown tournament format: {self.format!r}")
        if self.group_size < 2:
            raise ValueError("group_size must be at least 2")


@dataclass
class ManagerTournamentState:
    manager_id: str
    formation: str = "4-3-3"
    starting_xi: list = field(default_factory=list)   # player_ids, slot order
    substitutes: list = field(default_factory=list)   # player_ids


@dataclass
class TournamentFixture:
    fixture_id: str
    stage: str
    home_id: str
    away_id: str
    status: str = "scheduled"
    home_goals: int | None = None
    away_goals: int | None = None
    scorers: list = field(default_factory=list)
    date: str = ""
    round_label: str = ""
    group: str | None = None
    knockout: bool = False
    winner_id: str | None = None


def _slot_group(slot: str) -> str:
    from auction.models import position_group

    return "FWD" if slot == "CF" else position_group(slot)


def select_best_xi(squad: list[PoolPlayer], formation: str = "4-3-3") -> dict:
    """Auto-pick a starting XI (slot order) for display/defaults.

    Exact position first, then position group, then any remaining player
    (highest OVR first). Manual selection overrides this in the UI.
    """
    slots = formation_slots(formation)[:11]
    remaining = list(squad)
    assigned: list[PoolPlayer | None] = [None] * len(slots)

    def pick(predicate):
        candidates = [p for p in remaining if predicate(p)]
        if not candidates:
            return None
        best = max(candidates, key=lambda p: (p.rating, p.name))
        remaining.remove(best)
        return best

    for pass_no in range(3):
        for i, slot in enumerate(slots):
            if assigned[i] is not None:
                continue
            if pass_no == 0:
                chosen = pick(lambda p, s=slot: p.position == s or (s == "CF" and p.position == "ST"))
            elif pass_no == 1:
                chosen = pick(lambda p, s=slot: p.group == _slot_group(s))
            else:
                chosen = pick(lambda p: True)
            assigned[i] = chosen
    xi = [p.player_id for p in assigned if p is not None]
    return {"starting_xi": xi, "substitutes": [p.player_id for p in remaining]}


def eligibility_problems(engine, participant_ids: list[str]) -> list[str]:
    problems = []
    for mid in participant_ids:
        mgr = engine.manager(mid)
        if not is_squad_complete(mgr, engine.settings):
            gaps = positional_gaps(mgr, engine.settings)
            missing = ", ".join(f"{g} ×{n}" for g, n in gaps.items() if n) or "players"
            problems.append(
                f"{mgr.name} ({mgr.club_name}): squad incomplete "
                f"({len(mgr.squad)}/{engine.settings.squad_size}, still needs {missing})")
    return problems


class Tournament:
    def __init__(self, engine, settings: TournamentSettings, participant_ids: list[str]):
        self.engine = engine
        self.settings = settings
        self.participant_ids = list(participant_ids)
        self.states: dict[str, ManagerTournamentState] = {}
        for mgr in self._participants():
            auto = select_best_xi(mgr.squad, "4-3-3")
            self.states[mgr.manager_id] = ManagerTournamentState(
                manager_id=mgr.manager_id, formation="4-3-3",
                starting_xi=auto["starting_xi"], substitutes=auto["substitutes"])
        self.fixtures: list[TournamentFixture] = []
        self.champion_id: str | None = None
        self._fixture_counter = 0
        self._ko_entrants: list | None = None
        self._ko_started = False
        self._rng = random.Random(2026)
        engine.tournament = self

    # -- creation -------------------------------------------------------------

    @classmethod
    def create(cls, engine, settings: TournamentSettings | None = None,
               participant_ids: list[str] | None = None) -> "Tournament":
        settings = settings or TournamentSettings()
        participant_ids = participant_ids or [m.manager_id for m in engine.managers]
        if len(participant_ids) < 2:
            raise TournamentError("A tournament needs at least 2 managers")
        if settings.format == FORMAT_GROUPS and len(participant_ids) < 4:
            raise TournamentError("Groups format needs at least 4 managers")
        problems = eligibility_problems(engine, participant_ids)
        if problems:
            raise TournamentError(
                "Every participant needs a complete squad:\n" + "\n".join(problems))
        t = cls(engine, settings, participant_ids)
        t._build_initial_fixtures()
        return t

    def _participants(self) -> list[Manager]:
        return [self.engine.manager(mid) for mid in self.participant_ids]

    def _seeded_ids(self) -> list[str]:
        return [m.manager_id for m in sorted(
            self._participants(),
            key=lambda m: (-squad_value_eur(m), m.name))]

    def _add_fixture(self, stage, home_id, away_id, *, group=None, knockout=False,
                     date="", round_label="") -> TournamentFixture:
        self._fixture_counter += 1
        fixture = TournamentFixture(
            fixture_id=f"F{self._fixture_counter}", stage=stage,
            home_id=home_id, away_id=away_id, group=group, knockout=knockout,
            date=date, round_label=round_label)
        self.fixtures.append(fixture)
        return fixture

    def _round_robin(self, ids: list[str], *, double: bool, competition: str):
        import manager_mode_career_3 as mm

        start = _dt.date(self.settings.season_year, 8, 15)
        raw = mm._career_round_robin(list(ids), start, competition, self.settings.season_year)
        if not double:
            raw = raw[: len(raw) // 2]
        return raw

    def _build_initial_fixtures(self) -> None:
        seeded = self._seeded_ids()
        if self.settings.format == FORMAT_LEAGUE:
            for raw in self._round_robin(seeded, double=self.settings.double_round_robin,
                                          competition=TEMP_LEAGUE):
                self._add_fixture("League", raw["home"], raw["away"],
                                  date=raw["date"], round_label=f"Matchday {raw['round']}")
        elif self.settings.format == FORMAT_KNOCKOUT:
            self._start_knockout(seeded)
        else:  # groups + knockout
            groups = self._make_groups(seeded)
            for gi, members in enumerate(groups):
                letter = chr(ord("A") + gi)
                for raw in self._round_robin(members, double=False, competition=TEMP_LEAGUE):
                    self._add_fixture(f"Group {letter}", raw["home"], raw["away"],
                                      group=letter, date=raw["date"],
                                      round_label=f"Matchday {raw['round']}")

    def _make_groups(self, seeded: list[str]) -> list[list[str]]:
        group_count = -(-len(seeded) // self.settings.group_size)
        groups: list[list[str]] = [[] for _ in range(group_count)]
        # Serpentine (snake) seeding keeps groups balanced by squad value.
        for i, mid in enumerate(seeded):
            cycle = i // group_count
            pos = i % group_count
            gi = pos if cycle % 2 == 0 else group_count - 1 - pos
            groups[gi].append(mid)
        return [g for g in groups if len(g) >= 2]

    # -- knockout progression -----------------------------------------------------

    @staticmethod
    def _stage_label(entrants_count: int) -> str:
        return {2: "Final", 4: "Semi-Final", 8: "Quarter-Final"}.get(
            entrants_count, f"Round of {entrants_count}")

    def _start_knockout(self, ordered_ids: list[str]) -> None:
        size = 1
        while size < len(ordered_ids):
            size *= 2
        entrants: list = list(ordered_ids) + [None] * (size - len(ordered_ids))
        self._ko_entrants = entrants
        self._ko_started = True
        # First round is seeded mirror pairing; byes advance automatically.
        advancing: list[str] = []
        pairs = [(entrants[i], entrants[size - 1 - i]) for i in range(size // 2)]
        real_pairs = []
        for a, b in pairs:
            if a is None and b is None:
                continue
            if a is None or b is None:
                advancing.append(a or b)
            else:
                real_pairs.append((a, b))
        self._ko_byes = advancing
        for a, b in real_pairs:
            self._add_fixture(self._stage_label(size), a, b, knockout=True)

    def _maybe_advance(self) -> None:
        if self.settings.format == FORMAT_LEAGUE:
            league = [f for f in self.fixtures if f.stage == "League"]
            if league and all(f.status == "played" for f in league):
                table = self.standings()
                if table:
                    self.champion_id = table[0]["manager_id"]
            return

        if self.settings.format == FORMAT_GROUPS and not self._ko_started:
            group_fixtures = [f for f in self.fixtures if f.group is not None]
            if not group_fixtures or any(f.status != "played" for f in group_fixtures):
                return
            winners, runners_up = [], []
            for letter in sorted({f.group for f in group_fixtures}):
                table = self.standings(group=letter)
                if table:
                    winners.append(table[0]["manager_id"])
                if len(table) > 1:
                    runners_up.append(table[1]["manager_id"])
            self._start_knockout(winners + runners_up)
            return

        # Knockout progression.
        if not self._ko_started or self.champion_id:
            return
        current_stage = None
        for f in self.fixtures:
            if f.knockout and f.status != "played":
                current_stage = f.stage
                break
        if current_stage is None:
            # All current-round fixtures played: build the next round from
            # the last stage's fixtures (in creation order).
            ko_fixtures = [f for f in self.fixtures if f.knockout]
            last_stage = ko_fixtures[-1].stage if ko_fixtures else None
            round_fixtures = [f for f in ko_fixtures if f.stage == last_stage]
            if not round_fixtures or any(f.status != "played" for f in round_fixtures):
                return
            winners = [f.winner_id for f in round_fixtures]
            entrants = list(getattr(self, "_ko_byes", [])) + winners
            self._ko_byes = []
            if len(entrants) == 1:
                self.champion_id = entrants[0]
                return
            for i in range(0, len(entrants), 2):
                self._add_fixture(self._stage_label(len(entrants)),
                                  entrants[i], entrants[i + 1], knockout=True)

    # -- manual XI -------------------------------------------------------------------

    def set_starting_xi(self, manager_id: str, formation: str, xi_ids: list[str]) -> None:
        if manager_id not in self.states:
            raise TournamentError("Manager is not a tournament participant")
        if formation not in POSITIONS:
            raise TournamentError(f"Unknown formation: {formation!r}")
        mgr = self.engine.manager(manager_id)
        squad_ids = {p.player_id for p in mgr.squad}
        slots = formation_slots(formation)[:11]
        expected = min(len(slots), len(mgr.squad))
        if len(xi_ids) != expected:
            raise TournamentError(
                f"Starting XI must have {expected} players for this squad/formation")
        if len(set(xi_ids)) != len(xi_ids):
            raise TournamentError("Starting XI contains a player twice")
        if any(pid not in squad_ids for pid in xi_ids):
            raise TournamentError("Starting XI contains a player this manager does not own")
        if expected and mgr.squad and any(p.group == "GK" for p in mgr.squad):
            gk = next(p for p in mgr.squad if p.player_id == xi_ids[0])
            if gk.group != "GK":
                raise TournamentError("First XI slot is goalkeeper — pick a GK there")
        state = self.states[manager_id]
        state.formation = formation
        state.starting_xi = list(xi_ids)
        state.substitutes = [p.player_id for p in mgr.squad if p.player_id not in set(xi_ids)]

    # -- match simulation --------------------------------------------------------------

    @contextmanager
    def _registered_squads(self):
        import manager_mode_career_3 as mm

        sentinel = object()
        previous = mm.real_squads.get(TEMP_LEAGUE, sentinel)
        registry = {}
        for mgr in self._participants():
            state = self.states[mgr.manager_id]
            xi_set = set(state.starting_xi)
            slot_by_id = {}
            for slot, pid in zip(formation_slots(state.formation), state.starting_xi):
                slot_by_id[pid] = slot
            registry[mgr.manager_id] = [
                {
                    "name": p.name, "rating": p.rating, "age": p.age,
                    "position": p.position, "potential": p.rating,
                    "morale": 75, "injury_days": 0,
                    "is_starting": p.player_id in xi_set,
                    "formation_position": slot_by_id.get(p.player_id),
                }
                for p in mgr.squad
            ]
        mm.real_squads[TEMP_LEAGUE] = registry
        try:
            yield mm
        finally:
            if previous is sentinel:
                mm.real_squads.pop(TEMP_LEAGUE, None)
            else:
                mm.real_squads[TEMP_LEAGUE] = previous

    def _attribute_scorers(self, fixture: TournamentFixture) -> None:
        scorers: list[dict] = []
        pos_factor = {"ST": 1.6, "LW": 1.3, "RW": 1.3, "CAM": 1.2, "CM": 0.7,
                      "CDM": 0.7, "LM": 0.9, "RM": 0.9, "CB": 0.35, "LB": 0.5,
                      "RB": 0.5, "GK": 0.05, "CF": 1.6}
        for team_id, goals in ((fixture.home_id, fixture.home_goals or 0),
                               (fixture.away_id, fixture.away_goals or 0)):
            mgr = self.engine.manager(team_id)
            xi_ids = self.states[team_id].starting_xi or [p.player_id for p in mgr.squad]
            pool = [self.engine.pool.get(pid) for pid in xi_ids if pid in self.engine.pool._by_id] \
                or list(mgr.squad)
            for _ in range(goals):
                weights = [(p.rating ** 2) * pos_factor.get(p.position, 0.5) for p in pool]
                scorer = self._rng.choices(pool, weights=weights, k=1)[0]
                assist = None
                assist_id = None
                if self._rng.random() < 0.7:
                    others = [p for p in pool if p.player_id != scorer.player_id]
                    if others:
                        chosen = self._rng.choices(
                            others, weights=[p.rating ** 1.5 for p in others], k=1)[0]
                        assist = chosen.name
                        assist_id = chosen.player_id
                scorers.append({
                    "team_id": team_id, "player_id": scorer.player_id,
                    "player_name": scorer.name, "assist_name": assist,
                    "assist_player_id": assist_id,
                    "minute": self._rng.randint(1, 90),
                })
        fixture.scorers = sorted(scorers, key=lambda s: s["minute"])

    def play_fixture(self, fixture_id: str, detailed: bool = False) -> TournamentFixture:
        fixture = next((f for f in self.fixtures if f.fixture_id == fixture_id), None)
        if fixture is None:
            raise TournamentError(f"Unknown fixture: {fixture_id!r}")
        if fixture.status == "played":
            raise TournamentError(f"Fixture {fixture_id} has already been played")

        with self._registered_squads() as mm:
            mm_fixture = {
                "competition": TEMP_LEAGUE,
                "home": fixture.home_id, "away": fixture.away_id,
                "status": "scheduled", "home_goals": None, "away_goals": None,
                "knockout": fixture.knockout, "date": fixture.date or "2026-08-15",
                "round": 1,
            }
            state = {
                "league": TEMP_LEAGUE,
                "managed_team": fixture.home_id,
                "current_date": fixture.date or "2026-08-15",
                "fixtures": [mm_fixture],
                "table": {mid: {"P": 0, "W": 0, "D": 0, "L": 0, "GF": 0, "GA": 0, "Pts": 0, "form": []}
                          for mid in self.participant_ids},
                "match_history": [], "ucl_table": {}, "cup_winners": {},
            }
            played_detailed = False
            if detailed:
                try:
                    from tui.helpers import run_detailed_match_nonblocking

                    hg, ag, _lines = run_detailed_match_nonblocking(
                        fixture.home_id, fixture.away_id)
                    mm_fixture["home_goals"], mm_fixture["away_goals"] = int(hg), int(ag)
                    mm_fixture["status"] = "played"
                    if fixture.knockout and hg == ag:
                        if self._rng.random() < 0.5:
                            mm_fixture["home_goals"] += 1
                        else:
                            mm_fixture["away_goals"] += 1
                    played_detailed = True
                except Exception:
                    played_detailed = False  # fall back to the quick sim
            if not played_detailed:
                mm._career_sim_fixture(state, mm_fixture, detailed=False)

        fixture.home_goals = int(mm_fixture["home_goals"])
        fixture.away_goals = int(mm_fixture["away_goals"])
        fixture.status = "played"
        if fixture.knockout and fixture.home_goals != fixture.away_goals:
            fixture.winner_id = fixture.home_id if fixture.home_goals > fixture.away_goals else fixture.away_id
        self._attribute_scorers(fixture)
        self._maybe_advance()
        return fixture

    def sim_all_remaining(self) -> int:
        played = 0
        guard = 0
        while True:
            remaining = [f for f in self.fixtures if f.status != "played"]
            if not remaining:
                return played
            guard += 1
            if guard > 10000:
                raise TournamentError("Simulation did not terminate")
            for fixture in list(remaining):
                if fixture.status != "played":
                    self.play_fixture(fixture.fixture_id, detailed=False)
                    played += 1
            # Loop back to the top: _maybe_advance may have created the
            # next knockout round's fixtures.

    # -- tables & stats ------------------------------------------------------------------

    def standings(self, group: str | None = None) -> list[dict]:
        if self.settings.format == FORMAT_GROUPS and group is not None:
            ids = [mid for mid in self.participant_ids
                   if any(f.group == group and mid in (f.home_id, f.away_id) for f in self.fixtures)]
            fixtures = [f for f in self.fixtures if f.group == group]
        elif self.settings.format == FORMAT_LEAGUE:
            ids = list(self.participant_ids)
            fixtures = [f for f in self.fixtures if f.stage == "League"]
        else:
            ids = list(self.participant_ids)
            fixtures = [f for f in self.fixtures if f.group == group] if group else []
        rows = {}
        for mid in ids:
            mgr = self.engine.manager(mid)
            rows[mid] = {"manager_id": mid, "name": mgr.name, "club_name": mgr.club_name,
                         "P": 0, "W": 0, "D": 0, "L": 0, "GF": 0, "GA": 0, "GD": 0, "Pts": 0}
        for f in fixtures:
            if f.status != "played":
                continue
            h, a = rows.get(f.home_id), rows.get(f.away_id)
            if h is None or a is None:
                continue
            h["P"] += 1; a["P"] += 1
            h["GF"] += f.home_goals; h["GA"] += f.away_goals
            a["GF"] += f.away_goals; a["GA"] += f.home_goals
            if f.home_goals > f.away_goals:
                h["W"] += 1; h["Pts"] += 3; a["L"] += 1
            elif f.home_goals < f.away_goals:
                a["W"] += 1; a["Pts"] += 3; h["L"] += 1
            else:
                h["D"] += 1; a["D"] += 1; h["Pts"] += 1; a["Pts"] += 1
        for row in rows.values():
            row["GD"] = row["GF"] - row["GA"]
        ordered = sorted(rows.values(), key=lambda r: (-r["Pts"], -r["GD"], -r["GF"], r["name"]))
        for i, row in enumerate(ordered, 1):
            row["pos"] = i
        return ordered

    def top_scorers(self, limit: int = 10) -> list[dict]:
        agg: dict[str, dict] = {}

        def entry_for(player_id, name, team_id):
            return agg.setdefault(player_id, {
                "player_id": player_id, "player_name": name,
                "team_id": team_id, "goals": 0, "assists": 0})

        for f in self.fixtures:
            for s in f.scorers:
                entry_for(s["player_id"], s["player_name"], s["team_id"])["goals"] += 1
                if s.get("assist_player_id"):
                    entry_for(s["assist_player_id"], s["assist_name"], s["team_id"])["assists"] += 1
        return sorted(agg.values(), key=lambda r: (-r["goals"], -r["assists"], r["player_name"]))[:limit]

    @property
    def is_complete(self) -> bool:
        return bool(self.fixtures) and all(f.status == "played" for f in self.fixtures) \
            and self.champion_id is not None

    # -- save/load -------------------------------------------------------------------------

    def to_dict(self) -> dict:
        import dataclasses

        return {
            "settings": dataclasses.asdict(self.settings),
            "participant_ids": list(self.participant_ids),
            "states": {mid: dataclasses.asdict(s) for mid, s in self.states.items()},
            "fixtures": [dataclasses.asdict(f) for f in self.fixtures],
            "champion_id": self.champion_id,
            "fixture_counter": self._fixture_counter,
            "ko_entrants": self._ko_entrants,
            "ko_started": self._ko_started,
            "ko_byes": list(getattr(self, "_ko_byes", [])),
        }

    @classmethod
    def from_dict(cls, engine, data: dict) -> "Tournament":
        settings = TournamentSettings(**data["settings"])
        t = cls.__new__(cls)
        t.engine = engine
        t.settings = settings
        t.participant_ids = list(data["participant_ids"])
        t.states = {mid: ManagerTournamentState(**s) for mid, s in data["states"].items()}
        t.fixtures = [TournamentFixture(**f) for f in data["fixtures"]]
        t.champion_id = data.get("champion_id")
        t._fixture_counter = int(data.get("fixture_counter", len(t.fixtures)))
        t._ko_entrants = data.get("ko_entrants")
        t._ko_started = bool(data.get("ko_started", False))
        t._ko_byes = list(data.get("ko_byes", []))
        t._rng = random.Random(2026)
        engine.tournament = t
        return t
