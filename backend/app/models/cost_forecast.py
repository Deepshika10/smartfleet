from sqlalchemy import Column, Integer, Float, String, Text, DateTime, ForeignKey
from datetime import datetime

from app.database.database import Base


class CostForecast(Base):
    """Append-only predictive maintenance cost forecast run."""

    __tablename__ = "cost_forecasts"

    id = Column(Integer, primary_key=True, index=True)

    run_id = Column(String, nullable=False, index=True)
    scenario = Column(String, nullable=False)
    horizons = Column(Text, nullable=True)  # JSON list of ints

    total_estimated_cost = Column(Float, nullable=False, default=0.0)
    base_estimated_cost = Column(Float, nullable=False, default=0.0)
    contingency_amount = Column(Float, nullable=False, default=0.0)

    budget_30_day = Column(Float, nullable=True)
    budget_60_day = Column(Float, nullable=True)
    budget_90_day = Column(Float, nullable=True)

    currency = Column(String, nullable=True)
    contingency_percent = Column(Float, nullable=True)

    horizon_summaries = Column(Text, nullable=True)  # JSON per horizon
    events = Column(Text, nullable=True)             # JSON list
    skipped = Column(Text, nullable=True)            # JSON list
    assumptions = Column(Text, nullable=True)        # JSON list
    limitations = Column(Text, nullable=True)        # JSON list
    cost_assumptions = Column(Text, nullable=True)   # JSON snapshot

    created_at = Column(DateTime, default=datetime.utcnow)
