"""Grid inference for the single-mass, one-dimensional replay."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from numbers import Integral
from typing import cast

import numpy as np
from numpy.typing import NDArray

from clocks._replay import Replay
from clocks._support import point_mass_support_mask
from clocks._validation import real_float_array
from clocks.inference import GaussianObservationStats
from clocks.physics import clock_rates_batch
from clocks.types import ClockArray

CENTRE = 1
TWIN_X = 1.0


@dataclass(frozen=True)
class GridPosterior:
    """Probability and support on a grid with mass rows and position columns."""

    x: NDArray[np.float64]
    m: NDArray[np.float64]
    probability: NDArray[np.float64]
    support: NDArray[np.bool_]


def clock_array_of(replay: Replay) -> ClockArray:
    """Reconstruct the clock layout used to record the replay."""
    return ClockArray(
        positions=replay.arrays["clock_positions"],
        track_offset=cast(float, replay.meta["track_offset"]),
    )


def _prior_ranges(replay: Replay) -> tuple[tuple[float, float], tuple[float, float]]:
    (x_low, x_high), (m_low, m_high) = cast(
        Sequence[Sequence[float]], replay.meta["prior_ranges"]
    )
    return (x_low, x_high), (m_low, m_high)


def _support_mask(
    replay: Replay, points: NDArray[np.float64], clocks: ClockArray
) -> NDArray[np.bool_]:
    x_range, m_range = _prior_ranges(replay)
    return point_mass_support_mask(
        points,
        n_masses=1,
        n_dims=1,
        clock_array=clocks,
        position_range=x_range,
        mass_range=m_range,
    )


def _likelihood_and_support(
    replay: Replay,
    n_readings: int,
    channels: Sequence[int],
    points: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.bool_]]:
    observations = replay.arrays["observations"]
    if (
        isinstance(n_readings, bool)
        or not isinstance(n_readings, Integral)
        or not 0 <= n_readings <= len(observations)
    ):
        raise ValueError(
            f"n_readings must be an integer in [0, {len(observations)}], "
            f"got {n_readings!r}"
        )

    indices = list(channels)
    n_clocks = observations.shape[1]
    if not indices or any(
        isinstance(index, bool)
        or not isinstance(index, Integral)
        or not 0 <= index < n_clocks
        for index in indices
    ):
        raise ValueError(
            f"channels must select at least one clock in [0, {n_clocks - 1}], "
            f"got {indices!r}"
        )
    if len(set(indices)) != len(indices):
        raise ValueError(f"channels must be unique, got {indices!r}")

    clocks = clock_array_of(replay)
    support = _support_mask(replay, points, clocks)
    log_likelihood = np.full(len(points), -np.inf)
    if n_readings == 0:
        log_likelihood[support] = 0.0
    elif np.any(support):
        stats = GaussianObservationStats.empty(len(indices))
        for observation in observations[:n_readings, indices]:
            stats = stats.add(observation)

        valid_points = points[support]
        rates = clock_rates_batch(valid_points[:, :1], valid_points[:, 1], clocks)
        noise_std = cast(float, replay.meta["noise_std"])
        log_likelihood[support] = stats.log_likelihood(rates[:, indices], noise_std)
    return log_likelihood, support


def log_likelihood_at(
    replay: Replay,
    n_readings: int,
    channels: Sequence[int],
    points: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Evaluate selected clock readings at (x, M) points on all-clock support."""
    log_likelihood, _ = _likelihood_and_support(
        replay, n_readings, channels, real_float_array("points", points)
    )
    return log_likelihood


def grid_posterior(
    replay: Replay,
    n_readings: int,
    channels: Sequence[int],
    *,
    shape: tuple[int, int] = (581, 801),
) -> GridPosterior:
    """Normalize a posterior on a regular grid covering the entire prior box."""
    if len(shape) != 2 or any(
        not isinstance(size, Integral) or size < 2 for size in shape
    ):
        raise ValueError(
            f"shape must have two integer axes of size >= 2, got {shape!r}"
        )

    nm, nx = shape
    x_range, m_range = _prior_ranges(replay)
    x = np.linspace(*x_range, nx)
    m = np.linspace(*m_range, nm)
    grid_x, grid_m = np.meshgrid(x, m)
    points = np.column_stack((grid_x.ravel(), grid_m.ravel()))
    log_likelihood, support = _likelihood_and_support(
        replay, n_readings, channels, points
    )
    peak = np.max(log_likelihood)
    if not np.isfinite(peak):
        raise ValueError(f"posterior grid {shape!r} has no finite log likelihood")
    probability = np.exp(log_likelihood - peak)
    probability /= probability.sum()
    return GridPosterior(x, m, probability.reshape(shape), support.reshape(shape))


def credible_threshold(post: GridPosterior, mass: float) -> float:
    """Return the probability of the last cell needed to reach the given mass."""
    if not 0.0 < mass <= 1.0:
        raise ValueError(f"credible mass must be in (0, 1], got {mass!r}")
    positive = np.sort(post.probability[post.probability > 0.0])[::-1]
    if mass == 1.0:
        return float(positive[-1])
    index = np.searchsorted(np.cumsum(positive), mass - 1e-12)
    return float(positive[min(index, len(positive) - 1)])


def contour_levels(
    post: GridPosterior, masses: Sequence[float] = (0.9, 0.5)
) -> list[float]:
    """Return ascending, distinct posterior thresholds for contouring."""
    levels = sorted(credible_threshold(post, mass) for mass in masses)
    if len(set(levels)) != len(levels):
        raise ValueError(f"credible masses {masses!r} have coincident thresholds")
    return levels


def grid_steps_per_sd(post: GridPosterior) -> tuple[float, float]:
    """Return marginal standard deviations in units of their grid spacing."""
    x_weights = post.probability.sum(axis=0)
    m_weights = post.probability.sum(axis=1)
    x_mean = x_weights @ post.x
    m_mean = m_weights @ post.m
    x_sd = math.sqrt(x_weights @ (post.x - x_mean) ** 2)
    m_sd = math.sqrt(m_weights @ (post.m - m_mean) ** 2)
    return x_sd / float(post.x[1] - post.x[0]), m_sd / float(post.m[1] - post.m[0])


def twin_of_truth(replay: Replay, x_twin: float = TWIN_X) -> tuple[float, float]:
    """Find the mass at x_twin with the truth's rate at the centre clock."""
    clocks = clock_array_of(replay)
    x_clock = clocks.positions[CENTRE, 0]
    x_truth, m_truth = replay.arrays["true_params"]
    r_truth = math.hypot(x_truth - x_clock, clocks.track_offset)
    r_twin = math.hypot(x_twin - x_clock, clocks.track_offset)
    m_twin = float(m_truth * r_twin / r_truth)
    twin = (x_twin, m_twin)
    if not _support_mask(replay, np.array([twin]), clocks)[0]:
        raise ValueError(f"twin {twin!r} is outside the support")
    return twin
