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


class SensorReading(Base):

    __tablename__ = "sensor_reading"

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

    timestamp = Column(
        DateTime,
        default=datetime.utcnow
    )

    temperature = Column(
        Float
    )

    thickness = Column(
        Float
    )

    braking_frequency = Column(
        Float
    )

    mileage = Column(
        Float
    )