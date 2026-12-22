"""Standalone reproducible synthetic historical Battery data generator.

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

from ml.battery.battery_config import (
    BATTERY_DATA_GENERATOR_VERSION,
    BatteryConfig,
    default_battery_config,
)

DEFAULT_OUTPUT_PATH = Path("ml/data/battery_training_data.csv")
BRAKE_TRAINING_DATA_PATH = Path("ml/data/brake_pad_training_data.csv")

PROFILES = {
    "light": {
        "cycle_step": (0.05, 0.15), "mileage_step": (1.0, 3.0),
        "resistance_growth_mohm_per_efc": 2.0, "temp_offset_c": 0.0,
    },
    "moderate": {
        "cycle_step": (0.08, 0.22), "mileage_step": (1.0, 5.0),
        "resistance_growth_mohm_per_efc": 3.0, "temp_offset_c": 5.0,
    },
    "heavy": {
        "cycle_step": (0.12, 0.30), "mileage_step": (3.0, 8.0),
        "resistance_growth_mohm_per_efc": 4.5, "temp_offset_c": 10.0,
    },
    "aggressive": {
        "cycle_step": (0.18, 0.45), "mileage_step": (4.0, 10.0),
        "resistance_growth_mohm_per_efc": 6.0, "temp_offset_c": 15.0,
    },
}


@dataclass(frozen=True)
class BatteryDataConfig:
    seed: int = 42
    runs_per_profile: int = 2
    profiles: tuple[str, ...] = tuple(PROFILES.keys())
    max_steps: int = 80
    initial_cycles_range: tuple[float, float] = (0.0, 500.0)
    initial_resistance_range_mohm: tuple[float, float] = (43.0, 46.0)
    initial_soc_range_pct: tuple[float, float] = (70.0, 95.0)
    battery_config: BatteryConfig = default_battery_config()
    high_temp_probability: float = 0.20
    low_temp_probability: float = 0.10
    voltage_sag_probability: float = 0.15
    resistance_acceleration_probability: float = 0.15
    base_timestamp: datetime = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def __post_init__(self) -> None:
        if self.runs_per_profile < 1 or self.max_steps < 2:
            raise ValueError("runs_per_profile and max_steps must be valid")
        if any(p not in PROFILES for p in self.profiles) or not self.profiles:
            raise ValueError("profiles must be non-empty valid profiles")
        if self.base_timestamp.tzinfo is None:
            raise ValueError("base_timestamp must be timezone-aware UTC")


def generate_battery_dataset(cfg: Optional[BatteryDataConfig] = None) -> pd.DataFrame:
    config = cfg or BatteryDataConfig()
    bc = config.battery_config
    frames: list[pd.DataFrame] = []
    run_index = 0
    for profile in config.profiles:
        p = PROFILES[profile]
        for _ in range(config.runs_per_profile):
            rng = np.random.default_rng(np.random.SeedSequence([config.seed, run_index]))
            run_id = f"battery_run_{run_index + 1:04d}"
            cycles = float(rng.uniform(*config.initial_cycles_range))
            resistance = float(rng.uniform(*config.initial_resistance_range_mohm))
            initial_resistance = resistance
            soc = float(rng.uniform(*config.initial_soc_range_pct))
            mileage = float(rng.uniform(0.0, 40_000.0))
            ts = config.base_timestamp + timedelta(days=run_index, seconds=int(rng.integers(0, 86_400)))

            def episode_start() -> int:
                if config.max_steps <= 4:
                    return 0
                return int(rng.integers(2, max(3, min(config.max_steps - 1, 30) + 1)))

            high_temp = bool(rng.random() < config.high_temp_probability)
            high_temp_start = episode_start()
            low_temp = bool(rng.random() < config.low_temp_probability)
            low_temp_start = episode_start()
            voltage_sag = bool(rng.random() < config.voltage_sag_probability)
            voltage_sag_start = episode_start()
            res_accel = bool(rng.random() < config.resistance_acceleration_probability)
            res_accel_start = episode_start()

            records: list[dict] = []
            eol_reached = False
            for step in range(config.max_steps):
                delta_cycles = float(rng.uniform(*p["cycle_step"]))
                cycles += delta_cycles
                mileage += float(rng.uniform(*p["mileage_step"]))
                # Synthetic time advances roughly with cycle throughput (hours).
                ts = ts + timedelta(hours=max(0.1, delta_cycles * 24.0))

                temp = 25.0 + p["temp_offset_c"] + float(rng.normal(0, 1.5))
                hi_temp = high_temp and step >= high_temp_start
                lo_temp = low_temp and step >= low_temp_start
                if hi_temp:
                    temp = max(temp, 48.0 + float(rng.normal(0, 1.5)))
                if lo_temp:
                    temp = min(temp, -5.0 + float(rng.normal(0, 1.0)))
                temp = float(min(100.0, max(-20.0, temp)))

                effective_growth = p["resistance_growth_mohm_per_efc"]
                accel = res_accel and step >= res_accel_start
                if accel:
                    effective_growth *= 1.8
                effective_growth *= 1.0 + max(0.0, temp - 25.0) / 100.0
                resistance = max(
                    initial_resistance,
                    resistance + effective_growth * delta_cycles + float(rng.normal(0, 0.02)),
                )

                # Deterministic simplified SoC cycling.
                soc = soc - float(rng.uniform(2.0, 8.0)) * delta_cycles
                if soc < 25.0:
                    soc = 92.0 + float(rng.normal(0, 1.0))
                soc = float(min(100.0, max(0.0, soc)))

                voltage = (
                    300.0
                    + 1.2 * soc
                    - 0.4 * (resistance - initial_resistance)
                    - 0.3 * max(0.0, temp - 25.0)
                    + float(rng.normal(0, 0.8))
                )
                sag = voltage_sag and step >= voltage_sag_start
                if sag:
                    voltage -= 35.0
                voltage = float(max(0.0, voltage))

                margin = max(0.0, bc.resistance_eol_mohm - resistance)
                remaining_cycles = margin / effective_growth if effective_growth > 0 else math.nan
                eol_reached = resistance >= bc.resistance_eol_mohm
                records.append(
                    {
                        "run_id": run_id,
                        "vehicle_id": f"BatteryVehicle-{run_index + 1:04d}",
                        "component_id": f"Battery-{run_index + 1:04d}",
                        "profile": profile,
                        "step_index": step,
                        "timestamp": pd.Timestamp(ts),
                        "charge_cycles": cycles,
                        "mileage_km": mileage,
                        "state_of_charge_pct": soc,
                        "battery_temperature_c": temp,
                        "internal_resistance_mohm": resistance,
                        "voltage_v": voltage,
                        "baseline_resistance_growth_mohm_per_efc": p["resistance_growth_mohm_per_efc"],
                        "effective_resistance_growth_mohm_per_efc": effective_growth,
                        "remaining_cycles_to_eol": remaining_cycles,
                        "resistance_eol_reached": bool(eol_reached),
                        "high_temperature_episode": bool(hi_temp),
                        "low_temperature_episode": bool(lo_temp),
                        "voltage_sag_episode": bool(sag),
                        "resistance_acceleration_episode": bool(accel),
                        "data_generator_version": BATTERY_DATA_GENERATOR_VERSION,
                    }
                )
                if eol_reached:
                    break

            frame = pd.DataFrame.from_records(records)
            frame["censored"] = bool(not eol_reached)
            frames.append(frame)
            run_index += 1
    return pd.concat(frames, ignore_index=True)


def write_battery_dataset(
    dataset: pd.DataFrame, output_path: Path | str = DEFAULT_OUTPUT_PATH
) -> Path:
    path = Path(output_path)
    if path.resolve() == BRAKE_TRAINING_DATA_PATH.resolve():
        raise ValueError("Battery generator must not overwrite Brake Pad training data")
    path.parent.mkdir(parents=True, exist_ok=True)
    dataset.to_csv(path, index=False, float_format="%.6f")
    return path


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Generate synthetic Battery historical data (testing/demo only).")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--runs-per-profile", type=int, default=2)
    parser.add_argument("--max-steps", type=int, default=80)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    args = parser.parse_args(argv)
    df = generate_battery_dataset(
        BatteryDataConfig(seed=args.seed, runs_per_profile=args.runs_per_profile, max_steps=args.max_steps)
    )
    path = write_battery_dataset(df, args.output)
    print(f"Wrote {len(df)} synthetic Battery rows across {df['run_id'].nunique()} runs to {path}")
    print("SYNTHETIC DATA ONLY: for testing/validation/demo; never mixed into API telemetry.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
