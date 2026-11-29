"""Notification Agent service.

Centralizes important SmartFleet events into persisted notifications.
Deterministic, additive, no external integrations, no LLM.
"""

import json
import os
import sys
import uuid
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.vehicle import Vehicle
from app.models.component import Component
from app.models.sensor_reading import SensorReading
from app.models.health_assessment import HealthAssessment
from app.models.maintenance_recommendation import MaintenanceRecommendation
from app.models.vendor_recommendation import VendorRecommendation
from app.models.procurement_request import ProcurementRequest
from app.models.cost_forecast import CostForecast
from app.models.notification import Notification, NotificationRun

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../")))
from ml.notifications.notification_rules import (  # noqa: E402
    INSUFFICIENT_READINGS_THRESHOLD,
    STALE_ASSESSMENT_SECONDS,
    STALE_TELEMETRY_SECONDS,
    VERY_STALE_TELEMETRY_SECONDS,
    COST_INCREASE_PERCENT,
    base_key,
    cost_severity,
    data_severity,
    health_severity,
    higher_severity,
    is_terminal,
    maintenance_severity,
    procurement_severity,
    severity_rank,
    transition_allowed,
    vendor_severity,
)
from ml.vendor.vendor_scoring import CURRENCY as VENDOR_CURRENCY  # noqa: E402

ACTIVE_STATES = ("UNREAD", "READ", "ACKNOWLEDGED")
TERMINAL_STATE = "RESOLVED"

COST_THRESHOLD_DEFAULT = 100000.0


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


def _latest(db, model, vehicle_id, component_id):
    return (
        db.query(model)
        .filter(model.vehicle_id == vehicle_id, model.component_id == component_id)
        .order_by(model.created_at.desc(), model.id.desc())
        .first()
    )


def _second_latest(db, model, vehicle_id, component_id):
    rows = (
        db.query(model)
        .filter(model.vehicle_id == vehicle_id, model.component_id == component_id)
        .order_by(model.created_at.desc(), model.id.desc())
        .limit(2)
        .all()
    )
    return rows[1] if len(rows) > 1 else None


def _reading_count(db, vehicle_id, component_id):
    return (
        db.query(SensorReading)
        .filter(SensorReading.vehicle_id == vehicle_id,
                SensorReading.component_id == component_id)
        .count()
    )


def _latest_reading(db, vehicle_id, component_id):
    return (
        db.query(SensorReading)
        .filter(SensorReading.vehicle_id == vehicle_id,
                SensorReading.component_id == component_id)
        .order_by(SensorReading.timestamp.desc(), SensorReading.id.desc())
        .first()
    )


def _assess_stale(assessment, latest_reading, now):
    if assessment is None or assessment.created_at is None:
        return False
    age = (now - assessment.created_at).total_seconds()
    if age > STALE_ASSESSMENT_SECONDS:
        return True
    if latest_reading is not None and latest_reading.timestamp is not None:
        newer = (latest_reading.timestamp - assessment.created_at).total_seconds()
        if newer > 120:
            return True
    return False


def _make_candidate(category, vehicle_id, component_id, event_code, severity,
                    title, message, details, related_entity_type,
                    related_entity_id, source_module, metadata=None):
    return {
        "category": category,
        "vehicle_id": vehicle_id,
        "component_id": component_id,
        "event_code": event_code,
        "base_key": base_key(category, vehicle_id, component_id, event_code),
        "severity": severity,
        "title": title,
        "message": message,
        "details": details or {},
        "related_entity_type": related_entity_type,
        "related_entity_id": related_entity_id,
        "source_module": source_module,
        "metadata": metadata or {},
    }


