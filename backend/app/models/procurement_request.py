from sqlalchemy import (
    Column, Integer, Float, String, Text, Boolean, DateTime, ForeignKey, Index, text
)
from datetime import datetime

from app.database.database import Base


class ProcurementRequest(Base):
    """Append-only procurement request (simulated, no real purchase)."""

    __tablename__ = "procurement_requests"

    id = Column(Integer, primary_key=True, index=True)

    request_id = Column(String, nullable=False, unique=True, index=True)
    run_id = Column(String, nullable=False, index=True)

    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=False)
    component_id = Column(Integer, ForeignKey("components.id"), nullable=False)
    maintenance_recommendation_id = Column(
        Integer, ForeignKey("maintenance_recommendations.id"), nullable=False)
    vendor_recommendation_id = Column(
        Integer, ForeignKey("vendor_recommendations.id"), nullable=True)

    component_type = Column(String, nullable=True)
    maintenance_priority = Column(String, nullable=True)

    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Float, nullable=False)
    total_estimated_cost = Column(Float, nullable=False)
    currency = Column(String, nullable=False, default="INR")
    estimated_delivery_days = Column(Integer, nullable=True)

    selected_vendor_id = Column(String, nullable=True)
    selected_vendor_name = Column(String, nullable=True)

    justification = Column(Text, nullable=False)
    reasoning = Column(Text, nullable=False)
    evidence = Column(Text, nullable=True)          # JSON list

    stale_assessment = Column(Boolean, nullable=False, default=False)
    stale_vendor_recommendation = Column(Boolean, nullable=False, default=False)
    confidence = Column(String, nullable=True)

    status = Column(String, nullable=False, default="PENDING_APPROVAL")
    status_updated_at = Column(DateTime, nullable=True)

    approval_reason = Column(Text, nullable=True)
    approved_by = Column(String, nullable=True)
    approved_at = Column(DateTime, nullable=True)

    rejection_reason = Column(Text, nullable=True)
    cancelled_reason = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index(
            "uq_procurement_active_mr",
            "maintenance_recommendation_id",
            unique=True,
            postgresql_where=text("status IN ('PENDING_APPROVAL','APPROVED')"),
        ),
    )


class ProcurementAuditEvent(Base):
    """Append-only audit event for a procurement request."""

    __tablename__ = "procurement_audit_events"

    id = Column(Integer, primary_key=True, index=True)

    procurement_request_id = Column(
        Integer, ForeignKey("procurement_requests.id"), nullable=False, index=True)

    event_type = Column(String, nullable=False)
    old_status = Column(String, nullable=True)
    new_status = Column(String, nullable=True)
    reason = Column(Text, nullable=True)
    actor = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
