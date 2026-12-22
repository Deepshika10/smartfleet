from typing import Optional

from pydantic import BaseModel


class SensorReadingCreate(BaseModel):

    vehicle_id: int

    component_id: int

    # Brake Pad telemetry (required for Brake Pad components).
    temperature: Optional[float] = None

    thickness: Optional[float] = None

    braking_frequency: Optional[float] = None

    mileage: Optional[float] = None

    # Tire telemetry (required for Tire components; ignored otherwise).
    tread_depth_mm: Optional[float] = None

    tire_pressure_psi: Optional[float] = None

    tire_temperature_c: Optional[float] = None

    alignment_status: Optional[str] = None

    # Engine Oil telemetry (required for Engine Oil components; ignored otherwise).
    oil_temperature_c: Optional[float] = None

    oil_viscosity_cst: Optional[float] = None

    oil_pressure_bar: Optional[float] = None

    oil_contamination_pct: Optional[float] = None

    engine_hours: Optional[float] = None

    # Battery telemetry (required for Battery components; ignored otherwise).
    state_of_charge_pct: Optional[float] = None

    battery_temperature_c: Optional[float] = None

    charge_cycles: Optional[float] = None

    internal_resistance_mohm: Optional[float] = None

    voltage_v: Optional[float] = None
