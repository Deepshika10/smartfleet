"""Tire RUL prediction using robust wear-rate projection.

Pipeline:
1. Validate/extract Tire-only telemetry via Stage 1 `extract_tire_readings`.
2. Collapse duplicate mileage points (not independent distance evidence) and
   exclude non-monotonic mileage rows from the trend.
3. Estimate wear rate with Theil-Sen regression against mileage.
4. Project RUL in km to the configured safe tread threshold.
5. Compute a moving-block residual bootstrap interval over actual RUL values,
   rejecting zero/negative wear-rate bootstrap samples.
6. Provide a heuristic contributing-condition breakdown.
"""

from __future__ import annotations

import math
from typing import Any, Iterable, Optional

import numpy as np

from ml.common.results import build_envelope, insufficient_envelope
from ml.common.stats import (
    bootstrap_percentile_interval,
    moving_block_resample,
    theil_sen_fit,
)
from ml.tire.tire_config import TireConfig, default_tire_config
from ml.tire.tire_data import TireReading, extract_tire_readings

UNIT = "km"
MODEL_NAME = "tire_theil_sen_projection"
MODEL_TYPE = "statistical_physics_informed_projection"
METHOD = "theil_sen_wear_rate_distance_projection"
ASSUMPTIONS = [
    "Safe tread threshold and reference pressure are configurable prototype assumptions.",
    "Real deployments should use the vehicle manufacturer's placard tire pressure.",
    "Simulator/live telemetry assumptions are synthetic, not field-validated tire physics.",
    "RUL is mileage-based; RUL in days is intentionally not estimated in this stage.",
]


def _collapse_trend(readings: tuple[TireReading, ...]) -> tuple[list[tuple[float, float, TireReading]], list[str], int, int]:
    flags: list[str] = []
    collapsed: list[tuple[float, float, TireReading]] = []
    duplicate_collapsed = 0
    non_monotonic_excluded = 0

    # readings are chronologically ordered by extractor.
    grouped: list[list[TireReading]] = []
    for reading in readings:
        if grouped and abs(reading.mileage_km - grouped[-1][0].mileage_km) <= 1e-9:
            grouped[-1].append(reading)
        else:
            grouped.append([reading])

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


