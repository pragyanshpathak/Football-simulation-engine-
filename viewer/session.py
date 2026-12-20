"""Live match session: runs a SpatialMatch in a background thread.

The spatial engine remains the single source of truth — this module
only steps it, snapshots its state for the browser viewer, and applies
pause/speed controls. No game logic lives here, and no alternative
movement or ball physics is calculated anywhere in the viewer.
"""

from __future__ import annotations

import random
import threading
import time

import manager_mode_career_3 as mm
from spatial_engine import DT, SpatialMatch

# Match-seconds simulated per real second at speed 1x. 1.0 is true
# real time: a 90-minute match takes 90 real minutes at 1x (~45 at 2x,
# ~22.5 at 4x). Tests/demo runs may pass a larger base_pace.
BASE_PACE = 1.0


def league_names() -> list[str]:
    return sorted(mm.real_squads.keys())


def team_names(league: str) -> list[str]:
    return sorted(mm.real_squads.get(league, {}).keys())


def _squad(league: str, name: str):
    """Resolve a squad by (league, club), falling back to any league."""
    clubs = mm.real_squads.get(league) or {}
    if name in clubs:
        return clubs[name]
    for lg in mm.real_squads.values():
        if name in lg:
            return lg[name]
    raise KeyError(f"unknown team: {league}/{name}")


