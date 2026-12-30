"""Draw the density replay's twin profiles, point impostor, and final cloud."""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import cast

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.figure import Figure
from numpy.typing import NDArray
from scipy.optimize import least_squares

from clocks._figures import PROFILE_POINTS, _gaussian_profiles
from clocks._grid_posterior import clock_array_of
from clocks._replay import Replay
from clocks._style import Palette
from clocks.physics import (
    PhysicsDomainError,
    clock_rates,
    clock_rates_density_gaussian,
    time_dilation_factor,
)
from clocks.types import MassConfig

TWIN_PROFILE = (1.495, 1.0, 0.0191)
TWIN_PROFILES_SIZE = (7.5, 5.4)
POINT_COMPARISON_SIZE = (7.5, 4.2)
RIDGE_SIZE = (7.5, 4.2)

_POINT_FIT_TOL = 1e-14
_POINT_GRAD_LIMIT = 1e-6
_POINT_POLISH_STEPS = 8
_POINT_POLISH_MAX_RELATIVE_MOVE = 1e-6
_STEM_OFFSET = 0.22


@dataclass(frozen=True)
class PointImpostor:
    """Best-fitting single point mass against the density replay's noise-free rates."""

    position: float
    mass: float
    truth_position: float
    truth_mass: float
    x_range: tuple[float, float]
    clock_x: NDArray[np.float64]
    point_gaps: NDArray[np.float64]
    twin_gaps: NDArray[np.float64]
    point_joint_gap: float
    twin_joint_gap: float
    n_observations: int


def _profile_rates(replay: Replay) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    clocks = clock_array_of(replay)
    truth = clock_rates_density_gaussian(replay.arrays["true_params"], clocks)
    twin = clock_rates_density_gaussian(np.array(TWIN_PROFILE), clocks)
    return truth, twin


def twin_gaps(replay: Replay) -> NDArray[np.float64]:
    """Return twin minus truth rates at each clock in observation-noise units."""
    truth, twin = _profile_rates(replay)
    return (twin - truth) / cast(float, replay.meta["noise_std"])


def joint_gap(replay: Replay) -> float:
    """Return the Euclidean distance between the predicted rates in noise units."""
    return float(np.linalg.norm(twin_gaps(replay)))


def _point_jacobian(
    params: NDArray[np.float64],
    clock_x: NDArray[np.float64],
    track_offset: float,
    noise_std: float,
) -> NDArray[np.float64]:
    """Return the (n_clocks, 2) analytic Jacobian of normalized point-mass residuals."""
    x0, mass = float(params[0]), float(params[1])
    diff = np.asarray(clock_x, dtype=np.float64) - x0
    distance = np.hypot(diff, float(track_offset))
    potential = -mass / distance
    rate = time_dilation_factor(potential)
    d_x0 = -mass * diff / (noise_std * distance**3 * rate)
    d_mass = -1.0 / (noise_std * distance * rate)
    return np.column_stack((d_x0, d_mass))


