"""Maintenance Scheduling Agent service.

Reads the latest persisted Health Assessment per component, applies the
deterministic scheduling rules, and appends one recommendation row per ranked
component. Historical runs are never modified (append-only).

No LLM, no model retraining, no writes to existing tables.
"""

import json
import os
import sys
import uuid
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.vehicle import Vehicle
from app.models.component import Component
from app.models.sensor_reading import SensorReading
from app.models.health_assessment import HealthAssessment
from app.models.maintenance_recommendation import MaintenanceRecommendation
from app.services.maintenance_narrator import build_reasoning

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../")))
from ml.maintenance.scheduling_rules import (  # noqa: E402
    GRACE_SECONDS_DEFAULT,
    STALE_SECONDS_DEFAULT,
    evaluate_assessment,
    rank_recommendations,
)

TRANSITIONS = {
    "PENDING": {"APPROVED", "CANCELLED"},
    "APPROVED": {"COMPLETED", "CANCELLED"},
    "COMPLETED": set(),
    "CANCELLED": set(),
}


def _json(value):
    return json.dumps(value) if value is not None else None


def _parse(raw):
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        return []
    return parsed if isinstance(parsed, list) else []


def _latest_assessment(db, vehicle_id, component_id):
    return (
        db.query(HealthAssessment)
        .filter(HealthAssessment.vehicle_id == vehicle_id,
                HealthAssessment.component_id == component_id)
        .order_by(HealthAssessment.created_at.desc(), HealthAssessment.id.desc())
        .first()
    )


def _rul_fields_for_scheduling(assessment):
    """Day-based scheduling rules only accept RUL in days.

    Non-day RUL (Tire km, Engine Oil engine_hours, Battery charge_cycles) is
    never reinterpreted as days: those fields are suppressed for scheduling and
    a data-gap note is added. ``None`` is treated as legacy Brake Pad (days).
    """
    unit = getattr(assessment, "predicted_rul_unit", None)
    if unit in (None, "days"):
        return {
            "predicted_rul": assessment.predicted_rul,
            "lower_bound": assessment.lower_bound,
            "uncertainty": assessment.uncertainty,
            "upper_bound": assessment.upper_bound,
        }, None
    return {
        "predicted_rul": None,
        "lower_bound": None,
        "uncertainty": None,
        "upper_bound": None,
    }, f"rul_native_unit:{unit}"


def _latest_reading_timestamp(db, vehicle_id, component_id):
    return (
        db.query(func.max(SensorReading.timestamp))
        .filter(SensorReading.vehicle_id == vehicle_id,
                SensorReading.component_id == component_id)
        .scalar()
    )


def _serialize(db, rec):
    vehicle = db.query(Vehicle).filter(Vehicle.id == rec.vehicle_id).first()
    component = db.query(Component).filter(Component.id == rec.component_id).first()
    return {
        "recommendation_id": rec.id,
        "run_id": rec.run_id,
        "rank_position": rec.rank_position,
        "vehicle_id": rec.vehicle_id,
        "vehicle_identifier": vehicle.vehicle_id if vehicle else None,
        "component_id": rec.component_id,
        "component_serial_number": component.component_serial_number if component else None,
        "component_type": component.component_type if component else None,
        "assessment_id": rec.assessment_id,
        "health_status": rec.health_status,
        "predicted_rul_days": rec.predicted_rul,
        "failure_probability": rec.failure_probability,
        "uncertainty_days": rec.uncertainty,
        "digital_twin": {
            "health_score": rec.digital_twin_health_score,
            "status": rec.digital_twin_status,
        },
        "priority": rec.priority,
        "priority_rank": rec.priority_rank,
        "recommended_action": rec.recommended_action,
        "maintenance_window": rec.maintenance_window,
        "window_upper_days": rec.window_upper_days,
        "confidence": rec.confidence,
        "reasoning": rec.reasoning,
        "evidence": _parse(rec.evidence),
        "data_gaps": _parse(rec.data_gaps),
        "conflicts": _parse(rec.conflict_flags),
        "flags": _parse(rec.flags),
        "stale_assessment": rec.stale_assessment,
        "stale_reason": rec.stale_reason,
        "freshness_seconds": rec.freshness_seconds,
        "disclaimer": rec.disclaimer,
        "status": rec.status,
        "status_updated_at": rec.status_updated_at,
        "created_at": rec.created_at,
    }


