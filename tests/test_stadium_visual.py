import re
import unittest

from stadium.stadiums import render_stadium


def strip_ansi(text):
    return re.sub(r"\x1b\[[0-9;]*m", "", text)


def stadium(**overrides):
    base = {"name": "Test Arena", "template": "Medium", "stand_shape": "Bowl",
            "capacity": 40000, "level": 3, "pitch_quality": 3, "sound_system": 3,
            "screens": 3, "vip_boxes": 3, "lighting": 3, "roof": 3}
    base.update(overrides)
    return base


class StadiumVisualTests(unittest.TestCase):
    def test_lines_fit_panel_width_and_header_present(self):
        text = strip_ansi(render_stadium(stadium()))
        lines = text.splitlines()
        self.assertLessEqual(max(len(l) for l in lines), 80)
        self.assertIn("Test Arena", text)
        self.assertIn("40,000", text)
        self.assertIn("Roof:", text)
        self.assertIn("Pitch:", text)

    def test_roof_coverage_grows_with_level(self):
        low = strip_ansi(render_stadium(stadium(roof=1))).splitlines()
        high = strip_ansi(render_stadium(stadium(roof=5))).splitlines()
        # Roof arc is grid row 2 -> overall line index 5 (name, meta, sep, sky, floodlight row).
        self.assertGreater(high[5].count("─"), low[5].count("─") + 10)

    def test_floodlights_and_screen_change_with_level(self):
        low = strip_ansi(render_stadium(stadium(lighting=1, screens=0)))
        high = strip_ansi(render_stadium(stadium(lighting=5, screens=5)))
        self.assertIn("✺", high)
        self.assertNotIn("✺", low)
        self.assertIn("LIVE", high)
        self.assertNotIn("LIVE", low)

    def test_vip_windows_light_up_with_level(self):
        low = strip_ansi(render_stadium(stadium(vip_boxes=1)))
        high = strip_ansi(render_stadium(stadium(vip_boxes=5)))
        self.assertGreater(high.count("▦"), low.count("▦"))

    def test_crowd_density_grows_with_capacity_level(self):
        low = strip_ansi(render_stadium(stadium(level=1)))
        high = strip_ansi(render_stadium(stadium(level=5)))
        self.assertGreater(high.count("▓") + high.count("█"),
                           low.count("▓") + low.count("█"))

    def test_pitch_stripes_sharpen_with_quality(self):
        def pitch_block(text):
            lines = text.splitlines()
            idx = next(i for i, l in enumerate(lines) if "PITCH" in l)
            return "\n".join(lines[idx + 1: idx + 3])

        low = pitch_block(strip_ansi(render_stadium(stadium(pitch_quality=1))))
        high = pitch_block(strip_ansi(render_stadium(stadium(pitch_quality=5))))
        self.assertGreater(high.count("█") + high.count("▓"), low.count("█") + low.count("▓"))

    def test_stand_shapes_render_differently(self):
        outs = {shape: strip_ansi(render_stadium(stadium(stand_shape=shape)))
                for shape in ("Bowl", "Rectangular", "Hexagon", "Diamond", "Flat", "Steep")}
        self.assertEqual(len(set(outs.values())), len(outs))


class StadiumApiTests(unittest.TestCase):
    def test_get_or_create_and_display(self):
        import io
        from contextlib import redirect_stdout

        from stadium import stadiums as st_module

        team = "Visual Test FC XYZ"
        try:
            created = st_module.get_or_create_stadium(team)
            self.assertIn(team, st_module.stadiums)
            buf = io.StringIO()
            with redirect_stdout(buf):
                st_module.display_stadium_visual(team)
            self.assertTrue(buf.getvalue().strip())
            self.assertIs(st_module.get_or_create_stadium(team), created)
        finally:
            st_module.stadiums.pop(team, None)


if __name__ == "__main__":
    unittest.main()
