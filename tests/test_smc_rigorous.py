"""Correctness tests for adaptive tempered resample-move SMC."""

import copy
import math
import warnings
from collections.abc import Sequence

import numpy as np
import pytest
from numpy.typing import NDArray
from scipy.special import logsumexp
from scipy.stats import multivariate_normal, norm

import clocks.inference as inference_module
from clocks.inference import (
    GaussianObservationStats,
    ModelComparison,
    ParticleFilter,
    _effective_sample_size,
    _next_beta,
    _normalize_log_weights,
)
from clocks.types import Observation, ParticleState


def _normal_filter(seed: int, n_particles: int = 40_000) -> ParticleFilter:
    tau = 1.2

    def sample(rng: np.random.Generator, n: int) -> np.ndarray:
        return rng.normal(0.0, tau, size=(n, 1))

    def log_prior(values: np.ndarray) -> np.ndarray:
        return norm.logpdf(values[:, 0], loc=0.0, scale=tau)

    return ParticleFilter(
        n_particles,
        sample,
        lambda value: value.copy(),
        0.25,
        log_prior_density=log_prior,
        forward_model_batch=lambda values: values.copy(),
        ess_target=0.8,
        rejuvenation_steps=2,
        rng=np.random.default_rng(seed),
    )


def test_sufficient_statistics_match_direct_gaussian_sum() -> None:
    observations = np.array([[0.2, -0.1], [0.3, 0.0], [0.4, 0.2]])
    predicted = np.array([[0.25, 0.05], [0.5, -0.2]])
    stats = GaussianObservationStats.empty(2)
    for row in observations:
        stats = stats.add(row)

    actual = stats.log_likelihood(predicted, noise_std=0.3)
    expected = np.array(
        [
            sum(np.sum(norm.logpdf(row, loc=mu, scale=0.3)) for row in observations)
            for mu in predicted
        ]
    )

    np.testing.assert_allclose(actual, expected, rtol=1e-13, atol=1e-13)


def test_sufficient_statistics_are_stable_near_unit_rates_at_low_noise() -> None:
    scale = 1e-9
    observations = np.array(
        [
            [1.0 + scale, 1.0 - 2.0 * scale],
            [1.0 - scale, 1.0 + scale],
            [1.0 + 2.0 * scale, 1.0 - scale],
        ]
    )
    predicted = np.array(
        [
            [1.0, 1.0],
            [1.0 + scale / 2.0, 1.0 - scale / 2.0],
        ]
    )
    noise_std = scale / 10.0
    stats = GaussianObservationStats.empty(2)
    for row in observations:
        stats = stats.add(row)

    actual = stats.log_likelihood(predicted, noise_std)
    residuals = observations[:, np.newaxis, :] - predicted[np.newaxis, :, :]
    expected = -observations.shape[0] * observations.shape[1] * math.log(
        noise_std * math.sqrt(2.0 * math.pi)
    ) - np.sum(residuals**2, axis=(0, 2)) / (2.0 * noise_std**2)

    np.testing.assert_allclose(actual, expected, rtol=1e-8, atol=1e-8)


def test_sufficient_statistics_match_direct_sum_for_symmetric_unit_rates() -> None:
    values = 1.0 + 1e-9 * np.where(np.arange(100) % 2, 1, -1)
    prediction = np.array([[1.0]])
    sigma = 1e-9
    stats = GaussianObservationStats.empty(1)
    for value in values:
        stats = stats.add(np.array([value]))

    actual = stats.log_likelihood(prediction, sigma)[0]
    expected = sum(
        -math.log(sigma * math.sqrt(2.0 * math.pi))
        - (value - prediction[0, 0]) ** 2 / (2.0 * sigma**2)
        for value in values
    )

    assert actual == pytest.approx(expected, rel=1e-13, abs=1e-13)


def test_centered_sufficient_statistics_are_deeply_immutable() -> None:
    origin = np.array([1.0, 2.0])
    centered_sum = np.array([0.2, -0.1])
    stats = GaussianObservationStats(3.0, origin, centered_sum, 5.0)
    origin[0] = 99.0
    centered_sum[0] = 99.0

    np.testing.assert_array_equal(stats.origin, [1.0, 2.0])
    np.testing.assert_array_equal(stats.centered_sum, [0.2, -0.1])
    with pytest.raises(ValueError, match="WRITEABLE"):
        stats.origin.setflags(write=True)
    with pytest.raises(ValueError, match="WRITEABLE"):
        stats.centered_sum.setflags(write=True)


def test_centered_statistics_avoid_raw_square_overflow_for_zero_residual() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        stats = GaussianObservationStats.empty(1).add(np.array([1e308]))
        actual = stats.log_likelihood(np.array([[1e308]]), noise_std=1.0)

    expected = np.array([-math.log(math.sqrt(2.0 * math.pi))])
    np.testing.assert_allclose(actual, expected, rtol=0.0, atol=0.0)


def test_centered_statistics_reject_unrepresentable_update_without_warning() -> None:
    stats = GaussianObservationStats.empty(1).add(np.array([1e308]))

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match="centered.*finite"):
            stats.add(np.array([-1e308]))


def test_extreme_prediction_has_negative_infinite_likelihood_without_warning() -> None:
    stats = GaussianObservationStats.empty(1).add(np.array([1e308]))
    predictions = np.array([[-1e308], [1e308]])

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        actual = stats.log_likelihood(predictions, noise_std=1.0)

    assert actual[0] == -np.inf
    assert actual[1] == -math.log(math.sqrt(2.0 * math.pi))


def test_large_noise_has_finite_normalizer_and_stable_scaled_residuals() -> None:
    sigma = 1e308
    stats = GaussianObservationStats.empty(1).add(np.array([1e308]))
    predictions = np.array([[-1e308], [1e308]])

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        actual = stats.log_likelihood(predictions, noise_std=sigma)

    normalizer = math.log(sigma) + 0.5 * math.log(2.0 * math.pi)
    np.testing.assert_allclose(actual, [-normalizer - 2.0, -normalizer])


def test_completed_square_avoids_overflowing_cross_term_cancellation() -> None:
    observations = np.array([0.0, 1e154])
    stats = GaussianObservationStats.empty(1)
    for value in observations:
        stats = stats.add(np.array([value]))

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        actual = stats.log_likelihood(np.array([[1e154]]), noise_std=1.0)[0]

    expected = sum(
        -0.5 * math.log(2.0 * math.pi) - 0.5 * (value - 1e154) ** 2
        for value in observations
    )
    assert np.isfinite(actual)
    assert actual == pytest.approx(expected, rel=1e-15)


@pytest.mark.parametrize(
    ("n", "centered_sum", "centered_sum_squares"),
    [
        (1.0, np.array([2.0]), 1.0),
        (0.0, np.array([0.0]), 1.0),
    ],
)
def test_centered_statistics_reject_materially_inconsistent_constructor(
    n: float, centered_sum: np.ndarray, centered_sum_squares: float
) -> None:
    with pytest.raises(ValueError, match="inconsistent"):
        GaussianObservationStats(
            n=n,
            origin=np.array([0.0]),
            centered_sum=centered_sum,
            centered_sum_squares=centered_sum_squares,
        )


@pytest.mark.parametrize(
    "operation",
    [
        lambda stats: stats.log_likelihood(np.array([[1.0 + 1.0j]]), 1.0),
        lambda stats: stats.log_likelihood(np.array([[1.0]]), 1.0 + 1.0j),
    ],
)
def test_sufficient_statistics_reject_complex_likelihood_inputs_without_warning(
    operation,
) -> None:
    stats = GaussianObservationStats.empty(1).add(np.array([1.0]))

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError):
            operation(stats)


@pytest.mark.parametrize("beta", [0.0, 0.37, 1.0])
def test_fractional_current_observation_matches_direct_likelihood(beta: float) -> None:
    completed = GaussianObservationStats.empty(2).add(np.array([0.2, -0.1]))
    current = np.array([0.4, 0.3])
    predicted = np.array([[0.25, 0.05], [0.5, -0.2]])

    actual = completed.with_fraction(current, beta).log_likelihood(predicted, 0.3)
    expected = completed.log_likelihood(predicted, 0.3) + beta * np.array(
        [np.sum(norm.logpdf(current, loc=mu, scale=0.3)) for mu in predicted]
    )

    np.testing.assert_allclose(actual, expected, rtol=1e-13, atol=1e-13)


