"""Manager Career service layer (Phase 2).

Wraps the existing career core through ``tui/helpers.py`` — the single
integration surface the Textual frontend already uses. This module adds
no career logic of its own: creation, loading, saving, day advancement,
fixture resolution, standings and season rollover all delegate to the
existing helpers/core functions.

State model: the backend process owns ONE active career payload at a
time. Because loading/creating a career resets/mutates the core's
module-level world (`manager_mode_career_3.real_squads` etc.), all
operations are serialised behind one lock; advancement additionally
uses a non-blocking busy guard so a duplicate Continue request gets a
409 instead of advancing twice.

Save compatibility: saves go through `helpers.save_manager_save_file`
and loads through `helpers.load_manager_save_file` — identical JSON
format, integrity hash and backup behaviour to the existing game.
Tests patch `manager_mode_career_3.get_default_save_dir` to a temp
directory so real user saves are never touched.
"""

from __future__ import annotations

import os
import threading

import manager_mode_career_3 as mm
from match_engine import POSITION_GROUPS
from spatial_engine import _derive_attrs
from tui import helpers


class CareerError(ValueError):
    """Base for career-service errors mapped to HTTP statuses."""

    status = 400


class CareerNotActive(CareerError):
    status = 409


class CareerValidation(CareerError):
    status = 400


class CareerNotFound(CareerError):
    status = 404


class CareerBusy(CareerError):
    status = 409


def _fixture_public(f: dict) -> dict:
    return {
        "id": f.get("id"),
        "competition": f.get("competition"),
        "date": f.get("date"),
        "home": f.get("home"),
        "away": f.get("away"),
        "status": f.get("status"),
        "home_goals": f.get("home_goals"),
        "away_goals": f.get("away_goals"),
        "round": f.get("round"),
        "knockout": bool(f.get("knockout")),
        "played_at": f.get("played_at"),
    }