def _persist_candidate(db, cand, run_id, now):
    """Return ('created'|'duplicate'|'escalated', notification or None)."""
    active = db.query(Notification).filter(
        Notification.dedup_key == cand["base_key"],
        Notification.status.in_(ACTIVE_STATES),
    ).all()
    if active:
        top = max(active, key=lambda n: severity_rank(n.severity))
        if severity_rank(cand["severity"]) > severity_rank(top.severity):
            for n in active:
                n.status = "RESOLVED"
                n.resolved_at = now
                n.resolution_reason = "severity_escalated"
            # fall through to insert
        else:
            # update occurrence
            top.occurrence_count = (top.occurrence_count or 1) + 1
            top.last_seen = now
            top.details = _json(cand["details"])
            top.message = cand["message"]
            top.title = cand["title"]
            top.severity = top.severity  # keep existing (no downgrade)
            return "duplicate", top
    # insert
    notif = Notification(
        notification_id="NTF-" + uuid.uuid4().hex[:12].upper(),
        run_id=run_id,
        vehicle_id=cand["vehicle_id"],
        component_id=cand["component_id"],
        related_entity_type=cand["related_entity_type"],
        related_entity_id=str(cand["related_entity_id"]) if cand["related_entity_id"] is not None else None,
        category=cand["category"],
        severity=cand["severity"],
        title=cand["title"],
        message=cand["message"],
        details=_json(cand["details"]),
        source_module=cand["source_module"],
        dedup_key=cand["base_key"],
        status="UNREAD",
        occurrence_count=1,
        last_seen=now,
        notification_metadata=_json(cand["metadata"]),
        created_at=now,
    )
    try:
        with db.begin_nested():
            db.add(notif)
            db.flush()
    except IntegrityError:
        db.rollback()
        # concurrent insert won; update existing
        existing = db.query(Notification).filter(
            Notification.dedup_key == cand["base_key"],
            Notification.status.in_(ACTIVE_STATES),
        ).first()
        if existing is not None:
            existing.occurrence_count = (existing.occurrence_count or 1) + 1
            existing.last_seen = now
            existing.details = _json(cand["details"])
            existing.message = cand["message"]
            existing.title = cand["title"]
            return "duplicate", existing
        return "duplicate", None
    return "created", notif


def _resolve_stale_active(db, category, vehicle_id, component_id, generated_keys,
                          now, evaluated):
    """Resolve active notifications in scope whose base key wasn't generated."""
    if not evaluated:
        return 0
    q = db.query(Notification).filter(
        Notification.category == category,
        Notification.status.in_(ACTIVE_STATES),
    )
    if vehicle_id is None:
        q = q.filter(Notification.vehicle_id.is_(None))
    else:
        q = q.filter(Notification.vehicle_id == vehicle_id)
    if component_id is None:
        q = q.filter(Notification.component_id.is_(None))
    else:
        q = q.filter(Notification.component_id == component_id)
    count = 0
    for n in q.all():
        if n.dedup_key not in generated_keys:
            n.status = "RESOLVED"
            n.resolved_at = now
            n.resolution_reason = "condition_cleared"
            count += 1
    return count