class MatchSession:
    """One viewer match: background sim thread + thread-safe state view."""

    def __init__(self, duration_minutes: float = 90.0, base_pace: float = BASE_PACE):
        self.duration_minutes = float(duration_minutes)
        self.base_pace = float(base_pace)
        self._stop = threading.Event()
        self._paused = threading.Event()
        self._thread: threading.Thread | None = None
        self._match: SpatialMatch | None = None
        self._lock = threading.Lock()
        self.speed = 1.0
        self.feed: list[dict] = []
        self._feed_seq = 0
        self.scorers: list[str] = []
        self.params: dict | None = None
        self._ht_clock: float | None = None
        self._error: str | None = None

    # -- lifecycle ---------------------------------------------------------

    def start(self, home: str, away: str, home_form: str = "4-3-3",
              away_form: str = "4-3-3", seed: int | None = None,
              home_league: str = "Premier League",
              away_league: str = "Premier League") -> dict:
        self.stop()
        self._stop.clear()
        self._paused.clear()
        self._error = None
        self.speed = 1.0
        self.feed = []
        self._feed_seq = 0
        self.scorers = []
        self._ht_clock = None
        self.params = {"home": home, "away": away, "home_form": home_form,
                       "away_form": away_form, "seed": seed,
                       "home_league": home_league, "away_league": away_league}
        match = SpatialMatch(
            _squad(home_league, home), _squad(away_league, away),
            home, away, home_formation=home_form, away_formation=away_form,
            rng=random.Random(seed if seed is not None else random.randrange(1 << 30)),
            on_event=self._on_event, duration_minutes=self.duration_minutes)
        match._kickoff("home", delay=1.2)
        with self._lock:
            self._match = match
        self._thread = threading.Thread(target=self._loop, daemon=True,
                                        name="viewer-match")
        self._thread.start()
        return self.state_dict()

    def restart(self) -> dict:
        if not self.params:
            return self.state_dict()
        p = self.params
        return self.start(p["home"], p["away"], p["home_form"], p["away_form"],
                          seed=p.get("seed"), home_league=p["home_league"],
                          away_league=p["away_league"])

    def stop(self) -> None:
        self._stop.set()
        self._paused.clear()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=3)
        self._thread = None

    def _loop(self) -> None:
        match = self._match
        if match is None:
            return
        try:
            last = time.monotonic()
            acc = 0.0  # fractional tick debt carried between iterations
            while not self._stop.is_set() and not match.done:
                if self._paused.is_set():
                    acc = 0.0
                    last = time.monotonic()
                    time.sleep(0.02)
                    continue
                now = time.monotonic()
                elapsed = now - last
                last = now
                if elapsed > 0.25:  # drop backlog after a stall, no burst catch-up
                    elapsed = 0.25
                pace = self.base_pace * max(0.25, self.speed)
                acc += elapsed * pace / DT
                steps = int(acc)
                acc -= steps
                if steps > 100:
                    steps, acc = 100, 0.0
                for _ in range(steps):
                    if self._stop.is_set() or match.done:
                        break
                    match.step(DT)
                time.sleep(0.01)
        except Exception as exc:  # never take the server down with the match
            self._error = f"{type(exc).__name__}: {exc}"

    def _on_event(self, event) -> None:
        self._feed_seq += 1
        self.feed.append({"seq": self._feed_seq, "minute": str(event.minute),
                          "kind": event.kind, "team": event.team,
                          "text": event.text})
        if len(self.feed) > 400:
            del self.feed[:100]
        if event.kind == "goal":
            self.scorers.append(event.text)
        if event.kind == "halftime" and self._match is not None:
            self._ht_clock = self._match.minute

    # -- controls ------------------------------------------------------------

    def set_paused(self, paused: bool) -> None:
        if paused:
            self._paused.set()
        else:
            self._paused.clear()

    def toggle_paused(self) -> bool:
        if self._paused.is_set():
            self._paused.clear()
        else:
            self._paused.set()
        return self._paused.is_set()

    def set_speed(self, speed: float) -> None:
        if speed in (1, 2, 4):
            self.speed = float(speed)

    # -- state view ------------------------------------------------------------

    def state_dict(self) -> dict:
        with self._lock:
            match = self._match
        if match is None:
            return {"state": "idle", "players": [],
                    "ball": {"x": 52.5, "y": 34.0}, "ball_state": "restart",
                    "owner": None, "feed": [], "scorers": [], "params": self.params,
                    "home": None, "away": None, "home_goals": 0, "away_goals": 0,
                    "minute": 0.0, "clock": "0", "possession_side": None,
                    "stats": {"home": {}, "away": {}},
                    "possession": {"home": 50, "away": 50}, "momentum": 0.0,
                    "speed": self.speed, "paused": False, "error": self._error}
        snap = match.snapshot()
        players = []
        for side in ("home", "away"):
            for agent in match.teams[side].agents:
                number = (agent.player.get("number")
                          or agent.player.get("shirt_number")
                          or agent.idx + 1)
                players.append({
                    "side": side, "x": round(agent.pos[0], 2),
                    "y": round(agent.pos[1], 2),
                    "active": bool(agent.active), "slot": agent.slot,
                    "number": number, "name": agent.name,
                    "is_gk": agent.slot == "GK",
                })
        hs, as_ = match.teams["home"].stats, match.teams["away"].stats

        def side_stats(s: dict) -> dict:
            att = s.get("passes_att", 0)
            comp = s.get("passes_comp", 0)
            return {
                "shots": s.get("shots", 0), "on_target": s.get("on_target", 0),
                "xg": round(float(s.get("xg_post", s.get("xg", 0.0))), 2),
                "passes_att": att, "passes_comp": comp,
                "pass_pct": round(100 * comp / att) if att else 0,
                "corners": s.get("corners", 0), "fouls": s.get("fouls", 0),
                "saves": s.get("saves", 0),
                "yellows": s.get("yellow_cards", 0), "reds": s.get("red_cards", 0),
            }

        total_ticks = max(1, match.tick_count)
        home_poss = round(100 * hs.get("possession_ticks", 0) / total_ticks)
        if match.done or self._error:
            phase = "fulltime" if match.done else "error"
        elif self._paused.is_set():
            phase = "paused"
        elif (self._ht_clock is not None
                and match.minute - self._ht_clock < 1.0):
            phase = "half_time"
        else:
            phase = "playing"
        owner = None
        if match.owner is not None and match.ball_state == "owned":
            owner = {"side": match.owner.side, "idx": match.owner.idx}
        return {
            "state": phase,
            "params": self.params,
            "home": match.home_name, "away": match.away_name,
            "home_goals": match.teams["home"].goals,
            "away_goals": match.teams["away"].goals,
            "minute": round(match.minute, 1),
            "clock": match.minute_label(),
            "ball": {"x": round(snap["ball"][0], 2), "y": round(snap["ball"][1], 2)},
            "ball_state": match.ball_state,
            "owner": owner,
            "players": players,
            "possession_side": snap.get("possession_side"),
            "stats": {"home": side_stats(hs), "away": side_stats(as_)},
            "possession": {"home": home_poss, "away": 100 - home_poss},
            "momentum": round(match.momentum, 3),
            "speed": self.speed,
            "paused": self._paused.is_set(),
            "error": self._error,
            "feed": list(self.feed),
            "scorers": list(self.scorers),
        }