def run_fleet_schedule(db: Session, stale_seconds=STALE_SECONDS_DEFAULT,
                       grace_seconds=GRACE_SECONDS_DEFAULT):
    now = datetime.utcnow()
    run_id = uuid.uuid4().hex

    pairs = (
        db.query(Component, Vehicle)
        .join(Vehicle, Vehicle.id == Component.vehicle_id)
        .order_by(Vehicle.vehicle_id.asc(), Component.id.asc())
        .all()
    )

    skipped = []
    candidates = []
    for component, vehicle in pairs:
        assessment = _latest_assessment(db, vehicle.id, component.id)
        if assessment is None:
            skipped.append({
                "vehicle_id": vehicle.id,
                "vehicle_identifier": vehicle.vehicle_id,
                "component_id": component.id,
                "reason": "no_assessment",
            })
            continue
        rul_fields, unit_note = _rul_fields_for_scheduling(assessment)
        data_gaps_raw = assessment.data_gaps
        if unit_note:
            merged_gaps = _parse(assessment.data_gaps)
            if unit_note not in merged_gaps:
                merged_gaps.append(unit_note)
            data_gaps_raw = _json(merged_gaps)
        evaluation = evaluate_assessment(
            health_status=assessment.health_status,
            failure_probability=assessment.failure_probability,
            predicted_rul=rul_fields["predicted_rul"],
            lower_bound=rul_fields["lower_bound"],
            uncertainty=rul_fields["uncertainty"],
            upper_bound=rul_fields["upper_bound"],
            confidence=assessment.confidence,
            risk_level=assessment.risk_level,
            digital_twin_health_score=assessment.digital_twin_health_score,
            digital_twin_status=assessment.digital_twin_status,
            data_gaps_raw=data_gaps_raw,
            conflict_flags_raw=assessment.conflict_flags,
            created_at=assessment.created_at,
            now=now,
            latest_reading_timestamp=_latest_reading_timestamp(
                db, vehicle.id, component.id),
            stale_seconds=stale_seconds,
            grace_seconds=grace_seconds,
        )
        if evaluation.get("insufficient"):
            skipped.append({
                "vehicle_id": vehicle.id,
                "vehicle_identifier": vehicle.vehicle_id,
                "component_id": component.id,
                "reason": evaluation.get("reason", "insufficient_data"),
            })
            continue
        candidates.append({
            "component": component,
            "vehicle": vehicle,
            "assessment": assessment,
            "evaluation": evaluation,
            "priority_rank": evaluation["priority_rank"],
            "failure_probability": assessment.failure_probability,
            "predicted_rul": rul_fields["predicted_rul"],
            "digital_twin_health_score": assessment.digital_twin_health_score,
            "created_at": assessment.created_at,
            "vehicle_id": vehicle.vehicle_id,
            "component_id": component.id,
        })

    ranked = rank_recommendations(candidates)

    records = []
    for position, item in enumerate(ranked, start=1):
        ev = item["evaluation"]
        assessment = item["assessment"]
        reasoning = build_reasoning(
            priority=ev["priority"],
            action=ev["action"],
            evidence=ev["evidence"],
            stale=ev["stale_assessment"],
            stale_reason=ev["stale_reason"],
            confidence=ev["confidence"],
            flags=ev["flags"],
            disclaimer=ev["disclaimer"],
        )
        rec = MaintenanceRecommendation(
            vehicle_id=item["vehicle"].id,
            component_id=item["component"].id,
            assessment_id=assessment.id,
            run_id=run_id,
            health_status=assessment.health_status,
            predicted_rul=assessment.predicted_rul,
            failure_probability=assessment.failure_probability,
            uncertainty=assessment.uncertainty,
            digital_twin_health_score=assessment.digital_twin_health_score,
            digital_twin_status=assessment.digital_twin_status,
            priority=ev["priority"],
            priority_rank=ev["priority_rank"],
            rank_position=position,
            recommended_action=ev["action"],
            maintenance_window=ev["maintenance_window"],
            window_upper_days=ev["window_upper_days"],
            reasoning=reasoning,
            evidence=_json(ev["evidence"]),
            confidence=ev["confidence"],
            data_gaps=_json(ev["data_gaps"]),
            conflict_flags=_json(ev["conflicts"]),
            flags=_json(ev["flags"]),
            stale_assessment=ev["stale_assessment"],
            stale_reason=ev["stale_reason"],
            freshness_seconds=ev["freshness_seconds"],
            disclaimer=ev["disclaimer"],
            status="PENDING",
            status_updated_at=None,
            created_at=now,
        )
        db.add(rec)
        records.append(rec)

    if records:
        db.commit()
        for rec in records:
            db.refresh(rec)

    summary = {band: 0 for band in ("URGENT", "HIGH", "MEDIUM", "LOW", "MONITOR")}
    for rec in records:
        summary[rec.priority] = summary.get(rec.priority, 0) + 1

    return {
        "run_id": run_id if records else None,
        "generated_at": now,
        "stale_seconds": stale_seconds,
        "grace_seconds": grace_seconds,
        "summary": summary,
        "recommendations": [_serialize(db, rec) for rec in records],
        "skipped": skipped,
    }


