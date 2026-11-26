from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class ComponentCreate(BaseModel):
    vehicle_id: int
    component_type: str
    component_serial_number: Optional[str] = None
    current_status: Optional[str] = "HEALTHY"


class ComponentResponse(BaseModel):
    id: int
    vehicle_id: int
    component_type: str
    component_serial_number: Optional[str] = None
    current_status: str
    installation_date: datetime
    created_at: datetime

    class Config:
        from_attributes = True
