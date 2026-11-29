from sqlalchemy import (
    Column, Integer, Float, String, Text, Boolean, DateTime, ForeignKey
)
from datetime import datetime

from app.database.database import Base


class VendorRecommendation(Base):
    """Append-only vendor recommendation produced by a vendor optimization run."""

    __tablename__ = "vendor_recommendations"

    id = Column(Integer, primary_key=True, index=True)

    run_id = Column(String, nullable=False, index=True)

    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=False)
    component_id = Column(Integer, ForeignKey("components.id"), nullable=False)
    recommendation_id = Column(
        Integer, ForeignKey("maintenance_recommendations.id"), nullable=True)

    component_type = Column(String, nullable=True)
    maintenance_priority = Column(String, nullable=True)

    vendor_id = Column(String, nullable=True)
    vendor_name = Column(String, nullable=True)
    vendor_score = Column(Float, nullable=True)
    rank_position = Column(Integer, nullable=True)

    price = Column(Float, nullable=True)
    stock_quantity = Column(Integer, nullable=True)
    lead_time_days = Column(Integer, nullable=True)
    rating = Column(Float, nullable=True)
    warranty_months = Column(Integer, nullable=True)

    score_breakdown = Column(Text, nullable=True)   # JSON
    ranked_vendors = Column(Text, nullable=True)    # JSON
    reasoning = Column(Text, nullable=False)
    evidence = Column(Text, nullable=True)          # JSON list

    stale_assessment = Column(Boolean, nullable=False, default=False)
    confidence = Column(String, nullable=True)

    status = Column(String, nullable=False, default="RECOMMENDED")

    created_at = Column(DateTime, default=datetime.utcnow)
