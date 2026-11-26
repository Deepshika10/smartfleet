from sqlalchemy import (
    Column,
    Integer,
    Float,
    String,
    DateTime,
    ForeignKey
)

from datetime import datetime

from app.database.database import Base


class DigitalTwinState(Base):

    __tablename__ = "digital_twin_states"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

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

    health_score = Column(
        Float,
        nullable=False
    )

    degradation_rate = Column(
        Float,
        nullable=False
    )

    current_temperature = Column(
        Float
    )

    current_thickness = Column(
        Float
    )

    current_braking_frequency = Column(
        Float
    )

    current_mileage = Column(
        Float
    )

    status = Column(
        String,
        nullable=False
    )

    last_updated = Column(
        DateTime,
        default=datetime.utcnow
    )