class CareerService:
    def __init__(self):
        self._lock = threading.RLock()
        self._advance_lock = threading.Lock()
        self._payload: dict | None = None
        self._save_name: str | None = None
        self._dirty = False
        self._pending_events: list[dict] = []
        self._news: list[dict] = []
        self._selection: set[int] = set()

    # -- introspection ----------------------------------------------------

    def _state(self) -> dict:
        return self._payload["career_state"]

    def status(self) -> dict:
        with self._lock:
            if self._payload is None:
                return {"active": False}
            state = self._state()
            match_ready = self._match_ready()
            return {
                "active": True,
                "club": self._payload.get("managed_team"),
                "league": self._payload.get("league"),
                "manager_name": self._payload.get("manager_name"),
                "season_label": state.get("season_label"),
                "current_date": state.get("current_date"),
                "budget": self._payload.get("budget"),
                "save_name": self._save_name,
                "dirty": self._dirty,
                "pending_events": len(self._pending_events),
                "match_ready": _fixture_public(match_ready) if match_ready else None,
            }

    def options(self, country: str | None = None, league: str | None = None) -> dict:
        """Country/league/club choices from the live database."""
        with self._lock:
            countries = []
            for name in helpers.get_available_countries():
                countries.append({
                    "name": name,
                    "leagues": helpers.get_leagues_for_country(name),
                })
            selected_leagues = (
                helpers.get_leagues_for_country(country) if country else
                [lg for lg in countries for lg in lg["leagues"]]
            )
            clubs = []
            if league:
                if league not in mm.real_squads:
                    raise CareerValidation(f"unknown league: {league}")
                for club_name, players in sorted(mm.real_squads[league].items()):
                    clubs.append({
                        "name": club_name,
                        "squad_size": len(players),
                        "budget": helpers.get_starting_budget(league, club_name),
                    })
            return {"countries": countries, "leagues": selected_leagues, "clubs": clubs}

    def list_saves(self) -> list[dict]:
        with self._lock:
            return helpers.list_manager_saves()

    # -- lifecycle ----------------------------------------------------------

    def new_career(self, league: str, club: str, manager_name: str | None = None) -> dict:
        with self._lock:
            if not league or league not in mm.real_squads:
                raise CareerValidation(f"unknown league: {league}")
            if not club or club not in mm.real_squads[league]:
                raise CareerValidation(f"unknown club '{club}' in league '{league}'")
            payload = helpers.create_new_manager_career(league, club)
            if manager_name:
                payload["manager_name"] = manager_name
            self._payload = payload
            self._save_name = None
            self._dirty = True
            self._selection = set()
            self._pending_events = []
            self._news = [{
                "date": self._state().get("current_date"),
                "kind": "info",
                "text": f"Career started at {club} ({league}).",
            }]
            return self.status()

    def load(self, filename: str) -> dict:
        if not filename or filename != os.path.basename(filename) or not filename.endswith(".json"):
            raise CareerValidation("invalid save filename")
        with self._lock:
            try:
                payload = helpers.load_manager_save_file(filename)
            except FileNotFoundError:
                raise CareerNotFound(f"save not found: {filename}")
            except ValueError as exc:
                raise CareerValidation(str(exc))
            self._payload = payload
            self._save_name = filename
            self._dirty = False
            self._selection = set()
            self._pending_events = []
            self._news = []
            return self.status()

    def save(self, save_name: str | None = None, note: str = "") -> dict:
        with self._lock:
            if self._payload is None:
                raise CareerNotActive("no active career to save")
            target = save_name or self._save_name
            if target:
                target = os.path.basename(target)
                if not target.endswith(".json"):
                    target += ".json"
            path = helpers.save_manager_save_file(self._payload, target, note or "")
            self._save_name = os.path.basename(path)
            self._dirty = False
            return {"saved": True, "filename": self._save_name}

    # -- derived views --------------------------------------------------------

    def _match_ready(self) -> dict | None:
        state = self._state()
        team = self._payload.get("managed_team")
        today = state.get("current_date")
        for f in state.get("fixtures", []):
            if (f.get("status") == "scheduled" and team in (f.get("home"), f.get("away"))
                    and f.get("date") is not None and f.get("date") <= today):
                return f
        return None

    def dashboard(self) -> dict:
        with self._lock:
            if self._payload is None:
                raise CareerNotActive("no active career")
            state = self._state()
            team = self._payload.get("managed_team")
            league = self._payload.get("league")
            standings = []
            position = None
            for pos, club_name, s in helpers.get_ordered_standings(state.get("table", {})):
                if club_name == team:
                    position = pos
                standings.append({
                    "pos": pos, "club": club_name,
                    "played": s.get("P", 0), "won": s.get("W", 0), "drawn": s.get("D", 0),
                    "lost": s.get("L", 0), "gf": s.get("GF", 0), "ga": s.get("GA", 0),
                    "gd": s.get("GF", 0) - s.get("GA", 0), "points": s.get("Pts", 0),
                    "form": s.get("form", []),
                })
            scheduled_managed = sorted(
                (f for f in state.get("fixtures", [])
                 if f.get("status") == "scheduled" and team in (f.get("home"), f.get("away"))),
                key=lambda f: f.get("date") or "")
            next_fixture = scheduled_managed[0] if scheduled_managed else None
            played_managed = sorted(
                (f for f in state.get("fixtures", [])
                 if f.get("status") == "played" and team in (f.get("home"), f.get("away"))),
                key=lambda f: f.get("played_at") or f.get("date") or "", reverse=True)
            squad = mm.real_squads.get(league, {}).get(team, [])
            ratings = [p.get("rating") for p in squad if isinstance(p.get("rating"), (int, float))]
            injured = [
                {"name": p.get("name"), "position": p.get("position"),
                 "days_remaining": p.get("injury_days", 0)}
                for p in squad if (p.get("injury_days") or 0) > 0
            ]
            wage_bill = None
            try:
                wage_bill = round(float(mm.squad_wage_bill_m(squad)), 2)
            except Exception:
                wage_bill = None
            pending = None
            if self._pending_events:
                ev = self._pending_events[0]
                pending = {
                    "key": ev.get("key"), "title": ev.get("title"), "text": ev.get("text"),
                    "player": ev.get("player"),
                    "options": [o.get("label") for o in ev.get("options", [])],
                }
            return {
                "club": team,
                "league": league,
                "manager_name": self._payload.get("manager_name"),
                "season_label": state.get("season_label"),
                "season_year": state.get("season_year"),
                "current_date": state.get("current_date"),
                "budget": self._payload.get("budget"),
                "wage_bill_m": wage_bill,
                "dirty": self._dirty,
                "save_name": self._save_name,
                "league_position": position,
                "standings": standings,
                "next_fixture": _fixture_public(next_fixture) if next_fixture else None,
                "match_ready": _fixture_public(self._match_ready()) if self._match_ready() else None,
                "recent_results": [_fixture_public(f) for f in played_managed[:5]],
                "squad": {
                    "size": len(squad),
                    "available": len(squad) - len(injured),
                    "injured": injured,
                    "average_rating": round(sum(ratings) / len(ratings), 1) if ratings else None,
                },
                "news": list(reversed(self._news[-30:])),
                "pending_event": pending,
                "pending_events_count": len(self._pending_events),
            }

    # -- squad (Phase 3, read-only + selection workspace) ------------------------

    def _managed_squad(self) -> list[dict]:
        if self._payload is None:
            raise CareerNotActive("no active career")
        league = self._payload.get("league")
        team = self._payload.get("managed_team")
        return mm.real_squads.get(league, {}).get(team, [])

    @staticmethod
    def _availability(p: dict) -> tuple[bool, bool]:
        injured = (p.get("injury_days") or 0) > 0
        suspended = (p.get("suspension_days") or 0) > 0
        return injured, suspended

    def _player_summary(self, index: int, p: dict) -> dict:
        injured, suspended = self._availability(p)
        return {
            "id": str(index),
            "index": index,
            "name": p.get("name"),
            "position": p.get("position"),
            "formation_position": p.get("formation_position"),
            "position_group": POSITION_GROUPS.get(p.get("position", ""), "MID"),
            "age": p.get("age"),
            "rating": p.get("rating"),
            "potential": p.get("potential"),
            "morale": p.get("morale"),
            "captain": bool(p.get("captain")),
            "injured": injured,
            "injury_days": p.get("injury_days") if injured else None,
            "suspended": suspended,
            "available": not injured and not suspended,
            "contract": {
                "status": p.get("contract_status"),
                "years_remaining": p.get("contract_years"),
                "weekly_wage": p.get("weekly_wage"),
            },
        }

    def squad(self) -> dict:
        with self._lock:
            if self._payload is None:
                raise CareerNotActive("no active career")
            players = [self._player_summary(i, p) for i, p in enumerate(self._managed_squad())]
            ratings = [p["rating"] for p in players if isinstance(p["rating"], (int, float))]
            return {
                "club": self._payload.get("managed_team"),
                "league": self._payload.get("league"),
                "season_label": self._state().get("season_label"),
                "current_date": self._state().get("current_date"),
                "players": players,
                "summary": {
                    "size": len(players),
                    "available": sum(1 for p in players if p["available"]),
                    "injured": sum(1 for p in players if p["injured"]),
                    "suspended": sum(1 for p in players if p["suspended"]),
                    "average_rating": round(sum(ratings) / len(ratings), 1) if ratings else None,
                },
            }

    def _parse_player_id(self, player_id: str) -> int:
        squad = self._managed_squad()
        try:
            index = int(player_id)
        except (TypeError, ValueError):
            raise CareerValidation(f"invalid player id: {player_id}")
        if index < 0 or index >= len(squad):
            raise CareerNotFound(f"player not found in squad: {player_id}")
        return index

    def player_detail(self, player_id: str) -> dict:
        with self._lock:
            if self._payload is None:
                raise CareerNotActive("no active career")
            index = self._parse_player_id(player_id)
            squad = self._managed_squad()
            p = squad[index]
            club = self._payload.get("managed_team")
            attrs = _derive_attrs(dict(p), team=club or "")
            return {
                "summary": self._player_summary(index, p),
                "attributes": {k: v for k, v in attrs.items()
                               if isinstance(v, (int, float))},
                "preferred_foot": attrs.get("preferred_foot") or None,
                "playstyles": attrs.get("playstyles") or [],
                "career": {
                    "contract_status": p.get("contract_status"),
                    "contract_years": p.get("contract_years"),
                    "weekly_wage": p.get("weekly_wage"),
                    "morale": p.get("morale"),
                    "captain": bool(p.get("captain")),
                    "is_starting": bool(p.get("is_starting")),
                    "corner_taker": bool(p.get("corner_taker")),
                    "free_kick_taker": bool(p.get("free_kick_taker")),
                    "penalty_taker": bool(p.get("penalty_taker")),
                    "injury_days": p.get("injury_days"),
                    "goals": p.get("goals"),
                    "assists": p.get("assists"),
                    "appearances": p.get("appearances"),
                },
            }

    def squad_depth(self) -> dict:
        with self._lock:
            if self._payload is None:
                raise CareerNotActive("no active career")
            players = [self._player_summary(i, p) for i, p in enumerate(self._managed_squad())]
            groups: dict[str, dict] = {}
            by_position: dict[str, dict] = {}
            for p in players:
                g = groups.setdefault(p["position_group"], {"total": 0, "available": 0, "injured": 0})
                g["total"] += 1
                g["available"] += 1 if p["available"] else 0
                g["injured"] += 1 if p["injured"] else 0
                bp = by_position.setdefault(p["position"], {"total": 0, "available": 0, "injured": 0})
                bp["total"] += 1
                bp["available"] += 1 if p["available"] else 0
                bp["injured"] += 1 if p["injured"] else 0
            return {"groups": groups, "by_position": by_position}

    def comparison(self, first_id: str, second_id: str) -> dict:
        if str(first_id) == str(second_id):
            raise CareerValidation("comparison requires two different players")
        return {
            "first": self.player_detail(str(first_id)),
            "second": self.player_detail(str(second_id)),
        }

    def get_selection(self) -> dict:
        with self._lock:
            if self._payload is None:
                raise CareerNotActive("no active career")
            return {"selected": [str(i) for i in sorted(self._selection)]}

    def set_selection(self, player_ids: list) -> dict:
        with self._lock:
            if self._payload is None:
                raise CareerNotActive("no active career")
            squad = self._managed_squad()
            parsed: set[int] = set()
            for pid in player_ids or []:
                try:
                    idx = int(pid)
                except (TypeError, ValueError):
                    raise CareerValidation(f"invalid player id: {pid}")
                if idx < 0 or idx >= len(squad):
                    raise CareerValidation(f"player not in squad: {pid}")
                parsed.add(idx)
            self._selection = parsed
            return {"selected": [str(i) for i in sorted(parsed)]}

    # -- progression ------------------------------------------------------------

    def advance(self, days: int = 1, to_next_match: bool = False) -> dict:
        if not self._advance_lock.acquire(blocking=False):
            raise CareerBusy("career advancement already in progress")
        try:
            with self._lock:
                if self._payload is None:
                    raise CareerNotActive("no active career")
                state = self._state()
                team = self._payload.get("managed_team")
                ready = self._match_ready()
                if ready is not None:
                    return {"advanced_days": 0, "date": state.get("current_date"),
                            "ai_results": [], "events": [], "match_ready": _fixture_public(ready),
                            "rollover": None, "pending_events": len(self._pending_events)}
                target_days = 0
                if to_next_match:
                    future = sorted(
                        f["date"] for f in state.get("fixtures", [])
                        if f.get("status") == "scheduled" and team in (f.get("home"), f.get("away"))
                        and f.get("date") and f.get("date") > state.get("current_date", ""))
                    if not future:
                        return {"advanced_days": 0, "date": state.get("current_date"),
                                "ai_results": [], "events": [], "match_ready": None,
                                "rollover": None, "pending_events": len(self._pending_events),
                                "note": "no upcoming managed fixture"}
                    import datetime as _dt
                    gap = (_dt.date.fromisoformat(future[0])
                           - _dt.date.fromisoformat(state["current_date"])).days
                    target_days = max(1, min(gap, 400))
                else:
                    target_days = max(1, min(int(days), 400))
                ai_results: list[str] = []
                new_events: list[str] = []
                match_ready = None
                advanced = 0
                for _ in range(target_days):
                    step = helpers.career_step_day(state)
                    advanced += 1
                    ai_results.extend(step.get("ai_results", []))
                    for line in step.get("events", []):
                        new_events.append(line)
                        self._news.append({"date": step.get("date"), "kind": "news", "text": line})
                    if step.get("event"):
                        self._pending_events.append(step["event"])
                    if step.get("managed_fixtures"):
                        match_ready = step["managed_fixtures"][0]
                        break
                rollover = None
                try:
                    rollover = helpers.check_and_rollover_season(self._payload)
                except Exception:
                    rollover = None
                if advanced > 0 or rollover:
                    self._dirty = True
                return {
                    "advanced_days": advanced,
                    "date": self._state().get("current_date"),
                    "ai_results": ai_results[-20:],
                    "ai_results_count": len(ai_results),
                    "events": new_events,
                    "match_ready": _fixture_public(match_ready) if match_ready else None,
                    "rollover": rollover,
                    "pending_events": len(self._pending_events),
                }
        finally:
            self._advance_lock.release()

    def apply_event_choice(self, choice_index: int) -> dict:
        with self._lock:
            if self._payload is None:
                raise CareerNotActive("no active career")
            if not self._pending_events:
                raise CareerValidation("no pending career event")
            event = self._pending_events[0]
            outcome = mm.apply_career_event_choice(
                event, int(choice_index), self._state(), budget_holder=self._payload)
            self._pending_events.pop(0)
            if outcome:
                self._news.append({"date": self._state().get("current_date"),
                                   "kind": "event", "text": outcome})
            self._dirty = True
            return {"outcome": outcome, "remaining_events": len(self._pending_events)}
