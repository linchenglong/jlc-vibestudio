#!/usr/bin/env python3
"""
JLC-VibeStudio Unified Pipeline CLI:
  Natural Language Brief + Photo ->
    1) ENIG Gold / White Silkscreen / Matte-Black Soldermask Layer Separation
    2) JLCPCB RS-274X Gerber + Excellon Drill ZIP + 3D ENIG Preview PNG
    3) Backside USB-C 5V Warm-White LED Backlight Circuit + LCSC Basic BOM + CPL
    4) Native JLCEDA Pro `.eprj3` + `.epcb2` Folder Project
    5) Dual Automated Verification: JLCPCB Gerber DFM + `LCEDA-Pro format validate`
"""
from __future__ import annotations

import argparse
import json
import os
import sys

# Ensure src/ imports work whether invoked from repo root or src/
SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from backlight_led import design_backlight_circuit
from cli_bridge import parse_natural_language_brief, validate_epcb2_with_cli
from dfm_checker import verify_jlc_gerber_zip
from eprj3_exporter import export_eprj3_project
from photo2pcb_art import build_pcb_package, separate_art_layers


def run_full_pipeline(
    img_path: str,
    brief: str,
    out_dir: str,
    project_name: str = "JLC_VibeStudio_Art",
    signature: str = "JLC-VibeStudio ENIG",
    max_eprj3_grid: int = 160,
) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    board_spec, bl_spec, brief_meta = parse_natural_language_brief(brief)

    # 1) Layer separation + RS-274X Gerber ZIP + 3D ENIG Preview
    pkg = build_pcb_package(img_path, out_dir, board_spec)
    gold_mask, silk_mask, _ = separate_art_layers(img_path, board_spec)

    # 2) JLCPCB Gerber DFM audit
    dfm = verify_jlc_gerber_zip(pkg["gerber_zip"])

    # 3) Backside USB-C 5V LED Backlight circuit + BOM/CPL
    backlight = design_backlight_circuit(bl_spec)

    # 4) Native JLCEDA Pro `.eprj3` project export
    eprj3_dir = os.path.join(out_dir, f"{project_name}.eprj3")
    eprj3_info = export_eprj3_project(
        gold_mask=gold_mask,
        silk_mask=silk_mask,
        spec=board_spec,
        project_dir=eprj3_dir,
        project_name=project_name,
        signature_text=signature,
        backlight=backlight,
        max_grid_dim=max_eprj3_grid,
    )

    # 5) Official `LCEDA-Pro format validate` verification
    cli_val = validate_epcb2_with_cli(eprj3_info["epcb2_file"])

    def _rel(val):
        if isinstance(val, str) and os.path.isabs(val):
            try:
                return os.path.relpath(val, out_dir)
            except ValueError:
                return os.path.basename(val)
        return val

    manifest = {
        "project_name": project_name,
        "brief_meta": brief_meta,
        "gerber_package": {k: _rel(v) for k, v in pkg.items()},
        "dfm_report": {
            "passed": dfm.passed,
            "checks": dfm.checks,
            "errors": dfm.errors,
        },
        "backlight_design": backlight.to_summary(),
        "eprj3_export": {k: _rel(v) for k, v in eprj3_info.items()},
        "lceda_cli_validation": cli_val,
    }
    manifest_path = os.path.join(out_dir, "build_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    # Return full runtime paths in memory for callers/tests while keeping on-disk manifest portable
    manifest["gerber_package"] = pkg
    manifest["eprj3_export"] = eprj3_info
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="JLC-VibeStudio End-to-End PCB Art & .eprj3 Pipeline")
    parser.add_argument("--input", required=True, help="Input PNG/JPG artwork path")
    parser.add_argument("--brief", default="90x90mm 哑黑沉金艺术板，加6颗暖白USB-C背光LED", help="Natural-language design brief")
    parser.add_argument("--out", required=True, help="Output directory")
    parser.add_argument("--name", default="JLC_VibeStudio_Art", help="Project name")
    parser.add_argument("--signature", default="JLC-VibeStudio ENIG", help="Backside silkscreen signature")
    args = parser.parse_args()

    res = run_full_pipeline(args.input, args.brief, args.out, args.name, args.signature)
    print(json.dumps({
        "project": res["project_name"],
        "dfm_passed": res["dfm_report"]["passed"],
        "lceda_cli_passed": res["lceda_cli_validation"].get("passed"),
        "lceda_cli_errors": res["lceda_cli_validation"].get("error_count"),
        "gold_coverage_pct": res["gerber_package"].get("gold_coverage_pct"),
        "silk_coverage_pct": res["gerber_package"].get("silk_coverage_pct"),
        "backlight_leds": res["backlight_design"]["led_count"],
        "epcb2_records": res["eprj3_export"]["total_records"],
    }, ensure_ascii=False, indent=2))
    return 0 if res["dfm_report"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
