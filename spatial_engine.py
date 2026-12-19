"""Spatial (tick-based) football match engine — Stage 1.

A genuine 2D simulation: 22 agents with continuous positions, a ball with
physics states (owned / pass / shot / loose / restart), utility-based
carrier decisions, attribute-driven passing/tackling/shooting duels, and
statistics accumulated from actual actions. Rendering is separate — the
engine only emits events and per-tick snapshots.

Compatibility: `simulate_match_spatial` returns the same
``DetailedMatchResult`` as the classic minute-based engine (including
``scorer_records``/``used_copies`` built from ``_source`` copies) and uses
the same decision-payload protocol. Player sub-attributes are derived
deterministically (name hash + position group + OVR) because the source
database carries only overall rating/age/potential.
"""

from __future__ import annotations

import dataclasses
import math
import random
import time
import zlib
from dataclasses import dataclass, field

from match_engine import (  # noqa: E402
    DetailedMatchResult,
    MatchEvent,
    bench_players,
    predict_match,
    resolve_starting_xi,
)
from game_data import player_attrs as _player_attrs
from tui.pitch_view import POSITIONS

PITCH_L = 105.0
PITCH_W = 68.0
GOAL_Y = 34.0
POST_HALF = 3.66
DT = 0.1  # match-seconds per tick (ball at 24 m/s moves 2.4m/tick)

_SLOT_GROUP = {"GK": "GK", "CB": "DEF", "LB": "DEF", "RB": "DEF",
               "CDM": "MID", "CM": "MID", "CAM": "MID", "LM": "MID", "RM": "MID",
               "ST": "FWD", "LW": "FWD", "RW": "FWD", "CF": "FWD"}


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def on_target_probability(aim_lo: float, aim_hi: float, sigma: float) -> float:
    """Analytic P(|aim + N(0,sigma)| <= POST_HALF) for aim ~ U(aim_lo, aim_hi).

    Closed form via erf (antiderivative of the normal CDF); pure
    function — consumes no RNG. Used for E-XG1 xg_post instrumentation
    only; gameplay decisions keep using the geometry xG.
    """
    c = POST_HALF
    if sigma <= 0:
        overlap = max(0.0, min(aim_hi, c) - aim_lo) if aim_lo < c else 0.0
        return _clamp(overlap / (aim_hi - aim_lo), 0.0, 1.0) if aim_hi > aim_lo else 0.0
    sqrt2 = math.sqrt(2.0)
    root_2pi = math.sqrt(2.0 * math.pi)

    def cdf(x):
        return 0.5 * (1.0 + math.erf(x / sqrt2))

    def antideriv(u):  # ∫Φ(u)du = uΦ(u) + φ(u)
        return u * cdf(u) + math.exp(-u * u / 2.0) / root_2pi

    term1 = sigma * (antideriv((c - aim_lo) / sigma) - antideriv((c - aim_hi) / sigma))
    term2 = sigma * (antideriv((-c - aim_lo) / sigma) - antideriv((-c - aim_hi) / sigma))
    return _clamp((term1 - term2) / (aim_hi - aim_lo), 0.0, 1.0)


def _derived_attrs(player: dict) -> dict:
    """Deterministic sub-attributes from name hash + position group + OVR."""
    rating = float(player.get("rating", 70) or 70)
    name = str(player.get("name", "Unknown"))
    group = _SLOT_GROUP.get(player.get("_slot") or player.get("position", "CM"), "MID")
    rng = random.Random(zlib.crc32(name.encode("utf-8")) & 0xFFFFFFFF)
    base = {
        # attr: (group base, OVR weight, spread)
        "pace": ({"GK": 42, "DEF": 68, "MID": 72, "FWD": 79}[group], 0.45, 8),
        "passing": ({"GK": 52, "DEF": 69, "MID": 79, "FWD": 65}[group], 0.55, 7),
        "vision": ({"GK": 45, "DEF": 66, "MID": 80, "FWD": 68}[group], 0.5, 8),
        "dribbling": ({"GK": 30, "DEF": 60, "MID": 74, "FWD": 77}[group], 0.5, 9),
        "finishing": ({"GK": 15, "DEF": 42, "MID": 62, "FWD": 81}[group], 0.55, 8),
        "technique": ({"GK": 45, "DEF": 66, "MID": 76, "FWD": 72}[group], 0.5, 7),
        "tackling": ({"GK": 25, "DEF": 81, "MID": 70, "FWD": 45}[group], 0.5, 7),
        "positioning": ({"GK": 72, "DEF": 76, "MID": 74, "FWD": 73}[group], 0.55, 6),
        "reactions": ({"GK": 80, "DEF": 72, "MID": 71, "FWD": 74}[group], 0.5, 7),
        "strength": ({"GK": 68, "DEF": 78, "MID": 70, "FWD": 72}[group], 0.4, 8),
        "composure": ({"GK": 70, "DEF": 70, "MID": 74, "FWD": 73}[group], 0.5, 7),
        "crossing": ({"GK": 25, "DEF": 63, "MID": 72, "FWD": 70}[group], 0.5, 9),
        "heading": ({"GK": 40, "DEF": 74, "MID": 62, "FWD": 73}[group], 0.45, 8),
    }
    attrs = {}
    for key, (gbase, weight, spread) in base.items():
        value = gbase + (rating - 75) * weight + rng.gauss(0, spread)
        attrs[key] = _clamp(value, 20.0, 97.0)
    age = float(player.get("age", 25) or 25)
    stamina = 88 - max(0.0, age - 27) * 2.2 - max(0.0, 19 - age) * 1.5 + rng.gauss(0, 5)
    attrs["stamina"] = _clamp(stamina, 45.0, 99.0)
    return attrs


def _derive_attrs(player: dict, team: str | None = None) -> dict:
    """Player attributes: authentic CSV values where available, with the
    deterministic derived set as fallback for any missing equivalent
    (youth products/regens have no source row)."""
    attrs = _derived_attrs(player)
    # Neutral defaults for authentic-only extras (overridden below).
    attrs.update({
        "aggression": 55.0, "intercepting": attrs["positioning"],
        "jumping": 60.0, "agility": attrs["pace"], "balance": 70.0,
        "curve": 65.0, "fk_accuracy": 55.0, "penalties": 65.0,
        "shot_power": attrs["finishing"], "long_shots": 60.0,
        "volleys": 60.0, "awareness": attrs["positioning"],
        "gk_diving": 40.0, "gk_handling": 45.0, "gk_kicking": 45.0,
        "gk_positioning": attrs["positioning"], "gk_reflexes": attrs["reactions"],
        "acceleration": attrs["pace"], "sprint_speed": attrs["pace"],
        "playstyles": [], "preferred_foot": "",
    })
    try:
        auth = _player_attrs.attrs_for(player, team)
    except Exception:
        auth = None
    if not auth:
        return attrs

    def num(col, fallback):
        value = auth.get(col)
        return float(value) if isinstance(value, (int, float)) and value is not None else fallback

    slot = player.get("_slot") or player.get("position", "CM")
    is_gk = slot == "GK"
    attrs["pace"] = num("movement_sprint_speed", attrs["pace"])
    attrs["acceleration"] = num("movement_acceleration", attrs["acceleration"])
    attrs["sprint_speed"] = attrs["pace"]
    attrs["passing"] = num("attacking_short_passing", attrs["passing"])
    attrs["technique"] = num("skill_ball_control", attrs["technique"])
    attrs["vision"] = num("mentality_vision", attrs["vision"])
    attrs["dribbling"] = num("skill_dribbling", attrs["dribbling"])
    attrs["finishing"] = num("attacking_finishing", attrs["finishing"])
    attrs["tackling"] = (2 * num("defending_standing_tackle", attrs["tackling"])
                         + num("defending_sliding_tackle", attrs["tackling"])) / 3.0
    attrs["positioning"] = (num("goalkeeping_positioning", attrs["positioning"]) if is_gk
                            else num("mentality_positioning", attrs["positioning"]))
    attrs["reactions"] = (num("goalkeeping_reflexes", attrs["reactions"]) if is_gk
                          else num("movement_reactions", attrs["reactions"]))
    attrs["strength"] = num("power_strength", attrs["strength"])
    attrs["composure"] = num("mentality_composure", attrs["composure"])
    attrs["crossing"] = num("attacking_crossing", attrs["crossing"])
    attrs["heading"] = num("attacking_heading_accuracy", attrs["heading"])
    attrs["stamina"] = num("power_stamina", attrs["stamina"])
    attrs["aggression"] = num("mentality_aggression", attrs["aggression"])
    attrs["intercepting"] = num("mentality_interceptions", attrs["intercepting"])
    attrs["jumping"] = num("power_jumping", attrs["jumping"])
    attrs["agility"] = num("movement_agility", attrs["agility"])
    attrs["balance"] = num("movement_balance", attrs["balance"])
    attrs["curve"] = num("skill_curve", attrs["curve"])
    attrs["fk_accuracy"] = num("skill_fk_accuracy", attrs["fk_accuracy"])
    attrs["penalties"] = num("mentality_penalties", attrs["penalties"])
    attrs["shot_power"] = num("power_shot_power", attrs["shot_power"])
    attrs["long_shots"] = num("power_long_shots", attrs["long_shots"])
    attrs["volleys"] = num("attacking_volleys", attrs["volleys"])
    attrs["awareness"] = num("defending_awareness", attrs["awareness"])
    attrs["gk_diving"] = num("goalkeeping_diving", attrs["gk_diving"])
    attrs["gk_handling"] = num("goalkeeping_handling", attrs["gk_handling"])
    attrs["gk_kicking"] = num("goalkeeping_kicking", attrs["gk_kicking"])
    attrs["gk_positioning"] = num("goalkeeping_positioning", attrs["gk_positioning"])
    attrs["gk_reflexes"] = num("goalkeeping_reflexes", attrs["gk_reflexes"])
    playstyles = auth.get("playstyles") or []
    attrs["playstyles"] = list(playstyles)
    attrs["preferred_foot"] = auth.get("preferred_foot") or ""
    # Playstyle traits nudge the relevant authentic attribute.
    styles = set(playstyles)
    if styles & {"Rapid", "Quick Step", "Quick Step+"}:
        attrs["pace"] += 3
    if "Precision Header" in styles:
        attrs["heading"] += 5
    if "Enforcer" in styles:
        attrs["aggression"] += 12
    if "Gamechanger" in styles:
        attrs["composure"] += 4
    if styles & {"Technical", "First Touch"}:
        attrs["technique"] += 2
        attrs["dribbling"] += 2
    for key in list(attrs):
        if isinstance(attrs[key], float):
            attrs[key] = _clamp(attrs[key], 5.0, 99.0)
    return attrs


def _assign_role(slot: str, attrs: dict) -> tuple[str, str]:
    """Default role + duty from slot and attributes (Stage 2)."""
    if slot == "GK":
        return ("sweeper_keeper", "support") if attrs.get("gk_kicking", 0) >= 68 \
            else ("goalkeeper", "defend")
    if slot == "CB":
        if attrs.get("passing", 0) >= 76:
            return "ball_playing_defender", "support"
        return "no_nonsense_cb", "defend"
    if slot in ("LB", "RB"):
        if attrs.get("crossing", 0) >= 74 or attrs.get("pace", 0) >= 82:
            return "wing_back", "attack"
        return "full_back", "support"
    if slot == "CDM":
        if attrs.get("vision", 0) >= 85 and attrs.get("passing", 0) >= 84:
            return "regista", "support"
        if attrs.get("tackling", 0) >= 84:
            return "ball_winning_midfielder", "defend"
        if attrs.get("long_shots", 0) >= 82:
            return "segundo_volante", "attack"
        return "anchor", "defend"
    if slot == "CM":
        if attrs.get("passing", 0) >= 86:
            return "deep_lying_playmaker", "support"
        if attrs.get("dribbling", 0) >= 82:
            return "mezzala", "attack"
        if attrs.get("stamina", 0) >= 85:
            return "box_to_box_midfielder", "support"
        return "central_midfielder", "support"
    if slot == "CAM":
        return "advanced_playmaker", "attack"
    if slot in ("LM", "RM", "LW", "RW"):
        foot = str(attrs.get("preferred_foot") or "")
        # Inverted winger: naturally plays off the opposite flank.
        inverted = (slot in ("LW", "LM") and foot == "Right") or \
            (slot in ("RW", "RM") and foot == "Left")
        if inverted or attrs.get("dribbling", 0) >= 86:
            return "inside_forward", "attack"
        return "winger", "attack"
    if slot in ("ST", "CF"):
        if attrs.get("passing", 0) >= 84 and attrs.get("finishing", 0) >= 82:
            return "false_nine", "attack"
        if attrs.get("strength", 0) >= 84 and attrs.get("heading", 0) >= 78:
            return "target_forward", "attack"
        if attrs.get("pace", 0) >= 80 and attrs.get("aggression", 0) >= 78:
            return "pressing_forward", "attack"
        if attrs.get("pace", 0) >= 82 and attrs.get("finishing", 0) >= 84:
            return "complete_forward", "attack"
        return "advanced_forward", "attack"
    return "central_midfielder", "support"


@dataclass
class TacticsConfig:
    mentality: float = 0.0      # -2 very defensive .. +2 very attacking
    tempo: float = 1.0          # 0.6 slow .. 1.6 fast
    directness: float = 1.0     # 0 short passing .. 2 direct
    width: float = 1.0          # <1 narrow .. >1 wide
    press: float = 1.0          # 0 low block .. 2 high press
    line: float = 0.0           # defensive line shift metres (+ higher)
    buildup: str = "short"      # short | mixed | long
    # Stage 2 extensions
    counter_press: float = 1.0  # 0 off .. 2 heavy counter-press
    transition: str = "balanced"  # balanced | counter | hold_shape
    focus_wing: str = "both"    # both | left | right | middle
    cross_freq: float = 1.0     # >1 cross more often
    shoot_bias: float = 1.0     # >1 shoot more readily
    force_side: str = "none"    # none | inside | outside (defensive funnel)
    tackle_aggro: float = 1.0   # >1 get stuck in (more fouls), <1 stay on feet
    mark_player_idx: int | None = None  # opposition instruction: man-mark XI index

    def copy(self) -> "TacticsConfig":
        return TacticsConfig(**self.to_dict())

    def to_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in dataclasses.fields(self)}

    @classmethod
    def from_dict(cls, data: dict | None) -> "TacticsConfig":
        if not data:
            return cls()
        allowed = {f.name for f in dataclasses.fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in allowed})


