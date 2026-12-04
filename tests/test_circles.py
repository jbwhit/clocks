import math
from itertools import combinations
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pytest
from _figure_artists import one
from matplotlib.collections import PathCollection
from matplotlib.colors import to_hex
from matplotlib.lines import Line2D
from matplotlib.patches import Circle as CirclePatch
from numpy.typing import NDArray

from clocks._circles import (
    F3_SIZE,
    LEFT_PAIRS,
    RIGHT_PAIRS,
    ROW_X,
    Bisector,
    Circle,
    equal_ratio_figure,
    equal_ratio_locus,
    potential_from_rate,
)
from clocks._replay import Replay, load_replay
from clocks._style import style
from clocks.physics import clock_rates_batch
from clocks.types import ClockArray


@pytest.fixture(scope="module")
def replay() -> Replay:
    return load_replay(
        Path(__file__).resolve().parents[1] / "assets/replays/demo_2d.npz"
    )


def _rates(replay: Replay, clocks: NDArray, points: NDArray) -> NDArray:
    clock_array = ClockArray(positions=clocks, track_offset=replay.meta["track_offset"])
    masses = np.full(len(points), replay.arrays["true_params"][2])
    return clock_rates_batch(points, masses, clock_array)


def _row() -> NDArray:
    return np.column_stack((ROW_X, np.zeros(len(ROW_X))))


def _loci(
    replay: Replay, clocks: NDArray, rates: NDArray, pairs: tuple[tuple[int, int], ...]
) -> list[Circle]:
    potentials = potential_from_rate(rates)
    circles = []
    for i, j in pairs:
        locus = equal_ratio_locus(
            tuple(clocks[i]),
            tuple(clocks[j]),
            potentials[i],
            potentials[j],
            replay.meta["track_offset"],
        )
        assert isinstance(locus, Circle)
        circles.append(locus)
    assert len(circles) == 3
    return circles


def _assert_centres_in_box(replay: Replay, circles: list[Circle]) -> None:
    (x_min, x_max), (y_min, y_max) = replay.meta["prior_ranges"][:2]
    for (x, y), _ in circles:
        assert x_min <= x <= x_max
        assert y_min <= y <= y_max


@pytest.mark.parametrize(
    ("phi1", "phi2", "offset", "case"),
    [
        pytest.param(-0.3, -0.1, 0.0, "circle", id="circle"),
        pytest.param(-0.3, -0.1, 1.5, "point", id="point"),
        pytest.param(-0.3, -0.1, 2.0, "empty", id="empty"),
        pytest.param(-0.2, -0.2, 0.0, "bisector", id="equal"),
        pytest.param(-0.2, -0.2 * (1 + 1e-14), 0.0, "bisector", id="near-equal"),
    ],
)
def test_locus_cases(phi1: float, phi2: float, offset: float, case: str) -> None:
    locus = equal_ratio_locus((0, 0), (4, 0), phi1, phi2, offset)
    if case == "circle":
        assert isinstance(locus, Circle)
        assert locus.centre == pytest.approx((-0.5, 0.0), abs=1e-12)
        assert locus.radius == pytest.approx(1.5, abs=1e-12)
    elif case == "point":
        assert type(locus) is tuple
        assert locus == pytest.approx((-0.5, 0.0), abs=1e-12)
    elif case == "empty":
        assert locus is None
    else:
        assert isinstance(locus, Bisector)
        assert locus.point == (2.0, 0.0)
        assert locus.direction in ((0.0, 1.0), (0.0, -1.0))


def test_potential_from_rate() -> None:
    rate = math.sqrt(0.9)
    assert potential_from_rate(rate) == pytest.approx(-0.05, abs=1e-15)
    np.testing.assert_allclose(
        potential_from_rate(np.array([rate, 1.0])), [-0.05, 0.0], rtol=0, atol=1e-15
    )


