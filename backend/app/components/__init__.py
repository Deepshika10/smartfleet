"""Canonical component registry re-exports."""

from app.components.registry import (
    ComponentSpec,
    UnknownComponentError,
    get_spec,
    is_operational,
    register,
    supported_types,
)

__all__ = [
    "ComponentSpec",
    "UnknownComponentError",
    "get_spec",
    "is_operational",
    "register",
    "supported_types",
]
