import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ml.data.generate_tire_training_data import (
    BRAKE_TRAINING_DATA_PATH,
    DEFAULT_OUTPUT_PATH,
    TireDataConfig,
    generate_tire_dataset,
    simulate_future_rul_km,
    write_tire_dataset,
)
from ml.tire.tire_config import TireConfig


def smoke_config(**overrides) -> TireDataConfig:
    values = dict(
        seed=7,
        runs_per_profile=1,
        profiles=("aggressive",),
        max_steps=30,
    )
    values.update(overrides)
    return TireDataConfig(**values)


def test_reproducible_for_same_seed_and_differs_for_different_seed():
    df1 = generate_tire_dataset(smoke_config(seed=101))
    df2 = generate_tire_dataset(smoke_config(seed=101))
    df3 = generate_tire_dataset(smoke_config(seed=202))
    pd.testing.assert_frame_equal(df1, df2)
    assert not df1.equals(df3)


def test_loads_all_four_profiles_with_independent_runs():
    cfg = smoke_config(
        seed=11,
        profiles=("light", "moderate", "heavy", "aggressive"),
        runs_per_profile=2,
        max_steps=20,
    )
    df = generate_tire_dataset(cfg)
    assert set(df["profile"]) == {"light", "moderate", "heavy", "aggressive"}
    assert df["run_id"].nunique() == 8
    run_profile = df.groupby("run_id")["profile"].nunique()
    assert (run_profile == 1).all()
    run_counts = df.groupby("profile")["run_id"].nunique()
    assert (run_counts == 2).all()
    # Different runs have different starting conditions/mileage.
    first_rows = df.groupby("run_id").first()
    assert first_rows["mileage_km"].nunique() == len(first_rows)
    assert first_rows["tread_depth_ground_truth_mm"].nunique() > 1


def test_distance_based_degradation_and_profile_rates():
    common = dict(
        seed=99,
        runs_per_profile=1,
        max_steps=40,
        pressure_episode_weights=(0.0, 0.0, 0.0),
        elevated_temperature_probability=0.0,
        alignment_degradation_probability=0.0,
        wear_rate_noise_cv=0.0,
        initial_tread_range_mm=(9.0, 9.0),
    )
    light = generate_tire_dataset(
        TireDataConfig(profiles=("light",), **common)
    )
    heavy = generate_tire_dataset(
        TireDataConfig(profiles=("heavy",), **common)
    )
    aggressive = generate_tire_dataset(
        TireDataConfig(profiles=("aggressive",), **common)
    )
    assert aggressive["effective_wear_rate_mm_per_1000km"].mean() > heavy[
        "effective_wear_rate_mm_per_1000km"
    ].mean()
    assert heavy["effective_wear_rate_mm_per_1000km"].mean() > light[
        "effective_wear_rate_mm_per_1000km"
    ].mean()

    # Every observed ground-truth decrement matches effective rate * distance.
    for frame in (light, heavy, aggressive):
        for _, run in frame.groupby("run_id"):
            run = run.sort_values("step_index")
            deltas = run["mileage_km"].diff().dropna()
            decrements = -run["tread_depth_ground_truth_mm"].diff().dropna()
            assert (deltas > 0).all()
            assert (decrements >= 0).all()
            expected = (
                run["effective_wear_rate_mm_per_1000km"].iloc[:-1].to_numpy()
                / 1000.0
                * deltas.to_numpy()
            )
            np.testing.assert_allclose(decrements.to_numpy(), expected, rtol=1e-6, atol=1e-9)


def test_ground_truth_rul_simulates_future_condition_trajectory():
    # Current rate is low, but future segment 2 is high: RUL must follow the
    # known future trajectory rather than instant-rate extrapolation.
    rul = simulate_future_rul_km(
        1.8,
        [(0.5, 100.0), (2.0, 100.0)],
        threshold_mm=1.6,
    )
    assert rul == pytest.approx(175.0)
    naive_instant_rate = (1.8 - 1.6) / 0.5 * 1000.0
    assert rul < naive_instant_rate

    assert simulate_future_rul_km(1.6, [(1.0, 100.0)], 1.6) == 0.0
    assert simulate_future_rul_km(1.5, [(1.0, 100.0)], 1.6) == 0.0
    assert np.isnan(simulate_future_rul_km(2.0, [(1.0, 10.0)], 1.6))


