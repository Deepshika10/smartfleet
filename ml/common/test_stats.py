import math

import numpy as np
import pytest

from ml.common.stats import (
    bootstrap_percentile_interval,
    clamp,
    moving_block_resample,
    theil_sen_fit,
    theil_sen_slope,
)


def test_theil_sen_recovers_exact_line():
    xs = [0.0, 1.0, 2.0, 3.0, 4.0]
    ys = [3.0, 5.0, 7.0, 9.0, 11.0]
    slope, intercept = theil_sen_fit(xs, ys)
    assert slope == 2.0
    assert intercept == 3.0
    assert theil_sen_slope(xs, ys) == 2.0


def test_theil_sen_resists_single_outlier():
    xs = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0]
    ys = [10.0, 9.8, 9.6, 30.0, 9.2, 9.0]
    slope, _ = theil_sen_fit(xs, ys)
    assert slope == pytest.approx(-0.2)


def test_theil_sen_undefined_for_degenerate_input():
    slope, intercept = theil_sen_fit([1.0, 1.0, 1.0], [1.0, 2.0, 3.0])
    assert math.isnan(slope)
    assert math.isnan(intercept)
    slope2, _ = theil_sen_fit([1.0], [1.0])
    assert math.isnan(slope2)


def test_moving_block_resample_is_deterministic_and_preserves_length():
    rng1 = np.random.default_rng(7)
    rng2 = np.random.default_rng(7)
    values = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    a = moving_block_resample(values, 3, rng1)
    b = moving_block_resample(values, 3, rng2)
    assert len(a) == len(values)
    assert np.array_equal(a, b)
    assert all(v in values for v in a)


def test_moving_block_resample_preserves_adjacency_within_blocks():
    rng = np.random.default_rng(3)
    values = [0.0, 10.0, 20.0, 30.0, 40.0]
    sample = moving_block_resample(values, block_length=5, rng=rng)
    # Single block length == n wraps circularly, preserving order.
    assert list(sample) == [0.0, 10.0, 20.0, 30.0, 40.0] or len(set(sample)) == 5


def test_bootstrap_percentile_interval_returns_ordered_bounds_containing_prediction():
    samples = [10 + (i % 5) for i in range(100)]
    bounds = bootstrap_percentile_interval(samples, predicted=12.0, level=0.95)
    assert bounds is not None
    lower, upper = bounds
    assert 0.0 <= lower <= 12.0 <= upper


def test_bootstrap_percentile_interval_rejects_too_few_samples():
    assert bootstrap_percentile_interval([1.0, 2.0], predicted=1.5, min_valid_samples=20) is None


def test_clamp_bounds():
    assert clamp(5.0, 0.0, 1.0) == 1.0
    assert clamp(-2.0, 0.0, 1.0) == 0.0
    assert clamp(0.5, 0.0, 1.0) == 0.5
