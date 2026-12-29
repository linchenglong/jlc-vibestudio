#!/usr/bin/env python3
"""
JLC-VibeStudio Backlight Hardware Designer:
Computes backside USB-C 5V Warm-White LED backlight circuitry, E24 current-limiting
resistors, thermal derating, JLCPCB Basic-Part BOM, and Pick-and-Place CPL coordinates.
"""
from __future__ import annotations

import csv
import math
import os
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

# Standard E24 resistor values (10 ohm to 10k ohm) with common JLCPCB Basic LCSC IDs
E24_OHMS_LCSC: List[Tuple[int, str]] = [
    (47, "C23181"),
    (51, "C23193"),
    (68, "C23212"),
    (75, "C23234"),
    (100, "C22775"),
    (120, "C22787"),
    (150, "C22808"),
    (180, "C22829"),
    (200, "C22839"),
    (220, "C22962"),
    (240, "C22974"),
    (270, "C22966"),
    (300, "C23024"),
    (330, "C23138"),
    (390, "C23151"),
    (470, "C23179"),
    (510, "C23190"),
    (680, "C23231"),
    (1000, "C21190"),
]


@dataclass
class BacklightSpec:
    led_count: int = 6                 # Parallel backside 0603 LEDs
    vcc_v: float = 5.0                 # USB-C 5V VBUS
    led_vf_v: float = 3.0              # Typical warm-white 0603 LED forward voltage
    target_led_ma: float = 12.0        # Safe eye-friendly ambient brightness per LED
    led_color: str = "Warm White"
    board_width_mm: float = 95.0
    board_height_mm: float = 95.0
    corner_inset_mm: float = 4.5


@dataclass
class ComponentPlacement:
    designator: str
    comment: str
    footprint: str
    lcsc_part: str
    x_mm: float
    y_mm: float
    rotation_deg: float
    layer: str = "Bottom"


@dataclass
class BacklightDesign:
    spec: BacklightSpec
    resistor_ohm: int
    resistor_lcsc: str
    actual_led_ma: float
    resistor_power_mw: float
    total_usb_ma: float
    thermal_safe: bool
    usb_safe: bool
    placements: List[ComponentPlacement] = field(default_factory=list)
    net_segments_mm: List[Tuple[str, float, float, float, float]] = field(default_factory=list)

    def to_summary(self) -> Dict[str, object]:
        return {
            "led_count": self.spec.led_count,
            "led_color": self.spec.led_color,
            "vcc_v": self.spec.vcc_v,
            "led_vf_v": self.spec.led_vf_v,
            "series_resistor_ohm": self.resistor_ohm,
            "resistor_lcsc_basic": self.resistor_lcsc,
            "actual_led_ma": round(self.actual_led_ma, 2),
            "resistor_power_mw": round(self.resistor_power_mw, 2),
            "total_usb_ma": round(self.total_usb_ma, 2),
            "thermal_safe_0603_50mw": self.thermal_safe,
            "usb_500ma_safe": self.usb_safe,
            "component_count": len(self.placements),
        }


def select_e24_resistor(vcc_v: float, vf_v: float, target_ma: float) -> Tuple[int, str]:
    """Select smallest E24 standard resistor >= ideal R so LED never exceeds target current."""
    if vcc_v <= vf_v:
        raise ValueError(f"Vcc ({vcc_v}V) must exceed LED Vf ({vf_v}V)")
    r_ideal = (vcc_v - vf_v) / (target_ma / 1000.0)
    for ohm, lcsc in E24_OHMS_LCSC:
        if ohm >= r_ideal:
            return ohm, lcsc
    return E24_OHMS_LCSC[-1]


