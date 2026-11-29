from typing import Literal

from pydantic import BaseModel, Field


class ProcurementApprovalRequest(BaseModel):
    reason: str = Field(..., min_length=1)
    approved_by: str | None = None


class ProcurementRejectionRequest(BaseModel):
    reason: str = Field(..., min_length=1)


class ProcurementCancellationRequest(BaseModel):
    reason: str = Field(..., min_length=1)
