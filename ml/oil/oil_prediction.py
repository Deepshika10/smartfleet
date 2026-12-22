"""Engine Oil degradation assessment and RUL prediction in engine hours."""

from __future__ import annotations

import math
from typing import Any, Iterable, Optional

import numpy as np

from ml.common.results import build_envelope, insufficient_envelope
from ml.common.stats import (
    bootstrap_percentile_interval,
    moving_block_resample,
    theil_sen_fit,
    theil_sen_slope,
)
from ml.oil.oil_config import OilConfig, default_oil_config
from ml.oil.oil_data import OilReading, extract_oil_readings

UNIT = "engine_hours"
MODEL_NAME = "engine_oil_theil_sen_driver_projection"
MODEL_TYPE = "statistical_physics_informed_projection"
METHOD = "theil_sen_contamination_and_viscosity_projection"
ASSUMPTIONS = [
    "Service limits and alert thresholds are configurable prototype assumptions, not OEM specifications.",
    "Contamination increase and viscosity decrease are the RUL drivers; temperature and pressure are separate abnormal-condition indicators.",
    "RUL in engine hours is returned only when sufficient valid engine-hour trend data and a defensible degradation trend exist.",
    "Simulator telemetry/synthetic assumptions are not field-validated oil chemistry.",
]


def _abnormal_flags(latest: OilReading, cfg: OilConfig) -> list[dict]:
    flags: list[dict] = []
    def add(code: str, severity: str, metric: str, value: float, threshold: float, message: str) -> None:
        flags.append(
            {
                "code": code,
                "severity": severity,
                "metric": metric,
                "value": value,
                "threshold": threshold,
                "message": message,
            }
        )

    c = latest.oil_contamination_pct
    if c >= cfg.contamination_service_limit_pct:
        add("contamination_service_limit", "high", "oil_contamination_pct", c, cfg.contamination_service_limit_pct, "Contamination at or above prototype service limit.")
    elif c >= cfg.contamination_warning_pct:
        add("contamination_warning", "medium", "oil_contamination_pct", c, cfg.contamination_warning_pct, "Contamination above prototype warning threshold.")

    v = latest.oil_viscosity_cst
    if v <= cfg.viscosity_low_alert_cst:
        add("viscosity_low", "high", "oil_viscosity_cst", v, cfg.viscosity_low_alert_cst, "Viscosity at or below prototype low alert.")
    if v >= cfg.viscosity_high_alert_cst:
        add("viscosity_high", "medium", "oil_viscosity_cst", v, cfg.viscosity_high_alert_cst, "Viscosity at or above prototype high alert.")

    t = latest.oil_temperature_c
    if t >= cfg.temperature_high_alert_c:
        add("temperature_high", "medium", "oil_temperature_c", t, cfg.temperature_high_alert_c, "Oil temperature above prototype alert threshold.")

    p = latest.oil_pressure_bar
    if p <= cfg.pressure_low_alert_bar:
        add("pressure_low", "high", "oil_pressure_bar", p, cfg.pressure_low_alert_bar, "Oil pressure at or below prototype low alert.")
    if p >= cfg.pressure_high_alert_bar:
        add("pressure_high", "medium", "oil_pressure_bar", p, cfg.pressure_high_alert_bar, "Oil pressure at or above prototype high alert.")
    return flags


def _collapse_oil_trend(readings: tuple[OilReading, ...]) -> tuple[list[tuple[float, float, float, OilReading]], list[str], int, int]:
    flags: list[str] = []
    grouped: list[list[OilReading]] = []
    for reading in readings:
        if grouped and abs(reading.engine_hours - grouped[-1][0].engine_hours) <= 1e-9:
            grouped[-1].append(reading)
        else:
            grouped.append([reading])

    collapsed: list[tuple[float, float, float, OilReading]] = []
    dup = nonmono = 0
    prev_hours: Optional[float] = None
    for group in grouped:
        hours = group[0].engine_hours
        if len(group) > 1:
            dup += len(group) - 1
        if prev_hours is not None and hours < prev_hours - 1e-9:
            nonmono += len(group)
            continue
        contam = float(np.mean([r.oil_contamination_pct for r in group]))
        visc = float(np.mean([r.oil_viscosity_cst for r in group]))
        collapsed.append((hours, contam, visc, group[-1]))
        prev_hours = hours
    if dup:
        flags.append("duplicate_engine_hours_collapsed")
    if nonmono:
        flags.append("non_monotonic_engine_hours_excluded")
    return collapsed, flags, dup, nonmono