def _polish_point_fit(
    residuals: Callable[[NDArray[np.float64]], NDArray[np.float64]],
    jacobian: Callable[[NDArray[np.float64]], NDArray[np.float64]],
    x: NDArray[np.float64],
    position_scale: float,
) -> NDArray[np.float64]:
    """Take up to ``_POINT_POLISH_STEPS`` capped Gauss-Newton steps.

    Accepts a step only while the candidate stays within
    ``_POINT_POLISH_MAX_RELATIVE_MOVE * position_scale`` in position and
    ``_POINT_POLISH_MAX_RELATIVE_MOVE * |start[1]|`` in mass from the starting
    point, and strictly reduces ``max |J^T r|``.
    """
    if not (math.isfinite(position_scale) and position_scale > 0.0):
        raise ValueError(
            f"position_scale must be finite and positive, got {position_scale!r}"
        )
    start = np.asarray(x, dtype=np.float64).copy()
    max_move = np.array(
        [
            _POINT_POLISH_MAX_RELATIVE_MOVE * position_scale,
            _POINT_POLISH_MAX_RELATIVE_MOVE * abs(start[1]),
        ],
        dtype=np.float64,
    )
    current = start.copy()
    res = residuals(current)
    jac = jacobian(current)
    best_grad = float(np.max(np.abs(jac.T @ res)))
    for _ in range(_POINT_POLISH_STEPS):
        step = np.linalg.lstsq(jac, -res, rcond=None)[0]
        candidate = current + step
        if not np.all(np.isfinite(candidate)) or np.any(
            np.abs(candidate - start) > max_move
        ):
            break
        # Staying within the relative move cap of a nonnegative mass start keeps
        # mass >= 0, so MassConfig cannot raise for a negative mass here;
        # only PhysicsDomainError (e.g. crossing the weak-field limit) can.
        try:
            cand_res = residuals(candidate)
            cand_jac = jacobian(candidate)
        except PhysicsDomainError:
            break
        cand_grad = float(np.max(np.abs(cand_jac.T @ cand_res)))
        if not cand_grad < best_grad:
            break
        current = candidate
        res = cand_res
        jac = cand_jac
        best_grad = cand_grad
    return current


def fit_point_impostor(replay: Replay) -> PointImpostor:
    """Fit a single point mass to the replay's noise-free Gaussian-blob rates."""
    clocks = clock_array_of(replay)
    truth_rates, twin_rates = _profile_rates(replay)
    mu, sigma, amplitude = (float(value) for value in replay.arrays["true_params"])
    truth_mass = amplitude * sigma * math.sqrt(2.0 * math.pi)
    x_low, x_high = (
        float(value)
        for value in cast(Sequence[Sequence[float]], replay.meta["prior_ranges"])[0]
    )
    noise_std = cast(float, replay.meta["noise_std"])
    clock_x = clocks.positions[:, 0].copy()

    def residuals(params: NDArray[np.float64]) -> NDArray[np.float64]:
        rates = clock_rates(
            MassConfig(np.array([[params[0]]]), np.array([params[1]])),
            clocks,
        )
        return (rates - truth_rates) / noise_std

    def jacobian(params: NDArray[np.float64]) -> NDArray[np.float64]:
        return _point_jacobian(params, clock_x, clocks.track_offset, noise_std)

    result = least_squares(
        residuals,
        x0=np.array([mu, truth_mass], dtype=np.float64),
        jac=jacobian,
        bounds=([x_low, 0.0], [x_high, np.inf]),
        xtol=_POINT_FIT_TOL,
        ftol=_POINT_FIT_TOL,
        gtol=_POINT_FIT_TOL,
    )
    if not result.success:
        raise ValueError(f"point-mass fit did not converge: {result.message}")
    # TRF's cost-based acceptance stalls on rounding noise; polish the gradient.
    polished = _polish_point_fit(residuals, jacobian, result.x, x_high - x_low)
    position, mass = float(polished[0]), float(polished[1])
    if not (x_low < position < x_high):
        raise ValueError(
            f"fitted point-mass position {position!r} is not strictly inside "
            f"({x_low!r}, {x_high!r})"
        )
    if not (math.isfinite(mass) and mass > 0.0):
        raise ValueError(f"fitted point-mass mass {mass!r} must be positive")

    point_rates = clock_rates(
        MassConfig(
            np.array([[position]], dtype=np.float64),
            np.array([mass], dtype=np.float64),
        ),
        clocks,
    )
    point_gaps = (point_rates - truth_rates) / noise_std
    jac = _point_jacobian(
        np.array([position, mass], dtype=np.float64),
        clock_x,
        clocks.track_offset,
        noise_std,
    )
    grad_inf = float(np.max(np.abs(jac.T @ point_gaps)))
    if not grad_inf < _POINT_GRAD_LIMIT:
        raise ValueError(
            f"point-mass fit gradient norm after polish {grad_inf!r} is not below "
            f"{_POINT_GRAD_LIMIT:g}"
        )

    twin_gaps_array = (twin_rates - truth_rates) / noise_std
    return PointImpostor(
        position=position,
        mass=mass,
        truth_position=mu,
        truth_mass=truth_mass,
        x_range=(x_low, x_high),
        clock_x=clock_x,
        point_gaps=point_gaps,
        twin_gaps=twin_gaps_array,
        point_joint_gap=float(np.linalg.norm(point_gaps)),
        twin_joint_gap=float(np.linalg.norm(twin_gaps_array)),
        n_observations=int(cast(int, replay.meta["n_observations"])),
    )


