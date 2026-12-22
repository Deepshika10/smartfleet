"""Battery degradation assessment and cycle-based RUL prediction.

Health output is explicitly resistance-based (`resistance_health_indicator_pct`),
not capacity-based State of Health. No capacity measurements exist in telemetry.
"""

from __future__ import annotations

import math
from typing import Any, Iterable, Optional

import numpy as np

from ml.battery.battery_config import BatteryConfig, default_battery_config
from ml.battery.battery_data import BatteryReading, extract_battery_readings
from ml.common.results import build_envelope, insufficient_envelope
from ml.common.stats import (
    bootstrap_percentile_interval,
    clamp,
    moving_block_resample,
    theil_sen_fit,
    theil_sen_slope,
)

UNIT = "charge_cycles"
MODEL_NAME = "battery_resistance_trend_projection"
MODEL_TYPE = "statistical_physics_informed_projection"
METHOD = "theil_sen_resistance_growth_projection"
ASSUMPTIONS = [
    "Prototype resistance/temperature/voltage thresholds are configurable synthetic assumptions, not validated electrochemistry or OEM limits.",
    "Battery voltage is treated as a pack-level synthetic signal; voltage thresholds are prototype assumptions.",
    "Output health is resistance_health_indicator_pct, not capacity-based State of Health; capacity measurements are unavailable.",
    "RUL is in cumulative Equivalent Full Cycles (EFC) only when sufficient valid trend data and a defensible resistance-growth trend exist.",
]


def _abnormal_flags(latest: BatteryReading, cfg: BatteryConfig) -> list[dict]:
    flags: list[dict] = []
    def add(code: str, severity: str, metric: str, value: float, threshold: float, message: str) -> None:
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

    t = latest.battery_temperature_c
    if t >= cfg.temperature_high_alert_c:
        add("temperature_high", "medium", "battery_temperature_c", t, cfg.temperature_high_alert_c, "Battery temperature at or above prototype high alert.")
    if t <= cfg.temperature_low_alert_c:
        add("temperature_low", "medium", "battery_temperature_c", t, cfg.temperature_low_alert_c, "Battery temperature at or below prototype low alert.")

    v = latest.voltage_v
    if v <= cfg.voltage_low_alert_v:
        add("voltage_low", "high", "voltage_v", v, cfg.voltage_low_alert_v, "Pack voltage at or below prototype low alert.")
    if v >= cfg.voltage_high_alert_v:
        add("voltage_high", "medium", "voltage_v", v, cfg.voltage_high_alert_v, "Pack voltage at or above prototype high alert.")

    r = latest.internal_resistance_mohm
    if r >= cfg.resistance_high_alert_mohm:
        add("resistance_high", "high", "internal_resistance_mohm", r, cfg.resistance_high_alert_mohm, "Internal resistance at or above prototype high alert.")
    if r >= cfg.resistance_eol_mohm:
        add("resistance_eol_reached", "critical", "internal_resistance_mohm", r, cfg.resistance_eol_mohm, "Internal resistance at or above prototype end-of-life projection threshold.")
    return flags


def _resistance_health_indicator(current_resistance: float, cfg: BatteryConfig) -> float:
    span = cfg.resistance_eol_mohm - cfg.resistance_reference_mohm
    if span <= 0:
        return 0.0
    value = 100.0 * (cfg.resistance_eol_mohm - current_resistance) / span
    return float(clamp(value, 0.0, 100.0))


def _collapse_battery_trend(readings: tuple[BatteryReading, ...]) -> tuple[list[tuple[float, float, BatteryReading]], list[str], int, int]:
    flags: list[str] = []
    grouped: list[list[BatteryReading]] = []
    for reading in readings:
        if grouped and abs(reading.charge_cycles - grouped[-1][0].charge_cycles) <= 1e-9:
            grouped[-1].append(reading)
        else:
            grouped.append([reading])
    collapsed: list[tuple[float, float, BatteryReading]] = []
    dup = nonmono = 0
    prev: Optional[float] = None
    for group in grouped:
        cycles = group[0].charge_cycles
        if len(group) > 1:
            dup += len(group) - 1
        if prev is not None and cycles < prev - 1e-9:
            nonmono += len(group)
            continue
        resistance = float(np.mean([r.internal_resistance_mohm for r in group]))
        collapsed.append((cycles, resistance, group[-1]))
        prev = cycles
    if dup:
        flags.append("duplicate_charge_cycles_collapsed")
    if nonmono:
        flags.append("non_monotonic_charge_cycles_excluded")
    return collapsed, flags, dup, nonmono


