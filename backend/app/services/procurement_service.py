"""Procurement Agent service.

Converts eligible maintenance + vendor recommendations into append-only
procurement requests (simulated, no purchasing). No LLM, no external APIs.
"""

import json
import os
import sys
import uuid
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.vehicle import Vehicle
from app.models.component import Component
from app.models.maintenance_recommendation import MaintenanceRecommendation
from app.models.vendor_recommendation import VendorRecommendation
from app.models.procurement_request import ProcurementRequest, ProcurementAuditEvent
from app.services.procurement_narrator import build_reasoning, build_disclaimer

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../")))
from ml.procurement.procurement_rules import (  # noqa: E402
    is_actionable_maintenance, is_active, make_request_id,
    transition_allowed, validate_procurement_inputs, vendor_matches_recommendation,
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
    import os as _os
    path = path or _os.getenv("VENDOR_DB_PATH", VENDORS_DEFAULT)
    with open(path) as f:
        return json.load(f)


def _find_vendor(vendors, vendor_id):
    for v in vendors or []:
        if v.get("vendor_id") == vendor_id:
            return v
    return None


def _latest_maintenance_recs(db):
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


def _latest_vendor_recs(db):
    rows = (
        db.query(VendorRecommendation)
        .order_by(VendorRecommendation.created_at.desc(),
                  VendorRecommendation.id.desc())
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
    audit = (
        db.query(ProcurementAuditEvent)
        .filter(ProcurementAuditEvent.procurement_request_id == rec.id)
        .order_by(ProcurementAuditEvent.created_at.asc(),
                  ProcurementAuditEvent.id.asc())
        .all()
    )
    return {
        "procurement_request_id": rec.id,
        "request_id": rec.request_id,
        "run_id": rec.run_id,
        "vehicle_id": rec.vehicle_id,
        "vehicle_identifier": vehicle.vehicle_id if vehicle else None,
        "component_id": rec.component_id,
        "component_serial_number": component.component_serial_number if component else None,
        "component_type": rec.component_type or (component.component_type if component else None),
        "maintenance_recommendation_id": rec.maintenance_recommendation_id,
        "vendor_recommendation_id": rec.vendor_recommendation_id,
        "maintenance_priority": rec.maintenance_priority,
        "quantity": rec.quantity,
        "unit_price": rec.unit_price,
        "total_estimated_cost": rec.total_estimated_cost,
        "currency": rec.currency,
        "estimated_delivery_days": rec.estimated_delivery_days,
        "selected_vendor_id": rec.selected_vendor_id,
        "selected_vendor_name": rec.selected_vendor_name,
        "justification": rec.justification,
        "reasoning": rec.reasoning,
        "evidence": _parse(rec.evidence),
        "stale_assessment": rec.stale_assessment,
        "stale_vendor_recommendation": rec.stale_vendor_recommendation,
        "confidence": rec.confidence,
        "status": rec.status,
        "status_updated_at": rec.status_updated_at,
        "approval_reason": rec.approval_reason,
        "approved_by": rec.approved_by,
        "approved_at": rec.approved_at,
        "rejection_reason": rec.rejection_reason,
        "cancelled_reason": rec.cancelled_reason,
        "created_at": rec.created_at,
        "audit_events": [
            {"id": e.id, "event_type": e.event_type, "old_status": e.old_status,
             "new_status": e.new_status, "reason": e.reason, "actor": e.actor,
             "created_at": e.created_at}
            for e in audit
        ],
    }


def run_procurement(db: Session, vendors_path=None):
    now = datetime.utcnow()
    run_id = uuid.uuid4().hex
    vendor_db = _load_vendors(vendors_path)
    vendors = vendor_db.get("vendors", [])
    currency = vendor_db.get("currency", "INR")

    pairs = (
        db.query(Component, Vehicle)
        .join(Vehicle, Vehicle.id == Component.vehicle_id)
        .order_by(Vehicle.vehicle_id.asc(), Component.id.asc())
        .all()
    )
    maint_by_key = {(r.vehicle_id, r.component_id): r for r in _latest_maintenance_recs(db)}
    vendor_by_key = {(r.vehicle_id, r.component_id): r for r in _latest_vendor_recs(db)}

    skipped = []
    created = []

    for component, vehicle in pairs:
        maint_rec = maint_by_key.get((vehicle.id, component.id))
        if maint_rec is None:
            skipped.append({"vehicle_id": vehicle.id, "vehicle_identifier": vehicle.vehicle_id,
                            "component_id": component.id, "reason": "no_maintenance_recommendation"})
            continue

        maint_dict = {
            "id": maint_rec.id, "vehicle_id": maint_rec.vehicle_id,
            "component_id": maint_rec.component_id, "priority": maint_rec.priority,
            "status": maint_rec.status,
            "recommended_action": maint_rec.recommended_action,
            "predicted_rul": maint_rec.predicted_rul,
            "failure_probability": maint_rec.failure_probability,
        }
        actionable, skip_reason = is_actionable_maintenance(maint_dict)
        if not actionable:
            skipped.append({"vehicle_id": vehicle.id, "vehicle_identifier": vehicle.vehicle_id,
                            "component_id": component.id, "reason": skip_reason})
            continue

        vendor_rec = vendor_by_key.get((vehicle.id, component.id))
        if vendor_rec is None:
            skipped.append({"vehicle_id": vehicle.id, "vehicle_identifier": vehicle.vehicle_id,
                            "component_id": component.id, "reason": "no_vendor_recommendation"})
            continue
        if not vendor_matches_recommendation(
                {"recommendation_id": vendor_rec.recommendation_id,
                 "vehicle_id": vendor_rec.vehicle_id,
                 "component_id": vendor_rec.component_id},
                {"id": maint_rec.id, "vehicle_id": maint_rec.vehicle_id,
                 "component_id": maint_rec.component_id}):
            skipped.append({"vehicle_id": vehicle.id, "vehicle_identifier": vehicle.vehicle_id,
                            "component_id": component.id, "reason": "vendor_recommendation_mismatch"})
            continue
        if vendor_rec.vendor_id is None:
            skipped.append({"vehicle_id": vehicle.id, "vehicle_identifier": vehicle.vehicle_id,
                            "component_id": component.id, "reason": "no_eligible_vendor"})
            continue

        vendor_data = _find_vendor(vendors, vendor_rec.vendor_id)
        if vendor_data is None or vendor_data.get("active") is not True:
            skipped.append({"vehicle_id": vehicle.id, "vehicle_identifier": vehicle.vehicle_id,
                            "component_id": component.id, "reason": "vendor_inactive"})
            continue
        try:
            stock = int(vendor_data.get("stock_quantity"))
        except (TypeError, ValueError):
            stock = 0
        if stock < 1:
            skipped.append({"vehicle_id": vehicle.id, "vehicle_identifier": vehicle.vehicle_id,
                            "component_id": component.id, "reason": "insufficient_stock"})
            continue

        quantity = 1
        unit_price = float(vendor_rec.price) if vendor_rec.price is not None else None
        delivery = vendor_rec.lead_time_days
        if delivery is None:
            try:
                delivery = int(vendor_data.get("lead_time_days"))
            except (TypeError, ValueError):
                delivery = 0
        currency_val = currency or "INR"

        valid, reasons = validate_procurement_inputs(
            quantity=quantity, unit_price=unit_price, currency=currency_val,
            estimated_delivery_days=delivery, vendor_active=True,
            stock_quantity=stock, required_quantity=1)
        if not valid:
            skipped.append({"vehicle_id": vehicle.id, "vehicle_identifier": vehicle.vehicle_id,
                            "component_id": component.id,
                            "reason": "invalid_procurement_data:" + ",".join(reasons)})
            continue

        # duplicate active request check
        existing = (
            db.query(ProcurementRequest)
            .filter(ProcurementRequest.maintenance_recommendation_id == maint_rec.id,
                    ProcurementRequest.status.in_(("PENDING_APPROVAL", "APPROVED")))
            .first()
        )
        if existing is not None:
            skipped.append({"vehicle_id": vehicle.id, "vehicle_identifier": vehicle.vehicle_id,
                            "component_id": component.id, "reason": "duplicate_active_request"})
            continue

        stale_assessment = bool(maint_rec.stale_assessment)
        stale_vendor = bool(vendor_rec.stale_assessment)
        discrepancy = []
        if vendor_data.get("price") is not None and vendor_rec.price is not None and \
                float(vendor_data.get("price")) != float(vendor_rec.price):
            discrepancy.append("price_changed_since_vendor_recommendation")
        if vendor_data.get("stock_quantity") is not None and vendor_rec.stock_quantity is not None and \
                int(vendor_data.get("stock_quantity")) != int(vendor_rec.stock_quantity):
            discrepancy.append("stock_changed_since_vendor_recommendation")

        evidence = [
            f"maintenance_priority={maint_rec.priority}",
            f"health_status={maint_rec.health_status}",
            f"predicted_rul_days={maint_rec.predicted_rul}",
            f"failure_probability={maint_rec.failure_probability}",
            f"vendor={vendor_rec.vendor_name} score={vendor_rec.vendor_score}",
            f"price_snapshot={unit_price} stock_now={stock} lead={delivery}",
        ]
        if stale_assessment:
            evidence.append("stale_assessment: refresh health assessment")
        if stale_vendor:
            evidence.append("stale_vendor_recommendation: refresh vendor optimization")
        for d in discrepancy:
            evidence.append(f"vendor_data_discrepancy:{d}")

        justification = (
            f"Procurement required for {component.component_type} on "
            f"{vehicle.vehicle_id}: maintenance priority {maint_rec.priority}, "
            f"health {maint_rec.health_status}, RUL "
            f"{maint_rec.predicted_rul if maint_rec.predicted_rul is not None else 'unknown'} days, "
            f"failure probability "
            f"{maint_rec.failure_probability if maint_rec.failure_probability is not None else 'unknown'}. "
            f"Selected vendor {vendor_rec.vendor_name} (score {vendor_rec.vendor_score})."
        )
        reasoning = build_reasoning(
            request_id=None, vehicle_identifier=vehicle.vehicle_id,
            component_type=component.component_type, priority=maint_rec.priority,
            vendor_name=vendor_rec.vendor_name, quantity=quantity,
            unit_price=unit_price, total=unit_price * quantity,
            currency=currency_val, delivery=delivery,
            stale_assessment=stale_assessment, stale_vendor=stale_vendor,
            discrepancy=discrepancy,
        )

        request_id = make_request_id()
        total = round(unit_price * quantity, 2)

        audit_event = None
        try:
            with db.begin_nested():
                # re-check duplicate inside the savepoint
                existing = (
                    db.query(ProcurementRequest)
                    .filter(ProcurementRequest.maintenance_recommendation_id == maint_rec.id,
                            ProcurementRequest.status.in_(("PENDING_APPROVAL", "APPROVED")))
                    .first()
                )
                if existing is not None:
                    raise IntegrityError("duplicate", None, None)
                req = ProcurementRequest(
                    request_id=request_id, run_id=run_id,
                    vehicle_id=vehicle.id, component_id=component.id,
                    maintenance_recommendation_id=maint_rec.id,
                    vendor_recommendation_id=vendor_rec.id,
                    component_type=component.component_type,
                    maintenance_priority=maint_rec.priority,
                    quantity=quantity, unit_price=unit_price,
                    total_estimated_cost=total, currency=currency_val,
                    estimated_delivery_days=delivery,
                    selected_vendor_id=vendor_rec.vendor_id,
                    selected_vendor_name=vendor_rec.vendor_name,
                    justification=justification, reasoning=reasoning,
                    evidence=_json(evidence),
                    stale_assessment=stale_assessment,
                    stale_vendor_recommendation=stale_vendor,
                    confidence=maint_rec.confidence,
                    status="PENDING_APPROVAL",
                    status_updated_at=None, created_at=now,
                )
                db.add(req)
                db.flush()
                audit_event = ProcurementAuditEvent(
                    procurement_request_id=req.id, event_type="CREATED",
                    old_status=None, new_status="PENDING_APPROVAL",
                    reason="Procurement request generated from maintenance and vendor recommendations.",
                    actor="procurement-agent", created_at=now,
                )
                db.add(audit_event)
                db.flush()
        except IntegrityError:
            db.rollback()
            skipped.append({"vehicle_id": vehicle.id, "vehicle_identifier": vehicle.vehicle_id,
                            "component_id": component.id, "reason": "duplicate_active_request"})
            continue

        created.append(req)

    if created:
        db.commit()
        for req in created:
            db.refresh(req)

    serialized = []
    for req in created:
        serialized.append(_serialize(db, req))

    summary = {
        "components_processed": len(pairs),
        "requests_created": len(created),
        "skipped": len(skipped),
        "currency": currency,
    }

    return {
        "run_id": run_id,
        "generated_at": now,
        "currency": currency,
        "summary": summary,
        "requests": serialized,
        "skipped": skipped,
    }


def get_latest_procurement_run(db: Session):
    latest = (
        db.query(ProcurementRequest)
        .order_by(ProcurementRequest.created_at.desc(),
                  ProcurementRequest.id.desc())
        .first()
    )
    if latest is None:
        return {"run_id": None, "generated_at": None, "summary": {},
                "requests": [], "skipped": []}
    rows = (
        db.query(ProcurementRequest)
        .filter(ProcurementRequest.run_id == latest.run_id)
        .order_by(ProcurementRequest.id.asc())
        .all()
    )
    return {
        "run_id": latest.run_id,
        "generated_at": rows[0].created_at,
        "currency": rows[0].currency if rows else "INR",
        "summary": {"requests": len(rows)},
        "requests": [_serialize(db, r) for r in rows],
        "skipped": [],
    }


def get_procurement_request(db: Session, request_id: str):
    row = db.query(ProcurementRequest).filter(
        ProcurementRequest.request_id == request_id).first()
    if row is None:
        raise HTTPException(status_code=404,
                            detail=f"Procurement request '{request_id}' not found")
    return _serialize(db, row)


def list_procurement_requests(db: Session, vehicle_id=None, component_id=None,
                             status=None, limit=50):
    query = db.query(ProcurementRequest)
    if vehicle_id is not None:
        query = query.filter(ProcurementRequest.vehicle_id == vehicle_id)
    if component_id is not None:
        query = query.filter(ProcurementRequest.component_id == component_id)
    if status:
        query = query.filter(ProcurementRequest.status == status.strip().upper())
    rows = query.order_by(ProcurementRequest.created_at.desc(),
                          ProcurementRequest.id.desc()).limit(limit).all()
    return {"count": len(rows),
            "requests": [_serialize(db, r) for r in rows]}


def _transition(db, request_id, new_status, reason, actor=None,
                extra_fields=None):
    if not reason or not str(reason).strip():
        raise HTTPException(status_code=422, detail="reason is required")
    row = (
        db.query(ProcurementRequest)
        .filter(ProcurementRequest.request_id == request_id)
        .with_for_update()
        .first()
    )
    if row is None:
        db.rollback()
        raise HTTPException(status_code=404,
                            detail=f"Procurement request '{request_id}' not found")
    from ml.procurement.procurement_rules import transition_allowed
    if not transition_allowed(row.status, new_status):
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=f"Invalid transition {row.status} -> {new_status}",
        )
    expected = row.status
    values = {"status": new_status, "status_updated_at": datetime.utcnow()}
    if extra_fields:
        values.update(extra_fields)
    updated = (
        db.query(ProcurementRequest)
        .filter(ProcurementRequest.id == row.id,
                ProcurementRequest.status == expected)
        .update(values, synchronize_session=False)
    )
    if updated != 1:
        db.rollback()
        raise HTTPException(status_code=409,
                            detail="Concurrent update detected; retry")
    db.add(ProcurementAuditEvent(
        procurement_request_id=row.id, event_type=new_status,
        old_status=expected, new_status=new_status,
        reason=reason, actor=actor or "human", created_at=datetime.utcnow(),
    ))
    db.commit()
    db.refresh(row)
    return _serialize(db, row)


def approve_request(db, request_id, reason, approved_by=None):
    return _transition(
        db, request_id, "APPROVED", reason, actor=approved_by or "human",
        extra_fields={"approval_reason": reason, "approved_by": approved_by,
                      "approved_at": datetime.utcnow()},
    )


def reject_request(db, request_id, reason):
    return _transition(db, request_id, "REJECTED", reason, actor="human",
                       extra_fields={"rejection_reason": reason})


def cancel_request(db, request_id, reason):
    return _transition(db, request_id, "CANCELLED", reason, actor="human",
                       extra_fields={"cancelled_reason": reason})


def get_request_history(db, request_id):
    row = db.query(ProcurementRequest).filter(
        ProcurementRequest.request_id == request_id).first()
    if row is None:
        raise HTTPException(status_code=404,
                            detail=f"Procurement request '{request_id}' not found")
    events = (
        db.query(ProcurementAuditEvent)
        .filter(ProcurementAuditEvent.procurement_request_id == row.id)
        .order_by(ProcurementAuditEvent.created_at.asc(),
                  ProcurementAuditEvent.id.asc())
        .all()
    )
    return {
        "request_id": request_id,
        "events": [
            {"id": e.id, "event_type": e.event_type, "old_status": e.old_status,
             "new_status": e.new_status, "reason": e.reason, "actor": e.actor,
             "created_at": e.created_at}
            for e in events
        ],
    }
