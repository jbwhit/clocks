"""The three-mass impersonator: solved, checked and refused when wrong."""

from __future__ import annotations

import re
import warnings
from dataclasses import replace

import numpy as np
import pytest

from clocks._impersonator import (
    Impersonator,
    _next_hundredth,
    check_world,
    counting_sentence,
    demo_setup,
    impersonate,
    match_sentence,
    rate_gaps,
    separation_sentence,
    solve,
    world_sentence,
)
from clocks.physics import clock_rates
from clocks.types import ClockArray, MassConfig

SETUP = demo_setup()
SHIPPED = impersonate(SETUP)
FIVE = SETUP.clock_array
STANDARD_ERROR = 0.005 / np.sqrt(80)


def _world(xs, ms) -> MassConfig:
    return MassConfig(np.array(xs, dtype=float).reshape(-1, 1), np.array(ms, float))


def _nudged(delta: float) -> MassConfig:
    masses = SHIPPED.world.masses.copy()
    masses[1] += delta
    return MassConfig(SHIPPED.world.positions, masses)


def test_demo_setup_is_the_demos_scenario():
    assert FIVE.positions[:, 0].tolist() == [-6.0, -3.0, 0.0, 3.0, 6.0]
    assert FIVE.track_offset == 1.0
    assert SETUP.truth.positions[:, 0].tolist() == [-2.0, 3.0]
    assert SETUP.truth.masses.tolist() == [0.045, 0.030]
    assert SETUP.prior_ranges == ((-8.0, 8.0), (0.005, 0.15))
    assert SETUP.noise_std == 0.005
    assert SETUP.n_observations == 80
    assert SETUP.sixth == -2.25
    assert SETUP.light_mass == 0.01
    assert SETUP.standard_error == pytest.approx(STANDARD_ERROR)
    six = SETUP.six_clocks()
    assert six.positions[:, 0].tolist() == [-6.0, -3.0, 0.0, 3.0, 6.0, -2.25]
    assert six.track_offset == 1.0


def test_the_solution_is_the_measured_world():
    np.testing.assert_allclose(
        SHIPPED.world.positions[:, 0],
        [-2.67444159, -1.81902173, 3.01136096],
        rtol=0,
        atol=1e-8,
    )
    np.testing.assert_allclose(
        SHIPPED.world.masses,
        [0.01, 0.03452028, 0.03007771],
        rtol=0,
        atol=1e-8,
    )


def test_the_solution_matches_the_truth_at_the_five_clocks():
    np.testing.assert_allclose(
        clock_rates(SHIPPED.world, FIVE),
        clock_rates(SETUP.truth, FIVE),
        rtol=0,
        atol=1e-12,
    )


@pytest.mark.parametrize(("sixth", "expected"), [(-2.25, 5.167714), (-3.5, -0.743540)])
def test_gaps_are_the_world_minus_the_truth(sixth, expected):
    imp = impersonate(replace(SETUP, sixth=sixth))
    six = imp.setup.six_clocks()
    recomputed = (
        clock_rates(imp.world, six) - clock_rates(SETUP.truth, six)
    ) / STANDARD_ERROR
    np.testing.assert_allclose(imp.gaps, recomputed, rtol=0, atol=1e-9)
    assert imp.gaps[5] == pytest.approx(expected, abs=1e-6)
    assert np.abs(imp.gaps[:5]).max() < 1e-12 / imp.setup.standard_error


@pytest.mark.parametrize(
    "guess",
    [(5, 6, 7, 0.1, 0.1), (-1, -5, 3, 0.1, 0.1), (1e200, -1.8, 3.0, 0.035, 0.03)],
    ids=["singular", "step_limit", "overflow"],
)
def test_a_start_that_does_not_converge_is_refused(guess):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match="did not converge"):
            solve(SETUP, guess)


def test_the_solve_needs_exactly_five_clocks():
    four = ClockArray(np.array([[-6.0], [-3.0], [0.0], [3.0]]), track_offset=1.0)
    with pytest.raises(ValueError, match="exactly five clocks"):
        solve(replace(SETUP, clock_array=four))


def test_an_accepted_world_has_its_own_five_clock_gaps():
    world = _nudged(1.4e-12)
    check_world(SETUP, world)
    six = SETUP.six_clocks()
    recomputed = (
        clock_rates(world, six) - clock_rates(SETUP.truth, six)
    ) / STANDARD_ERROR
    gaps = rate_gaps(SETUP, world)
    np.testing.assert_allclose(gaps, recomputed, rtol=1e-6, atol=0)
    assert gaps[1] == pytest.approx(-1.68137e-9, rel=1e-4)
    assert np.all(gaps[:5] != 0)


