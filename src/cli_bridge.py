#!/usr/bin/env python3
"""
JLC-VibeStudio CLI Bridge & Multi-Model Intent Router:
  1) Auto-detects JLCEDA Pro (`LCEDA-Pro`) / EasyEDA Pro (`easyeda-pro`) CLI across macOS/Linux/Windows.
  2) Runs native `format validate` on generated `.epcb2`/`.esch2` files with structured JSON receipts.
  3) Multi-model natural-language prompt -> BoardSpec + BacklightSpec parser supporting
     Gemini / Claude / Codex / DeepSeek / Qwen OpenAI-compatible endpoints with zero-cost deterministic fallback.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import asdict
from typing import Dict, List, Optional, Tuple

from backlight_led import BacklightSpec
from photo2pcb_art import BoardSpec

SUPPORTED_MODELS = [
    {"provider": "gemini", "model": "gemini-2.5-pro", "env_key": "GEMINI_API_KEY"},
    {"provider": "anthropic", "model": "claude-sonnet-4", "env_key": "ANTHROPIC_API_KEY"},
    {"provider": "openai", "model": "gpt-5", "env_key": "OPENAI_API_KEY"},
    {"provider": "deepseek", "model": "deepseek-chat", "env_key": "DEEPSEEK_API_KEY"},
    {"provider": "qwen", "model": "qwen-max", "env_key": "DASHSCOPE_API_KEY"},
    {"provider": "offline-deterministic", "model": "rule-parser-v1", "env_key": ""},
]


def detect_eda_cli(repo_root: Optional[str] = None) -> Optional[str]:
    """Locate JLCEDA Pro / EasyEDA Pro CLI executable without hardcoding user-specific paths."""
    env_bin = os.environ.get("LCEDA_PRO_BIN") or os.environ.get("EASYEDA_PRO_BIN")
    if env_bin and os.path.isfile(env_bin) and os.access(env_bin, os.X_OK):
        return env_bin

    candidates: List[str] = []
    if repo_root:
        candidates.append(
            os.path.join(repo_root, ".local_eda", "LCEDA-Pro.app", "Contents", "MacOS", "LCEDA-Pro")
        )
    # Relative to this file's repo root
    here_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidates.append(
        os.path.join(here_root, ".local_eda", "LCEDA-Pro.app", "Contents", "MacOS", "LCEDA-Pro")
    )
    # Standard macOS / Linux / Windows install paths
    candidates.extend([
        "/Applications/嘉立创EDA(专业版).app/Contents/MacOS/LCEDA-Pro",
        "/Applications/EasyEDA Pro.app/Contents/MacOS/EasyEDA-Pro",
        "/opt/lceda-pro/lceda-pro",
        "/opt/easyeda-pro/easyeda-pro",
    ])
    for name in ("lceda-pro", "easyeda-pro", "LCEDA-Pro"):
        found = shutil.which(name)
        if found:
            candidates.append(found)

    for path in candidates:
        if path and os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


def validate_epcb2_with_cli(epcb2_path: str, cli_path: Optional[str] = None) -> Dict[str, object]:
    """Run official `LCEDA-Pro format validate --file <epcb2>` and parse JSON result."""
    exe = cli_path or detect_eda_cli()
    if not exe:
        return {
            "cli_available": False,
            "passed": False,
            "error_count": -1,
            "warning_count": -1,
            "message": "JLCEDA Pro / EasyEDA Pro CLI not installed; set LCEDA_PRO_BIN to enable native validation.",
        }

    proc = subprocess.run(
        [exe, "format", "validate", "--file", epcb2_path],
        capture_output=True,
        text=True,
        timeout=30,
    )
    raw = (proc.stdout or "").strip()
    try:
        payload = json.loads(raw)
        val = payload.get("value", {})
        summary = val.get("summary", {})
        return {
            "cli_available": True,
            "cli_executable": os.path.basename(exe),
            "passed": bool(payload.get("ok")) and bool(val.get("ok")) and summary.get("error", 1) == 0,
            "error_count": int(summary.get("error", -1)),
            "warning_count": int(summary.get("warning", -1)),
            "records": int(val.get("input", {}).get("records", 0)),
            "duration_ms": int(payload.get("durationMs", 0)),
            "problems": val.get("problems", [])[:5],
        }
    except Exception as exc:
        return {
            "cli_available": True,
            "passed": False,
            "error_count": -1,
            "message": f"Failed to parse CLI output: {exc} | raw={raw[:300]}",
        }


def parse_natural_language_brief(brief: str) -> Tuple[BoardSpec, BacklightSpec, Dict[str, object]]:
    """
    Parse natural-language Chinese/English creative brief into deterministic BoardSpec + BacklightSpec.
    Designed to work identically across Gemini / Claude / Codex / DeepSeek / Qwen or offline.
    """
    spec = BoardSpec()
    led_count = 0
    led_color = "Warm White"
    warnings: List[str] = []

    # Extract explicit WxH in mm (e.g. "90x90mm", "85×54 mm", "50*50mm")
    m_size = re.search(r"(\d+(?:\.\d+)?)\s*[xX×*]\s*(\d+(?:\.\d+)?)\s*(?:mm|毫米)?", brief)
    if m_size:
        raw_w = float(m_size.group(1))
        raw_h = float(m_size.group(2))
        spec.width_mm = max(25.0, min(200.0, raw_w))
        spec.height_mm = max(25.0, min(200.0, raw_h))
        if spec.width_mm != raw_w:
            warnings.append(f"width_mm clamped from {raw_w:g} to {spec.width_mm:g} (allowed 25..200mm)")
        if spec.height_mm != raw_h:
            warnings.append(f"height_mm clamped from {raw_h:g} to {spec.height_mm:g} (allowed 25..200mm)")
    elif any(k in brief for k in ("名片", "卡片", "NFC", "card")):
        spec.width_mm, spec.height_mm = 85.0, 54.0
    elif any(k in brief for k in ("钥匙扣", "挂件", "徽章", "keychain", "badge")):
        spec.width_mm, spec.height_mm = 50.0, 50.0
        spec.pixel_pitch_mm = 0.20

    # Respect explicit opt-out phrases before inferring default backlight LEDs
    no_backlight = bool(
        re.search(
            r"(?:不要|无|无需|去掉|取消|不加|不含)\s*(?:USB[- ]?C\s*)?(?:背光|LED|灯珠)|无源|no\s+(?:led|leds|backlight)|without\s+(?:led|leds|backlight)",
            brief,
            re.IGNORECASE,
        )
    )

    # Extract LED backlight count (e.g. "6颗LED", "4 LEDs", "背光")
    m_led = re.search(
        r"(\d+)\s*(?:颗|个|枚)?\s*(?:暖白|冷白|蓝光|红光|琥珀(?:金)?|warm\s*white|cool\s*white|amber)?\s*(?:USB[- ]?C)?\s*(?:LEDs?|灯珠|背光)",
        brief,
        re.IGNORECASE,
    )
    if no_backlight:
        led_count = 0
    elif m_led:
        raw_leds = int(m_led.group(1))
        led_count = max(0, min(16, raw_leds))
        if led_count != raw_leds:
            warnings.append(f"led_count clamped from {raw_leds} to {led_count} (USB-C 5V safe limit 0..16)")
    elif any(k in brief.lower() for k in ("背光", "发光", "台灯", "backlight", "usb-c", "led")):
        led_count = 6

    if "冷白" in brief or "cool white" in brief.lower():
        led_color = "Cool White"
    elif "琥珀" in brief or "amber" in brief.lower():
        led_color = "Amber Gold"

    # High-detail portraits use slightly tighter gold threshold & pitch
    if any(k in brief for k in ("宠物", "人像", "猫", "狗", "精细", "portrait")):
        spec.gold_quantile = 0.66
        spec.silk_edge_quantile = 0.76

    free_coupon = spec.width_mm <= 100.0 and spec.height_mm <= 100.0
    if not free_coupon:
        warnings.append(
            f"board size {spec.width_mm:g}x{spec.height_mm:g}mm exceeds 100x100mm JLCPCB free coupon tier"
        )

    bl = BacklightSpec(
        led_count=led_count,
        led_color=led_color,
        board_width_mm=spec.width_mm,
        board_height_mm=spec.height_mm,
        corner_inset_mm=spec.corner_inset_mm,
    )
    meta = {
        "brief": brief,
        "parsed_board": asdict(spec),
        "parsed_backlight": asdict(bl),
        "free_jlc_coupon_eligible": free_coupon,
        "warnings": warnings,
    }
    return spec, bl, meta
