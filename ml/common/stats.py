"""Shared robust trend and bootstrap utilities.

Moving-block residual bootstrap is used for time-series trends: residuals
from a robust linear fit are resampled in circular blocks and added back to
the fitted trend, preserving local temporal ordering better than point-wise
resampling of individual observations.
"""

from __future__ import annotations

import math
from typing import Optional, Sequence

import numpy as np


def theil_sen_fit(xs: Sequence[float], ys: Sequence[float]) -> tuple[float, float]:
    """Return (slope, intercept) robust linear fit. Returns (nan, nan) if undefined."""
    if len(xs) != len(ys) or len(xs) < 2:
        return math.nan, math.nan
    slopes: list[float] = []
    n = len(xs)
    for i in range(n):
        for j in range(i + 1, n):
            dx = float(xs[j]) - float(xs[i])
            if abs(dx) <= 1e-12:
                continue
            dy = float(ys[j]) - float(ys[i])
            if math.isfinite(dx) and math.isfinite(dy):
                slopes.append(dy / dx)
    if not slopes:
        return math.nan, math.nan
    slope = float(np.median(slopes))
    intercept = float(np.median([float(y) - slope * float(x) for x, y in zip(xs, ys)]))
    return slope, intercept


def theil_sen_slope(xs: Sequence[float], ys: Sequence[float]) -> float:
    return theil_sen_fit(xs, ys)[0]


def moving_block_resample(
    values: Sequence[float],
    block_length: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Circular moving-block bootstrap resample returning an array of len(values)."""
    arr = np.asarray(values, dtype=float)
    n = len(arr)
    if n == 0:
        return arr.copy()
    block = max(1, min(int(block_length), n))
    out: list[float] = []
    while len(out) < n:
        start = int(rng.integers(0, n))
        for offset in range(block):
            if len(out) >= n:
                break
            out.append(float(arr[(start + offset) % n]))
    return np.asarray(out, dtype=float)


def bootstrap_percentile_interval(
    samples: Sequence[float],
    *,
    predicted: float,
    level: float = 0.95,
    min_valid_samples: int = 20,
) -> Optional[tuple[float, float]]:
    """Return percentile interval for actual RUL samples, or None if too few.

    Callers must already reject zero/negative degradation-rate samples when
    producing `samples`. Output is non-negative and contains the point estimate.
    """
    clean = [float(v) for v in samples if math.isfinite(float(v)) and float(v) >= 0]
    if len(clean) < min_valid_samples:
        return None
    alpha = (1.0 - level) / 2.0
    lower = float(np.percentile(clean, alpha * 100.0))
    upper = float(np.percentile(clean, (1.0 - alpha) * 100.0))
    lower = max(0.0, min(lower, float(predicted)))
    upper = max(lower, max(upper, float(predicted)))
    return lower, upper


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))
