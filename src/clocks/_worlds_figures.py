"""Draw the clock replay's supported worlds, search frames, and convergence."""

import math
from collections.abc import Mapping, Sequence
from typing import cast

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.colors import to_rgba
from matplotlib.figure import Figure
from numpy.typing import NDArray

from clocks._clip_parts import standard_deviations
from clocks._grid_posterior import (
    CENTRE,
    GridPosterior,
    _prior_ranges,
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
F2_ROWS = (0, 1, 3, 10)
F2_SIZE = (7.5, 5.4)
CONVERGENCE_SIZE = (7.5, 5.4)
GRID_SHAPE = (581, 801)
# The probability each contour encloses, inner to outer; the captions and alt
# text of F1 and F2 name these as percentages, and the outer one is the region
# of ``surviving_sentence`` (``region_mass``).
CONTOUR_MASSES = (0.5, 0.9)

_PANEL_TITLES = ("centre clock", "centre and right clocks", "all three clocks")


def region_mass() -> float:
    """Return the probability the outer contour encloses, read at call time.

    Page 2 calls the worlds inside the outer contour "the region"; the
    sentence that names its percentage and the test that places each world
    inside or outside it both read this, so a change to ``CONTOUR_MASSES``
    moves them with the drawn contour.
    """
    return max(CONTOUR_MASSES)


def panel_grid(replay: Replay, channels: Sequence[int]) -> GridPosterior:
    """Return the first-reading posterior used in one panel."""
    return grid_posterior(replay, F1_READINGS, channels, shape=GRID_SHAPE)


def shade(post: GridPosterior, colors: Palette) -> NDArray[np.float64]:
    """Blend the background and belief colours by probability relative to the peak."""
    background = np.array(to_rgba(colors.background))
    belief = np.array(to_rgba(colors.belief))
    fraction = post.probability[..., None] / post.probability.max()
    return background + fraction * (belief - background)


def _draw_posterior(ax: Axes, post: GridPosterior, colors: Palette) -> None:
    dx, dm = post.x[1] - post.x[0], post.m[1] - post.m[0]
    ax.grid(False)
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
        levels=contour_levels(post, CONTOUR_MASSES),
        colors=colors.belief,
        linewidths=1,
    )


def _draw_truth(
    ax: Axes, truth: Sequence[float] | NDArray[np.float64], colors: Palette
) -> None:
    ax.plot(
        *truth,
        marker="o",
        linestyle="none",
        color=colors.truth,
        markeredgecolor=colors.background,
        gid="truth",
    )


def _world_points(replay: Replay) -> tuple[tuple[float, float], tuple[float, float]]:
    x, m = replay.arrays["true_params"]
    return (float(x), float(m)), twin_of_truth(replay)


def surviving_worlds_figure(replay: Replay, colors: Palette) -> Figure:
    """Draw the posterior and the two worlds on shared position and mass axes."""
    truth, twin = _world_points(replay)
    fig, axes = plt.subplots(1, 3, figsize=F1_SIZE, sharex=True, sharey=True)
    for ax, title, channels in zip(axes, _PANEL_TITLES, F1_PANELS, strict=True):
        post = panel_grid(replay, channels)
        _draw_posterior(ax, post, colors)
        _draw_truth(ax, truth, colors)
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
    """Compare the point's exact density to the grid's credible threshold at the
    outer contour's level, ``region_mass()``."""
    post = grid_posterior(replay, n_readings, channels, shape=shape)
    grid_x, grid_m = np.meshgrid(post.x, post.m)
    grid_points = np.column_stack((grid_x.ravel(), grid_m.ravel()))
    grid_ll = log_likelihood_at(replay, n_readings, channels, grid_points)
    (point_ll,) = log_likelihood_at(replay, n_readings, channels, np.array([point]))
    peak = grid_ll.max()
    # A point above the grid peak exceeds every grid threshold. Checking that
    # first also avoids overflow on a coarse grid that misses a narrow peak.
    # At the peak, continue to the final >= so the inclusive-boundary test exercises it.
    if point_ll > peak:
        return True
    probability = np.exp(point_ll - peak) / np.exp(grid_ll - peak).sum()
    return bool(probability >= credible_threshold(post, region_mass()))


def surviving_sentence(replay: Replay) -> str:
    """Report whether the truth and its twin survive in each panel's region inside
    the outer contour, named by its percentage, ``region_mass()``."""
    points = _world_points(replay)
    a, b, c, d, e, f = (
        "inside" if inside_region(replay, channels, point) else "outside"
        for channels in F1_PANELS
        for point in points
    )
    region = f"{round(100 * region_mass())}% region"
    return (
        f"With the centre clock alone, the truth is {a} the {region} and its "
        f"twin is {b} it. With the centre and right clocks, they are {c} and "
        f"{d}; with all three, {e} and {f}."
    )


