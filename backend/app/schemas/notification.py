from typing import Literal

from pydantic import BaseModel, Field


class NotificationResolveRequest(BaseModel):
    reason: str = Field(..., min_length=1)


class NotificationDismissRequest(BaseModel):
    reason: str | None = None
