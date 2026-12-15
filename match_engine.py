"""Detailed match simulation engine (reworked).

Pure, attribute-driven minute-by-minute simulation used by the legacy
CLI detailed matches, the TUI dashboard detailed flow, and tournament
detailed matches. No printing, sleeping or input happens here: the
caller supplies squads and optionally receives events via ``on_event``
and makes in-match decisions via ``choice_callback``.

Model summary
-------------
* Starting XIs are resolved from the squad's ``is_starting`` /
  ``formation_position`` flags (injured players replaced, then best-fit
  by exact position -> position group -> any player).
* Every player has an *effective rating* per minute: base rating
  adjusted for age curve, morale, potential gap (young players),
  out-of-position penalty and minutes-played fatigue.
* Team profiles (attack / midfield / defence / goalkeeper) are
  position-weighted averages of the XI's effective ratings.
* Pre-match prediction is analytic: expected goals from attack-vs-
  defence and midfield differentials (home advantage included), then
  exact Poisson win/draw/loss probabilities.
* The minute loop consumes those profiles: possession duels from
  midfield + momentum + numerical advantage, chance creation from
  attack-vs-defence, shot quality from shooter-vs-keeper ratings and
  chance type (buildup/counter/cross/long-shot/set-piece/penalty),
  cards (incl. second-yellow reds), injuries and fatigue-driven
  substitutions. Decisions (templates supplied by the caller) appear
  2-3 times per match and feed momentum/quality/keeper/set-piece
  effects for the managed team.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from tui.pitch_view import formation_slots

POSITION_GROUPS = {
    "GK": "GK",
    "CB": "DEF", "LB": "DEF", "RB": "DEF",
    "CDM": "MID", "CM": "MID", "CAM": "MID", "LM": "MID", "RM": "MID",
    "ST": "FWD", "LW": "FWD", "RW": "FWD", "CF": "FWD",
}
_ATTACK_SLOTS = {"ST", "CF", "LW", "RW"}
_MID_SLOTS = {"CDM", "CM", "CAM", "LM", "RM"}
_DEF_SLOTS = {"CB", "LB", "RB"}
_SHOOTER_FACTOR = {"ST": 1.6, "CF": 1.6, "LW": 1.3, "RW": 1.3, "CAM": 1.15,
                   "CM": 0.65, "LM": 0.85, "RM": 0.85, "CDM": 0.45,
                   "CB": 0.3, "LB": 0.4, "RB": 0.4, "GK": 0.05}
_CHANCE_TYPES = [
    # (type, weight, base xG)
    ("buildup", 0.56, 0.13),
    ("counter", 0.14, 0.30),
    ("cross", 0.12, 0.16),
    ("long_shot", 0.10, 0.05),
    ("free_kick", 0.05, 0.14),
    ("corner", 0.03, 0.15),
]


@dataclass
class MatchEvent:
    minute: str
    kind: str
    team: str | None
    text: str
    data: dict = field(default_factory=dict)  # live snapshot: score/xG/possession/momentum


@dataclass
class MatchPrediction:
    home_xg: float
    away_xg: float
    home_win: float
    draw: float
    away_win: float
    likely_score: tuple
    home_profile: dict
    away_profile: dict


@dataclass
class DetailedMatchResult:
    home_goals: int
    away_goals: int
    events: list
    stats: dict
    prediction: MatchPrediction
    scorer_records: list = field(default_factory=list)  # (side, scorer_copy, assister_copy)
    used_copies: list = field(default_factory=list)     # every copy that entered the pitch

    @property
    def lines(self) -> list[str]:
        return [line for event in self.events for line in event.text.splitlines()]


def _slot_group(slot: str) -> str:
    return POSITION_GROUPS.get(slot, "MID")


def _base_attrs(player: dict) -> None:
    player.setdefault("name", "Unknown")
    player.setdefault("position", "CM")
    player.setdefault("rating", 70)
    player.setdefault("age", 25)
    player.setdefault("morale", 60)


def _fatigue_penalty(player: dict, minutes_played: float) -> float:
    if minutes_played <= 55:
        return 0.0
    age = player.get("age", 25) or 25
    per_min = 0.10 if age >= 31 else 0.07 if age >= 27 else 0.05
    return min(4.0, (minutes_played - 55) * per_min)


def effective_rating(player: dict, slot: str | None = None, minutes_played: float = 0) -> float:
    """One player's rating right now, given slot fit and fatigue."""
    _base_attrs(player)
    rating = float(player["rating"])
    age = player.get("age", 25) or 25
    if age >= 34:
        rating -= 3.0
    elif age >= 32:
        rating -= 2.0
    elif age >= 30:
        rating -= 1.0
    elif age <= 19:
        rating -= 1.0
    morale = float(player.get("morale", 60) or 60)
    rating += max(-2.4, min(2.4, (morale - 60) * 0.04))
    potential = player.get("potential")
    if potential and age <= 23:
        rating += min(1.5, max(0.0, (float(potential) - float(player["rating"])) * 0.08))
    if slot:
        if slot == player["position"]:
            pass
        elif _slot_group(slot) == _slot_group(player["position"]):
            rating -= 2.0
        elif slot == "GK" or player["position"] == "GK":
            rating -= 8.0
        else:
            rating -= 5.0
    rating -= _fatigue_penalty(player, minutes_played)
    return max(40.0, min(99.0, rating))


