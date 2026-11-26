from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from datetime import datetime

from app.database.database import Base


class Component(Base):
    __tablename__ = "components"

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

    component_type = Column(
        String,
        nullable=False
    )

    component_serial_number = Column(
        String,
        unique=True
    )

    current_status = Column(
        String,
        default="HEALTHY"
    )

    installation_date = Column(
        DateTime,
        default=datetime.utcnow
    )

    created_at = Column(
        DateTime,
        default=datetime.utcnow
    )