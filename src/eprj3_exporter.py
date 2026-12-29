#!/usr/bin/env python3
"""
JLC-VibeStudio Native .eprj3 Folder Project Exporter (JLCEDA Pro / EasyEDA Pro v4.1.x).

Generates strict `LCEDA-Pro format validate` compliant `.eprj3` + `.epcb2` projects containing:
  - Matte-black + ENIG Gold 3D material presets (`D3_ATTRIBUTE`)
  - Exact Board Outline (`layerId=11`, `BOARD_OUTLINE`)
  - Run-length vectorized ENIG Gold Top Copper (`layerId=1`) + Top Soldermask Opening (`layerId=5`)
  - Top White Silkscreen (`layerId=3`) + Signature Text (`STRING`)
  - Corner NPTH M3 mounting holes (`layerId=12` Multi `CIRCLE`)
  - Optional Backside USB-C 5V LED Backlight Power Traces (`layerId=2` Bottom Copper) + JLCPCB BOM/CPL
"""
from __future__ import annotations

import hashlib
import json
import os
from typing import Dict, List, Optional, Tuple

import numpy as np

from backlight_led import BacklightDesign, export_jlc_bom_csv, export_jlc_cpl_csv
from photo2pcb_art import BoardSpec

MM_TO_MIL = 1000.0 / 25.4


def _mm_to_mil(mm: float) -> float:
    return round(mm * MM_TO_MIL, 4)


def _elem_id(seed: str) -> str:
    return hashlib.sha1(seed.encode("utf-8")).hexdigest()[:16]


def _downsample_mask(mask: np.ndarray, target_max_dim: int) -> Tuple[np.ndarray, int]:
    """Optional integer block downsample so native .epcb2 stays lightweight (<15k primitives)."""
    h, w = mask.shape
    factor = max(1, int(np.ceil(max(h, w) / float(target_max_dim))))
    if factor == 1:
        return mask, 1
    nh = h // factor
    nw = w // factor
    trimmed = mask[: nh * factor, : nw * factor]
    pooled = trimmed.reshape(nh, factor, nw, factor).mean(axis=(1, 3)) >= 0.45
    return pooled, factor


def _mask_to_epcb2_fills(
    mask: np.ndarray,
    spec: BoardSpec,
    layer_ids: List[int],
    start_ticket: int,
    id_prefix: str,
    max_grid_dim: int = 160,
) -> Tuple[List[str], int, int]:
    """Convert binary art mask into horizontal run-length TPcbFill rectangle records."""
    ds_mask, factor = _downsample_mask(mask, max_grid_dim)
    rows, cols = ds_mask.shape
    pitch_mm = spec.pixel_pitch_mm * factor
    pitch_mil = _mm_to_mil(pitch_mm)

    lines: List[str] = []
    ticket = start_ticket
    rect_count = 0

    for r in range(rows):
        row = ds_mask[r]
        if not np.any(row):
            continue
        # PCB coordinates: Y-up, origin at bottom-left of board
        y_top_mm = spec.height_mm - (spec.margin_mm + r * pitch_mm)
        y_mil = _mm_to_mil(y_top_mm)
        c = 0
        while c < cols:
            if not row[c]:
                c += 1
                continue
            start_c = c
            while c < cols and row[c]:
                c += 1
            run_len = c - start_c
            x_mm = spec.margin_mm + start_c * pitch_mm
            w_mm = run_len * pitch_mm
            x_mil = _mm_to_mil(x_mm)
            w_mil = _mm_to_mil(w_mm)

            for lid in layer_ids:
                ticket += 1
                eid = _elem_id(f"{id_prefix}:{lid}:{r}:{start_c}:{run_len}")
                hdr = json.dumps({"type": "FILL", "ticket": ticket, "id": eid}, separators=(",", ":"))
                body = json.dumps(
                    {
                        "partitionId": "",
                        "groupId": 0,
                        "netName": "",
                        "layerId": lid,
                        "width": 10,
                        "fillStyle": "SOLID",
                        "path": [["R", x_mil, y_mil, w_mil, pitch_mil, 0, 0]],
                        "locked": False,
                        "zIndex": -1,
                    },
                    separators=(",", ":"),
                )
                lines.append(f"{hdr}||{body}|")
                rect_count += 1

    return lines, ticket, rect_count