@pytest.mark.parametrize(
    "world",
    [
        _world([3.01136096, -1.81902173, -2.67444159], [0.03007771, 0.03452028, 0.01]),
        _world([-2.0, -2.0, 3.0], [0.01, 0.035, 0.03]),
    ],
    ids=["reversed", "coincident"],
)
def test_an_unordered_world_is_refused(world):
    with pytest.raises(ValueError, match="not ordered"):
        check_world(SETUP, world)


@pytest.mark.parametrize(
    "box",
    [
        ((-8.0, 8.0), (0.011, 0.15)),
        ((-8.0, 8.0), (0.005, 0.03)),
        ((-2.5, 8.0), (0.005, 0.15)),
        ((-8.0, 3.005), (0.005, 0.15)),
    ],
    ids=["low_mass", "high_mass", "low_position", "high_position"],
)
def test_a_world_outside_the_prior_box_is_refused(box):
    with pytest.raises(ValueError, match="outside the prior box"):
        check_world(replace(SETUP, prior_ranges=box), SHIPPED.world)


def test_the_truth_outside_the_weak_field_is_refused():
    with pytest.raises(ValueError, match="the truth leaves the weak field"):
        check_world(replace(SETUP, sixth=-2.1), SHIPPED.world)


def test_the_world_alone_outside_the_weak_field_is_refused():
    setup = replace(SETUP, truth=_world([-2.0, 3.0], [0.0625, 0.030]), sixth=-0.925)
    clock_rates(setup.truth, setup.six_clocks())  # the truth alone is fine
    with pytest.raises(ValueError, match="the three-mass world leaves the weak field"):
        impersonate(setup)


@pytest.mark.parametrize("delta", [1.8e-12, -1.8e-12])
def test_a_residual_above_tolerance_is_refused(delta):
    world = _nudged(delta)
    diff = np.abs(clock_rates(world, FIVE) - clock_rates(SETUP.truth, FIVE))
    assert diff.max() > 1e-12
    assert diff.mean() < 1e-12
    assert np.sum(diff > 1e-12) == 1
    with pytest.raises(ValueError, match="rate residual"):
        check_world(SETUP, world)


def test_a_rank_deficient_solution_is_refused():
    doubled = ClockArray(
        np.array([[-6.0], [-3.0], [0.0], [3.0], [3.0]]), track_offset=1.0
    )
    with pytest.raises(ValueError, match="Jacobian has rank"):
        check_world(replace(SETUP, clock_array=doubled), SHIPPED.world)


def test_impersonate_is_deterministic():
    again = impersonate(SETUP)
    assert np.array_equal(again.world.positions, SHIPPED.world.positions)
    assert np.array_equal(again.world.masses, SHIPPED.world.masses)
    assert np.array_equal(again.gaps, SHIPPED.gaps)


@pytest.mark.parametrize(
    "setup",
    [
        replace(SETUP, light_mass=0.022),
        replace(SETUP, truth=_world([-2.0, 3.0], [0.045, 0.009])),
    ],
    ids=["heavier_than_middle", "heavier_than_right"],
)
def test_a_fixed_mass_that_is_not_the_lightest_is_refused(setup):
    check_world(setup, solve(setup))  # the world itself is valid
    with pytest.raises(ValueError, match="is not the lightest"):
        impersonate(setup)


SENTENCES = (
    "A three-mass world has six numbers to choose, a position and a mass for each, "
    "and the five clocks give five readings to match, so there is room for a whole "
    "family of three-mass worlds whose noise-free readings all match the truth’s. "
    "The figure shows one member, found by fixing the lightest mass at 0.01 and "
    "solving for the other five numbers.",
    "The world in the figure has masses 0.0100, 0.0345 and 0.0301 at x = -2.6744, "
    "-1.8190 and 3.0114, where the truth has 0.045 at x = -2 and 0.03 at x = 3; its "
    "masses add up to 0.0746, against the truth’s 0.075.",
    "As solved, before rounding, its noise-free rates at the five clocks differ from "
    "the truth’s by less than 10⁻¹² standard errors of the average of 80 readings; "
    "with the values rounded as printed here, by less than 0.04.",
    "At a sixth clock at x = -2.25, on the same line, the three-mass world’s clock "
    "would tick faster than the truth’s by 5.2 standard errors of the same average.",
)


def _sentences(imp):
    return (
        counting_sentence(imp),
        world_sentence(imp),
        match_sentence(imp),
        separation_sentence(imp),
    )


def test_the_shipped_sentences_are_the_exact_copy():
    assert _sentences(impersonate(demo_setup())) == SENTENCES


def test_the_separation_follows_the_observation_count():
    imp = impersonate(replace(SETUP, n_observations=20))
    assert imp.gaps[5] == pytest.approx(SHIPPED.gaps[5] / 2, rel=1e-12)
    assert "by 2.6 standard errors" in separation_sentence(imp)
    assert "the average of 20 readings" in match_sentence(imp)
    assert match_sentence(imp).endswith("by less than 0.02.")


