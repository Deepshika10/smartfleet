"""Battery health strategy using the resistance-based health indicator.

`resistance_health_indicator_pct` is explicitly resistance-based and is NOT
capacity-based State of Health (SOH). Capacity measurements are unavailable.
Temperature, voltage and resistance abnormalities are separate condition flags.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
import math
from typing import Any, Iterable, Optional

import numpy as np

from ml.battery.battery_config import BatteryConfig, default_battery_config
from ml.battery.battery_data import BatteryReading, extract_battery_readings
from ml.common.health import (
    HealthStatusThresholds,
    build_health_result,
    degradation_state,
    health_confidence,
    unavailable_health_result,
)
from ml.common.stats import clamp, theil_sen_fit

STRATEGY_NAME = "battery_health_v1"
STRATEGY_VERSION = "battery-health-v1"

ASSUMPTIONS = [
    "Resistance reference, high-alert and end-of-life thresholds come from configurable BatteryConfig prototype assumptions, not validated electrochemistry or OEM limits.",
    "Health score is the resistance-based health indicator; it is NOT capacity-based State of Health (SOH). Capacity measurements are unavailable.",
    "Degradation is the robust internal-resistance growth rate per Equivalent Full Cycle (EFC) where a defensible positive trend exists.",
    "Temperature, voltage and resistance abnormalities are separate condition flags.",
]


@dataclass(frozen=True)
class BatteryHealthConfig:
    status_thresholds: HealthStatusThresholds = field(
        default_factory=HealthStatusThresholds
    )

    def __post_init__(self) -> None:
        if not isinstance(self.status_thresholds, HealthStatusThresholds):
            raise ValueError("status_thresholds must be a HealthStatusThresholds instance")

    def with_overrides(self, **overrides: object) -> "BatteryHealthConfig":
        return replace(self, **overrides)


def _resistance_health_indicator(current_resistance: float, cfg: BatteryConfig) -> float:
    """Same resistance-based indicator formula used by battery prediction."""
    span = cfg.resistance_eol_mohm - cfg.resistance_reference_mohm
    if span <= 0:
        return 0.0
    value = 100.0 * (cfg.resistance_eol_mohm - current_resistance) / span
    return float(clamp(value, 0.0, 100.0))


def _collapse_trend(
    readings: tuple[BatteryReading, ...],
) -> tuple[list[tuple[float, float, BatteryReading]], list[str], int, int]:
    flags: list[str] = []
    grouped: list[list[BatteryReading]] = []
    for reading in readings:
        if grouped and abs(reading.charge_cycles - grouped[-1][0].charge_cycles) <= 1e-9:
            grouped[-1].append(reading)
        else:
            grouped.append([reading])

    collapsed: list[tuple[float, float, BatteryReading]] = []
    duplicate_collapsed = 0
    non_monotonic_excluded = 0
    prev_cycles: Optional[float] = None
    for group in grouped:
        cycles = group[0].charge_cycles
        if len(group) > 1:
            duplicate_collapsed += len(group) - 1
        if prev_cycles is not None and cycles < prev_cycles - 1e-9:
            non_monotonic_excluded += len(group)
            continue
        resistance = float(np.mean([r.internal_resistance_mohm for r in group]))
        collapsed.append((cycles, resistance, group[-1]))
        prev_cycles = cycles
    if duplicate_collapsed:
        flags.append("duplicate_charge_cycles_collapsed")
    if non_monotonic_excluded:
        flags.append("non_monotonic_charge_cycles_excluded")
    return collapsed, flags, duplicate_collapsed, non_monotonic_excluded


def _abnormal_flags(latest: BatteryReading, cfg: BatteryConfig) -> list[dict]:
    flags: list[dict] = []

    def add(
        code: str,
        severity: str,
        metric: str,
        value: float,
        threshold: float,
        message: str,
    ) -> None:
        flags.append(
            {
                "code": code,
                "severity": severity,
                "metric": metric,
                "value": float(value),
                "threshold": float(threshold),
                "message": message,
            }
        )

    temperature = latest.battery_temperature_c
    if temperature >= cfg.temperature_high_alert_c:
        add(
            "temperature_high",
            "medium",
            "battery_temperature_c",
            temperature,
            cfg.temperature_high_alert_c,
            "Battery temperature is at or above the configured prototype high alert.",
        )
    if temperature <= cfg.temperature_low_alert_c:
        add(
            "temperature_low",
            "medium",
            "battery_temperature_c",
            temperature,
            cfg.temperature_low_alert_c,
            "Battery temperature is at or below the configured prototype low alert.",
        )

    voltage = latest.voltage_v
    if voltage <= cfg.voltage_low_alert_v:
        add(
            "voltage_low",
            "high",
            "voltage_v",
            voltage,
            cfg.voltage_low_alert_v,
            "Pack voltage is at or below the configured prototype low alert.",
        )
    if voltage >= cfg.voltage_high_alert_v:
        add(
            "voltage_high",
            "medium",
            "voltage_v",
            voltage,
            cfg.voltage_high_alert_v,
            "Pack voltage is at or above the configured prototype high alert.",
        )

    resistance = latest.internal_resistance_mohm
    if resistance >= cfg.resistance_high_alert_mohm:
        add(
            "resistance_high",
            "high",
            "internal_resistance_mohm",
            resistance,
            cfg.resistance_high_alert_mohm,
            "Internal resistance is at or above the configured prototype high alert.",
        )
    if resistance >= cfg.resistance_eol_mohm:
        add(
            "resistance_eol_reached",
            "critical",
            "internal_resistance_mohm",
            resistance,
            cfg.resistance_eol_mohm,
            "Internal resistance is at or above the configured prototype end-of-life projection threshold.",
        )
    return flags


def assess_battery_health(
    records: Iterable[Any],
    *,
    config: Optional[BatteryConfig] = None,
    health_config: Optional[BatteryHealthConfig] = None,
    component_type: str = "Battery",
    vehicle_id: Any = None,
    component_id: Any = None,
) -> dict:
    cfg = config or default_battery_config()
    hcfg = health_config or BatteryHealthConfig()
    strategy = {
        "name": STRATEGY_NAME,
        "version": STRATEGY_VERSION,
        "method": "resistance_health_indicator_with_theil_sen_resistance_growth_trend",
    }
    extraction = extract_battery_readings(
        records,
        component_type=component_type,
        vehicle_id=vehicle_id,
        component_id=component_id,
        config=cfg,
    )
    base_sufficiency = {
        "input_count": extraction.input_count,
        "accepted_count": extraction.accepted_count,
        "rejected_count": extraction.rejected_count,
        "min_required_readings": cfg.min_usable_readings,
        "min_charge_cycle_span": cfg.min_charge_cycle_span,
        "charge_cycle_span": extraction.charge_cycle_span,
    }
    if extraction.status != "ok":
        return unavailable_health_result(
            component_type="Battery",
            reasons=list(extraction.reasons) or ["insufficient_data"],
            quality_flags=list(extraction.flags),
            data_sufficiency=base_sufficiency,
            explanation={
                "summary": "Insufficient valid Battery telemetry for health assessment."
            },
            assumptions=ASSUMPTIONS,
            strategy=strategy,
        )

    collapsed, trend_flags, dup_collapsed, nonmono_excluded = _collapse_trend(
        extraction.readings
    )
    quality_flags = list(extraction.flags)
    for flag in trend_flags:
        if flag not in quality_flags:
            quality_flags.append(flag)
    if len(collapsed) > cfg.trend_max_readings:
        collapsed = collapsed[-cfg.trend_max_readings :]
        quality_flags.append("recent_trend_window_applied")

    latest = extraction.readings[-1]
    current_resistance = float(latest.internal_resistance_mohm)
    health_score = round(_resistance_health_indicator(current_resistance, cfg), 2)
    health_status = hcfg.status_thresholds.classify(health_score)
    resistance_margin = max(0.0, float(cfg.resistance_eol_mohm) - current_resistance)

    trend_points = len(collapsed)
    cycle_span = (
        collapsed[-1][0] - collapsed[0][0] if len(collapsed) >= 2 else 0.0
    )
    if trend_points < 2:
        degradation = degradation_state(
            available=False,
            metric="internal_resistance_mohm",
            unit="mΩ/EFC",
            reason="insufficient_resistance_trend_points",
            details={"trend_points": trend_points},
        )
    elif cycle_span < cfg.min_charge_cycle_span:
        degradation = degradation_state(
            available=False,
            metric="internal_resistance_mohm",
            unit="mΩ/EFC",
            reason="insufficient_charge_cycle_span",
            details={
                "trend_points": trend_points,
                "charge_cycle_span": cycle_span,
            },
        )
    else:
        xs = [point[0] for point in collapsed]
        ys = [point[1] for point in collapsed]
        slope, _ = theil_sen_fit(xs, ys)
        if not math.isfinite(slope):
            degradation = degradation_state(
                available=False,
                metric="internal_resistance_mohm",
                unit="mΩ/EFC",
                reason="undefined_resistance_growth_trend",
                details={"trend_points": trend_points},
            )
        elif slope <= cfg.min_resistance_growth_mohm_per_cycle:
            quality_flags.append("insufficient_resistance_growth_trend")
            degradation = degradation_state(
                available=False,
                metric="internal_resistance_mohm",
                unit="mΩ/EFC",
                reason="insufficient_resistance_growth_trend",
                details={
                    "trend_points": trend_points,
                    "charge_cycle_span": cycle_span,
                    "resistance_slope_mohm_per_cycle": slope,
                },
            )
        else:
            degradation = degradation_state(
                available=True,
                value=round(float(slope), 8),
                metric="internal_resistance_mohm",
                unit="mΩ/EFC",
                basis="theil_sen_resistance_growth",
                details={
                    "trend_points": trend_points,
                    "charge_cycle_span": cycle_span,
                    "duplicate_charge_cycles_collapsed": dup_collapsed,
                    "non_monotonic_charge_cycles_excluded": nonmono_excluded,
                },
            )

    health_indicator = {
        "name": "resistance_health_indicator_pct",
        "value": health_score,
        "unit": "%",
        "basis": "internal_resistance_vs_prototype_thresholds",
        "capacity_soh_available": False,
        "note": "Not capacity-based State of Health; capacity measurements are unavailable.",
        "current_resistance_mohm": current_resistance,
        "reference_resistance_mohm": float(cfg.resistance_reference_mohm),
        "eol_resistance_mohm": float(cfg.resistance_eol_mohm),
        "resistance_margin_to_eol_mohm": resistance_margin,
    }
    flags = _abnormal_flags(latest, cfg)
    data_sufficiency = {
        **base_sufficiency,
        "trend_points": trend_points,
        "min_resistance_growth_mohm_per_cycle": cfg.min_resistance_growth_mohm_per_cycle,
        "degradation_trend_available": degradation["available"],
    }
    explanation = {
        "summary": (
            "Battery health is the resistance-based health indicator derived from "
            "internal resistance against prototype reference/end-of-life thresholds. "
            "It is NOT capacity-based State of Health (SOH). Degradation uses a "
            "robust Theil-Sen resistance-growth trend where available."
        ),
        "health_indicator_name": "resistance_health_indicator_pct",
        "capacity_soh_available": False,
        "capacity_soh_note": (
            "Not capacity-based State of Health; capacity measurements are unavailable."
        ),
        "current_resistance_mohm": current_resistance,
        "resistance_margin_to_eol_mohm": resistance_margin,
        "reference_resistance_mohm": float(cfg.resistance_reference_mohm),
        "eol_resistance_mohm": float(cfg.resistance_eol_mohm),
        "abnormal_condition_note": (
            "Temperature, voltage and resistance flags are separate operational "
            "condition indicators."
        ),
        "data_quality_notes": {
            "duplicate_charge_cycles_collapsed": dup_collapsed,
            "non_monotonic_charge_cycles_excluded": nonmono_excluded,
        },
    }
    return build_health_result(
        component_type="Battery",
        status="ok",
        health_score=health_score,
        health_status=health_status,
        confidence=health_confidence(
            degradation_available=degradation["available"],
            rejected_count=extraction.rejected_count,
        ),
        data_sufficiency=data_sufficiency,
        degradation=degradation,
        health_indicators=[health_indicator],
        abnormal_flags=flags,
        explanation=explanation,
        assumptions=ASSUMPTIONS,
        quality_flags=quality_flags,
        reasons=[],
        strategy=strategy,
        details={
            "health_indicator": health_indicator,
            "resistance_health_indicator_pct": health_score,
            "capacity_soh_available": False,
            "current_resistance_mohm": current_resistance,
            "resistance_margin_to_eol_mohm": resistance_margin,
            "reference_resistance_mohm": float(cfg.resistance_reference_mohm),
            "eol_resistance_mohm": float(cfg.resistance_eol_mohm),
        },
    )


__all__ = [
    "ASSUMPTIONS",
    "BatteryHealthConfig",
    "STRATEGY_NAME",
    "STRATEGY_VERSION",
    "assess_battery_health",
]
