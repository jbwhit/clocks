import decimal
import math
from types import SimpleNamespace

import numpy as np
import pytest

import clocks._population_study as study
from clocks._population_study import (
    CaseOutcome,
    run_case,
    score,
    wilson_interval,
)
from clocks._reliability import generate_release_manifest
from clocks._scenarios import ECHO_R_HEAD

_MANIFEST = generate_release_manifest()
CONTROLS = _MANIFEST["controls"]
ACCEPTANCE = _MANIFEST["acceptance"]
ZERO = (0.0, 0.0, 0.0)


def test_score_classifies_inclusively_at_both_cutoffs():
    m = 0.0
    assert score((1.0, 0, 0, m), ZERO, 0.0, ACCEPTANCE)[2] is True
    just_over = math.nextafter(1.0, 2.0)
    assert score((just_over, 0, 0, m), ZERO, 0.0, ACCEPTANCE)[2] is False
    assert score((0, 0, 0, 0.04), ZERO, 0.0, ACCEPTANCE)[2] is True
    assert (
        score((0, 0, 0, math.nextafter(0.04, 1.0)), ZERO, 0.0, ACCEPTANCE)[2] is False
    )


def test_score_uses_every_truth_coordinate_and_the_mass_sign():
    pos, mass, passed = score(
        (0.5, -0.25, 3.0, 0.03125), (0.5, -1.0, 2.0), 0.0625, ACCEPTANCE
    )
    assert pos == 1.25
    assert mass == 0.03125
    assert passed is False


def test_score_subtracts_in_ieee_not_decimal():
    mean = (1.0, 2**-26, 0.0, 0.0)
    pos, _, passed = score(mean, (-(2.0**-54), 0.0, 0.0), 0.0, ACCEPTANCE)
    assert pos == 1.0
    assert passed is True


# Derived from the scorer's rule on the development Mac; checked by CI on Linux.
_PINNED = [
    ((1.0, 2**-26, math.nextafter(2**-53, math.inf)), "0x1.0000000000000p+0"),
    ((0.6, 0.8, 0.0), "0x1.0000000000000p+0"),
    ((1.0, 2**-26, 2**-27), "0x1.0000000000001p+0"),
]


@pytest.mark.parametrize(("residual", "expected_hex"), _PINNED)
def test_score_pins_exact_bits(residual, expected_hex):
    pos, _, _ = score((*residual, 0.0), ZERO, 0.0, ACCEPTANCE)
    assert pos.hex() == expected_hex


def test_score_differs_from_the_binary64_shortcut():
    x, y, z = 1.0, 2**-26, 2**-27
    shortcut = math.sqrt(x * x + y * y + z * z)
    assert shortcut.hex() == "0x1.0000000000000p+0"
    assert score((x, y, z, 0.0), ZERO, 0.0, ACCEPTANCE)[0].hex() != shortcut.hex()


def test_score_reads_its_cutoffs_from_acceptance():
    synthetic = {
        "position_error_max": 0.5,
        "mass_error_max": 0.01,
        "threshold_policy": "inclusive",
    }
    assert score((0.7, 0, 0, 0.0), ZERO, 0.0, synthetic)[2] is False
    assert score((0.7, 0, 0, 0.0), ZERO, 0.0, ACCEPTANCE)[2] is True
    assert score((0, 0, 0, 0.02), ZERO, 0.0, synthetic)[2] is False
    assert score((0, 0, 0, 0.02), ZERO, 0.0, ACCEPTANCE)[2] is True
    exclusive = {**synthetic, "threshold_policy": "exclusive"}
    with pytest.raises(ValueError, match="threshold_policy"):
        score((0, 0, 0, 0.0), ZERO, 0.0, exclusive)