def test_invalid_prior_rows_never_reach_strict_batch_forward() -> None:
    initial = np.array([[0.2], [0.8]])

    def strict_batch(values: np.ndarray) -> np.ndarray:
        assert np.all((0.0 <= values[:, 0]) & (values[:, 0] <= 1.0))
        return values.copy()

    pf = ParticleFilter(
        2,
        lambda rng, n: initial.copy(),
        lambda value: value.copy(),
        0.2,
        log_prior_density=lambda values: np.where(
            (0.0 <= values[:, 0]) & (values[:, 0] <= 1.0), 0.0, -np.inf
        ),
        forward_model_batch=strict_batch,
        rng=np.random.default_rng(1),
    )

    target = pf._log_target(
        np.array([[0.2], [2.0]]), beta=1.0, observation=Observation([0.3], 0.0)
    )

    assert np.isfinite(target[0])
    assert target[1] == -np.inf


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"n_particles": True}, "n_particles"),
        ({"noise_std": 0.0}, "noise_std"),
        ({"noise_std": "invalid"}, "noise_std"),
        ({"ess_target": 1.0}, "ess_target"),
        ({"ess_target": "invalid"}, "ess_target"),
        ({"rejuvenation_steps": False}, "rejuvenation_steps"),
        ({"proposal_scale": np.inf}, "proposal_scale"),
        ({"proposal_scale": "invalid"}, "proposal_scale"),
        ({"resampling": "unknown"}, "resampling"),
        ({"resampling": []}, "resampling"),
    ],
)
def test_constructor_rejects_invalid_controls(kwargs: dict, message: str) -> None:
    arguments = {
        "n_particles": 4,
        "prior_sampler": lambda rng, n: np.zeros((n, 1)),
        "forward_model": lambda value: value,
        "noise_std": 1.0,
        "log_prior_density": lambda values: np.zeros(len(values)),
    }
    arguments.update(kwargs)
    with pytest.raises(ValueError, match=message):
        ParticleFilter(**arguments)


def test_prior_sampler_must_return_exact_finite_supported_shape() -> None:
    with pytest.raises(ValueError, match="prior_sampler.*shape"):
        ParticleFilter(
            4,
            lambda rng, n: np.zeros((n - 1, 1)),
            lambda value: value,
            1.0,
            log_prior_density=lambda values: np.zeros(len(values)),
        )
    with pytest.raises(ValueError, match="finite log prior"):
        ParticleFilter(
            4,
            lambda rng, n: np.arange(n, dtype=float).reshape(n, 1),
            lambda value: value,
            1.0,
            log_prior_density=lambda values: np.where(values[:, 0] < 3, 0.0, -np.inf),
        )


def test_prior_sampler_rejects_complex_output_without_warning() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match="real-valued"):
            ParticleFilter(
                2,
                lambda rng, n: np.ones((n, 1), dtype=np.complex128),
                lambda value: value,
                1.0,
                log_prior_density=lambda values: np.zeros(len(values)),
            )


def test_log_prior_rejects_complex_output_during_construction_without_warning() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match="real-valued"):
            ParticleFilter(
                2,
                lambda rng, n: np.zeros((n, 1)),
                lambda value: value,
                1.0,
                log_prior_density=lambda values: np.zeros(
                    len(values), dtype=np.complex128
                ),
            )


def test_log_prior_rejects_complex_output_during_update_without_warning() -> None:
    calls = 0

    def log_prior(values: np.ndarray) -> np.ndarray:
        nonlocal calls
        calls += 1
        dtype = np.float64 if calls == 1 else np.complex128
        return np.zeros(len(values), dtype=dtype)

    particle_filter = ParticleFilter(
        2,
        lambda rng, n: np.zeros((n, 1)),
        lambda value: value,
        1.0,
        log_prior_density=log_prior,
    )

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match="real-valued"):
            particle_filter.update(Observation([0.0], 0.0))


@pytest.mark.parametrize("batch", [False, True])
def test_forward_models_reject_complex_output_without_warning(batch: bool) -> None:
    kwargs = {}
    if batch:
        kwargs["forward_model_batch"] = lambda values: np.ones(
            (len(values), 1), dtype=np.complex128
        )
    particle_filter = ParticleFilter(
        2,
        lambda rng, n: np.zeros((n, 1)),
        lambda value: np.ones(1, dtype=np.complex128),
        1.0,
        log_prior_density=lambda values: np.zeros(len(values)),
        **kwargs,
    )

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match="real-valued"):
            particle_filter.update(Observation([0.0], 0.0))


def test_update_maps_unrepresentable_residual_to_zero_weight_without_warning() -> None:
    initial = np.array([[-1.0], [1.0]])
    particle_filter = ParticleFilter(
        2,
        lambda rng, n: initial.copy(),
        lambda value: np.array([np.copysign(1e308, value[0])]),
        1.0,
        log_prior_density=lambda values: np.zeros(len(values)),
        forward_model_batch=lambda values: np.copysign(1e308, values),
        ess_target=0.1,
    )

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        state = particle_filter.update(Observation([1e308], 0.0))

    np.testing.assert_array_equal(state.weights, np.array([0.0, 1.0]))


def test_large_noise_update_uses_stable_scaled_residuals_without_warning() -> None:
    sigma = 1e308
    initial = np.array([[-1.0], [1.0]])
    particle_filter = ParticleFilter(
        2,
        lambda rng, n: initial.copy(),
        lambda value: np.array([np.copysign(1e308, value[0])]),
        sigma,
        log_prior_density=lambda values: np.zeros(len(values)),
        forward_model_batch=lambda values: np.copysign(1e308, values),
        ess_target=0.1,
    )
    observation = Observation([1e308], 0.0)
    normalizer = math.log(sigma) + 0.5 * math.log(2.0 * math.pi)

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        direct = particle_filter._observation_log_likelihood(
            particle_filter.state.particles, observation
        )
        state = particle_filter.update(observation)

    np.testing.assert_allclose(direct, [-normalizer - 2.0, -normalizer])
    expected_weights = np.exp(np.array([-2.0, 0.0]))
    expected_weights /= expected_weights.sum()
    np.testing.assert_allclose(state.weights, expected_weights)


def test_next_beta_hits_target_ess() -> None:
    weights = np.full(4, 0.25)
    log_likelihood = np.array([0.0, -2.0, -5.0, -9.0])
    next_beta = _next_beta(weights, log_likelihood, 0.0, target_ess=3.2)
    log_increment = logsumexp(np.log(weights) + next_beta * log_likelihood)
    normalized = np.exp(np.log(weights) + next_beta * log_likelihood - log_increment)

    assert 0.0 < next_beta < 1.0
    assert 1.0 / np.sum(normalized**2) == pytest.approx(3.2, abs=1e-10)


_UNEVEN_START = np.array([1.0, 1.0, math.exp(-6.0)]) / (2.0 + math.exp(-6.0))


def _reference_ess(
    weights: np.ndarray, log_likelihood: np.ndarray, beta: float
) -> float:
    log_weights = np.log(weights) + beta * log_likelihood
    probabilities = np.exp(log_weights - logsumexp(log_weights))
    return float(1.0 / np.sum(probabilities**2))


def test_next_beta_meets_the_target_where_ess_is_not_monotonic() -> None:
    w = _UNEVEN_START
    log_likelihood = np.array([-20.0, -8.0, 0.0])
    # Premise: ESS 2.005, 1.271, 2.000, 1.266 at 0, 0.5, 0.75, 1.
    assert _reference_ess(w, log_likelihood, 0.5) < 1.6
    assert _reference_ess(w, log_likelihood, 0.75) >= 1.6
    assert _reference_ess(w, log_likelihood, 1.0) < 1.6
    beta = _next_beta(w, log_likelihood, 0.0, target_ess=1.6)
    assert 0.0 < beta < 1.0
    assert _reference_ess(w, log_likelihood, beta) == pytest.approx(1.6, abs=1e-9)


def test_next_beta_takes_the_full_step_when_it_meets_the_target() -> None:
    w = _UNEVEN_START
    log_likelihood = np.array([-15.0, -6.0, 0.0])
    assert _reference_ess(w, log_likelihood, 0.5) < 1.6  # premise: 1.123
    assert _reference_ess(w, log_likelihood, 1.0) >= 1.6  # premise: 2.000
    assert _next_beta(w, log_likelihood, 0.0, target_ess=1.6) == 1.0
    # Bisection alone would return 0.12499.