def run_notification_processing(db, vehicle_id=None, component_id=None):
    now = datetime.utcnow()
    run_id = uuid.uuid4().hex
    run = NotificationRun(
        run_id=run_id, started_at=now,
        filter_vehicle_id=vehicle_id, filter_component_id=component_id,
        sources_evaluated=_json([]), notifications_created=0,
        duplicates_skipped=0, notifications_resolved=0, errors=_json([]),
        status="RUNNING", created_at=now,
    )
    db.add(run)
    db.flush()

    # scope: list of (vehicle, component)
    if vehicle_id is not None and component_id is not None:
        pairs = []
        comp = db.query(Component).filter(Component.id == component_id).first()
        veh = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
        if comp is not None and veh is not None and comp.vehicle_id == vehicle_id:
            pairs.append((comp, veh))
    elif vehicle_id is not None:
        veh = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
        if veh is not None:
            comps = db.query(Component).filter(Component.vehicle_id == vehicle_id).all()
            pairs = [(c, veh) for c in comps]
    else:
        pairs = (
            db.query(Component, Vehicle)
            .join(Vehicle, Vehicle.id == Component.vehicle_id)
            .order_by(Vehicle.vehicle_id.asc(), Component.id.asc())
            .all()
        )

    created = 0
    duplicates = 0
    resolved = 0
    errors = []
    sources_evaluated = {
        "health": False, "maintenance": False, "vendor": False,
        "procurement": False, "cost": False, "data": False,
    }
    # generated base keys per (category, vehicle_id, component_id)
    generated = {}
    # evaluated scopes per category
    evaluated_scopes = {c: set() for c in
                        ("HEALTH", "MAINTENANCE", "VENDOR", "PROCUREMENT", "DATA")}

    def reg(scope, base):
        generated.setdefault(scope, set()).add(base)

    # Cost: fleet-level, evaluated once
    cost_evaluated = False
    try:
        latest_cost = db.query(CostForecast).order_by(
            CostForecast.created_at.desc(), CostForecast.id.desc()).first()
        prev_cost = None
        if latest_cost is not None:
            prev_cost = db.query(CostForecast).filter(
                CostForecast.scenario == latest_cost.scenario,
                CostForecast.created_at < latest_cost.created_at,
            ).order_by(CostForecast.created_at.desc(), CostForecast.id.desc()).first()
        # generate candidate if significant
        if latest_cost is not None:
            total = float(latest_cost.total_estimated_cost or 0.0)
            increase = None
            if prev_cost is not None and prev_cost.total_estimated_cost:
                try:
                    increase = (total - float(prev_cost.total_estimated_cost)) / float(prev_cost.total_estimated_cost)
                except (TypeError, ValueError, ZeroDivisionError):
                    increase = None
            sev = cost_severity(increase, total, COST_THRESHOLD_DEFAULT)
            if sev in ("MEDIUM", "HIGH", "CRITICAL"):
                scope = (None, None)
                code = "cost_alert"
                if increase is not None and increase >= COST_INCREASE_PERCENT:
                    code = "cost_increase"
                elif total >= COST_THRESHOLD_DEFAULT:
                    code = "high_cost_forecast"
                bk = base_key("COST", None, None, code)
                cand = _make_candidate(
                    category="COST", vehicle_id=None, component_id=None,
                    event_code=code, severity=sev,
                    title="Maintenance cost forecast alert",
                    message=(f"Predicted maintenance cost {total:.2f} "
                             f"({latest_cost.scenario}, 90-day budget "
                             f"{latest_cost.budget_90_day})."),
                    details={"total": total, "increase_percent": increase,
                             "threshold": COST_THRESHOLD_DEFAULT,
                             "scenario": latest_cost.scenario},
                    related_entity_type="cost_forecast",
                    related_entity_id=latest_cost.run_id,
                    source_module="cost_forecasting",
                )
                status, notif = _persist_candidate(db, cand, run_id, now)
                if status == "created":
                    created += 1
                else:
                    duplicates += 1
                reg((None, None, "COST"), bk)
        cost_evaluated = True
    except Exception as exc:  # noqa: BLE001
        errors.append(f"cost: {type(exc).__name__}: {exc}")
        cost_evaluated = False
    sources_evaluated["cost"] = cost_evaluated

    # Component-level sources
    for component, vehicle in pairs:
        vid, cid = vehicle.id, component.id
        scope = (vid, cid)

        # HEALTH
        health_evaluated = False
        try:
            assessment = _latest(db, HealthAssessment, vid, cid)
            latest_reading = _latest_reading(db, vid, cid)
            if assessment is not None:
                high_unc = False
                try:
                    unc = float(assessment.uncertainty) if assessment.uncertainty is not None else None
                    rul = float(assessment.predicted_rul) if assessment.predicted_rul is not None else None
                    lower = float(assessment.lower_bound) if assessment.lower_bound is not None else None
                    upper = float(assessment.upper_bound) if assessment.upper_bound is not None else None
                    if unc is not None and rul is not None and rul > 0:
                        width = (upper - lower) if (upper is not None and lower is not None) else None
                        if unc > 0.5 * rul or (width is not None and width > rul):
                            high_unc = True
                except (TypeError, ValueError):
                    high_unc = False
                gaps = _parse(assessment.data_gaps)
                conflicts = _parse(assessment.conflict_flags)
                sensor_esc = any(str(c).startswith("sensor_escalation") for c in conflicts)
                sev = health_severity(assessment.health_status,
                                      assessment.failure_probability,
                                      high_uncertainty=high_unc,
                                      has_gaps=bool(gaps), sensor_escalation=sensor_esc)
                if sev in ("CRITICAL", "HIGH", "MEDIUM"):
                    cand = _make_candidate(
                        category="HEALTH", vehicle_id=vid, component_id=cid,
                        event_code="health_risk", severity=sev,
                        title=f"Health risk: {component.component_type} on {vehicle.vehicle_id}",
                        message=(f"Health status {assessment.health_status}, "
                                 f"failure probability "
                                 f"{assessment.failure_probability}, "
                                 f"RUL {assessment.predicted_rul} days."),
                        details={"health_status": assessment.health_status,
                                 "failure_probability": assessment.failure_probability,
                                 "predicted_rul": assessment.predicted_rul,
                                 "confidence": assessment.confidence,
                                 "conflicts": conflicts, "data_gaps": gaps},
                        related_entity_type="health_assessment",
                        related_entity_id=assessment.id,
                        source_module="health_assessment",
                    )
                    st, _ = _persist_candidate(db, cand, run_id, now)
                    if st == "created":
                        created += 1
                    else:
                        duplicates += 1
                    reg((vid, cid, "HEALTH"), cand["base_key"])
                # stale assessment (data category)
                stale = _assess_stale(assessment, latest_reading, now)
                if stale:
                    sev = "MEDIUM"
                    cand = _make_candidate(
                        category="DATA", vehicle_id=vid, component_id=cid,
                        event_code="stale_assessment", severity=sev,
                        title=f"Stale health assessment: {component.component_type}",
                        message="Health assessment is stale; refresh before acting.",
                        details={"assessment_id": assessment.id,
                                 "created_at": assessment.created_at.isoformat() if assessment.created_at else None},
                        related_entity_type="health_assessment",
                        related_entity_id=assessment.id,
                        source_module="health_assessment",
                    )
                    st, _ = _persist_candidate(db, cand, run_id, now)
                    if st == "created":
                        created += 1
                    else:
                        duplicates += 1
                    reg((vid, cid, "DATA"), cand["base_key"])
                if gaps:
                    cand = _make_candidate(
                        category="DATA", vehicle_id=vid, component_id=cid,
                        event_code="assessment_data_gaps", severity="MEDIUM",
                        title=f"Assessment data gaps: {component.component_type}",
                        message="Health assessment has missing inputs.",
                        details={"data_gaps": gaps},
                        related_entity_type="health_assessment",
                        related_entity_id=assessment.id,
                        source_module="health_assessment",
                    )
                    st, _ = _persist_candidate(db, cand, run_id, now)
                    if st == "created":
                        created += 1
                    else:
                        duplicates += 1
                    reg((vid, cid, "DATA"), cand["base_key"])
            else:
                # no assessment -> data alert
                cand = _make_candidate(
                    category="DATA", vehicle_id=vid, component_id=cid,
                    event_code="no_health_assessment", severity="HIGH",
                    title=f"No health assessment: {component.component_type}",
                    message="No health assessment exists for this component.",
                    details={},
                    related_entity_type="component",
                    related_entity_id=component.id,
                    source_module="health_assessment",
                )
                st, _ = _persist_candidate(db, cand, run_id, now)
                if st == "created":
                    created += 1
                else:
                    duplicates += 1
                reg((vid, cid, "DATA"), cand["base_key"])
            health_evaluated = True
        except Exception as exc:  # noqa: BLE001
            errors.append(f"health:{vehicle_id}/{component_id}: {type(exc).__name__}: {exc}")
            health_evaluated = False
        sources_evaluated["health"] = sources_evaluated.get("health", False) or health_evaluated
        evaluated_scopes.setdefault("HEALTH", set()).add((vid, cid)) if health_evaluated else None

        # DATA: telemetry quality (evaluated regardless of assessment)
        data_evaluated = True
        try:
            count = _reading_count(db, vid, cid)
            latest_reading = _latest_reading(db, vid, cid)
            if count == 0:
                cand = _make_candidate(
                    category="DATA", vehicle_id=vid, component_id=cid,
                    event_code="no_sensor_data", severity="HIGH",
                    title=f"No sensor data: {component.component_type}",
                    message="No sensor readings recorded for this component.",
                    details={},
                    related_entity_type="component",
                    related_entity_id=component.id,
                    source_module="telemetry",
                )
                st, _ = _persist_candidate(db, cand, run_id, now)
                created += 1 if st == "created" else 0
                duplicates += 0 if st == "created" else 1
                reg((vid, cid, "DATA"), cand["base_key"])
            else:
                if count < INSUFFICIENT_READINGS_THRESHOLD:
                    cand = _make_candidate(
                        category="DATA", vehicle_id=vid, component_id=cid,
                        event_code="insufficient_readings", severity="MEDIUM",
                        title=f"Insufficient sensor data: {component.component_type}",
                        message=f"Only {count} readings available; {INSUFFICIENT_READINGS_THRESHOLD} required for LSTM.",
                        details={"reading_count": count},
                        related_entity_type="component",
                        related_entity_id=component.id,
                        source_module="telemetry",
                    )
                    st, _ = _persist_candidate(db, cand, run_id, now)
                    created += 1 if st == "created" else 0
                    duplicates += 0 if st == "created" else 1
                    reg((vid, cid, "DATA"), cand["base_key"])
                if latest_reading is not None and latest_reading.timestamp is not None:
                    age = (now - latest_reading.timestamp).total_seconds()
                    if age > STALE_TELEMETRY_SECONDS:
                        sev = "HIGH" if age > VERY_STALE_TELEMETRY_SECONDS else "MEDIUM"
                        cand = _make_candidate(
                            category="DATA", vehicle_id=vid, component_id=cid,
                            event_code="stale_telemetry", severity=sev,
                            title=f"Stale telemetry: {component.component_type}",
                            message=f"Latest reading is {int(age)}s old.",
                            details={"age_seconds": int(age)},
                            related_entity_type="sensor_reading",
                            related_entity_id=latest_reading.id,
                            source_module="telemetry",
                        )
                        st, _ = _persist_candidate(db, cand, run_id, now)
                        created += 1 if st == "created" else 0
                        duplicates += 0 if st == "created" else 1
                        reg((vid, cid, "DATA"), cand["base_key"])
            data_evaluated = True
        except Exception as exc:  # noqa: BLE001
            errors.append(f"data:{vehicle_id}/{component_id}: {type(exc).__name__}: {exc}")
            data_evaluated = False
        sources_evaluated["data"] = sources_evaluated.get("data", False) or data_evaluated
        if data_evaluated:
            evaluated_scopes.setdefault("DATA", set()).add((vid, cid))

        # MAINTENANCE
        maint_evaluated = False
        try:
            mr = _latest(db, MaintenanceRecommendation, vid, cid)
            prev_mr = _second_latest(db, MaintenanceRecommendation, vid, cid)
            if mr is not None:
                sev = maintenance_severity(mr.priority, mr.predicted_rul)
                if (mr.priority or "").upper() in ("URGENT", "HIGH") or \
                        (mr.predicted_rul is not None and float(mr.predicted_rul) <= 15):
                    cand = _make_candidate(
                        category="MAINTENANCE", vehicle_id=vid, component_id=cid,
                        event_code="action_required", severity=sev,
                        title=f"Maintenance action required: {component.component_type}",
                        message=(f"Priority {mr.priority}; RUL "
                                 f"{mr.predicted_rul} days; failure probability "
                                 f"{mr.failure_probability}."),
                        details={"priority": mr.priority, "health_status": mr.health_status,
                                 "predicted_rul": mr.predicted_rul,
                                 "failure_probability": mr.failure_probability,
                                 "maintenance_window": mr.maintenance_window},
                        related_entity_type="maintenance_recommendation",
                        related_entity_id=mr.id,
                        source_module="maintenance_scheduling",
                    )
                    st, _ = _persist_candidate(db, cand, run_id, now)
                    created += 1 if st == "created" else 0
                    duplicates += 0 if st == "created" else 1
                    reg((vid, cid, "MAINTENANCE"), cand["base_key"])
                if mr.predicted_rul is not None and float(mr.predicted_rul) <= 0:
                    cand = _make_candidate(
                        category="MAINTENANCE", vehicle_id=vid, component_id=cid,
                        event_code="overdue_maintenance", severity="CRITICAL",
                        title=f"Overdue maintenance: {component.component_type}",
                        message="Predicted RUL has reached zero.",
                        details={"predicted_rul": mr.predicted_rul},
                        related_entity_type="maintenance_recommendation",
                        related_entity_id=mr.id,
                        source_module="maintenance_scheduling",
                    )
                    st, _ = _persist_candidate(db, cand, run_id, now)
                    created += 1 if st == "created" else 0
                    duplicates += 0 if st == "created" else 1
                    reg((vid, cid, "MAINTENANCE"), cand["base_key"])
                if prev_mr is not None and prev_mr.priority != mr.priority:
                    cand = _make_candidate(
                        category="MAINTENANCE", vehicle_id=vid, component_id=cid,
                        event_code="priority_changed", severity="MEDIUM",
                        title=f"Maintenance priority changed: {component.component_type}",
                        message=f"Priority changed from {prev_mr.priority} to {mr.priority}.",
                        details={"old_priority": prev_mr.priority, "new_priority": mr.priority},
                        related_entity_type="maintenance_recommendation",
                        related_entity_id=mr.id,
                        source_module="maintenance_scheduling",
                    )
                    st, _ = _persist_candidate(db, cand, run_id, now)
                    created += 1 if st == "created" else 0
                    duplicates += 0 if st == "created" else 1
                    reg((vid, cid, "MAINTENANCE"), cand["base_key"])
                if mr.stale_assessment:
                    cand = _make_candidate(
                        category="MAINTENANCE", vehicle_id=vid, component_id=cid,
                        event_code="stale_recommendation", severity="MEDIUM",
                        title=f"Stale maintenance recommendation: {component.component_type}",
                        message="Maintenance recommendation is based on stale assessment.",
                        details={"stale_reason": mr.stale_reason},
                        related_entity_type="maintenance_recommendation",
                        related_entity_id=mr.id,
                        source_module="maintenance_scheduling",
                    )
                    st, _ = _persist_candidate(db, cand, run_id, now)
                    created += 1 if st == "created" else 0
                    duplicates += 0 if st == "created" else 1
                    reg((vid, cid, "MAINTENANCE"), cand["base_key"])
            maint_evaluated = True
        except Exception as exc:  # noqa: BLE001
            errors.append(f"maintenance:{vehicle_id}/{component_id}: {type(exc).__name__}: {exc}")
            maint_evaluated = False
        sources_evaluated["maintenance"] = sources_evaluated.get("maintenance", False) or maint_evaluated
        if maint_evaluated:
            evaluated_scopes.setdefault("MAINTENANCE", set()).add((vid, cid))

        # VENDOR
        vendor_evaluated = False
        try:
            vr = _latest(db, VendorRecommendation, vid, cid)
            if vr is not None:
                if vr.vendor_id is None:
                    cand = _make_candidate(
                        category="VENDOR", vehicle_id=vid, component_id=cid,
                        event_code="no_eligible_vendor", severity="HIGH",
                        title=f"No eligible vendor: {component.component_type}",
                        message="No eligible vendor available for this component.",
                        details={},
                        related_entity_type="vendor_recommendation",
                        related_entity_id=vr.id,
                        source_module="vendor_optimization",
                    )
                    st, _ = _persist_candidate(db, cand, run_id, now)
                    created += 1 if st == "created" else 0
                    duplicates += 0 if st == "created" else 1
                    reg((vid, cid, "VENDOR"), cand["base_key"])
                if vr.stale_assessment:
                    cand = _make_candidate(
                        category="VENDOR", vehicle_id=vid, component_id=cid,
                        event_code="stale_vendor_recommendation", severity="MEDIUM",
                        title=f"Stale vendor recommendation: {component.component_type}",
                        message="Vendor recommendation is based on stale data.",
                        details={},
                        related_entity_type="vendor_recommendation",
                        related_entity_id=vr.id,
                        source_module="vendor_optimization",
                    )
                    st, _ = _persist_candidate(db, cand, run_id, now)
                    created += 1 if st == "created" else 0
                    duplicates += 0 if st == "created" else 1
                    reg((vid, cid, "VENDOR"), cand["base_key"])
                ev_list = _parse(vr.evidence)
                if any("vendor_data_discrepancy" in str(e) for e in ev_list):
                    cand = _make_candidate(
                        category="VENDOR", vehicle_id=vid, component_id=cid,
                        event_code="vendor_data_discrepancy", severity="MEDIUM",
                        title=f"Vendor data discrepancy: {component.component_type}",
                        message="Vendor data changed since optimization.",
                        details={"evidence": ev_list},
                        related_entity_type="vendor_recommendation",
                        related_entity_id=vr.id,
                        source_module="vendor_optimization",
                    )
                    st, _ = _persist_candidate(db, cand, run_id, now)
                    created += 1 if st == "created" else 0
                    duplicates += 0 if st == "created" else 1
                    reg((vid, cid, "VENDOR"), cand["base_key"])
            vendor_evaluated = True
        except Exception as exc:  # noqa: BLE001
            errors.append(f"vendor:{vehicle_id}/{component_id}: {type(exc).__name__}: {exc}")
            vendor_evaluated = False
        sources_evaluated["vendor"] = sources_evaluated.get("vendor", False) or vendor_evaluated
        if vendor_evaluated:
            evaluated_scopes.setdefault("VENDOR", set()).add((vid, cid))

        # PROCUREMENT
        proc_evaluated = False
        try:
            pr = _latest(db, ProcurementRequest, vid, cid)
            if pr is not None:
                sev = procurement_severity(pr.status, pr.stale_assessment or pr.stale_vendor_recommendation)
                code = f"procurement_{pr.status.lower()}"
                cand = _make_candidate(
                    category="PROCUREMENT", vehicle_id=vid, component_id=cid,
                    event_code=code, severity=sev,
                    title=f"Procurement {pr.status}: {component.component_type}",
                    message=f"Procurement request {pr.request_id} is {pr.status}.",
                    details={"request_id": pr.request_id, "status": pr.status,
                             "stale_assessment": pr.stale_assessment,
                             "stale_vendor_recommendation": pr.stale_vendor_recommendation},
                    related_entity_type="procurement_request",
                    related_entity_id=pr.request_id,
                    source_module="procurement",
                )
                st, _ = _persist_candidate(db, cand, run_id, now)
                created += 1 if st == "created" else 0
                duplicates += 0 if st == "created" else 1
                reg((vid, cid, "PROCUREMENT"), cand["base_key"])
                # status change detection: resolve previous status notifications
                # handled by auto-resolve (old status key not in generated set)
                if pr.stale_assessment or pr.stale_vendor_recommendation:
                    cand2 = _make_candidate(
                        category="PROCUREMENT", vehicle_id=vid, component_id=cid,
                        event_code="procurement_stale_data", severity="MEDIUM",
                        title=f"Stale procurement data: {component.component_type}",
                        message="Procurement request uses stale assessment/vendor data.",
                        details={"request_id": pr.request_id},
                        related_entity_type="procurement_request",
                        related_entity_id=pr.request_id,
                        source_module="procurement",
                    )
                    st, _ = _persist_candidate(db, cand2, run_id, now)
                    created += 1 if st == "created" else 0
                    duplicates += 0 if st == "created" else 1
                    reg((vid, cid, "PROCUREMENT"), cand2["base_key"])
            proc_evaluated = True
        except Exception as exc:  # noqa: BLE001
            errors.append(f"procurement:{vehicle_id}/{component_id}: {type(exc).__name__}: {exc}")
            proc_evaluated = False
        sources_evaluated["procurement"] = sources_evaluated.get("procurement", False) or proc_evaluated
        if proc_evaluated:
            evaluated_scopes.setdefault("PROCUREMENT", set()).add((vid, cid))

    # DATA/HEALTH auto-resolve and (already persisted above)

    # Auto-resolve: for each successfully evaluated category+scope, resolve active
    # notifications whose base key is not in the generated set.
    resolved = 0
    # Map category -> source success
    category_source = {
        "HEALTH": "health", "MAINTENANCE": "maintenance",
        "VENDOR": "vendor", "PROCUREMENT": "procurement",
        "DATA": "data", "COST": "cost",
    }
    for category, source in category_source.items():
        if not sources_evaluated.get(source, False):
            continue
        scopes = evaluated_scopes.get(category, set())
        if category == "COST":
            scopes = {(None, None)}
        for (vid, cid) in scopes:
            gen_keys = generated.get((vid, cid, category), set())
            resolved += _resolve_stale_active(db, category, vid, cid, gen_keys, now, True)

    # persist run metadata
    run.sources_evaluated = _json(sorted([k for k, v in sources_evaluated.items() if v]))
    run.notifications_created = created
    run.duplicates_skipped = duplicates
    run.notifications_resolved = resolved
    run.errors = _json(errors)
    run.status = "COMPLETED" if not errors else "PARTIAL"
    run.completed_at = datetime.utcnow()
    db.commit()

    return {
        "run_id": run_id,
        "started_at": now,
        "completed_at": run.completed_at,
        "filters": {"vehicle_id": vehicle_id, "component_id": component_id},
        "sources_evaluated": [k for k, v in sources_evaluated.items() if v],
        "notifications_created": created,
        "duplicates_skipped": duplicates,
        "notifications_resolved": resolved,
        "errors": errors,
        "status": run.status,
    }