def test_score_ignores_the_callers_decimal_context():
    args = ((1.0, 2**-26, 2**-27, 0.0), ZERO, 0.0, ACCEPTANCE)
    clean = score(*args)
    hostile = decimal.Context(
        prec=5, rounding=decimal.ROUND_CEILING, traps=[decimal.FloatOperation]
    )
    saved_default = decimal.DefaultContext.copy()
    saved_thread = decimal.getcontext().copy()
    decimal.DefaultContext.prec = 5
    decimal.DefaultContext.rounding = decimal.ROUND_CEILING
    decimal.DefaultContext.traps[decimal.FloatOperation] = True
    decimal.setcontext(hostile)
    try:
        flags_before = dict(decimal.getcontext().flags)
        result = score(*args)
        flags_after = dict(decimal.getcontext().flags)
    finally:
        decimal.DefaultContext.prec = saved_default.prec
        decimal.DefaultContext.rounding = saved_default.rounding
        decimal.DefaultContext.traps[decimal.FloatOperation] = False
        decimal.setcontext(saved_thread)
    assert result == clean
    assert result[0].hex() == clean[0].hex()
    assert flags_before == flags_after


def test_wilson_interval_values():
    lo50, hi50 = wilson_interval(32, 64, confidence=0.5)
    lo95, hi95 = wilson_interval(32, 64)
    assert hi50 - lo50 < hi95 - lo95
    assert (lo50, hi50) == pytest.approx((0.457993, 0.542007), abs=1e-6)
    lo, hi = wilson_interval(0, 64)
    assert lo == 0.0
    assert hi == pytest.approx(0.056624, abs=1e-6)
    lo, hi = wilson_interval(64, 64)
    assert lo == pytest.approx(0.943376, abs=1e-6)
    assert hi == 1.0
    assert (lo95, hi95) == pytest.approx((0.381021, 0.618979), abs=1e-6)
    lo, hi = wilson_interval(32, 64, confidence=math.nextafter(1.0, 0.0))
    assert 0 < lo < 0.5 < hi < 1


@pytest.mark.parametrize(
    ("successes", "n", "confidence"),
    [
        (True, 64, 0.95),
        (1.0, 64, 0.95),
        (0, True, 0.95),
        (0, 64.0, 0.95),
        (0, 0, 0.95),
        (65, 64, 0.95),
        (-1, 64, 0.95),
        (0, 64, 1.0),
        (0, 64, 0.0),
        (0, 64, float("nan")),
    ],
)
def test_wilson_interval_rejects_bad_input(successes, n, confidence):
    with pytest.raises(ValueError):
        wilson_interval(successes, n, confidence)


def test_run_case_scores_a_non_release_truth(monkeypatch):
    calls = []

    def recorder(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(mean=np.array([3.6, 0.0, 0.0, 0.08]), passed=True)

    monkeypatch.setattr(study, "run_echolocation_case", recorder)
    seeds = (2**100 + 11, 2**100 + 12)
    outcome = run_case((2.5, 0.0, 0.0), 0.05, *seeds, CONTROLS, ACCEPTANCE)
    assert calls == [
        {
            "truth_position": (2.5, 0.0, 0.0),
            "truth_mass": 0.05,
            "observation_seed": seeds[0],
            "inference_seed": seeds[1],
            **CONTROLS,
        }
    ]
    assert set(CONTROLS) == {
        "n_observations",
        "noise_std",
        "n_particles",
        "ess_target",
        "rejuvenation_steps",
        "proposal_scale",
    }
    assert outcome == CaseOutcome(
        mean=(3.6, 0.0, 0.0, 0.08),
        position_error=1.1,
        mass_error=0.03,
        passed=False,
        scenario_passed=True,
    )


@pytest.mark.slow
def test_run_case_runs_a_real_non_release_case():
    position = (0.0, 0.0, 3.0 * ECHO_R_HEAD)
    outcome = run_case(position, 0.05, 7, 8, CONTROLS, ACCEPTANCE)
    assert all(math.isfinite(v) for v in outcome.mean)
    assert math.isfinite(outcome.position_error)
    assert math.isfinite(outcome.mass_error)
    assert outcome.passed is score(outcome.mean, position, 0.05, ACCEPTANCE)[2]