def resolve_starting_xi(players: list[dict], formation: str = "4-3-3") -> list[dict]:
    """Copies of the starting XI in slot order (``_slot`` attached).

    Respects existing ``is_starting``/``formation_position`` flags,
    excludes injured players when replacements exist, then fills by
    exact position -> position group -> any player (best rating first).
    """
    slots = formation_slots(formation)[:11]
    copies = []
    for p in players:
        c = dict(p)
        _base_attrs(c)
        c["_source"] = p
        copies.append(c)
    pool = [c for c in copies if not c.get("injury_days")]
    if len(pool) < len(slots):
        pool = copies[:]  # not enough fit players: injured included as last resort

    assigned: list[dict | None] = [None] * len(slots)
    used: set[int] = set()

    def take(player):
        used.add(id(player))
        return player

    def best(candidates):
        return max(candidates, key=lambda p: (float(p["rating"]), p["name"])) if candidates else None

    # 1) Respect an existing XI (is_starting + formation_position).
    for i, slot in enumerate(slots):
        for c in pool:
            if id(c) in used:
                continue
            if c.get("is_starting") and c.get("formation_position") == slot:
                assigned[i] = take(c)
                break
    # 2) Exact position, then group, then anyone.
    for pass_no in range(3):
        for i, slot in enumerate(slots):
            if assigned[i] is not None:
                continue
            if pass_no == 0:
                cands = [c for c in pool if id(c) not in used and
                         (c["position"] == slot or (slot == "CF" and c["position"] == "ST"))]
            elif pass_no == 1:
                cands = [c for c in pool if id(c) not in used and _slot_group(c["position"]) == _slot_group(slot)]
            else:
                cands = [c for c in pool if id(c) not in used]
            chosen = best(cands)
            if chosen is not None:
                assigned[i] = take(chosen)
    xi = []
    for slot, player in zip(slots, assigned):
        if player is not None:
            player["_slot"] = slot
            xi.append(player)
    return xi


def bench_players(players: list[dict], xi: list[dict]) -> list[dict]:
    xi_source_ids = {id(p.get("_source")) for p in xi}
    bench = []
    for p in players:
        if id(p) not in xi_source_ids:
            c = dict(p)
            _base_attrs(c)
            c["_source"] = p
            c["_slot"] = None
            bench.append(c)
    return bench


