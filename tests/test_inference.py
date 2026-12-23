"""Regression tests for the inference module's resampling primitives."""

from collections.abc import Callable

import numpy as np
import pytest
from numpy.typing import NDArray

from clocks.inference import (
    ParticleFilter,
    _cumulative_weights,
    _residual_indices,
    _stratified_indices,
    _systematic_indices,
)
from clocks.types import Observation

Resampler = Callable[[NDArray[np.floating], int, np.random.Generator], NDArray[np.intp]]
RESAMPLERS = [_systematic_indices, _stratified_indices, _residual_indices]


class _EndpointRng:
    """RNG double returning the largest legal uniform value below one."""

    def uniform(self, size: int | None = None) -> float | NDArray[np.float64]:
        value = np.nextafter(1.0, 0.0)
        if size is None:
            return value
        return np.full(size, value)


class _EndpointMoveRng(_EndpointRng):
    """Endpoint uniforms, zero MH displacement, and MH draws that accept."""

    def normal(self, size: tuple[int, int]) -> NDArray[np.float64]:
        return np.zeros(size)

    def random(self, size: int) -> NDArray[np.float64]:
        return np.full(size, 0.5)


class _ZeroUniformRng:
    """RNG double returning the smallest legal uniform value, zero."""

    def uniform(self, size: int | None = None) -> float | NDArray[np.float64]:
        return 0.0 if size is None else np.zeros(size)


@pytest.mark.parametrize("helper", RESAMPLERS)
@pytest.mark.parametrize(
    "weights",
    [
        np.array(1.0),
        np.array([[0.5, 0.5]]),
        np.array([]),
        np.array([0.5, np.nan]),
        np.array([0.5, np.inf]),
        np.array([1.1, -0.1]),
        np.array([0.4, 0.5]),
        np.array([0.4, 0.600000000002]),
        np.array([0.2, 0.2, 0.2, 0.2, 0.19], dtype=np.float32),
    ],
)
def test_resampling_rejects_invalid_weights(
    helper: Resampler, weights: NDArray[np.floating]
) -> None:
    with pytest.raises(ValueError):
        helper(weights, 5, np.random.default_rng(0))


@pytest.mark.parametrize("helper", RESAMPLERS)
@pytest.mark.parametrize("n_draws", [True, False, 0, -1, 1.5])
def test_resampling_rejects_invalid_draw_counts(
    helper: Resampler, n_draws: object
) -> None:
    with pytest.raises(ValueError):
        helper(np.array([0.5, 0.5]), n_draws, np.random.default_rng(0))  # type: ignore[arg-type]


@pytest.mark.parametrize("helper", RESAMPLERS)
def test_resampling_output_length_dtype_and_bounds(helper: Resampler) -> None:
    indices = helper(np.array([0.1, 0.2, 0.3, 0.4]), 11, np.random.default_rng(4))
    assert indices.shape == (11,)
    assert indices.dtype == np.intp
    assert np.all((0 <= indices) & (indices < 4))


@pytest.mark.parametrize("helper", [_systematic_indices, _stratified_indices])
def test_resampling_clips_against_source_length_not_draw_count(
    helper: Resampler,
) -> None:
    indices = helper(np.array([0.1, 0.1, 0.1, 0.1, 0.6]), 1, np.random.default_rng(0))
    np.testing.assert_array_equal(indices, np.array([4], dtype=np.intp))


def test_residual_regression_selects_second_source_index() -> None:
    weights = np.array([0.20, 0.19, 0.21, 0.20, 0.20])
    indices = _residual_indices(weights, 5, np.random.default_rng(0))
    np.testing.assert_array_equal(indices, np.array([0, 2, 3, 4, 1], dtype=np.intp))


def test_residual_empirical_frequencies_match_weights() -> None:
    weights = np.array([0.20, 0.19, 0.21, 0.20, 0.20])
    rng = np.random.default_rng(1234)
    counts = np.zeros(len(weights), dtype=int)
    for _ in range(2_000):
        counts += np.bincount(
            _residual_indices(weights, 5, rng), minlength=len(weights)
        )
    np.testing.assert_allclose(counts / counts.sum(), weights, atol=0.01)


def test_residual_zero_remainder_uses_deterministic_copies() -> None:
    indices = _residual_indices(
        np.array([0.25, 0.5, 0.25]), 4, np.random.default_rng(0)
    )
    np.testing.assert_array_equal(indices, np.array([0, 1, 1, 2], dtype=np.intp))


@pytest.mark.parametrize("helper", [_systematic_indices, _stratified_indices])
def test_rounded_endpoint_never_selects_zero_weight_source(
    helper: Resampler,
) -> None:
    weights = np.array([0.0, 0.25, 0.0, 0.75, 0.0])
    indices = helper(weights, 4, _EndpointRng())  # type: ignore[arg-type]
    assert np.all(weights[indices] > 0)


def test_residual_rounded_endpoint_never_selects_zero_weight_source() -> None:
    weights = np.array([0.2, 0.2, 0.2, 0.2, 0.2, 0.0])
    indices = _residual_indices(weights, 4, _EndpointRng())  # type: ignore[arg-type]
    assert np.all(weights[indices] > 0)


