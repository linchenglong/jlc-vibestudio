#!/usr/bin/env python3
"""
JLC-VibeStudio DFM Checker: Validates RS-274X Gerber ZIP against JLCPCB manufacturing rules.
"""
from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from typing import List


@dataclass
class DfmReport:
    passed: bool
    checks: List[str]
    errors: List[str]


REQUIRED_LAYERS = [
    "Gerber_TopLayer.GTL",
    "Gerber_TopSolderMaskLayer.GTS",
    "Gerber_TopSilkscreenLayer.GTO",
    "Gerber_BoardOutlineLayer.GKO",
    "Drill_NPTH_Through.DRL",
]


def verify_jlc_gerber_zip(zip_path: str, max_free_mm: float = 100.0) -> DfmReport:
    checks: List[str] = []
    errors: List[str] = []

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = set(zf.namelist())
        for req in REQUIRED_LAYERS:
            if req not in names:
                errors.append(f"Missing required layer: {req}")
            else:
                checks.append(f"Layer present: {req}")

        if errors:
            return DfmReport(False, checks, errors)

        # Verify minimum aperture >= 0.15mm across GTL/GTS/GTO
        for layer in ["Gerber_TopLayer.GTL", "Gerber_TopSolderMaskLayer.GTS", "Gerber_TopSilkscreenLayer.GTO"]:
            text = zf.read(layer).decode("utf-8")
            if "M02*" not in text or "%MOMM*%" not in text:
                errors.append(f"{layer}: missing RS-274X unit/EOF markers")
            aps = [float(m) for m in re.findall(r"%ADD\d+C,([0-9.]+)\*%", text)]
            if not aps or min(aps) < 0.15:
                errors.append(f"{layer}: aperture below JLCPCB 0.15mm DFM floor ({aps})")
            else:
                checks.append(f"{layer}: aperture {min(aps):.4f}mm >= 0.15mm DFM OK")

        # Verify board outline bounds <= max_free_mm (100x100mm coupon eligible)
        gko = zf.read("Gerber_BoardOutlineLayer.GKO").decode("utf-8")
        xs = [int(m) / 10000.0 for m in re.findall(r"X(\d+)", gko)]
        ys = [int(m) / 10000.0 for m in re.findall(r"Y(\d+)", gko)]
        if not xs or not ys:
            errors.append("GKO outline has no coordinates")
        else:
            bw, bh = max(xs) - min(xs), max(ys) - min(ys)
            if bw <= 0 or bh <= 0:
                errors.append(f"Invalid board size: {bw}x{bh}mm")
            elif bw > max_free_mm or bh > max_free_mm:
                checks.append(f"Board size {bw:.1f}x{bh:.1f}mm (standard paid tier)")
            else:
                checks.append(f"Board size {bw:.1f}x{bh:.1f}mm <= {max_free_mm:.0f}mm (JLC free coupon eligible)")

    return DfmReport(len(errors) == 0, checks, errors)