def team_profile(xi: list[dict], minute: float = 0, entered_at: dict | None = None) -> dict:
    """Position-weighted line ratings from the current XI at ``minute``."""
    entered_at = entered_at or {}

    def eff(player):
        return effective_rating(player, player.get("_slot"), minute - entered_at.get(id(player), 0))

    def weighted(items):
        total_w = sum(w for _, w in items)
        if not total_w:
            return 70.0
        return sum(v * w for v, w in items) / total_w

    attack_items, mid_items, def_items = [], [], []
    gk_rating = 70.0
    for p in xi:
        slot = p.get("_slot") or p["position"]
        value = eff(p)
        if slot in _ATTACK_SLOTS:
            attack_items.append((value, 1.3 if slot in ("ST", "CF") else 1.15))
        if slot == "CAM":
            attack_items.append((value, 0.7))
            mid_items.append((value, 1.2))
        elif slot in _MID_SLOTS:
            mid_items.append((value, 1.1 if slot in ("CDM", "CM") else 1.0))
        if slot in _DEF_SLOTS:
            def_items.append((value, 0.9 if slot in ("LB", "RB") else 1.0))
        if slot == "GK":
            def_items.append((value, 1.25))
            gk_rating = value
    overall = weighted([(eff(p), 1.0) for p in xi]) if xi else 70.0
    return {
        "attack": weighted(attack_items) if attack_items else overall,
        "midfield": weighted(mid_items) if mid_items else overall,
        "defense": weighted(def_items) if def_items else overall,
        "goalkeeper": gk_rating,
        "overall": overall,
        "count": len(xi),
    }


def _poisson_pmf(lam: float, max_goals: int = 10) -> list[float]:
    probs = []
    p = math.exp(-lam)
    probs.append(p)
    for k in range(1, max_goals + 1):
        p *= lam / k
        probs.append(p)
    total = sum(probs) or 1.0
    return [x / total for x in probs]


def predict_match(home_players, away_players, home_formation="4-3-3",
                  away_formation="4-3-3") -> MatchPrediction:
    """Analytic pre-match prediction from XI line ratings (Poisson xG)."""
    home_xi = resolve_starting_xi(home_players, home_formation)
    away_xi = resolve_starting_xi(away_players, away_formation)
    hp = team_profile(home_xi, 0)
    ap = team_profile(away_xi, 0)

    def lam(att, opp_def, mid_diff, base):
        value = base * math.exp(0.034 * (att - opp_def) + 0.012 * mid_diff)
        return max(0.12, min(4.2, value))

    home_xg = lam(hp["attack"], ap["defense"], hp["midfield"] - ap["midfield"], 1.30) * 1.06
    away_xg = lam(ap["attack"], hp["defense"], ap["midfield"] - hp["midfield"], 1.15)
    home_xg = max(0.12, min(4.2, home_xg))
    hp_probs = _poisson_pmf(home_xg)
    ap_probs = _poisson_pmf(away_xg)
    home_win = draw = away_win = 0.0
    likely = (0, 0)
    best_p = -1.0
    for h_goals, h_p in enumerate(hp_probs):
        for a_goals, a_p in enumerate(ap_probs):
            p = h_p * a_p
            if h_goals > a_goals:
                home_win += p
            elif h_goals == a_goals:
                draw += p
            else:
                away_win += p
            if p > best_p:
                best_p = p
                likely = (h_goals, a_goals)
    return MatchPrediction(
        home_xg=home_xg, away_xg=away_xg, home_win=home_win, draw=draw,
        away_win=away_win, likely_score=likely,
        home_profile=hp, away_profile=ap,
    )


def _poisson_sample(lam: float, rng) -> int:
    """Sample from Poisson(lam) (Knuth; lam is small here)."""
    if lam <= 0:
        return 0
    limit = math.exp(-lam)
    k = 0
    p = 1.0
    while True:
        k += 1
        p *= rng.random()
        if p <= limit:
            return k - 1


