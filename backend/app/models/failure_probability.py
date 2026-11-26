from sqlalchemy import Column, Integer, Float, String, DateTime, ForeignKey
from datetime import datetime

from app.database.database import Base


class FailureProbability(Base):
    __tablename__ = "failure_probability"

    id = Column(Integer, primary_key=True, index=True)

    vehicle_id = Column(
        Integer,
        ForeignKey("vehicles.id"),
        nullable=False
    )

    component_id = Column(
        Integer,
        ForeignKey("components.id"),
        nullable=False
    )

    predicted_rul = Column(Float, nullable=False)
    uncertainty = Column(Float, nullable=False)
    failure_probability = Column(Float, nullable=False)
    risk_level = Column(String)

    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )
    