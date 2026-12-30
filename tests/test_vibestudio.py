#!/usr/bin/env python3
"""Comprehensive unit & integration tests for JLC-VibeStudio (including live LCEDA-Pro CLI validation)."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest

from PIL import Image, ImageDraw

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "src"))

from backlight_led import BacklightSpec, design_backlight_circuit
from cli_bridge import detect_eda_cli, parse_natural_language_brief, validate_epcb2_with_cli
from dfm_checker import verify_jlc_gerber_zip
from vibestudio_cli import run_full_pipeline


class TestJlcVibeStudio(unittest.TestCase):
    def _make_test_art(self, path: str) -> None:
        img = Image.new("RGB", (400, 400), (12, 16, 24))
        d = ImageDraw.Draw(img)
        d.ellipse([110, 90, 290, 270], fill=(245, 225, 140))
        d.rectangle([40, 310, 360, 350], fill=(240, 245, 255))
        img.save(path, "PNG")

    def test_backlight_led_electrical_and_thermal_safety(self) -> None:
        spec = BacklightSpec(led_count=6, vcc_v=5.0, led_vf_v=3.0, target_led_ma=12.0, board_width_mm=90.0, board_height_mm=90.0)
        design = design_backlight_circuit(spec)
        self.assertEqual(design.resistor_ohm, 180)  # (5-3)/0.012 = 166.7 -> E24 180 ohm
        self.assertTrue(design.thermal_safe)
        self.assertTrue(design.usb_safe)
        self.assertLessEqual(design.resistor_power_mw, 50.0)
        self.assertLessEqual(design.total_usb_ma, 500.0)
        # Ensure mandatory 5.1k USB-C CC pulldowns exist
        des = {p.designator for p in design.placements}
        self.assertIn("J1", des)
        self.assertIn("R_CC1", des)
        self.assertIn("R_CC2", des)
        self.assertIn("D6", des)
        self.assertIn("R6", des)

    def test_natural_language_brief_parser(self) -> None:
        board, bl, meta = parse_natural_language_brief("85x54mm 极客沉金名片，背面加 4 颗冷白 USB-C LED")
        self.assertEqual(board.width_mm, 85.0)
        self.assertEqual(board.height_mm, 54.0)
        self.assertEqual(bl.led_count, 4)
        self.assertEqual(bl.led_color, "Cool White")
        self.assertTrue(meta["free_jlc_coupon_eligible"])
        self.assertEqual(meta["warnings"], [])

    def test_brief_revision_and_safety_clamping(self) -> None:
        # Oversize & excessive LED count must be safely clamped with explicit warnings
        board, bl, meta = parse_natural_language_brief("260x180mm 巨幅沉金艺术画，加 24 颗暖白 USB-C LED")
        self.assertEqual(board.width_mm, 200.0)
        self.assertEqual(board.height_mm, 180.0)
        self.assertEqual(bl.led_count, 16)
        self.assertFalse(meta["free_jlc_coupon_eligible"])
        self.assertGreaterEqual(len(meta["warnings"]), 3)

        # Explicit opt-out disables backlight even if "台灯" / "背光" appears
        board2, bl2, meta2 = parse_natural_language_brief("90x90mm 沉金台灯板，不要背光")
        self.assertEqual(board2.width_mm, 90.0)
        self.assertEqual(bl2.led_count, 0)
        self.assertTrue(meta2["free_jlc_coupon_eligible"])

        # Undersize clamp
        board3, _, meta3 = parse_natural_language_brief("10x12mm 迷你吊坠")
        self.assertEqual(board3.width_mm, 25.0)
        self.assertEqual(board3.height_mm, 25.0)
        self.assertEqual(len(meta3["warnings"]), 2)

    def test_full_end_to_end_pipeline_and_strict_lceda_validation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            src_png = os.path.join(td, "sample.png")
            out_dir = os.path.join(td, "out")
            self._make_test_art(src_png)

            manifest = run_full_pipeline(
                img_path=src_png,
                brief="90x90mm 哑黑沉金星夜画，加 6 颗暖白 USB-C 背光 LED",
                out_dir=out_dir,
                project_name="UnitTest_Lamp",
                max_eprj3_grid=80,
            )
            # 1) Gerber DFM must pass
            self.assertTrue(manifest["dfm_report"]["passed"], manifest["dfm_report"]["errors"])
            dfm = verify_jlc_gerber_zip(manifest["gerber_package"]["gerber_zip"])
            self.assertTrue(dfm.passed)
            # 2) Gold copper ratio must stay clean (no dark-background flood!)
            self.assertGreater(manifest["gerber_package"]["gold_coverage_pct"], 5.0)
            self.assertLess(manifest["gerber_package"]["gold_coverage_pct"], 45.0)
            # 3) Native .eprj3 & BOM/CPL must exist
            self.assertTrue(os.path.isfile(manifest["eprj3_export"]["eprj3_file"]))
            self.assertTrue(os.path.isfile(manifest["eprj3_export"]["epcb2_file"]))
            self.assertTrue(os.path.isfile(manifest["eprj3_export"]["bom_csv"]))
            self.assertTrue(os.path.isfile(manifest["eprj3_export"]["cpl_csv"]))
            # 4) If JLCEDA Pro CLI is installed, strict format validate MUST pass with 0 errors!
            cli_path = detect_eda_cli(REPO_ROOT)
            if cli_path:
                val = validate_epcb2_with_cli(manifest["eprj3_export"]["epcb2_file"], cli_path)
                self.assertTrue(val["passed"], f"LCEDA-Pro validation failed: {val}")
                self.assertEqual(val["error_count"], 0)
                self.assertEqual(val["warning_count"], 0)


if __name__ == "__main__":
    unittest.main()
