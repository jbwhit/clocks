import importlib.util
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pytest
from _figure_artists import all_axes, assert_shown, band_edges, one
from matplotlib.axes import Axes
from matplotlib.collections import PathCollection
from matplotlib.colors import to_rgba
from matplotlib.contour import ContourSet
from matplotlib.lines import Line2D
from numpy.typing import NDArray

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
from clocks._style import THEMES, Palette, palette, style
from clocks.physics import clock_rates_batch
from clocks.types import ClockArray

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_site_figures.py"
_SPEC = importlib.util.spec_from_file_location("check_site_figures", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
check_site_figures = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check_site_figures)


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


def test_region_follows_contour_masses(
    replay: Replay, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only this catches the region's level, its percentage in the sentence or
    the checker's pattern written as a literal rather than read from
    ``CONTOUR_MASSES``: with the real levels every other test sees 90% either
    way."""
    unpatched = check_site_figures._surviving_pattern()
    monkeypatch.setattr(worlds, "CONTOUR_MASSES", (0.5, 0.8))
    levels: list[float] = []

    def threshold(post: GridPosterior, mass: float) -> float:
        levels.append(mass)
        return 0.0

    monkeypatch.setattr(worlds, "credible_threshold", threshold)
    shape = (7, 9)
    post = grid_posterior(replay, 1, (1,), shape=shape)
    corner = (float(post.x[0]), float(post.m[0]))
    assert worlds.inside_region(replay, (1,), corner, shape=shape)
    assert levels == [0.8]

    monkeypatch.setattr(worlds, "inside_region", lambda *args: True)
    sentence = worlds.surviving_sentence(replay)
    assert "the 80% region" in sentence
    assert check_site_figures._surviving_pattern().fullmatch(sentence)
    assert not unpatched.fullmatch(sentence)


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
    for level, segments in zip(cs.levels, cs.allsegs, strict=True):
        paths = [vertices for vertices in segments if len(vertices)]
        assert paths, f"no contour path at level {level:g}"
        for vertices in paths:
            x, m = vertices.T
            # Vertices on the outer grid lines still use the last or first cell.
            col = np.clip(
                np.searchsorted(post.x, x, side="right") - 1, 0, len(post.x) - 2
            )
            row = np.clip(
                np.searchsorted(post.m, m, side="right") - 1, 0, len(post.m) - 2
            )
            fx = (x - post.x[col]) / (post.x[col + 1] - post.x[col])
            fm = (m - post.m[row]) / (post.m[row + 1] - post.m[row])
            values = post.probability
            lower = (1 - fx) * values[row, col] + fx * values[row, col + 1]
            upper = (1 - fx) * values[row + 1, col] + fx * values[row + 1, col + 1]
            np.testing.assert_allclose(
                (1 - fm) * lower + fm * upper, level, rtol=1e-9, atol=0
            )


def _assert_posterior_image(ax: Axes, post: GridPosterior, colors: Palette) -> None:
    (image,) = ax.images
    gridlines = ax.get_xgridlines() + ax.get_ygridlines()
    assert all(not line.get_visible() for line in gridlines)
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
            levels = contour_levels(post, worlds.CONTOUR_MASSES)
            assert len(cs.levels) == 2
            np.testing.assert_allclose(cs.levels, levels, rtol=1e-12, atol=0)
            np.testing.assert_allclose(
                cs.get_edgecolors(), [to_rgba(colors.belief)] * 2, rtol=0, atol=1e-12
            )
            assert_contours_trace(cs, post)

            _assert_posterior_image(ax, post, colors)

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


def test_relative_spread_sentence_is_the_archives(replay: Replay) -> None:
    cov = replay.arrays["cov"]
    truth = np.abs(replay.arrays["true_params"])
    total = len(replay.arrays["observations"])
    first_sd = np.sqrt(np.diag(cov[1]))
    last_sd = np.sqrt(np.diag(cov[total]))
    a, b = 100 * first_sd / truth
    c, d = 100 * last_sd / truth
    fx, fm = first_sd / last_sd
    root = math.sqrt(total)
    assert (f"{a:.0f}", f"{b:.0f}") == ("11", "9")
    assert (f"{c:.1f}", f"{d:.1f}") == ("1.5", "1.3")
    assert (f"{fx:.1f}", f"{fm:.1f}", f"{root:.1f}") == ("7.2", "7.3", "7.1")
    expected = (
        "After the first reading, the standard deviation of the filter’s "
        f"weighted cloud is {a:.0f}% of the true value for x and {b:.0f}% for M; "
        f"after {total} readings it is {c:.1f}% and {d:.1f}%. That is a narrowing "
        f"by factors of {fx:.1f} and {fm:.1f}, against √{total} ≈ {root:.1f} "
        f"for averaging {total} independent, equally noisy readings."
    )
    assert worlds.relative_spread_sentence(replay) == expected
    negative_truth = Replay(replay.meta, {**replay.arrays, "true_params": -truth})
    assert worlds.relative_spread_sentence(negative_truth) == expected


def test_relative_spread_sentence_rejects_zero_truth(replay: Replay) -> None:
    zero_truth = Replay(
        replay.meta, {**replay.arrays, "true_params": np.array([0.0, 0.10])}
    )
    with pytest.raises(ValueError, match="true"):
        worlds.relative_spread_sentence(zero_truth)


def test_moves_sentence_counts_updates_with_proposals(replay: Replay) -> None:
    assert worlds.moves_sentence(replay) == (
        "In the run above, that step was taken during 13 of the 50 reading updates."
    )
    arrays = {
        "observations": np.zeros((3, 3)),
        "tempering_stages": np.array([1, 1, 1]),
        "mh_proposals": np.array([0, 5, 0]),
        "mh_acceptances": np.zeros(3, dtype=int),
    }
    fixture = Replay(
        {"n_observations": 3, "controls": {"rejuvenation_steps": 1}}, arrays
    )
    assert worlds.moves_sentence(fixture) == (
        "In the run above, that step was taken during 1 of the 3 reading updates."
    )
    no_moves = Replay(
        {**fixture.meta, "controls": {"rejuvenation_steps": 0}}, fixture.arrays
    )
    with pytest.raises(ValueError, match="rejuvenation_steps"):
        worlds.moves_sentence(no_moves)


def test_frames_figure_draws_the_archive_and_the_grids(replay: Replay) -> None:
    with style("light") as colors:
        fig = worlds.search_frames_figure(replay, colors)
    try:
        axes = all_axes(fig)
        assert len(axes) == 4
        assert worlds.F2_SIZE == (7.5, 5.4)
        np.testing.assert_array_equal(fig.get_size_inches(), worlds.F2_SIZE)
        for ax, row in zip(axes, worlds.F2_ROWS, strict=True):
            assert ax.get_title() == {
                0: "before any reading",
                1: "after 1 reading",
            }.get(row, f"after {row} readings")
            assert ax.get_subplotspec().get_gridspec().get_geometry() == (2, 2)
            assert len(ax.get_shared_x_axes().get_siblings(ax)) == 1
            assert len(ax.get_shared_y_axes().get_siblings(ax)) == 1
            (dots,) = [
                child for child in ax.collections if isinstance(child, PathCollection)
            ]
            assert_shown(dots, "scatter")
            np.testing.assert_allclose(
                dots.get_offsets(), replay.arrays["cloud"][row], rtol=1e-12, atol=0
            )
            np.testing.assert_allclose(
                dots.get_facecolors()[0, :3],
                to_rgba(colors.belief_alt)[:3],
                rtol=0,
                atol=1e-12,
            )
            (cs,) = [child for child in ax.collections if isinstance(child, ContourSet)]
            if row == 0:
                np.testing.assert_array_equal(cs.levels, [0.5])
                assert any(len(path.vertices) for path in cs.get_paths())
                np.testing.assert_allclose(
                    cs.get_edgecolors(), [to_rgba(colors.rule)], rtol=0, atol=1e-12
                )
                assert not ax.images
            else:
                post = worlds.frame_grid(replay, row)
                assert len(cs.levels) == 2
                np.testing.assert_allclose(
                    cs.levels,
                    contour_levels(post, worlds.CONTOUR_MASSES),
                    rtol=1e-12,
                    atol=0,
                )
                np.testing.assert_allclose(
                    cs.get_edgecolors(),
                    [to_rgba(colors.belief)] * 2,
                    rtol=0,
                    atol=1e-12,
                )
                assert_contours_trace(cs, post)
                _assert_posterior_image(ax, post, colors)
    finally:
        plt.close(fig)


def test_row_one_is_f1s_last_panel(replay: Replay) -> None:
    assert worlds.F2_ROWS[:2] == (0, 1)
    post = worlds.frame_grid(replay, 1)
    f1 = worlds.panel_grid(replay, (0, 1, 2))
    np.testing.assert_array_equal(post.x, f1.x)
    np.testing.assert_array_equal(post.m, f1.m)

    x, m = np.meshgrid(post.x, post.m)
    points = np.column_stack((x.ravel(), m.ravel()))
    log_likelihood = log_likelihood_at(replay, 1, (0, 1, 2), points)
    weights = np.exp(log_likelihood - log_likelihood.max())
    expected = (weights / weights.sum()).reshape(x.shape)
    np.testing.assert_allclose(post.probability, expected, rtol=1e-12, atol=0)
    np.testing.assert_array_equal(post.probability, f1.probability)


def test_f2_grids_resolve_their_posteriors(replay: Replay) -> None:
    for row in worlds.F2_ROWS:
        post = worlds.frame_grid(replay, row)
        assert post.probability.shape == worlds.GRID_SHAPE
        np.testing.assert_array_equal(
            [[post.x[0], post.x[-1]], [post.m[0], post.m[-1]]],
            replay.meta["prior_ranges"],
        )
        if row >= 1:
            assert min(grid_steps_per_sd(post)) >= 4, row


def test_frames_view_and_truth(replay: Replay) -> None:
    prior_low, prior_high = np.array(replay.meta["prior_ranges"]).T
    with style("light") as colors:
        fig = worlds.search_frames_figure(replay, colors)
    try:
        for ax, row in zip(all_axes(fig), worlds.F2_ROWS, strict=True):
            low, high = prior_low, prior_high
            if row:
                mean = replay.arrays["mean"][row]
                radius = 8 * np.sqrt(np.diag(replay.arrays["cov"][row]))
                low, high = (
                    np.maximum(low, mean - radius),
                    np.minimum(high, mean + radius),
                )
            np.testing.assert_allclose(
                [ax.get_xlim(), ax.get_ylim()],
                np.column_stack((low, high)),
                rtol=1e-12,
                atol=0,
            )
            truth = one(ax, "truth")
            assert isinstance(truth, Line2D)
            assert_shown(truth, "marks")
            np.testing.assert_allclose(
                [truth.get_xdata()[0], truth.get_ydata()[0]],
                replay.arrays["true_params"],
                rtol=1e-12,
                atol=0,
            )
    finally:
        plt.close(fig)


@pytest.mark.parametrize("theme", THEMES)
def test_convergence_truth_label_sits_right_of_the_axes(
    replay: Replay, theme: str
) -> None:
    with style(theme) as colors:
        fig = worlds.convergence_figure(replay, colors)
    try:
        fig.canvas.draw()
        for ax in all_axes(fig):
            (label,) = [text for text in ax.texts if text.get_text() == "truth"]
            extent = label.get_window_extent()
            assert extent.x0 >= ax.get_window_extent().x1
            assert fig.bbox.x0 <= extent.x0 and extent.x1 <= fig.bbox.x1
            assert fig.bbox.y0 <= extent.y0 and extent.y1 <= fig.bbox.y1
    finally:
        plt.close(fig)


def test_convergence_figure_reads_the_archive(replay: Replay) -> None:
    steps = np.arange(1, len(replay.arrays["observations"]) + 1)
    with style("light") as colors:
        fig = worlds.convergence_figure(replay, colors)
    try:
        axes = all_axes(fig)
        assert [ax.get_ylabel() for ax in axes] == ["position x", "mass M"]
        assert axes[-1].get_xlabel() == "reading"
        assert worlds.CONVERGENCE_SIZE == (7.5, 5.4)
        np.testing.assert_array_equal(fig.get_size_inches(), worlds.CONVERGENCE_SIZE)
        for j, ax in enumerate(axes):
            assert ax.get_subplotspec().get_gridspec().get_geometry() == (2, 1)
            assert any(
                line.get_visible() for line in ax.get_xgridlines() + ax.get_ygridlines()
            )
            (truth,) = [line for line in ax.lines if line.get_label() == "truth"]
            (line,) = [line for line in ax.lines if line is not truth]
            assert_shown(line, "line")
            mean = replay.arrays["mean"][1:, j]
            sd = np.sqrt(replay.arrays["cov"][1:, j, j])
            np.testing.assert_array_equal(line.get_xdata(), steps)
            np.testing.assert_allclose(line.get_ydata(), mean, rtol=1e-12, atol=0)
            (band,) = ax.collections
            assert_shown(band, "band")
            lower, upper = band_edges(band, steps)
            np.testing.assert_allclose(lower, mean - sd, rtol=1e-12, atol=0)
            np.testing.assert_allclose(upper, mean + sd, rtol=1e-12, atol=0)
            band_x = np.concatenate([path.vertices[:, 0] for path in band.get_paths()])
            np.testing.assert_array_equal([band_x.min(), band_x.max()], steps[[0, -1]])
            assert_shown(truth, "line")
            assert truth.get_linestyle() == "-"
            np.testing.assert_allclose(
                truth.get_ydata(),
                [replay.arrays["true_params"][j]] * 2,
                rtol=1e-12,
                atol=0,
            )
            (label,) = [text for text in ax.texts if text.get_text() == "truth"]
            assert_shown(label, "text")
    finally:
        plt.close(fig)