def test_the_sentences_follow_a_changed_truth():
    truth = MassConfig(SETUP.truth.positions, np.array([0.043, 0.030]))
    imp = impersonate(replace(SETUP, truth=truth))
    assert world_sentence(imp) == (
        "The world in the figure has masses 0.0100, 0.0325 and 0.0301 at x = "
        "-2.6804, -1.8065 and 3.0117, where the truth has 0.043 at x = -2 and "
        "0.03 at x = 3; its masses add up to 0.0726, against the truth’s 0.073."
    )
    assert "faster than the truth’s by 5.3 standard errors" in (
        separation_sentence(imp)
    )


def test_a_sixth_clock_where_the_world_ticks_slower():
    imp = impersonate(replace(SETUP, sixth=-3.5))
    assert separation_sentence(imp) == (
        "At a sixth clock at x = -3.5, on the same line, the three-mass world’s "
        "clock would tick slower than the truth’s by 0.7 standard errors of the "
        "same average."
    )


@pytest.mark.parametrize(
    ("index", "value", "power"),
    [
        pytest.param(2, 3e-9, "10⁻⁸", id="mid"),
        pytest.param(4, 4e-7, "10⁻⁶", id="last"),
        pytest.param(0, 1e-9, "10⁻⁸", id="exact_power"),
        pytest.param(3, -3e-9, "10⁻⁸", id="negative"),
    ],
)
def test_the_bound_follows_the_five_clock_gaps(index, value, power):
    gaps = SHIPPED.gaps.copy()
    gaps[index] = value
    imp = replace(SHIPPED, gaps=gaps)
    assert f"by less than {power} standard errors" in match_sentence(imp)


def test_the_bound_reads_the_accepted_worlds_negative_gaps():
    masses = SHIPPED.world.masses.copy()
    masses[1] += 1.4e-12
    world = MassConfig(SHIPPED.world.positions, masses)
    imp = Impersonator(SETUP, world, rate_gaps(SETUP, world))
    assert np.all(imp.gaps[:5] < 0)
    assert "less than 10⁻⁸" in match_sentence(imp)


@pytest.mark.parametrize(
    ("setup", "first", "total", "value", "bound"),
    [
        (SETUP, "0.0100", "0.0746", 0.0339, "0.04"),
        (replace(SETUP, light_mass=0.012), "0.0120", "0.0745", 0.0516, "0.06"),
        (replace(SETUP, light_mass=0.01025), "0.0103", "0.0746", 0.1544, "0.16"),
    ],
    ids=["shipped", "0.012", "0.01025"],
)
def test_the_rounded_bound_is_the_printed_worlds(setup, first, total, value, bound):
    imp = impersonate(setup)
    text = world_sentence(imp)
    numbers = [
        float(n) for n in re.findall(r"-?\d+\.\d{4}", text.split("; its masses")[0])
    ]
    masses, xs = numbers[:3], numbers[3:]
    printed = MassConfig(np.array(xs).reshape(-1, 1), np.array(masses))
    gap = float(
        np.max(np.abs(clock_rates(printed, FIVE) - clock_rates(setup.truth, FIVE)))
        / setup.standard_error
    )
    assert gap == pytest.approx(value, abs=1e-4)
    assert match_sentence(imp).endswith(f"by less than {bound}.")
    assert float(bound) > gap
    assert f"fixing the lightest mass at {setup.light_mass:g}" in (
        counting_sentence(imp)
    )
    assert text.startswith(f"The world in the figure has masses {first}, ")
    assert f"its masses add up to {total}, " in text


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0.0, 0.01),
        (0.0339, 0.04),
        (0.04, 0.05),
        (0.29, 0.30),
        (0.57, 0.58),
        (0.58, 0.59),
        (0.051635868754246785, 0.06),
        (np.float64(0.0339), 0.04),
    ],
)
def test_the_rounded_bound_is_strict(value, expected):
    result = _next_hundredth(value)
    assert result == expected
    assert value < result <= value + 0.01


def test_the_sentence_uses_the_strict_bound():
    setup = replace(SETUP, n_observations=4, noise_std=0.0009475969226180325)
    imp = impersonate(setup)
    printed = MassConfig(
        np.array([float(f"{v:.4f}") for v in imp.world.positions[:, 0]]).reshape(-1, 1),
        np.array([float(f"{v:.4f}") for v in imp.world.masses]),
    )
    discrepancy = float(
        np.max(np.abs(clock_rates(printed, FIVE) - clock_rates(setup.truth, FIVE)))
    )
    assert discrepancy == pytest.approx(1.895193845236065e-05)
    assert discrepancy / setup.standard_error == 0.04
    assert match_sentence(imp).endswith("by less than 0.05.")


def test_a_gap_that_prints_as_zero_is_refused():
    imp = impersonate(replace(SETUP, sixth=-3.001))
    with pytest.raises(ValueError, match="too small to print"):
        separation_sentence(imp)
