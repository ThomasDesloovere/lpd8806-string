#!/usr/bin/env python3
"""Power-budget helper for the LPD8806 6-channel LED string.

LPD8806 facts used here (see docs/wiring.md for sources):
  * one LPD8806 has six constant-current outputs, each nominally 18 mA
  * one 6-in-1 LED per driver therefore uses all six outputs
    (PCB label RGBWPY: R, G, B, W, P = purple/UV ~395 nm, Y = yellow/amber ~589 nm)
  * a conservative channel rating is 20 mA (Adafruit rates LPD8806 strips at
    120 mA per 2-LED segment = 60 mA per 3-channel LED = 20 mA/channel)
  * quiescent draw is not specified per LED; the firmware model uses 1 mA/LED
  * ESP32/ESP8266 + Wi-Fi budget: 500 mA (conservative)
  * PSU sizing target: 25 % headroom on top of worst-case LEDs + MCU

The script produces a budget for a given LED count and (optionally) a given
5 V PSU, including the firmware `max_current_ma` cap to put in the YAML.

Only the Python standard library is required.

Examples:
    python3 tools/power_budget.py                        # 10 LEDs, auto PSU
    python3 tools/power_budget.py --leds 20 --psu-amps 5
    python3 tools/power_budget.py --leds 10 --yaml
    python3 tools/power_budget.py --table
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass

# --- Model constants ---------------------------------------------------------

CHANNELS_PER_LED = 6           # Default: one 6-channel LED per LPD8806
CHANNELS_PER_DRIVER = 6        # LPD8806 has six outputs
MA_PER_CHANNEL = 18.0          # LPD8806 datasheet nominal constant current
IDLE_MA_PER_LED = 1.0          # Conservative firmware estimate
SPEC_MA_PER_CHANNEL = 20.0     # Adafruit strip rating: 60 mA per RGB (3-ch) LED
ESP_MA = 500.0                 # ESP32/ESP8266 + Wi-Fi budget
PSU_HEADROOM = 1.25            # 25 % headroom
SYSTEM_RESERVE_MA = 500.0      # Extra margin kept below the PSU's rating
FUSE_HEADROOM = 1.10           # Fuse must not nuisance-blow at worst-case draw
LEDS_PER_POWER_FEED = 20       # Inject 5 V/GND about every 20 six-channel LEDs

PSU_SIZES_A = (2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0, 15.0, 20.0,
               30.0, 40.0, 50.0, 60.0, 75.0, 100.0)
FUSE_SIZES_A = (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 7.5, 8.0,
                10.0, 12.0, 15.0, 20.0, 25.0, 30.0)
TABLE_LED_COUNTS = (1, 5, 10, 20, 30)


def _next_standard(value: float, sizes: tuple[float, ...]) -> float:
    """Smallest standard rating >= value (or the largest if value is above all)."""
    for size in sizes:
        if size >= value - 1e-9:
            return size
    return sizes[-1]


def _round_up(value: float, step: float) -> float:
    return math.ceil(value / step - 1e-9) * step


@dataclass
class Budget:
    leds: int
    lpd8806_drivers: int
    channels_per_led: int
    ma_per_channel: float
    idle_ma_per_led: float
    estimated_strip_ma: float
    spec_strip_ma: float
    esp_ma: float
    worst_case_total_ma: float
    recommended_psu_a: float
    selected_psu_a: float
    selected_psu_is_smaller_than_recommended: bool
    psu_has_headroom: bool
    recommended_fuse_a: float
    fuse_exceeds_psu: bool
    max_current_ma: float
    cap_ceiling_ma: float
    full_white_clipped: bool
    power_injection_feeds: int
    warnings: list[str]


def calculate(
    leds: int,
    channels_per_led: int = CHANNELS_PER_LED,
    ma_per_channel: float = MA_PER_CHANNEL,
    idle_ma_per_led: float = IDLE_MA_PER_LED,
    psu_amps: float | None = None,
    esp_ma: float = ESP_MA,
) -> Budget:
    """Calculate strip, PSU, fuse and firmware current-cap figures."""
    if leds <= 0:
        raise ValueError("leds must be > 0")
    if channels_per_led <= 0:
        raise ValueError("channels_per_led must be > 0")
    if ma_per_channel <= 0:
        raise ValueError("ma_per_channel must be > 0")
    if idle_ma_per_led < 0:
        raise ValueError("idle_ma_per_led must be >= 0")
    if psu_amps is not None and psu_amps <= 0:
        raise ValueError("psu_amps must be > 0")
    if esp_ma < 0:
        raise ValueError("esp_ma must be >= 0")

    warnings: list[str] = []

    channels_total = leds * channels_per_led
    drivers = math.ceil(channels_total / CHANNELS_PER_DRIVER)
    if channels_total % CHANNELS_PER_DRIVER:
        warnings.append(
            f"{channels_total} channels do not divide evenly into 6-channel LPD8806 "
            f"drivers ({drivers} drivers needed, {drivers * 6 - channels_total} outputs "
            "unused)."
        )
    estimated_strip_ma = leds * (channels_per_led * ma_per_channel + idle_ma_per_led)
    spec_strip_ma = channels_total * SPEC_MA_PER_CHANNEL
    worst_case_total_ma = spec_strip_ma + esp_ma

    psu_need_a = worst_case_total_ma * PSU_HEADROOM / 1000.0
    recommended_psu_a = _next_standard(psu_need_a, PSU_SIZES_A)
    if psu_need_a > PSU_SIZES_A[-1]:
        warnings.append(
            f"Required PSU current ({psu_need_a:.1f} A) exceeds the largest standard "
            f"size in this table ({PSU_SIZES_A[-1]:.0f} A); use a larger supply or "
            "split the LEDs into separately powered sections."
        )

    selected_psu_a = recommended_psu_a if psu_amps is None else float(psu_amps)
    psu_ma = selected_psu_a * 1000.0
    psu_is_small = selected_psu_a < recommended_psu_a - 1e-9
    if psu_is_small:
        warnings.append(
            f"The {selected_psu_a:g} A supply is below the recommended "
            f"{recommended_psu_a:g} A for 25% headroom; the firmware cap below keeps "
            "the LEDs within it, but a larger supply is preferable."
        )
    if psu_ma < worst_case_total_ma - 1e-9:
        warnings.append(
            f"The {selected_psu_a:g} A supply is below the worst-case full-white draw "
            f"({worst_case_total_ma / 1000:.2f} A including the MCU). The firmware "
            "cap reduces LED brightness to keep total draw below the supply rating; "
            "a larger supply avoids dimming."
        )

    fuse_a = _next_standard(worst_case_total_ma * FUSE_HEADROOM / 1000.0, FUSE_SIZES_A)
    fuse_exceeds_psu = fuse_a > selected_psu_a + 1e-9
    if fuse_exceeds_psu:
        warnings.append(
            f"The next standard fuse ({fuse_a:g} A) exceeds the "
            f"{selected_psu_a:g} A supply rating. Never fit a fuse larger than the "
            "supply/wiring rating; use a supply with a higher rating or one with a "
            "built-in current limit."
        )

    # Keep the PSU below its rating: MCU + a 500 mA system reserve, then round to
    # a 500 mA step above the modelled full-white draw (capped by the PSU ceiling).
    cap_ceiling_ma = psu_ma - esp_ma - SYSTEM_RESERVE_MA
    if cap_ceiling_ma <= 0:
        warnings.append(
            f"The {selected_psu_a:g} A supply leaves no current for LEDs after the "
            f"{esp_ma / 1000:.1f} A MCU budget and {SYSTEM_RESERVE_MA / 1000:.1f} A "
            "reserve."
        )
        cap_ceiling_ma = 0.0
    desired_cap_ma = _round_up(estimated_strip_ma + 500.0, 500.0)
    max_current_ma = min(cap_ceiling_ma, desired_cap_ma)
    full_white_clipped = estimated_strip_ma > max_current_ma + 1e-9
    if full_white_clipped and cap_ceiling_ma > 0:
        warnings.append(
            f"Full-white draw ({estimated_strip_ma / 1000:.2f} A by the "
            f"{ma_per_channel:g} mA/channel model) exceeds the safe firmware cap "
            f"({max_current_ma / 1000:.2f} A); full white will be automatically "
            "dimmed. A larger PSU removes the cap."
        )

    feeds = max(1, math.ceil(leds / LEDS_PER_POWER_FEED))
    if leds > LEDS_PER_POWER_FEED:
        warnings.append(
            f"Long run ({leds} 6-channel LEDs): inject 5 V/GND at both ends and about "
            f"every {LEDS_PER_POWER_FEED} LEDs ({feeds} or more feed points); never "
            "feed the whole string through one thin end wire."
        )

    return Budget(
        leds=leds,
        lpd8806_drivers=drivers,
        channels_per_led=channels_per_led,
        ma_per_channel=ma_per_channel,
        idle_ma_per_led=idle_ma_per_led,
        estimated_strip_ma=round(estimated_strip_ma, 1),
        spec_strip_ma=round(spec_strip_ma, 1),
        esp_ma=round(esp_ma, 1),
        worst_case_total_ma=round(worst_case_total_ma, 1),
        recommended_psu_a=recommended_psu_a,
        selected_psu_a=selected_psu_a,
        selected_psu_is_smaller_than_recommended=psu_is_small,
        psu_has_headroom=selected_psu_a >= psu_need_a - 1e-9,
        recommended_fuse_a=fuse_a,
        fuse_exceeds_psu=fuse_exceeds_psu,
        max_current_ma=max_current_ma,
        cap_ceiling_ma=cap_ceiling_ma,
        full_white_clipped=full_white_clipped,
        power_injection_feeds=feeds,
        warnings=warnings,
    )


def yaml_snippet(budget: Budget) -> str:
    """Substitutions block to paste into the board YAML file."""
    return "\n".join(
        [
            "substitutions:",
            f'  num_leds: "{budget.leds}"',
            f'  ma_per_channel: "{budget.ma_per_channel:g}"',
            f'  idle_ma_per_led: "{budget.idle_ma_per_led:g}"',
            f'  max_current_ma: "{budget.max_current_ma:g}"',
        ]
    )


def format_report(budget: Budget) -> str:
    """Human-readable budget report."""
    b = budget
    lines = [
        "LPD8806 6-channel LED string power budget",
        "=========================================",
        f"LEDs:                         {b.leds} x {b.channels_per_led}-channel  ({b.lpd8806_drivers} LPD8806 drivers)",
        f"Firmware channel model:       {b.ma_per_channel:g} mA/channel + {b.idle_ma_per_led:g} mA idle per LED",
        f"Estimated strip, full white:  {b.estimated_strip_ma / 1000:.2f} A  ({b.estimated_strip_ma:.0f} mA)",
        f"Spec maximum, full white:     {b.spec_strip_ma / 1000:.2f} A  ({SPEC_MA_PER_CHANNEL:g} mA/channel x {b.leds * b.channels_per_led} channels)",
        f"MCU budget:                   {b.esp_ma / 1000:.2f} A",
        f"Worst-case total:             {b.worst_case_total_ma / 1000:.2f} A",
        "",
        f"Recommended 5 V PSU:          {b.recommended_psu_a:g} A  (25% headroom)",
        f"Selected 5 V PSU:             {b.selected_psu_a:g} A",
        f"Recommended fuse:             {b.recommended_fuse_a:g} A  (on the 5 V feed)",
        f"Power injection feeds:        {b.power_injection_feeds}",
        "",
        f"Safe firmware cap:            {b.max_current_ma:.0f} mA  (all channels, LED string only)",
        f"  PSU ceiling for LED cap:    {b.cap_ceiling_ma:.0f} mA",
        f"  Full white clipped by cap:  {'YES' if b.full_white_clipped else 'no'}",
        "",
        "YAML substitutions",
        "------------------",
        yaml_snippet(b),
    ]
    if b.warnings:
        lines += ["", "Notes / warnings", "-----------------"]
        lines += [f"  * {w}" for w in b.warnings]
    return "\n".join(lines)


def format_table() -> str:
    """Markdown table for common 6-channel LED counts (auto-selected PSU)."""
    header = (
        "| LEDs | LPD8806 ICs | Est. strip full white | Worst case incl. MCU | "
        "PSU (≥25% headroom) | Fuse | Firmware cap |"
    )
    sep = "|---:|---:|---:|---:|---:|---:|---:|"
    rows = [header, sep]
    for leds in TABLE_LED_COUNTS:
        b = calculate(leds)
        rows.append(
            f"| {leds} | {b.lpd8806_drivers} | {b.estimated_strip_ma / 1000:.2f} A | "
            f"{b.worst_case_total_ma / 1000:.2f} A | 5 V / {b.recommended_psu_a:g} A | "
            f"{b.recommended_fuse_a:g} A | {b.max_current_ma / 1000:.2f} A |"
        )
    return "\n".join(rows)


def _parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Calculate LPD8806 6-channel LED strip current, PSU/fuse sizing and the ESPHome current cap.",
    )
    p.add_argument("--leds", type=int, default=10, help="number of 6-channel LEDs / LPD8806 drivers (default: 10)")
    p.add_argument(
        "--channels-per-led",
        type=int,
        default=CHANNELS_PER_LED,
        help=f"channels per LED (default: {CHANNELS_PER_LED}; use 3 for two RGB LEDs per driver)",
    )
    p.add_argument(
        "--ma-per-channel",
        type=float,
        default=MA_PER_CHANNEL,
        help=f"LED current per output channel in mA (default: {MA_PER_CHANNEL:g})",
    )
    p.add_argument(
        "--idle-ma",
        type=float,
        default=IDLE_MA_PER_LED,
        help=f"idle current per LED in mA (default: {IDLE_MA_PER_LED:g})",
    )
    p.add_argument(
        "--esp-ma",
        type=float,
        default=ESP_MA,
        help=f"MCU budget in mA (default: {ESP_MA:g}; ESP32-S2 and ESP8266 both fit)",
    )
    p.add_argument(
        "--psu-amps",
        type=float,
        default=None,
        help="your 5 V PSU rating in A (default: auto-recommend with 25%% headroom)",
    )
    out = p.add_mutually_exclusive_group()
    out.add_argument("--json", action="store_true", help="print machine-readable JSON")
    out.add_argument("--yaml", action="store_true", help="print only the YAML substitutions")
    out.add_argument("--table", action="store_true", help="print a Markdown table for common strips")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(sys.argv[1:] if argv is None else argv)
    if args.table:
        print(format_table())
        return 0
    try:
        budget = calculate(
            leds=args.leds,
            channels_per_led=args.channels_per_led,
            ma_per_channel=args.ma_per_channel,
            idle_ma_per_led=args.idle_ma,
            psu_amps=args.psu_amps,
            esp_ma=args.esp_ma,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(asdict(budget), indent=2))
    elif args.yaml:
        print(yaml_snippet(budget))
    else:
        print(format_report(budget))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
