from sqlalchemy import Column, Integer, Float, String, Text, DateTime, ForeignKey
from datetime import datetime

from app.database.database import Base


class HealthAssessment(Base):
    __tablename__ = "health_assessments"

    id = Column(Integer, primary_key=True, index=True)

    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=False)
    component_id = Column(Integer, ForeignKey("components.id"), nullable=False)

    health_status = Column(String, nullable=False)
    urgency = Column(Text, nullable=False)
    confidence = Column(String, nullable=False)

    predicted_rul = Column(Float, nullable=True)
    uncertainty = Column(Float, nullable=True)
    lower_bound = Column(Float, nullable=True)
    upper_bound = Column(Float, nullable=True)

    failure_probability = Column(Float, nullable=True)
    risk_level = Column(String, nullable=True)

    digital_twin_health_score = Column(Float, nullable=True)
    digital_twin_status = Column(String, nullable=True)

    most_influential_feature = Column(String, nullable=True)
    # JSON-encoded strings; Text keeps SQLite + PostgreSQL compatibility
    # without requiring a postgres-specific JSONB migration.
    shap_explanation = Column(Text, nullable=True)
    summary = Column(Text, nullable=False)
    data_gaps = Column(Text, nullable=True)
    conflict_flags = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