def sample_quick_score(home_players, away_players, home_formation="4-3-3",
                       away_formation="4-3-3", rng=None):
    """Fast scoreline sampled from the prediction model's xG lambdas.

    Used for mass simulations (full-season sims, AI fixtures) where the
    minute-by-minute detailed loop would be too slow, while staying
    statistically consistent with the detailed engine: same XI-based
    line ratings, same home advantage, same Poisson outcome model.
    Returns ``(home_goals, away_goals, prediction)``.
    """
    r = rng if rng is not None else random
    prediction = predict_match(home_players, away_players, home_formation, away_formation)
    return (_poisson_sample(prediction.home_xg, r),
            _poisson_sample(prediction.away_xg, r), prediction)


def _get(player, key, default=None):
    if isinstance(player, dict):
        return player.get(key, default)
    return getattr(player, key, default)


def pick_scorers(players, goals: int, rng=None) -> list[dict]:
    """Sample goalscorers (with minutes) for ``goals`` team goals.

    Weighted by rating^2 x position factor over the starting XI --
    mirrors the detailed engine's shooter selection, so season
    summaries list plausible scorers for quick-simmed matches.
    """
    if goals <= 0:
        return []
    r = rng if rng is not None else random
    xi = resolve_starting_xi(list(players), "4-3-3")
    if not xi:
        return []
    scored = []
    for _ in range(goals):
        weights = [(float(_get(p, "rating", 70)) ** 2) * _SHOOTER_FACTOR.get(_get(p, "position", "CM"), 0.6)
                   for p in xi]
        scorer = r.choices(xi, weights=weights, k=1)[0]
        assist_name = None
        if r.random() < 0.75:
            others = [p for p in xi if _get(p, "name") != _get(scorer, "name")
                      and _get(p, "position") in ("CAM", "CM", "CDM", "LM", "RM", "LW", "RW", "ST", "CF")]
            if others:
                assist_name = _get(r.choices(
                    others, weights=[float(_get(p, "rating", 70)) ** 1.5 for p in others], k=1)[0],
                    "name", "Unknown")
        scored.append({"name": _get(scorer, "name", "Unknown"), "minute": r.randint(1, 90),
                       "assist_name": assist_name})
    return sorted(scored, key=lambda s: s["minute"])


def find_squad(real_squads: dict, team_name: str) -> list[dict]:
    """First squad list for ``team_name`` across all leagues (engine lookup)."""
    for clubs in real_squads.values():
        if team_name in clubs:
            return clubs[team_name]
    raise ValueError(f"Team not found in squad data: {team_name!r}")


def _bar(pct: float, width: int = 20) -> str:
    filled = int(round(pct * width))
    return "█" * filled + "░" * (width - filled)


class _Side:
    def __init__(self, name, players, formation):
        self.name = name
        self.formation = formation
        self.xi = resolve_starting_xi(players, formation)
        self.bench = bench_players(players, self.xi)
        self.entered_at = {id(p): 0 for p in self.xi}
        self.goals = 0
        self.scorers = []
        self.stats = {"shots": 0, "on_target": 0, "xg": 0.0, "possession_minutes": 0,
                      "corners": 0, "yellow_cards": 0, "red_cards": 0, "subs": 0}
        self.yellow_counts: dict[int, int] = {}
        self.off_ids: set[int] = set()  # sent off / injured off (copy ids)

    def on_pitch(self):
        return [p for p in self.xi if id(p) not in self.off_ids]

    def profile(self, minute):
        return team_profile(self.on_pitch(), minute, self.entered_at)

    def pick_weighted(self, rng, predicate=None, weight_fn=None):
        pool = [p for p in self.on_pitch() if predicate is None or predicate(p)]
        if not pool:
            return None
        weights = [(weight_fn(p) if weight_fn else 1.0) for p in pool]
        return rng.choices(pool, weights=weights, k=1)[0]


