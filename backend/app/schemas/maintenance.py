from typing import Literal

from pydantic import BaseModel


class RecommendationStatusUpdate(BaseModel):
    status: Literal["APPROVED", "COMPLETED", "CANCELLED"]