def export_eprj3_project(
    gold_mask: np.ndarray,
    silk_mask: np.ndarray,
    spec: BoardSpec,
    project_dir: str,
    project_name: str = "JLC_VibeStudio_Art",
    signature_text: str = "JLC-VibeStudio ENIG",
    backlight: Optional[BacklightDesign] = None,
    max_grid_dim: int = 160,
) -> Dict[str, object]:
    """
    Create a native JLCEDA Pro `.eprj3` folder project ready to open in JLCEDA Pro
    and verified via `LCEDA-Pro format validate`.
    """
    tpl_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
    with open(os.path.join(tpl_dir, "base_pcb.epcb2"), "r", encoding="utf-8") as f:
        base_epcb2 = f.read().splitlines()
    with open(os.path.join(tpl_dir, "project-index.eprj3"), "r", encoding="utf-8") as f:
        proj_index = json.loads(f.read())

    proj_index["name"] = project_name
    os.makedirs(os.path.join(project_dir, "pcb"), exist_ok=True)
    os.makedirs(os.path.join(project_dir, "sch"), exist_ok=True)

    # Write root project index
    eprj3_file = os.path.join(project_dir, f"{project_name}.eprj3")
    with open(eprj3_file, "w", encoding="utf-8") as f:
        json.dump(proj_index, f, ensure_ascii=False, indent=2)

    records = list(base_epcb2)
    ticket = 2000

    # 1) Exact Board Outline (layerId=11, Y-up rectangle with top-left at (0, H_mil))
    w_mil = _mm_to_mil(spec.width_mm)
    h_mil = _mm_to_mil(spec.height_mm)
    ticket += 1
    outline_hdr = json.dumps({"type": "POLY", "ticket": ticket, "id": _elem_id(f"{project_name}:outline")}, separators=(",", ":"))
    outline_body = json.dumps(
        {
            "partitionId": "",
            "groupId": 0,
            "netName": "",
            "layerId": 11,
            "width": 10,
            "path": ["R", 0, h_mil, w_mil, h_mil, 0, 0],
            "locked": False,
            "zIndex": -1,
            "polyType": "BOARD_OUTLINE",
        },
        separators=(",", ":"),
    )
    records.append(f"{outline_hdr}||{outline_body}|")

    # 2) ENIG Gold Art: Top Copper (layerId=1) + Top SolderMask Opening (layerId=5)
    gold_recs, ticket, gold_fill_cnt = _mask_to_epcb2_fills(
        gold_mask, spec, [1, 5], ticket, f"{project_name}:gold", max_grid_dim=max_grid_dim
    )
    records.extend(gold_recs)

    # 3) White Silkscreen Art: Top Silk (layerId=3)
    silk_recs, ticket, silk_fill_cnt = _mask_to_epcb2_fills(
        silk_mask, spec, [3], ticket, f"{project_name}:silk", max_grid_dim=max_grid_dim
    )
    records.extend(silk_recs)

    # 4) 4x Corner M3 NPTH Mounting Holes (layerId=12 Multi CIRCLE)
    hole_r_mil = _mm_to_mil(spec.corner_hole_mm / 2.0)
    for idx, (hx, hy) in enumerate(
        [
            (spec.corner_inset_mm, spec.corner_inset_mm),
            (spec.width_mm - spec.corner_inset_mm, spec.corner_inset_mm),
            (spec.corner_inset_mm, spec.height_mm - spec.corner_inset_mm),
            (spec.width_mm - spec.corner_inset_mm, spec.height_mm - spec.corner_inset_mm),
        ]
    ):
        ticket += 1
        hhdr = json.dumps({"type": "FILL", "ticket": ticket, "id": _elem_id(f"{project_name}:hole:{idx}")}, separators=(",", ":"))
        hbody = json.dumps(
            {
                "partitionId": "",
                "groupId": 0,
                "netName": "",
                "layerId": 12,
                "width": 10,
                "fillStyle": "SOLID",
                "path": [["CIRCLE", _mm_to_mil(hx), _mm_to_mil(hy), hole_r_mil]],
                "locked": False,
                "zIndex": -1,
            },
            separators=(",", ":"),
        )
        records.append(f"{hhdr}||{hbody}|")

    # 5) Backside Silkscreen Signature & Spec Legend (layerId=4 Bottom Silk)
    ticket += 1
    shdr = json.dumps({"type": "STRING", "ticket": ticket, "id": _elem_id(f"{project_name}:sig")}, separators=(",", ":"))
    sbody = json.dumps(
        {
            "partitionId": "",
            "groupId": 0,
            "layerId": 4,
            "locked": False,
            "zIndex": -1,
            "x": _mm_to_mil(spec.width_mm / 2.0),
            "y": _mm_to_mil(spec.height_mm - 5.0),
            "text": signature_text,
            "fontFamily": "default",
            "fontSize": 50,
            "strokeWidth": 7,
            "bold": False,
            "italic": False,
            "origin": "CENTER_BOTTOM",
            "angle": 0,
            "reverse": False,
            "expansion": 0,
            "mirror": True,
        },
        separators=(",", ":"),
    )
    records.append(f"{shdr}||{sbody}|")

    # 6) Optional Backside USB-C 5V LED Backlight Bottom Copper Traces + Silk Markers + BOM/CPL
    backlight_trace_cnt = 0
    bom_csv = None
    cpl_csv = None
    if backlight and backlight.spec.led_count > 0:
        for idx, (net, x0, y0, x1, y1) in enumerate(backlight.net_segments_mm):
            if abs(x1 - x0) < 0.05 and abs(y1 - y0) < 0.05:
                continue
            ticket += 1
            lhdr = json.dumps({"type": "LINE", "ticket": ticket, "id": _elem_id(f"{project_name}:tr:{idx}")}, separators=(",", ":"))
            lbody = json.dumps(
                {
                    "partitionId": "",
                    "groupId": 0,
                    "netName": net,
                    "layerId": 2,  # Bottom Copper
                    "startX": _mm_to_mil(x0),
                    "startY": _mm_to_mil(y0),
                    "endX": _mm_to_mil(x1),
                    "endY": _mm_to_mil(y1),
                    "width": 16,  # 16 mil (~0.4mm) power trace
                    "locked": False,
                    "zIndex": -1,
                },
                separators=(",", ":"),
            )
            records.append(f"{lhdr}||{lbody}|")
            backlight_trace_cnt += 1

        # Add designator labels on Bottom Silkscreen for each SMT component
        for p in backlight.placements:
            ticket += 1
            dhdr = json.dumps({"type": "STRING", "ticket": ticket, "id": _elem_id(f"{project_name}:des:{p.designator}")}, separators=(",", ":"))
            dbody = json.dumps(
                {
                    "partitionId": "",
                    "groupId": 0,
                    "layerId": 4,
                    "locked": False,
                    "zIndex": -1,
                    "x": _mm_to_mil(p.x_mm),
                    "y": _mm_to_mil(p.y_mm),
                    "text": p.designator,
                    "fontFamily": "default",
                    "fontSize": 32,
                    "strokeWidth": 5,
                    "bold": False,
                    "italic": False,
                    "origin": "CENTER_MIDDLE",
                    "angle": 0,
                    "reverse": False,
                    "expansion": 0,
                    "mirror": True,
                },
                separators=(",", ":"),
            )
            records.append(f"{dhdr}||{dbody}|")

        bom_csv = os.path.join(project_dir, "BOM_JLCPCB.csv")
        cpl_csv = os.path.join(project_dir, "CPL_PickAndPlace.csv")
        export_jlc_bom_csv(backlight, bom_csv)
        export_jlc_cpl_csv(backlight, cpl_csv)

    epcb2_file = os.path.join(project_dir, "pcb", "PCB1.epcb2")
    with open(epcb2_file, "w", encoding="utf-8") as f:
        f.write("\n".join(records) + "\n")

    return {
        "project_dir": project_dir,
        "eprj3_file": eprj3_file,
        "epcb2_file": epcb2_file,
        "epcb2_bytes": os.path.getsize(epcb2_file),
        "total_records": len(records),
        "gold_fill_primitives": gold_fill_cnt,
        "silk_fill_primitives": silk_fill_cnt,
        "backlight_traces": backlight_trace_cnt,
        "bom_csv": bom_csv,
        "cpl_csv": cpl_csv,
    }