def design_backlight_circuit(spec: BacklightSpec) -> BacklightDesign:
    """Design complete backside USB-C 5V LED backlight with CC pulldowns, bypass cap & layout."""
    if spec.led_count < 0 or spec.led_count > 16:
        raise ValueError("led_count must be between 0 and 16 for 5V USB-C ambient art boards")

    if spec.led_count == 0:
        return BacklightDesign(
            spec=spec,
            resistor_ohm=0,
            resistor_lcsc="",
            actual_led_ma=0.0,
            resistor_power_mw=0.0,
            total_usb_ma=0.0,
            thermal_safe=True,
            usb_safe=True,
            placements=[],
            net_segments_mm=[],
        )

    r_ohm, r_lcsc = select_e24_resistor(spec.vcc_v, spec.led_vf_v, spec.target_led_ma)
    v_drop = spec.vcc_v - spec.led_vf_v
    i_led_a = v_drop / r_ohm
    actual_led_ma = i_led_a * 1000.0
    p_res_mw = (i_led_a ** 2) * r_ohm * 1000.0
    total_usb_ma = actual_led_ma * spec.led_count + 2.0  # ~2mA USB-C CC overhead

    # 0603 standard resistor rated 100mW -> enforce 50% derating floor (<= 50mW)
    thermal_safe = p_res_mw <= 50.0
    usb_safe = total_usb_ma <= 500.0

    w, h = spec.board_width_mm, spec.board_height_mm
    cx = round(w / 2.0, 2)

    placements: List[ComponentPlacement] = [
        # Bottom-edge centered USB-C 6-pin Power-Only receptacle (JLCPCB Basic C165948)
        ComponentPlacement("J1", "TYPE-C-31-M-12 (USB-C 6P 5V)", "USB-C-SMD_TYPE-C-31-M-12", "C165948", cx, 4.2, 0.0),
        # Mandatory 5.1k CC1 & CC2 pulldown resistors so USB-C PD chargers supply 5V!
        ComponentPlacement("R_CC1", "5.1k 1%", "R0603", "C23186", round(cx - 5.5, 2), 9.0, 90.0),
        ComponentPlacement("R_CC2", "5.1k 1%", "R0603", "C23186", round(cx + 5.5, 2), 9.0, 90.0),
        # Local 100nF VBUS bypass capacitor
        ComponentPlacement("C1", "100nF 50V X7R", "C0603", "C14663", cx, 11.5, 0.0),
    ]

    # Distribute LEDs + paired current-limiting resistors neatly along an inner perimeter ring
    # keeping clear of the 4 corner M3 holes (inset + 5mm safe clearance)
    safe_margin = max(spec.corner_inset_mm + 6.5, 11.0)
    rx = max(8.0, (w / 2.0) - safe_margin)
    ry = max(8.0, (h / 2.0) - safe_margin)
    cy = h / 2.0

    net_segments: List[Tuple[str, float, float, float, float]] = [
        # Main 5V trunk from USB-C J1 up to C1
        ("VCC_5V", cx, 4.2, cx, 11.5),
        ("GND", round(cx - 5.5, 2), 9.0, round(cx + 5.5, 2), 9.0),
    ]

    prev_vcc: Tuple[float, float] = (cx, 11.5)
    for idx in range(spec.led_count):
        # Evenly space LEDs starting from top-left clockwise so bottom USB-C region stays clean
        angle_deg = 210.0 - (idx * 240.0 / max(1, spec.led_count - 1)) if spec.led_count > 1 else 90.0
        rad = math.radians(angle_deg)
        lx = round(cx + rx * math.cos(rad), 2)
        ly = round(cy + ry * math.sin(rad), 2)
        # Series resistor placed 3.5mm radially inward from LED
        rx_pos = round(cx + max(3.0, rx - 3.5) * math.cos(rad), 2)
        ry_pos = round(cy + max(3.0, ry - 3.5) * math.sin(rad), 2)

        placements.append(
            ComponentPlacement(f"D{idx + 1}", f"LED 0603 {spec.led_color}", "LED0603", "C2286", lx, ly, round(angle_deg % 360.0, 1))
        )
        placements.append(
            ComponentPlacement(f"R{idx + 1}", f"{r_ohm}R 1%", "R0603", r_lcsc, rx_pos, ry_pos, round(angle_deg % 360.0, 1))
        )
        # Daisy-chain 5V bus to R_i, short tap R_i -> D_i
        net_segments.append(("VCC_5V", prev_vcc[0], prev_vcc[1], rx_pos, ry_pos))
        net_segments.append((f"LED_NET_{idx + 1}", rx_pos, ry_pos, lx, ly))
        prev_vcc = (rx_pos, ry_pos)

    return BacklightDesign(
        spec=spec,
        resistor_ohm=r_ohm,
        resistor_lcsc=r_lcsc,
        actual_led_ma=actual_led_ma,
        resistor_power_mw=p_res_mw,
        total_usb_ma=total_usb_ma,
        thermal_safe=thermal_safe,
        usb_safe=usb_safe,
        placements=placements,
        net_segments_mm=net_segments,
    )


def export_jlc_bom_csv(design: BacklightDesign, out_csv: str) -> None:
    """Export JLCPCB SMT Assembly-compatible BOM grouped by LCSC Part #."""
    grouped: Dict[str, List[ComponentPlacement]] = {}
    for p in design.placements:
        grouped.setdefault(p.lcsc_part, []).append(p)

    os.makedirs(os.path.dirname(os.path.abspath(out_csv)), exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Quantity"])
        for lcsc, items in grouped.items():
            w.writerow([
                items[0].comment,
                ",".join(it.designator for it in items),
                items[0].footprint,
                lcsc,
                len(items),
            ])


def export_jlc_cpl_csv(design: BacklightDesign, out_csv: str) -> None:
    """Export JLCPCB Pick-and-Place CPL file (mm coordinates, Bottom SMT layer)."""
    os.makedirs(os.path.dirname(os.path.abspath(out_csv)), exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for p in design.placements:
            w.writerow([p.designator, f"{p.x_mm:.2f}mm", f"{p.y_mm:.2f}mm", p.layer, f"{p.rotation_deg:.1f}"])
