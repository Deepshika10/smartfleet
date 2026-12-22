"""Standalone reproducible synthetic historical Engine Oil data generator.

Strictly for testing, validation and demonstration. Generated CSV data is
never mixed into API requests or persisted vehicle telemetry.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import math
from pathlib import Path
from typing import Optional, Sequence

import numpy as np
import pandas as pd

import sys

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from ml.oil.oil_config import (
    OIL_DATA_GENERATOR_VERSION,
    OilConfig,
    default_oil_config,
)

DEFAULT_OUTPUT_PATH = Path("ml/data/engine_oil_training_data.csv")
BRAKE_TRAINING_DATA_PATH = Path("ml/data/brake_pad_training_data.csv")

PROFILES = {
    "light": {
        "hours_step": (0.5, 1.5), "mileage_step": (1.0, 3.0),
        "contamination_rate_pct_per_hour": 0.08,
        "viscosity_loss_cst_per_hour": 0.02,
        "temp_offset_c": 0.0,
    },
    "moderate": {
        "hours_step": (1.0, 2.5), "mileage_step": (1.0, 5.0),
        "contamination_rate_pct_per_hour": 0.15,
        "viscosity_loss_cst_per_hour": 0.035,
        "temp_offset_c": 5.0,
    },
    "heavy": {
        "hours_step": (2.0, 4.0), "mileage_step": (3.0, 8.0),
        "contamination_rate_pct_per_hour": 0.25,
        "viscosity_loss_cst_per_hour": 0.05,
        "temp_offset_c": 10.0,
    },
    "aggressive": {
        "hours_step": (3.0, 6.0), "mileage_step": (4.0, 10.0),
        "contamination_rate_pct_per_hour": 0.40,
        "viscosity_loss_cst_per_hour": 0.08,
        "temp_offset_c": 15.0,
    },
}


@dataclass(frozen=True)
class OilDataConfig:
    seed: int = 42
    runs_per_profile: int = 2
    profiles: tuple[str, ...] = tuple(PROFILES.keys())
    max_steps: int = 80
    initial_hours_range: tuple[float, float] = (0.0, 500.0)
    initial_viscosity_range_cst: tuple[float, float] = (11.0, 12.0)
    initial_contamination_range_pct: tuple[float, float] = (0.0, 1.0)
    oil_config: OilConfig = default_oil_config()
    high_temp_probability: float = 0.25
    low_pressure_probability: float = 0.20
    contamination_spike_probability: float = 0.20
    viscosity_breakdown_probability: float = 0.15
    base_timestamp: datetime = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def __post_init__(self) -> None:
        if self.runs_per_profile < 1 or self.max_steps < 2:
            raise ValueError("runs_per_profile and max_steps must be valid")
        if any(p not in PROFILES for p in self.profiles) or not self.profiles:
            raise ValueError("profiles must be non-empty valid profiles")
        if self.base_timestamp.tzinfo is None:
            raise ValueError("base_timestamp must be timezone-aware UTC")


def generate_engine_oil_dataset(cfg: Optional[OilDataConfig] = None) -> pd.DataFrame:
    config = cfg or OilDataConfig()
    tc = config.oil_config
    frames: list[pd.DataFrame] = []
    run_index = 0
    for profile in config.profiles:
        p = PROFILES[profile]
        for _ in range(config.runs_per_profile):
            rng = np.random.default_rng(np.random.SeedSequence([config.seed, run_index]))
            run_id = f"oil_run_{run_index + 1:04d}"
            hours = float(rng.uniform(*config.initial_hours_range))
            mileage = float(rng.uniform(0.0, 40_000.0))
            viscosity = float(rng.uniform(*config.initial_viscosity_range_cst))
            contamination = float(rng.uniform(*config.initial_contamination_range_pct))
            ts = config.base_timestamp + timedelta(days=run_index, seconds=int(rng.integers(0, 86_400)))

            high_temp_active = bool(rng.random() < config.high_temp_probability)
            high_temp_start = int(rng.integers(2, max(3, min(config.max_steps - 1, 30) + 1))) if config.max_steps > 4 else 0
            low_pressure_active = bool(rng.random() < config.low_pressure_probability)
            low_pressure_start = int(rng.integers(2, max(3, min(config.max_steps - 1, 30) + 1))) if config.max_steps > 4 else 0
            contam_spike = bool(rng.random() < config.contamination_spike_probability)
            contam_start = int(rng.integers(2, max(3, min(config.max_steps - 1, 30) + 1))) if config.max_steps > 4 else 0
            visc_break = bool(rng.random() < config.viscosity_breakdown_probability)
            visc_start = int(rng.integers(2, max(3, min(config.max_steps - 1, 30) + 1))) if config.max_steps > 4 else 0

            records: list[dict] = []
            limit_reached = False
            for step in range(config.max_steps):
                hours_step = float(rng.uniform(*p["hours_step"]))
                mileage_step = float(rng.uniform(*p["mileage_step"]))
                hours += hours_step
                mileage += mileage_step
                ts = ts + timedelta(hours=hours_step)

                temp = 95.0 + p["temp_offset_c"] + float(rng.normal(0, 2.5))
                hi_temp = high_temp_active and step >= high_temp_start
                if hi_temp:
                    temp = max(temp, 130.0 + float(rng.normal(0, 3.0)))
                temp = float(min(tc.temperature_high_alert_c + 25, max(-30.0, temp)))

                contam_rate = p["contamination_rate_pct_per_hour"]
                visc_loss_rate = p["viscosity_loss_cst_per_hour"]
                c_spike = contam_spike and step >= contam_start
                v_break = visc_break and step >= visc_start
                effective_contam_rate = contam_rate * (1.0 + (1.5 if c_spike else 0.0)) * (1.0 + max(0, temp - 95.0) / 100.0)
                effective_visc_loss = visc_loss_rate * (1.0 + (1.5 if v_break else 0.0)) * (1.0 + contamination / 100.0)
                contamination = min(100.0, contamination + effective_contam_rate * hours_step + float(rng.normal(0, 0.01)))
                viscosity = max(4.0, viscosity - effective_visc_loss * hours_step + float(rng.normal(0, 0.005)))

                pressure = 4.0 - 0.01 * contamination - 0.01 * max(0.0, temp - 95.0) + float(rng.normal(0, 0.08))
                low_p = low_pressure_active and step >= low_pressure_start
                if low_p:
                    pressure = min(pressure, 1.0 + float(rng.normal(0, 0.08)))
                pressure = float(min(8.0, max(0.0, pressure)))

                contam_margin = max(0.0, tc.contamination_service_limit_pct - contamination)
                visc_margin = max(0.0, viscosity - tc.viscosity_service_limit_cst)
                rem_contam = contam_margin / effective_contam_rate if effective_contam_rate > 0 else math.nan
                rem_visc = visc_margin / effective_visc_loss if effective_visc_loss > 0 else math.nan
                limit_reached = (
                    contamination >= tc.contamination_service_limit_pct
                    or viscosity <= tc.viscosity_service_limit_cst
                )
                records.append(
                    {
                        "run_id": run_id,
                        "vehicle_id": f"OilVehicle-{run_index + 1:04d}",
                        "component_id": f"EngineOil-{run_index + 1:04d}",
                        "profile": profile,
                        "step_index": step,
                        "timestamp": pd.Timestamp(ts),
                        "engine_hours": hours,
                        "mileage_km": mileage,
                        "oil_temperature_c": temp,
                        "oil_viscosity_cst": viscosity,
                        "oil_pressure_bar": pressure,
                        "oil_contamination_pct": contamination,
                        "baseline_contamination_rate_pct_per_hour": contam_rate,
                        "baseline_viscosity_loss_cst_per_hour": visc_loss_rate,
                        "effective_contamination_rate_pct_per_hour": effective_contam_rate,
                        "effective_viscosity_loss_cst_per_hour": effective_visc_loss,
                        "remaining_contamination_hours": rem_contam,
                        "remaining_viscosity_hours": rem_visc,
                        "service_limit_reached": bool(limit_reached),
                        "high_temperature_episode": bool(hi_temp),
                        "low_pressure_episode": bool(low_p),
                        "contamination_spike_episode": bool(c_spike),
                        "viscosity_breakdown_episode": bool(v_break),
                        "data_generator_version": OIL_DATA_GENERATOR_VERSION,
                    }
                )
                if limit_reached:
                    break

            frame = pd.DataFrame.from_records(records)
            frame["censored"] = bool(not limit_reached)
            frames.append(frame)
            run_index += 1
    return pd.concat(frames, ignore_index=True)


def write_engine_oil_dataset(
    dataset: pd.DataFrame, output_path: Path | str = DEFAULT_OUTPUT_PATH
) -> Path:
    path = Path(output_path)
    if path.resolve() == BRAKE_TRAINING_DATA_PATH.resolve():
        raise ValueError("Oil generator must not overwrite Brake Pad training data")
    path.parent.mkdir(parents=True, exist_ok=True)
    dataset.to_csv(path, index=False, float_format="%.6f")
    return path


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Generate synthetic Engine Oil historical data (testing/demo only).")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--runs-per-profile", type=int, default=2)
    parser.add_argument("--max-steps", type=int, default=80)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    args = parser.parse_args(argv)
    df = generate_engine_oil_dataset(
        OilDataConfig(seed=args.seed, runs_per_profile=args.runs_per_profile, max_steps=args.max_steps)
    )
    path = write_engine_oil_dataset(df, args.output)
    print(f"Wrote {len(df)} synthetic Engine Oil rows across {df['run_id'].nunique()} runs to {path}")
    print("SYNTHETIC DATA ONLY: for testing/validation/demo; never mixed into API telemetry.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
