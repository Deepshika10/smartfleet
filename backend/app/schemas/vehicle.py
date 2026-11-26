from pydantic import BaseModel


class VehicleCreate(BaseModel):

    vehicle_id: str
    vehicle_model: str
    manufacture_year: int
    mileage: float