from typing import Literal

from pydantic import BaseModel


class SimulatorTickRequest(BaseModel):
    vehicle_id: int
    component_id: int
    profile: str
    scenario: Literal["normal", "accelerated"] = "normal"
    seed: int | None = None
