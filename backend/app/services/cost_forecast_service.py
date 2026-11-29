"""Cost Forecasting service.

Reads the latest persisted recommendation per registered component, applies
deterministic cost-forecast rules, and appends one cost_forecasts row per run.

No LLM, no model retraining, no writes to existing tables, no auto-triggering.
"""

import json
import os
import sys
import uuid
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.vehicle import Vehicle
from app.models.component import Component
from app.models.maintenance_recommendation import MaintenanceRecommendation
from app.models.cost_forecast import CostForecast
from app.services.cost_forecast_narrator import (
    build_assumptions, build_limitations, build_reasoning,
)

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../")))
from ml.cost.cost_forecast_rules import (  # noqa: E402
    SCENARIOS, HORIZONS,
    aggregate, build_events, scenario_totals,
)

ASSUMPTIONS_DEFAULT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../../ml/cost/cost_assumptions.json"))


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

def _parse_dict(raw):
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _latest_recommendations(db):
    """Latest recommendation per (vehicle, component), newest first."""
    rows = (
        db.query(MaintenanceRecommendation)
        .order_by(MaintenanceRecommendation.created_at.desc(),
                  MaintenanceRecommendation.id.desc())
        .all()
    )
    seen = set()
    out = []
    for rec in rows:
        key = (rec.vehicle_id, rec.component_id)
        if key in seen:
            continue
        seen.add(key)
        out.append(rec)
    return out


def _rec_to_dict(db, rec):
    vehicle = db.query(Vehicle).filter(Vehicle.id == rec.vehicle_id).first()
    component = db.query(Component).filter(Component.id == rec.component_id).first()
    assessment = None
    if rec.assessment_id:
        from app.models.health_assessment import HealthAssessment
        assessment = db.query(HealthAssessment).filter(
            HealthAssessment.id == rec.assessment_id).first()
    uncertainty = rec.uncertainty
    lower = assessment.lower_bound if assessment else None
    upper = assessment.upper_bound if assessment else None
    if uncertainty is None and assessment is not None:
        uncertainty = assessment.uncertainty
    risk_level = assessment.risk_level if assessment else None
    return {
        "vehicle_id": rec.vehicle_id,
        "vehicle_identifier": vehicle.vehicle_id if vehicle else None,
        "component_id": rec.component_id,
        "component_serial_number": component.component_serial_number if component else None,
        "component_type": component.component_type if component else None,
        "health_status": rec.health_status,
        "predicted_rul": rec.predicted_rul,
        "failure_probability": rec.failure_probability,
        "risk_level": risk_level,
        "uncertainty": uncertainty,
        "lower_bound": lower,
        "upper_bound": upper,
        "digital_twin_health_score": rec.digital_twin_health_score,
        "digital_twin_status": rec.digital_twin_status,
        "priority": rec.priority,
        "maintenance_window": rec.maintenance_window,
        "window_upper_days": rec.window_upper_days,
        "confidence": rec.confidence,
        "stale_assessment": rec.stale_assessment,
        "status": rec.status,
        "created_at": rec.created_at,
    }


def _serialize(db, row):
    events = _parse(row.events)
    # attach reasoning if missing
    for ev in events:
        if "reasoning" not in ev:
            ev["reasoning"] = ""
    return {
        "forecast_id": row.id,
        "run_id": row.run_id,
        "scenario": row.scenario,
        "horizons": _parse(row.horizons) if row.horizons else [],
        "generated_at": row.created_at,
        "currency": row.currency,
        "total_estimated_cost": row.total_estimated_cost,
        "base_estimated_cost": row.base_estimated_cost,
        "contingency_amount": row.contingency_amount,
        "budget_30_day": row.budget_30_day,
        "budget_60_day": row.budget_60_day,
        "budget_90_day": row.budget_90_day,
        "horizon_summaries": _parse_dict(row.horizon_summaries),
        "events": _parse(row.events),
        "skipped": _parse(row.skipped),
        "assumptions": _parse(row.assumptions),
        "limitations": _parse(row.limitations),
        "cost_assumptions": _parse_dict(row.cost_assumptions),
    }