def test_archive_rates_are_the_truths(replay: Replay) -> None:
    truth = replay.arrays["true_params"][:2]
    (rates,) = _rates(replay, replay.arrays["clock_positions"], truth[None, :])
    np.testing.assert_allclose(rates, replay.arrays["true_rates"], rtol=1e-12, atol=0)


def test_truth_lies_on_every_drawn_left_circle(replay: Replay) -> None:
    truth = replay.arrays["true_params"][:2]
    circles = _loci(
        replay,
        replay.arrays["clock_positions"],
        replay.arrays["true_rates"],
        LEFT_PAIRS,
    )
    for centre, radius in circles:
        assert math.dist(truth, centre) == pytest.approx(radius, abs=1e-9)
    _assert_centres_in_box(replay, circles)
    a, b, c = (np.asarray(circle.centre) for circle in circles)
    area = abs(np.linalg.det([b - a, c - a])) / 2.0
    assert area >= 0.5


def test_left_circles_cross_again_only_outside_the_box(replay: Replay) -> None:
    """Catches two left circles crossing a second time inside the prior box,
    which would break page 4's claim that the left three meet nowhere but the
    truth. Two circles through the truth cross again at its reflection across
    the line of their centres. It is not the only guard on the choice of
    pairs: over every choice of three pairs among the archive's eight clocks,
    each one that fails here also fails
    ``test_truth_lies_on_every_drawn_left_circle`` (enumerated on the
    committed ``demo_2d`` archive when this was written)."""
    truth = replay.arrays["true_params"][:2]
    circles = _loci(
        replay,
        replay.arrays["clock_positions"],
        replay.arrays["true_rates"],
        LEFT_PAIRS,
    )
    (x_min, x_max), (y_min, y_max) = replay.meta["prior_ranges"][:2]
    for first, second in combinations(circles, 2):
        a, b = np.asarray(first.centre), np.asarray(second.centre)
        along = (b - a) / np.linalg.norm(b - a)
        offset = truth - a
        crossing = a + 2 * (offset @ along) * along - offset
        for circle in (first, second):
            assert math.dist(crossing, circle.centre) == pytest.approx(
                circle.radius, abs=1e-9
            )
        assert math.dist(crossing, truth) > 1e-6  # the circles are not tangent
        assert not (x_min <= crossing[0] <= x_max and y_min <= crossing[1] <= y_max)


def test_row_cannot_tell_the_truth_from_its_mirror(replay: Replay) -> None:
    x, y = replay.arrays["true_params"][:2]
    points = np.array([[x, y], [x, -y]])
    clocks = _row()
    truth_rates, mirror_rates = _rates(replay, clocks, points)
    np.testing.assert_allclose(truth_rates, mirror_rates, rtol=0, atol=1e-15)
    for centre, radius in _loci(replay, clocks, truth_rates, RIGHT_PAIRS):
        assert centre[1] == pytest.approx(0.0, abs=1e-12)
        for point in points:
            assert math.dist(point, centre) == pytest.approx(radius, abs=1e-9)


def test_right_loci_are_distinct(replay: Replay) -> None:
    clocks = _row()
    (rates,) = _rates(replay, clocks, replay.arrays["true_params"][None, :2])
    circles = _loci(replay, clocks, rates, RIGHT_PAIRS)
    _assert_centres_in_box(replay, circles)
    for first, second in combinations(circles, 2):
        assert (
            math.dist(first.centre, second.centre) > 1e-9
            or abs(first.radius - second.radius) > 1e-9
        )