def test_event_runs_have_threshold_and_exact_rul_labels():
    cfg = TireDataConfig(
        seed=5,
        runs_per_profile=1,
        profiles=("aggressive",),
        max_steps=1000,
        initial_tread_range_mm=(7.0, 7.0),
    )
    df = generate_tire_dataset(cfg)
    assert df["event_observed"].all()
    assert not df["censored"].any()
    assert not df["threshold_reached"].iloc[:-1].any()
    assert df["threshold_reached"].iloc[-1]
    assert df["rul_km"].iloc[-1] == 0.0
    assert (df["rul_km"] >= 0).all()
    assert (df["tread_depth_ground_truth_mm"] > 1.6).iloc[:-1].all()
    assert df["tread_depth_ground_truth_mm"].iloc[-1] == pytest.approx(1.6)
    # For an observed event, RUL equals remaining latent distance to crossing.
    event_mileage = df["observed_event_mileage_km"].iloc[0]
    expected_rul = event_mileage - df["mileage_km"]
    np.testing.assert_allclose(df["rul_km"].to_numpy(), expected_rul.to_numpy(), atol=1e-6)


def test_runs_ending_above_threshold_are_right_censored():
    cfg = TireDataConfig(
        seed=3,
        runs_per_profile=2,
        profiles=("light",),
        max_steps=10,
        initial_tread_range_mm=(8.5, 9.0),
    )
    df = generate_tire_dataset(cfg)
    assert df["censored"].all()
    assert not df["event_observed"].any()
    assert not df["threshold_reached"].any()
    assert (df["tread_depth_ground_truth_mm"] > 1.6).all()
    assert (df["rul_km"] > 0).all()
    assert df["observed_event_mileage_km"].isna().all()
    assert df["observed_event_timestamp"].isna().all()
    assert (df["rul_km"] >= 0).all()


def test_abnormal_episodes_are_labelled_separately():
    cfg = TireDataConfig(
        seed=42,
        runs_per_profile=2,
        profiles=("light", "moderate", "heavy", "aggressive"),
        max_steps=80,
    )
    df = generate_tire_dataset(cfg)
    for column in (
        "underinflation_episode",
        "overinflation_episode",
        "slow_leak_episode",
        "elevated_temperature_episode",
        "alignment_degradation_episode",
    ):
        assert column in df.columns
        assert df[column].sum() > 0, f"expected at least one {column} row"

    # Pressure-related episodes are distinct per row.
    pressure_flags = df[
        ["underinflation_episode", "overinflation_episode", "slow_leak_episode"]
    ].sum(axis=1)
    assert (pressure_flags <= 1).all()
    assert df.loc[df["underinflation_episode"], "tire_pressure_psi"].mean() < 32.0
    assert df.loc[df["overinflation_episode"], "tire_pressure_psi"].mean() > 32.0
    assert df.loc[df["elevated_temperature_episode"], "tire_temperature_c"].mean() > 80.0
    assert set(
        df.loc[df["alignment_degradation_episode"], "alignment_status"]
    ).issubset({"SUSPECT", "MISALIGNED"})
    assert (
        df.loc[df["alignment_degradation_episode"], "alignment_status"] != "OK"
    ).all()
    assert (
        df.loc[~df["alignment_degradation_episode"], "alignment_status"] == "OK"
    ).all()