def _serialize_notification(db, n):
    return {
        "notification_id": n.notification_id,
        "run_id": n.run_id,
        "vehicle_id": n.vehicle_id,
        "component_id": n.component_id,
        "related_entity_type": n.related_entity_type,
        "related_entity_id": n.related_entity_id,
        "category": n.category,
        "severity": n.severity,
        "title": n.title,
        "message": n.message,
        "details": _parse(n.details),
        "source_module": n.source_module,
        "dedup_key": n.dedup_key,
        "status": n.status,
        "read_at": n.read_at,
        "acknowledged_at": n.acknowledged_at,
        "resolved_at": n.resolved_at,
        "resolution_reason": n.resolution_reason,
        "occurrence_count": n.occurrence_count,
        "last_seen": n.last_seen,
        "expires_at": n.expires_at,
        "metadata": _parse(n.notification_metadata),
        "created_at": n.created_at,
    }


def get_latest_notifications(db, limit=50, offset=0, unread_only=False,
                             category=None, severity=None, vehicle_id=None,
                             component_id=None):
    q = db.query(Notification)
    if unread_only:
        q = q.filter(Notification.status == "UNREAD")
    if category:
        q = q.filter(Notification.category == category.upper())
    if severity:
        q = q.filter(Notification.severity == severity.upper())
    if vehicle_id is not None:
        q = q.filter(Notification.vehicle_id == vehicle_id)
    if component_id is not None:
        q = q.filter(Notification.component_id == component_id)
    total = q.count()
    rows = q.order_by(Notification.created_at.desc(), Notification.id.desc()) \
        .offset(offset).limit(limit).all()
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "notifications": [_serialize_notification(db, n) for n in rows],
    }


