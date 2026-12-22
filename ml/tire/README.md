# Tire Predictive Analytics — Stage 1 Foundation

Stage 1 contains configuration, telemetry extraction/validation, and a
standalone synthetic training-data generator. It does **not** implement RUL
inference, uncertainty, risk, explainability, training, persistence, API, or
frontend integration.

## Files

- `ml/tire/tire_config.py` — centralized configurable prototype thresholds,
  physical bounds, and version identifiers. Units are explicit in names.
- `ml/tire/tire_data.py` — Tire-only telemetry extraction and validation over
  mappings or ORM-like objects. Never reads legacy Brake Pad carrier columns.
  Missing/invalid alignment is rejected, never defaulted to `OK`. Naive
  database timestamps are interpreted as UTC and flagged. Duplicate readings
  are retained with duplicate mileage/timestamp flags and counts for Stage 2
  analysis-window handling; duplicate mileage is not independent
  distance-based degradation evidence.
- `ml/data/generate_tire_training_data.py` — standalone reproducible synthetic
  dataset generator (independent of the live simulator).

## Prototype assumptions

- Default safe tread threshold: `1.6 mm`; warning threshold: `3.0 mm`.
- Reference pressure: `32 PSI` — a **synthetic assumption**. Real deployments
  should use the vehicle manufacturer's placard pressure.
- Normal temperature reference band: `15–35 °C`; elevated-temperature alert:
  `80 °C`.
- Minimum usable readings: `10`; minimum mileage span: `50 km`.
- RUL extrapolation cap: `100,000 km` (for future projection stages).
- Stage 1 does **not** calculate RUL in days.

These are prototype assumptions, not universal engineering specifications.

## Synthetic data assumptions

The generator is distance-driven, not tick-driven. Locations start with
random initial tread and mileage, then advance by irregular distance steps
per usage profile (`light`, `moderate`, `heavy`, `aggressive`). Tractor wear
uses baseline wear rates in `mm / 1000 km` multiplied by documented operating
factors:

- **Pressure**: underinflation below reference increases wear
  (`1 + 1.5 * (ref - p) / ref`); overinflation above reference has a smaller
  penalty (`1 + 0.5 * (p - ref) / ref`).
- **Temperature**: above the reference band, wear increases by
  `0.015` per °C above `reference_temperature_max_c`.
- **Alignment**: `OK = 1.0`, `SUSPECT = 1.15`, `MISALIGNED = 1.40`.
- A configurable multiplicative process-noise term is applied per step.

Distinct abnormal episodes are generated independently and labelled
separately: `underinflation_episode`, `overinflation_episode`,
`slow_leak_episode`, `elevated_temperature_episode`, and
`alignment_degradation_episode`. At most one pressure-related scenario is
assigned per run so pressure labels do not conflict. These are not
interchangeable failure labels.

Sensor noise is applied to observed `tread_depth_mm`, `tire_pressure_psi`,
and `tire_temperature_c` only; ground-truth tread is preserved separately and
all observed values stay within documented physical bounds.

## Ground-truth RUL and censoring

Ground-truth `rul_km` at each observation is computed by simulating future
distance-driven degradation under the run's known future operating-condition
trajectory until the configured safe tread threshold is reached. The
instantaneous `effective_wear_rate_mm_per_1000km` is stored as a separate
label; RUL is **not** simply remaining tread divided by current effective
wear rate.

Runs that reach the threshold include a final `threshold_reached = true`
observation with `rul_km = 0` and `event_observed = true`; no ordinary
post-threshold observations are emitted. Runs ending above the threshold are
labelled `censored = true` and `event_observed = false` (their ground-truth
RUL still comes from the latent future trajectory). RUL is never negative.

## Run structure and reproducibility

- Each run has a unique `run_id`, `vehicle_id`, and `tire_id`, plus `profile`.
- Multiple independent runs per profile use distinct seeds, starting conditions,
  and scenarios.
- For a fixed `seed` and configuration, output is deterministic.
- Timestamps are timezone-aware UTC.
- Irregular mileage increments and irregular time gaps are included.
- Output defaults to `ml/data/tire_training_data.csv`; generated datasets and
  `ml/models/tire/` artifacts are ignored by Git. The existing Brake Pad
  training dataset is not modified or re-tracked.

Usage:

```bash
venv/bin/python -m ml.data.generate_tire_training_data --smoke
venv/bin/python -m ml.data.generate_tire_training_data --runs-per-profile 4
```

## Limitations

This dataset is **synthetic**. It is useful for pipeline validation, tests,
and demonstration of degradation/condition interactions, but synthetic
performance cannot establish real-world tire-life accuracy. Real-world field
validation, vehicle-specific placard pressures, sensor calibration, and
representative usage data are required before operational or safety-critical
maintenance decisions.