def get_latest_schedule(db: Session):
    latest = (
        db.query(MaintenanceRecommendation)
        .order_by(MaintenanceRecommendation.created_at.desc(),
                  MaintenanceRecommendation.id.desc())
        .first()
    )
    if latest is None:
        return {"run_id": None, "generated_at": None, "summary": {},
                "recommendations": [], "skipped": []}
    rows = (
        db.query(MaintenanceRecommendation)
        .filter(MaintenanceRecommendation.run_id == latest.run_id)
        .order_by(MaintenanceRecommendation.rank_position.asc(),
                  MaintenanceRecommendation.id.asc())
        .all()
    )
    summary = {band: 0 for band in ("URGENT", "HIGH", "MEDIUM", "LOW", "MONITOR")}
    for rec in rows:
        summary[rec.priority] = summary.get(rec.priority, 0) + 1
    return {
        "run_id": latest.run_id,
        "generated_at": rows[0].created_at,
        "summary": summary,
        "recommendations": [_serialize(db, rec) for rec in rows],
        "skipped": [],
    }


def get_pair_recommendations(db: Session, vehicle_id: int, component_id: int,
                             history: bool = False):
    vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if vehicle is None:
        raise HTTPException(status_code=404,
                            detail=f"Vehicle with id {vehicle_id} not found")
    component = db.query(Component).filter(Component.id == component_id).first()
    if component is None:
        raise HTTPException(status_code=404,
                            detail=f"Component with id {component_id} not found")
    if component.vehicle_id != vehicle_id:
        raise HTTPException(
            status_code=422,
            detail=f"Component {component_id} does not belong to vehicle {vehicle_id}",
        )
    query = (
        db.query(MaintenanceRecommendation)
        .filter(MaintenanceRecommendation.vehicle_id == vehicle_id,
                MaintenanceRecommendation.component_id == component_id)
        .order_by(MaintenanceRecommendation.created_at.desc(),
                  MaintenanceRecommendation.id.desc())
    )
    rows = query.all() if history else query.limit(1).all()
    if not rows:
        raise HTTPException(
            status_code=404,
            detail="No maintenance recommendation found for this vehicle/component. "
                   "Run POST /maintenance-schedule/run first.",
        )
    return {
        "vehicle_id": vehicle_id,
        "component_id": component_id,
        "history": history,
        "recommendations": [_serialize(db, rec) for rec in rows],
    }


def update_recommendation_status(db: Session, recommendation_id: int, new_status: str):
    new_status = (new_status or "").strip().upper()
    # Row lock (PostgreSQL: SELECT ... FOR UPDATE) makes the read-validate-write
    # sequence atomic. The conditional UPDATE below is a second guard in case
    # the driver ignores row locks.
    row = (
        db.query(MaintenanceRecommendation)
        .filter(MaintenanceRecommendation.id == recommendation_id)
        .with_for_update()
        .first()
    )
    if row is None:
        db.rollback()
        raise HTTPException(
            status_code=404,
            detail=f"Maintenance recommendation with id {recommendation_id} not found",
        )
    allowed = TRANSITIONS.get(row.status, set())
    if new_status not in allowed:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=(
                f"Invalid status transition {row.status} -> {new_status}. "
                f"Allowed from {row.status}: "
                f"{sorted(allowed) if allowed else 'none (terminal state)'}"
            ),
        )
    expected = row.status
    updated = (
        db.query(MaintenanceRecommendation)
        .filter(MaintenanceRecommendation.id == recommendation_id,
                MaintenanceRecommendation.status == expected)
        .update(
            {"status": new_status, "status_updated_at": datetime.utcnow()},
            synchronize_session=False,
        )
    )
    if updated != 1:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Concurrent status update detected; reload the recommendation and retry",
        )
    db.commit()
    db.refresh(row)
    return _serialize(db, row)