def get_notification(db, notification_id):
    n = db.query(Notification).filter(
        Notification.notification_id == notification_id).first()
    if n is None:
        raise HTTPException(status_code=404,
                            detail=f"Notification '{notification_id}' not found")
    return _serialize_notification(db, n)


def get_notification_history(db, limit=50):
    rows = (
        db.query(Notification)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(limit)
        .all()
    )
    return {"count": len(rows),
            "notifications": [_serialize_notification(db, n) for n in rows]}


def get_notification_summary(db):
    from sqlalchemy import func
    by_severity = dict(db.query(Notification.severity, func.count())
                       .group_by(Notification.severity).all())
    by_category = dict(db.query(Notification.category, func.count())
                       .group_by(Notification.category).all())
    by_status = dict(db.query(Notification.status, func.count())
                     .group_by(Notification.status).all())
    unread = db.query(Notification).filter(Notification.status == "UNREAD").count()
    return {
        "total": db.query(Notification).count(),
        "unread": unread,
        "by_severity": by_severity,
        "by_category": by_category,
        "by_status": by_status,
    }


def _transition(db, notification_id, new_status, reason=None, actor="user"):
    new_status = (new_status or "").strip().upper()
    if new_status not in ("READ", "ACKNOWLEDGED", "RESOLVED"):
        raise HTTPException(status_code=422, detail="Invalid target status")
    row = (
        db.query(Notification)
        .filter(Notification.notification_id == notification_id)
        .with_for_update()
        .first()
    )
    if row is None:
        db.rollback()
        raise HTTPException(status_code=404,
                            detail=f"Notification '{notification_id}' not found")
    from ml.notifications.notification_rules import transition_allowed
    if not transition_allowed(row.status, new_status):
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=f"Invalid transition {row.status} -> {new_status}",
        )
    expected = row.status
    values = {"status": new_status}
    now = datetime.utcnow()
    if new_status == "READ":
        values["read_at"] = now
    elif new_status == "ACKNOWLEDGED":
        values["acknowledged_at"] = now
    elif new_status == "RESOLVED":
        values["resolved_at"] = now
        values["resolution_reason"] = reason or "resolved"
    updated = (
        db.query(Notification)
        .filter(Notification.id == row.id, Notification.status == expected)
        .update(values, synchronize_session=False)
    )
    if updated != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Concurrent update detected; retry")
    db.commit()
    db.refresh(row)
    return _serialize_notification(db, row)


def mark_read(db, notification_id):
    return _transition(db, notification_id, "READ")


def mark_acknowledged(db, notification_id):
    return _transition(db, notification_id, "ACKNOWLEDGED")


def resolve_notification(db, notification_id, reason):
    if not reason or not str(reason).strip():
        raise HTTPException(status_code=422, detail="reason is required")
    return _transition(db, notification_id, "RESOLVED", reason=reason)


def dismiss_notification(db, notification_id, reason=None):
    return _transition(db, notification_id, "RESOLVED",
                       reason=reason or "dismissed")
