"""Adaptive tempered resample-move SMC for static parameter inference.

Numerical limits. Two binary64 effects are documented rather than fixed.

Within one observation, a particle's log likelihood is a Gaussian
normalizing term minus half the sum of its squared scaled residuals over the
channels, and that sum is formed in binary64. A channel with a large squared
residual can absorb smaller differences between particles in the other
channels. How large depends on the difference: residuals of 1 and 1.2 noise
widths in one channel become indistinguishable beside a common residual of
1.5e8 in another; residuals of 0 and 2**-15 become indistinguishable beside
one of 4096, though residuals of 1 and 1 + 2**-15 do not.

Across observations, the filter state keeps binary64 linear weights. Each
stage builds centered log weights, computes its log evidence increment with
log-sum-exp, and normalizes back to binary64 weights. A weight rounded to
zero cannot recover through later reweighting, even when later data would
restore it in exact arithmetic; resampling draws only from the surviving
particles. This needs no large residual: with five particles predicting 0
and one predicting 4 at unit noise, at the default ESS target (0.8), the
sixth weight reaches zero at the 93rd of 100 observations of 0, and 100
observations of 4 do not bring it back. Carrying log weights in the state
would remove this limit.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from numbers import Integral
from typing import TypedDict

import numpy as np
from numpy.typing import NDArray
from scipy.special import logsumexp

from clocks._validation import finite_float_array, real_float_array
from clocks._weight_normalization import (
    _normalize_log_weights,
    _normalize_log_weights_fast,
)
from clocks.types import Observation, ParticleState, UpdateDiagnostics

_RESAMPLING_METHODS = {"systematic", "stratified", "residual"}
_WEIGHT_SUM_ATOL = 1e-12
_WEIGHT_SUM_EPS_MULTIPLIER = 4.0
_UNIT_INTERVAL_MAX = np.nextafter(1.0, 0.0)
_LOG_SQRT_2PI = 0.5 * math.log(2.0 * math.pi)
_STATS_ROUNDOFF_MULTIPLIER = 64.0


def _finite_float(name: str, value: object) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} must be a finite number") from error
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def _scaled_residuals(
    first: NDArray[np.float64],
    second: NDArray[np.float64],
    scale: float,
) -> NDArray[np.float64]:
    """Subtract before scaling when possible, with an overflow-safe fallback."""
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        residual = first - second
        scaled = residual / scale
        overflowed = ~np.isfinite(residual)
        if np.any(overflowed):
            first_values = np.broadcast_to(first, residual.shape)
            second_values = np.broadcast_to(second, residual.shape)
            scaled[overflowed] = (
                first_values[overflowed] / scale - second_values[overflowed] / scale
            )
    return scaled


def _gaussian_log_normalizer(noise_std: float, n_values: float) -> float:
    """Return the Gaussian log normalizer without multiplying large floats."""
    return n_values * (math.log(noise_std) + _LOG_SQRT_2PI)


def _validated_resampling_inputs(
    weights: NDArray[np.floating], n_draws: int
) -> tuple[NDArray[np.float64], int]:
    """Validate resampling inputs without silently renormalizing bad weights."""
    source_weights = np.asarray(weights)
    if source_weights.ndim != 1:
        raise ValueError("weights must be a 1-D array")
    if source_weights.size == 0:
        raise ValueError("weights must be nonempty")
    weights_array = np.asarray(source_weights, dtype=np.float64)
    if not np.all(np.isfinite(weights_array)):
        raise ValueError("weights must be finite")
    if np.any(weights_array < 0):
        raise ValueError("weights must be nonnegative")
    total = float(weights_array.sum())
    if not math.isfinite(total) or total <= 0:
        raise ValueError("weights total must be finite and strictly positive")
    source_epsilon = (
        np.finfo(source_weights.dtype).eps
        if np.issubdtype(source_weights.dtype, np.floating)
        else np.finfo(np.float64).eps
    )
    sum_atol = max(_WEIGHT_SUM_ATOL, _WEIGHT_SUM_EPS_MULTIPLIER * source_epsilon)
    if not math.isclose(total, 1.0, rel_tol=0.0, abs_tol=sum_atol):
        raise ValueError(f"weights must sum to one within {sum_atol:g}, got {total}")
    if isinstance(n_draws, (bool, np.bool_)) or not isinstance(
        n_draws, (int, np.integer)
    ):
        raise ValueError("n_draws must be a positive integer")
    if n_draws <= 0:
        raise ValueError("n_draws must be a positive integer")
    return weights_array / total, int(n_draws)


def _cumulative_weights(weights: NDArray[np.float64]) -> NDArray[np.float64]:
    """Cumulative weights, exactly one from the last positive weight onward.

    A sum that rounds below one before trailing zero weights leaves a gap
    through which the largest legal draw selects a zero-weight particle.
    Residual resampling inherits this through its systematic draw of the
    fractional remainders, which can end in zeros even when every weight is
    positive. The cap at one is defensive: it keeps the array sorted, as
    ``searchsorted`` requires, when the sum rounds above one early. No legal
    draw depends on it, since every entry at one or above exceeds every draw.
    """
    cumulative = np.minimum(np.cumsum(weights), 1.0)
    last_positive = int(np.flatnonzero(weights)[-1])
    cumulative[last_positive:] = 1.0
    return cumulative


def _systematic_indices(
    weights: NDArray[np.floating], n_draws: int, rng: np.random.Generator
) -> NDArray[np.intp]:
    """Draw source indices using systematic resampling."""
    weights_array, n_draws = _validated_resampling_inputs(weights, n_draws)
    cumulative = _cumulative_weights(weights_array)
    positions = (rng.uniform() + np.arange(n_draws)) / n_draws
    positions = np.minimum(positions, _UNIT_INTERVAL_MAX)
    indices = np.searchsorted(cumulative, positions, side="right")
    return np.clip(indices, 0, len(weights_array) - 1).astype(np.intp)


def _stratified_indices(
    weights: NDArray[np.floating], n_draws: int, rng: np.random.Generator
) -> NDArray[np.intp]:
    """Draw source indices using stratified resampling."""
    weights_array, n_draws = _validated_resampling_inputs(weights, n_draws)
    cumulative = _cumulative_weights(weights_array)
    positions = (rng.uniform(size=n_draws) + np.arange(n_draws)) / n_draws
    positions = np.minimum(positions, _UNIT_INTERVAL_MAX)
    indices = np.searchsorted(cumulative, positions, side="right")
    return np.clip(indices, 0, len(weights_array) - 1).astype(np.intp)


def _residual_indices(
    weights: NDArray[np.floating], n_draws: int, rng: np.random.Generator
) -> NDArray[np.intp]:
    """Draw deterministic copies plus systematic fractional-residual draws."""
    weights_array, n_draws = _validated_resampling_inputs(weights, n_draws)
    expected_counts = n_draws * weights_array
    counts = np.floor(expected_counts).astype(np.intp)
    remainder = n_draws - int(counts.sum())
    deterministic = np.repeat(np.arange(len(weights_array), dtype=np.intp), counts)
    if remainder == 0:
        return deterministic.astype(np.intp, copy=False)
    fractional = expected_counts - counts
    fractional /= fractional.sum()
    stochastic = _systematic_indices(fractional, remainder, rng)
    return np.concatenate((deterministic, stochastic)).astype(np.intp, copy=False)


@dataclass(frozen=True)
class GaussianObservationStats:
    """Immutable centered statistics for iid vector Gaussian observations."""

    n: float
    origin: NDArray[np.float64]
    centered_sum: NDArray[np.float64]
    centered_sum_squares: float

    def __post_init__(self) -> None:
        count = _finite_float("n", self.n)
        origin = finite_float_array("origin", self.origin, ndim=1)
        centered_sum = finite_float_array("centered_sum", self.centered_sum, ndim=1)
        centered_sum_squares = _finite_float(
            "centered_sum_squares", self.centered_sum_squares
        )
        if count < 0:
            raise ValueError("n must be nonnegative")
        if centered_sum.shape != origin.shape:
            raise ValueError(
                f"centered_sum shape must be {origin.shape}, got {centered_sum.shape}"
            )
        if centered_sum_squares < 0.0:
            raise ValueError("centered_sum_squares must be nonnegative")
        centered_norm = math.hypot(*(float(value) for value in centered_sum))
        consistency_bound = math.sqrt(count) * math.sqrt(centered_sum_squares)
        inconsistent_empty = count == 0.0 and (
            centered_norm != 0.0 or centered_sum_squares != 0.0
        )
        inconsistent_moments = centered_norm > consistency_bound and not math.isclose(
            centered_norm,
            consistency_bound,
            rel_tol=_STATS_ROUNDOFF_MULTIPLIER * np.finfo(np.float64).eps,
            abs_tol=0.0,
        )
        if inconsistent_empty or inconsistent_moments:
            raise ValueError(
                "centered_sum and centered_sum_squares are inconsistent with n"
            )
        object.__setattr__(self, "n", count)
        object.__setattr__(self, "origin", origin)
        object.__setattr__(self, "centered_sum", centered_sum)
        object.__setattr__(self, "centered_sum_squares", centered_sum_squares)

    @classmethod
    def empty(cls, n_channels: int) -> GaussianObservationStats:
        if isinstance(n_channels, bool) or not isinstance(n_channels, Integral):
            raise ValueError("n_channels must be a positive integer")
        if n_channels <= 0:
            raise ValueError("n_channels must be a positive integer")
        zeros = np.zeros(int(n_channels))
        return cls(0.0, zeros, zeros, 0.0)

    def add(self, observation: NDArray[np.floating]) -> GaussianObservationStats:
        return self.with_fraction(observation, 1.0)

    def with_fraction(
        self, observation: NDArray[np.floating], beta: float
    ) -> GaussianObservationStats:
        rates = finite_float_array("observation", observation, ndim=1)
        fraction = _finite_float("beta", beta)
        if rates.shape != self.origin.shape:
            raise ValueError(
                f"observation shape must be {self.origin.shape}, got {rates.shape}"
            )
        if not 0.0 <= fraction <= 1.0:
            raise ValueError("beta must be in [0, 1]")
        if fraction == 0.0:
            return self
        count = self.n + fraction
        origin = rates if self.n == 0.0 else self.origin
        with np.errstate(over="ignore", invalid="ignore"):
            delta = rates - origin
            centered_sum = self.centered_sum + fraction * delta
            centered_sum_squares = self.centered_sum_squares + fraction * float(
                delta @ delta
            )
        if not np.all(np.isfinite(centered_sum)) or not math.isfinite(
            centered_sum_squares
        ):
            raise ValueError("centered observation statistics must remain finite")
        return GaussianObservationStats(
            count,
            origin,
            centered_sum,
            centered_sum_squares,
        )

    def log_likelihood(
        self, predicted: NDArray[np.floating], noise_std: float
    ) -> NDArray[np.float64]:
        predictions = finite_float_array("predicted", predicted, ndim=2, nonempty=False)
        if predictions.shape[1] != len(self.origin):
            raise ValueError(
                "predicted must have shape "
                f"(N, {len(self.origin)}), got {predictions.shape}"
            )
        sigma = _finite_float("noise_std", noise_std)
        if sigma <= 0:
            raise ValueError("noise_std must be > 0")
        normalizer = _gaussian_log_normalizer(sigma, self.n * len(self.origin))
        if self.n == 0.0:
            return np.full(len(predictions), -normalizer)

        centered_norm = math.hypot(*(float(value) for value in self.centered_sum))
        explained_scatter = (centered_norm / math.sqrt(self.n)) ** 2
        within_scatter = self.centered_sum_squares - explained_scatter
        scatter_roundoff_bound = (
            _STATS_ROUNDOFF_MULTIPLIER
            * np.finfo(np.float64).eps
            * (self.centered_sum_squares + explained_scatter)
        )
        if within_scatter < -scatter_roundoff_bound:
            raise ValueError(
                "centered statistics produced materially negative within scatter"
            )
        within_scatter = max(within_scatter, 0.0)

        result = np.full(len(predictions), -np.inf)
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            empirical_mean = self.origin + self.centered_sum / self.n
            scaled_mean_residual = _scaled_residuals(predictions, empirical_mean, sigma)
            scaled_within_scatter = (np.float64(math.sqrt(within_scatter)) / sigma) ** 2
            scaled_quadratic = scaled_within_scatter + self.n * np.sum(
                scaled_mean_residual**2, axis=1
            )
        if not np.all(np.isfinite(empirical_mean)):
            raise ValueError("centered statistics must imply a finite mean")
        finite_quadratic = np.isfinite(scaled_quadratic)
        result[finite_quadratic] = (
            -normalizer - 0.5 * scaled_quadratic[finite_quadratic]
        )
        return result


def _effective_sample_size(weights: NDArray[np.floating]) -> float:
    return float(1.0 / np.sum(np.asarray(weights, dtype=np.float64) ** 2))


def _centering_shift(
    log_likelihood: NDArray[np.float64],
    base_log_weights: NDArray[np.float64],
) -> float:
    """Offset to remove from a log likelihood before it is scaled and added.

    Near a magnitude of 1e16 the spacing between doubles exceeds 1, so
    ``np.log(weights) + scaled_log_likelihood`` rounds the order-one weight
    information away and every particle collapses to the same value. Removing
    the maximum first keeps the addition in a scale where the weights survive.

    The maximum is taken over the particles that still *have* weight. A
    particle already driven to zero keeps its log likelihood, and that
    likelihood can still be the largest in the array; centering on it leaves
    every surviving particle's centered likelihood enormous, which brings back
    the very rounding this shift exists to prevent.

    A non-finite maximum (all ``-inf``, or any ``+inf``/NaN) is replaced by
    zero so the caller still produces the degenerate log weights that
    :func:`_normalize_log_weights` rejects loudly.
    """
    supported = log_likelihood[base_log_weights > -np.inf]
    if not supported.size:
        # No particle carries weight, so every shift yields the same all-``-inf``
        # log weights that :func:`_normalize_log_weights` rejects loudly. Zero
        # just keeps that path clear of a maximum over an empty array.
        return 0.0
    shift = float(np.max(supported))
    return shift if math.isfinite(shift) else 0.0


def _tempered_log_weights(
    base_log_weights: NDArray[np.float64],
    observation_log_likelihood: NDArray[np.float64],
    delta: float,
) -> tuple[NDArray[np.float64], float]:
    """Log weights for one tempering step, and the offset owed to the evidence.

    Centering happens *before* the multiplication. ``delta * log_likelihood``
    is not injective: two log likelihoods one ULP apart at 1e18 differ by 128
    -- a likelihood ratio of ``e**128`` -- yet a fractional ``delta`` can round
    both products onto the same float and erase the difference outright.
    Subtracting the shift from the raw log likelihood first scales an
    order-one difference instead of quantizing an enormous one.

    The offset restores the identity ``logsumexp(log w + delta * (ll - m)) +
    delta * m == logsumexp(log w + delta * ll)``, which holds in exact
    arithmetic for any finite ``m`` -- including one read from a subset of the
    particles. In floating point the two sides differ in the last bit, and at
    the underflow boundary that can be the difference between a weight of
    ``5e-324`` and one of zero, in either direction. A particle rounded to zero
    there cannot recover through later reweighting, and resampling draws only
    from the surviving particles (see the module docstring's numerical limits).

    Both tempering call sites go through here; a copy of this arithmetic that
    drifts out of step is precisely the defect this function exists to prevent.
    """
    shift = _centering_shift(observation_log_likelihood, base_log_weights)
    # An invalid likelihood on a live particle makes +inf or NaN, and either
    # reaches the loud all-zero-weight failure in _normalize_log_weights without
    # a bare numpy warning escaping first. A genuine -inf is not an error: it is
    # zero likelihood, and it correctly yields zero weight.
    with np.errstate(over="ignore", invalid="ignore"):
        spread = observation_log_likelihood - shift
        centered = delta * spread
        # The subtraction can leave the float range while the scaled result
        # sits well inside it: centering -1e308 on a shift of 1e308 overflows
        # to -inf, yet at delta 1e-308 the true centered value is only -2.
        # Distributing the multiplication recovers those entries to ordinary
        # rounding -- and is applied to those alone, because distributing
        # everywhere is the non-injective arithmetic above.
        rescued = delta * observation_log_likelihood - delta * shift
        centered = np.where(np.isinf(spread) & np.isfinite(rescued), rescued, centered)
        log_weights = base_log_weights + centered
        # A particle with no weight has none after tempering either, whatever
        # the arithmetic made of its centered likelihood. Without this, a dead
        # particle whose likelihood dwarfs the shift contributes -inf + inf,
        # and that NaN poisons the normalizer instead of the zero it owes.
        # Only an actual -inf is overridden: a NaN base weight is invalid input
        # and must reach validation rather than be quietly read as zero.
        dead = base_log_weights == -np.inf
        return np.where(dead, -np.inf, log_weights), delta * shift


def _next_beta(
    weights: NDArray[np.floating],
    observation_log_likelihood: NDArray[np.floating],
    beta: float,
    *,
    target_ess: float,
) -> float:
    """Choose an exponent at which the reweighted ESS meets the target.

    The full step to 1 is taken when it meets the target; otherwise
    bisection searches for a qualifying exponent and raises ``RuntimeError``
    if it cannot make positive progress. ESS need not be monotonic in the
    exponent, so the result is not necessarily the largest that qualifies.
    """
    weights_array = np.asarray(weights, dtype=np.float64)
    likelihood = np.asarray(observation_log_likelihood, dtype=np.float64)
    if weights_array.shape != likelihood.shape or weights_array.ndim != 1:
        raise ValueError("weights and log likelihood must be matching 1-D arrays")
    if not 0.0 <= beta < 1.0:
        raise ValueError("beta must be in [0, 1)")
    with np.errstate(divide="ignore"):
        base = np.log(weights_array)

    def ess_at(candidate: float) -> float:
        candidate_log_weights, _ = _tempered_log_weights(
            base, likelihood, candidate - beta
        )
        normalized, _ = _normalize_log_weights_fast(candidate_log_weights)
        return _effective_sample_size(normalized)

    if ess_at(1.0) >= target_ess:
        return 1.0
    low, high = beta, 1.0
    for _ in range(60):
        middle = (low + high) / 2.0
        if ess_at(middle) >= target_ess:
            low = middle
        else:
            high = middle
    if low <= beta:
        raise RuntimeError("adaptive tempering could not make positive progress")
    return low


class Estimate(TypedDict):
    mean: NDArray[np.floating]
    std: NDArray[np.floating]
    ess: float
    distinct: int


class ConvergenceInfo(TypedDict):
    converged: bool
    per_param_std: NDArray[np.floating]
    per_param_converged: NDArray[np.bool_]
    ess: float
    distinct: int
    estimates_stable: bool


@dataclass(frozen=True)
class _FilterCheckpoint:
    state: ParticleState
    history: tuple[ParticleState, ...]
    diagnostics_history: tuple[UpdateDiagnostics, ...]
    log_evidence_history: tuple[float, ...]
    completed_stats: GaussianObservationStats | None
    log_evidence: float
    last_diagnostics: UpdateDiagnostics
    last_log_evidence_increments: tuple[float, ...]
    rng_state: object
    rng_uses_bit_generator: bool


class ParticleFilter:
    """Adaptive tempered resample-move SMC for a static parameter vector."""

    def __init__(
        self,
        n_particles: int,
        prior_sampler: Callable[[np.random.Generator, int], NDArray[np.floating]],
        forward_model: Callable[[NDArray[np.floating]], NDArray[np.floating]],
        noise_std: float,
        *,
        log_prior_density: Callable[[NDArray[np.floating]], NDArray[np.floating]],
        forward_model_batch: Callable[[NDArray[np.floating]], NDArray[np.floating]]
        | None = None,
        resampling: str = "systematic",
        ess_target: float = 0.8,
        rejuvenation_steps: int = 2,
        proposal_scale: float = 2.38,
        rng: np.random.Generator | None = None,
    ) -> None:
        if isinstance(n_particles, (bool, np.bool_)) or not isinstance(
            n_particles, (int, np.integer)
        ):
            raise ValueError("n_particles must be a positive integer")
        if n_particles <= 0:
            raise ValueError("n_particles must be a positive integer")
        if not callable(prior_sampler):
            raise ValueError("prior_sampler must be callable")
        if not callable(forward_model):
            raise ValueError("forward_model must be callable")
        if not callable(log_prior_density):
            raise ValueError("log_prior_density must be callable")
        if forward_model_batch is not None and not callable(forward_model_batch):
            raise ValueError("forward_model_batch must be callable or None")
        noise_std = _finite_float("noise_std", noise_std)
        if noise_std <= 0:
            raise ValueError("noise_std must be finite and > 0")
        if not isinstance(resampling, str) or resampling not in _RESAMPLING_METHODS:
            raise ValueError(
                f"resampling must be one of {sorted(_RESAMPLING_METHODS)}, "
                f"got {resampling!r}"
            )
        ess_target = _finite_float("ess_target", ess_target)
        if not 0.0 < ess_target < 1.0:
            raise ValueError("ess_target must be finite and in (0, 1)")
        if isinstance(rejuvenation_steps, (bool, np.bool_)) or not isinstance(
            rejuvenation_steps, (int, np.integer)
        ):
            raise ValueError("rejuvenation_steps must be a positive integer")
        if rejuvenation_steps <= 0:
            raise ValueError("rejuvenation_steps must be a positive integer")
        proposal_scale = _finite_float("proposal_scale", proposal_scale)
        if proposal_scale <= 0:
            raise ValueError("proposal_scale must be finite and > 0")

        self.n_particles = int(n_particles)
        self.forward_model = forward_model
        self.forward_model_batch = forward_model_batch
        self.noise_std = float(noise_std)
        self.log_prior_density = log_prior_density
        self.resampling = resampling
        self.ess_target = float(ess_target)
        self.rejuvenation_steps = int(rejuvenation_steps)
        self.proposal_scale = float(proposal_scale)
        self.rng = rng if rng is not None else np.random.default_rng()

        particles = finite_float_array(
            "prior_sampler output",
            prior_sampler(self.rng, self.n_particles),
            ndim=2,
        )
        if particles.ndim != 2 or particles.shape[0] != self.n_particles:
            raise ValueError(
                "prior_sampler must return shape "
                f"({self.n_particles}, D), got {particles.shape}"
            )
        if particles.shape[1] == 0 or not np.all(np.isfinite(particles)):
            raise ValueError("prior_sampler must return finite nonempty parameters")
        initial_log_prior = self._log_prior(particles)
        if not np.all(np.isfinite(initial_log_prior)):
            raise ValueError(
                "prior_sampler must draw every particle with finite log prior density"
            )
        self._initial_scale = particles.std(axis=0)
        weights = np.full(self.n_particles, 1.0 / self.n_particles)
        self._state = ParticleState(particles, weights, 0)
        self._history: list[ParticleState] = [self._state]
        self._diagnostics_history: list[UpdateDiagnostics] = []
        self._log_evidence_history: list[float] = []
        self._completed_stats: GaussianObservationStats | None = None
        self.log_evidence = 0.0
        self.last_diagnostics = UpdateDiagnostics()
        self._last_log_evidence_increments: tuple[float, ...] = ()

    @property
    def state(self) -> ParticleState:
        return self._state

    @property
    def history(self) -> list[ParticleState]:
        return list(self._history)

    @property
    def diagnostics_history(self) -> list[UpdateDiagnostics]:
        return list(self._diagnostics_history)

    @property
    def log_evidence_history(self) -> list[float]:
        return list(self._log_evidence_history)

    @property
    def last_log_evidence_increments(self) -> tuple[float, ...]:
        """Incremental normalizers from the most recent public update."""
        return self._last_log_evidence_increments

    def _log_prior(self, particles: NDArray[np.floating]) -> NDArray[np.float64]:
        values = real_float_array(
            "log_prior_density output", self.log_prior_density(particles)
        )
        if values.shape != (len(particles),):
            raise ValueError(
                f"log_prior_density must return shape ({len(particles)},), "
                f"got {values.shape}"
            )
        if np.any(np.isnan(values)) or np.any(np.isposinf(values)):
            raise ValueError("log prior values must be finite or -inf")
        return values

    def _predictions(
        self,
        particles: NDArray[np.floating],
        valid: NDArray[np.bool_],
        n_channels: int,
    ) -> NDArray[np.float64]:
        valid_particles = particles[valid]
        expected = (len(valid_particles), n_channels)
        if self.forward_model_batch is not None:
            predicted = real_float_array(
                "forward_model_batch output",
                self.forward_model_batch(valid_particles),
            )
        else:
            rows = [
                real_float_array("forward_model output", self.forward_model(row))
                for row in valid_particles
            ]
            predicted = np.asarray(rows, dtype=np.float64)
            if not rows:
                predicted = np.empty(expected)
        if predicted.shape != expected:
            raise ValueError(
                f"prediction shape must be {expected}, got {predicted.shape}"
            )
        if not np.all(np.isfinite(predicted)):
            raise ValueError("predictions must be finite")
        return predicted

    def _observation_log_likelihood(
        self, particles: NDArray[np.floating], observation: Observation
    ) -> NDArray[np.float64]:
        prior = self._log_prior(particles)
        valid = np.isfinite(prior)
        result = np.full(len(particles), -np.inf)
        if np.any(valid):
            predictions = self._predictions(particles, valid, observation.rates.size)
            normalizer = _gaussian_log_normalizer(
                self.noise_std, observation.rates.size
            )
            likelihood = np.full(len(predictions), -np.inf)
            with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
                scaled_residual = _scaled_residuals(
                    predictions, observation.rates, self.noise_std
                )
                squared_residual = np.sum(scaled_residual**2, axis=1)
                finite_squared = np.isfinite(squared_residual)
            likelihood[finite_squared] = (
                -normalizer - 0.5 * squared_residual[finite_squared]
            )
            result[valid] = likelihood
        return result

    def _log_target(
        self,
        particles: NDArray[np.floating],
        *,
        beta: float,
        observation: Observation,
    ) -> NDArray[np.float64]:
        prior = self._log_prior(particles)
        valid = np.isfinite(prior)
        result = np.full(len(particles), -np.inf)
        if not np.any(valid):
            return result
        predictions = self._predictions(particles, valid, observation.rates.size)
        completed = self._completed_stats
        if completed is None:
            completed = GaussianObservationStats.empty(observation.rates.size)
        elif len(completed.origin) != observation.rates.size:
            raise ValueError(
                "observation channel count does not match previous observations"
            )
        target_stats = completed.with_fraction(observation.rates, beta)
        result[valid] = prior[valid] + target_stats.log_likelihood(
            predictions, self.noise_std
        )
        return result

    def _proposal_cholesky(
        self,
        particles: NDArray[np.floating],
        weights: NDArray[np.floating],
    ) -> NDArray[np.float64]:
        mean = np.sum(weights[:, np.newaxis] * particles, axis=0)
        centered = particles - mean
        covariance = centered.T @ (weights[:, np.newaxis] * centered)
        ridge = 1e-6 * np.diag(np.maximum(self._initial_scale, 1e-12) ** 2)
        covariance = (self.proposal_scale**2 / particles.shape[1]) * (
            covariance + ridge
        )
        return np.linalg.cholesky(covariance)

    def _metropolis_move(
        self,
        particles: NDArray[np.floating],
        *,
        beta: float,
        observation: Observation,
        proposal_chol: NDArray[np.floating],
    ) -> tuple[NDArray[np.float64], UpdateDiagnostics]:
        current = np.array(particles, dtype=np.float64, copy=True)
        current_target = self._log_target(current, beta=beta, observation=observation)
        acceptances = 0
        for _ in range(self.rejuvenation_steps):
            noise = np.asarray(self.rng.normal(size=current.shape), dtype=np.float64)
            proposal = current + noise @ np.asarray(proposal_chol).T
            proposal_target = self._log_target(
                proposal, beta=beta, observation=observation
            )
            log_alpha = proposal_target - current_target
            uniforms = np.asarray(self.rng.random(len(current)), dtype=np.float64)
            with np.errstate(divide="ignore"):
                accept = np.log(uniforms) < np.minimum(0.0, log_alpha)
            current[accept] = proposal[accept]
            current_target[accept] = proposal_target[accept]
            acceptances += int(np.sum(accept))
        diagnostics = UpdateDiagnostics(
            tempering_stages=0,
            mh_proposals=self.rejuvenation_steps * len(current),
            mh_acceptances=acceptances,
        )
        return current, diagnostics

    def _resample_indices(self, weights: NDArray[np.floating]) -> NDArray[np.intp]:
        helper = {
            "systematic": _systematic_indices,
            "stratified": _stratified_indices,
            "residual": _residual_indices,
        }[self.resampling]
        return helper(weights, self.n_particles, self.rng)

    def _checkpoint(self) -> _FilterCheckpoint:
        bit_generator = getattr(self.rng, "bit_generator", None)
        if bit_generator is None:
            rng_state = copy.deepcopy(self.rng)
            uses_bit_generator = False
        else:
            rng_state = copy.deepcopy(bit_generator.state)
            uses_bit_generator = True
        return _FilterCheckpoint(
            state=self._state,
            history=tuple(self._history),
            diagnostics_history=tuple(self._diagnostics_history),
            log_evidence_history=tuple(self._log_evidence_history),
            completed_stats=self._completed_stats,
            log_evidence=self.log_evidence,
            last_diagnostics=self.last_diagnostics,
            last_log_evidence_increments=self._last_log_evidence_increments,
            rng_state=rng_state,
            rng_uses_bit_generator=uses_bit_generator,
        )

    def _restore(self, checkpoint: _FilterCheckpoint) -> None:
        self._state = checkpoint.state
        self._history = list(checkpoint.history)
        self._diagnostics_history = list(checkpoint.diagnostics_history)
        self._log_evidence_history = list(checkpoint.log_evidence_history)
        self._completed_stats = checkpoint.completed_stats
        self.log_evidence = checkpoint.log_evidence
        self.last_diagnostics = checkpoint.last_diagnostics
        self._last_log_evidence_increments = checkpoint.last_log_evidence_increments
        if checkpoint.rng_uses_bit_generator:
            self.rng.bit_generator.state = copy.deepcopy(checkpoint.rng_state)
        else:
            self.rng = copy.deepcopy(checkpoint.rng_state)

    def update(self, observation: Observation) -> ParticleState:
        """Assimilate one observation, rolling back if certified rounding fails.

        ``WeightRoundingUndecided`` means the strict accepted-stage normalizer
        exhausted its precision cap.  The update restores its checkpoint; do
        not blindly retry unchanged inputs.
        """
        checkpoint = self._checkpoint()
        try:
            return self._update(observation)
        except BaseException:
            self._restore(checkpoint)
            raise

    def _update(self, observation: Observation) -> ParticleState:
        if not isinstance(observation, Observation):
            raise TypeError("observation must be an Observation")
        if self._completed_stats is not None and observation.rates.shape != (
            len(self._completed_stats.origin),
        ):
            raise ValueError(
                "observation channel count does not match previous observations"
            )
        particles = self._state.particles.copy()
        weights = self._state.weights.copy()
        beta = 0.0
        stages = proposals = acceptances = 0
        evidence_increments: list[float] = []
        target_ess = self.ess_target * self.n_particles

        while beta < 1.0:
            observation_ll = self._observation_log_likelihood(particles, observation)
            next_beta = _next_beta(
                weights,
                observation_ll,
                beta,
                target_ess=target_ess,
            )
            delta = next_beta - beta
            with np.errstate(divide="ignore"):
                base_log_weights = np.log(weights)
            candidate_log_weights, evidence_offset = _tempered_log_weights(
                base_log_weights, observation_ll, delta
            )
            weights, log_increment = _normalize_log_weights(candidate_log_weights)
            # In exact arithmetic centering leaves the weights untouched, so
            # its scaled offset belongs to the evidence: log_increment is the
            # normalizer of the centered weights. The supplied centered
            # binary64 logs receive the tiny-weight guarantee; centering can
            # still change the upstream real target through rounding.
            increment = log_increment + evidence_offset
            self.log_evidence += increment
            evidence_increments.append(increment)
            beta = next_beta
            stages += 1

            ess = _effective_sample_size(weights)
            if beta < 1.0 or ess <= target_ess + 1e-9:
                proposal_chol = self._proposal_cholesky(particles, weights)
                indices = self._resample_indices(weights)
                particles = particles[indices].copy()
                weights = np.full(self.n_particles, 1.0 / self.n_particles)
                particles, move = self._metropolis_move(
                    particles,
                    beta=beta,
                    observation=observation,
                    proposal_chol=proposal_chol,
                )
                proposals += move.mh_proposals
                acceptances += move.mh_acceptances

        if self._completed_stats is None:
            self._completed_stats = GaussianObservationStats.empty(
                observation.rates.size
            )
        self._completed_stats = self._completed_stats.add(observation.rates)
        diagnostics = UpdateDiagnostics(stages, proposals, acceptances)
        self.last_diagnostics = diagnostics
        self._last_log_evidence_increments = tuple(evidence_increments)
        self._diagnostics_history.append(diagnostics)
        self._log_evidence_history.append(self.log_evidence)
        self._state = ParticleState(
            particles, weights, self._state.observations_seen + 1
        )
        self._history.append(self._state)
        return self._state

    def estimate(self) -> Estimate:
        """Weighted mean and standard deviation, ESS, and distinct particles.

        ``ess`` is ``1 / sum(w**2)``. Resampling resets it to N and it counts
        every copy of a duplicated particle separately, so it cannot see a
        cloud collapsed onto a few hypotheses. ``distinct`` counts the
        distinct particle rows, compared whole, that carry positive weight;
        computing it sorts the weighted rows (``np.unique``), O(N log N) on
        every call.
        """
        particles = self._state.particles
        weights = self._state.weights
        mean = np.average(particles, weights=weights, axis=0)
        variance = np.average((particles - mean) ** 2, weights=weights, axis=0)
        return {
            "mean": mean,
            "std": np.sqrt(variance),
            "ess": _effective_sample_size(weights),
            "distinct": len(np.unique(particles[weights > 0], axis=0)),
        }

    def converged(
        self,
        std_threshold: float = 0.01,
        window: int = 10,
        stability_threshold: float = 0.001,
    ) -> ConvergenceInfo:
        """Report whether the cloud is concentrated and its mean is stable.

        A concentration-and-stability heuristic, not a convergence proof: a
        stable, fully collapsed cloud can also satisfy it. ``distinct`` is
        reported alongside so a caller can see that case.
        """
        estimate = self.estimate()
        per_param_std = estimate["std"]
        per_param_converged = per_param_std < std_threshold
        if len(self._history) < window:
            stable = False
        else:
            means = np.array(
                [
                    np.average(state.particles, weights=state.weights, axis=0)
                    for state in self._history[-window:]
                ]
            )
            stable = bool(np.max(np.abs(np.diff(means, axis=0))) < stability_threshold)
        return {
            "converged": bool(np.all(per_param_converged)) and stable,
            "per_param_std": per_param_std,
            "per_param_converged": per_param_converged,
            "ess": estimate["ess"],
            "distinct": estimate["distinct"],
            "estimates_stable": stable,
        }


class ModelComparisonResult(TypedDict):
    log_evidence: dict[int, float]
    posterior: dict[int, float]


class ModelComparison:
    """Bayesian comparison of already-constructed fixed-model filters."""

    def __init__(
        self,
        filters: dict[int, ParticleFilter],
        model_prior: Mapping[int, float] | None = None,
    ) -> None:
        if not filters:
            raise ValueError("filters must be nonempty")
        if any(
            isinstance(k, bool) or not isinstance(k, Integral) or k <= 0
            for k in filters
        ):
            raise ValueError("filter keys must be positive integer model identifiers")
        self.filters = dict(sorted(filters.items()))
        self.k_values = tuple(self.filters)
        if model_prior is None:
            probability = 1.0 / len(filters)
            self.model_prior = {k: probability for k in self.filters}
        else:
            if set(model_prior) != set(filters):
                raise ValueError("model_prior keys must exactly match filters")
            probabilities = {k: float(model_prior[k]) for k in self.filters}
            if any(not math.isfinite(p) or p <= 0 for p in probabilities.values()):
                raise ValueError(
                    "model_prior probabilities must be finite and positive"
                )
            if not math.isclose(sum(probabilities.values()), 1.0, abs_tol=1e-12):
                raise ValueError("model_prior probabilities must sum to one")
            self.model_prior = probabilities

    def update(self, observation: Observation) -> None:
        checkpoints = {
            key: particle_filter._checkpoint()
            for key, particle_filter in self.filters.items()
        }
        try:
            for particle_filter in self.filters.values():
                particle_filter.update(observation)
        except BaseException:
            for key, particle_filter in self.filters.items():
                particle_filter._restore(checkpoints[key])
            raise

    def evidence(self) -> ModelComparisonResult:
        """Each model's log evidence, and its posterior normalized in log space.

        Raises ``ValueError`` if any log evidence is NaN or +inf, or none is
        finite; ``estimate()`` without ``k`` therefore raises it too.
        """
        log_evidence = {k: float(pf.log_evidence) for k, pf in self.filters.items()}
        values = list(log_evidence.values())
        unusable = any(math.isnan(value) or value == math.inf for value in values)
        if unusable or all(value == -math.inf for value in values):
            raise ValueError(
                "cannot compare models: every log evidence must be finite or -inf, "
                f"with at least one finite; got {log_evidence}"
            )
        shift = max(value for value in values if math.isfinite(value))
        log_joint = np.array(
            [
                (log_evidence[k] - shift) + math.log(self.model_prior[k])
                for k in log_evidence
            ]
        )
        log_norm = float(logsumexp(log_joint))
        posterior = {
            k: float(math.exp(value - log_norm))
            for k, value in zip(log_evidence, log_joint, strict=True)
        }
        return {"log_evidence": log_evidence, "posterior": posterior}

    def estimate(self, k: int | None = None) -> Estimate:
        if k is None:
            posterior = self.evidence()["posterior"]
            k = max(posterior, key=posterior.__getitem__)
        if k not in self.filters:
            raise ValueError(f"No filter for K={k}, available: {list(self.filters)}")
        return self.filters[k].estimate()
