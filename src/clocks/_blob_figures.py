"""Draw the density replay's twin profiles and final width-amplitude cloud."""

from collections.abc import Sequence
from typing import cast

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.figure import Figure
from numpy.typing import NDArray

from clocks._figures import PROFILE_POINTS, _gaussian_profiles
from clocks._grid_posterior import clock_array_of
from clocks._replay import Replay
from clocks._style import Palette
from clocks.physics import clock_rates_density_gaussian

TWIN_PROFILE = (1.495, 1.0, 0.0191)
TWIN_PROFILES_SIZE = (7.5, 5.4)
RIDGE_SIZE = (7.5, 4.2)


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


def twin_gap_sentence(replay: Replay) -> str:
    """Describe the largest one-clock gap and the distance across all clocks."""
    gaps = twin_gaps(replay)
    clock_positions = replay.arrays["clock_positions"]
    i = np.abs(gaps).argmax()
    d = abs(gaps[i])
    x = clock_positions[i, 0]
    n = clock_positions.shape[0]
    j = np.linalg.norm(gaps)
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
        zorder=3,
        label="truth rate",
        gid="rates-truth",
    )
    rates.plot(
        clock_x,
        twin_rates,
        color=colors.belief_alt,
        marker="D",
        markersize=8,
        markerfacecolor="none",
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