@dataclass
class Agent:
    player: dict                 # the XI/bench copy (carries _source)
    side: str                    # "home" | "away"
    slot: str
    idx: int                     # index within the team's XI order
    attrs: dict = field(default_factory=dict)
    base: tuple = (50.0, 34.0)   # home-space metres; mirrored for away at init
    pos: tuple = (50.0, 34.0)
    vel: tuple = (0.0, 0.0)
    target: tuple = (50.0, 34.0)
    active: bool = True
    stamina: float = 100.0
    minutes: float = 0.0
    entered_minute: float = 0.0
    yellows: int = 0
    tackle_cd: float = 0.0
    stumble: float = 0.0
    grace_until: float = 0.0    # no tackle in the first touch after receiving
    consec_dribbles: int = 0    # dribble windows in a row (pass after carrying)
    role: str = ""              # Stage 2 role (assigned by slot/attributes)
    duty: str = "support"       # defend | support | attack
    instructions: dict = field(default_factory=dict)  # individual instructions
    decide_in: float = 0.6
    dribble_target: tuple | None = None
    stats: dict = field(default_factory=lambda: {
        "goals": 0, "assists": 0, "shots": 0, "on_target": 0, "xg": 0.0,
        "passes_att": 0, "passes_comp": 0, "key_passes": 0, "chances_created": 0,
        "dribbles_att": 0, "dribbles_succ": 0, "tackles_att": 0, "tackles_won": 0,
        "interceptions": 0, "clearances": 0, "fouls": 0, "distance": 0.0,
        "saves": 0, "recoveries": 0,
    })

    @property
    def name(self) -> str:
        return self.player.get("name", "Unknown")

    @property
    def group(self) -> str:
        return _SLOT_GROUP.get(self.slot or self.player.get("position", "CM"), "MID")

    def eff(self, attr: str) -> float:
        """Effective attribute right now (stamina-scaled)."""
        value = float(self.attrs.get(attr, 65.0))
        stam_factor = 0.86 + 0.14 * _clamp(self.stamina, 0, 100) / 100.0
        return _clamp(value * stam_factor, 5.0, 99.0)


@dataclass
class TeamState:
    name: str
    formation: str
    agents: list = field(default_factory=list)   # 11 XI slots (subs replace in place)
    bench: list = field(default_factory=list)
    tactics: TacticsConfig = field(default_factory=TacticsConfig)
    goals: int = 0
    subs_used: int = 0
    widgets: list = field(default_factory=list)  # unused placeholder kept empty
    stats: dict = field(default_factory=lambda: {
        "shots": 0, "on_target": 0, "xg": 0.0, "possession_ticks": 0,
        "passes_att": 0, "passes_comp": 0, "key_passes": 0, "crosses": 0,
        "through_att": 0, "through_comp": 0, "through_int": 0,
        "tackles_won": 0, "interceptions": 0, "clearances": 0, "fouls": 0,
        "corners": 0, "saves": 0, "distance": 0.0,
        "yellow_cards": 0, "red_cards": 0, "subs": 0,
    })

    def on_pitch(self) -> list:
        return [a for a in self.agents if a.active]

    def gk(self):
        for a in self.agents:
            if a.slot == "GK" and a.active:
                return a
        return self.agents[0] if self.agents else None


def _base_metres(player: dict, formation: str, counter: dict, home: bool) -> tuple:
    slot = player.get("_slot") or player.get("position", "CM")
    coords = POSITIONS.get(formation, {}).get(slot) or [(40, 17)]
    idx = counter.get(slot, 0)
    counter[slot] = idx + 1
    cx, cy = coords[min(idx, len(coords) - 1)]
    # pitch_view coords: x 0..80 across, y 0..35 with GK deep (y=32).
    width_m = cx / 80.0 * PITCH_W
    length_m = (35 - cy) / 35.0 * PITCH_L   # metres from own goal
    if home:
        return (length_m, width_m)
    return (PITCH_L - length_m, PITCH_W - width_m)


