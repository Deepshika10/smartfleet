"""Vendor Optimization Agent service.

Reads the latest maintenance recommendation per component, scores eligible
vendors from a synthetic vendor database, and appends one vendor_recommendations
row per processed component.

No LLM, no external APIs, no purchasing, no writes to existing tables.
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
from app.models.vendor_recommendation import VendorRecommendation
from app.services.vendor_narrator import build_reasoning

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../")))
from ml.vendor.vendor_scoring import (  # noqa: E402
    CURRENCY, optimize_component, is_actionable_recommendation,
    WEIGHTS,
)

VENDORS_DEFAULT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../../ml/vendor/vendors.json"))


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


def _load_vendors(path=None):
    if path is None:
        path = os.getenv("VENDOR_DB_PATH", VENDORS_DEFAULT)
    with open(path) as f:
        return json.load(f)


def _latest_recommendations(db):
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


def _serialize(db, rec):
    vehicle = db.query(Vehicle).filter(Vehicle.id == rec.vehicle_id).first()
    component = db.query(Component).filter(Component.id == rec.component_id).first()
    return {
        "vendor_recommendation_id": rec.id,
        "run_id": rec.run_id,
        "vehicle_id": rec.vehicle_id,
        "vehicle_identifier": vehicle.vehicle_id if vehicle else None,
        "component_id": rec.component_id,
        "component_serial_number": component.component_serial_number if component else None,
        "component_type": rec.component_type or (component.component_type if component else None),
        "maintenance_priority": rec.maintenance_priority,
        "recommendation_id": rec.recommendation_id,
        "best_vendor": {
            "vendor_id": rec.vendor_id,
            "vendor_name": rec.vendor_name,
            "score": rec.vendor_score,
            "price": rec.price,
            "stock_quantity": rec.stock_quantity,
            "lead_time_days": rec.lead_time_days,
            "rating": rec.rating,
            "warranty_months": rec.warranty_months,
        } if rec.vendor_id else None,
        "ranked_vendors": _parse(rec.ranked_vendors),
        "score_breakdown": _parse(rec.score_breakdown) if rec.score_breakdown else None,
        "reasoning": rec.reasoning,
        "evidence": _parse(rec.evidence),
        "stale_assessment": rec.stale_assessment,
        "confidence": rec.confidence,
        "status": rec.status,
        "created_at": rec.created_at,
    }


def run_vendor_optimization(db: Session, vendors_path=None):
    now = datetime.utcnow()
    run_id = uuid.uuid4().hex
    vendor_db = _load_vendors(vendors_path)
    vendors = vendor_db.get("vendors", [])
    currency = vendor_db.get("currency", "INR")
    required_qty = int(vendor_db.get("required_quantity", 1))

    pairs = (
        db.query(Component, Vehicle)
        .join(Vehicle, Vehicle.id == Component.vehicle_id)
        .order_by(Vehicle.vehicle_id.asc(), Component.id.asc())
        .all()
    )
    rec_by_key = {(r.vehicle_id, r.component_id): r
                  for r in _latest_recommendations(db)}

    skipped = []
    vendor_issues_all = []
    records = []
    for component, vehicle in pairs:
        rec = rec_by_key.get((vehicle.id, component.id))
        if rec is None:
            skipped.append({"vehicle_id": vehicle.id,
                            "vehicle_identifier": vehicle.vehicle_id,
                            "component_id": component.id,
                            "reason": "no_recommendation"})
            continue
        actionable, skip_reason = is_actionable_recommendation({
            "priority": rec.priority,
            "status": rec.status,
            "recommended_action": rec.recommended_action,
            "predicted_rul": rec.predicted_rul,
            "failure_probability": rec.failure_probability,
        })
        if not actionable:
            skipped.append({"vehicle_id": vehicle.id,
                            "vehicle_identifier": vehicle.vehicle_id,
                            "component_id": component.id,
                            "reason": skip_reason})
            continue

        ctype = component.component_type
        vendors_for_type = [v for v in vendors if v.get("component_type") == ctype]
        ranked, issues = optimize_component(ctype, vendors_for_type, rec.priority,
                                           required_qty)
        if issues:
            vendor_issues_all.extend(
                {"vehicle_id": vehicle.id, "component_id": component.id, **i} for i in issues)
        if not ranked:
            skipped.append({"vehicle_id": vehicle.id,
                            "vehicle_identifier": vehicle.vehicle_id,
                            "component_id": component.id,
                            "reason": "no_eligible_vendor"})
            # persist a no-vendor trace row
            reasoning = (
                f"No eligible vendor found for {ctype} on {vehicle.vehicle_id}. "
                "Verify vendor data and stock availability."
            )
            rec_row = VendorRecommendation(
                run_id=run_id, vehicle_id=vehicle.id, component_id=component.id,
                recommendation_id=rec.id, component_type=ctype,
                maintenance_priority=rec.priority, vendor_id=None, vendor_name=None,
                vendor_score=None, rank_position=None, price=None,
                stock_quantity=None, lead_time_days=None, rating=None,
                warranty_months=None, score_breakdown=None, ranked_vendors=None,
                reasoning=reasoning, evidence=_json([]),
                stale_assessment=bool(rec.stale_assessment),
                confidence=rec.confidence, status="NO_VENDOR",
                created_at=now,
            )
            db.add(rec_row)
            records.append(rec_row)
            continue

        best = ranked[0]
        breakdown = best["score_breakdown"]
        weights = breakdown["weights"]
        evidence = [
            f"priority={rec.priority}",
            f"urgency_weights={weights}",
            f"best_vendor={best['vendor_name']} score={best['score']}",
            f"price={best['price']} stock={best['stock_quantity']} "
            f"lead={best['lead_time_days']}d rating={best['rating']} "
            f"warranty={best['warranty_months']}mo",
        ]
        if rec.stale_assessment:
            evidence.append("stale assessment: verify before acting")
        reasoning = build_reasoning(
            vehicle_identifier=vehicle.vehicle_id,
            component_type=ctype,
            priority=rec.priority,
            best=best,
            ranked=ranked,
            stale=rec.stale_assessment,
        )
        rec_row = VendorRecommendation(
            run_id=run_id, vehicle_id=vehicle.id, component_id=component.id,
            recommendation_id=rec.id, component_type=ctype,
            maintenance_priority=rec.priority, vendor_id=best["vendor_id"],
            vendor_name=best["vendor_name"], vendor_score=best["score"],
            rank_position=1, price=best["price"],
            stock_quantity=best["stock_quantity"],
            lead_time_days=best["lead_time_days"], rating=best["rating"],
            warranty_months=best["warranty_months"],
            score_breakdown=_json(breakdown),
            ranked_vendors=_json(ranked),
            reasoning=reasoning, evidence=_json(evidence),
            stale_assessment=bool(rec.stale_assessment),
            confidence=rec.confidence, status="RECOMMENDED",
            created_at=now,
        )
        db.add(rec_row)
        records.append((rec_row, ranked))

    if records:
        db.commit()
        for item in records:
            rec_row = item[0] if isinstance(item, tuple) else item
            db.refresh(rec_row)

    # Build response recommendations (one per component, with full ranked list)
    recommendations = []
    # Re-query persisted rows for this run to serialize uniformly
    rows = (
        db.query(VendorRecommendation)
        .filter(VendorRecommendation.run_id == run_id)
        .order_by(VendorRecommendation.id.asc())
        .all()
    )
    for row in rows:
        recommendations.append(_serialize(db, row))

    # Sort recommendations by priority then score desc
    prio_order = {"URGENT": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "MONITOR": 4}
    recommendations.sort(key=lambda r: (
        prio_order.get((r["maintenance_priority"] or "").upper(), 9),
        -(r["best_vendor"]["score"] if r["best_vendor"] else 0.0),
    ))

    summary = {
        "components_processed": len(pairs),
        "vendors_recommended": sum(1 for r in recommendations if r["best_vendor"]),
        "no_eligible_vendor": sum(1 for r in recommendations if r["best_vendor"] is None),
        "skipped": len(skipped),
        "vendor_issues": len(vendor_issues_all),
        "currency": currency,
    }

    return {
        "run_id": run_id,
        "generated_at": now,
        "currency": currency,
        "summary": summary,
        "recommendations": recommendations,
        "skipped": skipped,
        "vendor_issues": vendor_issues_all,
    }


def get_latest_vendor_schedule(db: Session):
    latest = (
        db.query(VendorRecommendation)
        .order_by(VendorRecommendation.created_at.desc(),
                  VendorRecommendation.id.desc())
        .first()
    )
    if latest is None:
        return {"run_id": None, "generated_at": None, "summary": {},
                "recommendations": [], "skipped": [], "vendor_issues": []}
    rows = (
        db.query(VendorRecommendation)
        .filter(VendorRecommendation.run_id == latest.run_id)
        .order_by(VendorRecommendation.id.asc())
        .all()
    )
    return {
        "run_id": latest.run_id,
        "generated_at": rows[0].created_at,
        "currency": "INR",
        "summary": {
            "components_processed": len(rows),
            "vendors_recommended": sum(1 for r in rows if r.vendor_id),
            "no_eligible_vendor": sum(1 for r in rows if not r.vendor_id),
        },
        "recommendations": [_serialize(db, r) for r in rows],
        "skipped": [],
        "vendor_issues": [],
    }


def get_pair_vendor_recommendations(db: Session, vehicle_id: int, component_id: int,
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
        db.query(VendorRecommendation)
        .filter(VendorRecommendation.vehicle_id == vehicle_id,
                VendorRecommendation.component_id == component_id)
        .order_by(VendorRecommendation.created_at.desc(),
                  VendorRecommendation.id.desc())
    )
    rows = query.all() if history else query.limit(1).all()
    if not rows:
        raise HTTPException(
            status_code=404,
            detail="No vendor recommendation found for this vehicle/component. "
                   "Run POST /vendor-optimization/run first.",
        )
    return {
        "vehicle_id": vehicle_id,
        "component_id": component_id,
        "history": history,
        "recommendations": [_serialize(db, r) for r in rows],
    }


def get_vendor_history(db: Session, limit: int = 20):
    rows = (
        db.query(VendorRecommendation)
        .order_by(VendorRecommendation.created_at.desc(),
                  VendorRecommendation.id.desc())
        .limit(limit)
        .all()
    )
    # collapse to run-level summaries
    runs = {}
    for r in rows:
        runs.setdefault(r.run_id, []).append(r)
    out = []
    for run_id, recs in runs.items():
        out.append({
            "run_id": run_id,
            "generated_at": recs[0].created_at,
            "components": len(recs),
            "vendors_recommended": sum(1 for r in recs if r.vendor_id),
        })
    return {"count": len(out), "runs": out}