def predict_battery(
    records: Iterable[Any],
    *,
    config: Optional[BatteryConfig] = None,
    component_type: str = "Battery",
    vehicle_id: Any = None,
    component_id: Any = None,
) -> dict:
    cfg = config or default_battery_config()
    model_meta = {
        "name": MODEL_NAME,
        "type": MODEL_TYPE,
        "method": METHOD,
        "version": cfg.prediction_version,
    }
    extraction = extract_battery_readings(
        records,
        component_type=component_type,
        vehicle_id=vehicle_id,
        component_id=component_id,
        config=cfg,
    )
    quality_flags = list(extraction.flags)
    latest = extraction.readings[-1] if extraction.readings else None
    flags = _abnormal_flags(latest, cfg) if latest is not None else []

    if extraction.status != "ok":
        return insufficient_envelope(
            component_type="Battery",
            unit=UNIT,
            data_sufficiency={
                "input_count": extraction.input_count,
                "accepted_count": extraction.accepted_count,
                "rejected_count": extraction.rejected_count,
                "charge_cycle_span": extraction.charge_cycle_span,
                "min_required_readings": cfg.min_usable_readings,
                "min_charge_cycle_span": cfg.min_charge_cycle_span,
            },
            quality_flags=quality_flags,
            reasons=list(extraction.reasons) or ["insufficient_data"],
            model=model_meta,
            explanation={"summary": "Insufficient valid Battery telemetry for RUL prediction."},
            abnormal_flags=flags,
            assumptions=ASSUMPTIONS,
        )

    collapsed, trend_flags, dup, nonmono = _collapse_battery_trend(extraction.readings)
    quality_flags += [f for f in trend_flags if f not in quality_flags]
    if len(collapsed) > cfg.trend_max_readings:
        collapsed = collapsed[-cfg.trend_max_readings :]
        quality_flags.append("recent_trend_window_applied")

    if len(collapsed) < cfg.min_usable_readings:
        return insufficient_envelope(
            component_type="Battery",
            unit=UNIT,
            data_sufficiency={"trend_points": len(collapsed), "min_required_readings": cfg.min_usable_readings},
            quality_flags=quality_flags,
            reasons=["insufficient_readings_after_quality_filter"],
            model=model_meta,
            explanation={"summary": "Too few trend points after duplicate/non-monotonic handling."},
            abnormal_flags=flags,
            assumptions=ASSUMPTIONS,
        )

    xs = [p[0] for p in collapsed]
    ys = [p[1] for p in collapsed]
    span = xs[-1] - xs[0]
    if span < cfg.min_charge_cycle_span:
        return insufficient_envelope(
            component_type="Battery",
            unit=UNIT,
            data_sufficiency={"trend_points": len(collapsed), "charge_cycle_span": span, "min_charge_cycle_span": cfg.min_charge_cycle_span},
            quality_flags=quality_flags,
            reasons=["insufficient_charge_cycle_span"],
            model=model_meta,
            explanation={"summary": "Insufficient charge-cycle span after quality filtering."},
            abnormal_flags=flags,
            assumptions=ASSUMPTIONS,
        )

    current_resistance = float(latest.internal_resistance_mohm)
    health_indicator = _resistance_health_indicator(current_resistance, cfg)
    eol = cfg.resistance_eol_mohm
    margin = max(0.0, eol - current_resistance)
    slope, intercept = theil_sen_fit(xs, ys)
    capped = False
    predicted_rul: Optional[float] = None
    rul_basis = ""
    if current_resistance >= eol:
        predicted_rul = 0.0
        rul_basis = "resistance_eol_threshold_reached"
        quality_flags.append("resistance_eol_reached")
    else:
        if not math.isfinite(slope) or slope <= cfg.min_resistance_growth_mohm_per_cycle:
            return insufficient_envelope(
                component_type="Battery",
                unit=UNIT,
                data_sufficiency={
                    "trend_points": len(collapsed),
                    "charge_cycle_span": span,
                    "min_required_readings": cfg.min_usable_readings,
                    "min_charge_cycle_span": cfg.min_charge_cycle_span,
                },
                quality_flags=quality_flags + ["insufficient_resistance_growth_trend"],
                reasons=["insufficient_resistance_growth_trend"],
                model=model_meta,
                explanation={
                    "summary": "Internal resistance does not show a reliable positive growth trend against charge cycles.",
                    "resistance_slope_mohm_per_cycle": slope if math.isfinite(slope) else None,
                },
                abnormal_flags=flags,
                details={
                    "resistance_health_indicator_pct": health_indicator,
                    "health_indicator_basis": "internal_resistance_vs_prototype_thresholds",
                    "capacity_soh_available": False,
                },
                assumptions=ASSUMPTIONS,
            )
        predicted_rul = margin / slope
        rul_basis = "resistance_growth_to_eol_threshold"
        if predicted_rul > cfg.max_rul_cycles:
            predicted_rul = cfg.max_rul_cycles
            capped = True
            quality_flags.append("rul_capped")

    interval = None
    if predicted_rul == 0.0:
        interval = {
            "level": cfg.interval_level,
            "lower": 0.0,
            "upper": 0.0,
            "method": "resistance_eol_reached_no_interval_needed",
            "valid_samples": 0,
        }
    else:
        fitted = intercept + slope * np.asarray(xs)
        residuals = np.asarray(ys) - fitted
        rng = np.random.default_rng(cfg.bootstrap_seed)
        rul_samples: list[float] = []
        for _ in range(cfg.bootstrap_samples):
            resampled = moving_block_resample(residuals, cfg.bootstrap_block_length, rng)
            y_boot = fitted + resampled
            slope_b = theil_sen_slope(xs, y_boot.tolist())
            if not math.isfinite(slope_b):
                continue
            # Reject zero/negative resistance-growth bootstrap samples.
            if slope_b <= cfg.min_resistance_growth_mohm_per_cycle:
                continue
            rul_b = margin / slope_b
            if rul_b > cfg.max_rul_cycles:
                rul_b = cfg.max_rul_cycles
            if math.isfinite(rul_b) and rul_b >= 0:
                rul_samples.append(float(rul_b))
        bounds = bootstrap_percentile_interval(
            rul_samples,
            predicted=predicted_rul,
            level=cfg.interval_level,
            min_valid_samples=cfg.bootstrap_min_valid_samples,
        )
        if bounds is None:
            quality_flags.append("bootstrap_insufficient_valid_rul_samples")
        else:
            interval = {
                "level": cfg.interval_level,
                "lower": float(bounds[0]),
                "upper": float(bounds[1]),
                "method": "moving_block_residual_bootstrap_rul",
                "valid_samples": len(rul_samples),
            }

    health_block = {
        "name": "resistance_health_indicator_pct",
        "value": health_indicator,
        "unit": "%",
        "basis": "internal_resistance_vs_prototype_thresholds",
        "capacity_soh_available": False,
        "note": "Not capacity-based State of Health; capacity measurements are unavailable.",
    }
    explanation = {
        "summary": (
            "RUL in charge cycles projected from robust internal-resistance growth trend "
            "to the configured prototype end-of-life resistance threshold."
        ),
        "resistance_slope_mohm_per_cycle": slope if math.isfinite(slope) else None,
        "resistance_margin_to_eol_mohm": margin,
        "current_resistance_mohm": current_resistance,
        "eol_resistance_mohm": eol,
        "resistance_health_indicator_pct": health_indicator,
        "latest_context": {
            "state_of_charge_pct": latest.state_of_charge_pct,
            "battery_temperature_c": latest.battery_temperature_c,
            "voltage_v": latest.voltage_v,
            "charge_cycles": latest.charge_cycles,
        },
        "data_quality_notes": {
            "duplicate_charge_cycles_collapsed": dup,
            "non_monotonic_charge_cycles_excluded": nonmono,
        },
    }

    return build_envelope(
        component_type="Battery",
        status="ok",
        prediction_value=predicted_rul,
        unit=UNIT,
        interval=interval,
        data_sufficiency={
            "input_count": extraction.input_count,
            "accepted_count": extraction.accepted_count,
            "rejected_count": extraction.rejected_count,
            "trend_points": len(collapsed),
            "charge_cycle_span": span,
            "min_required_readings": cfg.min_usable_readings,
            "min_charge_cycle_span": cfg.min_charge_cycle_span,
        },
        quality_flags=quality_flags,
        reasons=[],
        model=model_meta,
        explanation=explanation,
        abnormal_flags=flags,
        details={
            "resistance_health_indicator_pct": health_indicator,
            "health_indicator": health_block,
            "resistance_slope_mohm_per_cycle": slope if math.isfinite(slope) else None,
            "current_resistance_mohm": current_resistance,
            "eol_resistance_mohm": eol,
            "rul_basis": rul_basis,
            "rul_capped": capped,
            "duplicate_charge_cycles_collapsed": dup,
            "non_monotonic_charge_cycles_excluded": nonmono,
        },
        assumptions=ASSUMPTIONS,
    )
