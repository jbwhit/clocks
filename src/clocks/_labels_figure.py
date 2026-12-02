"""Draw the final two-mass cloud with both assignments of the mass labels."""

from collections.abc import Sequence
from typing import cast

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.figure import Figure

from clocks._replay import Replay
from clocks._style import Palette

LABELS_SIZE = (7.5, 5.0)


def label_average(replay: Replay) -> float:
    """Return the mean position of either mass across both labelings."""
    x1, x2 = replay.arrays["cloud"][-1, :, :2].T
    return float((x1.mean(dtype=np.float64) + x2.mean(dtype=np.float64)) / 2)


def label_average_sentence(replay: Replay) -> str:
    """Describe the plotted average and true mass positions."""
    a = label_average(replay)
    t1, t2 = replay.arrays["true_params"][:2]
    return (
        f"Averaged over both labelings, the cloud puts each mass at x = {a:.2f}, "
        f"on the diagonal, while the true masses sit at x = {t1:.2f} and x = {t2:.2f}."
    )


def label_switch_figure(replay: Replay, colors: Palette) -> Figure:
    """Plot the ordered cloud, its reflection, truth and the label average."""
    cloud = replay.arrays["cloud"][-1]
    t1, t2 = replay.arrays["true_params"][:2]
    a = label_average(replay)
    position_range = cast(Sequence[Sequence[float]], replay.meta["prior_ranges"])[0]

    fig, ax = plt.subplots(figsize=LABELS_SIZE)
    ax.scatter(
        cloud[:, 0],
        cloud[:, 1],
        color=colors.belief,
        s=10,
        alpha=0.45,
        linewidths=0,
        label="final cloud",
        gid="cloud",
    )
    ax.scatter(
        cloud[:, 1],
        cloud[:, 0],
        color=colors.belief_alt,
        s=10,
        alpha=0.45,
        linewidths=0,
        label="final cloud, labels swapped",
        gid="reflection",
    )
    ax.plot(
        position_range,
        position_range,
        color=colors.threshold,
        linestyle="--",
        linewidth=1.2,
        label="equal positions",
        gid="diagonal",
    )
    ax.scatter(
        [t1, t2],
        [t2, t1],
        facecolors="none",
        edgecolors=colors.truth,
        s=100,
        linewidths=1.4,
        zorder=3,
        label="truth, either labeling",
        gid="truth",
    )
    ax.scatter(
        a,
        a,
        color=colors.ink,
        edgecolors=colors.background,
        marker="D",
        s=55,
        zorder=3,
        label="average over both labelings",
        gid="label-average",
    )
    ax.set(
        xlim=position_range,
        ylim=position_range,
        xlabel="x₁",
        ylabel="x₂",
        aspect="equal",
    )
    legend = ax.legend(loc="upper left", bbox_to_anchor=(1.02, 1), markerscale=2)
    for handle in legend.legend_handles[:2]:
        handle.set_alpha(1)
    return fig
