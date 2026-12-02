from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pytest
from _figure_artists import assert_shown, off_palette, one
from matplotlib.collections import PathCollection
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D

from clocks._labels_figure import (
    LABELS_SIZE,
    label_average,
    label_average_sentence,
    label_switch_figure,
)
from clocks._replay import Replay, load_replay
from clocks._style import THEMES, style


@pytest.fixture(scope="module")
def replay() -> Replay:
    return load_replay(
        Path(__file__).resolve().parents[1] / "assets/replays/demo_multi_mass.npz"
    )


def test_the_final_cloud_is_the_ordered_half(replay: Replay) -> None:
    cloud = replay.arrays["cloud"][-1]
    assert np.all(cloud[:, 0] < cloud[:, 1])


def test_label_average(replay: Replay) -> None:
    cloud = replay.arrays["cloud"][-1]
    mean_of_labels = (
        cloud[:, 0].mean(dtype=np.float64) + cloud[:, 1].mean(dtype=np.float64)
    ) / 2
    both_labelings = np.vstack([cloud[:, :2], cloud[:, [1, 0]]])
    average = label_average(replay)
    np.testing.assert_allclose(average, mean_of_labels, rtol=1e-12, atol=0)
    np.testing.assert_allclose(
        average, both_labelings[:, 0].mean(dtype=np.float64), rtol=1e-12, atol=0
    )
    assert average == pytest.approx(1.26971023774, abs=1e-10)


def test_label_average_sentence(replay: Replay) -> None:
    assert label_average_sentence(replay) == (
        "Averaged over both labelings, the cloud puts each mass at x = 1.27, "
        "on the diagonal, while the true masses sit at x = -2.00 and x = 4.50."
    )


def test_label_switch_figure_draws_the_cloud_and_its_mirror(replay: Replay) -> None:
    with style("light") as colors:
        fig = label_switch_figure(replay, colors)
        try:
            assert tuple(fig.get_size_inches()) == LABELS_SIZE == (7.5, 5.0)
            (ax,) = fig.axes
            assert ax.get_aspect() == 1
            assert ax.get_xlabel() == "x₁"
            assert ax.get_ylabel() == "x₂"
            x_range, y_range = replay.meta["prior_ranges"][:2]
            assert ax.get_xlim() == tuple(x_range)
            assert ax.get_ylim() == tuple(y_range)

            cloud = one(ax, "cloud")
            reflection = one(ax, "reflection")
            truth = one(ax, "truth")
            average = one(ax, "label-average")
            for artist, color in (
                (cloud, colors.belief),
                (reflection, colors.belief_alt),
                (average, colors.ink),
            ):
                assert isinstance(artist, PathCollection)
                assert_shown(artist, "scatter")
                np.testing.assert_array_equal(
                    artist.get_facecolors()[0, :3], to_rgba(color)[:3]
                )

            final = replay.arrays["cloud"][-1]
            np.testing.assert_allclose(
                cloud.get_offsets(), final[:, :2], rtol=1e-12, atol=0
            )
            np.testing.assert_allclose(
                reflection.get_offsets(), final[:, [1, 0]], rtol=1e-12, atol=0
            )
            assert isinstance(truth, PathCollection)
            assert_shown(truth, "scatter")
            assert truth.get_facecolors().size == 0
            np.testing.assert_array_equal(
                truth.get_edgecolors(), [to_rgba(colors.truth)]
            )
            truth_offsets = truth.get_offsets()
            assert len(truth_offsets) == 2
            assert {tuple(point) for point in truth_offsets} == {
                (-2.0, 4.5),
                (4.5, -2.0),
            }
            a = label_average(replay)
            np.testing.assert_allclose(
                average.get_offsets(), [[a, a]], rtol=1e-12, atol=0
            )

            diagonal = one(ax, "diagonal")
            assert isinstance(diagonal, Line2D)
            assert_shown(diagonal, "line")
            np.testing.assert_array_equal(diagonal.get_xdata(), x_range)
            np.testing.assert_array_equal(diagonal.get_ydata(), y_range)
            assert diagonal.get_color() == colors.threshold
            assert diagonal.get_linestyle() == "--"

            legend_entries = (
                (cloud, "final cloud"),
                (reflection, "final cloud, labels swapped"),
                (diagonal, "equal positions"),
                (truth, "truth, either labeling"),
                (average, "average over both labelings"),
            )
            for artist, label in legend_entries:
                assert artist.get_label() == label

            legend = ax.get_legend()
            assert legend is not None
            assert [text.get_text() for text in legend.get_texts()] == [
                label for _, label in legend_entries
            ]
            assert legend.markerscale == 2
            assert [handle.get_alpha() for handle in legend.legend_handles[:2]] == [
                1,
                1,
            ]
        finally:
            plt.close(fig)


@pytest.mark.parametrize("theme", THEMES)
def test_label_switch_figure_uses_only_the_palette(replay: Replay, theme: str) -> None:
    with style(theme) as colors:
        fig = label_switch_figure(replay, colors)
        try:
            fig.canvas.draw()
            assert off_palette(fig, colors) == set()
        finally:
            plt.close(fig)