def test_equal_ratio_figure_draws_the_loci(replay: Replay) -> None:
    truth = replay.arrays["true_params"][:2]
    row = _row()
    (row_rates,) = _rates(replay, row, truth[None, :])
    expected = (
        (replay.arrays["clock_positions"], replay.arrays["true_rates"], LEFT_PAIRS),
        (row, row_rates, RIGHT_PAIRS),
    )
    with style("light") as colors:
        fig = equal_ratio_figure(replay, colors)
    try:
        left, right = fig.axes
        np.testing.assert_array_equal(fig.get_size_inches(), F3_SIZE)
        x_box, y_box = replay.meta["prior_ranges"][:2]
        for ax, (clocks, rates, pairs) in zip(fig.axes, expected, strict=True):
            assert ax.get_visible()
            assert ax.get_aspect() == 1.0
            assert ax.get_xlim() == tuple(x_box)
            assert ax.get_ylim() == tuple(y_box)

            patches = [patch for patch in ax.patches if patch.get_gid() == "locus"]
            assert len(patches) == 3
            for patch in patches:
                assert isinstance(patch, CirclePatch)
                assert patch.get_visible()
                assert not patch.get_fill()
            drawn = sorted((*patch.center, patch.radius) for patch in patches)
            computed = sorted(
                (*centre, radius)
                for centre, radius in _loci(replay, clocks, rates, pairs)
            )
            np.testing.assert_allclose(drawn, computed, rtol=0, atol=1e-9)

            clock_markers = one(ax, "clocks")
            assert isinstance(clock_markers, PathCollection)
            assert clock_markers.get_visible()
            np.testing.assert_array_equal(clock_markers.get_offsets(), clocks)
            truth_marker = one(ax, "truth")
            assert isinstance(truth_marker, Line2D)
            assert truth_marker.get_visible()
            np.testing.assert_array_equal(truth_marker.get_xydata(), [truth])

        assert not left.findobj(match=lambda artist: artist.get_gid() == "mirror")
        mirror = one(right, "mirror")
        assert isinstance(mirror, Line2D)
        assert mirror.get_visible()
        np.testing.assert_array_equal(mirror.get_xydata(), [[truth[0], -truth[1]]])
    finally:
        plt.close(fig)


def _ring_style(ring: PathCollection) -> object:
    """The ring's line style as its circle declares it, undoing the dash scaling."""
    ((offset, dashes),) = ring.get_linestyle()
    if dashes is None:
        return "solid"
    (width,) = ring.get_linewidth()
    return (offset, tuple(round(dash / width, 9) for dash in dashes))


def test_each_pairs_rings_sit_on_its_clocks_in_its_circles_colour(
    replay: Replay,
) -> None:
    """Only this catches a ring on the wrong clock, or in another circle's colour
    or line style: the rings are how a reader tells which two clocks each circle
    belongs to."""
    truth = replay.arrays["true_params"][:2]
    row = _row()
    (row_rates,) = _rates(replay, row, truth[None, :])
    expected = (
        (replay.arrays["clock_positions"], replay.arrays["true_rates"], LEFT_PAIRS),
        (row, row_rates, RIGHT_PAIRS),
    )
    with style("light") as colors:
        fig = equal_ratio_figure(replay, colors)
    try:
        for ax, (clocks, rates, pairs) in zip(fig.axes, expected, strict=True):
            loci = [patch for patch in ax.patches if patch.get_gid() == "locus"]
            rings = [item for item in ax.collections if item.get_gid() == "pair"]
            circles = _loci(replay, clocks, rates, pairs)
            assert len(loci) == len(rings) == 3
            for (i, j), circle, locus, ring in zip(
                pairs, circles, loci, rings, strict=True
            ):
                np.testing.assert_allclose(
                    (*locus.center, locus.radius),
                    (*circle.centre, circle.radius),
                    rtol=0,
                    atol=1e-9,
                )
                assert ring.get_visible()
                np.testing.assert_array_equal(ring.get_offsets(), clocks[[i, j]])
                (edge,) = ring.get_edgecolor()
                assert to_hex(edge) == to_hex(locus.get_edgecolor())
                assert len(ring.get_facecolor()) == 0  # a hollow ring
                assert _ring_style(ring) == locus.get_linestyle()
            # The three pairs differ in colour, line style and ring size, so a
            # clock shared by two pairs carries two distinct rings.
            assert len({to_hex(locus.get_edgecolor()) for locus in loci}) == 3
            assert len({str(locus.get_linestyle()) for locus in loci}) == 3
            assert len({ring.get_sizes()[0] for ring in rings}) == 3
    finally:
        plt.close(fig)