def test_one_stage_filter_evidence_equals_weighted_likelihood_average() -> None:
    initial = np.array([[-1.0], [-0.25], [0.5], [1.5]])
    observation = Observation([0.3], 0.0)
    sigma = 10.0
    pf = ParticleFilter(
        4,
        lambda rng, n: initial.copy(),
        lambda value: value,
        sigma,
        log_prior_density=lambda values: np.zeros(len(values)),
        forward_model_batch=lambda values: values,
        ess_target=0.1,
        rng=np.random.default_rng(2),
    )
    log_likelihood = norm.logpdf(observation.rates[0], initial[:, 0], sigma)

    pf.update(observation)

    assert pf.log_evidence == pytest.approx(
        logsumexp(np.log(np.full(4, 0.25)) + log_likelihood), abs=1e-12
    )
    assert pf.last_diagnostics.tempering_stages == 1
    assert pf.last_diagnostics.mh_proposals == 0


def test_update_never_leaves_ess_below_tempering_target() -> None:
    initial = np.linspace(-2.0, 2.0, 200).reshape(-1, 1)
    pf = ParticleFilter(
        len(initial),
        lambda rng, n: initial.copy(),
        lambda value: value,
        0.05,
        log_prior_density=lambda values: np.where(
            np.abs(values[:, 0]) <= 3.0, 0.0, -np.inf
        ),
        forward_model_batch=lambda values: values,
        ess_target=0.8,
        rng=np.random.default_rng(7),
    )

    pf.update(Observation([0.1], 0.0))

    assert pf.last_diagnostics.tempering_stages > 1
    assert pf.estimate()["ess"] >= 0.8 * pf.n_particles - 1e-9


class _ZeroMoveRng:
    """Deterministic RNG: fixed systematic offset and zero MH displacement."""

    def uniform(self, size: int | None = None) -> float | np.ndarray:
        if size is None:
            return 0.25
        return np.full(size, 0.25)

    def normal(self, size: tuple[int, int]) -> np.ndarray:
        return np.zeros(size)

    def random(self, size: int) -> np.ndarray:
        return np.full(size, 0.5)


def _independent_tempered_evidence_trace(
    particles: np.ndarray,
    *,
    observation: float,
    noise_std: float,
    ess_target: float,
    beta_schedule: tuple[float, ...],
) -> list[float]:
    """Independent reference implementation for the deterministic test case."""
    n_particles = len(particles)
    weights = np.full(n_particles, 1.0 / n_particles)
    beta = 0.0
    increments: list[float] = []
    for next_beta in beta_schedule:
        log_likelihood = norm.logpdf(observation, loc=particles[:, 0], scale=noise_std)
        log_weight = np.log(weights) + (next_beta - beta) * log_likelihood
        increment = float(logsumexp(log_weight))
        increments.append(increment)
        weights = np.exp(log_weight - increment)
        beta = next_beta

        ess = 1.0 / np.sum(weights**2)
        if beta < 1.0 or ess <= ess_target * n_particles + 1e-9:
            cumulative = np.cumsum(weights)
            positions = (0.25 + np.arange(n_particles)) / n_particles
            indices = np.searchsorted(cumulative, positions, side="right")
            particles = particles[indices]
            weights = np.full(n_particles, 1.0 / n_particles)
    return increments


def test_multistage_update_records_every_pre_resample_evidence_increment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    initial = np.linspace(-2.0, 2.0, 41).reshape(-1, 1)
    observation = Observation([0.17], 0.0)
    pf = ParticleFilter(
        len(initial),
        lambda rng, n: initial.copy(),
        lambda value: value,
        0.08,
        log_prior_density=lambda values: np.zeros(len(values)),
        forward_model_batch=lambda values: values,
        ess_target=0.8,
        rejuvenation_steps=1,
        rng=_ZeroMoveRng(),  # type: ignore[arg-type]
    )
    expected = _independent_tempered_evidence_trace(
        initial.copy(),
        observation=0.17,
        noise_std=0.08,
        ess_target=0.8,
        beta_schedule=(0.2, 1.0),
    )
    beta_schedule = iter((0.2, 1.0))
    monkeypatch.setattr(
        inference_module,
        "_next_beta",
        lambda *args, **kwargs: next(beta_schedule),
    )

    pf.update(observation)

    assert len(expected) == 2
    assert pf.last_log_evidence_increments == pytest.approx(expected, abs=1e-12)
    assert pf.log_evidence == pytest.approx(sum(expected), abs=1e-12)
    assert pf.last_diagnostics.mh_proposals == len(expected) * len(initial)
    np.testing.assert_array_equal(
        pf.state.weights, np.full(len(initial), 1.0 / len(initial))
    )
    with pytest.raises(AttributeError):
        pf.last_log_evidence_increments = ()


def test_stage_proposal_uses_one_frozen_symmetric_gaussian_kernel() -> None:
    pf = _normal_filter(27, n_particles=200)
    factor = pf._proposal_cholesky(pf.state.particles, pf.state.weights)
    assert not hasattr(pf, "last_proposal_cholesky_factors")
    displacement = np.array([0.37])
    forward_whitened = np.linalg.solve(factor, displacement)
    reverse_whitened = np.linalg.solve(factor, -displacement)
    log_q_forward = -0.5 * float(forward_whitened @ forward_whitened)
    log_q_reverse = -0.5 * float(reverse_whitened @ reverse_whitened)
    assert log_q_forward == pytest.approx(log_q_reverse, abs=0.0)


class _UnitMoveRng:
    def normal(self, size: tuple[int, int]) -> np.ndarray:
        return np.ones(size)

    def random(self, size: int) -> np.ndarray:
        return np.full(size, 0.25)


def test_update_freezes_one_pre_resample_proposal_factor_per_stage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    initial = np.array([[-1.0], [0.0], [1.0]])
    particle_filter = ParticleFilter(
        3,
        lambda rng, n: initial.copy(),
        lambda value: value,
        0.1,
        log_prior_density=lambda values: np.zeros(len(values)),
        rejuvenation_steps=3,
        rng=np.random.default_rng(1),
    )
    particle_filter.rng = _UnitMoveRng()  # type: ignore[assignment]
    beta_schedule = iter((0.5, 1.0))
    factors = iter((np.array([[0.25]]), np.array([[0.5]])))
    events: list[tuple[str, object]] = []
    original_move = particle_filter._metropolis_move

    def factor_before_resampling(
        particles: np.ndarray, weights: np.ndarray
    ) -> np.ndarray:
        factor = next(factors)
        events.append(("factor", factor))
        return factor

    def identity_resampling(weights: np.ndarray) -> np.ndarray:
        events.append(("resample", weights.copy()))
        return np.arange(len(weights))

    def recorded_move(
        particles: np.ndarray,
        *,
        beta: float,
        observation: Observation,
        proposal_chol: np.ndarray,
    ) -> tuple[np.ndarray, object]:
        events.append(("move", proposal_chol))
        return original_move(
            particles,
            beta=beta,
            observation=observation,
            proposal_chol=proposal_chol,
        )

    monkeypatch.setattr(
        inference_module, "_next_beta", lambda *args, **kwargs: next(beta_schedule)
    )
    monkeypatch.setattr(
        particle_filter,
        "_observation_log_likelihood",
        lambda particles, observation: np.array([0.0, -10.0, -20.0]),
    )
    monkeypatch.setattr(particle_filter, "_proposal_cholesky", factor_before_resampling)
    monkeypatch.setattr(particle_filter, "_resample_indices", identity_resampling)
    monkeypatch.setattr(
        particle_filter,
        "_log_target",
        lambda particles, **kwargs: np.zeros(len(particles)),
    )
    monkeypatch.setattr(particle_filter, "_metropolis_move", recorded_move)

    state = particle_filter.update(Observation([0.0], 0.0))

    assert [event for event, _ in events] == [
        "factor",
        "resample",
        "move",
        "factor",
        "resample",
        "move",
    ]
    assert events[2][1] is events[0][1]
    assert events[5][1] is events[3][1]
    np.testing.assert_array_equal(state.particles, initial + 3 * 0.25 + 3 * 0.5)
    assert particle_filter.last_diagnostics.mh_proposals == 2 * 3 * 3