def point_impostor_sentence(impostor: PointImpostor) -> str:
    """Compare the best-fitting point mass's joint gap with the Gaussian twin's."""
    if not impostor.point_joint_gap < impostor.twin_joint_gap:
        raise ValueError(
            f"fitted point joint gap {impostor.point_joint_gap:.4f} must be "
            f"smaller than twin joint gap {impostor.twin_joint_gap:.4f}"
        )
    if (
        impostor.clock_x.size == 0
        or impostor.point_gaps.shape != impostor.clock_x.shape
        or impostor.twin_gaps.shape != impostor.clock_x.shape
    ):
        raise ValueError(
            "clock_x, point_gaps and twin_gaps must share a non-empty shape"
        )
    n_clocks = len(impostor.clock_x)
    closer_every = bool(
        np.all(np.abs(impostor.point_gaps) < np.abs(impostor.twin_gaps))
    )
    suffix = " — closer at every clock" if closer_every else ""
    return (
        "An actual point mass comes even closer than the Gaussian twin. Fitted to "
        f"the blob’s noise-free predicted rates at these {n_clocks} clocks, it "
        f"lands at x = {impostor.position:.2f} with mass {impostor.mass:.4f} "
        f"(versus the blob’s total mass of {impostor.truth_mass:.4f} at "
        f"x = {impostor.truth_position:g}). Its joint gap is "
        f"{impostor.point_joint_gap:.2f} noise units against "
        f"{impostor.twin_joint_gap:.2f} for the twin{suffix}."
    )


def point_repeated_readings_sentence(impostor: PointImpostor) -> str:
    """Quantify how averaging repeated readings amplifies both sub-noise gaps."""
    if not impostor.point_joint_gap < 1.0:
        raise ValueError(
            f"fitted point joint gap {impostor.point_joint_gap:.4f} is not below 1.0"
        )
    if not impostor.twin_joint_gap < 1.0:
        raise ValueError(
            f"twin joint gap {impostor.twin_joint_gap:.4f} is not below 1.0"
        )
    if not impostor.n_observations > 1:
        raise ValueError(f"n_observations must exceed 1, got {impostor.n_observations}")
    n_clocks = len(impostor.clock_x)
    n_obs = impostor.n_observations
    scale = math.sqrt(n_obs)
    point_mean = impostor.point_joint_gap * scale
    twin_mean = impostor.twin_joint_gap * scale
    return (
        f"Across all {n_clocks} clocks, both gaps are smaller than one reading’s "
        f"noise scale. Averaging {n_obs} readings reduces that scale by √{n_obs}, "
        f"putting the fitted point {point_mean:.1f} and the twin {twin_mean:.1f} "
        "average-reading noise units from the truth."
    )


