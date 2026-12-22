"""Tire predictive analytics package.

Stage 1 provides configuration, telemetry extraction/validation, and the
standalone synthetic training-data generator. Predictive inference,
uncertainty, risk, and explainability modules are intentionally not part of
this stage.
"""

from .tire_config import (
    TireConfig,
    ALIGNMENT_STATES,
    TIRE_DATASET_SCHEMA_VERSION,
    TIRE_DATA_GENERATOR_VERSION,
    TIRE_PREDICTION_VERSION,
    default_tire_config,
)

__all__ = [
    "TireConfig",
    "ALIGNMENT_STATES",
    "TIRE_DATASET_SCHEMA_VERSION",
    "TIRE_DATA_GENERATOR_VERSION",
    "TIRE_PREDICTION_VERSION",
    "default_tire_config",
]
