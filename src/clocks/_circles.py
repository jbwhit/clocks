"""Draw the equal-ratio loci of clock pairs for the two-dimensional demo."""

import math
from typing import NamedTuple

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Circle as CirclePatch
from matplotlib.ticker import MaxNLocator
from numpy.typing import NDArray

from clocks._replay import Replay
from clocks._style import Palette
from clocks.physics import clock_rates_batch
from clocks.types import ClockArray

ROW_X = (-7.0, -5.0, -3.0, -1.0, 1.0, 3.0, 5.0, 7.0)
LEFT_PAIRS = ((0, 5), (0, 7), (6, 7))
RIGHT_PAIRS = ((4, 6), (5, 7), (3, 4))
F3_SIZE = (7.5, 4.0)
# Marker areas (points squared) of the rings round each pair's clocks, one
# size per pair, so the rings of a clock shared by two pairs stay apart.
PAIR_RINGS = (80.0, 150.0, 240.0)
# One line style per pair, shared by its circle and its rings: two of the three
# ``ordered`` blues are close in hue, so the style tells the pairs apart too.
PAIR_STYLES = ("solid", (0, (5, 2)), (0, (1, 1.5)))


class Circle(NamedTuple):
    """A circular locus in the mass plane."""

    centre: tuple[float, float]
    radius: float


class Bisector(NamedTuple):
    """The perpendicular bisector, with a unit vector along it."""

    point: tuple[float, float]
    direction: tuple[float, float]


def potential_from_rate(rate: NDArray | float) -> NDArray | float:
    """Invert the clock rate s = sqrt(1 + 2Φ)."""
    return (rate**2 - 1) / 2


def equal_ratio_locus(
    c1: tuple[float, float],
    c2: tuple[float, float],
    phi1: float,
    phi2: float,
    offset: float,
) -> Circle | Bisector | tuple[float, float] | None:
    """Find d(p, c1) / d(p, c2) = phi2 / phi1 in the offset mass plane.

    The clocks are distinct and their potentials come from a nonzero point mass.
    """
    x1, y1 = c1
    x2, y2 = c2
    dx, dy = x2 - x1, y2 - y1
    ratio = phi2 / phi1
    if math.isclose(ratio, 1.0, rel_tol=1e-12):
        distance = math.hypot(dx, dy)
        return Bisector(((x1 + x2) / 2, (y1 + y2) / 2), (-dy / distance, dx / distance))

    ratio_squared = ratio**2
    denominator = 1 - ratio_squared
    centre = (
        (x1 - ratio_squared * x2) / denominator,
        (y1 - ratio_squared * y2) / denominator,
    )
    separation_squared = dx**2 + dy**2
    radius_squared = ratio_squared * separation_squared / denominator**2 - offset**2
    tolerance = 1e-12 * separation_squared
    if radius_squared > tolerance:
        return Circle(centre, math.sqrt(radius_squared))
    if abs(radius_squared) <= tolerance:
        return centre
    return None


def _draw_loci(
    ax: Axes,
    clocks: NDArray,
    rates: NDArray,
    pairs: tuple[tuple[int, int], ...],
    offset: float,
    colors: Palette,
) -> None:
    potentials = potential_from_rate(rates)
    pair_marks = zip(colors.ordered, PAIR_RINGS, PAIR_STYLES, strict=True)
    for (i, j), (color, ring, line) in zip(pairs, pair_marks, strict=True):
        locus = equal_ratio_locus(
            tuple(clocks[i]), tuple(clocks[j]), potentials[i], potentials[j], offset
        )
        if not isinstance(locus, Circle):
            raise ValueError(f"expected a circle for clocks {i} and {j}")
        ax.add_patch(
            CirclePatch(
                locus.centre,
                locus.radius,
                fill=False,
                edgecolor=color,
                linewidth=1.4,
                linestyle=line,
                gid="locus",
            )
        )
        # A ring round each of the pair's two clocks, in its circle's colour,
        # ties the circle to its clocks; a clock in two pairs gets two rings.
        ax.scatter(
            *clocks[[i, j]].T,
            marker="o",
            s=ring,
            facecolors="none",
            edgecolors=color,
            linewidths=1.2,
            linestyles=[line],
            gid="pair",
            zorder=2,
        )


def equal_ratio_figure(replay: Replay, colors: Palette) -> Figure:
    """Draw the archive clocks and a row of clocks on the same prior box."""
    arrays = replay.arrays
    x, y, mass = arrays["true_params"]
    offset = float(replay.meta["track_offset"])
    x_box, y_box = replay.meta["prior_ranges"][:2]
    row = np.column_stack((ROW_X, np.zeros(len(ROW_X))))
    (row_rates,) = clock_rates_batch(
        np.array([[x, y]]),
        np.array([mass]),
        ClockArray(positions=row, track_offset=offset),
    )

    fig, axes = plt.subplots(1, 2, figsize=F3_SIZE, sharex=True, sharey=True)
    panels = (
        (
            arrays["clock_positions"],
            arrays["true_rates"],
            LEFT_PAIRS,
            "Scattered clocks",
        ),
        (row, row_rates, RIGHT_PAIRS, "Clocks in a row"),
    )
    for ax, (clocks, rates, pairs, title) in zip(axes, panels, strict=True):
        _draw_loci(ax, clocks, rates, pairs, offset, colors)
        ax.scatter(
            *clocks.T,
            marker="s",
            s=24,
            color=colors.ink,
            gid="clocks",
            label="Clock",
            zorder=3,
        )
        ax.plot(
            x,
            y,
            marker="o",
            linestyle="none",
            color=colors.truth,
            markeredgecolor=colors.background,
            markersize=7,
            gid="truth",
            label="True mass position",
            zorder=4,
        )
        ax.set_aspect("equal")
        ax.set_xlim(x_box)
        ax.set_ylim(y_box)
        ax.set_title(title)
        ax.set_xlabel("position x")
    axes[0].xaxis.set_major_locator(MaxNLocator(nbins=4))
    axes[0].yaxis.set_major_locator(MaxNLocator(nbins=4))
    axes[0].set_ylabel("position y")
    axes[1].plot(
        x,
        -y,
        marker="D",
        linestyle="none",
        color=colors.belief_alt,
        markeredgecolor=colors.background,
        markersize=6,
        gid="mirror",
        label="Mirror position",
        zorder=4,
    )
    handles, labels = axes[1].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncols=3)
    return fig