@pytest.mark.parametrize("helper", RESAMPLERS)
def test_accepts_normalized_float32_weights(helper: Resampler) -> None:
    indices = helper(np.array([0.2] * 5, dtype=np.float32), 7, np.random.default_rng(0))
    assert indices.shape == (7,)


def test_rejects_large_float32_vector_summing_to_point_99() -> None:
    weights = np.full(100_000, 0.99 / 100_000, dtype=np.float32)
    with pytest.raises(ValueError, match="sum to one"):
        _systematic_indices(weights, 5, np.random.default_rng(0))


def test_rejects_zero_total_float16_without_dividing() -> None:
    weights = np.zeros(2_048, dtype=np.float16)
    with np.errstate(all="raise"), pytest.raises(ValueError, match="strictly positive"):
        _systematic_indices(weights, 5, np.random.default_rng(0))


@pytest.mark.parametrize("dtype", [np.float16, np.float32, np.float64, np.longdouble])
def test_rejects_materially_non_normalized_floating_dtypes(
    dtype: type[np.floating],
) -> None:
    weights = np.array([0.2, 0.2, 0.2, 0.2, 0.19], dtype=dtype)
    with pytest.raises(ValueError, match="sum to one"):
        _systematic_indices(weights, 5, np.random.default_rng(0))


@pytest.mark.parametrize("helper", RESAMPLERS)
def test_trailing_zero_weight_is_never_selected_at_the_endpoint(
    helper: Resampler,
) -> None:
    weights = np.array([1 / 7] * 7 + [0.0])
    assert np.cumsum(weights)[6] < 1.0  # premise: the sum rounds below one
    indices = helper(weights, 8, _EndpointRng())  # type: ignore[arg-type]
    np.testing.assert_array_equal(indices, [0, 1, 2, 3, 4, 5, 6, 6])


@pytest.mark.parametrize("helper", RESAMPLERS)
def test_interior_and_trailing_zero_weights_are_never_selected(
    helper: Resampler,
) -> None:
    # Kills "repair only the final two entries" (selects 8), "repair only the
    # last positive index" (selects 9) and "last positive = count_nonzero - 1"
    # (selects 6).
    weights = np.array([1 / 7] * 6 + [0.0, 1 / 7, 0.0, 0.0])
    indices = helper(weights, 8, _EndpointRng())  # type: ignore[arg-type]
    np.testing.assert_array_equal(indices, [0, 1, 2, 3, 4, 5, 7, 7])


def test_residual_draws_its_remainder_only_from_positive_fractions() -> None:
    # Every weight is positive, but the fractional remainders are
    # [1/7]*7 + [0]; before the fix the eighth draw is a copy of index 7,
    # whose remainder is zero.
    weights = np.array([1 / 56] * 7 + [7 / 8])
    indices = _residual_indices(weights, 8, _EndpointRng())  # type: ignore[arg-type]
    np.testing.assert_array_equal(indices, [7] * 7 + [6])


@pytest.mark.parametrize("helper", RESAMPLERS)
@pytest.mark.parametrize(
    "rng_factory",
    [_EndpointRng, _ZeroUniformRng, lambda: np.random.default_rng(3)],
    ids=["endpoint", "zero", "seeded"],
)
def test_single_positive_weight_is_always_selected(
    helper: Resampler, rng_factory: Callable[[], object]
) -> None:
    indices = helper(np.array([0.0, 0.0, 1.0, 0.0]), 5, rng_factory())  # type: ignore[arg-type]
    np.testing.assert_array_equal(indices, [2] * 5)


def test_residual_fraction_draw_at_zero_skips_a_zero_fraction() -> None:
    # Remainders [0, 0.5, 0.5]: a zero draw must land on index 1, not on
    # index 0, whose remainder is zero (side="left" picks 0).
    weights = np.array([0.5, 0.25, 0.25])
    indices = _residual_indices(weights, 2, _ZeroUniformRng())  # type: ignore[arg-type]
    np.testing.assert_array_equal(indices, [0, 1])


@pytest.mark.parametrize("method", ["systematic", "stratified", "residual"])
def test_update_never_resamples_a_zero_weight_particle(method: str) -> None:
    initial = np.array([[0.0]] * 7 + [[40.0]])
    pf = ParticleFilter(
        8,
        lambda rng, n: initial.copy(),
        lambda p: p,
        1.0,
        log_prior_density=lambda p: np.zeros(len(p)),
        forward_model_batch=lambda p: p,
        resampling=method,
        ess_target=7 / 8,
        rng=_EndpointMoveRng(),  # type: ignore[arg-type]
    )
    pf.update(Observation(np.array([0.0]), 0.0))
    assert pf.last_diagnostics.tempering_stages == 1
    assert pf.last_diagnostics.mh_proposals == 16  # resampling happened
    np.testing.assert_array_equal(pf.state.particles, np.zeros((8, 1)))


def test_cumulative_weights_stay_sorted_and_end_at_one() -> None:
    weights = np.array([1 / 9] * 9 + [2.0**-60, 0.0, 0.0])
    assert np.cumsum(weights)[8] > 1.0  # premise: the sum overshoots early
    cumulative = _cumulative_weights(weights)
    assert np.all(np.diff(cumulative) >= 0.0)
    assert cumulative.max() == 1.0
    assert np.all(cumulative[9:] == 1.0)
    assert np.all(_cumulative_weights(np.array([1 / 7] * 7 + [0.0]))[6:] == 1.0)
