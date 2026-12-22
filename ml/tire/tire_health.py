"""Tire health strategy: remaining tread-depth margin plus robust wear trend.

Pressure, temperature and alignment are reported as separate heuristic,
non-causal condition indicators. They do not alter the health score or the
tread-wear degradation rate in this strategy.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
import math
from typing import Any, Iterable, Optional

import numpy as np

from ml.common.health import (
    HealthStatusThresholds,
    build_health_result,
    degradation_state,
    health_confidence,
    unavailable_health_result,
)
from ml.common.stats import clamp, theil_sen_fit
from ml.tire.tire_config import TireConfig, default_tire_config
from ml.tire.tire_data import TireReading, extract_tire_readings

STRATEGY_NAME = "tire_health_v1"
STRATEGY_VERSION = "tire-health-v1"

# Prototype assumption, not an OEM reference. The synthetic Tire generator's
# initial observed tread range is 6.5-9.0 mm; 8.0 mm is used only as a
# configurable normalization reference until vehicle/manufacturer data exists.
DEFAULT_REFERENCE_TREAD_DEPTH_MM = 8.0

ASSUMPTIONS = [
    "Reference tread depth 8.0 mm is a configurable prototype assumption, not an OEM specification; override it with vehicle/manufacturer data.",
    "Safe tread (1.6 mm) and warning tread (3.0 mm) thresholds come from the existing configurable TireConfig prototype assumptions.",
    "Health score is normalized remaining tread-depth margin above the safe threshold.",
    "Pressure, temperature and alignment are separate heuristic, non-causal condition indicators.",
    "The recent condition breakdown is heuristic and not a causal attribution of wear or failure.",
]


@dataclass(frozen=True)
class TireHealthConfig:
    reference_tread_depth_mm: float = DEFAULT_REFERENCE_TREAD_DEPTH_MM
    status_thresholds: HealthStatusThresholds = field(
        default_factory=HealthStatusThresholds
    )

    def __post_init__(self) -> None:
        value = self.reference_tread_depth_mm
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(float(value))
            or float(value) <= 0
        ):
            raise ValueError("reference_tread_depth_mm must be a finite positive number")
        if not isinstance(self.status_thresholds, HealthStatusThresholds):
            raise ValueError("status_thresholds must be a HealthStatusThresholds instance")

    def with_overrides(self, **overrides: object) -> "TireHealthConfig":
        return replace(self, **overrides)


def _collapse_trend(
    readings: tuple[TireReading, ...],
) -> tuple[list[tuple[float, float, TireReading]], list[str], int, int]:
    flags: list[str] = []
    grouped: list[list[TireReading]] = []
    for reading in readings:
        if grouped and abs(reading.mileage_km - grouped[-1][0].mileage_km) <= 1e-9:
            grouped[-1].append(reading)
        else:
            grouped.append([reading])

    collapsed: list[tuple[float, float, TireReading]] = []
    duplicate_collapsed = 0
    non_monotonic_excluded = 0
    prev_mileage: Optional[float] = None
    for group in grouped:
        mileage = group[0].mileage_km
        if len(group) > 1:
            duplicate_collapsed += len(group) - 1
        if prev_mileage is not None and mileage < prev_mileage - 1e-9:
            non_monotonic_excluded += len(group)
            continue
        mean_tread = float(np.mean([r.tread_depth_mm for r in group]))
        collapsed.append((mileage, mean_tread, group[-1]))
        prev_mileage = mileage

    if duplicate_collapsed:
        flags.append("duplicate_mileage_collapsed")
    if non_monotonic_excluded:
        flags.append("non_monotonic_mileage_excluded")
    return collapsed, flags, duplicate_collapsed, non_monotonic_excluded


def _abnormal_flags(latest: TireReading, cfg: TireConfig) -> list[dict]:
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

    tread = latest.tread_depth_mm
    if tread <= cfg.min_safe_tread_mm:
        add(
            "tread_safe_threshold_reached",
            "high",
            "tread_depth_mm",
            tread,
            cfg.min_safe_tread_mm,
            "Tread depth is at or below the configured safe threshold.",
        )
    elif tread <= cfg.warning_tread_mm:
        add(
            "tread_warning_threshold_reached",
            "medium",
            "tread_depth_mm",
            tread,
            cfg.warning_tread_mm,
            "Tread depth is at or below the configured warning threshold.",
        )

    pressure = latest.tire_pressure_psi
    if pressure < cfg.pressure_low_alert_psi:
        add(
            "tire_pressure_low",
            "medium",
            "tire_pressure_psi",
            pressure,
            cfg.pressure_low_alert_psi,
            "Tire pressure is below the configured prototype low alert.",
        )
    if pressure > cfg.pressure_high_alert_psi:
        add(
            "tire_pressure_high",
            "medium",
            "tire_pressure_psi",
            pressure,
            cfg.pressure_high_alert_psi,
            "Tire pressure is above the configured prototype high alert.",
        )

    temperature = latest.tire_temperature_c
    if temperature > cfg.temperature_alert_c:
        add(
            "tire_temperature_high",
            "medium",
            "tire_temperature_c",
            temperature,
            cfg.temperature_alert_c,
            "Tire temperature is above the configured prototype alert threshold.",
        )

    alignment = latest.alignment_status
    if alignment == "SUSPECT":
        add(
            "alignment_suspect",
            "medium",
            "alignment_status",
            1.0,
            0.0,
            "Alignment status is SUSPECT; heuristic condition indicator only.",
        )
    elif alignment == "MISALIGNED":
        add(
            "alignment_misaligned",
            "high",
            "alignment_status",
            2.0,
            0.0,
            "Alignment status is MISALIGNED; heuristic condition indicator only.",
        )
    return flags


def assess_tire_health(
    records: Iterable[Any],
    *,
    config: Optional[TireConfig] = None,
    health_config: Optional[TireHealthConfig] = None,
    component_type: str = "Tire",
    vehicle_id: Any = None,
    component_id: Any = None,
) -> dict:
    cfg = config or default_tire_config()
    hcfg = health_config or TireHealthConfig()
    strategy = {
        "name": STRATEGY_NAME,
        "version": STRATEGY_VERSION,
        "method": "normalized_tread_margin_with_theil_sen_wear_trend",
    }
    if not (cfg.min_safe_tread_mm < cfg.warning_tread_mm < hcfg.reference_tread_depth_mm):
        raise ValueError(
            "Tire health config requires min_safe_tread_mm < warning_tread_mm "
            "< reference_tread_depth_mm"
        )

    extraction = extract_tire_readings(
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
        "min_mileage_span_km": cfg.min_mileage_span_km,
        "mileage_span_km": extraction.mileage_span_km,
    }
    if extraction.status != "ok":
        return unavailable_health_result(
            component_type="Tire",
            reasons=list(extraction.reasons) or ["insufficient_data"],
            quality_flags=list(extraction.flags),
            data_sufficiency=base_sufficiency,
            explanation={
                "summary": "Insufficient valid Tire telemetry for health assessment.",
                "heuristic_non_causal": True,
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

    trend_points = len(collapsed)
    if trend_points < 2:
        degradation = degradation_state(
            available=False,
            metric="tread_depth_mm",
            unit="mm/1000km",
            reason="insufficient_wear_trend_points",
            details={"trend_points": trend_points},
        )
    else:
        xs = [point[0] for point in collapsed]
        ys = [point[1] for point in collapsed]
        mileage_span = max(xs) - min(xs)
        if mileage_span < cfg.min_mileage_span_km:
            degradation = degradation_state(
                available=False,
                metric="tread_depth_mm",
                unit="mm/1000km",
                reason="insufficient_mileage_span",
                details={"trend_points": trend_points, "mileage_span_km": mileage_span},
            )
        else:
            slope, _ = theil_sen_fit(xs, ys)
            wear_rate = -slope * 1000.0 if math.isfinite(slope) else math.nan
            if not math.isfinite(wear_rate):
                degradation = degradation_state(
                    available=False,
                    metric="tread_depth_mm",
                    unit="mm/1000km",
                    reason="undefined_wear_trend",
                    details={"trend_points": trend_points},
                )
            elif wear_rate <= cfg.min_wear_rate_mm_per_1000km:
                quality_flags.append("non_positive_wear_signal")
                degradation = degradation_state(
                    available=False,
                    metric="tread_depth_mm",
                    unit="mm/1000km",
                    reason="insufficient_wear_signal",
                    details={
                        "trend_points": trend_points,
                        "mileage_span_km": mileage_span,
                        "non_positive_wear_rate_mm_per_1000km": wear_rate,
                    },
                )
            else:
                degradation = degradation_state(
                    available=True,
                    value=round(float(wear_rate), 6),
                    metric="tread_depth_mm",
                    unit="mm/1000km",
                    basis="theil_sen_tread_wear",
                    details={
                        "trend_points": trend_points,
                        "mileage_span_km": mileage_span,
                        "duplicate_mileage_collapsed": dup_collapsed,
                        "non_monotonic_mileage_excluded": nonmono_excluded,
                    },
                )

    latest = extraction.readings[-1]
    current_tread = float(latest.tread_depth_mm)
    safe_threshold = float(cfg.min_safe_tread_mm)
    reference_depth = float(hcfg.reference_tread_depth_mm)
    margin = max(0.0, current_tread - safe_threshold)
    raw_score = 100.0 * (current_tread - safe_threshold) / (
        reference_depth - safe_threshold
    )
    health_score = round(clamp(raw_score, 0.0, 100.0), 2)
    health_status = hcfg.status_thresholds.classify(health_score)

    recent_points = collapsed[-min(len(collapsed), 10) :]
    recent_readings = [point[2] for point in recent_points]
    pressures = [r.tire_pressure_psi for r in recent_readings]
    temps = [r.tire_temperature_c for r in recent_readings]
    alignments = [r.alignment_status for r in recent_readings]
    condition_breakdown = {
        "window_points": len(recent_readings),
        "mean_pressure_deviation_psi": float(
            np.mean(pressures) - cfg.reference_pressure_psi
        ),
        "underinflation_exposure_fraction": float(
            np.mean([p < cfg.pressure_low_alert_psi for p in pressures])
        ),
        "overinflation_exposure_fraction": float(
            np.mean([p > cfg.pressure_high_alert_psi for p in pressures])
        ),
        "elevated_temperature_exposure_fraction": float(
            np.mean([t > cfg.reference_temperature_max_c for t in temps])
        ),
        "alignment_suspect_fraction": float(
            np.mean([a == "SUSPECT" for a in alignments])
        ),
        "alignment_misaligned_fraction": float(
            np.mean([a == "MISALIGNED" for a in alignments])
        ),
    }

    flags = _abnormal_flags(latest, cfg)
    data_sufficiency = {
        **base_sufficiency,
        "trend_points": trend_points,
        "min_wear_rate_mm_per_1000km": cfg.min_wear_rate_mm_per_1000km,
        "degradation_trend_available": degradation["available"],
    }
    explanation = {
        "summary": (
            "Tire health score reflects remaining tread-depth margin above the safe "
            "threshold. Degradation uses a robust Theil-Sen tread-wear trend where "
            "available. Condition breakdown is heuristic and non-causal."
        ),
        "heuristic_non_causal": True,
        "causal_interpretation": "not_causal",
        "condition_note": (
            "Pressure, temperature and alignment are separate condition indicators; "
            "they do not change the health score or degradation rate in this strategy."
        ),
        "current_tread_mm": current_tread,
        "tread_margin_to_safe_mm": margin,
        "reference_tread_depth_mm": reference_depth,
        "safe_threshold_mm": safe_threshold,
        "warning_threshold_mm": float(cfg.warning_tread_mm),
        "recent_condition_breakdown": condition_breakdown,
    }
    health_indicators = [
        {
            "name": "tread_margin_mm",
            "value": margin,
            "unit": "mm",
            "basis": "remaining_tread_depth_above_safe_threshold",
            "current_tread_mm": current_tread,
            "safe_threshold_mm": safe_threshold,
            "warning_threshold_mm": float(cfg.warning_tread_mm),
            "reference_tread_depth_mm": reference_depth,
        }
    ]
    return build_health_result(
        component_type="Tire",
        status="ok",
        health_score=health_score,
        health_status=health_status,
        confidence=health_confidence(
            degradation_available=degradation["available"],
            rejected_count=extraction.rejected_count,
        ),
        data_sufficiency=data_sufficiency,
        degradation=degradation,
        health_indicators=health_indicators,
        abnormal_flags=flags,
        explanation=explanation,
        assumptions=ASSUMPTIONS,
        quality_flags=quality_flags,
        reasons=[],
        strategy=strategy,
        details={
            "current_tread_mm": current_tread,
            "tread_margin_to_safe_mm": margin,
            "reference_tread_depth_mm": reference_depth,
            "safe_threshold_mm": safe_threshold,
            "warning_threshold_mm": float(cfg.warning_tread_mm),
            "recent_condition_breakdown": condition_breakdown,
        },
    )


__all__ = [
    "ASSUMPTIONS",
    "DEFAULT_REFERENCE_TREAD_DEPTH_MM",
    "STRATEGY_NAME",
    "STRATEGY_VERSION",
    "TireHealthConfig",
    "assess_tire_health",
]
