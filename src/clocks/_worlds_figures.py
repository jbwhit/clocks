"""Draw the worlds supported by the first reading of selected clocks."""

from collections.abc import Sequence
from typing import cast

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import to_rgba
from matplotlib.figure import Figure
from numpy.typing import NDArray

from clocks._grid_posterior import (
    CENTRE,
    GridPosterior,
    clock_array_of,
    contour_levels,
    credible_threshold,
    grid_posterior,
    log_likelihood_at,
    twin_of_truth,
)
from clocks._replay import Replay
from clocks._style import Palette
from clocks.physics import clock_rates_batch
from clocks.types import ClockArray

F1_READINGS = 1
F1_PANELS = ((1,), (1, 2), (0, 1, 2))
F1_SIZE = (7.5, 3.0)
GRID_SHAPE = (581, 801)

_PANEL_TITLES = ("centre clock", "centre and right clocks", "all three clocks")


def panel_grid(replay: Replay, channels: Sequence[int]) -> GridPosterior:
    """Return the first-reading posterior used in one panel."""
    return grid_posterior(replay, F1_READINGS, channels, shape=GRID_SHAPE)


def shade(post: GridPosterior, colors: Palette) -> NDArray[np.float64]:
    """Blend the background and belief colours by probability relative to the peak."""
    background = np.array(to_rgba(colors.background))
    belief = np.array(to_rgba(colors.belief))
    fraction = post.probability[..., None] / post.probability.max()
    return background + fraction * (belief - background)


def _world_points(replay: Replay) -> tuple[tuple[float, float], tuple[float, float]]:
    x, m = replay.arrays["true_params"]
    return (float(x), float(m)), twin_of_truth(replay)


def surviving_worlds_figure(replay: Replay, colors: Palette) -> Figure:
    """Draw the posterior and the two worlds on shared position and mass axes."""
    truth, twin = _world_points(replay)
    fig, axes = plt.subplots(1, 3, figsize=F1_SIZE, sharex=True, sharey=True)
    for ax, title, channels in zip(axes, _PANEL_TITLES, F1_PANELS, strict=True):
        post = panel_grid(replay, channels)
        dx, dm = post.x[1] - post.x[0], post.m[1] - post.m[0]
        ax.imshow(
            shade(post, colors),
            origin="lower",
            aspect="auto",
            extent=(
                post.x[0] - dx / 2,
                post.x[-1] + dx / 2,
                post.m[0] - dm / 2,
                post.m[-1] + dm / 2,
            ),
        )
        ax.contour(
            post.x,
            post.m,
            post.probability,
            levels=contour_levels(post),
            colors=colors.belief,
            linewidths=1,
        )
        ax.plot(
            *truth,
            marker="o",
            linestyle="none",
            color=colors.truth,
            markeredgecolor=colors.background,
            gid="truth",
        )
        ax.plot(
            *twin,
            marker="D",
            linestyle="none",
            color=colors.belief_alt,
            markeredgecolor=colors.background,
            gid="twin",
        )
        ax.set_xlim(post.x[0], post.x[-1])
        ax.set_ylim(post.m[0], post.m[-1])
        ax.set_title(title)
        ax.set_xlabel("position x")
    axes[0].set_ylabel("mass M")
    return fig


def _world_rates(
    points: tuple[tuple[float, float], tuple[float, float]], clocks: ClockArray
) -> NDArray[np.float64]:
    params = np.array(points)
    return clock_rates_batch(params[:, :1], params[:, 1], clocks)


def twin_rate_lines(replay: Replay) -> list[str]:
    """Format the two worlds' noise-free rates in clock order."""
    points = _world_points(replay)
    rates = _world_rates(points, clock_array_of(replay))
    lines = []
    for label, (x, m), rate in zip(("truth", "twin "), points, rates, strict=True):
        formatted_rates = "  ".join(f"{r:.6f}" for r in rate)
        lines.append(f"{label} (x = {x:g}, M = {m:.4f}): {formatted_rates}")
    return lines


def twin_sentence(replay: Replay) -> str:
    """Describe the noise-free rate agreement and differences in the two worlds."""
    clocks = clock_array_of(replay)
    truth, twin = _world_rates(_world_points(replay), clocks)
    xl, _, xr = clocks.positions[:, 0]
    noise_std = cast(float, replay.meta["noise_std"])
    dl, _, dr = np.abs(truth - twin) / noise_std
    return (
        "At the centre clock, both worlds give the noise-free rate "
        f"{truth[CENTRE]:.6f}. "
        f"At the clock at x = {xr:g}, they give {truth[2]:.6f} and {twin[2]:.6f}, "
        f"{dr:.1f} noise standard deviations apart; at x = {xl:g}, "
        f"{truth[0]:.6f} and {twin[0]:.6f}, {dl:.1f} apart."
    )


def inside_region(
    replay: Replay,
    channels: Sequence[int],
    point: tuple[float, float],
    *,
    n_readings: int = F1_READINGS,
    shape: tuple[int, int] = GRID_SHAPE,
) -> bool:
    """Compare the point's exact density to the grid's 90% credible threshold."""
    post = grid_posterior(replay, n_readings, channels, shape=shape)
    grid_x, grid_m = np.meshgrid(post.x, post.m)
    grid_points = np.column_stack((grid_x.ravel(), grid_m.ravel()))
    grid_ll = log_likelihood_at(replay, n_readings, channels, grid_points)
    (point_ll,) = log_likelihood_at(replay, n_readings, channels, np.array([point]))
    peak = grid_ll.max()
    # A point above the grid peak exceeds every grid threshold. Checking that
    # first also avoids overflow on a coarse grid that misses a narrow peak.
    if point_ll > peak:
        return True
    probability = np.exp(point_ll - peak) / np.exp(grid_ll - peak).sum()
    return bool(probability >= credible_threshold(post, 0.9))


def surviving_sentence(replay: Replay) -> str:
    """Report whether the truth and its twin survive in each panel's 90% region."""
    points = _world_points(replay)
    a, b, c, d, e, f = (
        "inside" if inside_region(replay, channels, point) else "outside"
        for channels in F1_PANELS
        for point in points
    )
    return (
        f"With the centre clock alone, the truth is {a} the 90% region and its "
        f"twin is {b} it. With the centre and right clocks, they are {c} and "
        f"{d}; with all three, {e} and {f}."
    )