def simulate_match_detailed(home_players, away_players, home_name="Home", away_name="Away",
                            home_formation="4-3-3", away_formation="4-3-3",
                            managed_team=None, choice_callback=None, decision_templates=None,
                            rng: random.Random | None = None, on_event=None,
                            is_final: bool = False) -> DetailedMatchResult:
    """Simulate one match minute by minute and return structured result.

    ``choice_callback(event_dict) -> int | None`` is called for manager
    decision events (1-based option index, like the legacy
    ``choose_match_event`` protocol). ``on_event(event)`` is invoked for
    every commentary event as it happens (used by the CLI adapter to
    print live). Player dicts are copied internally; the caller's
    dicts are never mutated here (post-match morale/counter updates
    are the caller's job, using ``scorer_records``/``used_copies``).
    """
    rng = rng or random.Random()
    prediction = predict_match(home_players, away_players, home_formation, away_formation)
    home = _Side(home_name, home_players, home_formation)
    away = _Side(away_name, away_players, away_formation)
    sides = {"home": home, "away": away}
    managed_side = "away" if managed_team == away_name else "home"
    events: list[MatchEvent] = []
    scorer_records: list = []
    used_copies: list = list(home.xi) + list(away.xi)
    momentum = 0.0  # home-positive, roughly [-1, 1]
    quality_adj = 0.0  # managed-team chance quality from decisions
    keeper_adj = 0.0   # managed keeper form from decisions

    def emit(kind, team_name, text, minute_label):
        event = MatchEvent(minute=minute_label, kind=kind, team=team_name, text=text, data={
            "momentum": momentum,
            "home_goals": home.goals, "away_goals": away.goals,
            "home_xg": round(home.stats["xg"], 2), "away_xg": round(away.stats["xg"], 2),
            "home_possession_minutes": home.stats["possession_minutes"],
            "away_possession_minutes": away.stats["possession_minutes"],
        })
        events.append(event)
        if on_event is not None:
            try:
                on_event(event)
            except Exception:
                pass
        return event

    def eff_of(side: _Side, player, minute):
        return effective_rating(player, player.get("_slot"), minute - side.entered_at.get(id(player), 0))

    def pick_shooter(side: _Side, minute, taker_flag=None):
        if taker_flag:
            flagged = [p for p in side.on_pitch() if p.get(taker_flag)]
            if flagged:
                return max(flagged, key=lambda p: eff_of(side, p, minute))
        return side.pick_weighted(
            rng,
            weight_fn=lambda p: (eff_of(side, p, minute) ** 2) * _SHOOTER_FACTOR.get(p["position"], 0.6))

    def pick_assister(side: _Side, shooter, minute):
        return side.pick_weighted(
            rng,
            predicate=lambda p: p["name"] != shooter["name"] and p["position"] in
            ("CAM", "CM", "CDM", "LM", "RM", "LW", "RW", "ST", "CF"),
            weight_fn=lambda p: eff_of(side, p, minute) ** 1.5)

    def substitute(side: _Side, out_player, minute, label, reason):
        slot = out_player.get("_slot")
        candidates = [p for p in side.bench
                      if id(p) not in side.off_ids and not side.entered_at.get(id(p))
                      and (p.group if "group" in p else POSITION_GROUPS.get(p["position"], "MID"))
                      == POSITION_GROUPS.get(slot, "MID")]
        if not candidates:
            candidates = [p for p in side.bench if not side.entered_at.get(id(p))]
        if not candidates:
            return None
        sub = max(candidates, key=lambda p: float(p["rating"]))
        sub["_slot"] = slot
        side.bench.remove(sub)
        slot_idx = next(i for i, p in enumerate(side.xi) if p is out_player)
        side.xi[slot_idx] = sub
        side.entered_at[id(sub)] = minute
        side.off_ids.add(id(out_player))
        side.stats["subs"] += 1
        used_copies.append(sub)
        emit("substitution", side.name,
             f"🔄 {label}' {reason}: {sub['name']} replaces {out_player['name']} ({side.name})", label)
        return sub

    def resolve_chance(side_key, minute, label, forced_type=None, taker_flag=None):
        side = sides[side_key]
        opp = sides["away" if side_key == "home" else "home"]
        opp_profile = opp.profile(minute)
        side_profile = side.profile(minute)
        shooter = pick_shooter(side, minute, taker_flag=taker_flag)
        if shooter is None:
            return
        if forced_type:
            chance_type = forced_type
            base_xg = {"penalty": 0.76, "free_kick": 0.15, "corner": 0.16}.get(forced_type, 0.13)
        else:
            types = [(t[0], t[1], t[2]) for t in _CHANCE_TYPES]
            chance_type = rng.choices(types, weights=[t[1] for t in types], k=1)[0][0]
            base_xg = next(t[2] for t in _CHANCE_TYPES if t[0] == chance_type)
        shooter_eff = eff_of(side, shooter, minute)
        keeper_eff = opp_profile["goalkeeper"]
        xg = base_xg * math.exp(0.020 * (shooter_eff - keeper_eff)) \
            * math.exp(0.008 * (side_profile["attack"] - opp_profile["defense"]))
        if side_key == managed_side:
            xg *= math.exp(max(-0.35, min(0.35, quality_adj)))
        else:
            xg *= max(0.7, min(1.15, 1.0 - keeper_adj))
        xg = max(0.01, min(0.96, xg))
        side.stats["shots"] += 1
        side.stats["xg"] += xg
        if chance_type in ("cross", "corner", "free_kick"):
            side.stats["corners"] += 1
        assister = None
        if chance_type not in ("long_shot", "penalty") and rng.random() < 0.75:
            assister = pick_assister(side, shooter, minute)
        if rng.random() < xg:
            side.goals += 1
            side.stats["on_target"] += 1
            side.scorers.append((label, shooter, assister))
            scorer_records.append((side_key, shooter, assister))
            sign = 1 if side_key == "home" else -1
            nonlocal_momentum = sign * 0.35
            _bump_momentum(nonlocal_momentum)
            assist_text = f" (assist: {assister['name']})" if assister else ""
            emit("goal", side.name,
                 f"⚽ {label}' GOOOAL! {shooter['name']} scores for {side.name}!{assist_text}  "
                 f"Score: {home_name} {home.goals}–{away.goals} {away_name}", label)
        elif rng.random() < max(0.2, min(0.9, 0.25 + xg * 1.6)):
            side.stats["on_target"] += 1
            keeper = next((p for p in opp.on_pitch() if p.get("_slot") == "GK"), None)
            keeper_name = keeper["name"] if keeper else "the keeper"
            emit("save", side.name,
                 f"🧤 {label}' Great save! {keeper_name} denies {shooter['name']}", label)
            _bump_momentum((0.08 if side_key == "home" else -0.08))
        else:
            emit("miss", side.name,
                 f"📌 {label}' {shooter['name']} fires {'over' if rng.random() < 0.5 else 'wide'} — let off for {opp.name}", label)

    def _bump_momentum(delta):
        nonlocal momentum
        momentum = max(-1.0, min(1.0, momentum + delta))

    def run_decision(minute, label):
        nonlocal quality_adj, keeper_adj
        if not decision_templates:
            return
        key = rng.choice(list(decision_templates.keys()))
        template = decision_templates[key]
        options = template["options"]
        payload = {
            "key": key, "title": template["title"], "text": template["text"],
            "minute": label, "score": f"{home_name} {home.goals} - {away.goals} {away_name}",
            "teams": (home_name, away_name),
            "options": [{"text": o["text"], "effect": o["effect"]} for o in options],
        }
        choice = None
        if choice_callback is not None:
            try:
                choice = choice_callback(payload)
            except Exception:
                choice = None
        try:
            idx = int(choice) - 1 if choice is not None else rng.randrange(len(options))
        except (TypeError, ValueError):
            idx = rng.randrange(len(options))
        idx = max(0, min(len(options) - 1, idx))
        chosen = options[idx]
        eff = chosen["effect"] or {}
        managed = sides[managed_side]
        emit("decision", managed.name,
             f"⚡ {label}' {template['title']}: {template['text']} → You chose: {chosen['text']}", label)
        _bump_momentum(eff.get("momentum", 0))
        quality_adj += eff.get("shot_quality", 0) + eff.get("threshold", 0) * 1.5
        keeper_adj += eff.get("keeper", 0)
        if eff.get("injury_risk") and rng.random() < eff["injury_risk"]:
            on_pitch = managed.on_pitch()
            if on_pitch:
                victim = rng.choice(on_pitch)
                _bump_momentum(-0.15 if managed_side == "home" else 0.15)
                emit("injury", managed.name,
                     f"🤕 {label}' Injury worsens — {victim['name']} cannot continue!", label)
                substitute(managed, victim, minute, label, "Injury")
        if "penalty" in eff:
            resolve_chance(managed_side, minute, label, forced_type="penalty", taker_flag="penalty_taker")
        if "free_kick" in eff:
            resolve_chance(managed_side, minute, label, forced_type="free_kick", taker_flag="free_kick_taker")
        if "corner" in eff:
            resolve_chance(managed_side, minute, label, forced_type="corner", taker_flag="corner_taker")

    # Pre-match prediction header.
    hp, ap = prediction.home_profile, prediction.away_profile
    emit("prediction", home_name,
         f"📊 Pre-match prediction: {home_name} {prediction.home_win:.0%} • "
         f"Draw {prediction.draw:.0%} • {away_name} {prediction.away_win:.0%} "
         f"(expected xG {prediction.home_xg:.2f}–{prediction.away_xg:.2f}, "
         f"most likely {prediction.likely_score[0]}-{prediction.likely_score[1]})", "0")
    emit("prediction", None,
         f"Ratings — {home_name}: Attack {hp['attack']:.1f} • Midfield {hp['midfield']:.1f} • "
         f"Defense {hp['defense']:.1f} • GK {hp['goalkeeper']:.1f}   |   "
         f"{away_name}: Attack {ap['attack']:.1f} • Midfield {ap['midfield']:.1f} • "
         f"Defense {ap['defense']:.1f} • GK {ap['goalkeeper']:.1f}", "0")
    emit("kickoff", None, f"🏟️ Kick-off! {home_name} vs {away_name}", "1")

    decision_minutes = set()
    if decision_templates:
        decision_minutes = set(rng.sample(range(6, 89), k=rng.randint(2, 3)))
    fired_decisions: set[int] = set()
    first_half_stop = rng.randint(1, 3)
    second_half_stop = rng.randint(2, 5)
    tokens = [(m, str(m)) for m in range(1, 46)] + \
        [(45, f"45+{i}") for i in range(1, first_half_stop + 1)] + \
        [(m, str(m)) for m in range(46, 91)] + \
        [(90, f"90+{i}") for i in range(1, second_half_stop + 1)]

    for minute, label in tokens:
        if minute in decision_minutes and minute not in fired_decisions:
            fired_decisions.add(minute)
            run_decision(minute, label)

        home_profile = home.profile(minute)
        away_profile = away.profile(minute)
        numerical = len(home.on_pitch()) - len(away.on_pitch())
        logit = 0.040 * (home_profile["midfield"] - away_profile["midfield"]) \
            + 0.10 + momentum * 0.55 + numerical * 0.25
        p_home_phase = 1.0 / (1.0 + math.exp(-logit))
        phase_key = "home" if rng.random() < p_home_phase else "away"
        sides[phase_key].stats["possession_minutes"] += 1

        phase = sides[phase_key]
        opp_profile = away_profile if phase_key == "home" else home_profile
        phase_profile = home_profile if phase_key == "home" else away_profile
        p_chance = 0.175 * math.exp(0.010 * (phase_profile["attack"] - opp_profile["defense"])) \
            * math.exp(0.004 * (phase_profile["midfield"] - opp_profile["midfield"]))
        trailing = (phase.goals < (away.goals if phase_key == "home" else home.goals))
        leading = (phase.goals > (away.goals if phase_key == "home" else home.goals))
        if trailing and minute >= 60:
            p_chance *= 1.18
        if leading and minute >= 75:
            p_chance *= 0.9
        p_chance = max(0.04, min(0.30, p_chance))
        if rng.random() < p_chance:
            resolve_chance(phase_key, minute, label)

        # Cards (fouls by either side each minute).
        for side_key, side in (("home", home), ("away", away)):
            opp_goals = away.goals if side_key == "home" else home.goals
            frustration = 1.25 if (side.goals < opp_goals and minute >= 70) else 1.0
            if rng.random() < 0.042 * frustration:
                offender = side.pick_weighted(
                    rng,
                    weight_fn=lambda p: float(effective_rating(p, p.get("_slot"), minute - side.entered_at.get(id(p), 0))) ** 1.5
                    * (1.3 if p.get("_slot") in _DEF_SLOTS or p.get("_slot") in ("CDM", "CM") else 0.7))
                if offender is not None:
                    count_before = side.yellow_counts.get(id(offender), 0)
                    if count_before >= 1:
                        side.off_ids.add(id(offender))
                        side.stats["red_cards"] += 1
                        emit("red_card", side.name,
                             f"🟥 {label}' Second yellow! {offender['name']} is sent off ({side.name} down to {len(side.on_pitch())})", label)
                    else:
                        side.yellow_counts[id(offender)] = 1
                        side.stats["yellow_cards"] += 1
                        emit("yellow_card", side.name,
                             f"🟨 {label}' Yellow card for {offender['name']} ({side.name})", label)
            if rng.random() < 0.0008:
                offender = side.pick_weighted(rng)
                if offender is not None and id(offender) not in side.off_ids:
                    side.off_ids.add(id(offender))
                    side.stats["red_cards"] += 1
                    emit("red_card", side.name,
                         f"🟥 {label}' Straight red! {offender['name']} is sent off ({side.name})", label)

        # Injuries.
        for side in (home, away):
            if rng.random() < 0.0016:
                victim = side.pick_weighted(rng)
                if victim is not None:
                    emit("injury", side.name, f"🤕 {label}' {victim['name']} is injured!", label)
                    substitute(side, victim, minute, label, "Injury")

        # Fatigue-driven substitutions.
        if minute in (60, 70, 80):
            for side in (home, away):
                for player in list(side.on_pitch()):
                    played = minute - side.entered_at.get(id(player), 0)
                    if _fatigue_penalty(player, played) >= 2.0:
                        slot_group = POSITION_GROUPS.get(player.get("_slot") or player["position"], "MID")
                        bench_candidates = [p for p in side.bench
                                            if not side.entered_at.get(id(p))
                                            and POSITION_GROUPS.get(p["position"], "MID") == slot_group
                                            and p["rating"] >= player["rating"] - 3]
                        if bench_candidates:
                            substitute(side, player, minute, label, "Fresh legs")
                        break

        momentum *= 0.985

        if label == f"45+{first_half_stop}":
            emit("halftime", None,
                 f"⏸️ Half-time: {home_name} {home.goals}–{away.goals} {away_name}", label)

    total_minutes = first_half_stop + second_half_stop + 90
    home_poss = round(home.stats["possession_minutes"] / total_minutes * 100) if total_minutes else 50
    stats = {
        "home": {**home.stats, "possession": home_poss},
        "away": {**away.stats, "possession": 100 - home_poss},
    }
    emit("stats", None,
         f"📊 Full-time stats — Possession: {home_name} {home_poss}%–{100 - home_poss}% {away_name} • "
         f"Shots (on target): {home.stats['shots']}({home.stats['on_target']})–{away.stats['shots']}({away.stats['on_target']}) • "
         f"xG: {home.stats['xg']:.2f}–{away.stats['xg']:.2f} • "
         f"Cards: {home.stats['yellow_cards']}Y/{home.stats['red_cards']}R – "
         f"{away.stats['yellow_cards']}Y/{away.stats['red_cards']}R", "90")
    emit("fulltime", None,
         f"🏁 Full-time: {home_name} {home.goals}–{away.goals} {away_name}", "90")

    return DetailedMatchResult(
        home_goals=home.goals, away_goals=away.goals, events=events, stats=stats,
        prediction=prediction, scorer_records=scorer_records,
        used_copies=used_copies,
    )