def point_comparison_figure(impostor: PointImpostor, colors: Palette) -> Figure:
    """Plot the twin and fitted point-mass rate gaps at each clock."""
    if impostor.n_observations <= 0:
        raise ValueError(
            f"n_observations must be positive, got {impostor.n_observations}"
        )
    clock_x = np.asarray(impostor.clock_x, dtype=np.float64)
    twin_gap_values = np.asarray(impostor.twin_gaps, dtype=np.float64)
    point_gap_values = np.asarray(impostor.point_gaps, dtype=np.float64)
    if (
        clock_x.size == 0
        or twin_gap_values.shape != clock_x.shape
        or point_gap_values.shape != clock_x.shape
    ):
        raise ValueError(
            "clock_x, twin_gaps and point_gaps must share a non-empty shape"
        )

    x_low, x_high = impostor.x_range
    n_obs = impostor.n_observations
    mean_band = 1.0 / math.sqrt(n_obs)
    max_gap = float(
        max(np.max(np.abs(twin_gap_values)), np.max(np.abs(point_gap_values)))
    )
    lim = max(1.15, 1.15 * max_gap)
    twin_x = clock_x - _STEM_OFFSET
    point_x = clock_x + _STEM_OFFSET

    fig, ax = plt.subplots(figsize=POINT_COMPARISON_SIZE)
    ax.vlines(
        point_x,
        0.0,
        point_gap_values,
        colors=colors.belief,
        linestyles="solid",
        zorder=3,
        gid="point-stems",
    )
    ax.plot(
        point_x,
        point_gap_values,
        color=colors.belief,
        marker="o",
        markersize=6.5,
        linestyle="none",
        zorder=4,
        label="fitted point mass",
        gid="point-gaps",
    )
    ax.vlines(
        twin_x,
        0.0,
        twin_gap_values,
        colors=colors.belief_alt,
        linestyles="dashed",
        zorder=3,
        gid="twin-stems",
    )
    ax.plot(
        twin_x,
        twin_gap_values,
        color=colors.belief_alt,
        marker="D",
        markersize=7.5,
        markerfacecolor="none",
        markeredgewidth=1.5,
        linestyle="none",
        zorder=4,
        label="Gaussian twin",
        gid="twin-gaps",
    )
    ax.plot(
        [impostor.truth_position],
        [0.0],
        transform=ax.get_xaxis_transform(),
        color=colors.truth,
        marker="v",
        markersize=7,
        linestyle="none",
        clip_on=False,
        zorder=4,
        label="blob centre",
        gid="truth-centre",
    )
    ax.axhline(
        0.0,
        color=colors.truth,
        linestyle="--",
        zorder=2,
        gid="truth-zero",
    )
    ax.fill_between(
        [x_low, x_high],
        -1.0,
        1.0,
        color=colors.threshold,
        alpha=0.10,
        linewidth=0,
        zorder=0,
        label="±1σ (one reading)",
        gid="one-reading-band",
    )
    ax.fill_between(
        [x_low, x_high],
        -mean_band,
        mean_band,
        color=colors.ordered[0],
        alpha=0.18,
        linewidth=0,
        zorder=1,
        label=f"±1/√{n_obs} σ ({n_obs}-reading mean)",
        gid="mean-reading-band",
    )
    ax.set_xlim(x_low, x_high)
    ax.set_xticks(clock_x)
    ax.set_ylim(-lim, lim)
    ax.set_xlabel("position along the track")
    ax.set_ylabel("rate minus truth (one-reading noise σ)")
    ax.legend(loc="lower left")
    return fig


def twin_gap_sentence(replay: Replay) -> str:
    """Describe the largest one-clock gap and the distance across all clocks."""
    gaps = twin_gaps(replay)
    clock_positions = replay.arrays["clock_positions"]
    i = np.abs(gaps).argmax()
    d = abs(gaps[i])
    x = clock_positions[i, 0]
    n = clock_positions.shape[0]
    j = joint_gap(replay)
    return (
        "The largest gap between the two profiles’ noise-free rates at any one "
        f"clock is about {d:.2f} noise standard deviations, at the clock at "
        f"x = {x:g}; across all {n} clocks, their predicted rate vectors are about "
        f"{j:.2f} noise standard deviations apart."
    )


