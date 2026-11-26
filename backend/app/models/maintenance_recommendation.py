from sqlalchemy import (
    Column, Integer, Float, String, Text, Boolean, DateTime, ForeignKey
)
from datetime import datetime

from app.database.database import Base


class MaintenanceRecommendation(Base):
    """Append-only maintenance recommendation produced by a fleet scheduling run."""

    __tablename__ = "maintenance_recommendations"

    id = Column(Integer, primary_key=True, index=True)

    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=False)
    component_id = Column(Integer, ForeignKey("components.id"), nullable=False)
    assessment_id = Column(
        Integer, ForeignKey("health_assessments.id"), nullable=True)

    run_id = Column(String, nullable=False, index=True)

    health_status = Column(String, nullable=True)
    predicted_rul = Column(Float, nullable=True)
    failure_probability = Column(Float, nullable=True)
    uncertainty = Column(Float, nullable=True)
    digital_twin_health_score = Column(Float, nullable=True)
    digital_twin_status = Column(String, nullable=True)

    priority = Column(String, nullable=False)
    priority_rank = Column(Integer, nullable=False)
    rank_position = Column(Integer, nullable=True)

    recommended_action = Column(Text, nullable=False)
    maintenance_window = Column(String, nullable=False)
    window_upper_days = Column(Integer, nullable=True)

    reasoning = Column(Text, nullable=False)
    evidence = Column(Text, nullable=True)       # JSON-encoded list
    confidence = Column(String, nullable=True)
    data_gaps = Column(Text, nullable=True)      # JSON-encoded list
    conflict_flags = Column(Text, nullable=True)  # JSON-encoded list
    flags = Column(Text, nullable=True)          # JSON-encoded list

    stale_assessment = Column(Boolean, nullable=False, default=False)
    stale_reason = Column(String, nullable=True)
    freshness_seconds = Column(Integer, nullable=True)
    disclaimer = Column(Text, nullable=True)

    status = Column(String, nullable=False, default="PENDING")
    status_updated_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
