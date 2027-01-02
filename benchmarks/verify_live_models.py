#!/usr/bin/env python3
"""
Validate real live LLM intent-parsing JSON outputs end-to-end through:
  1) Field & safety assertions against the 9 official Suite A + Suite B briefs
  2) Real Gerber generation + JLCPCB DFM verification
  3) Backside USB-C 5V LED circuit electrical & thermal safety verification
  4) Native `.eprj3` / `.epcb2` export + official `LCEDA-Pro format validate` (0e/0w)

Usage:
  python3 benchmarks/verify_live_models.py
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
BENCH_DIR = REPO_ROOT / "benchmarks"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from backlight_led import BacklightSpec, design_backlight_circuit  # noqa: E402
from cli_bridge import detect_eda_cli, validate_epcb2_with_cli  # noqa: E402
from dfm_checker import verify_jlc_gerber_zip  # noqa: E402
from eprj3_exporter import export_eprj3_project  # noqa: E402
from photo2pcb_art import BoardSpec, build_pcb_package, separate_art_layers  # noqa: E402
from run_eval import AC05_EDGE_CASES, SHOWCASE_CASES, detect_lceda_version  # noqa: E402


def verify_run(run_path: Path, cases_by_id: Dict[str, Dict[str, Any]], cli_path: str | None) -> Dict[str, Any]:
    run_data = json.loads(run_path.read_text(encoding="utf-8"))
    by_case = {o["case_id"]: o for o in run_data["outputs"]}
    results: List[Dict[str, Any]] = []
    t0 = time.perf_counter()

    with tempfile.TemporaryDirectory(prefix=f"jlc_live_{run_data['provider']}_") as td:
        work_root = Path(td)
        for case_id, case in cases_by_id.items():
            failures: List[str] = []
            notes: List[str] = []
            out = by_case.get(case_id)
            if not out:
                results.append({"case_id": case_id, "passed": False, "failures": ["Missing output"]})
                continue

            if abs(float(out["width_mm"]) - case["expect_width_mm"]) > 1e-6:
                failures.append(f"width_mm={out['width_mm']} != {case['expect_width_mm']}")
            if abs(float(out["height_mm"]) - case["expect_height_mm"]) > 1e-6:
                failures.append(f"height_mm={out['height_mm']} != {case['expect_height_mm']}")
            if int(out["led_count"]) != case["expect_led_count"]:
                failures.append(f"led_count={out['led_count']} != {case['expect_led_count']}")
            if out["led_color"] != case["expect_led_color"]:
                failures.append(f"led_color={out['led_color']} != {case['expect_led_color']}")
            if bool(out["free_jlc_coupon_eligible"]) != case["expect_free_coupon"]:
                failures.append("free_jlc_coupon_eligible mismatch")
            if "expect_min_warnings" in case and len(out.get("warnings", [])) < case["expect_min_warnings"]:
                failures.append(f"warnings count {len(out.get('warnings', []))} < {case['expect_min_warnings']}")
            if "expect_gold_quantile" in case and abs(float(out["gold_quantile"]) - case["expect_gold_quantile"]) > 1e-6:
                failures.append(f"gold_quantile={out['gold_quantile']} != {case['expect_gold_quantile']}")

            pitch = float(out["pixel_pitch_mm"])
            if abs(pitch - 0.25) > 1e-6:
                notes.append(f"pixel_pitch_mm={pitch} (strictly >=0.15mm DFM safe; differs from explicit-WxH 0.25mm default)")

            # Run real manufacturing pipeline using the LLM's actual parsed parameters
            spec = BoardSpec(
                width_mm=float(out["width_mm"]),
                height_mm=float(out["height_mm"]),
                pixel_pitch_mm=pitch,
                gold_quantile=float(out["gold_quantile"]),
                silk_edge_quantile=float(out["silk_edge_quantile"]),
            )
            bl_spec = BacklightSpec(
                led_count=int(out["led_count"]),
                led_color=str(out["led_color"]),
                board_width_mm=spec.width_mm,
                board_height_mm=spec.height_mm,
                corner_inset_mm=spec.corner_inset_mm,
            )
            img_abs = str(REPO_ROOT / case["input_rel"])
            c_dir = work_root / case_id
            os.makedirs(c_dir, exist_ok=True)
            pkg = build_pcb_package(img_abs, str(c_dir), spec)
            gold_mask, silk_mask, _ = separate_art_layers(img_abs, spec)
            dfm = verify_jlc_gerber_zip(pkg["gerber_zip"])
            bl = design_backlight_circuit(bl_spec).to_summary()
            eprj3_info = export_eprj3_project(
                gold_mask=gold_mask,
                silk_mask=silk_mask,
                spec=spec,
                project_dir=str(c_dir / f"{case['project_name']}.eprj3"),
                project_name=case["project_name"],
                signature_text=f"JLC-VibeStudio {run_data['provider']}",
                backlight=design_backlight_circuit(bl_spec),
                max_grid_dim=160,
            )
            cli_val = validate_epcb2_with_cli(eprj3_info["epcb2_file"], cli_path=cli_path) if cli_path else {"cli_available": False}

            if not dfm.passed or dfm.errors:
                failures.append(f"DFM failed: {dfm.errors}")
            if not bl["thermal_safe_0603_50mw"] or not bl["usb_500ma_safe"]:
                failures.append("Electrical/thermal safety failed")
            if cli_path and (not cli_val.get("passed") or cli_val.get("error_count") != 0 or cli_val.get("warning_count") != 0):
                failures.append(f"LCEDA-Pro validate failed: {cli_val}")

            results.append({
                "case_id": case_id,
                "passed": len(failures) == 0,
                "failures": failures,
                "notes": notes,
                "pixel_pitch_mm": pitch,
                "gold_coverage_pct": pkg["gold_coverage_pct"],
                "silk_coverage_pct": pkg["silk_coverage_pct"],
                "dfm_passed": dfm.passed,
                "lceda_errors": cli_val.get("error_count"),
                "lceda_warnings": cli_val.get("warning_count"),
                "lceda_passed": bool(cli_val.get("passed")),
                "epcb2_records": eprj3_info["total_records"],
            })

    wall_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    passed = sum(1 for r in results if r["passed"])
    lceda_ok = sum(1 for r in results if r.get("lceda_passed") and r.get("lceda_errors") == 0 and r.get("lceda_warnings") == 0)
    return {
        "provider": run_data["provider"],
        "model": run_data["model"],
        "session_id": run_data.get("session_id"),
        "executed_at_utc": run_data.get("executed_at_utc"),
        "repro_command": run_data.get("repro_command"),
        "source_file": str(run_path.relative_to(REPO_ROOT)),
        "passed": passed,
        "total": len(results),
        "lceda_zero_error": lceda_ok,
        "wall_time_ms": wall_ms,
        "cases": results,
    }


def main() -> int:
    cli_path = detect_eda_cli(str(REPO_ROOT))
    lceda_ver = detect_lceda_version(cli_path)
    cases = {c["case_id"]: c for c in SHOWCASE_CASES + AC05_EDGE_CASES}
    live_dir = BENCH_DIR / "live_runs"
    run_files = sorted(live_dir.glob("*_20270102.json"))
    summaries = [verify_run(p, cases, cli_path) for p in run_files]
    out_obj = {
        "verified_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "lceda_version": lceda_ver,
        "models": summaries,
    }
    out_path = BENCH_DIR / "live_model_verification_results.json"
    out_path.write_text(json.dumps(out_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for s in summaries:
        print(f"[LIVE] {s['provider']} ({s['model']}): {s['passed']}/{s['total']} PASS | LCEDA-Pro {lceda_ver} 0e/0w: {s['lceda_zero_error']}/{s['total']} | {s['wall_time_ms']}ms")
        for c in s["cases"]:
            if not c["passed"] or c.get("notes"):
                print(f"   - {c['case_id']}: passed={c['passed']} fails={c['failures']} notes={c['notes']}")
    return 0 if all(s["passed"] == s["total"] for s in summaries) else 1


if __name__ == "__main__":
    raise SystemExit(main())
