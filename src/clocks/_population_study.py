"""Scorer, Wilson interval and single-case runner for the population study."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import (
    MAX_EMAX,
    MIN_EMIN,
    ROUND_HALF_EVEN,
    Context,
    Decimal,
    DivisionByZero,
    InvalidOperation,
    Overflow,
)

import numpy as np
from scipy.stats import norm

from clocks._scenarios import run_echolocation_case

DIAGNOSTIC_CASE_IDS: tuple[str, ...] = tuple(
    f"echolocation-population-v1-release-s0{n}-c000" for n in range(6)
)


@dataclass(frozen=True)
class CaseOutcome:
    """One scored case: the posterior mean, both errors and both verdicts."""

    mean: tuple[float, float, float, float]
    position_error: float
    mass_error: float
    passed: bool
    scenario_passed: bool


def score(
    mean: Sequence[float],
    truth_position: Sequence[float],
    truth_mass: float,
    acceptance: Mapping[str, object],
) -> tuple[float, float, bool]:
    """Return ``(position_error, mass_error, passed)``, the study's only verdict.

    Residuals are IEEE subtractions; the norm is computed in an isolated
    40-digit decimal context, so the caller's decimal context cannot matter.
    """
    if acceptance["threshold_policy"] != "inclusive":
        raise ValueError(
            f"unsupported threshold_policy {acceptance['threshold_policy']!r}; "
            "only 'inclusive' is defined"
        )
    context = _isolated_context()
    squares = [
        context.multiply(r, r)
        for r in (
            Decimal.from_float(float(float(mean[i]) - float(truth_position[i])))
            for i in range(3)
        )
    ]
    total = context.add(context.add(squares[0], squares[1]), squares[2])
    position_error = float(context.sqrt(total))
    mass_error = abs(float(mean[3]) - float(truth_mass))
    passed = bool(
        position_error <= acceptance["position_error_max"]  # type: ignore[operator]
        and mass_error <= acceptance["mass_error_max"]  # type: ignore[operator]
    )
    return position_error, mass_error, passed


def wilson_interval(
    successes: int, n: int, confidence: float = 0.95
) -> tuple[float, float]:
    """Wilson score interval for ``successes`` out of ``n``, clipped to [0, 1]."""
    for name, value in (("successes", successes), ("n", n)):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} must be an int, got {value!r}")
    if n <= 0:
        raise ValueError(f"n must be positive, got {n}")
    if not 0 <= successes <= n:
        raise ValueError(f"successes must be in [0, {n}], got {successes}")
    if (
        isinstance(confidence, bool)
        or not isinstance(confidence, float)
        or not math.isfinite(confidence)
        or not 0.0 < confidence < 1.0
    ):
        raise ValueError(f"confidence must be a float in (0, 1), got {confidence!r}")
    # The lower-tail form: (1 - confidence) / 2 stays finite near 1.0, where
    # the upper-tail quantile would overflow to NaN.
    z = -float(norm.ppf((1.0 - confidence) / 2.0))
    k = float(successes)
    center = (k + z * z / 2.0) / (n + z * z)
    half = z * math.sqrt(k * (n - k) / n + z * z / 4.0) / (n + z * z)
    return max(0.0, center - half), min(1.0, center + half)


def run_case(
    truth_position: Sequence[float],
    truth_mass: float,
    observation_seed: int,
    inference_seed: int,
    controls: Mapping[str, object],
    acceptance: Mapping[str, object],
) -> CaseOutcome:
    """Run one echolocation case and score it with :func:`score`."""
    result = run_echolocation_case(
        truth_position=truth_position,
        truth_mass=truth_mass,
        observation_seed=observation_seed,
        inference_seed=inference_seed,
        **controls,
    )
    mean = tuple(float(v) for v in np.asarray(result.mean, dtype=np.float64))
    position_error, mass_error, passed = score(
        mean, truth_position, truth_mass, acceptance
    )
    return CaseOutcome(
        mean=mean,  # type: ignore[arg-type]
        position_error=position_error,
        mass_error=mass_error,
        passed=passed,
        scenario_passed=bool(result.passed),
    )


def _isolated_context() -> Context:
    return Context(
        prec=40,
        rounding=ROUND_HALF_EVEN,
        Emin=MIN_EMIN,
        Emax=MAX_EMAX,
        capitals=1,
        clamp=0,
        flags=[],
        traps=[InvalidOperation, DivisionByZero, Overflow],
    )
