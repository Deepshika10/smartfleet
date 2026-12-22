"""Engine Oil health strategy based on normalized service-limit margins.

Health uses the more critical (minimum) normalized margin to contamination and
viscosity service limits. Contamination increase and viscosity decrease are
tracked separately as degradation drivers. Temperature and pressure abnormal
flags are operational condition indicators and never automatically become
degradation-rate drivers.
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
from ml.oil.oil_config import OilConfig, default_oil_config
from ml.oil.oil_data import OilReading, extract_oil_readings

STRATEGY_NAME = "engine_oil_health_v1"
STRATEGY_VERSION = "engine-oil-health-v1"

ASSUMPTIONS = [
    "Contamination and viscosity service limits come from configurable OilConfig prototype assumptions, not OEM specifications.",
    "Health score is the more critical (minimum) normalized margin to contamination and viscosity service limits.",
    "Contamination increase and viscosity decrease are distinct degradation drivers; low and high viscosity are not conflated.",
    "Oil temperature and pressure abnormal flags are separate operational condition indicators and are not automatically treated as degradation-rate drivers.",
]


@dataclass(frozen=True)
class OilHealthConfig:
    status_thresholds: HealthStatusThresholds = field(
        default_factory=HealthStatusThresholds
    )

    def __post_init__(self) -> None:
        if not isinstance(self.status_thresholds, HealthStatusThresholds):
            raise ValueError("status_thresholds must be a HealthStatusThresholds instance")

    def with_overrides(self, **overrides: object) -> "OilHealthConfig":
        return replace(self, **overrides)


def _finite_positive(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
        and float(value) > 0
    )


def _collapse_trend(
    readings: tuple[OilReading, ...],
) -> tuple[list[tuple[float, float, float, OilReading]], list[str], int, int]:
    flags: list[str] = []
    grouped: list[list[OilReading]] = []
    for reading in readings:
        if grouped and abs(reading.engine_hours - grouped[-1][0].engine_hours) <= 1e-9:
            grouped[-1].append(reading)
        else:
            grouped.append([reading])

    collapsed: list[tuple[float, float, float, OilReading]] = []
    duplicate_collapsed = 0
    non_monotonic_excluded = 0
    prev_hours: Optional[float] = None
    for group in grouped:
        hours = group[0].engine_hours
        if len(group) > 1:
            duplicate_collapsed += len(group) - 1
        if prev_hours is not None and hours < prev_hours - 1e-9:
            non_monotonic_excluded += len(group)
            continue
        contamination = float(np.mean([r.oil_contamination_pct for r in group]))
        viscosity = float(np.mean([r.oil_viscosity_cst for r in group]))
        collapsed.append((hours, contamination, viscosity, group[-1]))
        prev_hours = hours
    if duplicate_collapsed:
        flags.append("duplicate_engine_hours_collapsed")
    if non_monotonic_excluded:
        flags.append("non_monotonic_engine_hours_excluded")
    return collapsed, flags, duplicate_collapsed, non_monotonic_excluded


def _abnormal_flags(latest: OilReading, cfg: OilConfig) -> list[dict]:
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

    contamination = latest.oil_contamination_pct
    if contamination >= cfg.contamination_service_limit_pct:
        add(
            "contamination_service_limit",
            "high",
            "oil_contamination_pct",
            contamination,
            cfg.contamination_service_limit_pct,
            "Contamination is at or above the configured prototype service limit.",
        )
    elif contamination >= cfg.contamination_warning_pct:
        add(
            "contamination_warning",
            "medium",
            "oil_contamination_pct",
            contamination,
            cfg.contamination_warning_pct,
            "Contamination is at or above the configured prototype warning threshold.",
        )

    viscosity = latest.oil_viscosity_cst
    if viscosity <= cfg.viscosity_low_alert_cst:
        add(
            "viscosity_low",
            "high",
            "oil_viscosity_cst",
            viscosity,
            cfg.viscosity_low_alert_cst,
            "Viscosity is at or below the configured prototype low alert.",
        )
    if viscosity >= cfg.viscosity_high_alert_cst:
        add(
            "viscosity_high",
            "medium",
            "oil_viscosity_cst",
            viscosity,
            cfg.viscosity_high_alert_cst,
            "Viscosity is at or above the configured prototype high alert; reported as a separate condition flag.",
        )

    temperature = latest.oil_temperature_c
    if temperature >= cfg.temperature_high_alert_c:
        add(
            "temperature_high",
            "medium",
            "oil_temperature_c",
            temperature,
            cfg.temperature_high_alert_c,
            "Oil temperature is at or above the configured prototype alert threshold; separate from degradation drivers.",
        )

    pressure = latest.oil_pressure_bar
    if pressure <= cfg.pressure_low_alert_bar:
        add(
            "pressure_low",
            "high",
            "oil_pressure_bar",
            pressure,
            cfg.pressure_low_alert_bar,
            "Oil pressure is at or below the configured prototype low alert; separate from degradation drivers.",
        )
    if pressure >= cfg.pressure_high_alert_bar:
        add(
            "pressure_high",
            "medium",
            "oil_pressure_bar",
            pressure,
            cfg.pressure_high_alert_bar,
            "Oil pressure is at or above the configured prototype high alert; separate from degradation drivers.",
        )
    return flags


def _driver_block(
    *,
    name: str,
    metric: str,
    unit: str,
    available: bool,
    rate: Optional[float],
    reason: Optional[str],
    current_value: float,
    service_limit: float,
    margin: float,
    hours_to_service_limit: Optional[float] = None,
) -> dict:
    return {
        "name": name,
        "metric": metric,
        "unit": unit,
        "available": available,
        "rate": rate,
        "reason": reason,
        "current_value": current_value,
        "service_limit": service_limit,
        "margin": margin,
        "hours_to_service_limit": hours_to_service_limit,
    }


def assess_oil_health(
    records: Iterable[Any],
    *,
    config: Optional[OilConfig] = None,
    health_config: Optional[OilHealthConfig] = None,
    component_type: str = "Engine Oil",
    vehicle_id: Any = None,
    component_id: Any = None,
) -> dict:
    cfg = config or default_oil_config()
    hcfg = health_config or OilHealthConfig()
    strategy = {
        "name": STRATEGY_NAME,
        "version": STRATEGY_VERSION,
        "method": "minimum_normalized_service_limit_margin_with_theil_sen_driver_trends",
    }
    if (
        not _finite_positive(cfg.contamination_service_limit_pct)
        or not _finite_positive(cfg.viscosity_service_limit_cst)
        or not _finite_positive(cfg.viscosity_nominal_cst)
        or cfg.viscosity_nominal_cst <= cfg.viscosity_service_limit_cst
    ):
        return unavailable_health_result(
            component_type="Engine Oil",
            reasons=["missing_service_limit_context"],
            quality_flags=["missing_service_limit_context"],
            data_sufficiency={},
            explanation={
                "summary": "Oil health requires valid contamination and viscosity service-limit context."
            },
            assumptions=ASSUMPTIONS,
            strategy=strategy,
        )

    extraction = extract_oil_readings(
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
        "min_engine_hours_span": cfg.min_engine_hours_span,
        "engine_hours_span": extraction.engine_hours_span,
    }
    if extraction.status != "ok":
        return unavailable_health_result(
            component_type="Engine Oil",
            reasons=list(extraction.reasons) or ["insufficient_data"],
            quality_flags=list(extraction.flags),
            data_sufficiency=base_sufficiency,
            explanation={
                "summary": "Insufficient valid Engine Oil telemetry for health assessment."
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
    current_contam = float(latest.oil_contamination_pct)
    current_visc = float(latest.oil_viscosity_cst)
    contam_limit = float(cfg.contamination_service_limit_pct)
    visc_limit = float(cfg.viscosity_service_limit_cst)
    visc_nominal = float(cfg.viscosity_nominal_cst)

    contam_margin = contam_limit - current_contam
    visc_margin = current_visc - visc_limit
    contam_health = round(
        clamp(100.0 * contam_margin / contam_limit, 0.0, 100.0), 2
    )
    visc_health = round(
        clamp(
            100.0 * visc_margin / (visc_nominal - visc_limit),
            0.0,
            100.0,
        ),
        2,
    )
    health_score = min(contam_health, visc_health)
    binding_indicator = (
        "contamination" if contam_health <= visc_health else "viscosity"
    )
    health_status = hcfg.status_thresholds.classify(health_score)

    trend_points = len(collapsed)
    hours_span = (
        collapsed[-1][0] - collapsed[0][0] if len(collapsed) >= 2 else 0.0
    )
    trend_usable = (
        trend_points >= 2
        and hours_span >= cfg.min_engine_hours_span
        and trend_points >= cfg.min_usable_readings
    )

    contamination_driver = _driver_block(
        name="contamination",
        metric="oil_contamination_pct",
        unit="%/engine_hour",
        available=False,
        rate=None,
        reason="insufficient_degradation_trend",
        current_value=current_contam,
        service_limit=contam_limit,
        margin=contam_margin,
    )
    viscosity_driver = _driver_block(
        name="viscosity",
        metric="oil_viscosity_cst",
        unit="cSt/engine_hour",
        available=False,
        rate=None,
        reason="insufficient_degradation_trend",
        current_value=current_visc,
        service_limit=visc_limit,
        margin=visc_margin,
    )

    if trend_usable:
        xs = [point[0] for point in collapsed]
        contam_ys = [point[1] for point in collapsed]
        visc_ys = [point[2] for point in collapsed]

        contam_slope, _ = theil_sen_fit(xs, contam_ys)
        contam_rate = contam_slope if math.isfinite(contam_slope) else None
        if (
            contam_rate is not None
            and contam_rate > cfg.min_contamination_rate_pct_per_hour
        ):
            hours_to_limit = (
                0.0
                if current_contam >= contam_limit
                else max(0.0, contam_margin) / contam_rate
            )
            contamination_driver = _driver_block(
                name="contamination",
                metric="oil_contamination_pct",
                unit="%/engine_hour",
                available=True,
                rate=round(float(contam_rate), 8),
                reason=None,
                current_value=current_contam,
                service_limit=contam_limit,
                margin=contam_margin,
                hours_to_service_limit=hours_to_limit,
            )
        else:
            contamination_driver["reason"] = "insufficient_contamination_increase_trend"
            contamination_driver["rate"] = contam_rate

        visc_slope, _ = theil_sen_fit(xs, visc_ys)
        visc_loss_rate = -visc_slope if math.isfinite(visc_slope) else None
        if (
            visc_loss_rate is not None
            and visc_loss_rate > cfg.min_viscosity_loss_cst_per_hour
        ):
            hours_to_limit = (
                0.0
                if current_visc <= visc_limit
                else max(0.0, visc_margin) / visc_loss_rate
            )
            viscosity_driver = _driver_block(
                name="viscosity",
                metric="oil_viscosity_cst",
                unit="cSt/engine_hour",
                available=True,
                rate=round(float(visc_loss_rate), 8),
                reason=None,
                current_value=current_visc,
                service_limit=visc_limit,
                margin=visc_margin,
                hours_to_service_limit=hours_to_limit,
            )
        else:
            viscosity_driver["reason"] = "insufficient_viscosity_loss_trend"
            viscosity_driver["rate"] = visc_loss_rate

    available_drivers = [
        driver
        for driver in (contamination_driver, viscosity_driver)
        if driver["available"]
    ]
    drivers = {
        "contamination": contamination_driver,
        "viscosity": viscosity_driver,
    }
    if not available_drivers:
        if trend_usable:
            quality_flags.append("no_reliable_degradation_trend")
        degradation = degradation_state(
            available=False,
            reason="no_reliable_degradation_trend",
            details={
                "trend_points": trend_points,
                "engine_hours_span": hours_span,
                "drivers": drivers,
            },
        )
        degradation_driver = None
    else:
        degradation_driver = min(
            available_drivers,
            key=lambda d: (
                d["hours_to_service_limit"]
                if d["hours_to_service_limit"] is not None
                else float("inf")
            ),
        )
        degradation = degradation_state(
            available=True,
            value=degradation_driver["rate"],
            metric=degradation_driver["metric"],
            unit=degradation_driver["unit"],
            basis="theil_sen_binding_service_limit_driver",
            details={
                "binding_driver": degradation_driver["name"],
                "hours_to_service_limit": degradation_driver["hours_to_service_limit"],
                "trend_points": trend_points,
                "engine_hours_span": hours_span,
                "duplicate_engine_hours_collapsed": dup_collapsed,
                "non_monotonic_engine_hours_excluded": nonmono_excluded,
                "drivers": drivers,
            },
        )

    flags = _abnormal_flags(latest, cfg)
    data_sufficiency = {
        **base_sufficiency,
        "trend_points": trend_points,
        "degradation_trend_available": degradation["available"],
    }
    explanation = {
        "summary": (
            "Oil health is the minimum normalized margin to contamination and "
            "viscosity service limits. Degradation uses robust Theil-Sen trends "
            "for contamination increase and/or viscosity decrease where available."
        ),
        "binding_health_indicator": binding_indicator,
        "contamination_normalized_health_pct": contam_health,
        "viscosity_normalized_health_pct": visc_health,
        "contamination_margin_pct": contam_margin,
        "viscosity_margin_cst": visc_margin,
        "degradation_drivers": {
            "contamination": {
                "available": contamination_driver["available"],
                "rate": contamination_driver["rate"],
                "unit": contamination_driver["unit"],
                "reason": contamination_driver["reason"],
            },
            "viscosity": {
                "available": viscosity_driver["available"],
                "rate": viscosity_driver["rate"],
                "unit": viscosity_driver["unit"],
                "reason": viscosity_driver["reason"],
            },
        },
        "abnormal_condition_note": (
            "Temperature and pressure flags are operational abnormal conditions; "
            "they are not automatically treated as degradation-rate drivers or "
            "included in the health score."
        ),
        "data_quality_notes": {
            "duplicate_engine_hours_collapsed": dup_collapsed,
            "non_monotonic_engine_hours_excluded": nonmono_excluded,
        },
    }
    health_indicators = [
        {
            "name": "contamination_margin",
            "value": contam_health,
            "unit": "%",
            "basis": "normalized_margin_to_contamination_service_limit",
            "current_oil_contamination_pct": current_contam,
            "service_limit_pct": contam_limit,
            "raw_margin_pct": contam_margin,
        },
        {
            "name": "viscosity_margin",
            "value": visc_health,
            "unit": "%",
            "basis": "normalized_margin_to_viscosity_service_limit",
            "current_oil_viscosity_cst": current_visc,
            "service_limit_cst": visc_limit,
            "nominal_cst": visc_nominal,
            "raw_margin_cst": visc_margin,
        },
    ]
    return build_health_result(
        component_type="Engine Oil",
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
            "binding_health_indicator": binding_indicator,
            "contamination_normalized_health_pct": contam_health,
            "viscosity_normalized_health_pct": visc_health,
            "contamination_margin_pct": contam_margin,
            "viscosity_margin_cst": visc_margin,
            "degradation_driver": degradation_driver["name"]
            if degradation_driver
            else None,
            "drivers": drivers,
        },
    )


__all__ = [
    "ASSUMPTIONS",
    "OilHealthConfig",
    "STRATEGY_NAME",
    "STRATEGY_VERSION",
    "assess_oil_health",
]
