import math
from pathlib import Path

import numpy as np
import pytest

from clocks._grid_posterior import (
    CENTRE,
    GridPosterior,
    clock_array_of,
    contour_levels,
    credible_threshold,
    grid_posterior,
    grid_steps_per_sd,
    log_likelihood_at,
    twin_of_truth,
)
from clocks._replay import Replay, load_replay
from clocks._support import point_mass_support_mask
from clocks.physics import clock_rates_batch
from clocks.types import ClockArray


@pytest.fixture(scope="module")
def replay() -> Replay:
    return load_replay(
        Path(__file__).resolve().parents[1] / "assets/replays/demo_1d.npz"
    )


def test_support_uses_every_clock_whatever_the_channels(replay: Replay) -> None:
    points = np.array([[5.0, 0.10]])
    for channels in ((1,), (1, 2), (0, 1, 2)):
        assert np.isneginf(log_likelihood_at(replay, 1, channels, points)[0]), channels


def test_support_matches_the_library_mask(replay: Replay) -> None:
    shape = (41, 41)
    post = grid_posterior(replay, 1, (0, 1, 2), shape=shape)
    x_range, m_range = replay.meta["prior_ranges"]
    grid_x, grid_m = np.meshgrid(
        np.linspace(*x_range, shape[1]), np.linspace(*m_range, shape[0])
    )
    expected = point_mass_support_mask(
        np.column_stack((grid_x.ravel(), grid_m.ravel())),
        n_masses=1,
        n_dims=1,
        clock_array=ClockArray(
            positions=replay.arrays["clock_positions"],
            track_offset=replay.meta["track_offset"],
        ),
        position_range=tuple(x_range),
        mass_range=tuple(m_range),
    )
    np.testing.assert_array_equal(post.support, expected.reshape(shape))


def test_probability_is_normalized_and_zero_off_support(replay: Replay) -> None:
    shape = (31, 41)
    post = grid_posterior(replay, 3, (0, 1, 2), shape=shape)
    x_range, m_range = replay.meta["prior_ranges"]
    np.testing.assert_array_equal(post.x, np.linspace(*x_range, shape[1]))
    np.testing.assert_array_equal(post.m, np.linspace(*m_range, shape[0]))
    assert post.probability.shape == shape
    assert post.probability.sum() == pytest.approx(1.0, rel=0, abs=1e-12)
    assert np.all(post.probability[~post.support] == 0.0)
    assert np.all(post.probability >= 0.0)


def test_no_readings_is_uniform_on_the_support(replay: Replay) -> None:
    post = grid_posterior(replay, 0, (0, 1, 2), shape=(41, 41))
    probability = post.probability[post.support]
    np.testing.assert_allclose(probability, 1.0 / probability.size, rtol=1e-12, atol=0)
    points = np.array([[2.5, 0.10], [5.0, 0.10]])
    np.testing.assert_array_equal(
        log_likelihood_at(replay, 0, (0, 1, 2), points), [0.0, -np.inf]
    )


@pytest.mark.parametrize("channels", [(1,), (1, 2), (0, 2), (0, 1, 2)])
def test_likelihood_differences_match_the_gaussian_by_hand(
    replay: Replay, channels: tuple[int, ...]
) -> None:
    points = np.array([[2.5, 0.10], [1.0, 0.05], [-3.0, 0.08]])
    actual = log_likelihood_at(replay, 3, channels, points)
    clocks = ClockArray(
        positions=replay.arrays["clock_positions"],
        track_offset=replay.meta["track_offset"],
    )
    rates = clock_rates_batch(points[:, :1], points[:, 1], clocks)
    observations = replay.arrays["observations"][:3, channels]
    residual = (observations[:, None, :] - rates[None, :, channels]) / replay.meta[
        "noise_std"
    ]
    expected = -0.5 * np.sum(residual**2, axis=(0, 2))
    np.testing.assert_allclose(actual - actual[0], expected - expected[0], rtol=1e-9)


def test_twin_matches_the_centre_clock(replay: Replay) -> None:
    twin = twin_of_truth(replay)
    assert twin[0] == 1.0
    assert twin[1] == pytest.approx(0.10 * math.sqrt(2.0) / math.sqrt(7.25), rel=1e-12)
    points = np.array([replay.arrays["true_params"], twin])
    clocks = clock_array_of(replay)
    assert clocks.positions[CENTRE, 0] == 0.0
    rates = clock_rates_batch(points[:, :1], points[:, 1], clocks)
    assert abs(rates[0, CENTRE] - rates[1, CENTRE]) <= 1e-15
    likelihoods = log_likelihood_at(replay, 3, (1,), points)
    assert abs(likelihoods[0] - likelihoods[1]) <= 1e-9


@pytest.mark.parametrize("x_twin", [3.5, 5.0])
def test_twin_outside_the_support_raises(replay: Replay, x_twin: float) -> None:
    with pytest.raises(ValueError, match="outside the support"):
        twin_of_truth(replay, x_twin)


def test_arguments_are_validated(replay: Replay) -> None:
    points = np.array([[2.5, 0.10]])
    for n_readings, channels in [
        (-1, (1,)),
        (51, (1,)),
        (1, ()),
        (1, (3,)),
        (1, (1, 1)),
    ]:
        with pytest.raises(ValueError):
            log_likelihood_at(replay, n_readings, channels, points)
        with pytest.raises(ValueError):
            grid_posterior(replay, n_readings, channels, shape=(2, 2))
    for shape in ((1, 2), (2, 1)):
        with pytest.raises(ValueError):
            grid_posterior(replay, 1, (1,), shape=shape)


def _one_row_posterior(probabilities: tuple[float, ...]) -> GridPosterior:
    probability = np.array([probabilities])
    return GridPosterior(
        x=np.arange(len(probabilities), dtype=np.float64),
        m=np.array([0.0]),
        probability=probability,
        support=probability > 0.0,
    )


def test_credible_threshold() -> None:
    post = _one_row_posterior((0.1, 0.4, 0.2, 0.3))
    assert credible_threshold(post, 0.5) == 0.3
    assert credible_threshold(post, 0.9) == 0.2
    assert credible_threshold(post, 1.0) == 0.1
    for mass in (0.0, 1.1):
        with pytest.raises(ValueError):
            credible_threshold(post, mass)

    post6 = _one_row_posterior((0.4, 0.3, 0.2, 0.1 - 5e-13, 5e-13, 0.0))
    assert credible_threshold(post6, 1.0) == 5e-13
    assert credible_threshold(post6, 0.9) == 0.2


def test_grid_steps_per_sd_weights_by_probability() -> None:
    post = GridPosterior(
        x=np.array([0.0, 1.0, 2.0]),
        m=np.array([0.0, 0.5]),
        probability=np.array([[0.5, 0.0, 0.25], [0.25, 0.0, 0.0]]),
        support=np.ones((2, 3), dtype=bool),
    )
    assert grid_steps_per_sd(post) == pytest.approx(
        (math.sqrt(0.75), math.sqrt(0.1875)), rel=1e-12
    )


def test_contour_levels_ascend() -> None:
    post = _one_row_posterior((0.1, 0.4, 0.2, 0.3))
    assert contour_levels(post) == [0.2, 0.3]
    assert contour_levels(post, masses=(0.5, 0.9)) == [0.2, 0.3]

    with pytest.raises(ValueError):
        contour_levels(_one_row_posterior((0.95, 0.05)))