def predict_engine_oil(
    records: Iterable[Any],
    *,
    config: Optional[OilConfig] = None,
    component_type: str = "Engine Oil",
    vehicle_id: Any = None,
    component_id: Any = None,
) -> dict:
    cfg = config or default_oil_config()
    model_meta = {
        "name": MODEL_NAME,
        "type": MODEL_TYPE,
        "method": METHOD,
        "version": cfg.prediction_version,
    }
    extraction = extract_oil_readings(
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
            component_type="Engine Oil",
            unit=UNIT,
            data_sufficiency={
                "input_count": extraction.input_count,
                "accepted_count": extraction.accepted_count,
                "rejected_count": extraction.rejected_count,
                "engine_hours_span": extraction.engine_hours_span,
                "min_required_readings": cfg.min_usable_readings,
                "min_engine_hours_span": cfg.min_engine_hours_span,
            },
            quality_flags=quality_flags,
            reasons=list(extraction.reasons) or ["insufficient_data"],
            model=model_meta,
            explanation={"summary": "Insufficient valid Engine Oil telemetry for RUL prediction."},
            abnormal_flags=flags,
            assumptions=ASSUMPTIONS,
        )

    collapsed, trend_flags, dup, nonmono = _collapse_oil_trend(extraction.readings)
    quality_flags += [f for f in trend_flags if f not in quality_flags]
    if len(collapsed) > cfg.trend_max_readings:
        collapsed = collapsed[-cfg.trend_max_readings :]
        quality_flags.append("recent_trend_window_applied")

    if len(collapsed) < cfg.min_usable_readings:
        return insufficient_envelope(
            component_type="Engine Oil",
            unit=UNIT,
            data_sufficiency={"trend_points": len(collapsed), "min_required_readings": cfg.min_usable_readings},
            quality_flags=quality_flags,
            reasons=["insufficient_readings_after_quality_filter"],
            model=model_meta,
            explanation={"summary": "Too few trend points after duplicate/non-monotonic handling."},
            abnormal_flags=flags,
            assumptions=ASSUMPTIONS,
        )

    hours_span = collapsed[-1][0] - collapsed[0][0]
    if hours_span < cfg.min_engine_hours_span:
        return insufficient_envelope(
            component_type="Engine Oil",
            unit=UNIT,
            data_sufficiency={"trend_points": len(collapsed), "engine_hours_span": hours_span, "min_engine_hours_span": cfg.min_engine_hours_span},
            quality_flags=quality_flags,
            reasons=["insufficient_engine_hours_span"],
            model=model_meta,
            explanation={"summary": "Insufficient engine-hours span after quality filtering."},
            abnormal_flags=flags,
            assumptions=ASSUMPTIONS,
        )

    xs = [p[0] for p in collapsed]
    contam_ys = [p[1] for p in collapsed]
    visc_ys = [p[2] for p in collapsed]

    current_contam = latest.oil_contamination_pct
    current_visc = latest.oil_viscosity_cst
    drivers: dict[str, dict] = {}
    point_ruls: list[float] = []
    boot_specs: list[dict] = []
    capped = False

    # Contamination driver
    contam_margin = cfg.contamination_service_limit_pct - current_contam
    if current_contam >= cfg.contamination_service_limit_pct:
        drivers["contamination"] = {
            "available": True,
            "reason": "service_limit_reached",
            "current_value": current_contam,
            "service_limit": cfg.contamination_service_limit_pct,
            "rul_hours": 0.0,
            "rate_per_hour": None,
        }
        point_ruls.append(0.0)
    else:
        slope_c, intercept_c = theil_sen_fit(xs, contam_ys)
        if math.isfinite(slope_c) and slope_c > cfg.min_contamination_rate_pct_per_hour:
            rul_c = contam_margin / slope_c
            if rul_c > cfg.max_rul_hours:
                rul_c = cfg.max_rul_hours
                capped = True
            point_ruls.append(rul_c)
            drivers["contamination"] = {
                "available": True,
                "current_value": current_contam,
                "service_limit": cfg.contamination_service_limit_pct,
                "margin": contam_margin,
                "rate_per_hour": slope_c,
                "rul_hours": rul_c,
            }
            fitted_c = intercept_c + slope_c * np.asarray(xs)
            residuals_c = np.asarray(contam_ys) - fitted_c
            boot_specs.append(
                {
                    "driver": "contamination",
                    "kind": "increase",
                    "x": xs,
                    "fitted": fitted_c,
                    "residuals": residuals_c,
                    "margin": contam_margin,
                    "min_rate": cfg.min_contamination_rate_pct_per_hour,
                }
            )
        else:
            drivers["contamination"] = {
                "available": False,
                "reason": "no_reliable_positive_contamination_trend",
                "current_value": current_contam,
                "service_limit": cfg.contamination_service_limit_pct,
                "margin": contam_margin,
                "rate_per_hour": slope_c if math.isfinite(slope_c) else None,
            }

    # Viscosity driver
    visc_margin = current_visc - cfg.viscosity_service_limit_cst
    if current_visc <= cfg.viscosity_service_limit_cst:
        drivers["viscosity"] = {
            "available": True,
            "reason": "service_limit_reached",
            "current_value": current_visc,
            "service_limit": cfg.viscosity_service_limit_cst,
            "rul_hours": 0.0,
            "loss_rate_cst_per_hour": None,
        }
        point_ruls.append(0.0)
    else:
        slope_v, intercept_v = theil_sen_fit(xs, visc_ys)
        loss_rate = -slope_v if math.isfinite(slope_v) else math.nan
        if math.isfinite(loss_rate) and loss_rate > cfg.min_viscosity_loss_cst_per_hour:
            rul_v = visc_margin / loss_rate
            if rul_v > cfg.max_rul_hours:
                rul_v = cfg.max_rul_hours
                capped = True
            point_ruls.append(rul_v)
            drivers["viscosity"] = {
                "available": True,
                "current_value": current_visc,
                "service_limit": cfg.viscosity_service_limit_cst,
                "margin": visc_margin,
                "loss_rate_cst_per_hour": loss_rate,
                "rul_hours": rul_v,
            }
            fitted_v = intercept_v + slope_v * np.asarray(xs)
            residuals_v = np.asarray(visc_ys) - fitted_v
            boot_specs.append(
                {
                    "driver": "viscosity",
                    "kind": "decrease",
                    "x": xs,
                    "fitted": fitted_v,
                    "residuals": residuals_v,
                    "margin": visc_margin,
                    "min_rate": cfg.min_viscosity_loss_cst_per_hour,
                }
            )
        else:
            drivers["viscosity"] = {
                "available": False,
                "reason": "no_reliable_positive_viscosity_loss_trend",
                "current_value": current_visc,
                "service_limit": cfg.viscosity_service_limit_cst,
                "margin": visc_margin,
                "loss_rate_cst_per_hour": loss_rate if math.isfinite(loss_rate) else None,
            }

    if not point_ruls:
        return insufficient_envelope(
            component_type="Engine Oil",
            unit=UNIT,
            data_sufficiency={
                "trend_points": len(collapsed),
                "engine_hours_span": hours_span,
                "accepted_count": extraction.accepted_count,
                "min_required_readings": cfg.min_usable_readings,
                "min_engine_hours_span": cfg.min_engine_hours_span,
            },
            quality_flags=quality_flags + ["no_reliable_rul_trend"],
            reasons=["no_reliable_rul_trend"],
            model=model_meta,
            explanation={
                "summary": "Neither contamination increase nor viscosity decrease has a sufficiently reliable trend.",
                "drivers": drivers,
            },
            abnormal_flags=flags,
            details={"drivers": drivers},
            assumptions=ASSUMPTIONS,
        )

    predicted_rul = min(point_ruls)
    if capped:
        quality_flags.append("rul_capped")

    interval = None
    if predicted_rul == 0.0:
        interval = {
            "level": cfg.interval_level,
            "lower": 0.0,
            "upper": 0.0,
            "method": "service_limit_reached_no_interval_needed",
            "valid_samples": 0,
        }
    else:
        rng = np.random.default_rng(cfg.bootstrap_seed)
        rul_samples: list[float] = []
        for _ in range(cfg.bootstrap_samples):
            replicate_ruls: list[float] = []
            for spec in boot_specs:
                resampled = moving_block_resample(
                    spec["residuals"], cfg.bootstrap_block_length, rng
                )
                y_boot = spec["fitted"] + resampled
                slope_b = theil_sen_slope(spec["x"], y_boot.tolist())
                if not math.isfinite(slope_b):
                    continue
                rate_b = slope_b if spec["kind"] == "increase" else -slope_b
                if rate_b <= spec["min_rate"]:
                    continue
                rul_b = spec["margin"] / rate_b
                if rul_b > cfg.max_rul_hours:
                    rul_b = cfg.max_rul_hours
                if math.isfinite(rul_b) and rul_b >= 0:
                    replicate_ruls.append(float(rul_b))
            if replicate_ruls:
                rul_samples.append(min(replicate_ruls))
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

    earliest_drivers = [
        name for name, data in drivers.items()
        if data.get("available") and data.get("rul_hours") == predicted_rul
    ]
    explanation = {
        "summary": (
            "Earliest defensible service-limit crossing from contamination increase "
            "and/or viscosity decrease trends in engine hours."
        ),
        "predicted_rul_hours": predicted_rul,
        "drivers": drivers,
        "earliest_limit_drivers": earliest_drivers,
        "abnormal_condition_note": (
            "Temperature and pressure flags are operational abnormal conditions; "
            "they are not automatically treated as degradation-rate drivers."
        ),
        "data_quality_notes": {
            "duplicate_engine_hours_collapsed": dup,
            "non_monotonic_engine_hours_excluded": nonmono,
        },
    }

    return build_envelope(
        component_type="Engine Oil",
        status="ok",
        prediction_value=predicted_rul,
        unit=UNIT,
        interval=interval,
        data_sufficiency={
            "input_count": extraction.input_count,
            "accepted_count": extraction.accepted_count,
            "rejected_count": extraction.rejected_count,
            "trend_points": len(collapsed),
            "engine_hours_span": hours_span,
            "min_required_readings": cfg.min_usable_readings,
            "min_engine_hours_span": cfg.min_engine_hours_span,
        },
        quality_flags=quality_flags,
        reasons=[],
        model=model_meta,
        explanation=explanation,
        abnormal_flags=flags,
        details={
            "drivers": drivers,
            "earliest_limit_drivers": earliest_drivers,
            "rul_capped": capped,
            "duplicate_engine_hours_collapsed": dup,
            "non_monotonic_engine_hours_excluded": nonmono,
        },
        assumptions=ASSUMPTIONS,
    )
