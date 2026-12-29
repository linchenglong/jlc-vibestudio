import math
import os
import sys
import tempfile
import unittest
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from photo2pcb_art import BoardSpec, build_pcb_package
from dfm_checker import verify_jlc_gerber_zip


class TestJlcVibeStudio(unittest.TestCase):
    def test_end_to_end_starry_art_to_gerber_and_dfm(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample_img = os.path.join(tmp, "sample_starry.png")
            im = Image.new("RGB", (400, 400), (14, 24, 52))
            draw = ImageDraw.Draw(im)
            # Stylized swirls + golden moon + village silhouette
            draw.ellipse([270, 50, 355, 135], fill=(252, 224, 110))
            for k in range(6):
                draw.arc([40 + k * 14, 90 + k * 8, 260 + k * 12, 230 + k * 6], 0, 290, fill=(210, 230, 255), width=5)
            draw.polygon([(20, 390), (75, 140), (120, 390)], fill=(12, 16, 22))
            draw.rectangle([150, 310, 360, 390], fill=(32, 42, 68))
            for wx in range(170, 340, 32):
                draw.rectangle([wx, 332, wx + 14, 352], fill=(255, 235, 130))
            im.save(sample_img)

            out_dir = os.path.join(tmp, "out")
            meta = build_pcb_package(sample_img, out_dir, BoardSpec(width_mm=95.0, height_mm=95.0, pixel_pitch_mm=0.35))
            self.assertTrue(os.path.exists(meta["gerber_zip"]))
            self.assertTrue(os.path.exists(meta["preview_png"]))
            self.assertTrue(meta["free_jlc_coupon_eligible"])
            self.assertGreater(meta["gold_coverage_pct"], 5.0)
            self.assertGreater(meta["silk_coverage_pct"], 2.0)

            rep = verify_jlc_gerber_zip(meta["gerber_zip"])
            self.assertTrue(rep.passed, f"DFM errors: {rep.errors}")


if __name__ == "__main__":
    unittest.main()
