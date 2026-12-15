# Player data restoration (Preliminary Stage)

## Finding: the original CSV exists and is complete

`players.csv` (supplied by the project owner) is an EA FC-style dataset:
19,789 rows × 60 columns, including headline attributes (pace, shooting,
passing, dribbling, defending, physicality), ~30 detailed attributes
(finishing, heading accuracy, short/long passing, ball control, curve,
free-kick accuracy, acceleration, sprint speed, agility, reactions,
balance, shot power, jumping, stamina, strength, long shots, volleys,
aggression, interceptions, positioning, vision, penalties, composure,
defensive awareness, standing/sliding tackles, and all five goalkeeping
attributes), plus playstyles, preferred foot, skill/weak-foot ratings and
alternate positions.

Provenance check against `game_data/real_squads.py`:

- CSV men's rows: **17,849** — exactly the `real_squads.py` player count.
- All 17,849 match by (accent-insensitive) name; 17,848 also match by club.
- Overall rating identical for 17,694 players (99%); 149 position labels
  differ slightly between sources.

Conclusion: `real_squads.py` was converted from this CSV keeping only
name/position/rating/age/potential and dropping every attribute column.

## Restoration approach (additive, non-destructive)

1. `tools/build_player_attributes.py` regenerates
   `game_data/players_fc27.csv` from the source CSV: men's rows matched to
   `real_squads` players by normalized (name, club), keeping the canonical
   `real_squads` name/team/league alongside the authentic attributes.
   Height/weight are empty in the source for every row and are omitted;
   nationality is stored but never displayed (per earlier design decision).
2. `game_data/player_attrs.py` loads that file and resolves attributes for
   a player dict by (normalized name, normalized club), falling back to a
   unique name-only match. `real_squads.py` itself is **not modified**, so
   saves, identities, positions and the classic engine are unaffected.
3. `spatial_engine.py` now consumes authentic attributes wherever a match
   exists (mapping documented in `_authentic_attrs`), and keeps the
   deterministic derived attributes only for players with no source row
   (youth products, regens).
4. Tests (`tests/test_player_data.py`) assert full coverage of the current
   database, spot-check known values (e.g. Mbappé pace 96), duplicate-name
   disambiguation by club, and the derived fallback.

Stage 2 (tactics/roles/instructions on top of this data) is documented in
`docs/SPATIAL_ENGINE.md`.
