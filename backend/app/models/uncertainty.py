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


class RULUncertainty(Base):

    __tablename__ = "rul_uncertainty"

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

    uncertainty = Column(
        Float,
        nullable=False
    )

    lower_bound = Column(
        Float,
        nullable=False
    )

    upper_bound = Column(
        Float,
        nullable=False
    )

    prediction_timestamp = Column(
        DateTime,
        default=datetime.utcnow
    )

    model_name = Column(
        String,
        default="LSTM"
    )

    uncertainty_method = Column(
        String,
        default="Monte Carlo Dropout"
    )