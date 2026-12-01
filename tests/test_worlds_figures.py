from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pytest
from _figure_artists import all_axes, assert_shown, one
from matplotlib.colors import to_rgba
from matplotlib.contour import ContourSet
from matplotlib.lines import Line2D
from numpy.typing import NDArray
from scipy.interpolate import RegularGridInterpolator

from clocks import _worlds_figures as worlds
from clocks._grid_posterior import (
    GridPosterior,
    contour_levels,
    credible_threshold,
    grid_posterior,
    grid_steps_per_sd,
    log_likelihood_at,
    twin_of_truth,
)
from clocks._replay import Replay, load_replay
from clocks._style import THEMES, palette, style
from clocks.physics import clock_rates_batch
from clocks.types import ClockArray


@pytest.fixture(scope="module")
def replay() -> Replay:
    return load_replay(
        Path(__file__).resolve().parents[1] / "assets/replays/demo_1d.npz"
    )


def _archive_rates(
    replay: Replay,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    points = np.array([replay.arrays["true_params"], twin_of_truth(replay)])
    clocks = ClockArray(
        positions=replay.arrays["clock_positions"],
        track_offset=replay.meta["track_offset"],
    )
    return points, clock_rates_batch(points[:, :1], points[:, 1], clocks)


def test_twin_sentence_is_the_archives_numbers(replay: Replay) -> None:
    _, rates = _archive_rates(replay)
    truth, twin = rates
    xl, _, xr = replay.arrays["clock_positions"][:, 0]
    noise_std = replay.meta["noise_std"]
    dr = abs(truth[2] - twin[2]) / noise_std
    dl = abs(truth[0] - twin[0]) / noise_std
    expected = (
        f"At the centre clock, both worlds give the noise-free rate {truth[1]:.6f}. "
        f"At the clock at x = {xr:g}, they give {truth[2]:.6f} and {twin[2]:.6f}, "
        f"{dr:.1f} noise standard deviations apart; at x = {xl:g}, "
        f"{truth[0]:.6f} and {twin[0]:.6f}, {dl:.1f} apart."
    )
    assert worlds.twin_sentence(replay) == expected


def test_twin_rate_lines_are_the_archives(replay: Replay) -> None:
    points, rates = _archive_rates(replay)
    expected = []
    for label, (x, m), (r0, r1, r2) in zip(
        ("truth", "twin "), points, rates, strict=True
    ):
        expected.append(
            f"{label} (x = {x:g}, M = {m:.4f}): {r0:.6f}  {r1:.6f}  {r2:.6f}"
        )
    assert worlds.twin_rate_lines(replay) == expected


def _exact_labels(
    replay: Replay,
    channels: tuple[int, ...],
    post: GridPosterior,
    points: NDArray[np.float64],
) -> NDArray[np.bool_]:
    # Independently recover the grid's normalization in log space from its
    # peak cell and the likelihood at that cell.
    row, col = np.unravel_index(post.probability.argmax(), post.probability.shape)
    peak = np.array([[post.x[col], post.m[row]]])
    peak_ll = log_likelihood_at(replay, 1, channels, peak)[0]
    log_normalizer = peak_ll - np.log(post.probability[row, col])
    point_ll = log_likelihood_at(replay, 1, channels, points)
    return point_ll - log_normalizer >= np.log(credible_threshold(post, 0.9))


def test_surviving_sentence(replay: Replay) -> None:
    points = np.array([replay.arrays["true_params"], twin_of_truth(replay)])
    labels = []
    for channels in ((1,), (1, 2), (0, 1, 2)):
        post = worlds.panel_grid(replay, channels)
        labels.extend(_exact_labels(replay, channels, post, points))
    assert labels[:2] == [True, True]
    a, b, c, d, e, f = ("inside" if label else "outside" for label in labels)
    assert worlds.surviving_sentence(replay) == (
        f"With the centre clock alone, the truth is {a} the 90% region and its "
        f"twin is {b} it. With the centre and right clocks, they are {c} and "
        f"{d}; with all three, {e} and {f}."
    )


def test_inside_region_uses_the_exact_density(replay: Replay) -> None:
    channels = (0, 1, 2)
    shape = (7, 9)
    post = grid_posterior(replay, 1, channels, shape=shape)
    x, m = np.meshgrid(
        np.linspace(post.x[0], post.x[-1], 20),
        np.linspace(post.m[0], post.m[-1], 20),
    )
    points = np.column_stack((x.ravel(), m.ravel()))
    expected = _exact_labels(replay, channels, post, points)
    cols = np.abs(points[:, :1] - post.x).argmin(axis=1)
    rows = np.abs(points[:, 1:] - post.m).argmin(axis=1)
    nearest = post.probability[rows, cols] >= credible_threshold(post, 0.9)
    assert np.any(nearest != expected)
    actual = [
        worlds.inside_region(replay, channels, tuple(point), shape=shape)
        for point in points
    ]
    np.testing.assert_array_equal(actual, expected)


def test_inside_region_boundary_is_inclusive(replay: Replay) -> None:
    fixture = Replay(
        meta={**replay.meta, "prior_ranges": [[-1, 1], [0.005, 0.006]]},
        arrays=replay.arrays,
    )
    post = grid_posterior(fixture, 0, (0, 1, 2), shape=(2, 4))
    np.testing.assert_array_equal(post.support, np.ones((2, 4), dtype=bool))
    assert credible_threshold(post, 0.9) == 0.125
    assert worlds.inside_region(
        fixture, (0, 1, 2), (0.0, 0.0055), n_readings=0, shape=(2, 4)
    )


def test_surviving_sentence_reports_inside_region(
    replay: Replay, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []
    answers = iter((True, False, False, True, True, False))

    def inside_region(
        actual_replay: Replay, channels: tuple[int, ...], point: tuple[float, float]
    ) -> bool:
        assert actual_replay is replay
        calls.append((channels, tuple(point)))
        return next(answers)

    monkeypatch.setattr(worlds, "inside_region", inside_region)
    assert worlds.surviving_sentence(replay) == (
        "With the centre clock alone, the truth is inside the 90% region and its "
        "twin is outside it. With the centre and right clocks, they are outside and "
        "inside; with all three, inside and outside."
    )
    truth = tuple(replay.arrays["true_params"])
    twin = twin_of_truth(replay)
    assert worlds.F1_PANELS == ((1,), (1, 2), (0, 1, 2))
    assert calls == [
        (channels, point) for channels in worlds.F1_PANELS for point in (truth, twin)
    ]


@pytest.mark.parametrize("theme", THEMES)
def test_shade_blends_the_palette(theme: str) -> None:
    colors = palette(theme)
    post = GridPosterior(
        x=np.array([-1.0, 0.0, 1.0]),
        m=np.array([0.005]),
        probability=np.array([[0.0, 1 / 3, 2 / 3]]),
        support=np.array([[False, True, True]]),
    )
    background = np.array(to_rgba(colors.background))
    belief = np.array(to_rgba(colors.belief))
    expected = np.array([[background, (background + belief) / 2, belief]])
    actual = worlds.shade(post, colors)
    assert actual.dtype == np.float64
    np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-12)


def assert_contours_trace(cs: ContourSet, post: GridPosterior) -> None:
    interpolate = RegularGridInterpolator((post.m, post.x), post.probability)
    for level, segments in zip(cs.levels, cs.allsegs, strict=True):
        paths = [vertices for vertices in segments if len(vertices)]
        assert paths, f"no contour path at level {level:g}"
        for vertices in paths:
            np.testing.assert_allclose(
                interpolate(vertices[:, ::-1]), level, rtol=1e-9, atol=0
            )


def test_surviving_worlds_figure_draws_three_panels(replay: Replay) -> None:
    with style("light") as colors:
        fig = worlds.surviving_worlds_figure(replay, colors)
    try:
        axes = all_axes(fig)
        assert [ax.get_title() for ax in axes] == [
            "centre clock",
            "centre and right clocks",
            "all three clocks",
        ]
        assert worlds.F1_SIZE == (7.5, 3.0)
        np.testing.assert_array_equal(fig.get_size_inches(), worlds.F1_SIZE)
        x_range, m_range = replay.meta["prior_ranges"]
        for ax, channels in zip(axes, ((1,), (1, 2), (0, 1, 2)), strict=True):
            assert axes[0].get_shared_x_axes().joined(axes[0], ax)
            assert axes[0].get_shared_y_axes().joined(axes[0], ax)
            np.testing.assert_allclose(ax.get_xlim(), x_range, rtol=1e-12, atol=0)
            np.testing.assert_allclose(ax.get_ylim(), m_range, rtol=1e-12, atol=0)
            post = worlds.panel_grid(replay, channels)
            (cs,) = [child for child in ax.collections if isinstance(child, ContourSet)]
            levels = contour_levels(post)
            assert len(cs.levels) == 2
            np.testing.assert_allclose(cs.levels, levels, rtol=1e-12, atol=0)
            np.testing.assert_allclose(
                cs.get_edgecolors(), [to_rgba(colors.belief)] * 2, rtol=0, atol=1e-12
            )
            assert_contours_trace(cs, post)

            (image,) = ax.images
            np.testing.assert_array_equal(image.get_array(), worlds.shade(post, colors))
            assert image.origin == "lower"
            assert ax.get_aspect() == "auto"
            dx, dm = post.x[1] - post.x[0], post.m[1] - post.m[0]
            np.testing.assert_allclose(
                image.get_extent(),
                [
                    post.x[0] - dx / 2,
                    post.x[-1] + dx / 2,
                    post.m[0] - dm / 2,
                    post.m[-1] + dm / 2,
                ],
                rtol=1e-12,
                atol=0,
            )

            for gid, point, color in (
                ("truth", replay.arrays["true_params"], colors.truth),
                ("twin", twin_of_truth(replay), colors.belief_alt),
            ):
                marker = one(ax, gid)
                assert isinstance(marker, Line2D)
                assert_shown(marker, "marks")
                assert marker.get_markerfacecolor() == color
                np.testing.assert_allclose(
                    [marker.get_xdata()[0], marker.get_ydata()[0]],
                    point,
                    rtol=1e-12,
                    atol=0,
                )
    finally:
        plt.close(fig)


def test_f1_grids_resolve_their_posteriors(replay: Replay) -> None:
    assert worlds.F1_READINGS == 1
    assert worlds.GRID_SHAPE == (581, 801)
    for channels in worlds.F1_PANELS:
        post = worlds.panel_grid(replay, channels)
        assert post.probability.shape == worlds.GRID_SHAPE
        assert min(grid_steps_per_sd(post)) >= 4, channels
