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
from app.services.digital_twin_service import assess_component_health, reading_to_record
from app.services.component_prediction_service import predict_component_analytics

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../")))
from ml.health.health_rules import classify_health, validate_required_inputs
from ml.common.health_context import build_health_context, canonical_rul_unit

NON_BRAKE_COMPONENT_TYPES = ("Tire", "Engine Oil", "Battery")

_NON_BRAKE_URGENCY = {
    "HEALTHY": "Continue routine monitoring.",
    "GOOD": "Schedule inspection at the next service.",
    "WARNING": "Inspect soon and plan maintenance.",
    "CRITICAL": (
        "Immediate inspection is recommended. Restrict vehicle operation until "
        "the component is assessed by qualified personnel."
    ),
    "INSUFFICIENT_DATA": (
        "Insufficient telemetry for a reliable assessment. Collect more data and "
        "re-run the assessment."
    ),
}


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
    if component.component_type != "Brake Pad":
        if component.component_type in NON_BRAKE_COMPONENT_TYPES:
            return _assess_non_brake_component(db, vehicle_id, component_id, component)
        raise HTTPException(
            status_code=422,
            detail=(
                f"Component {component_id} has unsupported type "
                f"'{component.component_type}'. Supported types: "
                "Brake Pad, Tire, Engine Oil, Battery"
            ),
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
        .order_by(
            DigitalTwinState.last_updated.desc().nulls_last(),
            DigitalTwinState.id.desc()
        )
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
        predicted_rul_unit="days",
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


def _finite_or_none(value):
    return float(value) if _finite(value) else None


def _json_or_none(value):
    return json.dumps(value, default=str) if value else None


def _build_non_brake_summary(
    component_type, health_status, health_score, predicted_rul, unit, prediction_available
):
    parts = [f"{component_type} health_status={health_status}"]
    if _finite(health_score):
        parts.append(f"health_score={float(health_score):.2f}")
    if prediction_available and _finite(predicted_rul):
        parts.append(f"predicted_rul={float(predicted_rul):.2f} {unit}")
    else:
        parts.append("prediction unavailable")
    if health_status == "INSUFFICIENT_DATA":
        parts.append("insufficient telemetry for a reliable assessment")
    return "; ".join(parts) + "."


def _assess_non_brake_component(db: Session, vehicle_id: int, component_id: int, component):
    """Assess a Tire / Engine Oil / Battery component.

    Reuses the Stage 1 health strategy (via ``assess_component_health``) and the
    Stage 2 prediction envelope/context adapter. The latest persisted Digital
    Twin state is integrated where present. Nothing is fabricated: missing
    health, prediction, uncertainty or confidence is stored as NULL and the
    normalized context records the reason.
    """
    component_type = component.component_type

    readings = (
        db.query(SensorReading)
        .filter(
            SensorReading.vehicle_id == vehicle_id,
            SensorReading.component_id == component_id,
        )
        .order_by(SensorReading.timestamp.asc(), SensorReading.id.asc())
        .all()
    )
    records = [reading_to_record(reading, component_type) for reading in readings]
    health_result = assess_component_health(
        component_type,
        records,
        vehicle_id=vehicle_id,
        component_id=component_id,
    )
    prediction_envelope = predict_component_analytics(db, vehicle_id, component_id)

    # Latest persisted Digital Twin state (read-only integration; never required).
    twin = (
        db.query(DigitalTwinState)
        .filter(
            DigitalTwinState.vehicle_id == vehicle_id,
            DigitalTwinState.component_id == component_id,
        )
        .order_by(
            DigitalTwinState.last_updated.desc().nulls_last(),
            DigitalTwinState.id.desc(),
        )
        .first()
    )

    context = build_health_context(
        component_type=component_type,
        health_result=health_result,
        prediction_result=prediction_envelope,
        failure_probability=None,
        context_metadata={
            "vehicle_id": vehicle_id,
            "component_id": component_id,
            "source": "health_assessment",
        },
    )
    health_block = context.get("health", {}) or {}
    prediction_block = context.get("prediction", {}) or {}
    degradation_block = context.get("degradation", {}) or {}

    health_status = health_block.get("health_status") or "INSUFFICIENT_DATA"
    health_score = (
        _finite_or_none(health_block.get("health_score"))
        if health_block.get("available")
        else None
    )
    confidence = health_block.get("confidence")

    prediction_available = bool(prediction_block.get("available"))
    predicted_rul = (
        _finite_or_none(prediction_block.get("value"))
        if prediction_available
        else None
    )
    interval = prediction_block.get("interval") or {}
    lower_bound = _finite_or_none(interval.get("lower")) if prediction_available else None
    upper_bound = _finite_or_none(interval.get("upper")) if prediction_available else None
    uncertainty = None
    uncertainty_source = None
    if lower_bound is not None and upper_bound is not None:
        uncertainty = round(max(0.0, (upper_bound - lower_bound) / 2.0), 6)
        uncertainty_source = "interval_half_width"
    unit = canonical_rul_unit(component_type)

    # Integrate the persisted Digital Twin state where present; fall back to the
    # freshly computed Stage 1 result otherwise (still honest, never fabricated).
    if twin is not None:
        digital_twin_health_score = _finite_or_none(twin.health_score)
        digital_twin_status = twin.status
    else:
        digital_twin_health_score = health_score
        digital_twin_status = health_status

    urgency = _NON_BRAKE_URGENCY.get(health_status, _NON_BRAKE_URGENCY["INSUFFICIENT_DATA"])

    data_gaps = list(context.get("data_gaps") or [])
    conflicts = list(context.get("conflicts") or [])
    if twin is None and "digital_twin_state_missing" not in data_gaps:
        data_gaps.append("digital_twin_state_missing")

    summary = _build_non_brake_summary(
        component_type, health_status, health_score, predicted_rul, unit,
        prediction_available,
    )

    persisted_context = dict(context)
    persisted_context["assessment"] = {
        "digital_twin_present": twin is not None,
        "digital_twin_health_score": digital_twin_health_score,
        "digital_twin_status": digital_twin_status,
        "predicted_rul_unit": unit,
        "uncertainty_source": uncertainty_source,
        "prediction_available": prediction_available,
    }

    record = HealthAssessment(
        vehicle_id=vehicle_id,
        component_id=component_id,
        health_status=health_status,
        urgency=urgency,
        confidence=confidence,
        predicted_rul=predicted_rul,
        predicted_rul_unit=unit,
        uncertainty=uncertainty,
        lower_bound=lower_bound,
        upper_bound=upper_bound,
        failure_probability=None,
        risk_level=None,
        digital_twin_health_score=digital_twin_health_score,
        digital_twin_status=digital_twin_status,
        most_influential_feature=None,
        shap_explanation=None,
        health_context=json.dumps(persisted_context, default=str),
        summary=summary,
        data_gaps=_json_or_none(data_gaps),
        conflict_flags=_json_or_none(conflicts),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "vehicle_id": vehicle_id,
        "component_id": component_id,
        "component_type": component_type,
        "health_status": health_status,
        "urgency": urgency,
        "confidence": confidence,
        "predicted_rul": predicted_rul,
        "predicted_rul_unit": unit,
        "uncertainty": uncertainty,
        "uncertainty_source": uncertainty_source,
        "rul_interval": (
            {"lower": lower_bound, "upper": upper_bound}
            if lower_bound is not None and upper_bound is not None
            else None
        ),
        "failure_probability": None,
        "risk_level": None,
        "digital_twin": {
            "present": twin is not None,
            "health_score": digital_twin_health_score,
            "status": digital_twin_status,
            "degradation": degradation_block,
        },
        "health": health_block,
        "prediction": prediction_block,
        "degradation": degradation_block,
        "health_indicators": health_block.get("health_indicators", []),
        "abnormal_flags": health_block.get("abnormal_flags", []),
        "data_sufficiency": health_block.get("data_sufficiency", {}),
        "quality_flags": context.get("quality_flags", []),
        "explanation": context.get("explanation", {}),
        "assumptions": context.get("assumptions", []),
        "data_provenance": context.get("data_provenance"),
        "context_status": context.get("context_status"),
        "health_context": persisted_context,
        "summary": summary,
        "data_gaps": data_gaps,
        "conflicts": conflicts,
        "assessment_id": record.id,
        "created_at": record.created_at,
    }