def run_cost_forecast(db, scenario="expected", horizons=None, stale_seconds=600,
                      grace_seconds=120, assumptions_path=None):
    if scenario not in SCENARIOS:
        raise HTTPException(status_code=422, detail=f"Unknown scenario: {scenario}")
    if horizons is None:
        horizons = [30, 60, 90]
    horizons = sorted(set(int(h) for h in horizons))
    if not horizons or any(h not in HORIZONS for h in horizons):
        raise HTTPException(status_code=422,
                            detail=f"horizons must be subset of {list(HORIZONS)}")
    if assumptions_path is None:
        assumptions_path = os.getenv("COST_ASSUMPTIONS_PATH", ASSUMPTIONS_DEFAULT)
    try:
        with open(assumptions_path) as f:
            assumptions = json.load(f)
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=500,
                            detail=f"Cannot load cost assumptions: {exc}")

    now = datetime.utcnow()
    run_id = uuid.uuid4().hex

    # Registered components vs latest recommendations
    pairs = (
        db.query(Component, Vehicle)
        .join(Vehicle, Vehicle.id == Component.vehicle_id)
        .order_by(Vehicle.vehicle_id.asc(), Component.id.asc())
        .all()
    )
    latest_recs = _latest_recommendations(db)
    rec_by_key = {(r.vehicle_id, r.component_id): r for r in latest_recs}

    skipped = []
    recommendations = []
    for component, vehicle in pairs:
        rec = rec_by_key.get((vehicle.id, component.id))
        if rec is None:
            skipped.append({
                "vehicle_id": vehicle.id,
                "vehicle_identifier": vehicle.vehicle_id,
                "component_id": component.id,
                "component_type": component.component_type,
                "reason": "no_recommendation",
            })
            continue
        assessment = None
        if rec.assessment_id:
            from app.models.health_assessment import HealthAssessment
            assessment = db.query(HealthAssessment).filter(
                HealthAssessment.id == rec.assessment_id).first()
        if assessment is None:
            skipped.append({
                "vehicle_id": vehicle.id,
                "vehicle_identifier": vehicle.vehicle_id,
                "component_id": component.id,
                "component_type": component.component_type,
                "reason": "missing_assessment",
            })
            continue
        rec_dict = _rec_to_dict(db, rec)
        # attach high_uncertainty? rules recompute; but pass uncertainty fields
        recommendations.append(rec_dict)

    events, beyond = build_events(recommendations, assumptions, scenario, horizons)
    # attach reasoning to events
    for ev in events:
        ev["reasoning"] = build_reasoning(ev)
    for ev in beyond:
        ev["reasoning"] = build_reasoning(ev)
        ev["beyond_horizon"] = True
    all_events = events + beyond

    fleet, comparison = scenario_totals(events, horizons,
                                        float(assumptions.get("contingency_percent", 0.0)),
                                        scenario)

    # Attach horizons list to each event (already there)
    limitations = build_limitations()
    assumptions_list = build_assumptions(assumptions, scenario)

    record = CostForecast(
        run_id=run_id,
        scenario=scenario,
        horizons=_json(horizons),
        total_estimated_cost=comparison["total_estimated_cost"],
        base_estimated_cost=comparison["base_estimated_cost"],
        contingency_amount=comparison["contingency_amount"],
        budget_30_day=comparison["budget_30_day"],
        budget_60_day=comparison["budget_60_day"],
        budget_90_day=comparison["budget_90_day"],
        currency=assumptions.get("currency", "USD"),
        contingency_percent=float(assumptions.get("contingency_percent", 0.0)),
        horizon_summaries=_json(fleet),
        events=_json(all_events),
        skipped=_json(skipped),
        assumptions=_json(assumptions_list),
        limitations=_json(limitations),
        cost_assumptions=_json(assumptions),
        created_at=now,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "forecast_id": record.id,
        "run_id": run_id,
        "scenario": scenario,
        "horizons": horizons,
        "generated_at": now,
        "currency": record.currency,
        "total_estimated_cost": record.total_estimated_cost,
        "base_estimated_cost": record.base_estimated_cost,
        "contingency_amount": record.contingency_amount,
        "budget_30_day": record.budget_30_day,
        "budget_60_day": record.budget_60_day,
        "budget_90_day": record.budget_90_day,
        "horizon_summaries": fleet,
        "events": all_events,
        "skipped": skipped,
        "assumptions": assumptions_list,
        "limitations": limitations,
        "cost_assumptions": assumptions,
    }


def get_latest_forecast(db, scenario=None, horizon=None):
    query = db.query(CostForecast)
    if scenario:
        query = query.filter(CostForecast.scenario == scenario)
    latest = query.order_by(CostForecast.created_at.desc(),
                            CostForecast.id.desc()).first()
    if latest is None:
        return {"run_id": None, "forecast_id": None, "scenario": scenario,
                "horizon": horizon, "events": [], "horizon_summaries": {},
                "skipped": [], "assumptions": [], "limitations": []}
    row = _serialize(db, latest)
    if horizon is not None:
        # filter events to those included in this horizon
        row["events"] = [e for e in row["events"]
                         if (not e.get("beyond_horizon")) and
                             horizon in (e.get("horizons") or [])]
    # skipped is run-level and must always be returned from the persisted row
    row["skipped"] = _parse(latest.skipped)
    row["requested_horizon"] = horizon
    return row


def get_forecast_history(db, limit=20):
    rows = (
        db.query(CostForecast)
        .order_by(CostForecast.created_at.desc(), CostForecast.id.desc())
        .limit(limit)
        .all()
    )
    return {
        "count": len(rows),
        "runs": [
            {
                "forecast_id": r.id,
                "run_id": r.run_id,
                "scenario": r.scenario,
                "horizons": _parse(r.horizons),
                "total_estimated_cost": r.total_estimated_cost,
                "base_estimated_cost": r.base_estimated_cost,
                "contingency_amount": r.contingency_amount,
                "budget_30_day": r.budget_30_day,
                "budget_60_day": r.budget_60_day,
                "budget_90_day": r.budget_90_day,
                "currency": r.currency,
                "created_at": r.created_at,
            }
            for r in rows
        ],
    }


def get_vehicle_forecast(db, vehicle_id, scenario=None, horizon=90):
    vehicle = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if vehicle is None:
        raise HTTPException(status_code=404,
                            detail=f"Vehicle with id {vehicle_id} not found")
    latest = None
    query = db.query(CostForecast)
    if scenario:
        query = query.filter(CostForecast.scenario == scenario)
    latest = query.order_by(CostForecast.created_at.desc(),
                            CostForecast.id.desc()).first()
    if latest is None:
        raise HTTPException(status_code=404,
                            detail="No cost forecast found. Run POST /cost-forecast/run first.")
    events = [e for e in _parse(latest.events) if e.get("vehicle_id") == vehicle_id]
    if horizon is not None:
        events = [e for e in events
                  if (not e.get("beyond_horizon")) and horizon in (e.get("horizons") or [])]
    return {
        "vehicle_id": vehicle_id,
        "vehicle_identifier": vehicle.vehicle_id,
        "scenario": latest.scenario,
        "horizon": horizon,
        "events": events,
        "skipped": [],
        "generated_at": latest.created_at,
    }
