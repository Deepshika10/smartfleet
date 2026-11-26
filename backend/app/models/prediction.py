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


class RULPrediction(Base):

    __tablename__ = "rul_predictions"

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

    predicted_rul = Column(
        Float,
        nullable=False
    )

    model_name = Column(
        String,
        default="RandomForest"
    )

    prediction_timestamp = Column(
        DateTime,
        default=datetime.utcnow
    )