def twin_profiles_figure(replay: Replay, colors: Palette) -> Figure:
    """Draw the two densities above their noise-free rates on a shared track."""
    x_low, x_high = cast(Sequence[Sequence[float]], replay.meta["prior_ranges"])[0]
    x = np.linspace(x_low, x_high, PROFILE_POINTS)
    params = np.array([replay.arrays["true_params"], TWIN_PROFILE])
    truth, twin = _gaussian_profiles(params, x)
    clock_x = replay.arrays["clock_positions"][:, 0]
    truth_rates, twin_rates = _profile_rates(replay)
    noise_std = cast(float, replay.meta["noise_std"])

    fig, (profile, rates) = plt.subplots(2, 1, figsize=TWIN_PROFILES_SIZE, sharex=True)
    profile.plot(
        x,
        truth,
        color=colors.truth,
        label=f"truth (σ = {params[0, 1]:g})",
        gid="profile-truth",
    )
    profile.plot(
        x,
        twin,
        color=colors.belief_alt,
        label=f"twin (σ = {params[1, 1]:g})",
        gid="profile-twin",
    )
    profile.scatter(
        clock_x,
        np.zeros_like(clock_x),
        color=colors.ink,
        marker="s",
        s=36,
        linewidths=0,
        clip_on=False,
        zorder=3,
        gid="clocks",
    )
    profile.set_xlim(x_low, x_high)
    profile.set_ylim(0, 1.08 * max(truth.max(), twin.max()))
    profile.set_ylabel("mass density")
    profile.legend(loc="upper left")

    rates.vlines(
        clock_x,
        truth_rates - noise_std,
        truth_rates + noise_std,
        colors=colors.threshold,
        linestyles="dashed",
        label="truth rate ± one observation-noise standard deviation",
        gid="noise",
    )
    rates.plot(
        clock_x,
        truth_rates,
        color=colors.truth,
        marker="o",
        markersize=4,
        linestyle="none",
        zorder=4,
        label="truth rate",
        gid="rates-truth",
    )
    rates.plot(
        clock_x,
        twin_rates,
        color=colors.belief_alt,
        marker="D",
        markersize=8,
        markerfacecolor=colors.background,
        markeredgecolor=colors.belief_alt,
        markeredgewidth=1.0,
        linestyle="none",
        zorder=3,
        label="twin rate",
        gid="rates-twin",
    )
    rates.set_xlabel("position along the track")
    rates.set_ylabel("tick rate")
    rates.legend(loc="upper right")
    return fig


def _ridge_points(replay: Replay) -> NDArray[np.float64]:
    return replay.arrays["cloud"][-1][:, [1, 2]].astype(np.float64)


def ridge_correlation(replay: Replay) -> float:
    """Return the Pearson correlation of width and amplitude in the final cloud."""
    width, amplitude = _ridge_points(replay).T
    return float(np.corrcoef(width, amplitude)[0, 1])


def ridge_sentence(replay: Replay) -> str:
    """Describe the negative width-amplitude correlation in the plotted cloud."""
    r = ridge_correlation(replay)
    if not r < 0:
        raise ValueError("ridge_sentence needs a negative width-amplitude correlation")
    n = replay.arrays["cloud"][-1].shape[0]
    return (
        f"Across the {n} hypotheses drawn, width and amplitude have a correlation of "
        f"{r:.2f}: in this cloud, wider profiles tend to have lower peaks."
    )


def ridge_figure(replay: Replay, colors: Palette) -> Figure:
    """Plot the final cloud and truth in width-amplitude space."""
    width, amplitude = _ridge_points(replay).T
    _, true_width, true_amplitude = replay.arrays["true_params"]
    fig, ax = plt.subplots(figsize=RIDGE_SIZE)
    ax.scatter(
        width,
        amplitude,
        color=colors.belief,
        s=10,
        alpha=0.45,
        linewidths=0,
        gid="cloud",
    )
    ax.scatter(
        true_width,
        true_amplitude,
        color=colors.truth,
        s=55,
        edgecolors=colors.background,
        zorder=3,
        gid="truth",
    )
    ax.margins(0.06)
    ax.set_xlabel("width σ")
    ax.set_ylabel("amplitude A")
    return fig
