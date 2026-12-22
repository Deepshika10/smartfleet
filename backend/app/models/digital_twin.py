from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)

from datetime import datetime

from app.database.database import Base


class DigitalTwinState(Base):

    __tablename__ = "digital_twin_states"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    vehicle_id = Column(
        Integer,
        ForeignKey("vehicles.id"),
        nullable=False
    )

    component_id = Column(
        Integer,
        ForeignKey("components.id"),
        nullable=False
    )

    # Snapshot of the component type for this append-only history row. Legacy
    # Brake Pad rows may have this NULL and are resolved from ``components``.
    component_type = Column(
        String(64),
        nullable=True
    )

    # Nullable so an honest INSUFFICIENT_DATA state is representable without
    # fabricating a zero score or a zero degradation rate.
    health_score = Column(
        Float,
        nullable=True
    )

    degradation_rate = Column(
        Float,
        nullable=True
    )

    # Explicit distinction between a valid zero degradation and an
    # unavailable degradation trend.
    degradation_available = Column(
        Boolean,
        nullable=True
    )

    degradation_metric = Column(
        String(64),
        nullable=True
    )

    degradation_unit = Column(
        String(32),
        nullable=True
    )

    degradation_basis = Column(
        String(128),
        nullable=True
    )

    health_confidence = Column(
        String(16),
        nullable=True
    )

    # JSON-encoded component-aware health context (indicators, flags,
    # sufficiency, explanation, assumptions, strategy, degradation details).
    health_context = Column(
        Text,
        nullable=True
    )

    # JSON-encoded latest component-specific telemetry snapshot.
    telemetry_snapshot = Column(
        Text,
        nullable=True
    )

    data_provenance = Column(
        String(64),
        nullable=True
    )

    # Legacy Brake Pad telemetry columns are preserved unchanged.
    current_temperature = Column(
        Float
    )

    current_thickness = Column(
        Float
    )

    current_braking_frequency = Column(
        Float
    )

    current_mileage = Column(
        Float
    )

    status = Column(
        String,
        nullable=False
    )

    last_updated = Column(
        DateTime,
        default=datetime.utcnow
    )


# Latest-state and append-only history lookups. Not unique: the table is
# intentionally append-only, so multiple states per component are expected.
Index(
    "ix_digital_twin_lookup",
    DigitalTwinState.vehicle_id,
    DigitalTwinState.component_id,
    DigitalTwinState.last_updated.desc(),
)
