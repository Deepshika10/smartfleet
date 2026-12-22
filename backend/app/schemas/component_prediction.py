"""Response schema for additive component prediction endpoints.

This schema mirrors the shared ML result envelope and intentionally does not
persist anything. Brake Pad keeps its existing endpoints/models unchanged.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class ComponentPredictionResponse(BaseModel):
    vehicle_id: int
    component_id: int
    component_type: str
    status: str
    prediction_available: bool
    prediction_value: Optional[float] = None
    unit: Optional[str] = None
    interval: Optional[dict[str, Any]] = None
    data_sufficiency: dict[str, Any] = Field(default_factory=dict)
    quality_flags: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    model: dict[str, Any] = Field(default_factory=dict)
    explanation: dict[str, Any] = Field(default_factory=dict)
    abnormal_flags: list[dict[str, Any]] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)
    assumptions: list[str] = Field(default_factory=list)
    data_provenance: str = "persisted_vehicle_telemetry"
    uses_generated_training_data: bool = False
    synthetic_data_caveat: str = ""
