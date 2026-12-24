"""Tests for tools/power_budget.py (stdlib unittest)."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import power_budget as pb  # noqa: E402


class BudgetTests(unittest.TestCase):
    def test_default_60_led_build_matches_yaml(self):
        b = pb.calculate(60)
        self.assertEqual(b.lpd8806_drivers, 30)
        self.assertAlmostEqual(b.estimated_strip_ma, 3300.0)
        self.assertAlmostEqual(b.spec_strip_ma, 3600.0)
        self.assertAlmostEqual(b.worst_case_total_ma, 4100.0)
        self.assertEqual(b.recommended_psu_a, 6.0)
        self.assertEqual(b.recommended_fuse_a, 5.0)
        self.assertEqual(b.max_current_ma, 4000.0)
        self.assertFalse(b.full_white_clipped)
        self.assertEqual(b.power_injection_feeds, 1)
        self.assertEqual(b.warnings, [])

    def test_psu_sizing_for_5m_160_led_strip(self):
        b = pb.calculate(160)
        self.assertEqual(b.lpd8806_drivers, 80)
        self.assertAlmostEqual(b.estimated_strip_ma, 8800.0)
        self.assertAlmostEqual(b.worst_case_total_ma, 10100.0)
        self.assertEqual(b.recommended_psu_a, 15.0)
        self.assertEqual(b.recommended_fuse_a, 12.0)
        self.assertEqual(b.max_current_ma, 9500.0)
        self.assertFalse(b.full_white_clipped)
        self.assertEqual(b.power_injection_feeds, 3)
        self.assertTrue(any("inject" in w.lower() for w in b.warnings))

    def test_smaller_psu_triggers_cap_and_warnings(self):
        b = pb.calculate(160, psu_amps=10)
        self.assertTrue(b.selected_psu_is_smaller_than_recommended)
        self.assertFalse(b.psu_has_headroom)
        self.assertEqual(b.max_current_ma, 9000.0)
        self.assertTrue(any("below the recommended" in w for w in b.warnings))

    def test_cap_clips_when_psu_cannot_cover_full_white(self):
        # 300 LEDs need ~16.5 A estimated strip draw; a 15 A PSU leaves 14 A for LEDs.
        b = pb.calculate(300, psu_amps=15)
        self.assertEqual(b.max_current_ma, 14000.0)
        self.assertTrue(b.full_white_clipped)
        self.assertTrue(any("automatically dimmed" in w for w in b.warnings))
        self.assertTrue(any("below the worst-case" in w for w in b.warnings))

    def test_fuse_exceeding_small_psu_is_flagged(self):
        b = pb.calculate(300, psu_amps=20)
        self.assertEqual(b.recommended_fuse_a, 25.0)
        self.assertTrue(b.fuse_exceeds_psu)
        self.assertTrue(any("fuse" in w.lower() for w in b.warnings))

    def test_odd_led_count_warns(self):
        b = pb.calculate(31)
        self.assertEqual(b.lpd8806_drivers, 16)
        self.assertTrue(any("odd" in w for w in b.warnings))

    def test_invalid_inputs(self):
        for kwargs in ({"leds": 0}, {"leds": 60, "ma_per_channel": 0},
                       {"leds": 60, "idle_ma_per_led": -1},
                       {"leds": 60, "psu_amps": 0}, {"leds": 60, "esp32_ma": -1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                pb.calculate(**kwargs)

    def test_yaml_snippet_contains_expected_substitutions(self):
        snippet = pb.yaml_snippet(pb.calculate(60))
        self.assertIn('num_leds: "60"', snippet)
        self.assertIn('ma_per_channel: "18"', snippet)
        self.assertIn('idle_ma_per_led: "1"', snippet)
        self.assertIn('max_current_ma: "4000"', snippet)

    def test_table_lists_common_sizes(self):
        table = pb.format_table()
        self.assertIn("| 60 | 30 |", table)
        self.assertIn("| 300 | 150 |", table)
        self.assertEqual(len(table.splitlines()), 2 + len(pb.TABLE_LED_COUNTS))

    def test_cli_json_and_errors(self):
        script = Path(__file__).resolve().parent / "power_budget.py"
        out = subprocess.run(
            [sys.executable, str(script), "--leds", "120", "--psu-amps", "10", "--json"],
            check=True, capture_output=True, text=True,
        )
        data = json.loads(out.stdout)
        self.assertEqual(data["leds"], 120)
        self.assertEqual(data["max_current_ma"], 7500.0)
        bad = subprocess.run(
            [sys.executable, str(script), "--leds", "0"],
            capture_output=True, text=True,
        )
        self.assertEqual(bad.returncode, 2)
        self.assertIn("error:", bad.stderr)


if __name__ == "__main__":
    unittest.main()
