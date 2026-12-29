"""Small, dependency-free statistical helpers used by the metrics layer."""

from __future__ import annotations

import math
from typing import Iterable, Sequence


def gini(values: Sequence[float]) -> float:
    """Gini coefficient of a non-negative distribution (0 = equal)."""
    xs = sorted(float(v) for v in values if v > 0)
    n = len(xs)
    if n == 0:
        return 0.0
    total = sum(xs)
    if total <= 0:
        return 0.0
    weighted = sum((i + 1) * x for i, x in enumerate(xs))
    return max(0.0, min(1.0, (2 * weighted - (n + 1) * total) / (n * total)))


def lorenz_points(values: Sequence[float], samples: int = 50) -> list[list[float]]:
    """Return (cumulative share of contributors, cumulative share of commits)."""
    xs = sorted((float(v) for v in values if v > 0))
    total = sum(xs)
    if not xs or total <= 0:
        return [[0.0, 0.0], [1.0, 1.0]]
    points: list[list[float]] = [[0.0, 0.0]]
    running = 0.0
    for i, x in enumerate(xs, start=1):
        running += x
        if i == len(xs) or i % max(1, len(xs) // samples) == 0:
            points.append([round(i / len(xs), 4), round(running / total, 4)])
    if points[-1] != [1.0, 1.0]:
        points.append([1.0, 1.0])
    return points


def bus_factor(values: Sequence[float], threshold: float = 0.5) -> int:
    """Number of contributors needed to reach ``threshold`` of the total."""
    xs = sorted((float(v) for v in values if v > 0), reverse=True)
    total = sum(xs)
    if total <= 0:
        return 0
    running = 0.0
    for index, value in enumerate(xs, start=1):
        running += value
        if running >= threshold * total:
            return index
    return len(xs)


def shares(values: Sequence[float], top_n: int) -> float:
    xs = sorted((float(v) for v in values if v > 0), reverse=True)
    total = sum(xs)
    if total <= 0:
        return 0.0
    return round(sum(xs[:top_n]) / total, 4)


def median(values: Iterable[float]) -> float:
    xs = sorted(float(v) for v in values)
    if not xs:
        return 0.0
    mid = len(xs) // 2
    if len(xs) % 2:
        return xs[mid]
    return (xs[mid - 1] + xs[mid]) / 2


def percentile(values: Sequence[float], p: float) -> float:
    """Linear-interpolation percentile (``p`` in [0, 100])."""
    xs = sorted(float(v) for v in values)
    if not xs:
        return 0.0
    if len(xs) == 1:
        return xs[0]
    rank = (p / 100.0) * (len(xs) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return xs[int(rank)]
    return xs[low] + (xs[high] - xs[low]) * (rank - low)


def robust_z_scores(values: Sequence[float]) -> list[float]:
    """Modified z-scores based on the median absolute deviation."""
    xs = [float(v) for v in values]
    if not xs:
        return []
    med = median(xs)
    deviations = [abs(x - med) for x in xs]
    mad = median(deviations)
    if mad > 0:
        return [0.6745 * (x - med) / mad for x in xs]
    # Fallback to the standard score when the MAD degenerates.
    mean = sum(xs) / len(xs)
    var = sum((x - mean) ** 2 for x in xs) / len(xs)
    std = math.sqrt(var)
    if std == 0:
        return [0.0 for _ in xs]
    return [(x - mean) / std for x in xs]


def linear_slope(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Least-squares slope of ``ys`` over ``xs`` (0 when undefined)."""
    n = min(len(xs), len(ys))
    if n < 2:
        return 0.0
    mean_x = sum(xs[:n]) / n
    mean_y = sum(ys[:n]) / n
    denom = sum((x - mean_x) ** 2 for x in xs[:n])
    if denom == 0:
        return 0.0
    numer = sum((xs[i] - mean_x) * (ys[i] - mean_y) for i in range(n))
    return numer / denom


def clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))
