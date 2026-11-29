from sqlalchemy import (
    Column, Integer, Float, String, Text, Boolean, DateTime, ForeignKey, Index, text
)
from datetime import datetime

from app.database.database import Base


class Notification(Base):
    """Persisted SmartFleet notification (prototype, no external delivery)."""

    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)

    notification_id = Column(String, nullable=False, unique=True, index=True)
    run_id = Column(String, nullable=True, index=True)

    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=True)
    component_id = Column(Integer, ForeignKey("components.id"), nullable=True)

    related_entity_type = Column(String, nullable=True)
    related_entity_id = Column(String, nullable=True)

    category = Column(String, nullable=False)
    severity = Column(String, nullable=False)

    title = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    details = Column(Text, nullable=True)          # JSON
    source_module = Column(String, nullable=True)

    dedup_key = Column(String, nullable=False, index=True)

    status = Column(String, nullable=False, default="UNREAD")
    read_at = Column(DateTime, nullable=True)
    acknowledged_at = Column(DateTime, nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    resolution_reason = Column(Text, nullable=True)

    occurrence_count = Column(Integer, nullable=False, default=1)
    last_seen = Column(DateTime, nullable=True)

    expires_at = Column(DateTime, nullable=True)
    notification_metadata = Column(Text, nullable=True)  # JSON

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index(
            "uq_notification_active_dedup",
            "dedup_key",
            unique=True,
            postgresql_where=text("status IN ('UNREAD','READ','ACKNOWLEDGED')"),
        ),
    )


class NotificationRun(Base):
    """Append-only metadata for a notification processing run."""

    __tablename__ = "notification_runs"

    id = Column(Integer, primary_key=True, index=True)

    run_id = Column(String, nullable=False, unique=True, index=True)
    started_at = Column(DateTime, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    filter_vehicle_id = Column(Integer, nullable=True)
    filter_component_id = Column(Integer, nullable=True)

    sources_evaluated = Column(Text, nullable=True)   # JSON list
    notifications_created = Column(Integer, nullable=False, default=0)
    duplicates_skipped = Column(Integer, nullable=False, default=0)
    notifications_resolved = Column(Integer, nullable=False, default=0)
    errors = Column(Text, nullable=True)              # JSON list
    status = Column(String, nullable=False, default="COMPLETED")

    created_at = Column(DateTime, default=datetime.utcnow)