def frame_grid(replay: Replay, row: int) -> GridPosterior:
    """Return the all-clock posterior over the full prior box for one frame."""
    return grid_posterior(replay, row, (0, 1, 2), shape=GRID_SHAPE)


def frame_view(
    replay: Replay, row: int
) -> tuple[tuple[float, float], tuple[float, float]]:
    """Keep the prior box at row 0 and clip later views to it."""
    x_range, m_range = _prior_ranges(replay)
    if row == 0:
        return x_range, m_range
    x, m = replay.arrays["mean"][row]
    dx, dm = 8 * standard_deviations(replay)[row]
    return (
        (max(x_range[0], float(x - dx)), min(x_range[1], float(x + dx))),
        (max(m_range[0], float(m - dm)), min(m_range[1], float(m + dm))),
    )


def search_frames_figure(replay: Replay, colors: Palette) -> Figure:
    """Draw the prior and successive all-clock posteriors with the replay's dots."""
    fig, axes = plt.subplots(2, 2, figsize=F2_SIZE, sharex=False, sharey=False)
    for ax, row in zip(axes.flat, F2_ROWS, strict=True):
        post = frame_grid(replay, row)
        if row == 0:
            ax.grid(False)
            ax.contour(
                post.x,
                post.m,
                post.support.astype(float),
                levels=[0.5],
                colors=colors.rule,
                linewidths=1,
            )
            title = "before any reading"
        else:
            _draw_posterior(ax, post, colors)
            reading = "reading" if row == 1 else "readings"
            title = f"after {row} {reading}"
        ax.scatter(
            *replay.arrays["cloud"][row].T,
            s=5,
            color=colors.belief_alt,
            alpha=0.4,
            linewidths=0,
        )
        _draw_truth(ax, replay.arrays["true_params"], colors)
        x_range, m_range = frame_view(replay, row)
        ax.set_xlim(*x_range)
        ax.set_ylim(*m_range)
        ax.set_title(title)
    for ax in axes[-1, :]:
        ax.set_xlabel("position x")
    for ax in axes[:, 0]:
        ax.set_ylabel("mass M")
    return fig


def convergence_figure(replay: Replay, colors: Palette) -> Figure:
    """Draw the weighted means and one-standard-deviation bands after each reading."""
    mean = replay.arrays["mean"][1:]
    sd = standard_deviations(replay)[1:]
    steps = np.arange(1, len(replay.arrays["observations"]) + 1)
    fig, axes = plt.subplots(2, 1, sharex=True, figsize=CONVERGENCE_SIZE)
    for j, (ax, label, truth) in enumerate(
        zip(axes, ("position x", "mass M"), replay.arrays["true_params"], strict=True)
    ):
        ax.fill_between(
            steps,
            mean[:, j] - sd[:, j],
            mean[:, j] + sd[:, j],
            alpha=0.15,
            color=colors.belief,
            linewidth=0,
        )
        ax.axhline(
            truth, color=colors.truth, linewidth=1.3, linestyle="-", label="truth"
        )
        ax.plot(steps, mean[:, j], color=colors.belief)
        ax.set_ylabel(label)
        ax.annotate(
            "truth",
            xy=(1, truth),
            xycoords=("axes fraction", "data"),
            xytext=(3, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            annotation_clip=False,
            color=colors.truth,
        )
    axes[-1].set_xlabel("reading")
    return fig


def relative_spread_sentence(replay: Replay) -> str:
    """Report how the archive's weighted spreads narrow over the run."""
    truth = np.abs(replay.arrays["true_params"])
    if np.any(truth == 0):
        raise ValueError("relative spread requires nonzero true parameters")
    total = len(replay.arrays["observations"])
    first, last = standard_deviations(replay)[[1, total]]
    a, b = 100 * first / truth
    c, d = 100 * last / truth
    fx, fm = first / last
    return (
        "After the first reading, the standard deviation of the filter’s "
        f"weighted cloud is {a:.0f}% of the true value for x and {b:.0f}% for M; "
        f"after {total} readings it is {c:.1f}% and {d:.1f}%. That is a narrowing "
        f"by factors of {fx:.1f} and {fm:.1f}, "
        f"against √{total} ≈ {math.sqrt(total):.1f} for averaging {total} "
        "independent, equally noisy readings."
    )


def moves_sentence(replay: Replay) -> str:
    """Count the reading updates that proposed at least one rejuvenation move."""
    controls = cast(Mapping[str, object], replay.meta["controls"])
    if cast(int, controls["rejuvenation_steps"]) < 1:
        raise ValueError("moves_sentence requires positive rejuvenation_steps")
    # ParticleFilter.update in inference.py proposes moves only after resampling,
    # so positive proposals mean the update resampled at least once.
    count = (replay.arrays["mh_proposals"] > 0).sum()
    total = len(replay.arrays["observations"])
    return (
        f"In the run above, that step was taken during {count} of the {total} "
        "reading updates."
    )