@pytest.mark.parametrize(
    "prediction",
    [np.array(1.0), np.ones((1, 1)), np.array([np.nan])],
)
def test_scalar_forward_prediction_contract(prediction: np.ndarray) -> None:
    pf = ParticleFilter(
        4,
        lambda rng, n: np.zeros((n, 1)),
        lambda value: prediction,
        1.0,
        log_prior_density=lambda values: np.zeros(len(values)),
        ess_target=0.1,
    )
    message = "finite" if np.any(~np.isfinite(prediction)) else "prediction shape"
    with pytest.raises(ValueError, match=message):
        pf.update(Observation([0.0], 0.0))


@pytest.mark.parametrize(
    "prediction",
    [
        lambda n: np.ones(n),
        lambda n: np.ones((n, 2)),
        lambda n: np.full((n, 1), np.nan),
    ],
)
def test_batch_forward_prediction_contract(prediction: object) -> None:
    pf = ParticleFilter(
        4,
        lambda rng, n: np.zeros((n, 1)),
        lambda value: value,
        1.0,
        log_prior_density=lambda values: np.zeros(len(values)),
        forward_model_batch=lambda values: prediction(len(values)),  # type: ignore[operator]
        ess_target=0.1,
    )
    produced = prediction(4)  # type: ignore[operator]
    message = "finite" if np.any(~np.isfinite(produced)) else "prediction shape"
    with pytest.raises(ValueError, match=message):
        pf.update(Observation([0.0], 0.0))


def test_later_update_rejects_changed_channel_count() -> None:
    pf = ParticleFilter(
        4,
        lambda rng, n: np.zeros((n, 1)),
        lambda value: np.ones(1),
        1.0,
        log_prior_density=lambda values: np.zeros(len(values)),
        ess_target=0.1,
    )
    pf.update(Observation([0.0], 0.0))

    with pytest.raises(ValueError, match="channel count"):
        pf.update(Observation([0.0, 0.0], 1.0))


@pytest.mark.parametrize("seed", [3, 11])
def test_conjugate_normal_posterior_and_evidence(seed: int) -> None:
    tau = 1.2
    sigma = 0.25
    observations = np.array([0.45, 0.36, 0.51, 0.40])
    pf = _normal_filter(seed)

    for time, value in enumerate(observations):
        pf.update(Observation([value], float(time)))

    posterior_var = 1.0 / (1.0 / tau**2 + len(observations) / sigma**2)
    posterior_mean = posterior_var * observations.sum() / sigma**2
    covariance = sigma**2 * np.eye(len(observations)) + tau**2 * np.ones(
        (len(observations), len(observations))
    )
    expected_log_evidence = multivariate_normal.logpdf(
        observations, mean=np.zeros(len(observations)), cov=covariance
    )
    estimate = pf.estimate()

    assert estimate["mean"][0] == pytest.approx(posterior_mean, abs=0.01)
    assert estimate["std"][0] == pytest.approx(math.sqrt(posterior_var), abs=0.01)
    assert pf.log_evidence == pytest.approx(expected_log_evidence, abs=0.04)
    assert len(pf.history) == len(observations) + 1
    assert pf.last_diagnostics.tempering_stages >= 1
    assert pf.last_diagnostics.mh_proposals > 0
    assert pf.last_diagnostics.mh_acceptances > 0


class _CrossingRng:
    def normal(self, size: tuple[int, int]) -> np.ndarray:
        return np.ones(size)

    def random(self, size: int) -> np.ndarray:
        return np.full(size, 0.5)


def test_mh_rejects_support_crossing_without_repair() -> None:
    pf = ParticleFilter(
        1,
        lambda rng, n: np.array([[0.99]]),
        lambda value: value,
        0.2,
        log_prior_density=lambda values: np.where(
            (values[:, 0] >= 0.0) & (values[:, 0] <= 1.0), 0.0, -np.inf
        ),
        proposal_scale=50.0,
        rejuvenation_steps=1,
        rng=np.random.default_rng(0),
    )
    pf.rng = _CrossingRng()  # type: ignore[assignment]
    current = np.array([[0.99]])

    moved, diagnostics = pf._metropolis_move(
        current,
        beta=1.0,
        observation=Observation([0.99], 0.0),
        proposal_chol=np.array([[1.0]]),
    )

    np.testing.assert_array_equal(moved, current)
    assert diagnostics.mh_proposals == 1
    assert diagnostics.mh_acceptances == 0


def test_mh_does_not_change_evidence() -> None:
    pf = _normal_filter(19, n_particles=100)
    before = pf.log_evidence
    particles = pf.state.particles.copy()
    chol = np.array([[0.1]])

    pf._metropolis_move(
        particles,
        beta=0.5,
        observation=Observation([0.4], 0.0),
        proposal_chol=chol,
    )

    assert pf.log_evidence == before


def test_model_comparison_combines_evidence_with_model_prior() -> None:
    def filter_with_evidence(value: float) -> ParticleFilter:
        particle_filter = ParticleFilter(
            2,
            lambda rng, n: np.zeros((n, 1)),
            lambda parameter: parameter,
            1.0,
            log_prior_density=lambda parameters: np.zeros(len(parameters)),
        )
        particle_filter.log_evidence = value
        return particle_filter

    comparison = ModelComparison(
        {1: filter_with_evidence(-2.0), 2: filter_with_evidence(-1.0)},
        model_prior={1: 0.25, 2: 0.75},
    )

    result = comparison.evidence()
    expected = np.exp(np.array([-2.0 + np.log(0.25), -1.0 + np.log(0.75)]))
    expected /= expected.sum()
    assert result["posterior"] == pytest.approx({1: expected[0], 2: expected[1]})


def _comparison_with_evidence(
    log_evidence: Sequence[float], prior: Sequence[float] | None = None
) -> ModelComparison:
    def filter_with_evidence(value: float) -> ParticleFilter:
        particle_filter = ParticleFilter(
            2,
            lambda rng, n: np.zeros((n, 1)),
            lambda parameter: parameter,
            1.0,
            log_prior_density=lambda parameters: np.zeros(len(parameters)),
        )
        particle_filter.log_evidence = value
        return particle_filter

    return ModelComparison(
        {k: filter_with_evidence(value) for k, value in enumerate(log_evidence, 1)},
        model_prior=None if prior is None else dict(enumerate(prior, 1)),
    )


def test_model_posterior_returns_the_prior_for_equal_enormous_evidences() -> None:
    comparison = _comparison_with_evidence((np.float64(-1e18), -1e18), (0.25, 0.75))

    result = comparison.evidence()

    assert result["posterior"] == pytest.approx({1: 0.25, 2: 0.75}, abs=1e-12)
    assert sum(result["posterior"].values()) == pytest.approx(1.0, abs=1e-12)
    assert result["log_evidence"] == {1: -1e18, 2: -1e18}
    assert all(type(value) is float for value in result["log_evidence"].values())


def test_model_posterior_depends_only_on_evidence_differences() -> None:
    assert (-1e16 - 2.0) - (-1e16) == -2.0
    expected = {1: 0.043164532979996256, 2: 0.9568354670200038}

    large = _comparison_with_evidence((-1e16 - 2.0, -1e16), (0.25, 0.75)).evidence()
    small = _comparison_with_evidence((-2.0, 0.0), (0.25, 0.75)).evidence()

    assert large["posterior"] == pytest.approx(expected, abs=1e-12)
    assert large["log_evidence"] == {1: -1e16 - 2.0, 2: -1e16}
    assert small["posterior"] == pytest.approx(expected, abs=1e-12)


def test_model_posterior_gives_an_impossible_model_exactly_zero() -> None:
    comparison = _comparison_with_evidence(
        (-math.inf, -1e18, -1e18), (0.5, 0.125, 0.375)
    )

    result = comparison.evidence()

    posterior = result["posterior"]
    assert posterior[1] == 0.0
    assert posterior[2] == pytest.approx(0.25, abs=1e-12)
    assert posterior[3] == pytest.approx(0.75, abs=1e-12)
    assert sum(posterior.values()) == pytest.approx(1.0, abs=1e-12)
    assert result["log_evidence"] == {1: -math.inf, 2: -1e18, 3: -1e18}


