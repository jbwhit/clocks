"""The three-mass impersonator: solved, checked and refused when wrong."""

from __future__ import annotations

import warnings
from dataclasses import replace

import numpy as np
import pytest

from clocks._impersonator import (
    check_world,
    demo_setup,
    impersonate,
    rate_gaps,
    solve,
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
