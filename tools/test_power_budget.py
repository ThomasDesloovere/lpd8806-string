"""Tests for tools/power_budget.py (stdlib unittest)."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import power_budget as pb  # noqa: E402


class BudgetTests(unittest.TestCase):
    def test_default_10_hex_led_build_matches_yaml(self):
        b = pb.calculate(10)
        self.assertEqual(b.lpd8806_drivers, 10)
        self.assertEqual(b.channels_per_led, 6)
        self.assertAlmostEqual(b.estimated_strip_ma, 1090.0)  # 10 * (6*18 + 1)
        self.assertAlmostEqual(b.spec_strip_ma, 1200.0)       # 60 channels * 20 mA
        self.assertAlmostEqual(b.worst_case_total_ma, 1700.0)
        self.assertEqual(b.recommended_psu_a, 3.0)
        self.assertEqual(b.recommended_fuse_a, 2.0)
        self.assertEqual(b.max_current_ma, 2000.0)
        self.assertFalse(b.full_white_clipped)
        self.assertEqual(b.power_injection_feeds, 1)
        self.assertEqual(b.warnings, [])

    def test_30_hex_leds_recommends_injection_and_bigger_psu(self):
        b = pb.calculate(30)
        self.assertEqual(b.lpd8806_drivers, 30)
        self.assertAlmostEqual(b.estimated_strip_ma, 3270.0)
        self.assertAlmostEqual(b.spec_strip_ma, 3600.0)
        self.assertAlmostEqual(b.worst_case_total_ma, 4100.0)
        self.assertEqual(b.recommended_psu_a, 6.0)
        self.assertEqual(b.recommended_fuse_a, 5.0)
        self.assertEqual(b.max_current_ma, 4000.0)
        self.assertFalse(b.full_white_clipped)
        self.assertEqual(b.power_injection_feeds, 2)
        self.assertTrue(any("inject" in w.lower() for w in b.warnings))

    def test_smaller_psu_triggers_cap_and_warnings(self):
        # 20 LEDs full white: 20 * (6*18 + 1) = 2180 mA; 3 A PSU leaves 2 A LED ceiling.
        b = pb.calculate(20, psu_amps=3)
        self.assertEqual(b.recommended_psu_a, 4.0)
        self.assertTrue(b.selected_psu_is_smaller_than_recommended)
        self.assertFalse(b.psu_has_headroom)
        self.assertEqual(b.max_current_ma, 2000.0)
        self.assertTrue(b.full_white_clipped)
        self.assertTrue(any("below the recommended" in w for w in b.warnings))
        self.assertTrue(any("automatically dimmed" in w for w in b.warnings))

    def test_fuse_exceeding_small_psu_is_flagged(self):
        # 30 LEDs worst-case total 4.10 A -> next fuse 5 A; a 4 A PSU is too small for it.
        b = pb.calculate(30, psu_amps=4)
        self.assertEqual(b.recommended_fuse_a, 5.0)
        self.assertTrue(b.fuse_exceeds_psu)
        self.assertTrue(any("fuse" in w.lower() for w in b.warnings))

    def test_channels_not_multiple_of_six_warns(self):
        b = pb.calculate(5, channels_per_led=4)
        self.assertEqual(b.lpd8806_drivers, 4)  # ceil(20 / 6)
        self.assertTrue(any("unused" in w for w in b.warnings))

    def test_three_channel_mode_still_works(self):
        # 60 RGB LEDs = 30 LPD8806 drivers (old strip topology) -> 3.30 A model draw.
        b = pb.calculate(60, channels_per_led=3)
        self.assertEqual(b.lpd8806_drivers, 30)
        self.assertAlmostEqual(b.estimated_strip_ma, 3300.0)
        self.assertEqual(b.recommended_psu_a, 6.0)

    def test_invalid_inputs(self):
        for kwargs in (
            {"leds": 0},
            {"leds": 10, "channels_per_led": 0},
            {"leds": 10, "ma_per_channel": 0},
            {"leds": 10, "idle_ma_per_led": -1},
            {"leds": 10, "psu_amps": 0},
            {"leds": 10, "esp_ma": -1},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                pb.calculate(**kwargs)

    def test_yaml_snippet_contains_expected_substitutions(self):
        snippet = pb.yaml_snippet(pb.calculate(10))
        self.assertIn('num_leds: "10"', snippet)
        self.assertIn('ma_per_channel: "18"', snippet)
        self.assertIn('idle_ma_per_led: "1"', snippet)
        self.assertIn('max_current_ma: "2000"', snippet)

    def test_table_lists_common_sizes(self):
        table = pb.format_table()
        self.assertIn("| 10 | 10 |", table)
        self.assertIn("| 30 | 30 |", table)
        self.assertEqual(len(table.splitlines()), 2 + len(pb.TABLE_LED_COUNTS))

    def test_cli_json_and_errors(self):
        script = Path(__file__).resolve().parent / "power_budget.py"
        out = subprocess.run(
            [sys.executable, str(script), "--leds", "20", "--psu-amps", "4", "--json"],
            check=True, capture_output=True, text=True,
        )
        data = json.loads(out.stdout)
        self.assertEqual(data["leds"], 20)
        self.assertEqual(data["max_current_ma"], 3000.0)
        self.assertFalse(data["full_white_clipped"])
        bad = subprocess.run(
            [sys.executable, str(script), "--leds", "0"],
            capture_output=True, text=True,
        )
        self.assertEqual(bad.returncode, 2)
        self.assertIn("error:", bad.stderr)


if __name__ == "__main__":
    unittest.main()