def test_model_posterior_shifts_by_the_largest_evidence() -> None:
    comparison = _comparison_with_evidence((0.0, 0.0, -1e18), (0.125, 0.375, 0.5))

    result = comparison.evidence()

    posterior = result["posterior"]
    assert posterior[3] == 0.0
    assert posterior[1] == pytest.approx(0.25, abs=1e-12)
    assert posterior[2] == pytest.approx(0.75, abs=1e-12)
    assert result["log_evidence"] == {1: 0.0, 2: 0.0, 3: -1e18}


def test_model_posterior_normalizes_in_log_space_for_extreme_priors() -> None:
    first = _comparison_with_evidence((0.0, -745.0), (5e-324, 1.0)).evidence()
    second = _comparison_with_evidence((0.0, -746.0), (5e-324, 1.0)).evidence()

    assert first["posterior"] == pytest.approx(
        {1: 0.6364358988983844, 2: 0.36356410110155896}, rel=1e-9
    )
    assert second["posterior"] == pytest.approx(
        {1: 0.8263430324888247, 2: 0.1736569675111634}, rel=1e-9
    )


def test_model_posterior_tolerates_evidences_spanning_the_float_range() -> None:
    comparison = _comparison_with_evidence((-1e308, 1e308))

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        result = comparison.evidence()

    assert result["posterior"] == {1: 0.0, 2: 1.0}


def test_model_posterior_of_a_single_model() -> None:
    assert _comparison_with_evidence((-5.0,)).evidence()["posterior"] == {1: 1.0}


@pytest.mark.parametrize(
    ("log_evidence", "shown"),
    [
        ((-math.inf, -math.inf), "{1: -inf, 2: -inf}"),
        ((-1.0, math.nan), "{1: -1.0, 2: nan}"),
        ((math.nan, -1.0), "{1: nan, 2: -1.0}"),
        ((-1.0, math.inf), "{1: -1.0, 2: inf}"),
        ((-math.inf,), "{1: -inf}"),
    ],
    ids=["all-minus-inf", "nan-second", "nan-first", "plus-inf", "single-minus-inf"],
)
def test_model_comparison_rejects_unusable_evidence(
    log_evidence: tuple[float, ...], shown: str
) -> None:
    comparison = _comparison_with_evidence(log_evidence)

    with pytest.raises(ValueError) as error:
        comparison.evidence()

    assert shown in str(error.value)


def test_model_comparison_estimate_without_k_rejects_unusable_evidence() -> None:
    comparison = _comparison_with_evidence((-1.0, math.nan))

    with pytest.raises(ValueError, match="cannot compare models"):
        comparison.estimate()


def test_model_comparison_estimate_picks_the_highest_posterior_model() -> None:
    comparison = _comparison_with_evidence((0.0, -1.0), (0.01, 0.99))
    for k, particle_filter in comparison.filters.items():
        particle_filter._state = ParticleState(
            np.full((2, 1), float(k)), np.full(2, 0.5), 0
        )

    estimate = comparison.estimate()

    assert estimate["mean"].tolist() == [2.0]


def _assert_filter_matches_snapshot(
    particle_filter: ParticleFilter,
    *,
    state: object,
    history: list[object],
    diagnostics_history: list[object],
    log_evidence_history: list[float],
    log_evidence: float,
    last_diagnostics: object,
    last_increments: tuple[float, ...],
    rng_state: dict[str, object],
) -> None:
    assert particle_filter.state is state
    assert len(particle_filter.history) == len(history)
    assert all(
        actual is expected
        for actual, expected in zip(particle_filter.history, history, strict=True)
    )
    assert particle_filter.diagnostics_history == diagnostics_history
    assert particle_filter.log_evidence_history == log_evidence_history
    assert particle_filter.log_evidence == log_evidence
    assert particle_filter.last_diagnostics == last_diagnostics
    assert particle_filter.last_log_evidence_increments == last_increments
    assert particle_filter.rng.bit_generator.state == rng_state


