"""Standalone reproducible synthetic Tire training-data generator.

This generator is independent of the live simulator and SimulatorService.
Tread wear is distance-driven and operating conditions modify wear rate.
Ground-truth RUL is computed by simulating future distance-driven degradation
under the run's known future operating-condition trajectory until the safe
tread threshold is reached. Instantaneous effective wear rate is stored as a
separate label.

All generated data is synthetic and must not be presented as real-world
validated tire-life data.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import math
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from ml.tire.tire_config import (
    ALIGNMENT_STATES,
    TIRE_DATA_GENERATOR_VERSION,
    TIRE_DATASET_SCHEMA_VERSION,
    TireConfig,
    default_tire_config,
)

DEFAULT_OUTPUT_PATH = Path("ml/data/tire_training_data.csv")
BRAKE_TRAINING_DATA_PATH = Path("ml/data/brake_pad_training_data.csv")

PROFILE_PARAMS: Dict[str, dict] = {
    "light": {
        "baseline_wear_rate_mm_per_1000km": 0.35,
        "mileage_step_km": (20.0, 45.0),
        "speed_kmh": (45.0, 85.0),
        "temperature_offset_c": -2.0,
    },
    "moderate": {
        "baseline_wear_rate_mm_per_1000km": 0.60,
        "mileage_step_km": (25.0, 60.0),
        "speed_kmh": (40.0, 80.0),
        "temperature_offset_c": 0.0,
    },
    "heavy": {
        "baseline_wear_rate_mm_per_1000km": 1.10,
        "mileage_step_km": (30.0, 70.0),
        "speed_kmh": (35.0, 70.0),
        "temperature_offset_c": 4.0,
    },
    "aggressive": {
        "baseline_wear_rate_mm_per_1000km": 2.00,
        "mileage_step_km": (35.0, 85.0),
        "speed_kmh": (30.0, 65.0),
        "temperature_offset_c": 8.0,
    },
}

VALID_PROFILES = tuple(PROFILE_PARAMS.keys())

# Documented operating-condition wear factors.
PRESSURE_UNDERINFLATION_COEFFICIENT = 1.5
PRESSURE_OVERINFLATION_COEFFICIENT = 0.5
TEMPERATURE_WEAR_COEFFICIENT_PER_C = 0.015
ALIGNMENT_WEAR_MULTIPLIER = {
    "OK": 1.0,
    "SUSPECT": 1.15,
    "MISALIGNED": 1.40,
}


@dataclass(frozen=True)
class TireDataConfig:
    """Configuration for reproducible synthetic Tire dataset generation."""

    seed: int = 42
    runs_per_profile: int = 4
    profiles: Tuple[str, ...] = VALID_PROFILES
    max_steps: int = 400
    latent_cap: int = 20_000

    initial_tread_range_mm: Tuple[float, float] = (6.5, 9.0)
    tread_threshold_mm: Optional[float] = None
    tire_config: TireConfig = default_tire_config()

    # Pressure episode weights: underinflation, overinflation, slow leak.
    # The remaining probability is no pressure episode. At most one
    # pressure-related scenario is assigned per run so labels stay distinct.
    pressure_episode_weights: Tuple[float, float, float] = (0.25, 0.15, 0.20)
    elevated_temperature_probability: float = 0.30
    alignment_degradation_probability: float = 0.35

    # Sensor noise standard deviations (applied to observed values only).
    tread_noise_mm: float = 0.04
    pressure_noise_psi: float = 0.25
    temperature_noise_c: float = 0.7

    # Multiplicative process noise on per-step effective wear rate.
    wear_rate_noise_cv: float = 0.03

    # UTC-aware base timestamp for run starts.
    base_timestamp: datetime = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def __post_init__(self) -> None:
        if int(self.runs_per_profile) != self.runs_per_profile or self.runs_per_profile < 1:
            raise ValueError("runs_per_profile must be a positive integer")
        if not self.profiles:
            raise ValueError("profiles must not be empty")
        if len(set(self.profiles)) != len(self.profiles):
            raise ValueError("profiles must be unique")
        for profile in self.profiles:
            if profile not in PROFILE_PARAMS:
                raise ValueError(f"unknown profile: {profile}")
        if int(self.max_steps) != self.max_steps or self.max_steps < 2:
            raise ValueError("max_steps must be an integer >= 2")
        if int(self.latent_cap) != self.latent_cap or self.latent_cap <= self.max_steps:
            raise ValueError("latent_cap must be an integer greater than max_steps")
        low, high = self.initial_tread_range_mm
        if not (math.isfinite(low) and math.isfinite(high)) or low <= 0 or high < low:
            raise ValueError("initial_tread_range_mm must be finite and ordered")
        if high > self.tire_config.tread_max_mm:
            raise ValueError("initial_tread_range_mm exceeds physical tread bounds")
        threshold = self.threshold_mm
        if low <= threshold:
            raise ValueError("initial tread must start above the safe tread threshold")
        if len(self.pressure_episode_weights) != 3:
            raise ValueError("pressure_episode_weights must have three entries")
        if any(not math.isfinite(w) or w < 0 for w in self.pressure_episode_weights):
            raise ValueError("pressure episode weights must be finite and non-negative")
        if sum(self.pressure_episode_weights) > 1.0 + 1e-9:
            raise ValueError("pressure episode weights must sum to <= 1")
        for name in ("elevated_temperature_probability", "alignment_degradation_probability"):
            value = getattr(self, name)
            if not math.isfinite(value) or not (0.0 <= value <= 1.0):
                raise ValueError(f"{name} must be within [0, 1]")
        for name in (
            "tread_noise_mm",
            "pressure_noise_psi",
            "temperature_noise_c",
            "wear_rate_noise_cv",
        ):
            value = getattr(self, name)
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and non-negative")
        if self.base_timestamp.tzinfo is None:
            raise ValueError("base_timestamp must be timezone-aware UTC")

    @property
    def threshold_mm(self) -> float:
        if self.tread_threshold_mm is not None:
            return float(self.tread_threshold_mm)
        return float(self.tire_config.min_safe_tread_mm)


def simulate_future_rul_km(
    current_tread_mm: float,
    future_segments: Iterable[Tuple[float, float]],
    threshold_mm: float,
) -> float:
    """Simulate future distance-driven degradation until threshold.

    Each future segment is `(effective_wear_rate_mm_per_1000km, distance_km)`.
    Returns remaining distance in km (never negative) or NaN if the supplied
    future segments never reach the threshold.
    """
    if current_tread_mm <= threshold_mm:
        return 0.0
    remaining_wear_mm = float(current_tread_mm) - float(threshold_mm)
    distance_km = 0.0
    for rate_mm_per_1000km, segment_km in future_segments:
        if segment_km <= 0:
            continue
        if rate_mm_per_1000km <= 0:
            distance_km += float(segment_km)
            continue
        distance_km += float(segment_km)
        wear_mm = float(rate_mm_per_1000km) / 1000.0 * float(segment_km)
        if wear_mm >= remaining_wear_mm - 1e-9:
            distance_to_crossing = max(0.0, remaining_wear_mm) / float(rate_mm_per_1000km) * 1000.0
            return max(0.0, distance_km - float(segment_km) + distance_to_crossing)
        remaining_wear_mm -= wear_mm
    return math.nan


@dataclass
class _LatentRow:
    step_index: int
    timestamp: datetime
    mileage_km: float
    tread_ground_truth_mm: float
    tread_observed_mm: float
    pressure_true_psi: float
    pressure_observed_psi: float
    temperature_true_c: float
    temperature_observed_c: float
    alignment_status: str
    baseline_wear_rate_mm_per_1000km: float
    effective_wear_rate_mm_per_1000km: float
    underinflation: bool
    overinflation: bool
    slow_leak: bool
    elevated_temperature: bool
    alignment_degradation: bool


@dataclass
class _EpisodeSchedule:
    pressure_kind: Optional[str]
    pressure_start: int
    pressure_duration: int
    pressure_target: float
    pressure_leak_rate: float
    temperature_active: bool
    temperature_start: int
    temperature_duration: int
    temperature_target: float
    alignment_active: bool
    alignment_start: int
    alignment_suspect_duration: int


def _build_episode_schedule(rng: np.random.Generator, cfg: TireDataConfig) -> _EpisodeSchedule:
    horizon = int(cfg.max_steps)
    start_hi = max(3, min(horizon - 2, 60))
    start_lo = 2 if start_hi > 2 else 0

    def start_step() -> int:
        if horizon <= 4:
            return 0
        return int(rng.integers(start_lo, start_hi + 1))

    weights = cfg.pressure_episode_weights
    draw = float(rng.random())
    cumulative = 0.0
    pressure_kind: Optional[str] = None
    for kind, weight in zip(("underinflation", "overinflation", "slow_leak"), weights):
        cumulative += weight
        if draw < cumulative:
            pressure_kind = kind
            break

    pressure_start = start_step()
    pressure_duration = int(rng.integers(8, max(9, min(horizon, 70) + 1)))
    if pressure_kind == "underinflation":
        pressure_target = float(rng.uniform(23.0, 27.0))
    elif pressure_kind == "overinflation":
        pressure_target = float(rng.uniform(37.0, 43.0))
    else:
        pressure_target = float(cfg.tire_config.reference_pressure_psi)
    pressure_leak_rate = float(rng.uniform(0.04, 0.11))

    temperature_active = bool(rng.random() < cfg.elevated_temperature_probability)
    temperature_start = start_step()
    temperature_duration = int(rng.integers(10, max(11, min(horizon, 80) + 1)))
    temperature_target = float(rng.uniform(85.0, 105.0))

    alignment_active = bool(rng.random() < cfg.alignment_degradation_probability)
    alignment_start = start_step()
    alignment_suspect_duration = int(rng.integers(20, max(21, min(horizon, 100) + 1)))

    return _EpisodeSchedule(
        pressure_kind=pressure_kind,
        pressure_start=pressure_start,
        pressure_duration=pressure_duration,
        pressure_target=pressure_target,
        pressure_leak_rate=pressure_leak_rate,
        temperature_active=temperature_active,
        temperature_start=temperature_start,
        temperature_duration=temperature_duration,
        temperature_target=temperature_target,
        alignment_active=alignment_active,
        alignment_start=alignment_start,
        alignment_suspect_duration=alignment_suspect_duration,
    )


def _conditions_for_step(
    step: int,
    rng: np.random.Generator,
    cfg: TireDataConfig,
    profile: str,
    schedule: _EpisodeSchedule,
) -> tuple[float, float, str, bool, bool, bool, bool, bool]:
    tc = cfg.tire_config
    ref_pressure = tc.reference_pressure_psi

    pressure_noise = float(rng.normal(0.0, 0.35))
    under = over = leak = False
    pressure = ref_pressure + pressure_noise
    if schedule.pressure_kind == "underinflation":
        if schedule.pressure_start <= step < schedule.pressure_start + schedule.pressure_duration:
            under = True
            pressure = schedule.pressure_target + pressure_noise
    elif schedule.pressure_kind == "overinflation":
        if schedule.pressure_start <= step < schedule.pressure_start + schedule.pressure_duration:
            over = True
            pressure = schedule.pressure_target + pressure_noise
    elif schedule.pressure_kind == "slow_leak" and step >= schedule.pressure_start:
        leak = True
        pressure = (
            ref_pressure
            - schedule.pressure_leak_rate * (step - schedule.pressure_start)
            + pressure_noise
        )
    pressure = min(tc.pressure_max_psi, max(tc.pressure_min_psi + 0.25, pressure))

    temp_noise = float(rng.normal(0.0, 0.6))
    elevated = False
    temperature = 25.0 + PROFILE_PARAMS[profile]["temperature_offset_c"] + temp_noise
    if (
        schedule.temperature_active
        and schedule.temperature_start <= step < schedule.temperature_start + schedule.temperature_duration
    ):
        elevated = True
        temperature = schedule.temperature_target + temp_noise
    temperature = min(tc.temperature_max_c - 0.5, max(tc.temperature_min_c + 0.5, temperature))

    if schedule.alignment_active and step >= schedule.alignment_start:
        if step < schedule.alignment_start + schedule.alignment_suspect_duration:
            alignment = "SUSPECT"
        else:
            alignment = "MISALIGNED"
        alignment_degradation = True
    else:
        alignment = "OK"
        alignment_degradation = False

    return (
        pressure,
        temperature,
        alignment,
        under,
        over,
        leak,
        elevated,
        alignment_degradation,
    )


def _wear_factors(
    pressure_psi: float,
    temperature_c: float,
    alignment_status: str,
    tc: TireConfig,
) -> Tuple[float, float, float]:
    ref_pressure = tc.reference_pressure_psi
    if pressure_psi < ref_pressure:
        pressure_factor = 1.0 + PRESSURE_UNDERINFLATION_COEFFICIENT * (
            (ref_pressure - pressure_psi) / ref_pressure
        )
    elif pressure_psi > ref_pressure:
        pressure_factor = 1.0 + PRESSURE_OVERINFLATION_COEFFICIENT * (
            (pressure_psi - ref_pressure) / ref_pressure
        )
    else:
        pressure_factor = 1.0

    if temperature_c > tc.reference_temperature_max_c:
        temperature_factor = 1.0 + TEMPERATURE_WEAR_COEFFICIENT_PER_C * (
            temperature_c - tc.reference_temperature_max_c
        )
    else:
        temperature_factor = 1.0

    alignment_factor = ALIGNMENT_WEAR_MULTIPLIER[alignment_status]
    return pressure_factor, temperature_factor, alignment_factor


def _generate_run(
    run_index: int,
    profile: str,
    cfg: TireDataConfig,
) -> Tuple[pd.DataFrame, int]:
    tc = cfg.tire_config
    rng = np.random.default_rng(np.random.SeedSequence([int(cfg.seed), int(run_index)]))
    profile_params = PROFILE_PARAMS[profile]
    baseline_rate = float(profile_params["baseline_wear_rate_mm_per_1000km"])
    threshold = cfg.threshold_mm
    schedule = _build_episode_schedule(rng, cfg)

    run_id = f"tire_run_{run_index + 1:04d}"
    vehicle_id = f"TireVehicle-{run_index + 1:04d}"
    tire_id = f"Tire-{run_index + 1:04d}"

    initial_tread = float(rng.uniform(*cfg.initial_tread_range_mm))
    initial_mileage = float(rng.uniform(0.0, 25_000.0))
    # Stagger run start times deterministically to avoid identical timestamps
    # across runs while keeping UTC-aware timestamps.
    base_ts = cfg.base_timestamp + timedelta(days=run_index, seconds=int(rng.integers(0, 86_400)))

    mileage = initial_mileage
    timestamp = base_ts
    tread = initial_tread
    step = 0
    latent_rows: list[_LatentRow] = []
    crossing_index: Optional[int] = None

    while step < cfg.latent_cap:
        (
            pressure_true,
            temperature_true,
            alignment,
            under,
            over,
            leak,
            elevated,
            alignment_deg,
        ) = _conditions_for_step(step, rng, cfg, profile, schedule)

        pressure_factor, temp_factor, alignment_factor = _wear_factors(
            pressure_true, temperature_true, alignment, tc
        )
        noise_factor = max(
            0.1,
            1.0 + float(rng.normal(0.0, cfg.wear_rate_noise_cv)),
        )
        effective_rate = (
            baseline_rate * pressure_factor * temp_factor * alignment_factor * noise_factor
        )

        tread_noise = float(rng.normal(0.0, cfg.tread_noise_mm))
        pressure_noise = float(rng.normal(0.0, cfg.pressure_noise_psi))
        temp_noise = float(rng.normal(0.0, cfg.temperature_noise_c))
        observed_tread = min(
            tc.tread_max_mm,
            max(tc.tread_min_mm, tread + tread_noise),
        )
        observed_pressure = min(
            tc.pressure_max_psi,
            max(tc.pressure_min_psi, pressure_true + pressure_noise),
        )
        observed_temp = min(
            tc.temperature_max_c,
            max(tc.temperature_min_c, temperature_true + temp_noise),
        )

        latent_rows.append(
            _LatentRow(
                step_index=step,
                timestamp=timestamp,
                mileage_km=mileage,
                tread_ground_truth_mm=tread,
                tread_observed_mm=observed_tread,
                pressure_true_psi=pressure_true,
                pressure_observed_psi=observed_pressure,
                temperature_true_c=temperature_true,
                temperature_observed_c=observed_temp,
                alignment_status=alignment,
                baseline_wear_rate_mm_per_1000km=baseline_rate,
                effective_wear_rate_mm_per_1000km=effective_rate,
                underinflation=under,
                overinflation=over,
                slow_leak=leak,
                elevated_temperature=elevated,
                alignment_degradation=alignment_deg,
            )
        )

        if tread <= threshold + 1e-12:
            crossing_index = len(latent_rows) - 1
            break

        step_lo, step_hi = profile_params["mileage_step_km"]
        delta_km = float(rng.uniform(step_lo, step_hi))
        speed_lo, speed_hi = profile_params["speed_kmh"]
        speed_kmh = float(rng.uniform(speed_lo, speed_hi))

        wear_full = effective_rate / 1000.0 * delta_km
        if tread - wear_full <= threshold + 1e-12:
            needed_km = (tread - threshold) / (effective_rate / 1000.0)
            crossing_mileage = mileage + needed_km
            crossing_ts = timestamp + timedelta(hours=needed_km / speed_kmh)
            # Final crossing observation at threshold; no post-threshold rows.
            latent_rows.append(
                _LatentRow(
                    step_index=step + 1,
                    timestamp=crossing_ts,
                    mileage_km=crossing_mileage,
                    tread_ground_truth_mm=threshold,
                    tread_observed_mm=min(
                        tc.tread_max_mm,
                        max(tc.tread_min_mm, threshold + float(rng.normal(0.0, cfg.tread_noise_mm))),
                    ),
                    pressure_true_psi=pressure_true,
                    pressure_observed_psi=min(
                        tc.pressure_max_psi,
                        max(tc.pressure_min_psi, pressure_true + float(rng.normal(0.0, cfg.pressure_noise_psi))),
                    ),
                    temperature_true_c=temperature_true,
                    temperature_observed_c=min(
                        tc.temperature_max_c,
                        max(tc.temperature_min_c, temperature_true + float(rng.normal(0.0, cfg.temperature_noise_c))),
                    ),
                    alignment_status=alignment,
                    baseline_wear_rate_mm_per_1000km=baseline_rate,
                    effective_wear_rate_mm_per_1000km=effective_rate,
                    underinflation=under,
                    overinflation=over,
                    slow_leak=leak,
                    elevated_temperature=elevated,
                    alignment_degradation=alignment_deg,
                )
            )
            crossing_index = len(latent_rows) - 1
            break

        tread -= wear_full
        mileage += delta_km
        timestamp = timestamp + timedelta(hours=delta_km / speed_kmh)
        step += 1

    if crossing_index is None:
        raise RuntimeError(
            f"Run {run_id} did not reach threshold within latent_cap={cfg.latent_cap}; "
            "increase latent_cap or baseline wear rate."
        )

    event_in_observed_window = crossing_index <= int(cfg.max_steps) - 1
    if event_in_observed_window:
        observed_rows = latent_rows[: crossing_index + 1]
    else:
        observed_rows = latent_rows[: int(cfg.max_steps)]

    crossing_mileage_value = latent_rows[crossing_index].mileage_km
    crossing_timestamp_value = latent_rows[crossing_index].timestamp

    # Future segments from latent trajectory, used for future-condition RUL.
    latent_intervals: list[Tuple[float, float]] = []
    for idx in range(len(latent_rows) - 1):
        interval_km = latent_rows[idx + 1].mileage_km - latent_rows[idx].mileage_km
        latent_intervals.append(
            (latent_rows[idx].effective_wear_rate_mm_per_1000km, interval_km)
        )

    records: list[dict[str, Any]] = []
    for idx, row in enumerate(observed_rows):
        future_segments = latent_intervals[idx:]
        rul_km = simulate_future_rul_km(
            row.tread_ground_truth_mm,
            future_segments,
            threshold,
        )
        if math.isnan(rul_km):
            raise RuntimeError(f"Could not compute ground-truth RUL for {run_id} step {row.step_index}")
        rul_km = max(0.0, float(rul_km))

        threshold_reached = bool(row.tread_ground_truth_mm <= threshold + 1e-12)
        if threshold_reached:
            rul_km = 0.0

        if event_in_observed_window:
            observed_event_mileage: Any = crossing_mileage_value
            observed_event_timestamp: Any = pd.Timestamp(crossing_timestamp_value)
        else:
            observed_event_mileage = np.nan
            observed_event_timestamp = pd.NaT

        records.append(
            {
                "run_id": run_id,
                "vehicle_id": vehicle_id,
                "tire_id": tire_id,
                "profile": profile,
                "step_index": int(row.step_index),
                "timestamp": pd.Timestamp(row.timestamp),
                "mileage_km": float(row.mileage_km),
                "tread_depth_mm": float(row.tread_observed_mm),
                "tread_depth_ground_truth_mm": float(row.tread_ground_truth_mm),
                "tire_pressure_psi": float(row.pressure_observed_psi),
                "tire_temperature_c": float(row.temperature_observed_c),
                "alignment_status": row.alignment_status,
                "baseline_wear_rate_mm_per_1000km": float(
                    row.baseline_wear_rate_mm_per_1000km
                ),
                "effective_wear_rate_mm_per_1000km": float(
                    row.effective_wear_rate_mm_per_1000km
                ),
                "rul_km": float(rul_km),
                "threshold_mm": float(threshold),
                "threshold_reached": threshold_reached,
                "event_observed": bool(event_in_observed_window),
                "censored": bool(not event_in_observed_window),
                "observed_event_mileage_km": observed_event_mileage,
                "observed_event_timestamp": observed_event_timestamp,
                "underinflation_episode": bool(row.underinflation),
                "overinflation_episode": bool(row.overinflation),
                "slow_leak_episode": bool(row.slow_leak),
                "elevated_temperature_episode": bool(row.elevated_temperature),
                "alignment_degradation_episode": bool(row.alignment_degradation),
                "data_generator_version": TIRE_DATA_GENERATOR_VERSION,
                "dataset_schema_version": TIRE_DATASET_SCHEMA_VERSION,
            }
        )

    return pd.DataFrame.from_records(records), crossing_index


def generate_tire_dataset(cfg: Optional[TireDataConfig] = None) -> pd.DataFrame:
    """Generate a deterministic synthetic Tire dataset as a DataFrame."""
    config = cfg or TireDataConfig()
    frames: list[pd.DataFrame] = []
    run_index = 0
    for profile in config.profiles:
        for _ in range(int(config.runs_per_profile)):
            frame, _ = _generate_run(run_index, profile, config)
            frames.append(frame)
            run_index += 1

    dataset = pd.concat(frames, ignore_index=True)
    # Normalize boolean columns explicitly for deterministic output.
    bool_columns = [
        "threshold_reached",
        "event_observed",
        "censored",
        "underinflation_episode",
        "overinflation_episode",
        "slow_leak_episode",
        "elevated_temperature_episode",
        "alignment_degradation_episode",
    ]
    for column in bool_columns:
        dataset[column] = dataset[column].astype(bool)
    return dataset


def write_tire_dataset(
    dataset: pd.DataFrame,
    output_path: Path | str = DEFAULT_OUTPUT_PATH,
) -> Path:
    """Write generated Tire dataset to the dedicated Tire CSV path."""
    path = Path(output_path)
    if path.resolve() == BRAKE_TRAINING_DATA_PATH.resolve():
        raise ValueError("Tire generator must not overwrite Brake Pad training data")
    path.parent.mkdir(parents=True, exist_ok=True)
    dataset.to_csv(path, index=False, float_format="%.6f")
    return path


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Generate standalone synthetic Tire training data. "
            "Synthetic benchmark data only; not real-world validated."
        )
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--runs-per-profile", type=int, default=4)
    parser.add_argument(
        "--profiles",
        nargs="+",
        default=list(VALID_PROFILES),
        choices=list(VALID_PROFILES),
    )
    parser.add_argument("--max-steps", type=int, default=400)
    parser.add_argument("--smoke", action="store_true", help="Generate a small smoke dataset")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    runs_per_profile = 1 if args.smoke else args.runs_per_profile
    max_steps = 60 if args.smoke else args.max_steps
    cfg = TireDataConfig(
        seed=args.seed,
        runs_per_profile=runs_per_profile,
        profiles=tuple(args.profiles),
        max_steps=max_steps,
    )
    dataset = generate_tire_dataset(cfg)
    path = write_tire_dataset(dataset, args.output)
    print(
        f"Wrote {len(dataset)} synthetic Tire rows across "
        f"{dataset['run_id'].nunique()} runs to {path}"
    )
    print("SYNTHETIC DATA ONLY: not real-world validated tire-life data.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
