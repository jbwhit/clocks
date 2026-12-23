"""Tests for the distinct-particle count and the ``converged()`` heuristic."""

import numpy as np

from clocks.inference import ModelComparison, ParticleFilter
from clocks.types import Observation, ParticleState


def _filter_at(clouds: list[list[list[float]]]) -> ParticleFilter:
    """A two-particle filter whose history is the given equal-weight clouds."""
    pf = ParticleFilter(
        2,
        lambda rng, n: np.zeros((n, 1)),
        lambda p: p,
        1.0,
        log_prior_density=lambda p: np.zeros(len(p)),
    )
    pf._history = [
        ParticleState(np.array(cloud), np.full(len(cloud), 1.0 / len(cloud)), i)
        for i, cloud in enumerate(clouds)
    ]
    pf._state = pf._history[-1]
    return pf


class _StillRng:
    """Deterministic RNG: fixed systematic offset and zero MH displacement."""

    def uniform(self, size: int | None = None) -> float | np.ndarray:
        if size is None:
            return 0.25
        return np.full(size, 0.25)

    def normal(self, size: tuple[int, int]) -> np.ndarray:
        return np.zeros(size)

    def random(self, size: int) -> np.ndarray:
        return np.full(size, 0.5)


def test_distinct_counts_whole_rows_that_carry_weight() -> None:
    particles = np.array([[1, 2], [1, 2], [1, 3], [4, 2], [4, 5]], dtype=float)
    weights = np.array([0.25, 0.25, 0.5, 5e-324, 0.0])
    assert weights.sum() == 1.0  # premise: a valid ParticleState
    pf = ParticleFilter(
        5,
        lambda rng, n: particles.copy(),
        lambda p: p,
        1.0,
        log_prior_density=lambda p: np.zeros(len(p)),
    )
    pf._state = ParticleState(particles, weights, 0)
    distinct = pf.estimate()["distinct"]
    assert distinct == 3 and type(distinct) is int
    forwarded = pf.converged()["distinct"]
    assert forwarded == 3 and type(forwarded) is int
    from_comparison = ModelComparison({1: pf}).estimate(1)["distinct"]
    assert from_comparison == 3 and type(from_comparison) is int
    # One copy of (1, 2) is weightless, the other is not: deduplicating
    # first and reading only the first (or last) occurrence's weight gives 2.
    for duplicated in ([0.0, 0.5], [0.5, 0.0]):
        weights = np.array([*duplicated, 0.5, 5e-324, 0.0])
        pf._state = ParticleState(particles, weights, 0)
        assert pf.estimate()["distinct"] == 3


def test_distinct_compares_rows_exactly() -> None:
    a, b = 1.0, 1.0 + 1e-9
    assert a != b and abs((b - a) - 1e-9) < 1e-15  # premise: a tiny real gap
    pf = _filter_at([[[a, 2.0], [b, 2.0]]])
    assert pf.estimate()["distinct"] == 2


def test_distinct_sees_a_collapse_that_ess_cannot() -> None:
    initial = np.array([[0.0]] + [[10.0 + k] for k in range(7)])
    pf = ParticleFilter(
        8,
        lambda rng, n: initial.copy(),
        lambda p: p,
        1.0,
        log_prior_density=lambda p: np.zeros(len(p)),
        forward_model_batch=lambda p: p,
        ess_target=1 / 8,
        rng=_StillRng(),  # type: ignore[arg-type]
    )
    before = pf.estimate()
    assert before["ess"] == 8.0 and before["distinct"] == 8
    pf.update(Observation(np.array([0.0]), 0.0))
    assert pf.last_diagnostics.mh_proposals == 16  # premise: it resampled
    after = pf.estimate()
    assert after["ess"] == 8.0  # ESS reports a full, healthy cloud ...
    assert after["distinct"] == 1  # ... of one hypothesis


def test_converged_accepts_a_stable_collapsed_cloud() -> None:
    info = _filter_at([[[1.0], [1.0]]] * 10).converged()
    assert info["converged"] is True and info["estimates_stable"] is True
    assert info["distinct"] == 1


def test_converged_rejects_a_stable_spread_cloud() -> None:
    info = _filter_at([[[0.0], [1.0]]] * 10).converged()
    assert info["estimates_stable"] is True
    assert info["converged"] is False
    assert info["distinct"] == 2  # one distinct weight value, two particles


def test_converged_requires_every_parameter_to_be_concentrated() -> None:
    info = _filter_at([[[1.0, 0.0], [1.0, 1.0]]] * 10).converged()
    assert info["estimates_stable"] is True
    assert info["per_param_converged"].tolist() == [True, False]
    assert info["converged"] is False


def test_converged_rejects_a_drifting_collapsed_cloud() -> None:
    clouds = [[[1.0 + 0.002 * t], [1.0 + 0.002 * t]] for t in range(10)]
    info = _filter_at(clouds).converged()
    assert bool(np.all(info["per_param_converged"])) is True
    assert info["estimates_stable"] is False
    assert info["converged"] is False
