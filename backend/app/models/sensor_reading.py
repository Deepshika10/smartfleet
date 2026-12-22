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

    tread_depth_mm = Column(
        Float,
        nullable=True
    )

    tire_pressure_psi = Column(
        Float,
        nullable=True
    )

    tire_temperature_c = Column(
        Float,
        nullable=True
    )

    alignment_status = Column(
        String,
        nullable=True
    )

    oil_temperature_c = Column(
        Float,
        nullable=True
    )

    oil_viscosity_cst = Column(
        Float,
        nullable=True
    )

    oil_pressure_bar = Column(
        Float,
        nullable=True
    )

    oil_contamination_pct = Column(
        Float,
        nullable=True
    )

    engine_hours = Column(
        Float,
        nullable=True
    )

    state_of_charge_pct = Column(
        Float,
        nullable=True
    )

    battery_temperature_c = Column(
        Float,
        nullable=True
    )

    charge_cycles = Column(
        Float,
        nullable=True
    )

    internal_resistance_mohm = Column(
        Float,
        nullable=True
    )

    voltage_v = Column(
        Float,
        nullable=True
    )