def test_abnormal_episode_factors_increase_effective_wear():
    no_episode = generate_tire_dataset(
        TireDataConfig(
            seed=12,
            runs_per_profile=1,
            profiles=("moderate",),
            max_steps=1000,
            pressure_episode_weights=(0.0, 0.0, 0.0),
            elevated_temperature_probability=0.0,
            alignment_degradation_probability=0.0,
            wear_rate_noise_cv=0.0,
            tread_noise_mm=0.0,
            pressure_noise_psi=0.0,
            temperature_noise_c=0.0,
        )
    )
    suspect = generate_tire_dataset(
        TireDataConfig(
            seed=12,
            runs_per_profile=1,
            profiles=("moderate",),
            max_steps=1000,
            pressure_episode_weights=(0.0, 0.0, 0.0),
            elevated_temperature_probability=0.0,
            alignment_degradation_probability=1.0,
            wear_rate_noise_cv=0.0,
            tread_noise_mm=0.0,
            pressure_noise_psi=0.0,
            temperature_noise_c=0.0,
        )
    )
    base_rate = no_episode["baseline_wear_rate_mm_per_1000km"].iloc[0]
    # Misaligned rows have a strictly higher effective wear rate than baseline.
    misaligned = suspect[suspect["alignment_status"] == "MISALIGNED"]
    assert len(misaligned) > 0
    assert (misaligned["effective_wear_rate_mm_per_1000km"] > base_rate).all()
    assert (no_episode["alignment_status"] == "OK").all()
    assert misaligned["effective_wear_rate_mm_per_1000km"].mean() > (
        no_episode["effective_wear_rate_mm_per_1000km"].mean() * 1.2
    )
    # Baseline pressure/temperature variation keeps no-episode rates near baseline.
    assert np.allclose(
        no_episode["effective_wear_rate_mm_per_1000km"],
        base_rate,
        rtol=0.05,
    )


def test_physical_bounds_irregular_sampling_and_utc_timestamps():
    df = generate_tire_dataset(smoke_config(seed=8, profiles=("moderate",), max_steps=40))
    assert df["tread_depth_mm"].between(0.0, 12.0).all()
    assert df["tread_depth_ground_truth_mm"].between(0.0, 12.0).all()
    assert df["tire_pressure_psi"].between(20.0, 50.0).all()
    assert df["tire_temperature_c"].between(-20.0, 120.0).all()
    assert (df["mileage_km"] >= 0).all()
    assert (df["rul_km"] >= 0).all()
    assert df["rul_km"].notna().all()
    assert set(df["alignment_status"]).issubset({"OK", "SUSPECT", "MISALIGNED"})
    assert str(df["timestamp"].dt.tz) == "UTC"

    for _, run in df.groupby("run_id"):
        run = run.sort_values("step_index")
        diffs = run["mileage_km"].diff().dropna()
        assert len(diffs) > 0
        assert diffs.nunique() > 1  # irregular mileage increments
        assert run["timestamp"].is_monotonic_increasing
        assert (run["timestamp"].diff().dropna() > pd.Timedelta(0)).all()


def test_write_to_dedicated_path_does_not_modify_brake_dataset(tmp_path):
    assert DEFAULT_OUTPUT_PATH != BRAKE_TRAINING_DATA_PATH
    assert "tire_training_data" in str(DEFAULT_OUTPUT_PATH)
    before = (
        hashlib.sha256(BRAKE_TRAINING_DATA_PATH.read_bytes()).hexdigest()
        if BRAKE_TRAINING_DATA_PATH.exists()
        else None
    )
    df = generate_tire_dataset(smoke_config(seed=13))
    out = write_tire_dataset(df, tmp_path / "tire_training_data.csv")
    assert out.exists()
    reloaded = pd.read_csv(out)
    assert len(reloaded) == len(df)
    assert {"run_id", "rul_km", "censored", "threshold_reached"}.issubset(reloaded.columns)
    after = (
        hashlib.sha256(BRAKE_TRAINING_DATA_PATH.read_bytes()).hexdigest()
        if BRAKE_TRAINING_DATA_PATH.exists()
        else None
    )
    assert before == after

    with pytest.raises(ValueError):
        write_tire_dataset(df, BRAKE_TRAINING_DATA_PATH)


def test_custom_threshold_used_for_labels():
    cfg = TireDataConfig(
        seed=21,
        runs_per_profile=1,
        profiles=("aggressive",),
        max_steps=1000,
        tread_threshold_mm=2.5,
        tire_config=TireConfig(min_safe_tread_mm=1.6),
    )
    df = generate_tire_dataset(cfg)
    assert (df["threshold_mm"] == 2.5).all()
    assert df["tread_depth_ground_truth_mm"].iloc[-1] == pytest.approx(2.5)
    assert df["threshold_reached"].iloc[-1]
    assert df["rul_km"].iloc[-1] == 0.0