class SpatialMatch:
    """One tick-based match. Renderer-independent; step it or run it."""

    def __init__(self, home_players, away_players, home_name="Home", away_name="Away",
                 home_formation="4-3-3", away_formation="4-3-3",
                 home_tactics: TacticsConfig | None = None,
                 away_tactics: TacticsConfig | None = None,
                 managed_team=None, choice_callback=None, decision_templates=None,
                 rng: random.Random | None = None, on_event=None,
                 duration_minutes: float = 90.0):
        self.rng = rng or random.Random()
        self.on_event = on_event
        self.choice_callback = choice_callback
        self.decision_templates = decision_templates or {}
        self.managed_team = managed_team or home_name
        self.managed_side = "away" if self.managed_team == away_name else "home"
        self.home_name, self.away_name = home_name, away_name
        self.duration = float(duration_minutes)
        self.stop1 = self.rng.randint(1, 3)
        self.stop2 = self.rng.randint(2, 5)
        self.total_minutes = self.duration + self.stop1 + self.stop2
        if duration_minutes != 90.0:  # short test matches: no stoppage mass
            self.total_minutes = float(duration_minutes)

        self.teams: dict[str, TeamState] = {}
        for side, players, name, formation, tactics in (
                ("home", home_players, home_name, home_formation, home_tactics),
                ("away", away_players, away_name, away_formation, away_tactics)):
            xi = resolve_starting_xi(players, formation)
            bench = bench_players(players, xi)
            team = TeamState(name=name, formation=formation,
                             tactics=(tactics.copy() if tactics else TacticsConfig()))
            counter: dict[str, int] = {}
            for i, p in enumerate(xi):
                slot = p.get("_slot") or p.get("position", "CM")
                base = _base_metres(p, formation, counter, side == "home")
                agent = Agent(player=p, side=side, slot=slot, idx=i,
                              attrs=_derive_attrs(p, team=name), base=base, pos=base, target=base)
                agent.role, agent.duty = _assign_role(slot, agent.attrs)
                team.agents.append(agent)
            for p in bench:
                slot = p.get("_slot") or p.get("position", "CM")
                base = _base_metres(p, formation, counter, side == "home")
                team.bench.append(Agent(player=p, side=side, slot=slot or "CM", idx=-1,
                                        attrs=_derive_attrs(p, team=name), base=base, pos=base,
                                        target=base, active=False))
            self.teams[side] = team

        self.events: list[MatchEvent] = []
        self.scorer_records: list = []
        self.used_copies: list = [a.player for t in self.teams.values() for a in t.agents]
        self.momentum = 0.0
        self.quality_adj = 0.0     # managed-team decision adj (decays)
        self.keeper_adj = 0.0
        self.tick_count = 0
        self.clock_sec = 0.0
        self.done = False
        self.half = 1
        self._ht_done = False
        self._first_kickoff_side = "home"
        # Ball state machine.
        self.ball_pos = (PITCH_L / 2, GOAL_Y)
        self._ball_prev = self.ball_pos
        self.ball_vel = (0.0, 0.0)
        self.ball_state = "restart"     # owned | pass | shot | loose | restart
        self.owner: Agent | None = None
        self.pass_info: dict | None = None
        self.shot_info: dict | None = None
        self.possession_side = "home"
        self.last_touch_side = "home"
        self.last_passer: Agent | None = None
        self.assist_candidate: Agent | None = None
        self.last_shooter: Agent | None = None
        self.last_shot_t: float = -99.0
        # Shot-source telemetry (behaviour-neutral instrumentation).
        self.shot_telemetry: list = []
        self.reception_telemetry: list = []
        self._pending_reception: dict = {}
        self._possession_seq: int = 0
        self.loose_episodes: list = []
        self._loose_episode: dict | None = None
        self._receipt_info: dict = {}
        self._pending_shot_source = None  # (source, expiry_clock) or None
        self._corner_until: float = -99.0
        self.restart_timer = 1.2
        self.restart_kind = "kickoff"
        self.corner_attack_side = None
        self._decision_minutes = set()
        if self.decision_templates:
            hi = max(10, int(self.duration) - 4)
            self._decision_minutes = set(self.rng.sample(range(6, hi), k=self.rng.randint(2, 3)))
        self._fired_decisions: set[int] = set()
        self._sub_windows = {50, 60, 70, 80, 85}
        self._fired_sub_windows: set[int] = set()
        self._last_situational_min = -10
        self._counter_until: dict[str, float] = {"home": -99.0, "away": -99.0}

    # -- helpers ----------------------------------------------------------------

    @property
    def minute(self) -> float:
        return self.clock_sec / 60.0

    def minute_label(self) -> str:
        m = self.minute
        base = int(m)
        if self.half == 1 and base >= 45:
            return f"45+{min(self.stop1, base - 44)}"
        if self.half == 2 and base >= 90 and self.duration >= 90:
            return f"90+{min(self.stop2, base - 89)}"
        return str(base)

    def team(self, side: str) -> TeamState:
        return self.teams[side]

    def other(self, side: str) -> str:
        return "away" if side == "home" else "home"

    def attack_dir(self, side: str) -> float:
        return 1.0 if side == "home" else -1.0

    def goal_point(self, side: str):
        """Goal the side attacks."""
        return (PITCH_L, GOAL_Y) if side == "home" else (0.0, GOAL_Y)

    def progress(self, side: str, x: float) -> float:
        """Metres from own goal toward the opponent goal."""
        return x if side == "home" else PITCH_L - x

    def emit(self, kind, team_name, text, minute_label=None):
        home, away = self.teams["home"], self.teams["away"]
        total_ticks = max(1, self.tick_count)
        home_poss_min = home.stats["possession_ticks"] * DT / 60.0
        away_poss_min = total_ticks * DT / 60.0 - home_poss_min
        if away_poss_min < 0:
            away_poss_min = 0.0
        event = MatchEvent(minute=minute_label or self.minute_label(), kind=kind,
                           team=team_name, text=text, data={
                               "momentum": self.momentum,
                               "home_goals": home.goals, "away_goals": away.goals,
                               "home_xg": round(home.stats["xg"], 2),
                               "away_xg": round(away.stats["xg"], 2),
                               "home_possession_minutes": home_poss_min,
                               "away_possession_minutes": away_poss_min,
                           })
        self.events.append(event)
        if self.on_event is not None:
            try:
                self.on_event(event)
            except Exception:
                pass
        return event

    def _bump_momentum(self, delta):
        self.momentum = _clamp(self.momentum + delta, -1.0, 1.0)

    def _nearest_opponent(self, agent: Agent, point=None):
        px, py = point if point is not None else agent.pos
        best, best_d = None, 1e9
        for opp in self.teams[self.other(agent.side)].on_pitch():
            d = math.hypot(opp.pos[0] - px, opp.pos[1] - py)
            if d < best_d:
                best, best_d = opp, d
        return best, best_d

    def _nearest_teammate(self, agent: Agent, point=None):
        px, py = point if point is not None else agent.pos
        best, best_d = None, 1e9
        for mate in self.teams[agent.side].on_pitch():
            if mate is agent:
                continue
            d = math.hypot(mate.pos[0] - px, mate.pos[1] - py)
            if d < best_d:
                best, best_d = mate, d
        return best, best_d

    def _dist_to_goal(self, side: str, pos) -> float:
        gx, gy = self.goal_point(side)
        return math.hypot(gx - pos[0], gy - pos[1])

    def _note_receipt(self, agent: Agent, kind: str, cutback: bool = False,
                      loose_origin=None) -> None:
        """Record how an agent acquired the ball (telemetry only)."""
        self._receipt_info[id(agent)] = (kind, self.clock_sec, bool(cutback), loose_origin)

    def _classify_shot_source(self, shooter: Agent, header: bool, penalty: bool) -> str:
        """Classify a shot's preceding action. Pure: no RNG, no mutation."""
        if penalty:
            return "set_piece"
        pending = self._pending_shot_source
        if pending is not None and self.clock_sec <= pending[1]:
            return pending[0]
        if header:
            return "cross"
        rec = self._receipt_info.get(id(shooter))
        if rec is None:
            return "other"
        kind, when, cutback = rec[0], rec[1], rec[2]
        if self.clock_sec - when > 4.0:
            return "carry"  # held/dribbled the ball himself before shooting
        if kind == "through":
            return "through"
        if cutback:
            return "cutback"
        if kind == "ground":
            return "ground"
        if kind == "loose":
            return "rebound"
        if kind in ("interception", "tackle"):
            return "carry"
        return "other"

    def _resolve_reception(self, agent: Agent, action: str) -> None:
        rec = self._pending_reception.pop(id(agent), None)
        if rec is not None:
            rec["next_action"] = action
            rec["action_dt"] = round(self.clock_sec - rec["clock"], 2)

    def _note_possession_side(self, side: str) -> None:
        """Telemetry: track possession segments incl. restart setters."""
        if side != self.possession_side:
            self._possession_seq += 1
        self.possession_side = side

    def _set_owned(self, agent: Agent, decide_delay=None):
        if agent.side != self.possession_side:
            self._counter_until[agent.side] = self.clock_sec + 6.0
            self._possession_seq += 1
        if self.owner is not None and self.owner is not agent:
            self._resolve_reception(self.owner, "turnover")
        self.owner = agent
        self.ball_state = "owned"
        self.pass_info = None
        self.shot_info = None
        self.possession_side = agent.side
        self.last_touch_side = agent.side
        agent.dribble_target = None
        tempo = self.teams[agent.side].tactics.tempo
        agent.grace_until = self.clock_sec + 0.35
        agent.consec_dribbles = 0
        if decide_delay is None:
            opp, od = self._nearest_opponent(agent)
            decide_delay = 2.2 if od < 2.5 else 6.0
            decide_delay /= max(0.6, tempo)
        agent.decide_in = max(0.25, decide_delay)

    # -- main loop ------------------------------------------------------------------

    def step(self, dt: float = DT) -> dict:
        if self.done:
            return self.snapshot()
        self.tick_count += 1
        self.clock_sec += dt
        label = self.minute_label()
        minute_int = int(self.minute)

        # Half-time transition.
        ht_min = 45 + self.stop1 if self.duration >= 90 else self.duration / 2
        if not self._ht_done and self.minute >= ht_min:
            self._ht_done = True
            self.half = 2
            home, away = self.teams["home"], self.teams["away"]
            self.emit("halftime", None,
                      f"⏸️ Half-time: {self.home_name} {home.goals}–{away.goals} {self.away_name}")
            for team in self.teams.values():
                for a in team.agents:
                    a.stamina = _clamp(a.stamina + 10, 0, 100)
            self._kickoff(self.other(self._first_kickoff_side))
        elif self.minute >= self.total_minutes:
            self._fulltime()
            return self.snapshot()

        # Decisions & coach events.
        if minute_int in self._decision_minutes and minute_int not in self._fired_decisions:
            self._fired_decisions.add(minute_int)
            self._run_decision(label)
        if minute_int in self._sub_windows and minute_int not in self._fired_sub_windows:
            self._fired_sub_windows.add(minute_int)
            for side in ("home", "away"):
                self._maybe_substitute(side, label, tactical=True)
        if minute_int - self._last_situational_min >= 5:
            self._last_situational_min = minute_int
            self._situational()

        # Restart countdown freezes open play actions (players still move).
        restarting = False
        if self.ball_state == "restart":
            self.restart_timer -= dt
            restarting = self.restart_timer > 0
            if not restarting and self.owner is not None:
                self._note_receipt(self.owner, "restart")
                self._set_owned(self.owner, decide_delay=0.5)

        self._update_targets()
        self._move_agents(dt)
        self._separate()
        self._update_ball(dt, restarting)
        self._defensive_actions(dt, restarting)
        self._carrier_decisions(dt, restarting)
        self._update_stamina(dt)

        # Possession accounting.
        self.teams[self.possession_side].stats["possession_ticks"] += 1
        self.momentum *= 0.998
        self.quality_adj *= 0.999
        self.keeper_adj *= 0.999
        return self.snapshot()

    def snapshot(self) -> dict:
        players = []
        for side in ("home", "away"):
            for a in self.teams[side].agents:
                players.append({"side": side, "x": a.pos[0], "y": a.pos[1],
                                "active": bool(a.active)})
        return {"minute": float(self.minute), "ball": self.ball_pos,
                "players": players, "possession_side": self.possession_side}

    # -- movement -------------------------------------------------------------------

    def _update_targets(self) -> None:
        ball = self.ball_pos
        for side in ("home", "away"):
            team = self.teams[side]
            tac = team.tactics
            has_ball = self.possession_side == side
            attack = self.attack_dir(side)
            len_factor = 0.18 if has_ball else 0.12
            len_shift = (ball[0] - PITCH_L / 2) * len_factor
            # Defensive line adjustment moves the block toward own goal /
            # up the pitch in absolute terms.
            line_shift = -attack * tac.line * 0.6 if not has_ball else 0.0
            press_targets = {}
            pressing_ids: set[int] = set()
            if not has_ball and self.owner is not None and self.ball_state != "restart":
                carrier = self.owner
                def _press_key(a):
                    pri = 0 if a.instructions.get("press_more") else \
                        1 if a.role == "pressing_forward" else 2
                    return (pri, math.hypot(a.pos[0] - carrier.pos[0],
                                            a.pos[1] - carrier.pos[1]))
                pressers = sorted(
                    (a for a in team.on_pitch() if a.slot != "GK"
                     and not a.instructions.get("press_less")),
                    key=_press_key)
                eff_press = tac.press * (0.6 + 0.4 * tac.counter_press)
                n_press = 1 if eff_press < 0.8 else 2 if eff_press < 1.5 else 3
                if self.clock_sec < self._counter_until.get(side, -99.0) \
                        and tac.counter_press >= 1.0:
                    n_press = max(n_press, 2 if tac.counter_press < 1.5 else 3)
                own_gx, own_gy = self.goal_point(self.other(side))
                # Only the first (chasing) presser gets the recovery sprint;
                # lane holders must not also sprint into the carrier.
                pressing_ids = {id(pressers[0])} if pressers and n_press > 0 else set()
                for pi, a in enumerate(pressers[:n_press]):
                    if pi == 0:
                        lead_y = carrier.pos[1] + carrier.vel[1] * 0.7
                        side_sign = 1.0 if carrier.pos[1] > PITCH_W / 2 else -1.0
                        if tac.force_side == "outside":
                            lead_y += 2.0 * side_sign  # funnel toward touchline
                        elif tac.force_side == "inside":
                            lead_y -= 2.0 * side_sign  # funnel toward centre
                        press_targets[id(a)] = (carrier.pos[0] + carrier.vel[0] * 0.7,
                                                lead_y)
                    else:
                        # Second presser holds a goalside lane point ~6m in
                        # front of the carrier (toward goal, with a small
                        # lead on carrier velocity) instead of chasing the
                        # same point as the first or a goal-centre point
                        # that abandons a wide carrier's lane. It holds at
                        # normal speed (no recovery sprint, see _pressing).
                        dx = own_gx - carrier.pos[0]
                        dy = own_gy - carrier.pos[1]
                        dd = math.hypot(dx, dy) or 1.0
                        lane_x = carrier.pos[0] + dx / dd * 6.0 + carrier.vel[0] * 0.3
                        lane_y = carrier.pos[1] + dy / dd * 6.0 + carrier.vel[1] * 0.3
                        press_targets[id(a)] = (
                            _clamp(lane_x, 1.5, PITCH_L - 1.5),
                            _clamp(lane_y, 1.5, PITCH_W - 1.5))
            # Centre-backs mark the nearest forwards goalside when defending.
            cb_marks = {}
            if not has_ball:
                forwards = [a for a in self.teams[self.other(side)].on_pitch()
                            if a.group == "FWD"]
                gx, gy = self.goal_point(self.other(side))
                for cb in [a for a in team.on_pitch() if a.slot in ("CB",)]:
                    if forwards:
                        target_f = min(forwards, key=lambda f: math.hypot(
                            f.pos[0] - cb.pos[0], f.pos[1] - cb.pos[1]))
                        # Only goalside-mark forwards actually in the danger
                        # zone; otherwise hold the zonal line.
                        if math.hypot(target_f.pos[0] - gx, target_f.pos[1] - gy) < 44:
                            cb_marks[id(cb)] = (
                                target_f.pos[0] + (gx - target_f.pos[0]) * 0.18,
                                target_f.pos[1] + (gy - target_f.pos[1]) * 0.18)
            # Zonal goalside marking: defenders pick up the nearest advanced
            # opponent in their channel when the ball is on the other team.
            marks = {}
            if not has_ball and self.ball_state != "restart":
                opp_side = self.other(side)
                own_gx, own_gy = self.goal_point(opp_side)
                assigned: set[int] = set()
                # Priority assignments first: team opposition instruction
                # (mark_player_idx) and individual mark_specific instructions.
                priorities: list[tuple] = []
                if tac.mark_player_idx is not None:
                    tgt = next((o for o in self.teams[opp_side].on_pitch()
                                if o.idx == tac.mark_player_idx), None)
                    pool = [d for d in team.on_pitch() if d.slot != "GK"]
                    if tgt is not None and pool:
                        d0 = min(pool, key=lambda d: (0 if d.group == tgt.group else 1,
                                                      math.hypot(d.pos[0] - tgt.pos[0],
                                                               d.pos[1] - tgt.pos[1])))
                        priorities.append((d0, tgt))
                for d in team.on_pitch():
                    ms = d.instructions.get("mark_specific")
                    if ms is None:
                        continue
                    tgt = next((o for o in self.teams[opp_side].on_pitch()
                                if o.idx == int(ms)), None)
                    if tgt is not None:
                        priorities.append((d, tgt))
                used_defenders: set[int] = set()
                for d0, tgt in priorities:
                    if id(d0) in used_defenders or id(tgt) in assigned:
                        continue
                    used_defenders.add(id(d0))
                    assigned.add(id(tgt))
                    marks[id(d0)] = (tgt.pos[0] + (own_gx - tgt.pos[0]) * 0.14,
                                     tgt.pos[1] + (own_gy - tgt.pos[1]) * 0.14)
                defenders = sorted((a for a in team.on_pitch() if a.slot != "GK"
                                    and id(a) not in used_defenders),
                                   key=lambda a: self.progress(side, a.base[0]))
                for d in defenders:
                    cands = [o for o in self.teams[opp_side].on_pitch()
                             if id(o) not in assigned and o.slot != "GK"
                             and abs(o.pos[1] - d.pos[1]) < 16
                             and math.hypot(o.pos[0] - own_gx, o.pos[1] - own_gy) < 48]
                    if not cands:
                        continue
                    target_o = min(cands, key=lambda o: math.hypot(
                        o.pos[0] - d.pos[0], o.pos[1] - d.pos[1]))
                    assigned.add(id(target_o))
                    marks[id(d)] = (target_o.pos[0] + (own_gx - target_o.pos[0]) * 0.14,
                                    target_o.pos[1] + (own_gy - target_o.pos[1]) * 0.14)
            # E-LINE4 defensive-line floor reference (Option C): median
            # progress of the deepest DEF subgroup's zonal targets.
            # Pure function of bases/ball/tactics, computed before any
            # marking target is applied; no circular dependency.
            line_ref = None
            if not has_ball:
                def_agents = [a for a in team.on_pitch() if a.group == "DEF"]
                if def_agents:
                    min_base_prog = min(self.progress(side, a.base[0]) for a in def_agents)
                    deep_progs = []
                    for a in def_agents:
                        if self.progress(side, a.base[0]) > min_base_prog + 3.0:
                            continue
                        push_def = -3.5 + tac.mentality * 1.2
                        if a.duty == "attack":
                            push_def += 1.0
                        tx_ref = a.base[0] + len_shift + line_shift + attack * push_def
                        if a.instructions.get("hold_position"):
                            tx_ref = a.base[0]
                        if a.instructions.get("get_further_forward"):
                            tx_ref += attack * 4.0
                        deep_progs.append(self.progress(side, _clamp(tx_ref, 1.5, PITCH_L - 1.5)))
                    if deep_progs:
                        deep_progs.sort()
                        _nn = len(deep_progs)
                        line_ref = deep_progs[_nn // 2] if _nn % 2 else \
                            (deep_progs[_nn // 2 - 1] + deep_progs[_nn // 2]) / 2

            def _floored_mark(pt):
                if line_ref is None:
                    return pt
                p = self.progress(side, pt[0])
                if p >= line_ref - 6.0:
                    return pt
                p = line_ref - 6.0
                return (p if side == "home" else PITCH_L - p, pt[1])

            for a in team.on_pitch():
                a._pressing = id(a) in pressing_ids
                if a.slot == "GK":
                    a.target = self._gk_target(a)
                    continue
                if self.ball_state == "owned" and self.owner is a:
                    continue  # dribble target set by decision logic
                if self.ball_state == "pass" and self.pass_info is not None \
                        and self.pass_info.get("receiver") is a:
                    a.target = self._intercept_point(a)
                    continue
                if self.ball_state == "loose":
                    mates = team.on_pitch()
                    nearest = min(mates, key=lambda m: math.hypot(
                        m.pos[0] - ball[0], m.pos[1] - ball[1]))
                    second = sorted(mates, key=lambda m: math.hypot(
                        m.pos[0] - ball[0], m.pos[1] - ball[1]))[1] if len(mates) > 1 else nearest
                    if a is nearest or a is second:
                        a.target = ball
                        continue
                if id(a) in press_targets:
                    a.target = press_targets[id(a)]
                    continue
                if id(a) in cb_marks and self.ball_state != "restart":
                    a.target = _floored_mark(cb_marks[id(a)])
                    continue
                if id(a) in marks:
                    a.target = _floored_mark(marks[id(a)])
                    continue
                bx, by = a.base
                group = a.group
                prog_push = 0.0
                if has_ball:
                    prog_push = {"FWD": 5.0, "MID": 2.5, "DEF": 1.0}[group] \
                        + tac.mentality * 1.6 + (tac.tempo - 1.0) * 2.0
                    if group == "DEF" and a.slot in ("LB", "RB"):
                        # Full-back overlap when the ball is on their side.
                        their_side_y = by > PITCH_W / 2
                        ball_side_y = ball[1] > PITCH_W / 2
                        if their_side_y == ball_side_y:
                            prog_push += 4.5
                    if group == "FWD" and a.slot in ("LW", "RW"):
                        # Wingers stretch: drift wider when in possession.
                        prog_push += 1.5
                else:
                    prog_push = {"FWD": -2.0, "MID": -4.0, "DEF": -3.5}[group] \
                        + tac.mentality * 1.2
                    if a.slot == "CDM":
                        prog_push -= 2.0  # anchor in front of the defence
                # Role/duty/transition shaping on top of the base push.
                if has_ball:
                    prog_push += {"attack": 2.0, "defend": -2.0}.get(a.duty, 0.0)
                    if a.role in ("target_forward", "ball_playing_defender"):
                        prog_push += 1.0
                    if tac.transition == "counter" and group in ("MID", "FWD"):
                        prog_push += 0.7
                    if tac.transition == "hold_shape":
                        prog_push -= 1.0
                else:
                    if a.duty == "attack":
                        prog_push += 1.0
                    if a.role == "anchor":
                        prog_push -= 1.0
                # Defending teams tuck toward the ball side (full-backs do
                # not stay pinned wide while the ball is central).
                wide_factor = 0.10 if has_ball else 0.22
                wide_push = (ball[1] - PITCH_W / 2) * wide_factor * tac.width
                tx = bx + len_shift + line_shift + attack * prog_push
                ty = by + wide_push
                if group in ("FWD",) and has_ball:
                    ty = by + wide_push * 1.4  # forwards stay wide / split
                if has_ball and a.role == "false_nine" and group == "FWD":
                    tx -= attack * 9.0  # drops between the lines to combine
                ins = a.instructions
                if ins.get("hold_position"):
                    tx, ty = bx, by
                if ins:
                    if ins.get("stay_wider"):
                        ty += 3.5 if by > PITCH_W / 2 else -3.5
                    if ins.get("sit_narrower"):
                        ty = PITCH_W / 2 + (ty - PITCH_W / 2) * 0.6
                    if ins.get("get_further_forward"):
                        tx += attack * 4.0
                    if ins.get("roam"):
                        tx += 2.2 * math.sin(self._t * 0.6 + a.idx * 1.7)
                        ty += 2.2 * math.cos(self._t * 0.5 + a.idx * 1.3)
                a.target = (_clamp(tx, 1.5, PITCH_L - 1.5), _clamp(ty, 1.5, PITCH_W - 1.5))
            # Corner routine shapes override while a corner restart runs.
            if self.ball_state == "restart" and self.restart_kind == "corner" \
                    and self.corner_attack_side == side:
                self._corner_targets(side)

    def _gk_target(self, gk: Agent):
        gx, gy = self.goal_point(self.other(gk.side))
        bx, by = self.ball_pos
        dist = math.hypot(bx - gx, by - gy)
        depth = _clamp(2.0 + dist * 0.08, 2.0, 7.0)
        if gk.role == "sweeper_keeper":
            depth += 2.0  # sweeper steps out to claim through balls
        if self.ball_state == "owned" and self.owner is gk:
            return (gx - self.attack_dir(gk.side) * 3.0, gy)
        # Point on the ball->goal-centre line, depth metres in front of goal.
        if dist < 0.001:
            return (gx, gy)
        ux, uy = (bx - gx) / dist, (by - gy) / dist
        return (gx + ux * depth, gy + uy * depth)

    def _intercept_point(self, agent: Agent):
        if not self.pass_info:
            return agent.pos
        tx, ty = self.pass_info["target"]
        # Lead the receiver slightly toward the ball's travel line.
        bx, by = self.ball_pos
        dx, dy = tx - bx, ty - by
        d = math.hypot(dx, dy) or 1.0
        lead = min(4.0, d * 0.3)
        return (_clamp(bx + dx / d * (d - lead) + (agent.pos[0] - tx) * 0.2, 1, PITCH_L - 1),
                _clamp(by + dy / d * (d - lead) + (agent.pos[1] - ty) * 0.2, 1, PITCH_W - 1))

    def _corner_targets(self, attack_side: str):
        team = self.teams[attack_side]
        defending = self.teams[self.other(attack_side)]
        gx, gy = self.goal_point(attack_side)
        attack_dir = self.attack_dir(attack_side)
        box_cx = gx - attack_dir * 6.0
        zones = [(box_cx, gy - 5), (box_cx, gy + 5), (box_cx - attack_dir * 2, gy),
                 (box_cx + attack_dir * 3, gy - 2), (box_cx + attack_dir * 3, gy + 2),
                 (box_cx - attack_dir * 7, gy)]
        attackers = [a for a in team.on_pitch() if a.slot != "GK"]
        attackers.sort(key=lambda a: -float(a.attrs.get("heading", 60)))
        for a, (zx, zy) in zip(attackers, zones):
            a.target = (_clamp(zx, 1.5, PITCH_L - 1.5), _clamp(zy, 1.5, PITCH_W - 1.5))
        for d in defending.on_pitch():
            if d.slot == "GK":
                continue
            nearest = min(attackers, key=lambda a: math.hypot(
                a.pos[0] - d.pos[0], a.pos[1] - d.pos[1]), default=None)
            if nearest is not None:
                d.target = (nearest.pos[0] - attack_dir * 1.0, nearest.pos[1])

    def _move_agents(self, dt: float) -> None:
        for side in ("home", "away"):
            team = self.teams[side]
            for a in team.on_pitch():
                if self.ball_state == "owned" and self.owner is a and a.dribble_target:
                    tx, ty = a.dribble_target
                else:
                    tx, ty = a.target
                dx, dy = tx - a.pos[0], ty - a.pos[1]
                dist = math.hypot(dx, dy)
                # Desired speed: arrive behaviour scaled by distance & pace.
                pace = a.eff("pace")
                top = 2.6 + pace * 0.035
                if dist > 18:
                    top *= 1.2  # sprint to a distant target
                pressing = getattr(a, "_pressing", False)
                if pressing:
                    # Recovery sprint: pressers close at full pace and
                    # brake later than zonal arrive movement, so a fast
                    # carrier cannot simply outrun the chase geometry.
                    top *= 1.25
                stam = 0.78 + 0.22 * _clamp(a.stamina, 0, 100) / 100.0
                desired = top * stam * _clamp(dist / (6.5 if pressing else 9.0), 0.12, 1.0)
                if a.stumble > 0:
                    desired *= 0.45
                if dist > 0.05:
                    dvx, dvy = dx / dist * desired, dy / dist * desired
                else:
                    dvx, dvy = 0.0, 0.0
                k = min(1.0, dt * 3.2)
                vx = a.vel[0] + (dvx - a.vel[0]) * k
                vy = a.vel[1] + (dvy - a.vel[1]) * k
                a.vel = (vx, vy)
                a.pos = (_clamp(a.pos[0] + vx * dt, 0.6, PITCH_L - 0.6),
                         _clamp(a.pos[1] + vy * dt, 0.6, PITCH_W - 0.6))
                speed = math.hypot(vx, vy)
                a.stats["distance"] += speed * dt
                team.stats["distance"] += speed * dt
                a.minutes += dt / 60.0
                if a.tackle_cd > 0:
                    a.tackle_cd -= dt
                if a.stumble > 0:
                    a.stumble -= dt

    def _separate(self) -> None:
        agents = [a for side in ("home", "away") for a in self.teams[side].on_pitch()]
        for i, a in enumerate(agents):
            for b in agents[i + 1:]:
                dx = b.pos[0] - a.pos[0]
                dy = b.pos[1] - a.pos[1]
                d2 = dx * dx + dy * dy
                if 0.0001 < d2 < 1.69:  # < 1.3m apart
                    d = math.sqrt(d2)
                    push = (1.3 - d) * 0.35
                    ux, uy = dx / d, dy / d
                    a.pos = (_clamp(a.pos[0] - ux * push, 0.6, PITCH_L - 0.6),
                             _clamp(a.pos[1] - uy * push, 0.6, PITCH_W - 0.6))
                    b.pos = (_clamp(b.pos[0] + ux * push, 0.6, PITCH_L - 0.6),
                             _clamp(b.pos[1] + uy * push, 0.6, PITCH_W - 0.6))

    def _update_stamina(self, dt: float) -> None:
        for side in ("home", "away"):
            team = self.teams[side]
            for a in team.on_pitch():
                speed = math.hypot(*a.vel)
                # Per-second drain: a jogger loses ~35-50 over 90 minutes,
                # constant sprinters/pressers far more.
                drain_per_sec = 0.0035 + speed * 0.0020
                if self.possession_side != side and self.ball_state == "owned" and speed > 4:
                    drain_per_sec += team.tactics.press * 0.0012
                if a.role == "box_to_box_midfielder":
                    drain_per_sec *= 0.85  # engine-like tolerance for repeat efforts
                base = float(a.attrs.get("stamina", 85))
                drain_per_sec *= 90.0 / max(50.0, base)
                a.stamina = _clamp(a.stamina - drain_per_sec * dt, 25.0, 100.0)

    # -- ball -----------------------------------------------------------------------

    def _update_ball(self, dt: float, restarting: bool) -> None:
        self._ball_prev = self.ball_pos
        if self.ball_state == "owned" and self.owner is not None:
            a = self.owner
            vx, vy = a.vel
            spd = math.hypot(vx, vy)
            attack = self.attack_dir(a.side)
            if spd > 0.4:
                ox, oy = vx / spd, vy / spd
            else:
                ox, oy = attack, 0.0
            self.ball_pos = (a.pos[0] + ox * 0.7, a.pos[1] + oy * 0.7)
            self.ball_vel = a.vel
        elif self.ball_state == "pass" and self.pass_info is not None:
            info = self.pass_info
            tx, ty = info["target"]
            if info.get("receiver") is not None and info.get("kind") == "cross":
                r = info["receiver"]
                lead = math.hypot(tx - self.ball_pos[0], ty - self.ball_pos[1]) / info["speed"]
                tx = _clamp(r.pos[0] + r.vel[0] * lead * 0.7, 0.5, PITCH_L - 0.5)
                ty = _clamp(r.pos[1] + r.vel[1] * lead * 0.7, 0.5, PITCH_W - 0.5)
                info["target"] = (tx, ty)
            dx, dy = tx - self.ball_pos[0], ty - self.ball_pos[1]
            dist = math.hypot(dx, dy)
            step = info["speed"] * dt
            if dist <= max(step, 0.6):
                self.ball_pos = (tx, ty)
                self._pass_arrival()
            else:
                self.ball_pos = (self.ball_pos[0] + dx / dist * step,
                                 self.ball_pos[1] + dy / dist * step)
                self.ball_vel = (dx / dist * info["speed"], dy / dist * info["speed"])
                self._check_interception()
        elif self.ball_state == "shot" and self.shot_info is not None:
            info = self.shot_info
            tx, ty = info["target"]
            dx, dy = tx - self.ball_pos[0], ty - self.ball_pos[1]
            dist = math.hypot(dx, dy)
            step = info["speed"] * dt
            if dist <= step:
                self.ball_pos = (tx, ty)
                self._shot_arrival()
            else:
                self.ball_pos = (self.ball_pos[0] + dx / dist * step,
                                 self.ball_pos[1] + dy / dist * step)
                self.ball_vel = (dx / dist * info["speed"], dy / dist * info["speed"])
                self._shot_interactions()
        elif self.ball_state == "loose":
            vx, vy = self.ball_vel
            self.ball_pos = (self.ball_pos[0] + vx * dt, self.ball_pos[1] + vy * dt)
            decay = max(0.0, 1.0 - 2.0 * dt)
            self.ball_vel = (vx * decay, vy * decay)
            self._check_loose_claim()
            if self.ball_state == "loose":
                self._check_out_of_bounds()
        elif self.ball_state == "restart":
            if self.owner is not None:
                a = self.owner
                self.ball_pos = a.pos if self.restart_kind in ("throw",) else self.ball_pos
            if not restarting:
                return

    def _check_loose_claim(self) -> None:
        best, best_d = None, 1.5
        for side in ("home", "away"):
            for a in self.teams[side].on_pitch():
                d = math.hypot(a.pos[0] - self.ball_pos[0], a.pos[1] - self.ball_pos[1])
                if d < best_d:
                    best, best_d = a, d
        if best is None:
            return
        opp, od = self._nearest_opponent(best)
        control_p = _clamp(0.80 + (best.eff("dribbling") - 70) * 0.006
                           - (0.18 if od < 2.5 else 0.0), 0.30, 0.97)
        # Scramble physics: defenders in their own box claim authoritatively;
        # the shooter hunting a rebound against a set defence usually loses.
        own_box = self.progress(best.side, best.pos[0]) < 18.0
        attack_box = self._dist_to_goal(best.side, best.pos) < 18.0
        if own_box and not attack_box:
            control_p = _clamp(control_p + 0.10, 0.30, 0.98)
        if best is self.last_shooter and self.clock_sec - self.last_shot_t < 2.5:
            control_p -= 0.30
        if self.rng.random() < control_p:
            best.stats["recoveries"] += 1
            self.last_touch_side = best.side
            self.assist_candidate = None
            quick_clear = own_box and best.group in ("DEF", "GK")
            _ep_origin = self._loose_episode["origin"] if self._loose_episode else "other"
            self._note_receipt(best, "loose", loose_origin=_ep_origin)
            self._close_loose_episode("recovered", best)
            self._set_owned(best, decide_delay=0.4 if quick_clear else None)
            self._bump_momentum(0.03 if best.side == "home" else -0.03)

    def _pass_quality(self, passer: Agent, receiver: Agent | None, target, kind="ground") -> float:
        dist = math.hypot(target[0] - passer.pos[0], target[1] - passer.pos[1])
        opp, od = self._nearest_opponent(passer)
        q = 0.78 + (passer.eff("passing") - 70) * 0.009 + (passer.eff("technique") - 70) * 0.004
        q -= dist * (0.0012 if kind == "ground" else 0.0035)
        if od < 3:
            q -= 0.10
        if kind == "cross":
            q -= 0.12
        if kind == "through":
            q -= 0.06
        return _clamp(q, 0.12, 0.97)

    def _make_pass(self, passer: Agent, receiver: Agent | None, target=None,
                   kind="ground", speed=None):
        self._resolve_reception(passer, "cross" if kind == "cross" else "pass")
        if target is None and receiver is not None:
            target = receiver.pos
        if target is None:
            return
        target = (_clamp(target[0], 0.8, PITCH_L - 0.8), _clamp(target[1], 0.8, PITCH_W - 0.8))
        dist = math.hypot(target[0] - passer.pos[0], target[1] - passer.pos[1])
        if speed is None:
            speed = {"ground": 15.0, "through": 17.0, "long": 24.0, "cross": 19.0}.get(kind, 16.0)
            speed += dist * 0.05
        quality = self._pass_quality(passer, receiver, target, kind)
        # E-PASS1 trajectory decoupling: snapshot the release origin and,
        # for receiver-targeted non-cross passes, freeze the destination
        # at release using the existing 0.7 lead coefficient applied to
        # the receiver's release-time velocity. Crosses keep their live
        # target update; clearances (receiver None) are already fixed.
        release_origin = self.ball_pos
        if receiver is not None and kind != "cross":
            flight_est = dist / speed if speed > 0 else 0.0
            target = (_clamp(target[0] + receiver.vel[0] * flight_est * 0.7, 0.5, PITCH_L - 0.5),
                      _clamp(target[1] + receiver.vel[1] * flight_est * 0.7, 0.5, PITCH_W - 0.5))
        self.ball_state = "pass"
        self.owner = None
        self.pass_info = {"from": passer, "receiver": receiver, "target": target,
                          "speed": speed, "quality": quality, "kind": kind,
                          "origin": release_origin,
                          "clearance": kind == "long"
                          and self.progress(passer.side, passer.pos[0]) < 25,
                          "attempted": set(), "t": 0.0}
        self.possession_side = passer.side
        self.last_touch_side = passer.side
        self.last_passer = passer
        passer.stats["passes_att"] += 1
        self.teams[passer.side].stats["passes_att"] += 1
        if kind == "through":
            self.teams[passer.side].stats["through_att"] += 1
        if kind == "cross":
            passer.stats["crosses"] = passer.stats.get("crosses", 0) + 1
            self.teams[passer.side].stats["crosses"] += 1

    def _segment_dist(self, p, a, b):
        ax, ay = a; bx, by = b; px, py = p
        dx, dy = bx - ax, by - ay
        denom = dx * dx + dy * dy or 1e-9
        t = _clamp(((px - ax) * dx + (py - ay) * dy) / denom, 0.0, 1.0)
        cx, cy = ax + dx * t, ay + dy * t
        return math.hypot(px - cx, py - cy)

    def _check_interception(self) -> None:
        info = self.pass_info
        if not info:
            return
        passer = info["from"]
        origin = info.get("origin") or (passer.pos[0], passer.pos[1])
        for opp in self.teams[self.other(passer.side)].on_pitch():
            if id(opp) in info["attempted"]:
                continue
            if self._segment_dist(opp.pos, origin, info["target"]) > 2.2:
                continue
            near_path = self._segment_dist(opp.pos, self._ball_prev, self.ball_pos) < 1.8
            near_ball = math.hypot(opp.pos[0] - self.ball_pos[0],
                                   opp.pos[1] - self.ball_pos[1]) < 2.0
            if not (near_path or near_ball):
                continue
            info["attempted"].add(id(opp))
            p_int = _clamp(0.20 + (opp.eff("intercepting") - 70) * 0.006
                           + (opp.eff("tackling") - 70) * 0.003
                           - (info["quality"] - 0.5) * 0.35, 0.03, 0.62)
            if self.rng.random() < p_int:
                opp.stats["interceptions"] += 1
                self.teams[opp.side].stats["interceptions"] += 1
                if info.get("kind") == "through":
                    self.teams[opp.side].stats["through_int"] += 1
                prog = self.progress(opp.side, opp.pos[0])
                if prog > 62:
                    self.emit("interception", self.teams[opp.side].name,
                              f"🧱 {self.minute_label()}' {opp.name} intercepts the pass in a dangerous area!")
                self.last_touch_side = opp.side
                self.assist_candidate = None
                self._bump_momentum(0.07 if opp.side == "home" else -0.07)
                self._note_receipt(opp, "interception")
                self._set_owned(opp, decide_delay=0.45)
                return

    def _pass_arrival(self) -> None:
        info = self.pass_info
        if not info:
            return
        passer, receiver, kind = info["from"], info.get("receiver"), info["kind"]
        target = info["target"]
        if kind == "cross":
            self._cross_arrival(info)
            return
        # Find the actual recipient: intended receiver if close, else nearest.
        recipient = receiver
        if recipient is None or not recipient.active or \
                math.hypot(recipient.pos[0] - target[0], recipient.pos[1] - target[1]) > 5.0:
            pool = self.teams[passer.side].on_pitch()
            near = min(pool, key=lambda a: math.hypot(a.pos[0] - target[0], a.pos[1] - target[1]),
                       default=None)
            if near is not None and math.hypot(near.pos[0] - target[0], near.pos[1] - target[1]) < 4.0:
                recipient = near
        if recipient is None:
            self._make_loose(self.ball_vel[0] * 0.25, self.ball_vel[1] * 0.25, passer.side,
                             origin="clearance" if info.get("clearance") else "other")
            return
        opp, od = self._nearest_opponent(recipient)
        # Reception contest: a goalside marker within reach can get a foot
        # in before the receiver controls the ball (especially in the box).
        if od < 2.6 and kind in ("ground", "through"):
            reach = _clamp((2.6 - od) / 1.4, 0.25, 1.0)
            contest_p = _clamp((0.38 + (opp.eff("tackling") - 70) * 0.006
                                - (recipient.eff("dribbling") - 70) * 0.005) * reach
                               + (0.15 if self._dist_to_goal(recipient.side, recipient.pos) < 18 else 0.0),
                               0.08, 0.75)
            if self.rng.random() < contest_p:
                if self.rng.random() < 0.6:
                    opp.stats["interceptions"] += 1
                    self.teams[opp.side].stats["interceptions"] += 1
                    if kind == "through":
                        self.teams[opp.side].stats["through_int"] += 1
                    self.last_touch_side = opp.side
                    self.assist_candidate = None
                    self._note_receipt(opp, "interception")
                    self._set_owned(opp, decide_delay=0.6)
                else:
                    self._make_loose(self.ball_vel[0] * 0.3, self.ball_vel[1] * 0.3, passer.side,
                                     origin="tackle")
                return
        control_p = _clamp(info["quality"] * 0.45 + 0.60
                           + (recipient.eff("dribbling") - 70) * 0.005
                           - (0.10 if od < 2.5 else 0.0)
                           - (0.05 if od < 1.6 else 0.0), 0.40, 0.97)
        if self.rng.random() > control_p:
            self._make_loose(self.ball_vel[0] * 0.3, self.ball_vel[1] * 0.3, passer.side,
                             origin="clearance" if info.get("clearance") else "other")
            return
        passer.stats["passes_comp"] += 1
        self.teams[passer.side].stats["passes_comp"] += 1
        if kind == "through":
            self.teams[passer.side].stats["through_comp"] += 1
        # Key pass: received in the final third or the receiver shoots soon after.
        recv_prog = self.progress(recipient.side, recipient.pos[0])
        if recv_prog > 78 or self._dist_to_goal(recipient.side, recipient.pos) < 26:
            passer.stats["key_passes"] += 1
            passer.stats["chances_created"] += 1
            self.teams[passer.side].stats["key_passes"] += 1
            self._bump_momentum(0.05 if recipient.side == "home" else -0.05)
        self.assist_candidate = passer
        self.last_passer = passer
        _cutback = (kind == "ground"
                    and self._dist_to_goal(recipient.side, recipient.pos) < 18
                    and self.progress(passer.side, passer.pos[0])
                    > self.progress(recipient.side, recipient.pos[0]))
        self._note_receipt(recipient, kind, _cutback)
        if kind == "ground":
            _opp, _od = self._nearest_opponent(recipient)
            _prog = self.progress(recipient.side, recipient.pos[0])
            if _opp is None:
                _rel, _od_val = "level", None
            else:
                _od_val = round(_od, 1)
                _opp_prog = self.progress(recipient.side, _opp.pos[0])
                _rel = ("goal_side" if _opp_prog > _prog + 2
                        else "level" if abs(_opp_prog - _prog) <= 2 else "behind")
            _rec = {
                "kind": kind,
                "side": recipient.side, "receiver": recipient.name,
                "slot": recipient.slot, "role": recipient.role,
                "x": round(recipient.pos[0], 1), "y": round(recipient.pos[1], 1),
                "progress": round(_prog, 1),
                "dist_goal": round(self._dist_to_goal(recipient.side, recipient.pos), 1),
                "nearest_opp_dist": _od_val,
                "nearest_opp": (_opp.name if _opp else None),
                "pressure_relation": _rel,
                "pressure": ("uncontested" if _od_val is None or _od_val > 4
                             else "tight" if _od_val <= 2.5 else "contested"),
                "possession_id": self._possession_seq,
                "clock": round(self.clock_sec, 2),
                "minute": round(self.minute, 1),
                "next_action": None, "action_dt": None,
            }
            self.reception_telemetry.append(_rec)
            self._resolve_reception(recipient, "other")
            self._pending_reception[id(recipient)] = _rec
        self._set_owned(recipient)

    def _cross_arrival(self, info) -> None:
        passer = info["from"]
        side = passer.side
        target = info["target"]
        attackers = [a for a in self.teams[side].on_pitch()
                     if math.hypot(a.pos[0] - target[0], a.pos[1] - target[1]) < 4.5]
        defenders = [a for a in self.teams[self.other(side)].on_pitch()
                     if math.hypot(a.pos[0] - target[0], a.pos[1] - target[1]) < 4.5]
        att = max(attackers, key=lambda a: a.eff("heading") + a.eff("positioning"),
                  default=None) if attackers else None
        dfn = max(defenders, key=lambda a: a.eff("heading") + a.eff("tackling"),
                  default=None) if defenders else None
        att_score = (att.eff("heading") if att else 0)
        def_score = (dfn.eff("heading") if dfn else 0)
        roll = self.rng.random()
        # Defenders goalside win most aerial balls; attackers need a
        # clear heading/positioning edge to get a header away.
        if att is not None and (dfn is None or _clamp(0.38 + (att_score - def_score) * 0.01, 0.08, 0.85) > roll):
            self.assist_candidate = passer
            self._pending_shot_source = (
                "set_piece" if self.clock_sec <= self._corner_until else "cross",
                self.clock_sec + 2.0)
            self._shoot(att, header=True, assisted=True)
            return
        if dfn is not None:
            dfn.stats["clearances"] += 1
            self.teams[dfn.side].stats["clearances"] += 1
            self.last_touch_side = dfn.side
            self.assist_candidate = None
            self._make_loose(self.ball_vel[0] * 0.35 + self.attack_dir(dfn.side) * 4,
                             self.ball_vel[1] * 0.3, dfn.side, origin="clearance")
            return
        self._make_loose(self.ball_vel[0] * 0.2, self.ball_vel[1] * 0.2, side)

    def _make_loose(self, vx, vy, last_side, origin="other", shot=None):
        # Behaviour-neutral loose-ball episode tracking (E-REBOUND):
        # an episode opens when the ball becomes loose and closes on
        # recovery, restart, or match end. No RNG/logic impact.
        if self._loose_episode is None:
            tel = shot.get("telemetry") if isinstance(shot, dict) else None
            self._loose_episode = {
                "origin": origin,
                "start_x": round(self.ball_pos[0], 1), "start_y": round(self.ball_pos[1], 1),
                "start_clock": round(self.clock_sec, 2),
                "vel_x": round(vx, 2), "vel_y": round(vy, 2),
                "last_touch_side": last_side,
                "from_shot_xg": round(shot.get("xg", 0.0), 3) if isinstance(shot, dict) else None,
                "from_shot_source": tel.get("source") if tel else None,
            }
        self.ball_state = "loose"
        self.owner = None
        self.pass_info = None
        self.shot_info = None
        self.ball_vel = (vx, vy)
        self.last_touch_side = last_side

    def _close_loose_episode(self, outcome: str, recoverer=None) -> None:
        ep = self._loose_episode
        if ep is None:
            return
        self._loose_episode = None
        dx = self.ball_pos[0] - ep["start_x"]
        dy = self.ball_pos[1] - ep["start_y"]
        ep["outcome"] = outcome
        ep["recovery_x"] = round(self.ball_pos[0], 1)
        ep["recovery_y"] = round(self.ball_pos[1], 1)
        ep["duration"] = round(self.clock_sec - ep["start_clock"], 2)
        ep["travel"] = round(math.hypot(dx, dy), 1)
        ep["direction_deg"] = round(math.degrees(math.atan2(dy, dx)), 1)
        ep["recoverer_side"] = recoverer.side if recoverer is not None else None
        ep["recoverer_slot"] = recoverer.slot if recoverer is not None else None
        ep["recoverer_role"] = recoverer.role if recoverer is not None else None
        self.loose_episodes.append(ep)

    # -- shooting ---------------------------------------------------------------------

    def _shot_xg(self, side: str, pos, header=False, penalty=False) -> float:
        gx, gy = self.goal_point(side)
        dist = math.hypot(gx - pos[0], gy - pos[1])
        p1 = (gx, gy - POST_HALF)
        p2 = (gx, gy + POST_HALF)
        v1 = (p1[0] - pos[0], p1[1] - pos[1])
        v2 = (p2[0] - pos[0], p2[1] - pos[1])
        cross = abs(v1[0] * v2[1] - v1[1] * v2[0])
        dots = max(0.01, v1[0] * v2[0] + v1[1] * v2[1])
        angle = math.atan2(cross, dots)
        # Saturating angle term: at close range the keeper covers most of
        # the goal mouth, so subtended angle alone must not explode xG.
        xg = 1.15 * (angle / (angle + 0.35)) * math.exp(-dist / 17.0)
        if pos[0] < 0 or pos[0] > PITCH_L:
            xg *= 0.4
        if header:
            xg *= 0.82
        if penalty:
            xg = 0.76
        return _clamp(xg, 0.01, 0.88)

    def _shoot(self, shooter: Agent, header=False, penalty=False, assisted=False):
        self._resolve_reception(shooter, "shot")
        side = shooter.side
        team = self.teams[side]
        gx, gy = self.goal_point(side)
        dist = self._dist_to_goal(side, shooter.pos)
        xg = self._shot_xg(side, shooter.pos, header=header, penalty=penalty)
        finishing = shooter.eff("finishing") if not header else \
            (shooter.eff("heading") * 0.6 + shooter.eff("finishing") * 0.4)
        if side == self.managed_side:
            xg = _clamp(xg + self.quality_adj * 0.01, 0.01, 0.92)
        opp, od = self._nearest_opponent(shooter)
        pressure = _clamp(1.0 - od / 9.0, 0.0, 1.0)
        xg *= (1.0 - 0.25 * pressure)
        # Placement: aim away from the keeper; error from finishing/technique.
        gk = self.teams[self.other(side)].gk()
        aim_sign = 1.0
        if gk is not None:
            aim_sign = -1.0 if gk.pos[1] >= gy else 1.0
        if self.rng.random() < 0.25:
            aim_sign = -aim_sign  # occasionally shoot across the keeper
        err_std = _clamp(3.4 - finishing * 0.022 - (shooter.eff("composure") - 70) * 0.008, 1.5, 4.2)
        if header:
            err_std *= 1.35
        err_std *= (1.0 + dist / 30.0) * (1.0 + 0.5 * pressure)
        ty = gy + aim_sign * self.rng.uniform(0.5, 3.4) + self.rng.gauss(0, err_std)
        if penalty:
            ty = gy + aim_sign * self.rng.uniform(2.2, 3.3)
        speed = 27.0 if penalty else 24.0 + min(8.0, dist * 0.08)
        if header:
            speed = 18.0
        shooter.stats["shots"] += 1
        shooter.stats["xg"] += xg
        team.stats["shots"] += 1
        team.stats["xg"] += xg
        self.last_shooter = shooter
        self.last_shot_t = self.clock_sec
        # Behaviour-neutral shot telemetry (exactly once per _shoot call).
        _source = self._classify_shot_source(shooter, header, penalty)
        self._pending_shot_source = None
        _v1 = (gx - shooter.pos[0], gy - POST_HALF - shooter.pos[1])
        _v2 = (gx - shooter.pos[0], gy + POST_HALF - shooter.pos[1])
        _ang = math.degrees(math.atan2(abs(_v1[0] * _v2[1] - _v1[1] * _v2[0]),
                                       max(0.01, _v1[0] * _v2[0] + _v1[1] * _v2[1])))
        _rec = self._receipt_info.get(id(shooter))
        _p_on = (on_target_probability(2.2, 3.3, 0.0) if penalty
                 else on_target_probability(0.5, 3.4, err_std))
        tel = {"source": _source, "side": side, "slot": shooter.slot,
               "role": shooter.role, "dist": round(dist, 1),
               "angle_deg": round(_ang, 1), "xg": round(xg, 3),
               "on_target": abs(ty - gy) <= POST_HALF, "header": bool(header),
               "penalty": bool(penalty), "minute": round(self.minute, 1),
               "preceding": _rec[0] if _rec else None,
               "possession_id": self._possession_seq,
               "p_on_target": round(_p_on, 4), "xg_post": round(xg * _p_on, 4),
               "loose_origin": (_rec[3] if _rec and len(_rec) > 3 else None),
               "shooter_x": round(shooter.pos[0], 1), "shooter_y": round(shooter.pos[1], 1),
               "outcome": "unresolved"}
        self.shot_telemetry.append(tel)
        team.stats["xg_post"] = team.stats.get("xg_post", 0.0) + xg * _p_on
        team.stats[f"shot_src_{_source}"] = team.stats.get(f"shot_src_{_source}", 0) + 1
        self.ball_state = "shot"
        self.owner = None
        self.pass_info = None
        self.shot_info = {"shooter": shooter, "target": (gx, ty), "speed": speed,
                          "xg": xg, "header": header, "penalty": penalty,
                          "assister": self.assist_candidate if assisted or True else None,
                          "save_checked": False, "blocked_checked": set(),
                          "telemetry": tel,
                          "on_target": abs(ty - gy) <= POST_HALF}
        self._note_possession_side(side)
        self.last_touch_side = side
        self.last_passer = None

    def _shot_interactions(self) -> None:
        info = self.shot_info
        if not info:
            return
        shooter = info["shooter"]
        side = shooter.side
        gx, gy = self.goal_point(side)
        # Blocks: a defender very close to the ball's path can block once.
        for d in self.teams[self.other(side)].on_pitch():
            if id(d) in info["blocked_checked"] or d.slot == "GK":
                continue
            if self._segment_dist(d.pos, self._ball_prev, self.ball_pos) < 1.05:
                info["blocked_checked"].add(id(d))
                p_block = _clamp(0.45 + (d.eff("positioning") - 70) * 0.008, 0.12, 0.78)
                if self.rng.random() < p_block:
                    if info.get("telemetry") is not None:
                        info["telemetry"]["outcome"] = "blocked"
                    d.stats["clearances"] += 1
                    self.teams[d.side].stats["clearances"] += 1
                    label = self.minute_label()
                    self.emit("miss", self.teams[side].name,
                              f"🧱 {label}' {d.name} blocks {shooter.name}'s shot!")
                    self._make_loose(self.ball_vel[0] * 0.2, self.ball_vel[1] * 0.2, side,
                                     origin="blocked_shot_flight", shot=info)
                    return
        # Goalkeeper reaction once the shot enters the danger zone.
        if not info["save_checked"]:
            dist_goal = math.hypot(gx - self.ball_pos[0], gy - self.ball_pos[1])
            threshold = 13.0 if info["penalty"] else 17.0
            if dist_goal < threshold:
                info["save_checked"] = True
                gk = self.teams[self.other(side)].gk()
                if gk is not None and info["on_target"]:
                    self._gk_save_attempt(gk, info)

    def _gk_save_attempt(self, gk: Agent, info) -> bool:
        shooter = info["shooter"]
        target = info["target"]
        # Keeper positioning quality: distance from keeper to the shot line point.
        line_dist = self._segment_dist(gk.pos, self.ball_pos, target)
        reactions = gk.eff("reactions") + gk.eff("positioning") * 0.5
        if gk.side == self.managed_side:
            reactions += self.keeper_adj * 6
        # Conversion of an on-target shot should roughly track xG / P(on
        # target) (~0.8), adjusted by keeper quality and positioning.
        quality_adj = (reactions - 112.0) * 0.004 - line_dist * 0.022
        if info["penalty"]:
            p_save = _clamp(0.24 + quality_adj - (shooter.eff("penalties") - 70) * 0.003,
                            0.08, 0.55)
        else:
            p_save = _clamp(1.0 - info["xg"] * 1.18 + quality_adj, 0.12, 0.90)
        if self.rng.random() >= p_save:
            return False
        gk.stats["saves"] += 1
        self.teams[gk.side].stats["saves"] += 1
        if info["on_target"]:
            shooter.stats["on_target"] += 1
            self.teams[shooter.side].stats["on_target"] += 1
        label = self.minute_label()
        header_txt = " header" if info["header"] else ""
        collect_p = _clamp(0.35 + (gk.eff("gk_handling") - 70) * 0.006, 0.1, 0.85)
        collect = self.rng.random() < collect_p
        if info.get("telemetry") is not None:
            info["telemetry"]["outcome"] = "save"
        self.emit("save", self.teams[gk.side].name,
                  f"🧤 {label}' SAVE! {gk.name} keeps out {shooter.name}'s{header_txt} shot!")
        self._bump_momentum(0.05 if gk.side == "home" else -0.05)
        if collect:
            self._note_receipt(gk, "loose")
            self._set_owned(gk, decide_delay=1.4)
        else:
            away_dir = -self.attack_dir(shooter.side)
            self._make_loose(away_dir * 6.0, self.rng.uniform(-6, 6), gk.side,
                             origin="gk_parry", shot=info)
        self.assist_candidate = None
        return True

    def _shot_arrival(self) -> None:
        info = self.shot_info
        if not info:
            return
        shooter = info["shooter"]
        side = shooter.side
        team = self.teams[side]
        gx, gy = self.goal_point(side)
        tx, ty = info["target"]
        label = self.minute_label()
        on_target = abs(ty - gy) <= POST_HALF
        crossed_goal = (side == "home" and self.ball_pos[0] >= PITCH_L - 0.01) or \
            (side == "away" and self.ball_pos[0] <= 0.01)
        self.shot_info = None
        if info.get("telemetry") is not None:
            info["telemetry"]["outcome"] = "miss"
        if on_target and crossed_goal:
            # Final save check at the line if never triggered.
            gk = self.teams[self.other(side)].gk()
            if gk is not None and not info.get("save_checked"):
                saved = self._gk_save_attempt(gk, info)
                if saved:
                    return
            if info.get("telemetry") is not None:
                info["telemetry"]["outcome"] = "goal"
            team.goals += 1
            shooter.stats["goals"] += 1
            if info["on_target"]:
                shooter.stats["on_target"] += 1
                team.stats["on_target"] += 1
            assister = info.get("assister")
            if assister is not None and assister is not shooter:
                assister.stats["assists"] += 1
                assister.stats["chances_created"] += 1
                self.scorer_records.append((side, shooter.player, assister.player))
            else:
                self.scorer_records.append((side, shooter.player, None))
            self._bump_momentum(0.18 if side == "home" else -0.18)
            scored_name = sco_name = self.teams[side].name
            assist_txt = f" (assist: {assister.name})" if assister is not None and assister is not shooter else ""
            self.emit("goal", scored_name,
                      f"⚽ {label}' GOOOAL! {shooter.name} scores for {scored_name}!{assist_txt} "
                      f"Score: {self.home_name} {self.teams['home'].goals}–{self.teams['away'].goals} {self.away_name}")
            self._kickoff(self.other(side), delay=2.6)
            return
        if on_target:
            shooter.stats["on_target"] += 1
            team.stats["on_target"] += 1
        if crossed_goal and not on_target:
            near_post = "hits the post" if abs(abs(ty - gy) - POST_HALF) < 0.8 else "wide"
            self.emit("miss", team.name,
                      f"😖 {label}' {shooter.name}'s shot goes {near_post}!")
            self._bump_momentum(0.04 if side == "home" else -0.04)
            # A third of shots past the goal took a deflection on the way.
            if self.rng.random() < 0.3:
                self._corner(side)
            else:
                self._goal_kick(self.other(side))
            return
        self.emit("miss", team.name,
                  f"😖 {label}' {shooter.name} shoots off target!")
        self._bump_momentum(0.04 if side == "home" else -0.04)
        self._goal_kick_or_corner(side, shooter)

    def _goal_kick_or_corner(self, attacking_side: str, shooter: Agent) -> None:
        # Ball crossed the attacking goal line: corner if last touch was the
        # defending side after the shot, else goal kick. Approximate: a shot
        # that goes past the goal is a goal kick unless it deflected (handled
        # by loose-ball attribution); keep it simple and deterministic.
        self._goal_kick(self.other(attacking_side))

    # -- restarts ----------------------------------------------------------------------

    def _kickoff(self, side: str, delay: float = 1.4) -> None:
        team = self.teams[side]
        striker = next((a for a in team.on_pitch() if a.slot in ("ST", "CF")), None) \
            or team.on_pitch()[5]
        for a in team.on_pitch():
            a.pos = a.base
            a.vel = (0.0, 0.0)
            a.target = a.base
            a.dribble_target = None
        striker.pos = (PITCH_L / 2 + (1 if side == "home" else -1) * 0.5, GOAL_Y)
        self.ball_pos = (PITCH_L / 2, GOAL_Y)
        self.ball_vel = (0.0, 0.0)
        self.owner = striker
        self.ball_state = "restart"
        self.restart_kind = "kickoff"
        self.restart_timer = delay
        self._note_possession_side(side)
        self.last_touch_side = side
        self.assist_candidate = None
        self.pass_info = None
        self.shot_info = None

    def _goal_kick(self, defending_side: str) -> None:
        team = self.teams[defending_side]
        gk = team.gk()
        gx, gy = self.goal_point(self.other(defending_side))
        spot = (gx - self.attack_dir(defending_side) * 5.5, gy)
        gk.pos = spot
        self.ball_pos = spot
        self.ball_vel = (0.0, 0.0)
        self.owner = gk
        self.ball_state = "restart"
        self.restart_kind = "goalkick"
        self.restart_timer = 1.6
        self._note_possession_side(defending_side)
        self.last_touch_side = defending_side
        self.assist_candidate = None

    def _corner(self, attacking_side: str) -> None:
        team = self.teams[attacking_side]
        gx, gy = self.goal_point(attacking_side)
        corner_x = gx
        corner_y = 1.5 if self.ball_pos[1] < PITCH_W / 2 else PITCH_W - 1.5
        taker = min((a for a in team.on_pitch() if a.slot != "GK"),
                    key=lambda a: -(a.eff("crossing") + a.eff("passing")), default=None)
        if taker is None:
            taker = team.on_pitch()[0]
        taker.pos = (corner_x - self.attack_dir(attacking_side) * 1.0, corner_y)
        self.ball_pos = taker.pos
        self.ball_vel = (0.0, 0.0)
        self.owner = taker
        self.ball_state = "restart"
        self.restart_kind = "corner"
        self.corner_attack_side = attacking_side
        self.restart_timer = 1.8
        team.stats["corners"] += 1
        self._corner_until = self.clock_sec + 10.0
        self._note_possession_side(attacking_side)
        self.last_touch_side = attacking_side
        self.assist_candidate = None
        self.emit("corner", team.name,
                  f"🚩 {self.minute_label()}' Corner for {team.name} — riders into the box!")

    def _throw_in(self, spot, side: str) -> None:
        team = self.teams[side]
        y = _clamp(spot[1], 1.2, PITCH_W - 1.2)
        x = _clamp(spot[0], 1.0, PITCH_L - 1.0)
        taker = min(team.on_pitch(), key=lambda a: math.hypot(a.pos[0] - x, a.pos[1] - y))
        self.ball_pos = (x, y)
        self.ball_vel = (0.0, 0.0)
        self.owner = taker
        taker.target = (x, y)
        self.ball_state = "restart"
        self.restart_kind = "throw"
        self.restart_timer = 1.6
        self._note_possession_side(side)
        self.last_touch_side = side
        self.assist_candidate = None

    def _free_kick(self, side: str, spot) -> None:
        team = self.teams[side]
        taker = min(team.on_pitch(), key=lambda a: math.hypot(
            a.pos[0] - spot[0], a.pos[1] - spot[1]))
        taker.pos = spot
        self.ball_pos = spot
        self.ball_vel = (0.0, 0.0)
        self.owner = taker
        self.ball_state = "restart"
        self.restart_kind = "freekick"
        self._pending_shot_source = ("set_piece", self.clock_sec + 8.0)
        self.restart_timer = 1.4
        self._note_possession_side(side)
        self.last_touch_side = side
        self.assist_candidate = None

    def _penalty(self, side: str) -> None:
        team = self.teams[side]
        gx, gy = self.goal_point(side)
        spot = (gx - self.attack_dir(side) * 11.0, gy)
        taker = max(team.on_pitch(), key=lambda a: a.eff("finishing") + a.eff("composure")
                    + a.eff("penalties"))
        taker.pos = spot
        self.ball_pos = spot
        self.ball_vel = (0.0, 0.0)
        self.owner = taker
        self.ball_state = "restart"
        self.restart_kind = "penalty"
        self._pending_shot_source = ("set_piece", self.clock_sec + 8.0)
        self.restart_timer = 1.5
        self._note_possession_side(side)
        self.last_touch_side = side
        self.assist_candidate = None
        self.emit("penalty", team.name,
                  f"🎯 {self.minute_label()}' PENALTY for {team.name}! {taker.name} steps up...")

    def _check_out_of_bounds(self) -> None:
        x, y = self.ball_pos
        if 0.0 <= x <= PITCH_L and 0.0 <= y <= PITCH_W:
            return  # ball still in play: loose episode stays open
        self._close_loose_episode("restart")
        attacking_goal_side = self.last_touch_side
        if y < 0.0 or y > PITCH_W:
            spot = (_clamp(x, 1, PITCH_L - 1), 1.2 if y < 0 else PITCH_W - 1.2)
            self._throw_in(spot, self.other(self.last_touch_side))
            return
        if x < 0.0 or x > PITCH_L:
            # Crossed a goal line while loose.
            home_goal_crossed = x > PITCH_L
            defending_side = "away" if home_goal_crossed else "home"
            attacking_side = self.other(defending_side)
            if self.last_touch_side == defending_side:
                self._corner(attacking_side)
            else:
                self._goal_kick(defending_side)

    # -- defensive actions --------------------------------------------------------------

    def _defensive_actions(self, dt: float, restarting: bool) -> None:
        if restarting or self.ball_state != "owned" or self.owner is None:
            return
        carrier = self.owner
        if carrier.slot == "GK" or self.clock_sec < carrier.grace_until:
            return
        # Only the nearest defender may commit to a duel. Carriers who are
        # dribbling (moving with the ball) face tackles far more often than
        # carriers shielding the ball while looking for a pass.
        opponents = self.teams[self.other(carrier.side)].on_pitch()
        in_range = [x for x in opponents if x.slot != "GK" and x.tackle_cd <= 0
                    and math.hypot(x.pos[0] - carrier.pos[0],
                                   x.pos[1] - carrier.pos[1]) <= 2.1]
        if not in_range:
            return
        d = min(in_range, key=lambda x: math.hypot(x.pos[0] - carrier.pos[0],
                                                   x.pos[1] - carrier.pos[1]))
        carrier_speed = math.hypot(*carrier.vel)
        rate = 0.7 if carrier_speed > 2.0 else 0.06
        # Desperation in the box: defenders engage far more readily.
        if self._dist_to_goal(carrier.side, carrier.pos) < 18.0:
            rate *= 1.5
        if d.instructions.get("press_more"):
            rate *= 1.3
        if self.rng.random() > dt * rate * (0.7 + self.teams[d.side].tactics.press * 0.3):
            return
        d.tackle_cd = 1.4
        d.stats["tackles_att"] += 1
        duel = (d.eff("tackling") + d.eff("positioning")) / 2 \
            - (carrier.eff("dribbling") + carrier.eff("composure")) / 2
        tac = self.teams[d.side].tactics
        p_win = _clamp(0.30 + duel * 0.012 + (tac.press - 1.0) * 0.04
                       + (carrier.stamina - d.stamina) * -0.001
                       + (0.05 if d.role == "anchor" else 0.0), 0.08, 0.68)
        if carrier_speed > 2.0:
            p_win *= 0.85  # a carrier at full stride is hard to legally stop
        if self.rng.random() < p_win:
            d.stats["tackles_won"] += 1
            self.teams[d.side].stats["tackles_won"] += 1
            self.last_touch_side = d.side
            self._bump_momentum(0.06 if d.side == "home" else -0.06)
            # Foul chance on a won tackle (clumsy timing). Defenders are
            # more careful inside their own box, where a foul = penalty.
            in_own_box = self.progress(d.side, d.pos[0]) < 17.0
            foul_p = 0.012 if in_own_box else 0.028
            # Aggressive players (authentic mentality_aggression) foul more;
            # a conservative instruction calms the same player down.
            foul_p *= 0.55 + d.eff("aggression") * 0.008
            if d.instructions.get("tackle_harder"):
                foul_p *= 1.8
            if d.instructions.get("tackle_conservative"):
                foul_p *= 0.4
            foul_p *= self.teams[d.side].tactics.tackle_aggro
            if self.rng.random() < foul_p:
                self._foul(d, carrier, won_tackle=True)
                if self.ball_state != "owned" or self.owner is not d:
                    return
            self.assist_candidate = None
            self._note_receipt(d, "tackle")
            self._set_owned(d, decide_delay=0.7)
            return
        # Duel lost: carrier bursts past, defender recovers slowly.
        carrier.stats["dribbles_att"] += 1
        carrier.stats["dribbles_succ"] += 1
        d.stumble = max(d.stumble, 0.7)
        d.tackle_cd = 1.6
        if self.rng.random() < 0.015 * (0.55 + d.eff("aggression") * 0.008):
            self._foul(d, carrier, won_tackle=False)
        return

    def _foul(self, tackler: Agent, victim: Agent, won_tackle: bool) -> None:
        tackler.stats["fouls"] += 1
        team = self.teams[tackler.side]
        team.stats["fouls"] += 1
        self._resolve_reception(victim, "other")
        label = self.minute_label()
        attack_side = victim.side
        in_box = self._dist_to_goal(attack_side, victim.pos) < 17.0
        self.emit("foul", team.name,
                  f"⚠️ {label}' Foul by {tackler.name} on {victim.name} ({team.name})")
        # Cards.
        sent_off = False
        if self.rng.random() < 0.18:
            tackler.yellows += 1
            team.stats["yellow_cards"] += 1
            if tackler.yellows >= 2:
                tackler.active = False
                team.stats["red_cards"] += 1
                sent_off = True
                self.emit("red_card", team.name,
                          f"🟥 {label}' RED CARD! {tackler.name} is sent off ({team.name})")
            else:
                self.emit("yellow_card", team.name,
                          f"🟨 {label}' Yellow card for {tackler.name} ({team.name})")
        # Possible injury.
        if self.rng.random() < 0.02 and victim.active:
            self.emit("injury", self.teams[victim.side].name,
                      f"🤕 {label}' {victim.name} is injured after the foul!")
            self._substitute_agent(victim, label, reason="Injury")
        if sent_off and tackler is self.owner:
            self.owner = None
        if in_box:
            self._penalty(attack_side)
        else:
            self._free_kick(attack_side, victim.pos)

    # -- carrier decisions ----------------------------------------------------------------

    def _carrier_decisions(self, dt: float, restarting: bool) -> None:
        if restarting or self.ball_state != "owned" or self.owner is None:
            return
        carrier = self.owner
        # Quick release under heavy pressure: one-touch outlet beats a duel.
        _near, near_d = self._nearest_opponent(carrier)
        if near_d < 2.1 and carrier.decide_in > 0.3:
            carrier.decide_in = 0.3
        carrier.decide_in -= dt
        # Keep dribbling toward the chosen lane between decisions.
        if carrier.decide_in > 0:
            if carrier.dribble_target is None:
                carrier.dribble_target = self._dribble_point(carrier)
            return
        if carrier.slot == "GK":
            self._gk_distribution(carrier)
            return
        team = self.teams[carrier.side]
        tac = team.tactics
        side = carrier.side
        attack = self.attack_dir(side)
        dist_goal = self._dist_to_goal(side, carrier.pos)
        prog = self.progress(side, carrier.pos[0])
        opp, od = self._nearest_opponent(carrier)
        pressure = _clamp(1.0 - od / 8.0, 0.0, 1.0)
        label_side = team.name

        # Defensive third under pressure: clear it — unless the carrier is a
        # ball-playing defender, who plays out instead.
        if prog < 22 and pressure > 0.45 and carrier.group in ("DEF", "GK") \
                and carrier.role != "ball_playing_defender":
            carrier.stats["clearances"] += 1
            team.stats["clearances"] += 1
            target = (carrier.pos[0] + attack * self.rng.uniform(28, 42),
                      _clamp(carrier.pos[1] + self.rng.uniform(-22, 22), 3, PITCH_W - 3))
            self._make_pass(carrier, None, target=target, kind="long", speed=23.0)
            return

        # Shoot?
        xg_here = self._shot_xg(side, carrier.pos)
        shoot_threshold = _clamp(0.36 - tac.mentality * 0.025 - (tac.tempo - 1.0) * 0.05
                                 - self.quality_adj * 0.01, 0.06, 0.50)
        shoot_threshold /= max(0.4, tac.shoot_bias)
        if carrier.instructions.get("shoot_more"):
            shoot_threshold *= 0.6
        if carrier.instructions.get("shoot_less"):
            shoot_threshold *= 1.6
        shoot_u = -10.0
        if dist_goal < 36:
            shoot_u = xg_here * 9 + (carrier.eff("finishing") - 70) * 0.05 - pressure * 1.2
            if od < 2.5:
                shoot_u -= 1.2  # rushed under pressure
            if od < 2.0 and xg_here < 0.35:
                shoot_u -= 2.5  # a defender is on top of him: lay it off instead
            gate = shoot_threshold * (0.9 if dist_goal < 16 else 1.0)
            if carrier.eff("long_shots") >= 82 and dist_goal >= 18:
                gate *= 0.45  # genuine long-shot threats let fly from range
                shoot_u += (carrier.eff("long_shots") - 80) * 0.06
            if xg_here < gate:
                shoot_u -= 6.0  # not a real chance yet: keep playing
        # Cross? Only from wide in the final third with a teammate
        # actually attacking the box — crosses are a choice, not a default.
        wide = abs(carrier.pos[1] - GOAL_Y) > 17
        cross_u = -10.0
        box_targets = [a for a in team.on_pitch()
                       if a.group in ("FWD", "MID") and self.progress(side, a.pos[0]) > 82]
        if wide and prog > 62 and dist_goal < 38 \
                and any(a is not carrier for a in box_targets):
            cross_u = (2.0 + (carrier.eff("crossing") - 70) * 0.07 + tac.mentality * 0.4) * tac.cross_freq
        # Dribble?
        space_ahead = self._space_ahead(carrier)
        dribble_u = 0.2 + (carrier.eff("dribbling") - 70) * 0.06 + space_ahead * 0.25 \
            - pressure * 1.4 - carrier.consec_dribbles * 0.9
        # A defender set in the lane to goal makes the dribble a duel he
        # may lose: prefer the pass unless he backs himself to beat him.
        gx_c, gy_c = self.goal_point(side)
        lane_blocked = any(
            self._segment_dist(o.pos, carrier.pos, (gx_c, gy_c)) < 3.0
            and self.progress(side, o.pos[0]) > self.progress(side, carrier.pos[0])
            for o in self.teams[self.other(side)].on_pitch())
        if lane_blocked:
            dribble_u -= 2.2 - max(0.0, (carrier.eff("dribbling") - 72)) * 0.05
        if carrier.instructions.get("dribble_more"):
            dribble_u += 1.5
        if carrier.instructions.get("dribble_less"):
            dribble_u -= 1.5
        # Best pass?
        pass_choice = self._best_pass(carrier)
        pass_u = pass_choice[0] if pass_choice else -10.0

        decay_noise = lambda base: base + self.rng.gauss(0, 0.35)
        options = [("shoot", decay_noise(shoot_u)), ("cross", decay_noise(cross_u)),
                   ("dribble", decay_noise(dribble_u)), ("pass", decay_noise(pass_u))]
        options.sort(key=lambda kv: -kv[1])
        choice = options[0][0]
        if choice == "shoot" and dist_goal < 38:
            self.assist_candidate = self.last_passer if self.last_passer is not carrier else self.assist_candidate
            if od < 2.2 and self.rng.random() < 0.45:
                self._resolve_reception(carrier, "shot")
                # The shot never gets away: blocked at the striker's feet and
                # deflects away from him toward the blocking defender.
                self.emit("miss", label_side,
                          f"🧱 {self.minute_label()}' {carrier.name}'s shot is blocked before it leaves his feet!")
                if opp is not None:
                    dx, dy = opp.pos[0] - carrier.pos[0], opp.pos[1] - carrier.pos[1]
                    dd = math.hypot(dx, dy) or 1.0
                    self._make_loose(dx / dd * 9.0, dy / dd * 9.0, side, origin="blocked_shot_feet")
                else:
                    self._make_loose(self.ball_vel[0] * 0.3, self.ball_vel[1] * 0.3, side,
                                     origin="blocked_shot_feet")
                return
            self._shoot(carrier)
            return
        if choice == "cross" and pass_choice:
            self._cross(carrier)
            return
        if choice == "pass" and pass_choice:
            _u, receiver, kind = pass_choice
            # Adjust target by kind.
            if kind == "through":
                gx, gy = self.goal_point(side)
                target = (receiver.pos[0] + attack * 4.0, receiver.pos[1])
            elif kind == "long":
                target = (receiver.pos[0] + attack * 3.0, receiver.pos[1])
            else:
                target = receiver.pos
            self._make_pass(carrier, receiver, target=target, kind=kind)
            return
        # Dribble on: commit to a lane for the next decision window.
        self._resolve_reception(carrier, "dribble")
        carrier.dribble_target = self._dribble_point(carrier)
        carrier.consec_dribbles += 1
        carrier.decide_in = max(1.2, 5.0 / max(0.6, tac.tempo))
        carrier.stats["dribbles_att"] += 1

    def _space_ahead(self, carrier: Agent) -> float:
        attack = self.attack_dir(carrier.side)
        probe = (carrier.pos[0] + attack * 7.0, carrier.pos[1])
        opp, od = self._nearest_opponent(carrier, point=probe)
        return _clamp(od, 0.0, 12.0)

    def _dribble_point(self, carrier: Agent):
        # Dribble toward goal (with a slight lane choice), i.e. at the
        # defence — not away from pressure into open space.
        side = carrier.side
        gx, gy = self.goal_point(side)
        base_ang = math.atan2(gy - carrier.pos[1], gx - carrier.pos[0])
        best, best_score = None, -1e9
        for delta in (-0.28, -0.14, 0.0, 0.14, 0.28):
            ang = base_ang + delta
            length = self.rng.uniform(6.0, 9.0)
            px = _clamp(carrier.pos[0] + math.cos(ang) * length, 1.5, PITCH_L - 1.5)
            py = _clamp(carrier.pos[1] + math.sin(ang) * length, 1.5, PITCH_W - 1.5)
            _o, od = self._nearest_opponent(carrier, point=(px, py))
            score = min(od, 4.0) * 0.35 - abs(delta) * 1.5
            if score > best_score:
                best, best_score = (px, py), score
        return best if best is not None else carrier.pos

    def _best_pass(self, carrier: Agent):
        side = carrier.side
        team = self.teams[side]
        tac = team.tactics
        attack = self.attack_dir(side)
        _opp, od = self._nearest_opponent(carrier)
        pressure = _clamp(1.0 - od / 8.0, 0.0, 1.0)
        # Opponents sorted by progress for through-ball detection.
        opp_sorted = sorted(self.teams[self.other(side)].on_pitch(),
                            key=lambda o: self.progress(side, o.pos[0]), reverse=True)
        last_def_x = opp_sorted[1].pos[0] if len(opp_sorted) > 1 else PITCH_L / 2
        best = None
        for mate in team.on_pitch():
            if mate is carrier or mate.slot == "GK":
                continue
            dist = math.hypot(mate.pos[0] - carrier.pos[0], mate.pos[1] - carrier.pos[1])
            if dist < 2.0:
                continue
            progress_gain = (self.progress(side, mate.pos[0])
                             - self.progress(side, carrier.pos[0]))
            # Lane openness: opponents near the passing segment.
            blockers = 0
            for o in self.teams[self.other(side)].on_pitch():
                if self._segment_dist(o.pos, carrier.pos, mate.pos) < 2.4:
                    blockers += 1
            _o2, mate_space = self._nearest_opponent(mate)
            kind = "ground"
            # Progression is rewarded with diminishing returns, but the
            # dominant term is receiver advantage over the carrier's own
            # pressure — otherwise teams recycle sideways/backwards
            # instead of forcing every pass forward into trouble.
            capped_gain = progress_gain / (1.0 + abs(progress_gain) / 9.0)
            # Directness must stay a preference, not a domination: compress
            # its range so direct teams progress somewhat faster while
            # possession teams still penetrate (validation found the old
            # 0.35..0.71 range produced 17x shot-volume gaps).
            u = capped_gain * (0.60 + tac.directness * 0.08 + max(0.0, tac.mentality) * 0.05)
            u += _clamp(mate_space, 0, 12) * 0.20
            u += _clamp(mate_space - od, -4.0, 8.0) * 0.30
            u -= blockers * 2.2
            if self._dist_to_goal(side, mate.pos) < 18 and mate_space < 2.5:
                u -= 3.0  # marked tight in the box: the pass rarely arrives clean
            u -= abs(dist - 13.0) * 0.035
            u -= max(0.0, dist - 24.0) * 0.22 * (2.0 - tac.directness * 0.18)
            if progress_gain < -2:
                # Direct teams dislike going backwards, as a smooth
                # preference — not the old fixed -1.2 cliff above 1.3,
                # which eliminated recycling options entirely.
                u -= max(0.0, tac.directness - 1.0) * 0.45
            # Through ball: receiver beyond the second-last defender.
            if attack * (mate.pos[0] - last_def_x) > 0 and mate_space > 4.5 \
                    and carrier.eff("vision") > 68:
                u += 1.2 + (carrier.eff("vision") - 70) * 0.04
                kind = "through"
            # Switch of play to the far side.
            if (mate.pos[1] - GOAL_Y) * (carrier.pos[1] - GOAL_Y) < 0 and dist > 24:
                u += 1.1
            if dist > 30:
                kind = "long" if kind == "ground" else kind
                u -= (dist - 30) * 0.05 * (2.0 - tac.directness * 0.16)
                u -= pressure * 1.5
            # Role / instruction / focus-wing receiver bonuses.
            if mate.role in ("advanced_playmaker", "deep_lying_playmaker", "regista"):
                u += 1.0  # playmakers attract the ball in dangerous zones
            if kind == "long" and mate.role == "target_forward":
                u += 1.2  # hit the target man with the long ball
            if mate.instructions.get("move_into_channels"):
                u += 1.0
            if tac.focus_wing == "left" and mate.pos[1] < PITCH_W / 2:
                u += 1.2
            elif tac.focus_wing == "right" and mate.pos[1] > PITCH_W / 2:
                u += 1.2
            elif tac.focus_wing == "middle" and abs(mate.pos[1] - PITCH_W / 2) < 12:
                u += 1.0
            if kind in ("through", "long"):
                if carrier.instructions.get("more_risks"):
                    u *= 1.25
                if carrier.instructions.get("fewer_risks"):
                    u *= 0.7
            u += (carrier.eff("passing") - 70) * 0.02
            if best is None or u > best[0]:
                best = (u, mate, kind)
        return best

    def _cross(self, carrier: Agent) -> None:
        side = carrier.side
        gx, gy = self.goal_point(side)
        attack = self.attack_dir(side)
        box_x = gx - attack * self.rng.uniform(4.0, 9.0)
        targets = [a for a in self.teams[side].on_pitch()
                   if a.group in ("FWD", "MID") and self.progress(side, a.pos[0]) > 82]
        target_agent = None
        if targets:
            target_agent = max(targets, key=lambda a: a.eff("heading") + a.eff("positioning"))
            target = (target_agent.pos[0], target_agent.pos[1])
        else:
            target = (box_x, gy + self.rng.uniform(-5, 5))
        self._make_pass(carrier, target_agent, target=target, kind="cross")

    def _gk_distribution(self, gk: Agent) -> None:
        team = self.teams[gk.side]
        tac = team.tactics
        attack = self.attack_dir(gk.side)
        # Under close pressure the keeper launches it long instead of
        # playing short into a trap.
        _opp, opp_d = self._nearest_opponent(gk)
        if opp_d < 3.5:
            targets = [a for a in team.on_pitch() if a.group in ("FWD", "MID")]
            receiver = max(targets, key=lambda a: self.progress(a.side, a.pos[0])) \
                if targets else None
            if receiver is not None:
                target = (receiver.pos[0] + attack * 4.0, receiver.pos[1])
                self._make_pass(gk, receiver, target=target, kind="long")
                return
        options = [a for a in team.on_pitch() if a.slot in ("CB", "LB", "RB")]
        long_ball = tac.buildup == "long" or (tac.buildup == "mixed" and self.rng.random() < 0.4)
        if long_ball:
            targets = [a for a in team.on_pitch() if a.group in ("FWD", "MID")]
            receiver = max(targets, key=lambda a: self.progress(a.side, a.pos[0])) \
                if targets else None
            if receiver is not None:
                target = (receiver.pos[0] + attack * 4.0, receiver.pos[1])
                self._make_pass(gk, receiver, target=target, kind="long")
                return
        if options:
            receiver = min(options, key=lambda a: self._nearest_opponent(a)[1] * -1)
            self._make_pass(gk, receiver, kind="ground")
            return
        mate, _d = self._nearest_teammate(gk)
        if mate:
            self._make_pass(gk, mate, kind="ground")

    # -- substitutions / situations -------------------------------------------------------

    def _substitute_agent(self, out: Agent, label: str, reason="Fresh legs") -> bool:
        team = self.teams[out.side]
        if team.subs_used >= 5 or not team.bench:
            return False
        group = out.group
        cands = [b for b in team.bench if not b.active]
        if not cands:
            return False
        same_group = [b for b in cands if b.group == group]
        pool = same_group or cands
        incoming = max(pool, key=lambda b: float(b.player.get("rating", 70)))
        if float(incoming.player.get("rating", 70)) < float(out.player.get("rating", 70)) - 9 \
                and reason == "Fresh legs":
            return False
        incoming.active = True
        incoming.pos = out.pos
        incoming.target = out.target
        incoming.base = out.base
        incoming.slot = out.slot
        incoming.idx = out.idx
        incoming.role, incoming.duty = _assign_role(incoming.slot, incoming.attrs)
        incoming.instructions = dict(out.instructions)
        incoming.entered_minute = self.minute
        incoming.stamina = 100.0
        team.agents[out.idx] = incoming
        out.active = False
        team.bench.append(out)
        if self.owner is out:
            self.owner = incoming
        if self.last_passer is out:
            self.last_passer = incoming
        team.subs_used += 1
        team.stats["subs"] += 1
        self.used_copies.append(incoming.player)
        self.emit("substitution", team.name,
                  f"🔄 {label}' Substitution ({team.name}): {incoming.name} replaces {out.name} ({reason})")
        self._bump_momentum(0.01 if out.side == "home" else -0.01)
        return True

    def _maybe_substitute(self, side: str, label: str, tactical=False) -> None:
        team = self.teams[side]
        for _ in range(2):
            if team.subs_used >= 5:
                return
            on_pitch = team.on_pitch()
            tired = sorted((a for a in on_pitch if a.slot != "GK"),
                           key=lambda a: a.stamina)
            if not tired or tired[0].stamina > 58:
                return
            if tactical and self.minute > 68:
                diff = self.teams[side].goals - self.teams[self.other(side)].goals
                if diff < 0:
                    # Chase the game: fresh legs in midfield/attack first.
                    tired.sort(key=lambda a: a.stamina + (0 if a.group in ("MID", "FWD") else 25))
            if not self._substitute_agent(tired[0], label):
                return

    def _situational(self) -> None:
        for side in ("home", "away"):
            team = self.teams[side]
            diff = team.goals - self.teams[self.other(side)].goals
            tac = team.tactics
            if diff < 0 and diff >= -2 and self.minute > 60:
                # Chase respectably when within reach; teams three down do
                # not infinitely open up (that just feeds blowout cascades).
                tac.mentality = _clamp(tac.mentality + 0.15, -1.0, 1.2)
                tac.press = _clamp(tac.press + 0.08, 0.4, 1.6)
            elif diff > 0 and self.minute > 72:
                tac.mentality = _clamp(tac.mentality - 0.2, -2.0, 1.5)
                tac.tempo = max(0.7, tac.tempo * 0.97)

    # -- live tactical changes (Stage 2) ---------------------------------------------------

    def apply_tactics(self, side: str, config=None, roles=None, instructions=None) -> None:
        """Apply a live tactical change to one team (thread-safe enough for
        the UI poll: plain attribute writes between ticks)."""
        team = self.teams[side]
        if config is not None:
            team.tactics = config.copy() if isinstance(config, TacticsConfig) \
                else TacticsConfig.from_dict(config)
        if roles:
            for key, value in roles.items():
                agent = self._agent_by_ref(side, key)
                if agent is None:
                    continue
                if isinstance(value, (list, tuple)):
                    agent.role = str(value[0])
                    if len(value) > 1:
                        agent.duty = str(value[1])
                else:
                    agent.role = str(value)
        if instructions:
            for key, value in instructions.items():
                agent = self._agent_by_ref(side, key)
                if agent is not None and isinstance(value, dict):
                    agent.instructions.update(value)

    def _agent_by_ref(self, side: str, ref):
        agents = self.teams[side].agents
        if isinstance(ref, int) or (isinstance(ref, str) and ref.lstrip("-").isdigit()):
            idx = int(ref)
            return agents[idx] if 0 <= idx < len(agents) else None
        for a in agents:
            if a.name == ref:
                return a
        return None

    # -- coach decisions -----------------------------------------------------------------

    def _run_decision(self, label: str) -> None:
        if not self.decision_templates:
            return
        key = self.rng.choice(list(self.decision_templates.keys()))
        template = self.decision_templates[key]
        options = template["options"]
        managed_name = self.teams[self.managed_side].name
        payload = {
            "key": key, "title": template["title"], "text": template["text"],
            "minute": label,
            "score": f"{self.home_name} {self.teams['home'].goals} - {self.teams['away'].goals} {self.away_name}",
            "teams": (self.home_name, self.away_name),
            "options": [{"text": o["text"], "effect": o["effect"]} for o in options],
        }
        choice = None
        if self.choice_callback is not None:
            try:
                choice = self.choice_callback(payload)
            except Exception:
                choice = None
        try:
            idx = int(choice) - 1 if choice is not None else self.rng.randrange(len(options))
        except (TypeError, ValueError):
            idx = self.rng.randrange(len(options))
        idx = max(0, min(len(options) - 1, idx))
        chosen = options[idx]
        eff = chosen.get("effect") or {}
        self.emit("decision", managed_name,
                  f"⚡ {label}' {template['title']}: {template['text']} → You chose: {chosen['text']}")
        self._bump_momentum(eff.get("momentum", 0))
        self.quality_adj += float(eff.get("shot_quality", 0)) + float(eff.get("threshold", 0)) * 1.5
        self.keeper_adj += float(eff.get("keeper", 0))
        # Momentum also nudges the managed team's intent briefly.
        tac = self.teams[self.managed_side].tactics
        if eff.get("momentum", 0) > 0:
            tac.tempo = _clamp(tac.tempo + 0.05, 0.6, 1.6)
        if eff.get("injury_risk") and self.rng.random() < float(eff["injury_risk"]):
            pool = self.teams[self.managed_side].on_pitch()
            if pool:
                victim = self.rng.choice(pool)
                self.emit("injury", managed_name,
                          f"🤕 {label}' Injury worsens — {victim.name} cannot continue!")
                self._substitute_agent(victim, label, reason="Injury")
        if self.ball_state not in ("restart",):
            if "penalty" in eff:
                self._penalty(self.managed_side)
            elif "corner" in eff:
                self._corner(self.managed_side)
            elif "free_kick" in eff:
                carrier = self.owner
                spot = carrier.pos if carrier is not None else (PITCH_L / 2, GOAL_Y)
                self._free_kick(self.managed_side, spot)

    # -- full-time / result ------------------------------------------------------------------

    def _fulltime(self) -> None:
        if self.done:
            return
        self.done = True
        home, away = self.teams["home"], self.teams["away"]
        total_ticks = max(1, self.tick_count)
        home_poss = round(home.stats["possession_ticks"] / total_ticks * 100)
        poss_minutes = {"home": home_poss, "away": 100 - home_poss}
        label = self.minute_label()
        self.emit("stats", None,
                  f"📊 Full-time stats — Possession: {self.home_name} {home_poss}%–{100 - home_poss}% {self.away_name} • "
                  f"Shots (on target): {home.stats['shots']}({home.stats['on_target']})–{away.stats['shots']}({away.stats['on_target']}) • "
                  f"xG: {home.stats['xg']:.2f}–{away.stats['xg']:.2f} • "
                  f"Cards: {home.stats['yellow_cards']}Y/{home.stats['red_cards']}R – "
                  f"{away.stats['yellow_cards']}Y/{away.stats['red_cards']}R", label)
        self.emit("stats", None,
                  f"📊 Passing: {home.stats['passes_comp']}/{home.stats['passes_att']} – "
                  f"{away.stats['passes_comp']}/{away.stats['passes_att']} • "
                  f"Tackles won: {home.stats['tackles_won']}–{away.stats['tackles_won']} • "
                  f"Saves: {home.stats['saves']}–{away.stats['saves']}", label)
        self.emit("fulltime", None,
                  f"🏁 Full-time: {self.home_name} {home.goals}–{away.goals} {self.away_name}", label)
        self._possession = poss_minutes

    def result(self, prediction=None) -> DetailedMatchResult:
        for _agent_id, _rec in list(self._pending_reception.items()):
            _rec["next_action"] = _rec.get("next_action") or "other"
            _rec["action_dt"] = round(self.clock_sec - _rec["clock"], 2)
        self._pending_reception.clear()
        self._close_loose_episode("unresolved")
        home, away = self.teams["home"], self.teams["away"]
        total_ticks = max(1, self.tick_count)
        home_poss = round(home.stats["possession_ticks"] / total_ticks * 100)
        stats = {"home": {**home.stats, "possession": home_poss,
                          "possession_minutes": home_poss},
                 "away": {**away.stats, "possession": 100 - home_poss,
                          "possession_minutes": 100 - home_poss}}
        return DetailedMatchResult(
            home_goals=home.goals, away_goals=away.goals, events=self.events,
            stats=stats, prediction=prediction,
            scorer_records=self.scorer_records, used_copies=self.used_copies)

    def player_stats(self) -> dict:
        """Per-player accumulated stats keyed by (side, name)."""
        out = {}
        for side in ("home", "away"):
            team = self.teams[side]
            everyone = list(team.agents) + list(team.bench)
            for a in everyone:
                out[(side, a.name)] = dict(a.stats)
        return out


def simulate_match_spatial(home_players, away_players, home_name="Home", away_name="Away",
                           home_formation="4-3-3", away_formation="4-3-3",
                           managed_team=None, choice_callback=None, decision_templates=None,
                           rng: random.Random | None = None, on_event=None,
                           on_snapshot=None, pace_fn=None, duration_minutes: float = 90.0,
                           home_tactics: TacticsConfig | None = None,
                           away_tactics: TacticsConfig | None = None,
                           tactics_poll=None) -> DetailedMatchResult:
    """Run a full spatial match and return a classic-compatible result.

    ``pace_fn`` (optional) returns a speed multiplier (0 = hold): when
    given, the loop sleeps between ticks so snapshots stream in real time
    for the live screens; headless callers simply omit it.
    """
    rng = rng or random.Random()
    match = SpatialMatch(
        home_players, away_players, home_name, away_name,
        home_formation=home_formation, away_formation=away_formation,
        home_tactics=home_tactics, away_tactics=away_tactics,
        managed_team=managed_team, choice_callback=choice_callback,
        decision_templates=decision_templates, rng=rng, on_event=on_event,
        duration_minutes=duration_minutes)
    prediction = predict_match(home_players, away_players,
                               home_formation, away_formation)
    hp, ap = prediction.home_profile, prediction.away_profile
    match.emit("prediction", home_name,
               f"📊 Pre-match prediction: {home_name} {prediction.home_win:.0%} • "
               f"Draw {prediction.draw:.0%} • {away_name} {prediction.away_win:.0%} "
               f"(expected xG {prediction.home_xg:.2f}–{prediction.away_xg:.2f}, "
               f"most likely {prediction.likely_score[0]}-{prediction.likely_score[1]})", "0")
    match.emit("prediction", None,
               f"Ratings — {home_name}: Attack {hp['attack']:.1f} • Midfield {hp['midfield']:.1f} • "
               f"Defense {hp['defense']:.1f} • GK {hp['goalkeeper']:.1f}   |   "
               f"{away_name}: Attack {ap['attack']:.1f} • Midfield {ap['midfield']:.1f} • "
               f"Defense {ap['defense']:.1f} • GK {ap['goalkeeper']:.1f}", "0")
    match.emit("kickoff", None, f"🏟️ Kick-off! {home_name} vs {away_name}", "1")
    match._kickoff("home", delay=1.2)

    tick = 0
    while not match.done:
        # Live tactical changes from the UI arrive via the poll callable:
        # returns (config, roles, instructions) for the managed team or None.
        if tactics_poll is not None and tick % 10 == 0:
            try:
                update = tactics_poll()
            except Exception:
                update = None
            if update:
                cfg, roles, instructions = (list(update) + [None, None, None])[:3]
                match.apply_tactics(match.managed_side, cfg, roles, instructions)
        snap = match.step(DT)
        tick += 1
        if on_snapshot is not None and tick % 2 == 0:
            try:
                on_snapshot(snap)
            except Exception:
                pass
        if pace_fn is not None:
            speed = pace_fn()
            while speed == 0:
                time.sleep(0.04)
                speed = pace_fn()
            time.sleep(DT / (30.0 * max(0.25, float(speed))))
        if tick > 400000:  # absolute safety against pathological loops
            match._fulltime()
            break
    result = match.result(prediction)
    result.shot_telemetry = match.shot_telemetry
    result.loose_episodes = match.loose_episodes
    result.reception_telemetry = match.reception_telemetry
    return result