def predict_tire_rul(
    records: Iterable[Any],
    *,
    config: Optional[TireConfig] = None,
    component_type: str = "Tire",
    vehicle_id: Any = None,
    component_id: Any = None,
) -> dict:
    cfg = config or default_tire_config()
    model_meta = {
        "name": MODEL_NAME,
        "type": MODEL_TYPE,
        "method": METHOD,
        "version": cfg.prediction_version,
    }
    extraction = extract_tire_readings(
        records,
        component_type=component_type,
        vehicle_id=vehicle_id,
        component_id=component_id,
        config=cfg,
    )
    base_flags = list(extraction.flags)
    if extraction.status != "ok":
        return insufficient_envelope(
            component_type="Tire",
            unit=UNIT,
            data_sufficiency={
                "input_count": extraction.input_count,
                "accepted_count": extraction.accepted_count,
                "rejected_count": extraction.rejected_count,
                "min_required_readings": cfg.min_usable_readings,
                "min_mileage_span_km": cfg.min_mileage_span_km,
                "mileage_span_km": extraction.mileage_span_km,
            },
            quality_flags=base_flags,
            reasons=list(extraction.reasons) or ["insufficient_data"],
            model=model_meta,
            explanation={"summary": "Insufficient valid Tire telemetry for prediction."},
            assumptions=ASSUMPTIONS,
        )

    collapsed, trend_flags, dup_collapsed, nonmono_excluded = _collapse_trend(extraction.readings)
    trend_flags = [f for f in trend_flags if f not in base_flags]
    quality_flags = base_flags + trend_flags

    if len(collapsed) > cfg.trend_max_readings:
        collapsed = collapsed[-cfg.trend_max_readings :]
        quality_flags.append("recent_trend_window_applied")

    if len(collapsed) < cfg.min_usable_readings:
        return insufficient_envelope(
            component_type="Tire",
            unit=UNIT,
            data_sufficiency={
                "accepted_count": extraction.accepted_count,
                "trend_points": len(collapsed),
                "min_required_readings": cfg.min_usable_readings,
                "min_mileage_span_km": cfg.min_mileage_span_km,
            },
            quality_flags=quality_flags,
            reasons=["insufficient_readings_after_quality_filter"],
            model=model_meta,
            explanation={"summary": "Too few trend points after duplicate/non-monotonic handling."},
            assumptions=ASSUMPTIONS,
        )

    xs = [p[0] for p in collapsed]
    ys = [p[1] for p in collapsed]
    span_km = max(xs) - min(xs)
    if span_km < cfg.min_mileage_span_km:
        return insufficient_envelope(
            component_type="Tire",
            unit=UNIT,
            data_sufficiency={
                "accepted_count": extraction.accepted_count,
                "trend_points": len(collapsed),
                "mileage_span_km": span_km,
                "min_required_readings": cfg.min_usable_readings,
                "min_mileage_span_km": cfg.min_mileage_span_km,
            },
            quality_flags=quality_flags,
            reasons=["insufficient_mileage_span"],
            model=model_meta,
            explanation={"summary": "Insufficient mileage span after quality filtering."},
            assumptions=ASSUMPTIONS,
        )

    slope, intercept = theil_sen_fit(xs, ys)
    # slope is mm per km; report wear rate per 1000 km.
    wear_rate_per_1000km = -slope * 1000.0 if math.isfinite(slope) else math.nan
    if not math.isfinite(wear_rate_per_1000km) or wear_rate_per_1000km <= cfg.min_wear_rate_mm_per_1000km:
        return insufficient_envelope(
            component_type="Tire",
            unit=UNIT,
            data_sufficiency={
                "accepted_count": extraction.accepted_count,
                "trend_points": len(collapsed),
                "mileage_span_km": span_km,
            },
            quality_flags=quality_flags + (["non_positive_wear_signal"] if math.isfinite(slope) else []),
            reasons=["insufficient_wear_signal"],
            model=model_meta,
            explanation={
                "summary": "Tread does not show a positive decreasing wear trend against mileage.",
                "estimated_slope_mm_per_km": slope if math.isfinite(slope) else None,
            },
            assumptions=ASSUMPTIONS,
        )

    latest_reading = extraction.readings[-1]
    current_tread = float(latest_reading.tread_depth_mm)
    threshold = float(cfg.min_safe_tread_mm)
    margin = max(0.0, current_tread - threshold)
    wear_per_km = wear_rate_per_1000km / 1000.0
    capped = False
    if current_tread <= threshold:
        predicted_rul = 0.0
        quality_flags.append("tread_threshold_reached")
    else:
        predicted_rul = margin / wear_per_km
        if predicted_rul > cfg.max_rul_km:
            predicted_rul = cfg.max_rul_km
            capped = True
            quality_flags.append("rul_capped")

    interval = None
    if current_tread <= threshold:
        interval = {
            "level": cfg.interval_level,
            "lower": 0.0,
            "upper": 0.0,
            "method": "threshold_reached_no_interval_needed",
            "valid_samples": 0,
        }
    else:
        residuals = [
            float(y) - (intercept + slope * float(x)) for x, y in zip(xs, ys)
        ]
        rng = np.random.default_rng(cfg.bootstrap_seed)
        rul_samples: list[float] = []
        x_arr = np.asarray(xs, dtype=float)
        fitted = intercept + slope * x_arr
        for _ in range(cfg.bootstrap_samples):
            resampled = moving_block_resample(
                residuals, cfg.bootstrap_block_length, rng
            )
            y_boot = fitted + resampled
            slope_b, _ = theil_sen_fit(xs, y_boot.tolist())
            if not math.isfinite(slope_b):
                continue
            rate_b = -slope_b * 1000.0
            # Reject zero/negative degradation-rate bootstrap samples.
            if rate_b <= cfg.min_wear_rate_mm_per_1000km:
                continue
            rul_b = margin / (rate_b / 1000.0)
            if rul_b > cfg.max_rul_km:
                rul_b = cfg.max_rul_km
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

    recent = collapsed[-min(len(collapsed), 10) :]
    recent_readings = [point[2] for point in recent]
    pressures = [r.tire_pressure_psi for r in recent_readings]
    temps = [r.tire_temperature_c for r in recent_readings]
    alignments = [r.alignment_status for r in recent_readings]
    pressure_dev = float(np.mean(pressures) - cfg.reference_pressure_psi)
    under_fraction = float(np.mean([p < cfg.pressure_low_alert_psi for p in pressures]))
    over_fraction = float(np.mean([p > cfg.pressure_high_alert_psi for p in pressures]))
    high_temp_fraction = float(np.mean([t > cfg.reference_temperature_max_c for t in temps]))
    suspect_fraction = float(np.mean([a == "SUSPECT" for a in alignments]))
    misaligned_fraction = float(np.mean([a == "MISALIGNED" for a in alignments]))

    explanation = {
        "summary": (
            "RUL km estimated from robust tread wear rate over valid mileage points; "
            "condition breakdown is heuristic, not causal attribution."
        ),
        "wear_rate_mm_per_1000km": wear_rate_per_1000km,
        "tread_margin_mm": margin,
        "current_tread_mm": current_tread,
        "threshold_mm": threshold,
        "recent_condition_breakdown": {
            "window_points": len(recent_readings),
            "mean_pressure_deviation_psi": pressure_dev,
            "underinflation_exposure_fraction": under_fraction,
            "overinflation_exposure_fraction": over_fraction,
            "elevated_temperature_exposure_fraction": high_temp_fraction,
            "alignment_suspect_fraction": suspect_fraction,
            "alignment_misaligned_fraction": misaligned_fraction,
        },
        "data_quality_notes": {
            "duplicate_mileage_collapsed": dup_collapsed,
            "non_monotonic_mileage_excluded": nonmono_excluded,
        },
    }

    return build_envelope(
        component_type="Tire",
        status="ok",
        prediction_value=predicted_rul,
        unit=UNIT,
        interval=interval,
        data_sufficiency={
            "input_count": extraction.input_count,
            "accepted_count": extraction.accepted_count,
            "rejected_count": extraction.rejected_count,
            "trend_points": len(collapsed),
            "mileage_span_km": span_km,
            "min_required_readings": cfg.min_usable_readings,
            "min_mileage_span_km": cfg.min_mileage_span_km,
        },
        quality_flags=quality_flags,
        reasons=[],
        model=model_meta,
        explanation=explanation,
        abnormal_flags=[],  # Tire stage here reports condition breakdown; dedicated risk events are separate.
        details={
            "wear_rate_mm_per_1000km": wear_rate_per_1000km,
            "current_tread_mm": current_tread,
            "threshold_mm": threshold,
            "tread_margin_mm": margin,
            "rul_capped": capped,
            "duplicate_mileage_collapsed": dup_collapsed,
            "non_monotonic_mileage_excluded": nonmono_excluded,
        },
        assumptions=ASSUMPTIONS,
    )