def test_failed_particle_update_rolls_back_all_state_and_rng(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    particle_filter = _normal_filter(31, n_particles=200)
    control = _normal_filter(31, n_particles=200)
    snapshot = {
        "state": particle_filter.state,
        "history": particle_filter.history,
        "diagnostics_history": particle_filter.diagnostics_history,
        "log_evidence_history": particle_filter.log_evidence_history,
        "log_evidence": particle_filter.log_evidence,
        "last_diagnostics": particle_filter.last_diagnostics,
        "last_increments": particle_filter.last_log_evidence_increments,
        "rng_state": copy.deepcopy(particle_filter.rng.bit_generator.state),
    }
    original_move = particle_filter._metropolis_move

    def fail_after_rng_draw(*args: object, **kwargs: object) -> None:
        particle_filter.rng.random()
        raise RuntimeError("injected later-stage failure")

    monkeypatch.setattr(particle_filter, "_metropolis_move", fail_after_rng_draw)
    observation = Observation([0.45], 0.0)
    with pytest.raises(RuntimeError, match="injected later-stage failure"):
        particle_filter.update(observation)

    _assert_filter_matches_snapshot(particle_filter, **snapshot)

    monkeypatch.setattr(particle_filter, "_metropolis_move", original_move)
    actual = particle_filter.update(observation)
    expected = control.update(observation)
    np.testing.assert_array_equal(actual.particles, expected.particles)
    np.testing.assert_array_equal(actual.weights, expected.weights)
    assert particle_filter.log_evidence == control.log_evidence
    assert particle_filter.rng.bit_generator.state == control.rng.bit_generator.state


def test_failed_model_comparison_update_rolls_back_every_filter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    filters = {1: _normal_filter(41, 200), 2: _normal_filter(42, 200)}
    comparison = ModelComparison(filters)
    snapshots = {
        key: {
            "state": particle_filter.state,
            "history": particle_filter.history,
            "diagnostics_history": particle_filter.diagnostics_history,
            "log_evidence_history": particle_filter.log_evidence_history,
            "log_evidence": particle_filter.log_evidence,
            "last_diagnostics": particle_filter.last_diagnostics,
            "last_increments": particle_filter.last_log_evidence_increments,
            "rng_state": copy.deepcopy(particle_filter.rng.bit_generator.state),
        }
        for key, particle_filter in filters.items()
    }

    def fail_after_rng_draw(*args: object, **kwargs: object) -> None:
        filters[2].rng.random()
        raise RuntimeError("injected second-filter failure")

    monkeypatch.setattr(filters[2], "_metropolis_move", fail_after_rng_draw)
    before_evidence = comparison.evidence()
    with pytest.raises(RuntimeError, match="injected second-filter failure"):
        comparison.update(Observation([0.45], 0.0))

    assert comparison.evidence() == before_evidence
    for key, particle_filter in filters.items():
        _assert_filter_matches_snapshot(particle_filter, **snapshots[key])


def test_constant_unlikely_observation_keeps_equal_weights_and_finite_evidence() -> (
    None
):
    pf = ParticleFilter(
        3,
        lambda rng, n: np.zeros((n, 1)),
        lambda params: np.array([0.99]),
        1e-5,
        log_prior_density=lambda particles: np.zeros(len(particles)),
        forward_model_batch=lambda particles: np.full((len(particles), 1), 0.99),
    )
    state = pf.update(Observation(np.array([1.0]), 0.0))

    np.testing.assert_allclose(state.weights, np.full(3, 1 / 3), rtol=1e-15)
    expected_log_evidence = -0.5 * ((1 - 0.99) / 1e-5) ** 2 - np.log(
        1e-5 * np.sqrt(2 * np.pi)
    )
    assert pf.log_evidence == pytest.approx(expected_log_evidence, rel=0, abs=1e-9)
    assert state.observations_seen == 1
    assert pf.last_diagnostics.tempering_stages == 1


def _unit_noise_pair_filter() -> ParticleFilter:
    """Two particles predicting (-1, 0) and (1, 0) at unit noise.

    The inputs the second observation's symmetry depends on (the predictions and
    that observation) are exactly representable.
    """

    def forward_batch(particles: np.ndarray) -> np.ndarray:
        predictions = np.empty((len(particles), 2))
        predictions[:, 0] = particles[:, 0]
        predictions[:, 1] = 0.0
        return predictions

    return ParticleFilter(
        2,
        lambda rng, n: np.array([[-1.0], [1.0]]),
        lambda params: forward_batch(np.atleast_2d(params))[0],
        1.0,
        log_prior_density=lambda particles: np.zeros(len(particles)),
        forward_model_batch=forward_batch,
        ess_target=0.8,
        rng=np.random.default_rng(0),
    )


def test_huge_constant_log_likelihood_preserves_nonuniform_weights() -> None:
    """A likelihood equal across particles must not erase their prior weights.

    The second observation misses both particles by exactly one noise width
    in its first channel, in opposite directions, and by 1.5e8 noise widths
    in its second, so its likelihood is exactly equal for the two particles
    and exact Bayes leaves their weights where the first observation put
    them. The shared log likelihood is about -1.125e16, where the float
    spacing is 2.0, so ``log(weights) + delta * likelihood`` without
    centering quantizes the order-one log weights away: with the centering
    removed (``_centering_shift`` returning 0.0) the weights come back
    0.5/0.5.

    ``test_constant_unlikely_observation_keeps_equal_weights_and_finite_evidence``
    cannot catch this: it starts from uniform weights, whose collapse is
    indistinguishable from the correct answer.
    """
    pf = _unit_noise_pair_filter()
    first = pf.update(Observation(np.array([0.2, 0.0]), 0.0))
    expected_first = np.array([1.0, np.exp(0.4)]) / (1.0 + np.exp(0.4))
    np.testing.assert_allclose(first.weights, expected_first, rtol=1e-12)
    evidence_after_first = pf.log_evidence

    unlikely = Observation(np.array([0.0, 1.5e8]), 1.0)
    # Premises: the residuals are equal channel by channel, before squares
    # are summed, and the summed likelihood is where one float step is 2.0.
    residual = pf.forward_model_batch(pf.state.particles) - unlikely.rates
    assert abs(residual[0, 0]) == abs(residual[1, 0]) == 1.0
    assert residual[0, 1] == residual[1, 1] == -1.5e8
    shared = pf._observation_log_likelihood(pf.state.particles, unlikely)
    assert shared[0] == shared[1] < -1e16

    second = pf.update(unlikely)

    np.testing.assert_allclose(second.weights, first.weights, rtol=1e-12, atol=0.0)
    assert pf.last_diagnostics.tempering_stages == 1
    # A likelihood constant across particles contributes exactly its own value
    # to the log evidence and nothing to the weights.
    assert pf.last_log_evidence_increments == pytest.approx(
        (float(shared[0]),), rel=1e-15
    )
    assert pf.log_evidence == pytest.approx(
        evidence_after_first + float(shared[0]), rel=1e-15
    )


def _flat_filter(n_particles: int) -> ParticleFilter:
    """A filter whose likelihood is always overridden by ``_pin_log_likelihood``."""
    return ParticleFilter(
        n_particles,
        lambda rng, n: np.arange(n, dtype=float).reshape(n, 1),
        lambda params: np.zeros(1),
        1.0,
        log_prior_density=lambda particles: np.zeros(len(particles)),
        forward_model_batch=lambda particles: np.zeros((len(particles), 1)),
        ess_target=0.4,
        rng=np.random.default_rng(0),
    )


def _pin_log_likelihood(
    monkeypatch: pytest.MonkeyPatch,
    particle_filter: ParticleFilter,
    values: NDArray[np.float64],
) -> None:
    monkeypatch.setattr(
        particle_filter,
        "_observation_log_likelihood",
        lambda particles, observation: values,
    )


def _filter_with_nonuniform_weights(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[ParticleFilter, NDArray[np.float64]]:
    """Run one ordinary update so the weights are distinct and unresampled."""
    pf = _flat_filter(3)
    _pin_log_likelihood(monkeypatch, pf, np.array([0.0, -0.5, -1.0]))
    state = pf.update(Observation(np.array([0.0]), 0.0))
    assert len(set(state.weights.tolist())) == 3
    return pf, state.weights.copy()


@pytest.mark.parametrize("offset", [0.0, -1e6, -1e10, -1e16, 1e16])
def test_constant_offset_log_likelihood_leaves_the_posterior_unchanged(
    monkeypatch: pytest.MonkeyPatch, offset: float
) -> None:
    """An observation equally (un)likely for every particle is uninformative.

    The weights must come through to a relative 1e-15 whatever the shared
    magnitude, and the offset must land in the evidence instead of in the
    weights. Normalizing sends them through ``log`` and back through ``exp``,
    which is why the claim is a tolerance and not bit-for-bit equality; what
    matters is that the magnitude of the offset does not widen it.
    """
    pf, before = _filter_with_nonuniform_weights(monkeypatch)
    evidence_before = pf.log_evidence
    _pin_log_likelihood(monkeypatch, pf, np.full(3, offset))

    state = pf.update(Observation(np.array([0.0]), 0.0))

    np.testing.assert_allclose(state.weights, before, rtol=1e-15, atol=0.0)
    assert pf.last_diagnostics.tempering_stages == 1
    assert pf.last_log_evidence_increments == pytest.approx((offset,), abs=1e-12)
    assert pf.log_evidence == pytest.approx(evidence_before + offset, abs=1e-9)


@pytest.mark.parametrize("offset", [0.0, -1e16, 1e16])
def test_impossible_particles_get_exactly_zero_weight_under_large_offsets(
    monkeypatch: pytest.MonkeyPatch, offset: float
) -> None:
    """A ``-inf`` mixed with huge finite values still zeroes only that particle."""
    pf, before = _filter_with_nonuniform_weights(monkeypatch)
    _pin_log_likelihood(monkeypatch, pf, np.array([offset, offset, -np.inf]))

    state = pf.update(Observation(np.array([0.0]), 0.0))

    assert state.weights[2] == 0.0
    expected = before[:2] / before[:2].sum()
    np.testing.assert_allclose(state.weights[:2], expected, rtol=1e-15, atol=0.0)


@pytest.mark.parametrize(
    "values",
    [
        pytest.param(np.full(3, -np.inf), id="all-minus-inf"),
        pytest.param(np.array([0.0, np.inf, -1.0]), id="plus-inf"),
        pytest.param(np.array([0.0, np.nan, -1.0]), id="nan"),
        pytest.param(np.array([-1e16, np.inf, -1e16]), id="plus-inf-large-offset"),
        pytest.param(np.array([-1e16, np.nan, -1e16]), id="nan-large-offset"),
    ],
)
def test_update_rejects_degenerate_log_likelihoods(
    monkeypatch: pytest.MonkeyPatch, values: NDArray[np.float64]
) -> None:
    """Centering must not silence the existing loud failure."""
    pf = _flat_filter(3)
    _pin_log_likelihood(monkeypatch, pf, values)

    with pytest.raises(RuntimeError, match="All particles have zero weight"):
        pf.update(Observation(np.array([0.0]), 0.0))

    assert pf.state.observations_seen == 0
    assert pf.log_evidence == 0.0


@pytest.mark.parametrize("offset", [0.0, -1e6, -1e10, -1e16, 1e16])
def test_next_beta_reaches_one_whatever_the_shared_likelihood_magnitude(
    offset: float,
) -> None:
    """The ESS probe must see the real spread, not a shared offset's rounding.

    ``base + (candidate - beta) * likelihood`` loses the order-one ``base`` at
    large magnitudes, so the probe reports an ESS that belongs to a different
    posterior and the schedule refuses a single-stage update it should accept.
    """
    weights = np.array([0.7, 0.2, 0.1])
    spread = np.array([0.0, -4.0, -8.0])
    posterior = weights * np.exp(spread)
    posterior /= posterior.sum()
    exact_ess = 1.0 / np.sum(posterior**2)

    beta = _next_beta(
        weights,
        offset + spread,
        0.0,
        target_ess=exact_ess * (1.0 - 1e-12),
    )

    assert beta == 1.0


def _one_ulp_apart_log_likelihood(n_low: int) -> np.ndarray:
    """One high log likelihood and ``n_low`` values exactly one float step below.

    At a magnitude of 1e18 one float step is 128.0, so the two values describe
    likelihoods a factor of ``e**128`` apart -- the widest gap the array can
    express without a second float appearing between them.  ``delta *
    log_likelihood`` for a fractional ``delta`` can round both to the same
    float and erase that gap entirely.
    """
    high = -1e18
    low = float(np.nextafter(high, -np.inf))
    assert high - low == 128.0
    assert float(np.nextafter(low, np.inf)) == high
    return np.concatenate(([high], np.full(n_low, low)))


def _ess_without_multiplying_first(
    weights: np.ndarray, log_likelihood: np.ndarray, delta: float
) -> float:
    """ESS of a tempering step, computed so the multiplication cannot lose bits."""
    centered = delta * (log_likelihood - log_likelihood.max())
    with np.errstate(divide="ignore"):
        normalized, _ = _normalize_log_weights(np.log(weights) + centered)
    return _effective_sample_size(normalized)


def test_next_beta_probes_ess_without_multiplying_one_ulp_differences_away() -> None:
    """The ESS probe must scale *centered* log likelihoods, not center scaled ones.

    ``(candidate - beta) * likelihood`` maps two log likelihoods one ULP apart
    at 1e18 onto the *same* float for many fractional multipliers, so the probe
    sees a uniform likelihood and reports the prior's ESS.  It then certifies a
    beta whose real ESS is ~1: the update resamples away the one particle the
    observation favours by ``e**128``.
    """
    log_likelihood = _one_ulp_apart_log_likelihood(100)
    weights = np.concatenate(([np.exp(-64.0)], np.ones(100)))
    weights /= weights.sum()
    target_ess = 80.8

    # Premise: multipliers that collapse the two values onto one float lie in
    # the range the bisection searches -- this is the one it used to certify.
    lossy = 0.5766165428796963
    assert lossy * log_likelihood[0] == lossy * log_likelihood[1]

    beta = _next_beta(weights, log_likelihood, 0.0, target_ess=target_ess)

    assert _ess_without_multiplying_first(
        weights, log_likelihood, beta
    ) == pytest.approx(target_ess, rel=1e-9)


def test_next_beta_from_a_partial_temperature_keeps_one_ulp_differences() -> None:
    """A resumed schedule multiplies by ``candidate - beta``, never by ``candidate``.

    Resuming part-way through the schedule is where the multiplier is
    genuinely fractional and rounding can erase a one-ULP difference; the
    ``beta=0 -> 1`` regressions exercise a multiplier of exactly 1.0, where it
    cannot.
    """
    log_likelihood = _one_ulp_apart_log_likelihood(100)
    weights = np.concatenate(([np.exp(-64.0)], np.ones(100)))
    weights /= weights.sum()
    target_ess = 80.8
    beta_so_far = 0.25
    # Premise: the step this probe used to certify from here collapses the two
    # log likelihoods onto one float.
    lossy = 0.5767396867449922
    assert lossy * log_likelihood[0] == lossy * log_likelihood[1]

    beta = _next_beta(weights, log_likelihood, beta_so_far, target_ess=target_ess)

    delta = beta - beta_so_far
    assert 0.0 < delta < 1.0
    assert _ess_without_multiplying_first(
        weights, log_likelihood, delta
    ) == pytest.approx(target_ess, rel=1e-9)
    # The importance weights of a step depend on its width alone, so a schedule
    # resumed at 0.25 must take the same step as one starting from 0.
    assert delta == pytest.approx(
        _next_beta(weights, log_likelihood, 0.0, target_ess=target_ess), rel=1e-12
    )


def test_update_stage_keeps_the_particle_favoured_by_one_ulp(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The tempering loop must center before it scales, exactly as the probe does.

    With a fractional ``delta`` the loop's ``delta * observation_ll`` rounds the
    one-ULP gap away, both particles keep their prior weights, and the
    resampler carries the particle the observation rejects by ``e**128`` into
    the next stage.
    """
    log_likelihood = _one_ulp_apart_log_likelihood(1)
    pf = _flat_filter(2)
    _pin_log_likelihood(monkeypatch, pf, log_likelihood)
    monkeypatch.setattr(
        pf,
        "_metropolis_move",
        lambda particles, **kwargs: (particles, inference_module.UpdateDiagnostics()),
    )
    # A fractional first stage; the multiplication maps both values onto one float.
    schedule = iter([0.5766165428796963, 1.0])
    monkeypatch.setattr(
        inference_module, "_next_beta", lambda *args, **kwargs: next(schedule)
    )

    state = pf.update(Observation(np.array([0.0]), 0.0))

    # _flat_filter lays the particles out as [[0.0], [1.0]], so the favoured
    # one is 0.0; resampling stage 1 must carry only it into stage 2.
    assert pf.last_diagnostics.tempering_stages == 2
    assert state.particles[0, 0] == state.particles[1, 0] == 0.0


# The 1e308-spread case this file used to pin as a loud failure now succeeds:
# the ``1e308`` belonged to a *weightless* particle, so it can no longer reach
# the surviving weights.  Its own centered value does still overflow, and the
# weightless override is what discards the resulting NaN.  See
# test_next_beta_survives_an_uncenterable_spread_from_a_weightless_particle for
# the same call, and test_all_zero_weights_still_fail_loudly for the loud
# failure that genuinely has no live particle to center on.


def _weightless_prediction_filter(ess_target: float = 0.4) -> ParticleFilter:
    """Three particles whose predictions are their own coordinates."""
    particles = np.array([[0.0, 0.0], [1e9, 0.0], [1e9, 2.0]])
    return ParticleFilter(
        3,
        lambda rng, n: particles.copy(),
        lambda p: p,
        1.0,
        log_prior_density=lambda p: np.zeros(len(p)),
        forward_model_batch=lambda p: p,
        ess_target=ess_target,
    )


def test_zero_weight_particle_does_not_erase_the_survivors_weights() -> None:
    """The centering shift must come from particles that still carry weight.

    The first observation misses particle 0 by 1e9 noise widths and separates
    the survivors 0.599/0.401. The second misses particle 0 by (4e8, 1) and
    both survivors by (6e8, 1), so particle 0's likelihood is the array
    maximum and the survivors' likelihoods are exactly equal. In exact
    arithmetic particle 0's relative weight after both observations is about
    e**(-4e17): positive, but far below the smallest binary64 value, so its
    correctly rounded weight is zero; and the survivors' ratio is unchanged.
    The computed weights may differ from that by one ulp. Centering on every
    particle instead of the weighted ones leaves the survivors' centered
    likelihoods near -1e17, rounds their order-one log weights away, and
    returns (0, 0.5, 0.5).
    """
    pf = _weightless_prediction_filter()
    first = pf.update(Observation([1e9, 0.8], 0.0))
    assert first.weights[0] == 0.0
    np.testing.assert_allclose(first.weights[1:], [0.59868766, 0.40131234], rtol=1e-6)

    second_observation = Observation([4e8, 1.0], 1.0)
    # Premises, before squares are summed: particle 0 misses by (4e8, 1) and
    # both survivors by (6e8, 1), so particle 0 is the array maximum.
    residual = np.abs(pf.state.particles - second_observation.rates)
    np.testing.assert_array_equal(residual, [[4e8, 1.0], [6e8, 1.0], [6e8, 1.0]])
    likelihood = pf._observation_log_likelihood(pf.state.particles, second_observation)
    assert likelihood[1] == likelihood[2] < likelihood[0]
    second = pf.update(second_observation)
    assert second.weights[0] == 0.0
    np.testing.assert_allclose(second.weights[1:], first.weights[1:], rtol=1e-12)


def test_known_limitation_a_weight_rounded_to_zero_never_recovers() -> None:
    """Binary64 linear weights between observations cannot revive a particle.

    Five particles predict 0 and one predicts 4, at unit noise. After 100
    observations of 0 and 100 of 4, exact Bayes restores equal weights. The
    stored sixth weight instead reaches zero at observation 93 and stays
    there, with no resampling and no residual above 4 noise widths. Carrying
    log weights in the filter state would fix this and must change this test.
    """
    initial = np.array([[0.0]] * 5 + [[4.0]])
    pf = ParticleFilter(
        6,
        lambda rng, n: initial.copy(),
        lambda p: p,
        1.0,
        log_prior_density=lambda p: np.zeros(len(p)),
        forward_model_batch=lambda p: p,
        rng=np.random.default_rng(0),
    )
    sixth: list[float] = []
    for index in range(200):
        rate = 0.0 if index < 100 else 4.0
        state = pf.update(Observation(np.array([rate]), float(index)))
        assert pf.last_diagnostics.mh_proposals == 0  # never resampled
        sixth.append(state.weights[5])
    assert sixth[91] > 0.0  # observation 92 (measured: 4.575e-321)
    assert all(weight == 0.0 for weight in sixth[92:])
    np.testing.assert_allclose(pf.state.weights[:5], 0.2, rtol=1e-12)


def test_tempering_keeps_a_zero_weight_particle_at_zero_without_nan() -> None:
    """``-inf + inf`` is NaN; a weightless particle must stay weightless.

    Once the shift comes from the live particles, a zero-weight particle whose
    likelihood is astronomically *larger* has a centered value that overflows
    to ``+inf``.  Added to its ``-inf`` log weight that is NaN, which would
    poison the normalizer instead of contributing the zero it should.
    """
    from clocks.inference import _tempered_log_weights

    base = np.array([-np.inf, 0.0])
    log_weights, _ = _tempered_log_weights(base, np.array([1e308, -1e308]), 1.0)
    assert log_weights[0] == -np.inf
    assert not np.isnan(log_weights).any()


def test_next_beta_survives_an_uncenterable_spread_from_a_weightless_particle() -> None:
    """A dead particle's overflow must not reach the surviving weights.

    Round 2 read the shift from every particle, so the weightless ``1e308``
    drove the supported particle's centered likelihood to ``-inf`` and the
    step failed loudly.  Centering on the supported particle instead, the dead
    particle can no longer affect the result -- its own centered value still
    overflows, to ``+inf`` here, and the weightless override discards it -- so
    the full step is admissible.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        beta = _next_beta(
            np.array([0.0, 1.0]),
            np.array([1e308, -1e308]),
            0.0,
            target_ess=0.5,
        )
    assert beta == 1.0


def test_small_delta_rescues_a_spread_the_raw_subtraction_cannot_hold() -> None:
    """``delta * (ll - shift)`` must not lose to an intermediate overflow.

    With both particles supported the shift is ``1e308``, so centering the
    second likelihood is ``-1e308 - 1e308``, which overflows to ``-inf`` before
    ``delta`` can bring it back into range -- yet the true centered value at
    ``delta = 1e-308`` is merely ``-2``.  The overflow silently
    handed all the weight to one particle and understated the evidence; no
    error fired, because one weight survived.
    """
    from clocks.inference import _tempered_log_weights

    base = np.log(np.array([0.5, 0.5]))
    log_weights, offset = _tempered_log_weights(base, np.array([1e308, -1e308]), 1e-308)
    weights, log_increment = _normalize_log_weights(log_weights)
    np.testing.assert_allclose(weights, [0.88079708, 0.11920292], rtol=1e-7)
    assert log_increment + offset == pytest.approx(0.4337808304830273, rel=1e-12)


def test_all_zero_weights_still_fail_loudly() -> None:
    """Restricting the shift to live particles must not mute the loud failure."""
    from clocks.inference import _tempered_log_weights

    base = np.array([-np.inf, -np.inf])
    log_weights, _ = _tempered_log_weights(base, np.array([1.0, 2.0]), 0.5)
    with pytest.raises(RuntimeError, match="All particles have zero weight"):
        _normalize_log_weights(log_weights)


def test_nan_base_weight_reaches_validation_instead_of_being_read_as_zero() -> None:
    """The weightless override must not swallow an invalid weight.

    A dead particle is overridden to ``-inf`` so that ``-inf + inf`` cannot
    poison the normalizer.  Written as ``base > -inf`` that test is also false
    for NaN, which would silently reclassify a corrupt weight as a legitimate
    zero and return a plausible answer.  ``ParticleState`` rejects NaN weights,
    so this is a guard on the helper rather than a reachable public path.
    """
    from clocks.inference import _tempered_log_weights

    log_weights, _ = _tempered_log_weights(
        np.array([np.nan, 0.0]), np.array([1.0, 2.0]), 0.5
    )

    assert np.isnan(log_weights[0])
    with pytest.raises(RuntimeError, match="All particles have zero weight"):
        _normalize_log_weights(log_weights)


@pytest.mark.parametrize("offset", [-1e6, -1e16, 1e6, 1e16])
def test_log_weight_normalization_preserves_ratios_under_large_offsets(
    offset: float,
) -> None:
    from clocks.inference import _normalize_log_weights

    weights, evidence = _normalize_log_weights(np.array([offset, offset - 2, -np.inf]))
    expected = np.array([1 / (1 + np.exp(-2)), 1 / (1 + np.exp(2)), 0.0])
    np.testing.assert_allclose(weights, expected, rtol=1e-15, atol=0.0)
    assert weights.sum() == pytest.approx(1.0, abs=1e-15)
    assert evidence == pytest.approx(offset + np.log1p(np.exp(-2)), abs=1e-9)


def test_normalization_keeps_a_weight_that_is_barely_representable() -> None:
    """Accepted-stage normalization must not round a subnormal away.

    The fast shifted-scale expression exponentiates and then divides, which can
    round twice and flush a representable weight to zero. A particle at zero
    weight is unrecoverable -- resampling drops it and no later observation can
    revive it -- so losing the smallest positive double here is a permanent
    loss, not a rounding detail. ``exp(-744.3)/2`` is ``5e-324``, the smallest
    positive double, confirmed against a 100-digit Decimal.
    """
    weights, _ = _normalize_log_weights(np.array([0.0, 0.0, -744.3]))

    # The exact value, not merely "positive": at this scale the only doubles
    # nearby are 0 and 5e-324, so an approximate assertion would pin nothing.
    assert weights[2] == 5e-324
    np.testing.assert_allclose(weights[:2], [0.5, 0.5], rtol=1e-15)


def test_normalization_still_rescales_a_shared_large_offset() -> None:
    """The strict normalizer retains shifted-scale handling of large offsets.

    Subtracting the full normalizer loses its log-sum correction when every log
    weight shares a large offset: at 1e18 the ULP is 128, so ``logsumexp``'s
    ``+log(2)`` disappears and the weights come back unnormalized. The strict
    seam correction must retain this fast-path property.
    """
    weights, _ = _normalize_log_weights(np.array([1e18, 1e18, 1e18 - 744.3]))

    assert weights.sum() == pytest.approx(1.0, rel=1e-12)
    np.testing.assert_allclose(weights[:2], [0.5, 0.5], rtol=1e-15)


@pytest.mark.parametrize(
    ("log_weights", "expected_last"),
    [
        pytest.param([-math.log(17)] * 16 + [-745.1938437237576], 5e-324),
        # These are ordinary tests: they pin seam correction without changing
        # the fast-path result for inputs it already gets right.
        pytest.param([50.00000000000005] * 2 + [-694.4400719213812], 0.0),
        pytest.param([-math.log(129)] * 128 + [-745.1410012423833], 5e-324),
        pytest.param([3.6e12] * 2 + [3599999999255.56], 5e-324),
        pytest.param([3.6e16] * 257 + [3.599999999999926e16], 0.0),
    ],
    ids=["16-heads", "must-not-invent", "128-heads", "peak-3.6e12", "peak-3.6e16"],
)
def test_subnormal_recovery_matches_exact_arithmetic_at_the_boundary(
    log_weights: list[float], expected_last: float
) -> None:
    """Recovery must round where the exact arithmetic rounds, both directions.

    These inputs sit within a rounding step of the gap between zero and the
    smallest positive double. The legacy double-precision expressions disagree
    about which exponent is right; no one expression passes all five. The
    strict normalizer corrects the applicable seam instead.

    Expected values are from 200-digit Decimal.
    """
    weights, _ = _normalize_log_weights(np.array(log_weights))

    assert weights[-1] == expected_last
    assert weights.sum() == pytest.approx(1.0, rel=1e-12)


def test_large_peak_recovery_does_not_invent_a_weight() -> None:
    """The strict normalizer must not invent a large-peak seam weight.

    ``log_normalizer`` is ``peak + log(total)``, and above about 3.6e16 the ULP
    exceeds ``log(total)``, so forming it rounds the correction away and
    ``log_normalizer == peak``.  Subtracting it then omits the division
    entirely, conjuring ``1e-323`` where the exact weight rounds to zero -- the
    opposite error to the one seam correction fixes. The strict normalizer
    retains the shifted-scale result outside its correction range.

    Searching this window found the two forms disagreeing in every one of 2,977
    cases where recovery fires, always this way round.
    """
    peak = 6.015853047297475e16
    tail = 6.015853047297401e16
    values = np.array([peak] * 10 + [tail])

    assert float(logsumexp(values)) == peak, "precondition: the correction is lost"

    weights, _ = _normalize_log_weights(values)

    assert weights[-1] == 0.0
    assert weights.sum() == pytest.approx(1.0, rel=1e-12)
