from pydantic import BaseModel


class SensorReadingCreate(BaseModel):

    vehicle_id: int

    component_id: int

    temperature: float

    thickness: float

    braking_frequency: float

    mileage: float