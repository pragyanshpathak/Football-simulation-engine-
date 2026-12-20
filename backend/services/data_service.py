"""Read-only access to the real club/player database.

Wraps ``game_data.real_squads`` without mutating it: every response is
built from fresh dicts containing only public fields. No manager-career
global state is loaded or touched.
"""

from __future__ import annotations

from game_data.real_squads import real_squads


class LeagueNotFound(KeyError):
    pass


class ClubNotFound(KeyError):
    pass


class AmbiguousClub(KeyError):
    def __init__(self, club: str, leagues: list[str]):
        super().__init__(club)
        self.leagues = leagues


def list_leagues() -> list[dict]:
    """All leagues with their club counts, sorted by league name."""
    return [
        {"name": name, "club_count": len(clubs)}
        for name, clubs in sorted(real_squads.items())
    ]


def list_clubs(league: str) -> list[dict]:
    """Clubs in one league (404 semantics via LeagueNotFound)."""
    if league not in real_squads:
        raise LeagueNotFound(league)
    return [
        {"name": name, "squad_size": len(players)}
        for name, players in sorted(real_squads[league].items())
    ]


def _public_player(p: dict) -> dict:
    return {
        "name": p.get("name", "Unknown"),
        "position": p.get("position", "?"),
        "rating": p.get("rating"),
        "potential": p.get("potential"),
        "age": p.get("age"),
    }


def get_squad(club: str, league: str | None = None) -> dict:
    """One club's squad. Club names may repeat across leagues; without a
    league qualifier an ambiguous name raises AmbiguousClub."""
    if league is not None:
        if league not in real_squads:
            raise LeagueNotFound(league)
        if club not in real_squads[league]:
            raise ClubNotFound(club)
        found_league = league
    else:
        matches = [name for name, clubs in real_squads.items() if club in clubs]
        if not matches:
            raise ClubNotFound(club)
        if len(matches) > 1:
            raise AmbiguousClub(club, sorted(matches))
        found_league = matches[0]
    players = [_public_player(p) for p in real_squads[found_league][club]]
    return {"club": club, "league": found_league, "players": players}
