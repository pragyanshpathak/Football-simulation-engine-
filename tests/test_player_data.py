"""Tests for the restored authentic player attributes (Preliminary Stage)."""

import unittest

import manager_mode_career_3 as mm
from game_data import player_attrs
from spatial_engine import _derive_attrs


class PlayerDataTests(unittest.TestCase):
    def test_full_coverage_of_real_squads(self):
        total = 0
        resolved = 0
        for league, teams in mm.real_squads.items():
            for team, players in teams.items():
                for p in players:
                    total += 1
                    if player_attrs.attrs_for(p, team) is not None:
                        resolved += 1
        self.assertEqual(total, 17849)
        self.assertGreaterEqual(resolved, total - 3)

    def test_known_authentic_values(self):
        mbappe = player_attrs.attrs_for({"name": "Kylian Mbappé", "rating": 91}, "Real Madrid")
        self.assertIsNotNone(mbappe)
        self.assertEqual(mbappe["movement_sprint_speed"], 96)
        self.assertEqual(mbappe["attacking_finishing"], 95)
        self.assertIn("Rapid", mbappe["playstyles"])
        haaland = player_attrs.attrs_for({"name": "Erling Haaland", "rating": 91}, "Manchester City")
        self.assertEqual(haaland["attacking_finishing"], 96)
        courtois = player_attrs.attrs_for({"name": "Thibaut Courtois", "rating": 90}, "Real Madrid")
        self.assertIsNotNone(courtois)
        self.assertGreater(courtois["goalkeeping_reflexes"], 80)

    def test_duplicate_names_disambiguated_by_club(self):
        vitinha_psg = player_attrs.attrs_for({"name": "Vitinha", "rating": 89}, "Paris SG")
        vitinha_genoa = player_attrs.attrs_for({"name": "Vitinha", "rating": 70}, "Genoa")
        self.assertIsNotNone(vitinha_psg)
        self.assertIsNotNone(vitinha_genoa)
        self.assertNotEqual(vitinha_psg["player_id"], vitinha_genoa["player_id"])

    def test_engine_uses_authentic_attributes(self):
        player = {"name": "Kylian Mbappé", "position": "ST", "rating": 91, "age": 27,
                  "_slot": "ST"}
        attrs = _derive_attrs(player, team="Real Madrid")
        self.assertEqual(attrs["pace"], 96 + 3)  # sprint speed + Rapid playstyle bump (clamped)
        self.assertEqual(attrs["finishing"], 95.0)
        self.assertIn("Rapid", attrs["playstyles"])

    def test_derived_fallback_for_unknown_player(self):
        player = {"name": "Zztest Regentwo", "position": "CM", "rating": 72, "age": 19,
                  "_slot": "CM"}
        attrs = _derive_attrs(player, team="Nowhere FC")
        for key in ("pace", "passing", "finishing", "tackling", "stamina"):
            self.assertIn(key, attrs)
            self.assertTrue(5.0 <= attrs[key] <= 99.0)


if __name__ == "__main__":
    unittest.main()
