import json
import math
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.vehicle import Vehicle
from app.models.component import Component
from app.models.sensor_reading import SensorReading
from app.models.digital_twin import DigitalTwinState
from app.models.uncertainty import RULUncertainty
from app.models.failure_probability import FailureProbability
from app.models.health_assessment import HealthAssessment
from app.services.health_narrator import build_summary

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../")))
from ml.health.health_rules import classify_health, validate_required_inputs


def _finite(value):
    return isinstance(value, (int, float)) and math.isfinite(float(value))


def assess_vehicle_component(db: Session, vehicle_id: int, component_id: int):
    vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if not vehicle:
        raise HTTPException(status_code=404, detail=f"Vehicle with id {vehicle_id} not found")
    component = db.query(Component).filter(Component.id == component_id).first()
    if not component:
        raise HTTPException(status_code=404, detail=f"Component with id {component_id} not found")
    if component.vehicle_id != vehicle_id:
        raise HTTPException(
            status_code=422,
            detail=f"Component {component_id} does not belong to vehicle {vehicle_id}",
        )

    latest_reading = (
        db.query(SensorReading)
        .filter(SensorReading.vehicle_id == vehicle_id,
                SensorReading.component_id == component_id)
        .order_by(SensorReading.timestamp.desc())
        .first()
    )
    if not latest_reading:
        raise HTTPException(status_code=422, detail="No sensor data found. Record sensor readings first.")

    twin = (
        db.query(DigitalTwinState)
        .filter(DigitalTwinState.vehicle_id == vehicle_id,
                DigitalTwinState.component_id == component_id)
        .order_by(DigitalTwinState.last_updated.desc())
        .first()
    )
    if not twin:
        raise HTTPException(
            status_code=422,
            detail="No Digital Twin state found. Run POST /digital-twin/update/{vehicle_id}/{component_id} first.",
        )

    uncertainty_rec = (
        db.query(RULUncertainty)
        .filter(RULUncertainty.vehicle_id == vehicle_id,
                RULUncertainty.component_id == component_id,
                RULUncertainty.model_name == "LSTM")
        .order_by(RULUncertainty.prediction_timestamp.desc())
        .first()
    )
    if not uncertainty_rec:
        # Fall back to any model record only if no LSTM record exists,
        # but flag it so callers know it is not the preferred LSTM output.
        uncertainty_rec = (
            db.query(RULUncertainty)
            .filter(RULUncertainty.vehicle_id == vehicle_id,
                    RULUncertainty.component_id == component_id)
            .order_by(RULUncertainty.prediction_timestamp.desc())
            .first()
        )
        fallback_model = True
    else:
        fallback_model = False
    if not uncertainty_rec:
        raise HTTPException(
            status_code=422,
            detail="No RUL uncertainty record found. Run POST /predict-lstm/{vehicle_id}/{component_id} first.",
        )

    failure_rec = (
        db.query(FailureProbability)
        .filter(FailureProbability.vehicle_id == vehicle_id,
                FailureProbability.component_id == component_id)
        .order_by(FailureProbability.created_at.desc())
        .first()
    )
    if not failure_rec:
        raise HTTPException(
            status_code=422,
            detail="No failure probability record found. Run POST /failure-probability/{vehicle_id}/{component_id} first.",
        )

    gaps = validate_required_inputs(
        uncertainty_rec.predicted_rul, uncertainty_rec.uncertainty,
        uncertainty_rec.lower_bound, uncertainty_rec.upper_bound,
        failure_rec.failure_probability,
    )
    if gaps:
        raise HTTPException(status_code=422, detail=f"Invalid prerequisite values: {gaps}")

    # Timestamp/value consistency: failure record should derive from the
    # current uncertainty run. Tolerance: same predicted_rul+uncertainty and
    # failure created_at >= uncertainty timestamp - 1s (allow clock skew),
    # otherwise flag mismatch but proceed conservatively.
    conflicts_extra = []
    mismatch = False
    if (abs(float(failure_rec.predicted_rul) - float(uncertainty_rec.predicted_rul)) > 1e-6
            or abs(float(failure_rec.uncertainty) - float(uncertainty_rec.uncertainty)) > 1e-6):
        mismatch = True
        conflicts_extra.append(
            "stale_failure_record:failure_probability_inputs_differ_from_latest_uncertainty"
        )
    elif (failure_rec.created_at and uncertainty_rec.prediction_timestamp
          and failure_rec.created_at < uncertainty_rec.prediction_timestamp - timedelta(seconds=1)):
        mismatch = True
        conflicts_extra.append(
            "stale_failure_record:failure_record_predates_latest_uncertainty"
        )
    if fallback_model:
        conflicts_extra.append(
            f"non_lstm_uncertainty_source:model={uncertainty_rec.model_name}"
        )

    # SHAP: best-effort live computation, never blocks assessment.
    shap_available = False
    shap_contributions = None
    shap_feature = None
    shap_note = None
    try:
        recent = (
            db.query(SensorReading)
            .filter(SensorReading.vehicle_id == vehicle_id,
                    SensorReading.component_id == component_id)
            .order_by(SensorReading.timestamp.desc())
            .limit(20)
            .all()
        )
        if len(recent) < 20:
            shap_note = f"only_{len(recent)}_readings_available_need_20"
        else:
            from ml.explainability.shap_explainer import explain_lstm_prediction
            ordered = sorted(recent, key=lambda r: r.timestamp)
            sequence = [{
                "temperature": r.temperature, "thickness": r.thickness,
                "braking_frequency": r.braking_frequency, "mileage": r.mileage,
            } for r in ordered]
            if any(v is None or not _finite(v) for d in sequence for v in d.values()):
                shap_note = "sequence_contains_missing_or_nonfinite_values"
            else:
                result = explain_lstm_prediction(sequence)
                shap_contributions = dict(result.get("explanation", {}))
                shap_feature = result.get("most_influential_feature")
                shap_available = True
    except Exception as exc:  # graceful degradation
        shap_note = f"shap_failed:{type(exc).__name__}"

    classification = classify_health(
        predicted_rul=float(uncertainty_rec.predicted_rul),
        failure_probability=float(failure_rec.failure_probability),
        lower_bound=float(uncertainty_rec.lower_bound),
        digital_twin_status=twin.status,
        thickness=latest_reading.thickness,
        temperature=latest_reading.temperature,
        uncertainty=float(uncertainty_rec.uncertainty),
        upper_bound=float(uncertainty_rec.upper_bound),
    )
    all_conflicts = classification["conflicts"] + conflicts_extra
    all_gaps = list(classification["data_gaps"])
    if fallback_model:
        all_gaps.append("non_lstm_uncertainty_source")
    if mismatch:
        all_gaps.append("stale_failure_record:verify_and_rerun_failure_probability")
    if not shap_available:
        all_gaps.append(f"shap_unavailable:{shap_note or 'unknown_reason'}")

    summary = build_summary(
        classification["health_status"],
        float(uncertainty_rec.predicted_rul),
        float(failure_rec.failure_probability),
        shap_feature,
        classification["urgency"],
        shap_available=shap_available,
    )
    if "high_uncertainty" in " ".join(all_conflicts):
        summary += " Note: the RUL interval is wide, so treat the estimate as advisory."
    if mismatch:
        summary += (" Note: the failure probability record does not match the latest "
                    "uncertainty run; rerun /failure-probability for a synchronized assessment.")

    record = HealthAssessment(
        vehicle_id=vehicle_id,
        component_id=component_id,
        health_status=classification["health_status"],
        urgency=classification["urgency"],
        confidence=classification["confidence"],
        predicted_rul=float(uncertainty_rec.predicted_rul),
        uncertainty=float(uncertainty_rec.uncertainty),
        lower_bound=float(uncertainty_rec.lower_bound),
        upper_bound=float(uncertainty_rec.upper_bound),
        failure_probability=float(failure_rec.failure_probability),
        risk_level=failure_rec.risk_level,
        digital_twin_health_score=float(twin.health_score) if _finite(twin.health_score) else None,
        digital_twin_status=twin.status,
        most_influential_feature=shap_feature,
        shap_explanation=json.dumps(shap_contributions) if shap_contributions else None,
        summary=summary,
        data_gaps=json.dumps(all_gaps),
        conflict_flags=json.dumps(all_conflicts),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "vehicle_id": vehicle_id,
        "component_id": component_id,
        "health_status": classification["health_status"],
        "urgency": classification["urgency"],
        "confidence": classification["confidence"],
        "predicted_rul_days": float(uncertainty_rec.predicted_rul),
        "uncertainty_days": float(uncertainty_rec.uncertainty),
        "rul_interval": {
            "lower": float(uncertainty_rec.lower_bound),
            "upper": float(uncertainty_rec.upper_bound),
        },
        "failure_probability": float(failure_rec.failure_probability),
        "risk_level": failure_rec.risk_level,
        "survival_score_30d": classification["survival_score_30d"],
        "digital_twin": {
            "health_score": float(twin.health_score) if _finite(twin.health_score) else None,
            "status": twin.status,
            "degradation_rate": float(twin.degradation_rate) if _finite(twin.degradation_rate) else None,
        },
        "shap": {
            "available": shap_available,
            "most_influential_feature": shap_feature,
            "contributions": shap_contributions,
            "note": shap_note,
        },
        "summary": summary,
        "data_gaps": all_gaps,
        "conflicts": all_conflicts,
        "assessment_id": record.id,
        "created_at": record.created_at,
    }
